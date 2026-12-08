# Choosing Rehost, Replatform, or Refactor

An enterprise wants to migrate a **Java/Spring Boot** ordering system from a data center or another cloud provider to Alibaba Cloud. The system currently consists of application servers, MySQL, an invoice folder, an asynchronous processing queue, cron jobs, and multiple endpoints called via fixed IP addresses. Simply copying the entire virtual machine to **Elastic Compute Service (ECS)** can get the application running again quickly, but it retains all the technical debt and operational toil. Moving the JAR to **Serverless App Engine (SAE)** or containers to **Container Service for Kubernetes (ACK)** reduces host management responsibilities, but requires handling configuration, sessions, storage, health checks, and networking. Rewriting into microservices or event-driven components can yield greater long-term benefits, while increasing project cost and risk.

Therefore, the right question is not **"which strategy is the most modern?"**, but **"which option meets business goals, migration timeline, allowable disruption, data protection needs, operational capability, and total cost with acceptable risk?"**

This lesson belongs to the **Migrating Systems to Alibaba Cloud** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Within the module scope, learners build and operate applications on Alibaba Cloud from accounts/RAM, VPC, ECS, OSS, and RDS to containers, serverless, event integration, security, monitoring, scaling, and cost management. This lesson focuses on the three strategies **rehost, replatform, and refactor** in that context; illustrative tools include **Cloud Migration Hub (CMH), Server Migration Center (SMC), Data Transmission Service (DTS), Data Online Migration, ECS, SAE, ACK, ACR, OSS, RDS, ARMS, and SLS**.

**Principle:** Do not equate "migration task Completed" with "successful business migration." Approve a cutover only with evidence that the application, data, integrations, security, and performance operate correctly at the target, alongside a controlled rollback/failback plan.

## 1. Learning Objectives

After this lesson, learners can:

1. Define and compare rehost, replatform, and refactor; distinguish them from retain, retire, repurchase, and relocate in the multi-"R" taxonomy.
2. Gather inventory, dependencies, usage, data classification, RTO/RPO, operational constraints, and business criticality before selecting a strategy.
3. Use **CMH** to organize surveys, resource groups, and migration plans; understand that CMH does not replace data transfer tools.
4. Determine when **SMC → ECS** is an appropriate rehost option and understand OS/Region/network/driver limitations, including Windows end-of-support cases under specific scopes.
5. Evaluate **SAE and ACK** as replatform targets for Java/Spring Boot; do not confuse "containerized" with "refactored."
6. Define realistic refactor scope: stateless services, strangler pattern, message contracts, transactional outbox, observability, decomposition by business capability.
7. Diagram migrations for **RDS/DTS, OSS/Data Online Migration, RAM/STS, VPC/SLB, secrets, logging, and CI/CD**.
8. Apply a weighted decision matrix, comparing build/run/transfer/dual-run costs and risks per workload.
9. Design full load + incremental replication + quiesce writes + switchover; verify consistency rather than only counting rows.
10. Build canary/cutover/rollback playbooks, acceptance tests, and post-migration operational plans.

## 2. The Three Strategies Differ in **Degree of Change**

| Strategy | Primary Change | Alibaba Cloud Example | Short-Term Value | Remaining Responsibilities |
|---|---|---|---|---|
| **Rehost** ("lift and shift") | Move OS/server and workload largely as-is | VM/physical server → ECS via SMC | Fast migration, minimal code edits | OS patching, hardening, backups, autoscaling, legacy dependencies |
| **Replatform** ("lift, tinker and shift") | Change runtime/managed platform with moderate app edits | JAR → SAE; container → ACK; self-managed MySQL → RDS | Reduces infrastructure ops, leverages managed services | Updating config, network, storage, CI/CD, sessions, tests |
| **Refactor** ("re-architect") | Change code/data design and structure | Monolith → modular services, API/event workflows on ACK/SAE/FC | Accelerates delivery, independent scaling, less coupling | Heavy engineering investment, long migration, complex operations |

**There is no absolute "better" order.** For a workload with a contractual deadline in 30 days, rehost may be the lowest-risk option; for a system with a 10-year lifespan and strong traffic growth, replatform/refactor may yield better long-term TCO and operations.

Specifically: **moving a monolithic app into a container does not automatically turn it into microservices**; **switching self-managed MySQL to RDS does not automatically fix schemas or eliminate query bugs**. The strategy is defined by **which responsibilities and designs changed**, not by the target product name.

## 3. Placing the 3Rs Within Portfolio-Wide Migration Strategy

In "6R/7R" frameworks, other common options include:

- **Retain:** keep the workload in place due to compliance, prohibitive migration cost, data residency, or unbreakable dependencies.
- **Retire:** shut down applications no longer needed and archive data per retention rules; the most cost-saving option if no real value remains.
- **Repurchase:** replace the application with SaaS/another product, accompanied by data migration and contract changes.
- **Relocate:** move a virtualization environment/cluster as a unit if supported by technology without major app edits; semantics differ from VM rehosting.
- **Rebuild:** some organizations separate a complete rewrite from refactoring; this is a higher-cost/higher-risk decision.

This lesson narrows its focus to **rehost, replatform, and refactor**, while keeping **retain/retire/repurchase** on the table during discovery. You should not refactor an app scheduled to be replaced by SaaS in six months, nor force-migrate a system required by law to stay on-premises.

## 4. Which Constraints Should Drive the Decision?

| Evaluation Axis | Decision Question | Signal Leaning Toward |
|---|---|---|
| **Deadline** | Must leave the data center within 2 months? | Rehost or light replatform |
| **Functional stability** | Rarely changed app with little technical debt? | Rehost |
| **OS/runtime burden** | Spending heavy effort patching VMs/HA and want to cut it? | Replatform |
| **Compatibility** | Are JDK, DB drivers, native libs, filesystems, and sockets compatible? | Depends on effort to fix |
| **Scaling needs** | Need per-component scaling or is scaling the monolith enough? | Refactor when coupling blocks scaling |
| **Data** | Very large DB, continuous writes, RPO of a few minutes? | Requires DTS/CDC + dedicated runbook regardless of 3R |
| **Dependencies** | Many static IPs, NFS, licenses, hardware dongles? | Careful rehost; possibly retain |
| **Team maturity** | Have SRE, Kubernetes, CI/CD, domain-driven design skills? | Replatform/refactor require higher capability |
| **Security/compliance** | Region/cross-border changes, CA/KMS, data handling changes? | Can block any of the 3Rs |
| **TCO** | 12–36 month total cost including dual-run and operations? | Option with true net benefit, not just VM fees |
| **Reversibility** | Can code/data/traffic be rolled back? | Less-modified rehost is often easier to revert |
| **Business differentiation** | Is this part a competitive edge or commodity? | Refactor core value creators, retain/replace commodities |

Notable point: a 2-hour RTO and 15-minute RPO can matter **more** than a mandate that "every app must go on Kubernetes." Analyze availability and data paths before choosing the target platform.

## 5. Start with Discovery and a Dependency Map

Before picking a 3R strategy, build an inventory by **business application**, not just a list of servers. A workload usually comprises many dependent parts.

~~~mermaid
flowchart LR
    U["Mobile / Browser / Partner API"] --> L["DNS / WAF / Load Balancer"]
    L --> J["Spring Boot monolith / Java service"]
    J --> DB["MySQL + scheduled jobs"]
    J --> FILE["NFS / file uploads / OSS"]
    J --> MQ["Message queue / callbacks"]
    J --> ID["LDAP / OIDC / Secrets"]
    J --> PAY["Payment / email / ERP external"]
    J --> LOG["Logs / Metrics / Traces"]
    DB --> BI["Reporting / ETL / batch"]
~~~

For each node, record:

1. Owner, criticality, maintenance window, SLA/SLO, and hourly production traffic.
2. Hostname/IP, OS/JDK/framework versions, licenses, package managers, processes/systemd/cron, TLS/CA, and ports.
3. CPU/memory/disk/IOPS/network p50/p95/p99, baseline/seasonality, burst, and autoscaling constraints.
4. DB engine/version/size, schema, binlog/WAL, backup/PITR, replication lag, longest transaction.
5. File/object sizes, small-file count, data growth, path assumptions, metadata/ACL/encryption.
6. **Upstream/downstream** dependencies, traffic direction, payload shape, timeouts, retries, and idempotency.
7. Session state/local cache, in-process schedulers, scheduled cleanup, ephemeral disk, and distributed locks.
8. Business data semantics: order commit, payment callbacks, invoice upload, event publishing, reconciliation.
9. Access policies/roles, secret owners, IP allowlists, encryption keys, external partner connectivity.
10. Downstream infrastructure that must recover/migrate in sync.

One server can host **multiple apps/DBs/processes**. Migrating a whole machine image preserves that coupling. Conversely, splitting many components simultaneously increases switchover coordination demands.

## 6. Cloud Migration Hub (CMH): Planning, Not a "Migrate-All Button"

