# Assessing Applications That Do Not Fit the Selected Orchestration Mechanism

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, Kubernetes helps deploy workloads declaratively via desired state, self-healing, cluster scheduling, and load-based scaling. However, not every existing application is suitable to drop straight into containers or run under a given orchestrator. An application may rely on fixed IP addresses, write data to local disk, require special kernel privileges, store sessions in memory, or demand a single continuously running server. Simply packaging such an application into an image without evaluating these constraints can introduce new failure points and reduce reliability.

A suitability assessment determines which applications can deploy directly, which need adjustments, which need re-architecting, and which should remain where they are or be replaced. Kubernetes serves as the reference platform in this lesson; the criteria also apply to similar container orchestrators, though exact capabilities of the chosen platform must be verified.

## 1. Purpose of the Assessment

A pre-migration application assessment needs to answer:

- Can the application run in a container on a supported runtime and operating system?
- Which services, devices, network addresses, filesystems, or local state does it depend on?
- Can the workload be started, stopped, replaced, and scaled across multiple replicas safely?
- Can data be stored, backed up, restored, and migrated within acceptable RPO/RTO?
- Can the orchestrator meet latency, throughput, availability, and scaling requirements?
- Do security, compliance, licensing, and access controls fit?
- Can the team build, deploy, observe, troubleshoot, and upgrade the application post-migration?
- Do total costs and operational benefits make sense compared to keeping the current platform?

The outcome is not just a score. Each application needs a decision, prerequisites, remaining risks, an owner, a remediation plan, and test evidence.

## 2. Defining the Right Application Scope

Before assessing, define the migration unit. A business system may combine a frontend, API, workers, schedulers, databases, caches, message brokers, file shares, and integration services. Do not lump everything under one "application" entry when individual components have distinct traits and suitability.

Decompose into components:

| Component | Role | Key Questions |
|---|---|---|
| Web/API | Accepts requests from users or other systems | Is it stateless? Can it run multiple replicas? |
| Worker/consumer | Processes messages or background jobs | Does it have retries, idempotency, and graceful shutdown? |
| Scheduler/batch | Runs scheduled or batch jobs | Can it use Jobs/CronJobs and prevent duplicate runs? |
| Database | Stores transactional state | What are its latency, durability, quorum, and backup needs? |
| Cache/session store | Holds temporary data or sessions | Can it be externalized and tolerate cache misses? |
| File service | Manages files and objects | Is data on local disk, shared filesystem, or object storage? |
| Integration adapter | Connects external systems | Does it rely on special IPs, protocols, certificates, or firewalls? |
| Agent/daemon | Interacts with nodes or devices | Does it need host access, kernel capabilities, or elevated privileges? |

Different components can follow different strategies. For instance, an API may move to Kubernetes first, the database stays on a managed service, and batch workers migrate after adding idempotency.

## 3. Gathering Inventory and Evidence

Do not assess based solely on interviews or stale architecture diagrams. Collect evidence from runtime environments, configurations, monitoring, CMDBs, source repositories, tickets, and operators.

Minimal inventory:

- Service name, business owner, technical owner, and criticality.
- Current environment, instance count, OS, architecture, and runtime.
- Language, framework, versions, middleware, and dependencies.
- CPU, memory, disk IOPS, network throughput, and peak usage.
- Ports, protocols, DNS, IP allowlists, certificates, and outbound connections.
- Data, databases, file shares, local disks, and backups.
- Startup, shutdown, health checks, scheduled tasks, and batch windows.
- Authentication, authorization, secrets, certificates, and OS permissions.
- SLO/SLA, RTO, RPO, maintenance windows, and licensing.
- Build, deploy, rollback, monitoring, and incident response processes.

Prefer metrics spanning a full business cycle, including peaks, batch runs, month-end, or seasonal spikes. An off-peak usage snapshot is insufficient for sizing workloads.

## 4. Classifying Workload Types

| Workload Type | Characteristics | Fit for Kubernetes |
|---|---|---|
| Stateless HTTP/API | Stores no durable session state in process | Usually high if runtime and networking are compatible |
| Background worker | Processes queues, scales with backlog | High with proper retries, idempotency, and shutdown |
| Scheduled batch | Runs on schedule, exits on completion | High if packageable as Job/CronJob |
| Stateful service | Retains data or stable identity | Can fit with clear storage, recovery, and operations |
| Database | Needs durability, replication, backups, steady latency | Depends on engine, operator, storage, and DBA/SRE skill |
| Singleton/legacy service | Supports only one instance or holds local state | Needs redesign or strict placement/leader control |
| Node agent | Needs kernel, device, or host filesystem access | Fits only with tightly controlled special privileges and scope |
| GUI/desktop service | Depends on display, user interaction, or desktop sessions | Typically ill-suited to standard server container models |

These are initial assessments, not absolutes. A database can run well on Kubernetes given a mature operator and skilled team; an API that appears stateless can still break if it writes local files or keeps in-memory sessions.

## 5. Operating System and Runtime Compatibility

Verify the application runs on OS images and container runtimes supported by the cluster:

- Linux/Windows versions and CPU architecture.
- Native libraries, shared libraries, and runtime dependencies.
- Kernel features, syscalls, cgroups, and namespace requirements.
- System services, init scripts, process supervisors, and daemons.
- Fonts, locales, timezones, certificate stores, and OS packages.
- Drivers, GPUs, USB, serial ports, hardware dongles, or specialized hardware.
- Licenses tied to hostnames, MAC addresses, disk serials, or machine fingerprints.

Containers share the node kernel. An application needing a custom kernel module or missing node driver cannot run merely by adding packages to an image. If Windows containers are required, check Windows node pools, host/container version compatibility, and feature differences relative to Linux.

Red flags needing deep investigation:

- Application requires privileged mode or host filesystem mounts.
- Uses `hostNetwork`, `hostPID`, `hostIPC`, or raw sockets.
- Installs kernel modules or modifies host `sysctl` settings.
- Depends on a fixed MAC address, serial number, or disk path.
- Launches multiple unmanaged daemons in the same container.
- Requires a GUI, desktop session, or direct device access.

Do not treat privileged containers as a default fix for compatibility problems. Identify exact required capabilities, alternatives, and security risks before granting elevated access.

## 6. Process Model and Container Lifecycle

Containers are built around a primary foreground process. When the primary process exits, the container exits. Legacy applications may assume long-lived servers managed by `systemd`, Windows Service Manager, or an init system.

Check:

- Does the main process run in the foreground and return meaningful exit codes?
- Can it receive `SIGTERM` or the corresponding stop signal?
- Does it stop accepting new requests/jobs before exiting?
- Does it complete in-flight requests, flush buffers, and close connections?
- Does startup depend on starting multiple services in sequence on one machine?
- Does it self-daemonize/fork, causing the container runtime to lose track of the main process?
- Does shutdown finish within the termination grace period?

If one machine currently runs a web server, scheduler, and worker in one process group, consider splitting them into separate workloads. Separation allows independent scaling and restarts, though dependencies and transactions across components must be evaluated.

## 7. Multi-Replica Capability

Kubernetes can run multiple Pods from one workload controller. Horizontal scaling is safe only when multiple instances can operate concurrently without duplicate writes or conflicts.

Ask:

- Can two instances process requests or jobs concurrently?
- Are user sessions stored in process memory?
- Are there file locks, singleton schedulers, or leader elections?
- Can queue partitions, consumer groups, or distributed locks be used?
- Do retries create duplicate IDs, transactions, or side effects?
- Does processing require strict ordering or a single active instance?
- When a replica is replaced, is in-flight work recovered?

If multi-replica execution is not yet safe, you can temporarily run a single replica with a suitable rollout strategy. However, one replica does not provide high availability; Pod restarts or node failures will still cause downtime. Explicitly document whether this limit is acceptable or must be fixed before production.

## 8. State in Memory, Local Disk, and External Services

Classify every type of state:

| State Location | Examples | Risk on Pod Replacement | Handling Approach |
|---|---|---|---|
| Process memory | Sessions, cache, locks | Lost on restart or reschedule | Externalize or accept regeneration |
| Container writable layer | Uploaded files, temp reports | Lost when container is replaced | Use volumes/object storage or controlled ephemeral storage |
| `emptyDir` | Scratch files, temporary cache | Lost when Pod is removed from node | Use only for regenerable data |
| `hostPath` | Files on the node | Tied to specific node with security risks | Replace with PVC/object storage or managed node service |
| PersistentVolume | Database/file data | Needs attach, mount, backup, and recovery | Pick CSI/storage class per workload |
| External database/cache | Transactions, sessions, cache | Depends on out-of-cluster service | Design connectivity, failover, and backups |
| Object storage | Media, archives, backups | Depends on network and IAM | Use APIs, short-lived credentials, and lifecycle policies |

Never store persistent data in the container writable layer. Container images should remain immutable; data that must survive Pod replacement belongs in storage with a clear lifecycle and backup plan.

## 9. Assessing Databases and Stateful Workloads

For databases, evaluate:

- Engine/version and container support.
- IOPS, throughput, latency, and storage durability.
- Replication, quorum, leader election, and failover.
- Backups, point-in-time recovery, and restore drills.
- Volume access modes, topology, resizing, and snapshot support.
- Encryption at rest/in transit and key management.
- Upgrades, schema migrations, and compatibility.
- DBA/SRE on-call coverage and corruption-handling procedures.

A StatefulSet preserves Pod identity and ordinals, yet does not automatically make a database highly available. A PVC preserves a volume across Pod lifecycles, yet does not replace backups. Operators can automate lifecycle tasks, though they must be tested against your exact database version and storage backend.

If a managed database already satisfies SLOs at reasonable cost, keeping the database outside the cluster may be the better option. Migrating an application does not force migrating every dependency simultaneously.

## 10. Assessing Filesystem and Storage Semantics

Applications may depend on filesystem traits not provided uniformly across all CSI backends:

- POSIX permissions, ownership, symlinks, and file locking.
- Case sensitivity and path lengths.
- Atomic renames, `fsync`, and durability guarantees.
- `ReadWriteOnce`, `ReadWriteMany`, or `ReadOnlyMany` modes.
- Shared filesystems and concurrent writers.
- File watchers/`inotify` and open file descriptor limits.
- Large file sizes, file counts, and directory metadata overhead.
- Snapshot consistency and restore speeds.

Verify storage classes, CSI drivers, topology, access modes, expansion, snapshots, and backups. Never assume a successful volume mount guarantees identical filesystem semantics to local disks.

If multiple replicas require a shared writable filesystem, test concurrency and file locking on the actual storage backend. If high throughput or low latency is required, benchmark with production-like workloads.

## 11. Assessing Networking and Service Discovery

Legacy applications may depend on static IP addresses, hostnames, DNS suffixes, broadcast traffic, or source-IP-based firewall rules. In Kubernetes, Pod IPs change when Pods are recreated; Services provide stabler endpoints for most applications.

Inventory:

- Inbound/outbound ports and TCP/UDP protocols.
- DNS names, search domains, TTLs, and DNS caching.
- Static IPs, source IP allowlists, and IP-based licenses.
- Firewalls, NAT, proxies, and egress routes.
- TLS certificates, mutual TLS, and trust stores.
- L4/L7 load balancers, ingress/gateways, and session affinity.
- Broadcast, multicast, raw sockets, and uncommon protocols.
- Connectivity to external systems, on-premises networks, or multiple regions.

Key questions:

- Can the application call dependencies by DNS/service name instead of Pod IP?
- Do external systems accept egress gateway/NAT source IPs?
- Must original client IPs be preserved for auditing or policy?
- Do connection pools handle endpoint changes and reconnect cleanly?
- Do overly long DNS cache TTLs pin the application to stale addresses?
- Does the CNI support NetworkPolicy and required network features?

Do not assume cluster Services solve all networking needs. Egress flows, source NAT, load balancers, ingress, DNS, and network policies must be tested against the real topology.

## 12. Dependency Mapping and Startup Ordering

Diagram dependencies between the application and related systems:

~~~~mermaid
flowchart TD
    U[User or upstream system] --> G[Ingress / API Gateway]
    G --> A[Application API]
    A --> C[Cache]
    A --> D[Database]
    A --> Q[Message broker]
    Q --> W[Background worker]
    W --> D
    W --> O[Object storage]
    A --> I[Identity provider]
    W --> X[External partner API]