Alibaba Cloud **Cloud Migration Hub (CMH)** supports source surveying, resource grouping, planning, and tracking migration tools. The 2026 CMH docs define a **migration group** as a group of resources sharing business characteristics and acting as the unit of progress tracking. Actual data transfer tasks are performed by SMC/DTS/specialized tools; **CMH is primarily for orchestration/visibility**.

Recommended workflow:

1. Define an approved survey scope and determine who can view hostnames/IPs/topology/performance.
2. Collect inventory using appropriate CMH features or import approved data sheets.
3. Group resources by **business capability/dependency** rather than just subnet or cloud account owner.
4. Create a wave-based migration plan; link server/database/object storage tasks.
5. Document target architecture, owner, RPO/RTO, change window, rollback, and acceptance evidence.
6. Track task statuses from SMC/DTS, **still performing business verification** after each task.
7. Update CMDB and inventory after cutover, decommissioning old sources under a separate procedure.

**Changed feature notice:** CMH documentation for **TCO Analysis** notes that the feature and its entry point were **discontinued on 2026-04-09**. Do not instruct learners to click TCO Analysis as if it still works. There is an **Assessment Solution** page updated in 2026, but it describes **AWS cost comparison** and specific research method conditions; do not assume every cloud source automatically generates a TCO report. Use the **Pricing Calculator, bills, and assessment procedures currently supported by your account** for cost modeling, verifying the live console before drafting deployment docs.

## 7. Classifying Workloads and Choosing Migration Units

A good migration group needs a **sufficiently independent business boundary**:

| Group | Workload | Likely Choice | Reason |
|---|---|---|---|
| A | Stateless Spring Boot API on VM, separate MySQL | Early rehost or SAE replatform | Clear dependencies, easy rollback |
| B | Report export batch, DB read-only | Replatform/Spot/SAE jobs depending on edition | Can cut over independently, low risk |
| C | Monolith with local disk, sessions, cron, 4 DBs | Rehost first then gradual strangler | Hard to move straight to containers, large blast radius |
| D | Payment + fulfillment logic tightly coupled on shared tables | Domain refactor after introducing outbox | Needs data consistency and contract design |
| E | Legacy Windows with COM/native libs | Must survey carefully, possibly retain | Not supported by default by SMC/Java containers |
| F | Reporting tool with SaaS equivalent | Repurchase or retire | Not worth rewriting just to be "cloud native" |

**A migration wave does not have to use a single strategy.** You can rehost the API, replatform the database to RDS, replace local files with OSS, and later refactor only the invoice-issuing flow into event-driven. That is usually a more realistic plan than a "rewrite everything" project.

## 8. Weighted 3R Scoring Matrix

To avoid subjective debates, the project team can score options using a consistent template.

| Criterion | Illustrative Weight | Rehost | Replatform | Refactor |
|---|---:|---:|---:|---:|
| Meets deadline | 20% | 5 | 4 | 1 |
| Low migration risk | 20% | 4 | 3 | 1 |
| Long-term ops reduction | 20% | 2 | 4 | 5 |
| Future scale/HA capability | 15% | 2 | 4 | 5 |
| Fit with Java/SRE team skills | 10% | 5 | 3 | 2 |
| 3-year TCO (better = higher score) | 15% | 3 | 4 | 3 |
| **Weighted total score** | **100%** | **3.45** | **3.70** | **2.80** |

The scores are **hypothetical** (1–5 scale) and not universal recommendations for every project. Formula:

\[
S_{\mathrm{strategy}}=\sum_i w_i\times s_i,
\quad \sum_i w_i=1
\]

For instance, replatform scores 3.70 under these assumptions and should be prioritized **for piloting**, not immediate production rollout. If compliance blocks the platform, or RTO cannot be met, that is a **hard gate**: the option is eliminated regardless of high score. If the deadline is 30 days, increasing the deadline weight puts rehost ahead.

### 8.1. Do Not Use a Scorecard to Bypass Blockers

**Knockout constraints** (disqualify immediately or require supplementary measures):

- OS/CPU architecture is unsupported by the target.
- Windows SMC route is no longer supported in the destination Region.
- No legal authorization to move data to the target Region.
- Licenses do not permit running on cloud/new virtualization.
- RPO/RTO cannot be met or there is no database restore/rollback path.
- KMS/CA/secret keys are managed by a third party and cannot be migrated.
- App requires continuous low latency to on-premises equipment and the link fails to meet it.
- Migration tool requires opening inbound Internet access in violation of security policy.

**Resolve blockers** first rather than inflating scores to make the table look good.

## 9. Rehost: Moving Workloads Largely As-Is to ECS

The goal of rehost is to **change the execution location** while preserving the OS image, packages, services/runtime, and most application configuration. Alibaba Cloud **Server Migration Center (SMC)** supports migrating from physical servers, VMware/Xen/KVM/Hyper-V, and certain other clouds to **ECS images/instances** under product conditions.

~~~text
On-premises / Third-party VM
  | SMC: import source → drill → full copy → incremental copy
  v
Alibaba Cloud ECS (custom image or destination instance)
  | verify boot, network, data, Java, application probes
  v
ALB / DNS cutover
~~~

### 9.1. Benefits of Rehost

- Often the shortest path to meet a **legacy infrastructure exit** deadline.
- Minimal changes to code, API contracts, and DB schemas.
- Supports some applications with OS-level dependencies/legacy native libs.
- Easy to compare identical workloads before/after migration when keeping a similar platform.
- Can serve as an **intermediate step** for later evaluation and refactoring.

### 9.2. Remaining Costs and Technical Debt

- Operators still patch OS/JDK, harden SSH/RDP, manage cron, backups, filesystems, capacity, and HA.
- Servers still retain local state/sessions, static IP assumptions, and single points of failure.
- An EOL legacy OS does not become supported just by moving to ECS.
- A single machine running multiple apps preserves coupling and hinders per-component scaling.
- Rehosting a DB on the same server into ECS leaves the app **without managed RDS benefits**.

**SMC migration does not automatically make a Java app stateless or container-ready.** If there is a long-term cloud-native goal, put replatform/refactor into an owned backlog instead of declaring the project finished once the VM boots.

## 10. Controlled SMC Rehost Workflow

Per SMC documentation updated 2026-10-28:

1. **Prepare:** select destination Region/Zone, VPC/vSwitch, SG, ECS family, disk size, operating system compatibility, backups, and rights.
2. **Import source:** use activation code/SMC client or a supported import method from an authorized host.
3. **Migration drill:** evaluate prerequisites/risks and resolve critical warnings.
4. **Full data migration:** transfer system/data disks and create the corresponding image/instance.
5. **Incremental migration:** sync subsequent changes on a schedule and supported mode; this can reduce final cutover time.
6. **Test target:** boot, disk mounts, network, application startup, systemd/crontab, JDK, ports, and external dependencies.
7. **Quiesce writes:** stop or restrict writes not protected by the final synchronization mechanism.
8. **Final sync/cutover:** shift ALB/DNS/traffic to the target ECS after consistency and health pass.
9. **Observe:** compare SLIs/errors, RDS/OSS connectivity, security, cost, and stability.
10. **Decommission source** only after acceptance, retention, and approval.

SMC is described in current docs as **having no separate fee for the migration task**, though it may create ECS intermediate instances, snapshots, disks, and network resources **that incur charges**. Do not equate "SMC free" with zero migration cost.

### 10.1. Critical Windows/Region Limitation

According to SMC docs dated 2026-10-28, **SMC stopped supporting migrating Windows servers to destination instances in Alibaba Cloud Regions outside Mainland China starting at 23:59 UTC+8 on 2025-11-30**. Therefore, old guides or checklists claiming "any Windows VM can be moved to ECS via SMC in Singapore/Vietnam-adjacent Regions" are inaccurate. Evaluate alternatives with architects/support/OS vendors, or retain suitable workloads at the source.

This note is a limitation of **that specific SMC migration path**, not a statement that Alibaba Cloud ECS generally lacks Windows support in those Regions.

### 10.2. SMC Networking

SMC docs allow migration over the **Internet** or **VPC/private network** under specified conditions. The source needs access to endpoints/ports used by SMC, and the target must allow the data transfer path. For Internet, evaluate firewalls, public IP/cost, transport security, and sensitive data; for private networks, VPC connectivity from on-premises/third-party clouds is needed (e.g., Express Connect/CEN/VPN depending on design).

**Do not open temporary ports to 0.0.0.0/0 and forget to close them.** Build dedicated firewall allowlists/temporary SGs, verify tool downloads, and audit credentials. A successful ping test does not guarantee the SMC data channel works or has enough throughput.

## 11. When You Should **Not** Rehost Directly

Some anti-fits:

| Issue | Why Rehost Is Weak | Solutions to Consider |
|---|---|---|
| EOL/unsupported OS, critical CVEs | Migration preserves the risk | Replatform OS/runtime or retain with temporary isolation |
| Local DB with large data and very tight RPO | Server image copy does not guarantee transaction-consistent DB | DTS to RDS, control binlog/cutover |
| JVM uses local files as shared state | Multiple ECS instances do not share data | OSS/NAS per semantics, app changes |
| Service discovery uses hardcoded IPs | VPC/ECS IPs differ, prone to timeouts | DNS/Nacos/Service discovery |
| Cron runs on every replica | Scale-out causes duplicate jobs | Scheduler/leader election/distributed locks |
| Sessions stored only in memory | Load balancing breaks login | Stateless sessions/tokens/Redis as appropriate |
| License bound to MAC/hardware ID | New ECS image fails activation | Verify ISV license first |
| Strong event-driven scaling needed | 24/7 ECS can be costly | SAE/FC/event-driven replatform |
| Refactor needs major schema changes | Keeping legacy schema leaves root cause unsolved | Dedicated refactor wave with data strategy |

Do not refactor everything in the same rehost wave when **observability/rollback is lacking**. "Rehost first, optimize later" is a reasonable strategy if there is a **plan and deadline for the next phase**, not an excuse to ignore technical debt forever.

## 12. Replatform: Change the Runtime Layer, Keep Most Business Logic

Replatforming can include:

1. Java JAR on VM → **SAE** Java runtime, letting the managed platform handle deployment, scaling, and monitoring.
2. Java JAR → OCI container on **ACK**, with ACR, Kubernetes Deployment/Service/Ingress.
3. Self-managed MySQL → **RDS MySQL** (managed backup, HA, patching within service scope).
4. Local/NFS upload directory → **OSS** or NAS; refactor path access as needed.
5. Cron/systemd → managed scheduler or Kubernetes CronJob, with idempotency.
6. Config files containing passwords → platform configuration/secret management.
7. Self-managed service registry/queue → Nacos/MSE/Message Queue per application needs.

The edits are **smaller than a business-architecture refactor**, but runtime/network/storage/capacity differences must be tested. "Zero code changes" only happens if the workload was already designed for the target platform.

### 12.1. Replatform Does Not Mean Picking as Many Services as Possible

Moving self-managed MySQL to RDS, the app to ACK, cache to Tair, and event bus to RocketMQ in a single night increases blast radius and obscures root causes during incidents. Prefer **splitting migrations into dependency waves**, such as database first then app platform, or stateless app first if the database can be safely accessed during the hybrid phase.

## 13. Replatforming Java/Spring Boot to SAE

**Serverless App Engine (SAE)** supports deploying Java applications via **JAR/WAR packages or container images** without managing Kubernetes clusters/nodes yourself. SAE documentation updated 09/2026 describes Java runtimes for Spring Boot/Dubbo, configuring namespaces, vSwitches, security groups, environment variables, startup commands, and health checks.

**When suitable:**
- Stateless Spring Boot REST APIs or background workers/microservices with simple deployment configs.
- Teams wanting to cut node management, Kubernetes add-ons, and cluster upgrades.
- Existing JAR build pipelines capable of externalizing configs/secrets and logs.
- Ready to test scaling, cold/warm behavior, startup, networking, and downstream RDS/OSS.

**Pre-checks required:**
- JDK runtime/edition, memory, port binding, startup time, sidecar/extension needs.
- Service discovery: Spring Cloud Eureka/Consul/Nacos versions and compatibilities.
- Sessions, file uploads, local temp directories, scheduled jobs.
- VPC/vSwitch/SG/ALB/CLB integration, public ingress, NAT/egress if needed.
- Observability, graceful shutdown, availability constraints, and service fees.
- Do not assume all SAE edition features are included for free.

### 13.1. Starting a Spring Boot JAR

~~~bash
# Example on CI runner; contains no cloud credentials.
./mvnw -B -ntp clean verify
java -jar target/order-api.jar \
  --spring.profiles.active=staging
~~~

The snippet above only tests the JAR artifact locally/in CI. In SAE, **select the right Java runtime version, upload the JAR/WAR or container image, configure the startup command, env/secret refs, and health probes** using supported interfaces/APIs. Do not copy a `java -jar` command into a service lacking a compatible JDK version.

### 13.2. Spring Cloud Migration Adds Registry Risk

SAE docs from 04/2026 describe migrating Spring Cloud via **dual-registration/dual-subscription**, while pre- and post-migration apps coexist. This method **depends on versions/dependencies/service registries** and has prerequisites such as stateless apps, no static-IP calls, and compatible discovery infrastructure. Do not apply an old migration dependency to modern Spring Boot 3/Spring Cloud without checking the compatibility matrix.

During a split registry, services can mistakenly call source/target instances, causing double processing or high latency. Trace caller/callee by version, route, and endpoint before final cutover.

## 14. Replatforming to ACK: What Changes Compared to VMs?

Containerizing Java serves **artifact/rollout standardization**, but successful migration requires fixing host assumptions.

~~~mermaid
flowchart LR
    SRC["Spring Boot jar + Dockerfile"] --> CI["CI: tests / SBOM / scan"]
    CI --> ACR["Alibaba Cloud Container Registry"]
    ACR --> DEP["ACK Deployment / Pod"]
    DEP --> SVC["Kubernetes Service / ALB Ingress"]
    DEP --> DB["RDS MySQL"]
    DEP --> OSS["OSS"]
    DEP --> OBS["ARMS / SLS / Prometheus"]
~~~

### 14.1. Illustrative Java 17 Dockerfile

~~~dockerfile
# Learning example: pin base image digest and scan in production.
FROM eclipse-temurin:17-jre
WORKDIR /app

# Assumes JAR was built in CI and placed at target/order-api.jar.
COPY target/order-api.jar /app/app.jar

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70.0", "-jar", "/app/app.jar"]
~~~

Limitations:
- This is not complete production hardening; you need base image digests, CVE scanning, read-only root filesystems where compatible, Kubernetes `securityContext`, non-root file ownership, CA trust, secrets, and resource limits.
- Never copy `.env`, AccessKeys, keystore private keys, or data directories into container images.
- JDK 17 and framework/library versions must be compatible when changing runtime/OS libc.
- If the JAR must write to `/app`, running non-root/read-only will fail; move temp/data to a managed writable mount path.

### 14.2. Probes, Resource Limits, and Shutdown

~~~yaml
# Illustrative Pod template snippet, not a complete manifest.
containers:
  - name: order-api
    image: registry.example.invalid/shop/order-api@sha256:REPLACE_WITH_DIGEST
    ports:
      - containerPort: 8080
    resources:
      requests:
        cpu: 250m
        memory: 512Mi
      limits:
        cpu: "1"
        memory: 1Gi
    startupProbe:
      httpGet:
        path: /livez
        port: 8080
      failureThreshold: 30
      periodSeconds: 2
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 5
      failureThreshold: 3
~~~

Spring Boot Actuator must support and expose `/livez` and `/readyz` accordingly (for example, `management.endpoint.health.probes.add-additional-paths=true` in supported versions). **A passing readiness probe only proves the instance can receive traffic at the probe level**; it does not guarantee order/DB/OSS business logic works.

### 14.3. SMC Containerized Migration Does Not Equal Refactoring

Alibaba Cloud offers **SMC containerized migration**, converting source servers/applications into container images, pushing to **ACR**, and deploying to **ACK**. Docs from 08/2026 describe both **machine-level** and **application migration modes**. This is a **replatform** starting point and does not automatically fix anti-patterns: mutable filesystems, local sessions, OS daemons, hardcoded IPs, secrets inside images, or business transaction coupling. You must evaluate the generated image and optimize the Dockerfile/runtime afterward.

## 15. Refactor: When Does Changing Architecture Make Sense?

**Refactor/re-architect** changes how the system partitions domains, stores data, and coordinates requests/events. "Microservices" should not be treated as an end in itself.

Suitable when:

- A business module needs independent release/scaling, whereas the monolith forces whole-system deploys.
- DB/data coupling gives every small edit a wide regression risk.
- The team has strong enough tests, observability, and ownership to manage service contracts.
- Availability/security isolation/tenant separation requirements are hard to achieve on a shared host.
- Long-term TCO of the new architecture is justified, not merely based on cloud-native hype.

Unsuitable when there are only 2 developers, the app rarely changes and the migration deadline is very tight, or **test coverage, deployment automation, and domain boundaries** are lacking. In those cases, **modularizing the monolith first** is usually safer than splitting into dozens of services.

### 15.1. Refactoring by Business Capability

| Business Group | Inputs/Outputs | Data Ownership | Split Only When |
|---|---|---|---|
| Order | Create/cancel/status order API | Orders and lifecycle state | Clear API contract and transaction rules exist |
| Billing | Invoice/payment record | Invoice/payment ledger | Idempotency and audit are proven |
| Inventory | Reserve/release stock | Inventory and reservations | Race conditions/consistency are solved |
| Notification | Email/SMS/webhook | Delivery attempts | Eventual consistency, DLQ/retry accepted |
| Reporting | Materialized views/analytics | Read replicas/data marts | Lag and data freshness are managed |

Splitting by business capability does not mean slicing tables along arbitrary technical lines. If two services write to the same large transaction table without clear ownership, you can create a **distributed monolith** that is even harder to operate.

## 16. Strangler Pattern: Partial Refactoring, Not Big-Bang

A generally safer transformation approach is the **strangler fig pattern**: keep the old system running, migrate one endpoint/business capability at a time to the new service, measure, and expand.

~~~mermaid
flowchart LR
    CLI["Clients"] --> GW["API Gateway / ALB routing"]
    GW -->|"Legacy routes"| OLD["Monolith on ECS"]
    GW -->|"/invoices/**"| NEW["Invoice service on SAE/ACK"]
    OLD --> DB["Legacy RDS/schema"]
    NEW --> NDB["Invoice-owned store"]
    OLD -. "Outbox / API contract" .-> NEW
    GW --> OBS["Routing telemetry"]
~~~

Process:

1. Place an API facade/routing layer in front of the monolith with clear contracts.
2. Pick a small, loosely coupled capability with business value (e.g., sending notifications).
3. Build the new service meeting required APIs/events/authorization/observability.
4. Use an anti-corruption layer to translate models instead of letting both systems freely read/write the same tables.
5. Mirror/read-only shadow when safe, verifying functional equivalence and latency.
6. Canary route a small tenant/cohort, measuring errors/business invariants.
7. Expand traffic; maintain rollback routes and data compatibility.
8. Remove the legacy module only after zero clients/dependencies remain and the retention period passes.

**Avoid uncontrolled shadow writes:** mirroring payment/order creation requests to both sides creates duplicate transactions. Shadow traffic is only safe when side effects are isolated or mocked.

## 17. Data Design During Refactor: Avoid Illusory Distributed Transactions

In a monolith, `@Transactional` can wrap multiple tables inside **a single RDS database**. Once Order/Billing are split into two services/DBs, one annotation no longer guarantees atomicity across services.

A realistic workflow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant D as RDS Order DB
    participant Q as Message Queue
    participant B as Billing Service
    C->>O: POST /orders (idempotencyKey)
    O->>D: Transaction: order + outbox
    D-->>O: Commit
    O-->>C: Accepted/Created
    O->>Q: Outbox relay publishes OrderCreated
    Q->>B: At-least-once delivery
    B->>B: Inbox/dedup + business transaction
    B-->>Q: Ack after durable processing
~~~

Principles:

- **Transactional outbox** writes the order and event intent in the same DB transaction; a producer relay publishes events with retries.
- **Idempotent consumers/inbox** ensure redelivered messages do not create duplicate payments/invoices.
- **Business saga/compensation** handles long workflows that cannot be atomic; do not call it a "distributed transaction" merely because a message queue exists.
- **Schema/versioned events** preserve backward compatibility while old/new services coexist.
- **Ordering and exactly-once** must be proven against product/broker semantics and business rules; do not assume all MQs guarantee them.
- During code rollback, **new event schemas and data** may be incompatible with the old version.

Refactoring does not automatically improve reliability without protocols and operational tooling for asynchronous flows.

## 18. Selecting Target Data Services: RDS, OSS, and Other Storage

| Source | Common Target | Change Strategy | What to Verify |
|---|---|---|---|
| MySQL VM | **ApsaraDB RDS for MySQL** | Replatform data tier | Version, extensions, stored procedures, users, replication |
| Oracle/SQL Server | Compatible RDS or PolarDB variant | Replatform or DB refactor | Dialect/PLSQL, types, features, licensing, app queries |
| Local files | **OSS** object storage or NAS | Replatform storage | POSIX semantics, rename/append, atomicity, ACL |
| Self-managed Redis | Managed Tair/Redis | Replatform cache/data | Persistence, eviction, TTL, command compatibility |
| VM scripts/cron | Kubernetes CronJob, SAE scheduled jobs, or scheduler | Replatform process | Timezone, exactly-once/idempotency, concurrency |
| Monolith shared DB tables | Database-per-service/domain stores | Refactor data ownership | Consistency, migrations, APIs/events |
| Web path file uploads | OSS presigned URLs + RAM/STS policy | Replatform & selective refactor | Auth, object naming, CORS, TTL, security |
| Local logs | SLS/ARMS | Replatform observability | PII redaction, trace IDs, retention/cost |

**OSS does not have POSIX filesystem semantics** like NFS. A Java app using `Files.move(...)` for atomic renames or reopening files for append cannot simply swap an NFS path for an OSS URL. You must design an object model and update workflow. Even with **NAS**, throughput, mounts/networking, IAM, and file locks must be checked.

## 19. DTS: Database Migration Is an Independent Project from Server Migration

**Data Transmission Service (DTS)** supports certain source/destination database pairs with **schema migration, full data migration, and incremental data migration** phases. Official 2026 docs warn that using only full data migration while the source continues accepting writes means changes occurring after the snapshot will not reach the target automatically. Achieving low downtime typically requires **schema + full + incremental** in a supported topology.

~~~text
Source DB (primary)
  | Schema migration
  | Full data copy (historical rows)
  | Binlog/WAL incremental changes
  v
Target RDS / compatible DB
  | DTS precheck + lag monitoring + validation
  v
Freeze writes → wait catch-up → cutover JDBC endpoint
~~~

### 19.1. Key Steps

1. Check engine/version/Region compatibility of the source/target pair in **DTS migration scenarios**.
2. Create the target RDS with appropriate storage/compute/HA/backup/TLS and least-privilege accounts.
3. Enable binlog/WAL/log retention/privileges per prerequisites and select an authorized transfer network.
4. Run **DTS precheck** and resolve warnings; do not click Ignore on warnings that risk data loss.
5. Select schema/full/incremental per RPO and business cutover window.
6. Monitor source/target CPU/QPS/IOPS and migration throughput; throttle when needed.
7. Verify row counts, sums, checksums, FK/business invariants, and non-table objects (users, procedures, events, triggers).
8. Once incremental lag reaches threshold, stop/quiesce source writes, wait for final sync, and reconcile.
9. Update Java JDBC endpoints/configs/secrets; restart/refresh connection pools, probe queries/transactions.
10. When the target begins accepting writes, **prevent DTS from overwriting the target** per the product runbook before opening traffic fully.

### 19.2. Do Not Arbitrarily Dual-Write Two DBs

DTS docs state that external writes to tables being synced at the destination **can be overwritten or cause conflicts**. Therefore, do not route 50% of Java traffic to write to source and 50% to target during incremental sync without conflict resolution and ownership design. The safer model is a **single writer**, a brief quiesce at cutover, and a separate reverse sync plan if rollback is needed after target receives writes.

### 19.3. DTS Completion Does Not Alone Prove DB Migration

Also inspect:
- Accounts, roles, grants, character set/collation, timezone.
- `AUTO_INCREMENT`, sequences, triggers, events, stored routines.
- SQL modes and dialects across engine versions.
- JDBC connector properties, TLS/CA hostname validation, Hikari pool settings.
- Query plans/indexes and p95 under realistic load.
- Target DB backup/PITR, data retention, and DR policies.
- Business source → target consistency, not just schema.

## 20. Migrating Files/Object Storage with Data Online Migration

**Data Online Migration** supports moving data from external object storage/file systems/inventories or between OSS buckets to **Alibaba Cloud OSS**. You can create a migration task with source/destination addresses, monitor progress/speed, and limit transmission via product options.

Suggested workflow:

1. Inventory total bytes, object counts, size distribution, storage classes, prefixes, checksums, and metadata.
2. Create the target OSS bucket with proper Region, encryption, versioning, lifecycle, and RAM/bucket policies.
3. Create read-only source credentials, least-privilege target role, restricting egress & public exposure.
4. Pilot on a sandbox prefix, comparing count/size/hash/content-type/user metadata.
5. Start initial copy, monitoring errors/throttling/QPS and source egress cost.
6. Define a **delta sync or write-freeze** workflow for objects created during transfer.
7. Avoid `overwrite existing files` if you do not want to clobber target objects with the same key.
8. Reconcile ACLs/object metadata/encryption/versions/ETag semantics and signed URL changes.
9. Switch app config/OSS endpoints, service RAM/STS, CORS/CDN origins, and presigned URL logic.
10. Retain the source for a rollback/verification period, deleting only per retention/approval.

**Important:** a migration task status of Completed does not guarantee every object is intact if the source kept changing or overwrite policy was wrong. **Data Online Migration** docs note that the source provider may charge **Internet outbound fees** and the task consumes source/target resources, impacting performance. Do not estimate cost solely from new OSS storage rates.

### 20.1. Do Not Confuse with OSS SRR/CRR

- **Data Online Migration:** typically for external providers/sources, or managed jobs moving data into OSS.
- **OSS Same-Region Replication (SRR):** replicates between buckets in the same Region as supported.
- **OSS Cross-Region Replication (CRR):** replicates objects between buckets in different Regions per rules/latency.
- **`ossutil`:** useful for copy scripts at suitable target/scale, with retries.
- **Cloud Backup:** creates recovery points per retention, not equivalent to streaming object replication.