~~~~

For each dependency, record:

- Owner and environment of the dependency.
- Protocol, endpoint, authentication, and certificates.
- Latency and availability requirements.
- Timeouts, retries, circuit breakers, and backoff.
- Quotas/rate limits and connection limits.
- Data contracts and version compatibility.
- Health verification and recovery procedures.

Kubernetes does not guarantee dependencies start in a fixed sequence. Applications need bounded retries, timeouts, and graceful handling when dependencies are unavailable. Init containers can wait on a precondition before starting, but should not become infinite wait loops that stall Pods.

## 13. Configuration and Secrets

Orchestrator-ready applications separate configuration from images:

- Environment-specific endpoints and feature flags vary cleanly.
- ConfigMaps store non-sensitive settings.
- Secrets or external secret managers handle credentials/certificates.
- Passwords, tokens, or private keys are never baked into images.
- How the app reads configuration—env vars, mounted files, or config APIs—is identified.
- Whether config changes require Pod restarts or support safe reloading is known.

Check whether the application hardcodes hostnames, file paths, credentials, or environment-specific values. If so, externalize them before promoting across dev, staging, and production.

For Secret rotation, the application must either reload credentials or undergo controlled rollouts. Never store Secret values in logs, annotations, image labels, or release metadata.

## 14. Resource Profiles and Schedulability

Gather CPU, memory, ephemeral storage, network, and specialized resource metrics:

- Baseline CPU, peaks, and burst durations.
- Memory resident set, heap, native memory, and post-GC peaks.
- Disk IOPS, throughput, ephemeral storage, and log volume.
- Maximum Pods, file descriptors, and thread counts.
- GPUs, huge pages, device plugins, or accelerators.
- Startup duration, image size, and pull times.

The Kubernetes scheduler primarily uses requests when placing Pods. Too low a request risks node overcommit; too high causes Pending Pods and wasted capacity. Low memory limits risk OOMKilled; tight CPU limits risk throttling.

Profile and load-test before setting requests/limits. Do not use average CPU/memory usage as requests when bursts or batch peaks occur. Account for sidecars, init containers, DaemonSets, system reservations, and headroom.

## 15. Scaling and Concurrency

HPA can adjust replicas using CPU, memory, or custom/external metrics if a metrics pipeline exists. However, adding replicas only works when both the application and its dependencies handle higher concurrency.

Assess:

- Throughput per replica and saturation points.
- Connection pools to databases/caches.
- Queue consumer concurrency and partition counts.
- External API rate limits.
- Shared locks and singleton jobs.
- Session affinity and cache locality.
- Cold starts and warm-up times.
- Ability to scale down without dropping active work.

If a database supports only 100 connections and each Pod opens 30, HPA scaling from 3 to 10 replicas can overload the database. Model connection budgets across maximum replicas and cap scaling appropriately.

## 16. Resilience and Error Handling

Applications must tolerate Pod or node replacements:

- Requests enforce explicit timeouts.
- Retries are bounded with backoff and jitter.
- Side-effecting operations use idempotency keys or deduplication.
- Workers handle messages with ack/retry/dead-letter flows.
- Connections reconnect automatically when endpoints change.
- No reliance on local memory for state that must survive restarts.
- Graceful shutdown and `SIGTERM` handling exist.
- Supports multiple replicas or documents explicit singleton limits.

Kubernetes restart policies and self-healing cannot fix logic bugs, corrupted data, or dependency outages. If an app crashes repeatedly, kubelet restarts it yet the service stays down. Design retries and recovery inside the application.

## 17. Health Checks and Observability

A well-suited application exposes meaningful health signals:

- Startup probe: gives the app time to initialize.
- Readiness probe: indicates whether the Pod can take traffic.
- Liveness probe: detects stuck processes requiring a restart.
- Metrics: throughput, latency, error rates, queue depth, and saturation.
- Logs: structured, timestamped, with correlation IDs.
- Traces: link requests across services and dependencies.

Do not blindly check all external dependencies in liveness probes. A transient database blip could trigger a restart storm across all Pods. Readiness can reflect traffic-serving capability, while liveness should focus on process health requiring restarts.