Choose the tool based on **source, Region, incremental mechanism, permissions, latency, rollback, and cost**.

## 21. Hybrid Networking: Migration Is Not Just Copying Bytes

During phased migration, source and target apps may need to communicate with each other:

~~~mermaid
flowchart LR
    DC["On-prem / Third-party cloud"] -->|"VPN / Express Connect / Interconnect"| VPC["Alibaba Cloud VPC"]
    VPC --> ECS["ECS/ACK/SAE"]
    ECS --> RDS["RDS internal endpoint"]
    ECS --> OSS["OSS internal endpoint"]
    ECS --> ALB["ALB / API Gateway"]
    USERS["Internet clients"] -->|"DNS/TLS"| ALB
~~~

Design considerations:

- **Non-overlapping** IP CIDRs between on-premises and VPC, route tables/CEN/VPN/Express Connect.
- DNS and service discovery; do not assume hostnames resolve as in the data center.
- Security groups, NACLs, Cloud Firewall, egress filters, and target allowlists.
- NAT/public egress if apps call SaaS/partners, static source IP if partners require it.
- Internal vs public RDS/OSS endpoints: region, TLS certs, RAM/STS, routing, and cost.
- ALB/NLB/CLB, load balancer health, connection draining, sticky sessions.
- Latency, MTU, packet loss, bandwidth, and data transfer charges.
- Cross-border/data residency compliance before opening data connections.
- Private CA/KMS/Secrets Manager; credential rotation when service identity changes.

If the new Java app is in Region A while the database remains on-premises, each transaction may add multiple RTTs. **A 20 ms ping does not mean HTTP p95 only increases by 20 ms**: a request may query the DB 10 times sequentially, sharply increasing latency. Real traces are required.

## 22. Identity, Secrets, and Compliance Across the Three Strategies

| Topic | Rehost | Replatform | Refactor |
|---|---|---|---|
| Instance identity | ECS RAM role instead of static AccessKey | Workload identity/SAE role/ACK integration | Identity per service/tenant |
| Secret management | Move passwords out of local files/images | KMS/Secrets Manager/secure volume/env reference | Per-service rotation, secret scoping |
| Network access | VM SG/port hardening | Namespace/network policy/ingress | Zero-trust service-to-service auth |
| TLS | Public HTTPS and backend encryption | Per-hop TLS/mTLS and managed endpoints | Per-service peer identity, authZ |
| Audit | ActionTrail/OS logs | SLS/ARMS/cluster audit | Business event and identity audit |
| Data | Local/stateful backup/restore | RDS/OSS encryption, cross-region plans | Domain data ownership, contract governance |
| Compliance | Host/OS/license checks | Region/managed service feature checks | Threat model per new trust boundary |

Migrating does not mean granting a bot/CI long-lived **AliyunECSFullAccess/AliyunRDSFullAccess** and forgetting it. Use least-privilege RAM roles, separating SMC/DTS/OSS migration operators from application runtime operators. Never write source credentials, DB passwords, KMS keys, or temporary STS tokens into Git/issues/chat logs.

**Sensitive data:** before moving to a new Region/provider, check contracts, data residency, retention, right-to-delete, and logging policies. Encrypt in transit/at rest and verify restores using target identities.

## 23. Java Application Readiness Checklist Before Replatform/Refactor

Issues often exposed when leaving fixed hosts:

| Current State | Impact in SAE/ACK | Required Change |
|---|---|---|
| App stores sessions in RAM | Scaling/rolling updates drop logins | Token/stateless sessions or external store |
| Writes files to `/opt/app/uploads` | Pod/container can be replaced | OSS/NAS/persistent volume per semantics |
| Cron inside every JVM | Scaling replicas causes duplicate runs | Dedicated job, leader election, distributed locking |
| Hardcoded DB IP | Endpoint changes on new RDS target | DNS/config and secret management |
| No readiness probe | Load balancer sends traffic before startup | Actuator readiness + startupProbe |
| No graceful shutdown | In-flight orders cut off during rollout | Shutdown hook, drain, retries/idempotency |
| JVM heap sized for old host | Container OOMKilled or slow GC | Cgroup-aware sizing, memory limits, and load test |
| App sends email/notify on boot | Canary/test creates side effects | Feature flags and sandbox integrations |
| SQL uses vendor-specific functions | Engine/major version upgrade breaks | Dialect tests, integration tests, migration dry run |
| File locks/append on NFS | OSS object API does not substitute directly | Object versioning/append workflow design |
| Static AccessKey in properties | Leaked via image/repo | RAM role/STS/Secrets Manager |
| All services share one DB user | Broad rights, poor audit | Least-privilege service accounts/roles |

**Containerizing does not eliminate capacity planning.** ACK node requests/limits, RDS Hikari connection budgets, ALB metrics, SLS logs, and ARMS tracing directly affect availability and cost.

### 23.1. Spring Boot Profile Configured via Environment

~~~yaml
spring:
  datasource:
    url: "${DB_JDBC_URL}"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  shutdown: graceful

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

This is an **illustrative configuration**; you need secret injection, TLS JDBC, pool timeouts, matching Spring Boot version, actuator dependency, public/private endpoints, and proper security contexts. Never commit a real `DB_PASSWORD` value. A service can use RAM roles for cloud APIs, while RDS JDBC accounts/DB privileges still need an appropriate authentication mechanism; RAM roles do not automatically replace MySQL passwords in all cases.

## 24. Migration Quality: SLIs, SLOs, and Acceptance Criteria

An infrastructure-level migration task that succeeds while the business fails is a failure. Design acceptance across **multiple layers**:

| Layer | Evidence | Example Threshold |
|---|---|---|
| Infrastructure | ECS/Pod/SAE app ready, network/TLS, capacity | Zero Critical resource issues |
| Runtime | JVM startup/GC/heap, error logs, connection pools | OOM=0, pool pending within budget |
| HTTP/API | 5xx, p95/p99, retries, timeouts | p95 increases no more than 20% over baseline |
| Database | DTS lag, row counts/checksums/constraints, slow SQL | Lag < 5s before final freeze per runbook |
| Object storage | File/object counts, checksums, metadata, URLs | 100% critical prefixes verified |
| Security | Least-privilege RAM, CA validation, API permissions | No unapproved public exposure |
| Business | Successful order count, unique payments, invoices, queue events | No lost/duplicated transactions |
| Operations | Alert/backup/restore drills, on-call, cost allocation | Owners receive alerts, restore test PASS |
| Financial | Run-rate/dual-run/traffic fees | Within agreed budget |

Thresholds are **examples**, not mandatory Alibaba Cloud SLOs. With a prior p95 of 250 ms, "no more than 20%" means target p95 ≤ 300 ms on the same route, load window, and valid sample size. If production source was already degraded, you cannot prove the new release is good by absolute SLOs alone; compare relative versions and business outcomes.

### 24.1. Controlled Synthetic Tests

- Use test tenants, dummy data, and dedicated idempotency keys.
- Test login/authorization, order creation, OSS invoice download, order cancellation, and event processing.
- Never trigger real payments or send emails/SMS to real customers.
- Test negative cases: expired tokens, wrong tenant, DB failover, OSS AccessDenied, queue retries.
- Run tests at baseline and after cutover, recording release ID/trace IDs/commit SHA.
- Clean up test data per policy without deleting production objects.

## 25. Zero-Data-Loss Cutover: Single Writer, Snapshot, and Final Sync

A safe cutover plan must clearly identify the **source of truth** and the final point where writes stop.

~~~mermaid
sequenceDiagram
    participant B as Business Clients
    participant S as Source Java/DB
    participant M as DTS/Storage Migration
    participant T as Target Java/RDS/OSS
    B->>S: Live traffic before cutover
    S->>M: Source changes
    M->>T: Full + incremental copies
    Note over S,T: Verify lag and consistency
    B->>S: Quiesce/maintenance; stop new writes
    S->>M: Final transaction/log watermark
    M->>T: Catch up to watermark
    Note over T: Business validation
    B->>T: Redirect traffic / new JDBC / DNS
    Note over T: Target becomes primary writer
~~~

### 25.1. Cutover Checklist

1. Select a maintenance window and a person with **Go/No-Go** authority.
2. Lower DNS TTL beforehand with reasonable lead time, without assuming strict client TTL compliance.
3. Verify target RDS/storage/OSS readiness and sufficient quotas/KMS/roles.
4. Stop/freeze writes at the source, drain workers/cron/consumers, save checkpoints.
5. Wait for DTS incremental lag, object delta copy, and event queues to meet criteria.
6. Run checksums/business invariants for critical scope; resolve discrepancies before opening the target.
7. Switch app config/Secrets/DNS/ALB routing to the target; refresh connection pools.
8. Open writes at the target **once**; ensure the source no longer accepts writes.
9. Observe errors/latency/security/business metrics during the acceptance window.
10. If criteria fail, execute rollback according to what data changed; do not just flip DNS.

### 25.2. Why Dual-Write Is Dangerous