If an application lacks health endpoints, add them or build an appropriate health-check adapter. Probes need timeouts, periods, thresholds, and startup windows aligned with real startup times.

## 18. Deployment and Release Lifecycle

Verify current processes fit a desired-state model:

- Can artifacts be built reproducibly and pinned by image digest?
- Is configuration versioned and separated from images?
- Can it deploy via rolling updates, canary, or blue-green?
- Are readiness gates checked before taking traffic?
- Can images and configurations roll back together?
- Are database migrations backward/forward compatible?
- Can multiple versions run concurrently during rollouts?
- Are downtime or maintenance windows required?

If an app relies on manual single-host installs without a rollback process, standardize build/release workflows before or during migration. Do not move an unrepeatable process onto a cluster expecting Kubernetes to fix it automatically.

## 19. Security, Compliance, and Licensing

Evaluate:

- User/group identities and ServiceAccounts.
- Filesystem permissions, Linux capabilities, and root requirements.
- Privileged mode, `hostPath`, `hostNetwork`, and host namespaces.
- Secrets, certificates, encryption at rest and in transit.
- Network segmentation and egress restrictions.
- Image provenance, vulnerability scanning, and patch cadence.
- Audit trails and retention.
- Data residency, PCI/PII/regulated data, and organizational policies.
- Licenses tied to CPUs, cores, nodes, hostnames, or instance counts.

An application may work technically yet fail compliance or licensing checks. Confirm vendor terms before scaling workloads across multiple nodes or regions. Never assume VM-based licensing automatically transfers to containers or autoscaling.

## 20. Assessing Availability and SLO Requirements

Document:

- Availability targets and maintenance windows.
- Application and per-dependency RTO/RPO.
- Latency percentiles, throughput, and error budgets.
- Number of failure domains to survive.
- Restart and warm-up durations.
- Ability to degrade gracefully when a dependency is unavailable.
- Tolerance for rolling restarts or scaling events.

PodDisruptionBudgets, topology spread constraints, and anti-affinity help limit voluntary disruptions and distribute replicas. They do not create extra capacity, replace database replication, or guarantee availability if all replicas share a single external bottleneck.

## 21. Assessing Operational Readiness

Migration succeeds long-term only when someone can operate the system:

- Can the team build and update images?
- Are CI/CD pipelines and approval workflows in place?
- Is GitOps or another desired-state mechanism used?
- Does the team understand resource requests/limits, probes, and scheduling?
- Are dashboards, alerts, runbooks, and on-call rotations ready?
- Can the team handle incidents involving CNI, CSI, registries, and clusters?
- Is there a patching plan for OS/base images and dependencies?
- Are backup/restore and DR drills established?

If the team is not ready yet, choose a managed platform, migrate in small waves, or retain some workloads on the legacy platform during transition. Do not evaluate platforms solely on technical features while overlooking skill and operational costs.

## 22. Suitability Assessment Scorecard

Score each criterion on a 0–3 scale:

| Score | Meaning |
|---:|---|
| 0 | Incompatible or no viable remediation path |
| 1 | Addressable, but requires major changes, high risk, or unresolved dependencies |
| 2 | Compatible after planned, testable modifications |
| 3 | Compatible, evidenced, and operable on the selected platform |

Suggested scorecard:

| Criterion Group | Weight | Evaluation Question |
|---|---:|---|
| Runtime/OS compatibility | 10 | Runs on supported OS, architecture, and runtime? |
| Process/lifecycle | 10 | Supports proper startup, shutdown, signals, and health checks? |
| State/storage | 15 | State, volumes, backups, and recovery needs satisfied? |
| Network/dependencies | 10 | DNS, IPs, protocols, firewalls, and dependencies compatible? |
| Scalability/concurrency | 10 | Can scale and handle multiple replicas safely? |
| Resilience/availability | 10 | Survives Pod/node failures and dependency outages? |
| Security/compliance/license | 15 | Permissions, data, policies, and licensing satisfied? |
| Observability/release | 10 | Has logs, metrics, traces, build/deploy, and rollback? |
| Operations/team readiness | 10 | Team can operate, upgrade, and respond to incidents? |
| **Total** | **100** | |

Calculate the total as the sum of `(criterion score / 3) * weight`. For example, scoring 2/3 on a weight-15 criterion contributes 10 points out of 100.

Scores only help compare and prioritize. Never let high scores in other groups override a hard blocker such as inability to protect data, prohibited licensing, or unsupported kernel/device dependencies.

## 23. Hard Blockers and Conditions to Resolve

Treat certain issues as blockers until a verified solution exists:

- No viable way to protect or recover persistent data.
- Application depends on hardware/kernel features unsupported by node pools.
- Licenses or contracts prohibit the new deployment model.
- Requires broad privileged/host access with no acceptable controls.
- Required network protocols or static IPs cannot be provided.
- Workload cannot tolerate restarts/evictions and lacks maintenance options.
- RPO/RTO targets cannot be met with no remediation plan.
- Essential dependencies are unreachable from the cluster.
- No owner or operator exists for critical data systems.

For each blocker, record evidence, impact, owner, remediation options, and a re-decision date. Never mark an app "ready" just because it started once in a test.

## 24. Post-Assessment Decision Categories

| Outcome | Condition | Next Action |
|---|---|---|
| Ready to migrate | No blockers; PoC passes; risks within bounds | Plan deployment |
| Remediate then migrate | Specific issues fixable beforehand | Create backlog and completion criteria |
| Re-architect | Constraints tied to current design | Split services, externalize state, or change integrations |
| Retain temporarily | Dependencies unready or cost unjustified | Keep on legacy platform; set review date |
| Replace/repurchase | Current product no longer suitable | Evaluate replacement products |
| Retire | No remaining business value or superseded | Plan sunsetting and data archiving |

One system may yield different decisions per component—for example, API *Ready to migrate*, database *Retain temporarily*, worker *Remediate then migrate*.

## 25. Choosing a Migration Strategy

You can apply the approaches commonly known as the 6Rs:

| Strategy | Meaning | When Appropriate |
|---|---|---|
| Rehost | Move workload mostly as-is to new infrastructure | Need fast migration and app is already compatible |
| Replatform | Adjust just enough to use new platform services | Want containers, managed databases, or managed ingress |
| Refactor | Substantial architectural changes | Need statelessness, horizontal scaling, resilience, or service decomposition |
| Replace/Repurchase | Swap the app for another product | Legacy app is too hard to fix or newer products fit better |
| Retain | Keep on existing platform temporarily or long-term | Hard constraints, high migration cost, or unclear benefit |
| Retire | Decommission the system | No remaining business need |

6R names vary across frameworks. What matters is documenting effort, benefits, costs, risks, and success criteria for each option.

## 26. PoC Scenarios by Risk Type

A PoC must prove the highest-risk assumptions, not just run a Hello World container.

| Scenario | How to Test | Acceptance Criteria |
|---|---|---|
| Runtime compatibility | Build image and run on exact node OS/architecture | Process runs stably; all dependencies present |
| Restart/eviction | Delete Pod or drain node in test environment | Workload recovers within RTO |
| Multi-replica | Run multiple replicas under concurrent load | Zero duplicate writes, lost sessions, or consistency errors |
| Storage | Mount PVC and run production-like I/O | Meets latency/IOPS and data persists |
| Backup/restore | Take backup and restore data | Meets RPO/RTO; consistency checks pass |
| Network | Test DNS, ingress, egress, TLS, and allowlists | Allowed flows succeed; forbidden flows blocked |
| Scaling | Increase load, trigger HPA scale out/in | Throughput and latency stay in SLO; dependencies not overloaded |
| Graceful shutdown | Send SIGTERM and terminate Pod under active requests/jobs | No confirmed work lost; requests drain cleanly |
| Security | Scan images; test RBAC/PSA/NetworkPolicies | No out-of-scope access; policies pass |
| Observability | Inject controlled failures | Logs/metrics/traces support root-cause analysis |
| Deployment/rollback | Deploy new version then roll back | Image and config restore within target time |
| Dependency outage | Make test dependency unavailable | App applies timeouts/retries/degradation as designed |