Writing the same transaction to source MySQL and target RDS via two calls does not form an atomic transaction. One call can succeed while the other times out; retries create duplicates or out-of-order writes. Having both DTS incremental sync and app writes on the target also risks **DTS overwriting target data**. Only use dual-write if idempotency/conflict resolution, transactional outbox, and clear orchestration are designed.

## 26. Rollback and Failback Differ Based on Data State

| Incident | Possible Recovery | Points to Note |
|---|---|---|
| Rehost ECS target fails to boot | Route traffic back to source if intact and without diverged state | Do not delete source early |
| New SAE/ACK version errors but DB unchanged | Deploy stable artifact/route traffic back to old | Source/target configs and secrets still valid |
| RDS target migration before opening writes | Declare No-Go, keep source primary | Can retry/re-cutover later |
| RDS target **already received writes** | Requires reverse sync/reconciliation or data restore/compensation | Switching JDBC back to source risks losing new orders |
| OSS target already received uploads | Reverse sync/map object IDs/versions if reverting to source | Signed URLs, metadata/ACL, and event triggers |
| Refactor changed event schema | Old consumers may not understand new events | Backward-compatible contracts and rollback plan |
| Schema migration dropped columns | Cannot undo via `kubectl rollout undo` | Backup/PITR/expand-contract |
| Source and target both active writers | Risks split-brain/data divergence | Fencing and owner decision |

### 26.1. Pre-Rollback Preparation

- Keep old application artifacts/images/VMs and configs/secrets within retention.
- Keep source DB protected/read-only after cutover per policy.
- Define when **traffic-only rollback** works and when **data failback** is mandatory.
- If the new system already sent emails/payments, reconciliation/compensation must handle side effects.
- Do not delete migration checkpoint/tracking tables while a DTS task is running.
- Once DTS/replication stops, failback does not start automatically; a separate task/procedure is needed.
- DTS switchover docs instruct preparing a **reverse incremental migration task** before switching workloads where topology supports it, preserving a return path if the target receives writes. Creating the task, stopping writes, and switching writers must follow a specific runbook rather than running two opposing write streams blindly.
- Set abort thresholds, maximum observation time, and owner/incident escalation.

## 27. Cost: Migration Project Cost vs. Cloud Run-Rate

Comparing strategies cannot look solely at first-hour ECS pricing. Sound TCO:

\[
\mathrm{TCO}_{n} =
C_{\mathrm{migration}}+
\sum_{m=1}^{n}C_{\mathrm{run},m}+
C_{\mathrm{risk}}+
C_{\mathrm{operations}}+
C_{\mathrm{exit}}
\]

Where:

| Line Item | Rehost | Replatform | Refactor |
|---|---|---|---|
| Code change/test effort | Usually low | Medium | High |
| Data migration/cutover | Still required | Usually required | Can be more complex |
| Compute runtime cost | ECS VM + disks/network | SAE/ACK/RDS/OSS/managed add-ons | Architecture-dependent, potentially optimized |
| OS/node/cluster operations | High if self-managed VMs | SAE has minimal host ops; ACK still runs clusters | Many services/contracts require SRE |
| Dual-run window | Project-dependent | Project-dependent | Can span many waves |
| Egress/source cloud fees | Present | Present | Present, especially with repeated data movement |
| Observability/Security | Must be set up | Often broader integration | Per-service logs/traces/mesh costs |
| Exit/lock-in | Minimal architectural shift | Increases depending on managed services | Can be high if using proprietary patterns |

### 27.1. Hypothetical 3-Year Comparison Example

| Option | One-Time Migration | Monthly Run-Rate | Monthly Ops | 36-Month TCO (excl. risk/exit) |
|---|---:|---:|---:|---:|
| Rehost | $12,000 | $3,200 | $1,000 | **$163,200** |
| Replatform | $28,000 | $2,700 | $600 | **$146,800** |
| Refactor | $90,000 | $2,200 | $700 | **$194,400** |

**All figures are hypothetical for this lesson**, not Alibaba Cloud quotes. Formula: TCO = migration + 36 × (run-rate + operations). Replatform is lowest **under these assumptions** despite higher migration fees than rehost; refactoring may be worthwhile if it delivers other business value (release frequency/feature delivery/scale), but cannot be justified on compute savings alone.

TCO risks to monitor: project delays, source egress fees, data transfer, RDS/OSS storage, ALB/NAT/ACK clusters, SLS/ARMS, KMS, DR, labor, licenses, duplicate capacity, and contract termination.

### 27.2. 2026 Warning on CMH/TCO Analysis

The legacy **TCO Analysis** feature in CMH was discontinued on **2026-04-09** per documentation. You can use **Assessment Solution** for supported sources and methods, but verify in the console. Do not budget a project using the old TCO Analysis button or a marketing page that does not reflect current Region/edition pricing.

## 28. Migration Wave Planning and Checkpoints

~~~mermaid
flowchart TD
    DISC["Discovery / CMH / Dependency mapping"] --> CLASS["Classify 3R + hard gates"]
    CLASS --> LAND["Landing zone: RAM / VPC / KMS / SLS / budgets"]
    LAND --> PILOT["Pilot low-risk app & data"]
    PILOT --> VERIFY{"Tests + rollback drill"}
    VERIFY -->|"Fail"| FIX["Fix assumptions / replan"]
    FIX --> PILOT
    VERIFY -->|"Pass"| W1["Wave 1: Stateless APIs"]
    W1 --> W2["Wave 2: RDS / OSS / integrations"]
    W2 --> W3["Wave 3: Critical services"]
    W3 --> MOD["Post-migration replatform/refactor roadmap"]
    MOD --> RET["Retire source after acceptance + retention"]
~~~

Concrete sequencing must rely on the dependency graph rather than always moving APIs before DBs. If an API on Alibaba Cloud hits high RTT to an on-prem DB, you may move RDS first and let the legacy app access it briefly over a hybrid network. If DB migration is riskiest, run rehearsals and schema compatibility checks before shifting any traffic.

### 28.1. Mandatory Stop Gates

- **Pre-wave:** complete owners, backups, security/compliance, target topology, costs, rollback, change window.
- **Post-infrastructure:** network/TLS/identity/logs/monitoring operational.
- **Post-data-copy:** checksums, DTS lag, object counts/metadata, DB access.
- **Pre-cutover:** quiesce, final sync, downstream partner notifications, Go/No-Go.
- **Post-cutover:** technical/business acceptance, observation window, and incident response.
- **Post-retirement:** access revocation, licenses, snapshot retention, SLS logs, budgets, and updated asset inventory.

## 29. Case Study: Which Option Should a Java Ordering System Choose?

**Hypothetical baseline:** a retail company runs a Spring Boot 2.x Java 11 monolith on 4 VMs; self-managed MySQL 5.7 at 700 GiB; invoices uploaded to NFS; payment gateway, email, summary cron, and 2 supporting services. Data center lease expires in 4 months. Targets: max downtime 45 minutes, RPO 5 minutes, create-order p95 SLO ≤ 400 ms, and reduced server management effort.

### 29.1. Option A — Rehost Everything to ECS

**Pros:** minimal code/DB schema edits, straightforward SMC rehearsals, meets deadline if OS/disks/network are compatible.

**Cons:** still operates self-managed MySQL, NFS, cron, OS patching/HA; hard to meet 5-minute RPO by copying server images alone. Database sync and backups must be planned separately; moving 700 GiB at once over a narrow link can exceed the maintenance window.

**Assessment:** viable as a **minimum fallback** if the deadline is top priority, but does not solve long-term operational reduction goals.

### 29.2. Option B — Two-Wave Replatform

**Wave 1:** build landing zone, compatible RDS MySQL, OSS/NAS per use case, DTS full+incremental, test from existing VMs over hybrid connectivity (requires acceptable latency). **Wave 2:** containerize Spring Boot, deploy to **SAE or ACK** per ops capability, shift traffic via ALB/DNS, externalize sessions/secrets and cron.

**Pros:** cuts DB/OS toil, keeps core business logic intact, can meet the deadline with good rehearsals.

**Cons:** requires changing file APIs if moving from NFS to OSS, plus health/config/DB driver and connection pooling updates; DTS/OSS migration needs time, egress budget, and thorough testing.

**Assessment:** usually a strong **pilot** candidate when the team lacks time to rewrite business logic before exiting the data center.

### 29.3. Option C — Refactor the Entire System Before Migration

Split Order, Payment, Billing, and Inventory into separate services, each with its own DB, event bus, saga, and API gateway.

**Pros:** scales/deploys per business capability, improves long-term agility.

**Cons:** splitting a 700 GiB database, event ordering/idempotency, payment side effects, contracts, test coverage, and team ops. A 4-month deadline faces major risk.

**Assessment:** **defer a big-bang refactor**; start modularizing and extracting one capability at a time after replatforming, e.g., Notification/Reporting before Payment.

### 29.4. Case Study Conclusion

Recommend a **controlled replatform**, keep **rehost as backup** for incompatible specialized workloads, and place **incremental refactoring** on a 6–18 month roadmap. This decision rests strictly on the case study assumptions; if the 4 VMs run Windows with SMC restrictions, the team cannot operate containers, or real RPO fails, revise the plan.

## 30. Calculating Transfer Time and RPO Requirements

### 30.1. Full Data Copy Over a 300 Mbps Link

Assume MySQL + files total 700 GiB actual data, physical bandwidth is 300 Mbps, and effective transfer efficiency is 65%:

\[
T_{\mathrm{transfer}}\approx
\frac{700\times 2^{30}\times8}{300\times 10^6\times0.65}
\approx 30{,}834\ \mathrm{s}
\approx 8.56\ \mathrm{hours}
\]

This is a **theoretical estimate**, excluding source snapshots, queries, retries, scanning, DDL, target indexing, catch-up, and validation. If source data grows at 8 GiB/hour and target incremental copy throughput is 12 GiB/hour, backlog shrinks as incremental sync catches up; if write rate exceeds throughput, lag grows.

**Conclusion:** a 45-minute maintenance window cannot copy a full 700 GiB. Initial copy must happen **before** maintenance, followed by incremental sync and quiescing writes only during the final window. If SLA/RPO cannot be met, increase capacity or change migration architecture.

### 30.2. "5-Minute RPO" Means a Recoverable Data Point

RPO is not guaranteed simply because DTS shows lag < 5s at one instant. You need:
- Log/binlog continuity, checkpoints, source write consistency.
- Target restore points and actual business record comparison.
- If failing back after target writes, appropriate reverse sync/backups.
- Do not treat object uploads and DB changes as one atomic unit: reconciliation between RDS and OSS must be designed.

## 31. Troubleshooting by Strategy

| Symptom | Likely Cause | Action |
|---|---|---|
| SMC source import fails | Access/firewall/endpoints/unsupported OS | Check version/Region/ports and supported methods |
| Windows SMC outside mainland cannot migrate | Post-2025-11-30 restriction | Design an alternative approach; do not force old clients |
| ECS target boots but Java won't start | OS/lib/JDK/license/systemd mismatch | Check logs, environment, network, and secrets |
| Slow SMC copy | Disk read, network bandwidth/RTT, snapshot overhead | Measure throughput, switch to VPC route/change window |
| SAE JAR deploy fails | JDK/runtime/command/namespace/network | Check edition/runtime and startup logs |
| ACK Pod CrashLoop | OOM, missing env, image, incompatible base OS | Events, logs, requests/limits, health probes |
| ACK Ready but API errors | Overly shallow probe, DB/OSS/TLS/permissions | E2E business tests, traces, negative cases |
| Slow DTS full copy | Large row count, no PK, source/target load | Monitoring, compatible indexes, throttling |
| DTS incremental lag grows | Heavy write rate, slow bandwidth/target DB | Scale capacity/reduce load; do not cut over |
| DTS target data altered | App wrote to target during DTS sync | Restore ownership, stop conflicting writes |
| Missing OSS objects after migration | Prefix/filter, overwrite, source mutation, metadata | Counts/hashes/version IDs, delta copy |
| API from ACK to on-prem is slow | RTT/route/DNS/SG, chatty DB calls | Trace, migrate data closer to compute |
| Auth/TLS failure after cutover | CA/SAN/identity/secret/IP allowlist | Fix host/trust chain/RAM role/partner rules |
| Code rollback fails to fix DB issue | Schema/data already changed | Data restore/compensation/reverse sync |
| Bill spikes despite deleting old VMs | Leftover snapshots/EIP/NAT/OSS/RDS/dual-run | Cost Analysis/asset inventory/cleanup approval |

Never "fix" `PKIX path building failed` with `trust-all` or bypassing TLS verification. Never fix a data migration incident by dropping target tables without backups/owner permission.

## 32. Lab Exercise: Classifying and Testing All Three Options in a Sandbox

**Objective:** select a strategy for a Java service with an HTTP API, MySQL, an uploads folder, and a cron task; practice in an **authorized sandbox** with **dummy data**, without migrating or deleting production servers/databases.

### Part A — Discovery and Decision

1. Create an inventory: CPU/memory/disk/OS/JDK/Java version, MySQL version/size, files, dependencies, service accounts.
2. Draw a dependency map and flag local sessions/cron/files/hardcoded IPs.
3. Define hypothetical RPO/RTO, downtime window, business SLO, data residency, and budget.
4. Score the weighted 3R matrix from Section 8, documenting rationale for each score.
5. Identify knockout constraints and items requiring pre-testing.

### Part B — Rehost Simulation

1. Use a supported Linux sandbox VM and configure source credentials/ports per SMC docs.
2. Run an SMC migration drill and plan full/incremental migration if supported by the account/Region.
3. Launch a small target ECS or simulate the runbook if lacking quota; check boot and the Java service.
4. Compare filesystem mounts/JDK/systemd/cron/configs/latency/logs before and after.
5. Document what is **not handled automatically**: DB transactions, shared storage, permissions, backups.

### Part C — Replatform Sandbox

1. Build the Spring Boot JAR, run unit/integration tests, pick a Java runtime for SAE or build an OCI image for ACK.
2. Move hardcoded config/secrets to env/secret references.
3. Create a sandbox RDS or use a securely connected mock DB; practice a DTS precheck/dry run where possible.
4. Migrate dummy files to OSS and update code to handle object upload/download with proper semantics.
5. Enable readiness, SLS structured logs, ARMS/tracing, verify authorization and resource limits.
6. Set up routing/canary and measure business outcomes; note hidden operational costs.

### Part D — Small Refactor Instead of Rewrite

1. Extract `notification` or `invoice metadata` from the monolith via API/async event.
2. Design data ownership and event contract; test duplicate/retry/out-of-order messages.
3. Implement a transactional outbox/inbox or specify it accurately if the lab lacks a broker.
4. Configure strangler routing on ingress/gateway and canary a test cohort.
5. Prove traffic can revert to the monolith **without writing duplicate data**.

### Part E — Report and Cleanup

Deliverables include:

- Inventory, dependency graph, and three architecture proposals.
- Weighted matrix, hard constraints, rationale, and 3-year TCO.
- Rehost SMC/VM drill evidence, replatform deploy smoke tests, refactor API/event contracts.
- DB full+incremental plan and OSS delta copy plan.
- Cutover/rollback/failback, RPO/RTO, and business acceptance.
- IAM/TLS/KMS/secret/security verification, observability/cost.
- Sandbox cleanup with explicit IDs; **never delete real sources without owner/retention approval**.

**Pass criteria:** justified/quantified choices, migration tools within scope, no confusion among the 3Rs, tested data consistency, and a rollback plan accounting for post-cutover writes.

## 33. Acceptance Test Matrix

| ID | Condition | Expected Evidence |
|---|---|---|
| M01 | Stateless app, tight deadline | Rehost/replatform evaluated against risk/deadline |
| M02 | EOL app OS with critical vulnerabilities | Direct rehost cannot pass security gate |
| M03 | VM running multiple services with hidden dependencies | Inventory/process map uncovers them |
| M04 | Windows SMC outside Mainland China | Aware of post-2025-11-30 migration restriction |
| M05 | SMC drill reports critical warning | Not ignored; fixed and retested |
| M06 | ECS target boots successfully but DB fails | Migration has not PASSED |
| M07 | SMC migration task succeeds but systemd/cron is wrong | Runtime acceptance FAILS |
| M08 | Spring Boot JAR → SAE | Runtime/JDK/health/networking verified |
| M09 | Container → ACK with local file state | Requires OSS/NAS/PV, not just a Dockerfile |
| M10 | ACK readiness PASSES but order API is broken | Business acceptance FAILS |
| M11 | App uses old IP registry | Discovery/routing fixed before cutover |
| M12 | Cron runs on multiple replicas | Duplicate execution detected |
| M13 | DTS full-only copy while source keeps writing | Data consistency fails |
| M14 | DTS schema/full/incremental | Precheck, lag, and final watermark captured |
| M15 | DTS target receives app writes while task runs | Conflict/overwrite risk detected |
| M16 | DTS lag exceeds threshold | Cutover blocked |
| M17 | OSS migration omits prefix | Object validation catches missing items |
| M18 | OSS destination has matching keys and overwrite enabled | Warning raised before execution |
| M19 | OSS files need atomic rename | OSS not treated like POSIX NFS |
| M20 | Java runtime differs in OS/libc/JDK | Build and integration tests catch incompatibility |
| M21 | New platform uses static admin AccessKey | Security gate FAILS |
| M22 | TLS SAN/CA mismatch | Certificate verification not disabled |
| M23 | New RDS endpoint, Hikari JDBC holds old connections | Pool/reload/cutover tested |
| M24 | Refactor splits Billing but same table stays writable | Design review flags data ownership conflict |
| M25 | Outbox event redelivered | Idempotent consumer prevents duplicate charge |
| M26 | Canary shadow request creates payment | Test blocks real side effects |
| M27 | Target received new writes, rollback needed | Reverse sync/reconciliation used, not just DNS |
| M28 | Source and target simultaneously active writers | Fencing prevents split-brain |
| M29 | Migration increases app p95 by 30% | Fails illustrative 20% threshold |
| M30 | App restored from RDS but OSS invoice missing | Cross-service consistency FAILS |
| M31 | Missing image digest/secret in DR Region | Recovery test FAILS |
| M32 | Cost model only counts ECS fees | TCO incomplete without DB/traffic/ops |
| M33 | Legacy CMH TCO Analysis menu | Do not use instructions discontinued 2026-04-09 |
| M34 | Cross-check CMH migration group against server list | Business/application ownership preserved |
| M35 | Cleanup source right after smoke test PASSES | Retention/rollback approval gate BLOCKS |
| M36 | Full refactor before 4-month deadline | Must justify capability/risk, not assume optimal |