Record PoC configurations, workload profiles, test data, measured results, and platform versions. A PoC without metrics and clear acceptance criteria cannot justify migration decisions.

## 27. Planning Migration Waves

Do not move all applications simultaneously when dependencies and risk levels vary. Group waves by business criticality, dependencies, suitability, and rollback ease.

A common ordering:

1. Select low-criticality, stateless, low-dependency internal apps as pilots.
2. Standardize image builds, config, health checks, logging, and deployment.
3. Migrate stateless APIs and independent workers.
4. Migrate batch/scheduled workloads after verifying duplicate-execution protection.
5. Migrate stateful services once storage, backups, and recovery are proven.
6. Address legacy apps with hardware, OS, or network constraints as dedicated projects.
7. Decommission legacy infrastructure once traffic, data, audits, and dependencies are confirmed.

Actual ordering must follow the dependency graph. Do not migrate consumers before brokers, networks, and credentials are ready; do not point APIs at a new database endpoint before replication completes.

## 28. Data Migration Patterns

Depending on data type and acceptable downtime:

- Offline migration: stop writes, copy data, verify, and switch traffic. Simpler, but requires downtime.
- Backup/restore: take a consistent backup, restore at target, and verify. Suits cases where downtime is tolerable.
- Replication: synchronize data continuously, monitor lag, then switch read/write paths. Requires consistency and failover controls.
- Dual-write: application writes to both systems during transition. High risk without idempotency, reconciliation, and partial-failure handling.
- Strangler migration: gradually move endpoints or business domains to the new system while keeping the old system until complete.

Do not pick dual-writes solely chasing zero downtime. If two writes do not share a transaction, one succeeding while the other fails causes data drift. Prefer replication or event/outbox patterns with reconciliation.

## 29. Cutover and Rollback

Before cutover:

- Freeze schema/config changes per agreed window.
- Verify backups and replication lag.
- Identify the authoritative data source at every point in time.
- Prepare DNS, routing, load balancers, and certificates.
- Verify smoke tests, synthetic tests, and business validation.
- Define abort conditions and authorized decision makers.

During cutover:

1. Stop or throttle writes on the legacy source if required by the strategy.
2. Wait for replication to catch up and verify final data state.
3. Shift traffic by percentage or by domain.
4. Monitor error rate, latency, saturation, and business transactions.
5. Permit writes only on the designated authoritative system.

Rollback:

- Route traffic back to the old endpoint per plan.
- Determine whether post-cutover data must sync back.
- Prevent both systems from accepting uncoordinated writes without reconciliation.
- Restore compatible configs, images, and secret references.
- Reconcile incomplete transactions before reopening.

Traffic rollback does not equal data rollback. If schemas or data changed incompatibly, a forward-fix or dedicated data recovery procedure may be necessary.

## 30. Assessment Example for Three Applications

| Application | Findings | Preliminary Decision | Required Actions |
|---|---|---|---|
| Customer API | Stateless, multi-instance capable, endpoints still hardcoded | Remediate then migrate | Externalize config, add probes, pin image digest, test HPA |
| Invoice worker | Keeps job status in memory; retries may create duplicate invoices | Re-architect | Add idempotency keys, durable queue, graceful shutdown, reconciliation |
| Legacy reporting | Writes files to local disk; relies on Windows service and hostname license | Retain temporarily or Replace | Evaluate Windows containers/licensing, move files to object storage, or replace product |

These are illustrative examples. Final decisions must rest on real data, PoCs, business owners, and operations teams.

## 31. Anti-Patterns in Migration Assessments

| Anti-Pattern | Consequence | Remedy |
|---|---|---|
| Checking only whether the image builds | Misses runtime, storage, network, and security issues | Assess end to end |
| Lifting every VM straight into a Pod | Preserves old constraints and adds complexity | Decompose workloads and pick 6R strategies |
| Assuming every API is stateless | Sessions or local state vanish on scale/restart | Audit state and concurrency |
| Using `hostPath` to keep local data | Ties workload to nodes; breaks backups | Choose PVCs/object storage |
| Using privileged mode to fix every error | Expands blast radius and privileges | Identify least-privilege capabilities or redesign |
| Checking every dependency in liveness probes | Causes restart storms on dependency blips | Separate readiness from liveness |
| Enabling HPA without sizing connection pools | Overloads databases or partner APIs | Model capacity across full dependency chain |
| Migrating databases alongside APIs | Widens blast radius and complicates rollback | Split waves, use replication and compatibility |
| Checking only tech and skipping license/compliance | Creates contractual or legal exposure | Review with owners, licensing, and security |
| Letting high scores override blockers | Produces unsafe decisions | Give hard blockers veto power |