## 34. Pre-Go-Live Checklist

- [ ] Business owner, sponsor, SRE, DBA, security, finance, and migration lead assigned.
- [ ] 3Rs classified per workload; retain/retire/repurchase still considered.
- [ ] Surveyed OS/JDK, processes, files, DB, messages, third-party callbacks, and latency.
- [ ] Dependency map grouped by business migration group, not just VM inventory.
- [ ] Checked product/Region/OS restrictions for SMC, SAE, ACK, DTS, and OSS migration.
- [ ] Discontinued CMH TCO Analysis not used; cost assessment backed by valid data sources.
- [ ] VPC/CIDR/routing/DNS/Express Connect/VPN/SG/NACL/ALB tested.
- [ ] Secrets/RAM roles/KMS/TLS/CA/data residency approved and tested.
- [ ] Restore-tested backups, baseline RPO/RTO, and business consistency verified.
- [ ] DTS schema/full/incremental and source/target writer ownership defined.
- [ ] OSS migration verified for object counts, hashes/metadata/versioning/delta.
- [ ] No hardcoded local files/sessions/cron/IPs blocking replatform.
- [ ] JDK/container/SAE edition/runtime and RDS/OSS SDK compatibility evidenced.
- [ ] CI/CD build artifacts immutable, security scanned, rollback artifacts retained.
- [ ] ARMS/SLS/CloudMonitor logs/traces/SLIs and alert owners operational.
- [ ] Performance baseline p95/p99, throughput, DB pool, queue lag, and budgets established.
- [ ] Migration wave/pilot, change window, Go/No-Go criteria, and rollback decision owner defined.
- [ ] No dual-write performed without a consistency design.
- [ ] Rollback plan covers post-target writes, not merely "source still exists."
- [ ] Post-cutover acceptance covers technical/business/security/cost checks.
- [ ] Source decommission waits for retention/backup/owner approval.
- [ ] Roadmap exists to address technical debt/replatform/refactor after rehost, if applicable.

## 35. Self-Check Questions

1. At what layers does rehost differ from replatform and refactor?
2. Why does putting a Java monolith in a container not automatically make it microservices?
3. When are retain or retire more beneficial than refactor?
4. What inventory data matters besides a list of IPs/VMs?
5. What is a CMH migration group, and does CMH directly transfer the entire database?
6. Why should CMH TCO Analysis not be taught as an active feature in late 2026?
7. What does SMC full/incremental migration do, and why are application checks still needed?
8. What is the post-2025 SMC limitation for Windows destinations outside Mainland China?
9. Rehost can help meet deadlines, but what technical debt does it keep?
10. Why are local sessions/cron/NFS obstacles when replatforming to SAE/ACK?
11. How do SAE and ACK differ in management/runtime responsibilities?
12. When should a team pick SAE over ACK?
13. Does SMC containerized migration automatically resolve data/state assumptions?
14. Why does refactoring into many services complicate data transactions?
15. What problems do transactional outbox/inbox solve?
16. How does the strangler pattern reduce risk compared to a big-bang rewrite?
17. Why is shadow traffic that creates payments/orders dangerous?
18. How do DTS schema/full/incremental differ in the data they handle?
19. If the source keeps receiving writes and DTS only runs full migration, will the target have complete data?
20. Why should the app not write to the target DB while DTS is still syncing?
21. How does OSS object storage differ in semantics from a POSIX filesystem and NFS?
22. When can Data Online Migration overwrite target objects?
23. Why is migration RTO not equal to DNS switch time?
24. Is a 5-minute RPO automatically met just because network bandwidth is high?
25. Why does a client–ALB HTTPS connection not prove the backend hop is encrypted?
26. What factors must be included in TCO besides VM compute?
27. Why can deleting the source RDS right after cutover destroy failback capability?
28. If the target received writes after cutover and needs rollback, what actions are required?
29. In the case study of 4 VMs + 700 GiB MySQL + 4-month deadline, why can wave-based replatform be more sensible than a big-bang refactor?
30. A migration task shows Completed, yet duplicate orders appear; what status should you report?

## 36. Official References

The documents below were cross-checked against information published in 2026. **Always verify Region, edition, OS support, source/destination topology, and API/console version** for real environments. URLs are provided for learners to look up criteria and procedures; not every feature is available in every account.

### CMH: Discovery and Orchestration

- [Alibaba Cloud — What is Cloud Migration Hub?](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/product-overview/what-is-cmh) — resource discovery, planning, and migration management.
- [Cloud Migration Hub — Terms](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/product-overview/terms) — resources, migration groups, tasks, and CMH-linked tools.
- [Cloud Migration Hub — Create a migration plan](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/create-a-migration-plan) — grouping, source/destination scenarios, and progress.
- [Cloud Migration Hub — Migration tools](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/migration-tools) — SMC, DTS, and other tools.
- [Cloud Migration Hub — TCO analysis (discontinued 2026-04-09)](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/tco-analysis) — notice of discontinued feature.
- [Cloud Migration Hub — Assessment solution](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/cloud-migration-solution) — specific source/method scope and assessment report.

### Rehost/SMC and Containerization

- [Server Migration Center — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) — import, drills, full/incremental sync, cost, limits.
- [SMC — Migrate servers to ECS](https://www.alibabacloud.com/help/en/smc/user-guide/migrate-the-source-server-to-the-ecs-instance) — prerequisites, migration modes, Windows Region limitation.
- [SMC — Preparing for server migration](https://www.alibabacloud.com/help/en/smc/user-guide/preparing-for-server-migration) — Internet/VPC connectivity, security, and migration prerequisites.
- [SMC — Migration FAQ](https://www.alibabacloud.com/help/en/smc/support/faq) — pricing, snapshots/disks, and troubleshooting.
- [SMC/ACK — Containerized migration for servers and applications](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/migrate-source-servers-to-container-registry) — machine/application mode → ACR/ACK.

### Replatform with SAE/ACK

- [SAE — Application hosting overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — JAR/WAR/image deployments and managed runtime.
- [SAE — Deploy a Java application](https://www.alibabacloud.com/help/en/sae/deploy-java-applications-by-using-a-jar-package) — Java runtime, editions, health checks, secrets/config.
- [SAE — Smoothly migrate Spring Cloud applications](https://www.alibabacloud.com/help/en/sae/smoothly-migrate-spring-cloud-applications-to-sae) — dual registration/dual subscription, compatibility prerequisites.
- [ACK — Manage applications](https://www.alibabacloud.com/help/en/ack/manage-applications) — deployment state and Git/template sources.
- [Spring Boot — Actuator health / Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — liveness/readiness, graceful runtime integration.

### DTS, Data Migration, and Cutover

- [DTS — What is DTS?](https://www.alibabacloud.com/help/en/dts/product-overview/what-is-dts) — schema/full/incremental, migration/synchronization.
- [DTS — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios) — supported engine/version pairs.
- [DTS — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task) — prechecks, progress, switchover, and rollback planning.
- [DTS — Workload switchover](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1) — freeze source writes, lag validation, switchover and rollback.
- [DTS — Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) — target conflict/overwrite and consistency risks.
- [DTS — Data synchronization and migration share a source](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source) — do not write to target during DTS sync.

### OSS/Object Storage Migration

- [Data Online Migration — Background information](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/background-information-for-migration-to-oss) — external object storage/files/inventory → OSS.
- [Data Online Migration — Implementation](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/migrate-data-to-oss) — bandwidth, permissions, overwrites, and validation.
- [OSS — Data migration overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-migration-overview) — ossutil/SRR/CRR/online migration by source.
- [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/) — async object replication, latency and policy.

**Takeaway:** **Rehost** is an option to leave source servers quickly with minimal code edits, while carrying legacy burdens forward. **Replatform** swaps the runtime and data layers for managed services like SAE/ACK/RDS/OSS to reduce operational toil, but requires config/state/health edits and integration testing. **Refactor** changes domain/data contracts and has potential to raise agility, at the cost of higher time and risk. Choose per workload using **inventory, constraints, weighted matrices, TCO, and acceptance tests**; split migration into waves with full/incremental data copy, controlled cutover, **a single writer**, and a real rollback plan once data has changed.