## 32. Application Assessment Record Template

Every application should maintain a standard record:

| Field | Content to Record |
|---|---|
| Service/component | Application or component name |
| Business owner / technical owner | Responsible business and engineering owners |
| Criticality | Tier/SLO and disruption impact |
| Runtime | OS, architecture, language, framework, dependencies |
| Workload type | API, worker, batch, stateful, singleton, agent |
| State/data | Memory, local disk, PVC, database, object storage |
| Network | Ingress/egress, DNS, IPs, protocols, firewalls, TLS |
| Security/license | Identities, privileges, data classification, licensing |
| Resource profile | CPU, memory, storage, network, peaks |
| Operations | Build/deploy, probes, logs, metrics, traces, on-call |
| Score | Per-group scores and weighted total |
| Blockers | Unresolved issues and evidence |
| Decision | Ready, remediate, re-architect, retain, replace, or retire |
| Migration wave | Wave, dependencies, and target schedule |
| Acceptance | PoC, RTO/RPO, SLO, and business validation |

Do not save only the total score. Preserve scoring rationale, evidence sources, assessment date, and sign-offs so records can be reviewed when workloads or platforms evolve.

## 33. Pre-Approval Migration Checklist

**Application and runtime**

- Are application components and dependencies decomposed?
- Are OS, architecture, libraries, and runtimes compatible?
- Does the process run in foreground, handle signals, and shut down gracefully?
- Can it run multiple replicas or is there a clear singleton plan?
- Are startup, readiness, and liveness properly defined?

**Data and network**

- Is state classified and externalized appropriately?
- Have PVC/storage classes, backups, restores, and data consistency passed PoC?
- Have DNS, IPs, firewalls, ingress, egress, TLS, and protocols been verified?
- Do dependencies have timeouts, retries, circuit breakers, and owners?
- Are data cutover and rollback planned?

**Resources, resilience, and security**

- Are CPU/memory/storage requests grounded in metrics?
- Does HPA/concurrency avoid overloading dependencies?
- Have Pod/node failures and disruptions been tested?
- Do RBAC, ServiceAccounts, Secrets, network policies, and Pod Security comply?
- Do licensing and compliance permit the new model?

**Operations and decision**

- Are repeatable CI/CD, GitOps, or release workflows ready?
- Are logs, metrics, traces, dashboards, alerts, and runbooks in place?
- Does the team have owners/on-call and incident response capability?
- Did the PoC pass acceptance criteria and are hard blockers resolved?
- Are migration wave, cutover, rollback, RPO/RTO, and business acceptance approved?

## 34. Key Takeaways

- Migration assessments must examine individual components and dependencies, not an entire system under one name.
- Runtime/OS, process lifecycle, state, storage, networking, scaling, security, observability, and team readiness all shape suitability.
- Containers do not make an application stateless; local memory, filesystems, and singleton behaviors must be uncovered.
- StatefulSets/PVCs support stateful workloads yet do not automatically guarantee database HA, backups, or consistency.
- Pod restarts, evictions, and scaling events are routine occurrences applications must handle safely.
- Hard blockers around data, licensing, security, or platform capabilities cannot be offset by high scores elsewhere.
- Assessment outcomes may be migrate, remediate, re-architect, retain, replace, or retire.
- PoCs must prove critical risks using production-like workloads and measurable criteria.
- Wave-based migration, data plans, cutover, and rollback contain blast radius.
- Approve migration only with named owners, evidence, acceptance criteria, and post-migration operational plans.

Proper suitability assessment helps organizations decide which applications to move first, which to modify, and which to retain. The outcome is a verifiable migration roadmap that controls risk and fits the operational capabilities of the chosen platform.
