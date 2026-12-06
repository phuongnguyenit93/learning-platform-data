# Managing Workspace Lifetimes, Resources, and Costs

## Learning Objectives

After this lesson, you can:

1. Distinguish **workspaces, sessions, compute resources, storage, dependency sandboxes, and costs**; identify which objects carry independent lifecycles.
2. Design workspace lifecycles from request, provisioning, active use, idle, suspend, resume, and rebuild through deletion; select TTLs and renewal rules by use case.
3. Estimate and manage **CPU, RAM, disk, network, GPU, caches, and supporting services** by profile, workload, and priority.
4. Apply **quotas, fair scheduling, capacity planning, autosuspend, and cleanup** so multiple teams share the platform without waste or degraded experience.
5. Design **cost allocation, showback, chargeback, budget alerts, and unit economics** to attribute spend by team, project, workspace, and task.
6. Connect resource and cost policies to the **service catalog, development profiles, self-service APIs, guardrails, and operations** of an Internal Developer Platform (IDP).
7. Build runbooks for idle workspaces, capacity shortages, runaway storage growth, orphaned resources, and budget overruns; select KPIs balancing Developer Experience and FinOps.

## 1. Why Workspaces Must Be Managed as a Lifecycle-Driven Service

A group of 80 developers uses remote workspaces for frontends, APIs, workers, and monorepos. Each engineer spins up multiple workspaces for different branches. Weeks later, some workspaces keep running after engineers switched projects; source and cache volumes keep expanding; sandbox databases outlive deleted Pods; heavy-build teams saturate node capacity every morning. Compute bills climb while nobody knows which workspaces drive the spend.

Common issues:

- Workspaces spin up quickly without **owners, expiration limits, or teardown policies**.
- Undersized profiles get used on large monorepos, slowing builds; users inflate requests or create extra workspaces to work around limits.
- Naive CPU-based autosuspend kills workspaces running long test suites.
- Suspending frees compute yet leaves storage, snapshots, and supporting services running.
- Volumes balloon to hundreds of gigabytes from unbounded dependency caches and build artifacts.
- Teams show many active workspaces with few productive hours; finance sees only a lump-sum invoice without root causes.
- Overly tight hard quotas block developers from working on two projects concurrently; overly loose quotas let one team starve everyone else.
- Remote workspace spend drops, yet resume latency and scheduler wait times spike, wasting developer hours.

Workspaces must be operated as **a platform service with explicit owners, service levels, resources, lifecycles, and cost units**. Cost governance is not just shutting machines down; it means delivering fast, reliable, predictable environments sustainably.

This topic belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module frames the Internal Developer Platform as an **internal product** enabling developers to create services, provision resources, and deploy via golden paths—uniting the service catalog, templates, self-service APIs, guardrails, platform operations, and Developer Experience measurement. Workspaces are a core sub-product of that platform, so resource and cost policies belong directly inside the self-service journey.

> **Principle:** provision right-sized resources for the task, keep them only as long as needed, attribute costs to the true owner, and measure both efficiency and developer experience.

## 2. Distinguishing Workspaces from Related Resources

A workspace is rarely one isolated resource. It is typically a **linked group of resources** with independent lifecycles.

| Object | Examples | Independently Stoppable/Deletable? | Typical Cost Drivers |
|---|---|---|---|
| **Workspace record** | ID, owner, profile, repo, state | Control record can archive post-cleanup | Usually negligible |
| **Compute instance** | VM, Pod, container, node reservation | Yes | CPU/RAM/GPU/host capacity |
| **Persistent volume** | Home/source volume, PVC, disk | Yes, subject to retention checks | GB-month, IOPS, snapshots |
| **Ephemeral storage** | Writable container layer, tmp, local SSD | Usually wiped on stop/delete | Disk/host capacity |
| **Dependency sandbox** | Database, Redis, queue, bucket | Can carry separate leases | Compute, storage, requests, egress |
| **Network resources** | Load balancers, IPs, NAT, tunnels, gateways | Yes | Active hours, requests, data transfer |
| **Images / caches** | Workspace images, package/build caches | Centrally manageable | Registry storage, bandwidth, cache nodes |
| **Credentials / leases** | Tokens, DB roles, cloud sessions | Must revoke/expire separately | Mostly indirect; operational overhead |
| **Observability data** | Logs, metrics, traces | Separate retention policies | Ingestion, indexing, retention |
| **Preview environment** | App deployment for a PR | Distinct from IDE workspace | Compute, networking, dependencies |

### 2.1. Workspaces, Sessions, and Resource Leases

- **Workspace:** development environment with an ID, owner, profile, repo/ref, and policies.
- **Session:** active window when a developer connects and interacts; one workspace may have many sessions over time.
- **Compute lease:** duration compute resources remain allocated or running.
- **Storage lease / retention:** rules governing how long volumes and data persist.
- **Dependency lease:** lifetime of databases, queues, or sandboxes provisioned for the workspace.
- **Credential lease:** validity window of issued credentials.

These leases need not expire simultaneously. For instance, autosuspend may stop compute while keeping volumes for 7 days; a DB sandbox may expire after 24 hours; tokens may expire in 15 minutes. The IDP must surface and coordinate each lifecycle separately.

### 2.2. Do Not Confuse Workspaces with Preview Environments

A workspace is where developers write code, open terminals, build, and debug. A preview environment is where the built app runs for review or testing. One pull request may involve:

- The author's workspace.
- A preview environment for reviewers.
- A dedicated database sandbox for integration tests.
- Ephemeral CI test jobs.

All four link to the PR yet have different compute, storage, identities, TTLs, cost owners, and cleanup rules. Clicking **Delete workspace** must never wipe previews or databases outside its declared scope.

### 2.3. Resource Owner vs. Cost Owner

The **resource owner** is accountable for a resource's purpose and lifecycle. The **cost owner** is the team, project, or budget absorbing its charges. They can differ: the platform team operates the cluster while workspace costs allocate to product teams. Every resource needs clear mappings to both.

## 3. Workspace Lifecycle and Decision Points

A workspace needs an observable state machine with idempotent transitions.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Policy/quota failed
    Validating --> Provisioning: Eligible
    Provisioning --> Bootstrapping
    Bootstrapping --> Ready: Smoke checks pass
    Bootstrapping --> Failed: Image/network/setup error
    Failed --> Provisioning: Controlled retry
    Ready --> Active: Developer connects
    Active --> Idle: Inactive per policy
    Idle --> Suspended: Autosuspend or request
    Suspended --> Resuming: Developer reopens
    Resuming --> Ready: Restore and checks pass
    Ready --> Rebuilding: Upgrade profile/image
    Rebuilding --> Ready: Validation passes
    Ready --> Expiring: Nearing TTL
    Suspended --> Expiring: Nearing retention limit
    Expiring --> Ready: Extension approved
    Expiring --> Deleting: Expired
    Ready --> Deleting: User requests delete
    Suspended --> Deleting: User requests delete
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
    Rejected --> [*]
~~~

This is a **reference state model**, not a built-in Kubernetes or workspace vendor enum. Implementations may add `WAITING_FOR_CAPACITY`, `DEGRADED`, `DELETE_FAILED`, `MANUAL_REVIEW`, and `RETAINED_BY_POLICY`.

### 3.1. State Meanings and Ongoing Costs

| State | Operational Meaning | Possible Continuing Costs |
|---|---|---|
| **REQUESTED** | Request received, resources not yet provisioned | Minimal |
| **VALIDATING** | Checking permissions, quotas, profile, region, and budget | Control-plane overhead |
| **PROVISIONING** | Allocating VM/Pod, volume, network, identity | Compute charges may begin |
| **BOOTSTRAPPING** | Cloning source, installing dependencies, running doctor | Compute, network, registry |
| **READY** | Connectable and passing defined checks | Compute, storage, network |
| **ACTIVE** | Active session or qualifying ongoing work | Compute and dependencies |
| **IDLE** | No qualifying activity per idle definition | Compute likely still running |
| **SUSPENDED** | Compute stopped/released per contract | Storage, snapshots, retained resources |
| **RESUMING** | Restoring compute, mounting volumes, refreshing credentials | Compute and storage/network |
| **EXPIRING** | Approaching limit; needs renewal or cleanup | Varies by resource |
| **DELETING** | Revoking and cleaning up resources | Charges may continue until provider confirms |
| **DELETED** | Cleanup verified; retention exceptions logged | Policy-retained data only |

Never report `DELETED` when only the Pod or workspace record was removed. Check dependent PVCs, disk snapshots, IPs, load balancers, databases, queues, buckets, network rules, and credential leases per policy.

### 3.2. Events to Record

Every state transition should capture:

- Workspace ID, owner principal, team, and cost center.
- Profile/version and repository/ref or commit within logging bounds.
- Provider/resource IDs created or reclaimed.
- Operation ID, start/end timestamps, and per-step outcomes.
- Reason for suspend, delete, resize, or expiry.
- Applied quota, budget, and policy revision.
- Cost allocation metadata and region.
- Error codes alongside retry or remediation guidance.

Lifecycle management never requires storing source code, raw secrets, or terminal history. Protect event metadata with proper access controls and retention.

## 4. Lifetime Policies: Idle Timeout, TTL, and Retention

Three concepts are frequently conflated:

- **Idle timeout:** inactivity period before compute suspends.
- **Maximum lifetime / TTL:** maximum lifespan of a workspace or lease before renewal or deletion.
- **Data retention:** how long volumes, snapshots, logs, or data survive after compute stops or deletes.

For example, a workspace might suspend after 30 minutes idle, have a 14-day maximum lifetime, and retain volumes for up to 7 days after expiry. These are examples only; tune policies to workloads, security, data rules, and cost models.

### 4.1. Define Idle by Work Activity, Not CPU Alone

Low CPU does not mean a developer is done with a workspace. They may be:

- Reading code or documentation.
- Waiting on a long test suite or paused in a debugger.
- Pairing while typing infrequently.
- Waiting on CI or an external dependency.
- Connected in the IDE while app processes sit lightly loaded.

Conversely, high CPU might be a stuck process or infinite loop rather than productive work.

An idle policy can combine:

1. Whether IDE/gateway sessions are active.
2. Terminal/interactive processes marked as long-running tasks.
3. Active build/test jobs with deadlines.
4. Resource activity over defined thresholds and observation windows.
5. User-declared flags like `keep-awake` bounded by policy.
6. Time since last interaction, if collected in compliance with privacy policies.

**Never log keystrokes or terminal contents to measure productivity.** Minimal metadata suffices to enforce published idle policies.

### 4.2. Policy Examples by Workspace Type

| Type | Illustrative Idle Suspend | Illustrative Max Lifetime | Post-Delete Retention |
|---|---:|---:|---|
| **Ephemeral PR workspace** | 15–30 minutes | 1–3 days | Clean up promptly after PR closes, barring required retention |
| **Developer daily workspace** | 30–60 minutes | 7–14 days, renewable | Retain source volume per team policy |
| **Long-running build/debug** | Per job/task marker | Explicit deadline and owner | Save required artifacts/logs |
| **Workshop / training** | 10–20 minutes | Event schedule | Clean up after notice window |
| **Restricted-data workspace** | Per security policy | Short, approval if extended | Per data policy |
| **GPU / large compute** | Shorter when no active task | Per budget/approval | Separate cache/dataset lifecycles |

Durations are **policy design examples**, not mandatory defaults. Restricted-data workspaces often require very different retention/deletion rules than synthetic-fixture workspaces.

### 4.3. Warnings Before Expiration

Good UX clearly communicates:

- Scheduled suspend time.
- Workspace/volume expiration time.
- What data persists versus gets deleted.
- How to renew legitimately and maximum caps.
- How to push/back up uncommitted source per contract.
- Support contacts if resources must stay longer.

Never show a vague "workspace will be deleted soon" alert when only compute is suspending. Distinguish **stop compute, retain storage, delete workspace, and deprovision dependencies**.

### 4.4. Conditional Renewals

Renewals can verify:

- Owner remains active and on an authorized team.
- Workspace still belongs to an active, supported project/repo.
- Budget and quotas allow extension.
- Data classification and region remain compliant.
- Ongoing activity or stated justification exists.
- Exceptions carry approver, scope, and expiration.

Never let an **Extend** button grant infinite resource retention. Cap renewal counts, total lifetime, and require approvals for large or costly workspaces.
# Managing Workspace Lifetimes, Resources, and Costs

## Learning Objectives

After this lesson, you can:

1. Distinguish workspaces, sessions, compute, storage, dependency sandboxes, and costs; identify objects with independent lifecycles.
2. Design workspace lifecycles from request, provisioning, active use, idle, suspend, resume, rebuild, to deletion; select TTLs and renewal rules.
3. Estimate CPU, RAM, disk, network, GPU, caches, and supporting services by profile and workload.
4. Apply quotas, fair scheduling, capacity planning, autosuspend, and cleanup across multiple teams sharing one platform.
5. Design cost allocation, showback, chargeback, budget alerts, and unit economics by team, project, workspace, and task.
6. Connect resource and cost policies to the service catalog, development profiles, self-service APIs, and guardrails of an Internal Developer Platform (IDP).
7. Build runbooks for idle workspaces, capacity shortages, storage growth, orphaned resources, and budget overruns; pick KPIs balancing Developer Experience and FinOps.

## 1. Why Workspaces Must Be Managed as a Lifecycle-Driven Service

A team of 80 developers uses remote workspaces for frontends, APIs, workers, and monorepos. Everyone spins up multiple workspaces per branch. Weeks later, workspaces linger after developers switch projects; volumes and caches swell; database sandboxes outlive deleted Pods; heavy-build groups saturate node capacity each morning. Bills climb with no clarity on which workspaces drive spend.

Common issues:

- Workspaces lack owners, expiration limits, or teardown rules.
- Small profiles get used on large monorepos, slowing builds; users inflate specs or open multiple workspaces to bypass limits.
- Low-CPU autosuspend interrupts long test runs.
- Suspending frees compute without freeing storage, snapshots, or supporting services.
- Volumes grow unchecked due to unbounded dependency caches and build artifacts.
- Teams have many active workspaces yet few productive hours; budgets show only aggregate invoices.
- Tight quotas block parallel work on two projects; loose quotas let one group starve others.
- Lower compute spend drives up resume latency and scheduler queues, wasting developer time.

Workspaces must be operated as **a platform service with owners, service levels, resources, lifecycles, and cost units**. Cost control is not just powering things off; environments must stay fast, reliable, and predictable.

This topic belongs to the **Development Environments** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module frames the Internal Developer Platform as an **internal product** enabling developers to create services, provision resources, and deploy via golden paths—uniting the service catalog, templates, self-service APIs, guardrails, platform operations, and Developer Experience measurement. Workspaces are a sub-product of the platform, so resource and cost policies belong directly inside the self-service journey.

> **Principle:** provision right-sized resources for the task, keep them as long as needed, attribute costs to the true owner, and measure both efficiency and experience.

## 2. Distinguishing Workspaces from Related Resources

A workspace is rarely a single resource. It is usually a **linked group of resources** with distinct lifecycles.

| Object | Examples | Independently Stoppable/Deletable? | Typical Cost Drivers |
|---|---|---|---|
| Workspace record | ID, owner, profile, repo, state | Can archive post-cleanup | Usually negligible |
| Compute instance | VM, Pod, container, node reservation | Yes | CPU/RAM/GPU/host capacity |
| Persistent volume | Home/source volume, PVC, disk | Yes, check retention | GB-month, IOPS, snapshots |
| Ephemeral storage | Writable layer, tmp, local SSD | Usually lost on stop/delete | Disk/host capacity |
| Dependency sandbox | Database, Redis, queue, bucket | Carries separate lease | Compute, storage, requests, egress |
| Network resources | Load balancer, IP, NAT, tunnel, gateway | Yes | Active hours, requests, data transfer |
| Images / caches | Workspace image, package/build cache | Centrally managed | Registry storage, bandwidth |
| Credentials / leases | Tokens, DB roles, cloud sessions | Must revoke/expire separately | Indirect operational cost |
| Observability data | Logs, metrics, traces | Separate retention | Ingestion, indexing, retention |
| Preview environment | App deployment for PR | Distinct from IDE workspace | Compute, network, dependencies |

### 2.1. Workspaces, Sessions, and Resource Leases

- **Workspace:** development environment with an ID, owner, profile, repo/ref, and policy.
- **Session:** interval when a developer connects and interacts; one workspace supports multiple sessions.
- **Compute lease:** period compute resources stay reserved or running.
- **Storage lease / retention:** rules retaining volumes and data.
- **Dependency lease:** lifetime of provisioned databases, queues, or sandboxes.
- **Credential lease:** validity period of issued credentials.

Leases need not end together. Autosuspend may stop compute while keeping volumes for 7 days; a DB sandbox expires after 24 hours; tokens expire in 15 minutes. The IDP must surface and coordinate separate lifecycles.

### 2.2. Workspaces Differ from Preview Environments

Workspaces are where developers write code, run terminals, build, and debug. Preview environments host running apps for review or testing. One pull request may have an author's workspace, a reviewer preview, a database sandbox, and separate CI jobs. All tie to the PR yet have distinct compute, storage, identities, TTLs, cost owners, and cleanup. **Delete workspace** must never delete previews or databases outside its published scope.

### 2.3. Resource Owner vs. Cost Owner

**Resource owners** own a resource's purpose and lifecycle. **Cost owners** are the team, project, or budget receiving charges. Platform teams may operate clusters while workspace costs allocate to product groups. Every resource needs clear mapping to both.

## 3. Workspace Lifecycle and Decision Points

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Policy/quota failed
    Validating --> Provisioning: Eligible
    Provisioning --> Bootstrapping
    Bootstrapping --> Ready: Smoke checks pass
    Bootstrapping --> Failed: Image/network/setup error
    Failed --> Provisioning: Controlled retry
    Ready --> Active: Developer connects
    Active --> Idle: Inactive per policy
    Idle --> Suspended: Autosuspend or request
    Suspended --> Resuming: Developer reopens
    Resuming --> Ready: Restore and checks pass
    Ready --> Rebuilding: Upgrade profile/image
    Rebuilding --> Ready: Validation passes
    Ready --> Expiring: Nearing TTL
    Suspended --> Expiring: Nearing retention limit
    Expiring --> Ready: Extension approved
    Expiring --> Deleting: Expired
    Ready --> Deleting: User requests delete
    Suspended --> Deleting: User requests delete
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
    Rejected --> [*]
~~~

This is a **reference state model**, not a default Kubernetes or workspace vendor enum. Systems may add §WAITING_FOR_CAPACITY§, §DEGRADED§, §DELETE_FAILED§, §MANUAL_REVIEW§, and §RETAINED_BY_POLICY§.

### 3.1. State Meanings

| State | Operational Meaning | Possible Continuing Costs |
|---|---|---|
| REQUESTED | Request received, resources not yet allocated | Minimal |
| VALIDATING | Checking permissions, quotas, profile, region, budget | Control-plane overhead |
| PROVISIONING | Allocating VM/Pod, volume, network, identity | Compute charges may start |
| BOOTSTRAPPING | Cloning source, installing deps, running doctor | Compute, network, registry |
| READY | Connectable and passing defined checks | Compute, storage, network |
| ACTIVE | Active session or qualifying usage | Compute and dependencies |
| IDLE | Inactive per idle policy | Compute may still run |
| SUSPENDED | Compute stopped/released per contract | Storage, snapshots, retained resources |
| RESUMING | Restoring compute, mounting volumes, refreshing credentials | Compute and storage/network |
| EXPIRING | Approaching limit; needs renewal or cleanup | Varies by resource |
| DELETING | Revoking and cleaning up resources | Charges until provider confirms |
| DELETED | Cleanup verified; retention exceptions logged | Policy-retained data only |

Never report §DELETED§ after removing only a Pod or workspace record. Verify PVCs, disk snapshots, IPs, load balancers, databases, queues, buckets, network rules, and credential leases per policy.

### 3.2. Events to Record

Every state transition should log workspace ID, owner principal, team, and cost center; profile/version; provider/resource IDs; operation ID; timestamps and outcomes; suspend/delete/resize/expiry reason; applied quota/budget/policy revision; cost allocation metadata; error codes and remediation. Lifecycles never require storing source code, raw secrets, or terminal history. Protect event metadata with access controls and retention.

## 4. Lifetime Policies: Idle Timeout, TTL, and Retention

Three concepts are often mixed up:

- **Idle timeout:** inactivity period before suspending.
- **Maximum lifetime / TTL:** maximum existence of a workspace or lease before renewal/deletion.
- **Data retention:** duration volumes, snapshots, logs, or data persist after compute stops/deletes.

A workspace might suspend after 30 minutes idle, have a 14-day max lifetime, and keep volumes up to 7 days after expiry. These are examples only; base policies on workloads, security, data rules, and cost models.

### 4.1. Define Idle by Work Activity, Not CPU Alone

Low CPU does not mean a developer no longer needs a workspace. They may be reading code/docs, waiting on long tests or a debugger, pairing, waiting on CI, or using an IDE with low-CPU processes. High CPU can be a hung process or infinite loop.

An idle policy can combine:

1. Whether IDE/gateway sessions remain active.
2. Terminal/interactive processes flagged as long-running tasks.
3. Running build/test jobs with deadlines.
4. Resource activity against thresholds and observation windows.
5. User-declared flags like §keep-awake§ within policy bounds.
6. Time since last interactive event, if collected per privacy rules.

**Never log keystrokes or terminal contents to measure productivity.** Minimal metadata suffices for published idle policies.

### 4.2. Policy Examples by Workspace Type

| Type | Illustrative Idle Suspend | Illustrative Max Lifetime | Post-Delete Retention |
|---|---:|---:|---|
| Ephemeral PR workspace | 15–30 minutes | 1–3 days | Delete after PR closes, barring required retention |
| Developer daily workspace | 30–60 minutes | 7–14 days, renewable | Keep source volume per team policy |
| Long-running build/debug | Per job/task marker | Explicit deadline and owner | Save required artifacts/logs |
| Workshop / training | 10–20 minutes | Event schedule | Clean up after notice period |
| Restricted-data workspace | Per security policy | Short, approved if needed | Per data policy |
| GPU / large compute | Shorter if no active task | Per budget/approval | Separate cache/dataset lifecycles |

Durations are **examples for building policies**, not mandatory limits. Restricted-data workspaces often require distinct retention rules compared to synthetic-fixture workspaces.

### 4.3. Warnings Before Expiration

Good UX notifies developers of expected suspend times; workspace/volume expiration times; what persists vs. gets wiped; legitimate renewal steps and caps; how to push/back up uncommitted source per contract; and support contacts. Never issue a generic "workspace will be deleted" warning when only compute is suspending. Distinguish **stop compute, retain storage, delete workspace, and deprovision dependencies**.

### 4.4. Conditional Renewals

Renewals can verify the owner remains active on a permitted team; the workspace ties to a supported project/repo; budgets/quotas allow; data classification and region haven't changed; activity or stated justification exists; and exceptions carry approver, scope, and expiry. Never let an **Extend** button grant infinite retention. Cap extension counts, total duration, and require approval for large or costly workspaces.

## 5. Sizing Resources to Workloads

Do not apply one CPU/RAM size to every repository. Lightweight frontends, Java monorepos, Python data pipelines, and GPU notebooks have vastly different profiles.

### 5.1. Resource Dimensions to Evaluate

| Resource | Developer Impact | How to Measure/Estimate | Failure Mode When Undersized |
|---|---|---|---|
| **CPU** | Compiling, tests, language servers, parallel tasks | CPU requests/usage, throttling, run duration | Slow builds, test timeouts |
| **RAM** | IDE, compilers, browsers, test workers, caches | Working set, peak usage, OOM events | Processes killed, IDE freezes |
| **Persistent storage** | Source, home, local commits, settings | GB used, growth rate, snapshot size | Write failures, broken rebuilds |
| **Ephemeral storage** | Writable layers, tmp, build outputs | Disk usage, eviction events | Pod evictions or out-of-disk |
| **IOPS / throughput** | Package installs, build caches, databases | Read/write latency, IOPS | Slow builds despite idle CPU |
| **Network** | Clones, registries, remote IDEs, DB calls | Throughput, RTT, egress volume | Slow clones/installs, timeouts |
| **GPU / accelerator** | ML, rendering, specialized compute | Device utilization, VRAM, queue wait | Cannot run or wastes GPU |
| **Connection capacity** | DB pools, queue consumers, API calls | Active connections, rate limits | Connection refused / throttling |
| **Cache capacity** | Dependency/build reuse | Hit ratio, size, evictions | Repeated redownloads on rebuild |
| **Node / VM capacity** | Scheduler ability to place workspaces | Allocatable CPU/RAM, fragmentation | Pending pods, queue delays |

A workspace using minimal CPU can still drive high bills via large volumes, snapshots, NAT gateways, or log ingestion. **Monitoring CPU utilization alone misses the real cost picture.**

### 5.2. Reference Resource Profiles

| Profile | Illustrative CPU | Illustrative RAM | Illustrative Persistent Disk | Examples |
|---|---:|---:|---:|---|
| **Small** | 2 vCPU | 4 GiB | 15 GiB | Frontends, small APIs |
| **Medium** | 4 vCPU | 8 GiB | 30 GiB | Backend services, basic tests |
| **Large** | 8 vCPU | 16 GiB | 60 GiB | Monorepos, multi-module builds |
| **XL** | 16 vCPU | 32 GiB | 100 GiB | Heavy build/test or data workflows |
| **GPU / specialized** | Per accelerator | Per workload | Per dataset policy | ML, rendering, native builds |

Numbers are **illustrative starting points**, not industry sizing guarantees or performance SLAs. Measure against real workloads, CPU architectures, filesystems, IDEs, and test suites. A large profile fits Java builds yet wastes money on frontends; GPU profiles must account for VRAM, drivers, schedulers, and accelerator wait times.

### 5.3. Measure Before Upsizing Profiles

When developers report slow builds, check:

1. Is CPU actually busy or being throttled?
2. Are RAM peaks or OOM kills occurring?
3. Are disk I/O, cache misses, or registry downloads the bottleneck?
4. Do remote IDE RTT or filesystem mounts slow operations?
5. Could parallelization or caching speed builds without merely adding CPUs?
6. Are tests hitting an overloaded shared DB or broker?
7. Is the profile oversubscribed on the underlying node?

Adding CPU/RAM fixes resource starvation, not slow DNS, cold caches, low IOPS, or inefficient build graphs. Use **evidence-based resizing** and measure before/after outcomes.

### 5.4. Distinguishing Request, Limit, and Usage

- **Request:** resources the scheduler reserves to place workloads.
- **Limit:** runtime ceiling enforced on a container/workload.
- **Usage:** actual resource consumption over time.
- **Peak:** burst high-water mark—often more critical than average for RAM.
- **Allocatable:** node capacity available for workloads after system overhead.

Overly high requests prevent scheduling even when average usage is low. Overly low requests oversubscribe nodes and trigger noisy-neighbor contention. RAM limits below peak cause OOM kills; overly tight CPU limits throttle compiles and tests.

## 6. Kubernetes Example: Requests, Limits, and Ephemeral Storage

The YAML below illustrates resource settings for a workspace container. It is **not a complete config** for any specific cluster or workspace product.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-workspace
  namespace: dev-workspaces
  labels:
    app: dev-workspace
    team: commerce
    cost-center: cc-commerce
spec:
  containers:
    - name: ide
      image: registry.example.org/dev/node-api:approved
      resources:
        requests:
          cpu: "2"
          memory: "4Gi"
          ephemeral-storage: "5Gi"
        limits:
          cpu: "4"
          memory: "8Gi"
          ephemeral-storage: "12Gi"
      volumeMounts:
        - name: workspace-data
          mountPath: /workspace
  volumes:
    - name: workspace-data
      persistentVolumeClaim:
        claimName: checkout-workspace-pvc
~~~

Notes:

- CPU/RAM requests guide scheduler placement; they do not guarantee exact runtime consumption.
- Exceeding CPU limits throttles processes; exceeding RAM limits typically triggers OOM kills.
- Ephemeral storage limits do not replace persistent volume quotas.
- PVCs have separate lifecycles and costs; deleting a Pod does not delete its PVC.
- Labels aid attribution and reporting, yet never enforce billing or budgets automatically.
- Namespaces, ResourceQuotas, LimitRanges, admission policies, and scheduler settings add guardrails.

### 6.1. ResourceQuota and LimitRange

A workspace namespace can enforce total quotas and default requests/limits. Example:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: workspace-team-quota
  namespace: dev-workspaces-commerce
spec:
  hard:
    requests.cpu: "80"
    requests.memory: 160Gi
    limits.cpu: "120"
    limits.memory: 240Gi
    persistentvolumeclaims: "40"
    requests.storage: 1Ti
    pods: "40"
~~~

Quotas cap **namespace totals** rather than promising full capacity availability. Node capacity, storage classes, topology, cluster quotas, and other policies can still leave Pods pending. Keys and units must match your Kubernetes version and cluster config.

### 6.2. Quotas Do Not Replace Fair Scheduling

A team with an 80-CPU quota can still monopolize cluster nodes during peak hours. Schedulers must weigh priorities, capacity, taints/tolerations, affinities, topology, and fairness. Quotas cap maximum consumption; **fair scheduling decides who runs when resources are scarce**.

## 7. Quotas, Fairness, and Controlling Resource Contention

### 7.1. Quota Tiers

| Tier | Example Cap | Purpose |
|---|---|---|
| **Per-user** | 2 active workspaces, 1 large profile | Prevent accidental sprawl by one person |
| **Per-team** | 80 vCPU, 160 GiB RAM, 1 TiB storage total | Control budgets and capacity |
| **Per-project** | Max 10 linked previews/workspaces | Stop projects spawning unbounded resources |
| **Per-profile** | GPUs limited to eligible groups | Protect specialized hardware |
| **Per-region** | Max workspaces per region | Manage capacity and data residency |
| **Global platform** | Cluster/account ceiling | Protect platform stability and headroom |
| **Concurrency** | Concurrent builds/tests | Curb CPU and network contention |

Pair hard caps for high-cost/risk resources with **soft warnings** before limits hit. The portal must show current usage, reserved capacity, pending requests, and how to free or request more quota.

### 7.2. Hard Quotas vs. Soft Quotas

- **Hard quota:** over-limit requests are rejected or queued per policy.
- **Soft quota:** warning threshold allowing bursts when capacity and budgets permit.
- **Burst allowance:** bounded temporary usage above baseline under explicit rules.
- **Reservation:** pre-allocated capacity for critical teams/workloads; carries opportunity cost when idle.

Never let soft quotas turn into unlimited quotas. Bursts need upper bounds, timeouts, owners, and scale-back rules when capacity tightens.

### 7.3. Fairness Across Competing Teams

Common strategies:

- **Per-team fair share:** allocate capacity by agreed weights or baselines.
- **Priority classes:** incident/on-call or release-critical work gets priority placement.
- **Queueing:** queue requests during capacity shortages instead of endlessly retrying Pod creation.
- **Preemption:** evict interruptible workloads for higher-priority needs, only when data and tasks are safe.
- **Burst pools:** extra capacity for spikes with cost caps.
- **Reservation windows:** reserve capacity ahead of workshops, migrations, or events.

Preempting workspaces can kill running work; use it only with safe suspend/checkpointing or clear user expectations. Never treat every workspace as stateless simply because compute can recreate.

### 7.4. Base Quotas on Demand and Usage

Do not split quotas equally across teams with wildly different workloads. A frontend team needs many small workspaces; a data team needs fewer, larger GPU workspaces. Weigh active developer counts and concurrent tasks, profile/architecture needs, peak usage and wait times, data classification/region, cost center/budget, seasonality, and provisioning SLOs.

Review quotas periodically with change histories and rationales. Raising quotas does not create capacity; sometimes you must optimize caches, trim requests, or add nodes.

## 8. Capacity Planning and Autoscaling

Capacity planning answers **how much capacity is needed and where** to meet demand at promised service levels.

### 8.1. Separating Demand from Capacity

~~~text
Peak requested CPU = sum(CPU requests of concurrently runnable workspaces)
Peak requested RAM = sum(RAM requests of concurrently runnable workspaces)

Required allocatable capacity
  = forecasted peak requests
  + operational headroom
  + reserved capacity for critical workloads
~~~

This is a conceptual formula, not a complete sizing calculator. Account for node packing, bin-packing fragmentation, architecture/GPU pools, system overhead, autoscaler lag, storage limits, and failure domains. Never sum average usage and buy just enough hardware.

### 8.2. Headroom and Fragmentation

Headroom absorbs peaks, rollouts, and node failures, though excess headroom drives idle waste. A cluster with spare total CPU can still fail to schedule a large workspace if CPU/RAM are fragmented across nodes with no single node big enough; if Pods need specific architectures, GPUs, or zones; if taints/tolerations or affinities narrow node pools; if volumes cannot attach in matching zones; or if requests exceed single-node allocatable limits.

Capacity dashboards should separate **total capacity, allocatable, requested, actual usage, pending, and unallocated fragmentation**.

### 8.3. Multi-Layer Autoscaling

| Layer | Mechanism | What to Monitor |
|---|---|---|
| Workspace controller | Create/suspend/delete per lifecycle | Pending counts, operation latency |
| Pod/VM scheduler | Place workloads onto nodes/hosts | Fit, priority, affinity, queues |
| Cluster / node autoscaler | Add/remove nodes per pending demand | Scale-up lag, node costs, scale-down blockers |
| Storage autoscaling | Expand volumes or provision disks | Growth, IOPS, quotas, retention |
| Dependency scaling | Scale DB/queue/cache capacity | Connection/throughput quotas, tenant load |
| Gateway / IDE scaling | Scale gateway and connection capacity | Session counts, RTT, reconnects |

Autoscaling compute does not automatically scale databases, network egress, storage throughput, or IDE gateways. Bottlenecks often shift from CPU to downstream dependencies once workspace capacity grows.

### 8.4. Scale-Down Must Respect Lifecycles

Node autoscalers may stall scale-down if nodes hold un-evictable Pods, local storage, or disruption constraints. Coordinate policy-based workspace controller drains/suspends; PodDisruptionBudgets and checkpointing where appropriate; persistent volume detach/attach and data consistency; alternative node placement; and anti-flap guards against bursty scale-up/scale-down loops.

Never configure PodDisruptionBudgets to block all evictions if autosuspend is the goal; likewise never forcefully evict a workspace mid-write without an explicit contract.

### 8.5. Demand Forecasting

Feed forecasts with historical active workspaces by hour/day/team; create/resume requests and P50/P95 queue times; profile mix and CPU/RAM/storage peaks; workshops, onboarding waves, and release windows; suspend/resume churn and lifetimes; and growth in images, caches, volumes, snapshots, and logs.

Build **low/base/high scenarios** with explicit assumptions. A 20% headcount increase does not linearly equal 20% higher compute—concurrency, profile mix, and cache reuse shift too.

## 9. Autosuspend, Resume, and Compute Savings

Autosuspend cuts idle compute spend while requiring care not to disrupt active work.

### 9.1. Suspend Flow

1. Identify idle workspaces per policy, excluding active deadline tasks.
2. Send warnings or honor a grace period.
3. Gracefully stop processes and the IDE server where supported.
4. Handle credential leases and network permissions per policy.
5. Verify source/volumes persist per contract.
6. Release compute and update state/usage records.
7. Retain storage/dependencies under their separate TTLs—never assume all persist identically.

### 9.2. Resume Flow

1. Verify user, workspace owner, policy, and maximum lifetime.
2. Check quotas, budget, and capacity.
3. Provision compute and attach the exact persistent volume.
4. Refresh credentials, network bindings, and dependency leases as needed.
5. Run health/doctor checks and confirm source integrity.
6. Report READY only when the IDE is connectable and smoke checks pass.

### 9.3. Compute Drops, Yet Other Costs Continue

Suspending cuts workspace compute, while persistent disks, snapshots/backups, managed DB/cache/queue sandboxes, IPs/NAT/load balancers/gateways, registry/cache storage, and log/trace retention can keep accruing charges. Display **estimated suspended holding costs** if rate cards are trustworthy; otherwise disclose unmeasured items clearly—never claim "free when suspended" while storage still bills.

### 9.4. Tuning Idle Timeouts with Data

Track workspaces suspended then immediately resumed within minutes; P50/P95 resume latency; interrupted tasks or unsaved work; compute hours saved; remaining storage/dependency spend; and autosuspend-related tickets. Frequent rapid resumes indicate an overly short timeout. Multi-hour idle stretches before suspend signal room to save compute safely. Pilot by profile/team and publish policies before broad rollout.

## 10. Understanding Workspace Cost Structure

A workspace bill spans multiple meters and systems. Effective optimization requires knowing **billing units, data sources, and allocation rules** for each component.

### 10.1. Common Cost Components

| Component | Typical Billing Units | Example Sources |
|---|---|---|
| **Compute** | vCPU-hour, memory GiB-hour, VM-hour | VMs / Pods / node pools |
| **GPU** | Accelerator-hour, GPU memory tier | GPU node pools or managed services |
| **Persistent storage** | GB-month, IOPS, throughput, snapshot GB-month | PVCs, block/object storage |
| **Ephemeral disk** | Disk capacity/host-hour or bundled in compute | Node local SSD, container storage |
| **Network egress** | GB, inter-region transfer, NAT processing | Gateways, NAT, public Internet |
| **Load balancer / IP** | Hours, rules, requests, processed bytes | IDE gateways, preview endpoints |
| **Registry / cache** | Stored GB, requests, data transfer | Image registries, artifact caches |
| **Dependencies** | DB instance-hours, storage, connections, requests | Database/cache/queue sandboxes |
| **Observability** | Ingested GB, indexed GB, retention | Logs, metrics, traces |
| **Licenses** | User/month, concurrent sessions, feature tiers | IDE / remote development services |
| **Control plane** | Shared platform overhead | APIs, schedulers, provisioners, support |

Providers price differently—usage-based, reserved capacity, minimum charges, or bundled into node/cluster rates. **Never treat hypothetical unit prices as real rates** without an approved internal rate card.

### 10.2. Direct, Shared, and Opportunity Costs

- **Direct cost:** directly tied to a workspace/resource ID, like VM-hours or volume GB-months.
- **Shared cost:** cluster control planes, shared registry caches, gateways, observability, and support.
- **Opportunity cost:** reserved yet unused capacity that forces other teams to queue or triggers extra node purchases.

An idle workspace still drives shared costs or holds reservations. Conversely, never bill an entire cluster to one workspace solely from single-point CPU usage when other tenants share the node.

### 10.3. Costs by Lifecycle State

| State | Compute | Storage | Dependencies | Network / Observability |
|---|---|---|---|---|
| Active | Usually billed | Billed | May bill | May bill |
| Idle pre-suspend | Often still billed | Billed | Billed | May bill |
| Suspended | Drops sharply or stops | Usually continues | Per separate lease | Gateway/IP/log costs may remain |
| Deleted | Must stop post-cleanup | May persist if retained | Must clean or retain intentionally | Historical data may persist |

This is a generalized model; providers vary on stopped-VM charges, reservations, snapshots, and managed services. Verify against real billing exports and provider states.

## 11. Cost Allocation: Attributing Spend to the True Owner

To answer "which team drives workspace spend?", every resource needs durable metadata linking **resource → workspace → project → team → cost center/budget**.

### 11.1. Recommended Labels and Metadata

| Field | Example | Used For |
|---|---|---|
| `workspace_id` | ws-174 | Identifies workspace |
| `owner_principal` | user:default/dev-a | Operational owner |
| `team` | commerce | Responsible team |
| `component_ref` | component:default/checkout-api | Service catalog mapping |
| `project_id` | commerce-checkout | Project aggregation |
| `cost_center` | cc-commerce | Accounting / FinOps |
| `environment` | development | Separates dev/staging/prod |
| `profile` | java-large@2026.12 | Profile cost analysis |
| `region` | approved-dev-region | Regional/capacity analysis |
| `resource_type` | workspace-vm, pvc, db-sandbox | Meter / cost category |
| `operation_id` | op-562 | Links provisioning to billing |
| `created_at` / `deleted_at` | timestamp | Active duration tracking |
| `allocation_policy` | direct, shared, amortized | Attribution rule |

Example metadata names are not cloud-provider standards; adapt keys, lengths, and formatting to your actual billing/tagging system.

### 11.2. Ownership Rules

- Owners must exist and resolve at creation time.
- Derive team/cost center from authoritative sources or policy checks—never trust arbitrary client-supplied values.
- Preserve history on owner/team transfers so past invoices stay explainable.
- Supporting resources inherit workspace mappings or carry explicit independent owners.
- Shared resources use explicit cost owners and allocation rules rather than charging everything to the first creator.
- Tag ownerless resources as **unallocated/orphaned** and feed them into reconciliation.

### 11.3. One Workspace Maps to Many Provider Resources

Workspace `ws-174` may span a VM, PVC, gateway, DB sandbox, and cache—each billed under separate provider IDs. Maintain mappings:

~~~text
workspace ws-174
  -> compute vm-921
  -> volume pvc-174
  -> database sandbox-db-273
  -> gateway endpoint gw-41
  -> credential lease lease-884
~~~

If multiple workspaces share one database, never bill 100% of it to one workspace. Allocate by usage (storage/requests/connections), quota reservations, or published sharing rules—disclosing **accuracy bounds and assumptions**.

### 11.4. Shared Platform Overhead

~~~text
Total workspace platform cost
  = directly attributable resource cost
  + allocated shared platform overhead
  + approved reservation/idle capacity allocation
~~~

Shared overhead can split by active workspace hours, resource requests, session counts, developer headcount, or fixed team weights. No single formula fits all. Pick one that is **fair, explainable, and stable**, version the policy, and avoid retroactive restatements without notice.

## 12. Showback, Chargeback, and Unit Economics

### 12.1. Showback Differs from Chargeback

- **Showback:** surfaces spend and usage to teams so they understand, forecast, and optimize without transferring accounting budgets.
- **Chargeback:** allocates or bills actual spend to team budgets/cost centers per finance rules.
- **Shared-cost allocation:** distributes shared infrastructure according to agreed formulas.

Start with trustworthy showback before enforcing chargeback. If resource attribution is incomplete or shared costs rely on rough estimates, chargeback triggers disputes and perverse optimization.

### 12.2. Useful Unit Economics

| Unit Metric | Suggested Formula | Question Answered |
|---|---|---|
| **Cost per active workspace-hour** | Workspace cost / active workspace hours | What does one working hour cost? |
| **Cost per productive workspace-hour** | Workspace cost / defined productive hours | Spend per genuinely productive time |
| **Cost per developer-month** | Total allocated cost / monthly active developers | Average platform spend per engineer |
| **Cost per first successful setup** | Onboarding/workspace cost / successful setups | Is onboarding cost-efficient? |
| **Idle compute cost ratio** | Idle compute cost / total compute cost | Share wasted on idle compute |
| **Suspended storage cost** | Storage/snapshot cost while suspended | Ongoing holding spend when stopped |
| **Cost per build/test run** | Compute+dependency cost / valid runs | Are build/test cycles cost-effective? |
| **Cost per team/project** | Direct + allocated shared cost | Which teams drive resource demand? |

Define **productive hours** using task states or published proxies—never keystroke counts. You might proxy with "workspace ready with at least one passing test/build task in the session," clearly labeled as a proxy rather than individual performance scoring.

### 12.3. Simple Calculation Example

Suppose a workspace uses compute 8 hours/day × 20 days × 0.20 currency units/hour; storage 30 GB × 0.02 currency units/GB-day × 30 days; and allocated shared overhead of 5 currency units/month:

~~~text
Compute cost = 8 × 20 × 0.20 = 32
Storage cost = 30 × 0.02 × 30 = 18
Shared overhead = 5
Estimated monthly total = 32 + 18 + 5 = 55 units
~~~

Unit rates are **hypothetical numbers illustrating the math**, not vendor or corporate prices. This omits egress, snapshots, DB sandboxes, licenses, taxes/discounts, minimums, and reservations. Real accounting must use verified billing exports and rate cards.

### 12.4. Why "Cost per Workspace" Alone Misleads

Two workspaces can cost the same while yielding opposite value: one builds a monorepo in 20 minutes and passes tests; another stalls on registries/network for 3 hours before failing. Optimizing solely for cost/workspace-hour tempts cutting RAM or shrinking autosuspend timeouts until tasks break. Pair **cost per successful developer task** with latency, reliability, and support ticket metrics.

## 13. Budgets, Alerts, and Threshold Actions

### 13.1. Budgets Differ from Quotas

- **Budget:** spending cap or plan over a financial period.
- **Quota:** resource/usage limit granted to a user, team, or project.
- **Rate limit:** cap on operation speed or frequency.
- **Capacity:** physical or service-level supply available.

A team can have remaining budget while out of quota, or remaining quota while a region runs out of capacity. The portal must distinguish each cause.

### 13.2. Recommended Alert Thresholds

| Level | Action |
|---|---|
| Forecast warning | Projected end-of-period spend exceeds budget; notify owner and FinOps |
| 70–80% consumed | Alert and highlight top cost drivers |
| 90% consumed | Review profiles, idle hours, storage; tighten bursts per policy |
| 100% consumed | Block or require approval for high-cost new resources per policy |
| Unexpected spike | Alert on anomaly even before hitting budget |

Thresholds are examples, not universal defaults. Billing export delays make budget alerts unsuitable for real-time enforcement; rely on quotas and runtime limits to cap immediate usage.

### 13.3. Ordered Response to Budget Overruns

1. Identify whether compute, storage, egress, DBs, snapshots, logs, or licenses drove the increase.
2. Identify owning resources, workspaces, teams, and onset timestamps.
3. Check for critical active tasks before suspending or resizing.
4. Recommend profile downsizing, safe cache cleanup, idle suspension, or expiring old resources.
5. If incidents/deadlines require keeping resources, record a time-bound exception with owner and justification.
6. Notify developers of any impact and log decisions.
7. Track post-change spend and confirm task success rates do not degrade.

Never auto-delete volumes simply because a budget threshold tripped—unpushed source, retained snapshots, or active dependencies could be destroyed.

### 13.4. Forecasting and Anomaly Detection

Watch for compute-hours rising faster than developer/workspace counts; storage growing while compute stays flat; egress spiking after dependency updates; GPUs held long-term at low utilization; DB sandbox or NAT gateway spend rising out of proportion to usage; or cost jumps after changing autosuspend/retention rules. Alerts need baselines, seasonality, confidence bounds, and owners. Legitimate onboarding waves or workshops can spike spend; never auto-suspend all workspaces solely on a statistical threshold.

## 14. Optimizing Costs Without Degrading Developer Experience

### 14.1. Cost Levers

| Lever | Cost Impact | UX Risks to Monitor |
|---|---|---|
| Idle autosuspend | Cuts idle compute | Resume latency, task interruption |
| Profile right-sizing | Eliminates excess CPU/RAM | Slow builds/tests, OOM kills |
| Cache reuse | Cuts network/build time and compute | Cache poisoning, stale artifacts |
| Image prebuilds | Shortens bootstrap time | Image storage, patch/update overhead |
| Storage lifecycles | Cuts disk/snapshot spend | Losing unpushed files or needed caches |
| Resource TTL / cleanup | Eliminates orphaned resources | Deleting active sandboxes |
| Shared services | Fewer instances | Tenant isolation, noisy neighbors |
| Scheduling / packing | Higher node efficiency | Contention and tail latency |
| Region selection | Can reduce latency/egress | Data residency and capacity |
| Budget visibility | Shapes creation behavior | Avoid discouraging legitimate work |

### 14.2. Percentile-Based Right-Sizing

Never size profiles off one outlier spike or simple averages. Inspect P50/P90/P95 usage per project type and task, picking requests/limits with sensible headroom. For RAM, peaks and OOMs matter most; for CPU, throttling and task duration matter most; for storage, growth rates and cache-rebuild penalties matter most.

Pilot profile adjustments on a test group and measure bootstrap/resume times, P50/P95 build/test latency, OOM/throttling/evictions, developer task completion, and actual metered spend.

### 14.3. Caches and Image Prebuilds

Caches save registry load, build time, and egress while consuming storage. Isolate writable caches across trust levels/tenants; enforce versioned keys and integrity checks; expire via last-access TTLs for regenerable items; keep secrets and restricted data out of shared caches; and monitor hit ratios, storage GB-months, and time saved.

Prebuilt images speed bootstraps yet need scanning, provenance, updates, and pruning of old tags. Retaining every historical image simply shifts spend from compute to registry storage.

### 14.4. Storage Lifecycles Must Distinguish Source, Caches, and Artifacts

| Data Type | Recommended Policy |
|---|---|
| Unpushed source / local commits | Warnings, persistence, or backups per contract |
| Dependency caches | Evictable/regenerable with quotas and TTLs |
| Build artifacts | Retain per test/debug needs and retention rules |
| IDE settings | Persist essential personal configs with size caps |
| Logs / traces | Short policy-governed retention with redaction |
| Database volumes | Dedicated TTLs, snapshots/backups as required |
| Restricted datasets | Dedicated region, owner, access, and deletion policies |

Never apply one uniform TTL to every data category. Clearly disclose what disappears when a user selects **Delete workspace**.

## 15. Embedding Resource Profiles and Budgets into Self-Service Workflows

Developers should not calculate vCPUs, memorize node pricing, or guess quotas before starting work. The IDP turns infrastructure choices into **understandable profiles with explicit limits and cost estimates**.

### 15.1. Versioned Development Profiles

A profile can declare:

| Field | Purpose |
|---|---|
| Profile name / version | Identifies supported configuration |
| Project type | Frontend, API, Java monorepo, data/ML |
| CPU / RAM / storage | Requests, limits, persistent and ephemeral disk |
| Architecture / region | Approved node pools and regions |
| GPU class | Accelerator type and quota if needed |
| Idle policy | Suspend timeout and long-task exemptions |
| Maximum lifetime | TTL and renewal conditions |
| Storage retention | Volume/snapshot hold duration after suspend/delete |
| Dependency bindings | Linked DB/cache/queue sandboxes |
| Cost owner | Team, project, cost center |
| Budget class | Thresholds and cost policies |
| Support owner | Operating team and docs |

### 15.2. YAML Profile Example

This is an **illustrative organization-designed schema**, not a built-in Kubernetes or Backstage API:

~~~yaml
apiVersion: platform.example/v1
kind: WorkspaceProfile
metadata:
  name: java-monorepo-large
  version: "2026.12"
spec:
  projectType: java-monorepo
  resources:
    requests:
      cpu: "8"
      memory: "16Gi"
    limits:
      cpu: "12"
      memory: "24Gi"
    persistentStorage: "60Gi"
    ephemeralStorage: "12Gi"
  placement:
    regions:
      - approved-dev-region-a
    architecture:
      - amd64
  lifecycle:
    idleSuspendMinutes: 45
    maxLifetimeHours: 168
    volumeRetentionHoursAfterExpiry: 72
  quota:
    maxActivePerUser: 2
    maxActivePerTeam: 20
  cost:
    owner: team:commerce
    costCenter: cc-commerce
    budgetClass: engineering-standard
  support:
    ownerGroup: group:platform-developer-experience
~~~

Values are illustrative; validate against real scheduler limits, regions, storage classes, quotas, and rate cards. Profile versions need changelogs and migration paths—never silently alter active profiles without impact reviews.

### 15.3. Workspace Creation Flow

1. Developer opens a Component or template in the service catalog.
2. IDP suggests profiles matching project type and data constraints.
3. Portal displays CPU/RAM/storage, region, idle policy, TTL, remaining quota, and cost estimates if rate cards exist.
4. Backend validates identity, owner, quotas, budgets, and policies.
5. Provisioner creates compute, volumes, network, dependency bindings, and cost metadata.
6. Workspace bootstraps and runs acceptance checks.
7. Portal displays status, suspend/expiry times, cost estimate, usage, and management controls.
8. On suspend/resume/resize/delete, backend updates resource mappings, audits, and billing attribution.

**Workspace creation succeeding** does not mean dependency sandboxes are ready or tests passed. Separate statuses and errors per layer.

### 15.4. Presenting Pricing Without Misleading Users

The portal can show:

- **Estimated hourly cost** for the compute profile.
- **Estimated storage cost** based on volume size and retention.
- **Estimated suspended cost** for retained storage/gateways/dependencies.
- Explicitly marked **not included** items like egress, managed DB usage, or unmeasured shared overhead.
- Budget owner, remaining quota, and billing data freshness timestamp.

Never display a bare "$0.20/hour" label if it covers CPU only while hiding RAM, disk, NAT, DB, or licensing charges. State **estimates, assumptions, rate-card source, and timestamps**.

## 16. Cost Visibility and Dashboards for Developers, Teams, and Platform

Different audiences need different granularity. Developers want status on their own workspaces; team leads want project totals; FinOps reconciles billing exports; platform engineers track capacity and cost drivers.

### 16.1. Three Views

| Audience | Useful Information | Actions |
|---|---|---|
| **Developer** | Active/idle/suspended workspaces, profile, storage used, expiry, estimates | Suspend, resize, clean up, renew |
| **Team lead / service owner** | Cost by Component/profile, workspace counts, quotas, idle/storage trends | Adjust profile/quotas, clean up, optimize |
| **Platform / FinOps** | Billing exports, unallocated spend, shared overhead, capacity, forecasts | Tune policies, reservations, node pools |

### 16.2. Minimum Workspace Dashboard

Include:

- Total compute hours split by active, idle, and suspended.
- CPU/RAM requests vs. P50/P95 actual usage.
- Persistent storage by team/profile and growth rate.
- Spend by team, project, profile, region, and resource type.
- Share of resources with complete owner/cost-center tags.
- Idle and suspended spend.
- Pending workspace requests and queue wait times.
- Orphaned resources, cleanup failures, and age.
- End-of-period forecasts and budget variance.
- Developer task success, resume latency, and support tickets.

Support drill-downs from team → project → workspace → provider resource ID within viewer permissions. Never expose private info or another team's costs to unauthorized viewers.

### 16.3. Data Freshness and Accuracy

Billing exports can lag hours or days; live usage telemetry updates faster yet is not an invoice. Separate:

- **Near-real-time usage:** CPU/RAM/storage/active sessions.
- **Estimated cost:** usage × rate card, potentially excluding discounts/commitments/taxes.
- **Provider billed cost:** billing export figures with lag and adjustments.
- **Allocated cost:** billed cost after applying shared-cost allocation rules.

Label every dashboard with timestamps, data sources, currency, units, and estimate vs. final status. Never compare today's estimates directly against finalized invoices as identical numbers.

### 16.4. Reconciliation

Periodically compare:

1. IDP workspace inventory.
2. Provider resource inventory.
3. Billing exports / cost usage records.
4. Owner, team, and cost-center metadata.
5. Completed lifecycle operations.

Flag provider resources lacking workspace mappings, deleted workspaces with live resources, owner-tagged resources missing cost centers, or unmapped meters. Surface unattributable items explicitly as **unallocated** instead of quietly spreading them evenly across teams.

## 17. Governance: Owners, Budgets, and Exceptions

### 17.1. Suggested RACI

| Activity | Platform Team | Team / Service Owner | FinOps / Finance | Security |
|---|---|---|---|---|
| Design profiles | R/A | C | C | C |
| Select profile for project | C | R/A | I | C |
| Team quotas | R | C | A/C | I |
| Cost allocation rules | R | C | A | I |
| TTL / cleanup policy | R/A | C | C | C |
| Data retention | C | R | I | A/C |
| Budget exceptions | C | R | A | C |
| Orphaned resource incidents | R/A | C | C | C |

Adjust R/A/C/I to your organization. What matters is that every profile, budget, and exception has an **accountable owner** rather than an unmonitored metadata field.

### 17.2. Budget Exceptions

A team needing GPU workspaces for a 3-week model trial can request an exception specifying:

- Principal/team and project.
- Profile/resource class, region, and workspace count.
- Purpose, duration, estimated cost, and budget owner.
- TTL, idle policy, and target datasets.
- Approver and expiration date.
- Teardown plan, authorized artifact exports, and cleanup.

Exceptions never become permanent quotas. On expiry, review or auto-revoke per policy; extensions require a new request with updated rationale and cost forecast.

### 17.3. Avoiding Local Optimization Traps

One team might slash workspace costs by dumping all builds onto shared CI runners—driving CI bills and queue times up. Or they shrink workspace storage and force full dependency redownloads every session—spiking egress and build times. FinOps must evaluate **total developer workflow cost**, not workspace meters in isolation.

## 18. Resource and Cost Runbooks

### 18.1. Idle Workspaces Keep Burning Compute

**Symptom:** dashboard shows low active sessions while compute hours climb.

**Response:**

1. Check idle definitions, gateway/session signals, and task markers.
2. Verify whether background processes are legitimate long builds/tests.
3. Confirm the controller receives idle events and suspend operations are not failing.
4. Verify Pods/VMs actually stopped rather than staying held by reservations or provider state.
5. If policy is sound yet the controller failed, fix lifecycle automation and reconcile compute billing.
6. If idle thresholds miss the mark, pilot adjustments by profile and measure resume/interruption impact.

**Do not:** suspend all workspaces purely on low CPU.

### 18.2. Workspace Cannot Resume Due to Capacity

**Symptom:** user clicks resume and gets stuck pending.

**Response:**

1. Check user/team quotas, budgets, node allocatable capacity, and pending reasons.
2. Check if the profile requires specific architectures, GPUs, regions, or storage topologies.
3. Separate pool-wide capacity exhaustion from node fragmentation or affinity constraints.
4. Apply published queueing/priority/fairness rules; never bypass data residency.
5. If a smaller approved profile is viable, show trade-offs and let the user choose.
6. Update capacity forecasts if queue wait times breach SLOs.

**Do not:** provision out-of-policy production nodes/roles just to unblock one pending request.

### 18.3. Storage Spend Climbs Despite Suspended Workspaces

**Symptom:** compute spend dropped, yet total invoices barely moved.

**Response:**

1. Break down PVCs, snapshots, backups, caches, logs, and dependency volumes.
2. Check storage owners, retention rules, last access, and growth rates.
3. Distinguish evictable/regenerable caches from unpushed source that must stay.
4. Audit snapshots for valid retention vs. orphans.
5. Notify owners of expiring data; delete only per policy and exact resource ID.
6. Measure storage spend post-cleanup alongside resume/rebuild success rates.

**Do not:** wipe all volumes belonging to suspended workspaces.

### 18.4. Team Exceeds Budget

**Symptom:** forecast exceeds budget or bills spike unexpectedly.

**Response:**

1. Break spend down across compute, storage, egress, dependencies, gateways, logs, and licenses.
2. Identify top workspaces/profiles and recent changes coinciding with the spike.
3. Audit idle hours, profile sizing, image/cache growth, and orphaned resources.
4. Check with cost owners about active tasks and deadlines.
5. Propose idle suspends, right-sizing, TTL/cleanup, or time-bound budget exceptions.
6. Monitor impacts on build/test times, task success, and support tickets.

**Do not:** slash quotas across the board without differentiating workloads or notifying teams.

### 18.5. Orphaned Resources After Workspace Deletion

**Symptom:** workspace record shows deleted, yet provider inventory holds disks, IPs, DBs, or roles.

**Response:**

1. Trace operation ID and workspace → provider resource ID mappings.
2. Check retention/legal holds and whether other consumers share the resource.
3. Verify ownership and cleanup permissions.
4. Reconcile provider state and run controlled cleanup.
5. Confirm resources are inactive and billing meters stopped at the source.
6. Update state/errors, alert on SLA breaches, and patch controller bugs.

**Do not:** delete by name prefixes or merely because resources vanished from the portal UI.

### 18.6. Developer Autosuspended Mid-Build

**Symptom:** workspace halts while compilers or tests are running.

**Response:**

1. Verify whether idle detectors recognize active process/task markers.
2. Check whether grace periods and pre-suspend warnings fired.
3. Check whether checkpoints, logs, and artifacts survived per contract.
4. Add bounded, time-limited suspend exemptions for long task types if warranted.
5. Track false-positive suspends and resume latency post-fix.

**Do not:** set every workspace to never-suspend to work around one edge case.

## 19. KPIs: Balancing FinOps and Developer Experience

| KPI | Suggested Definition | Question |
|---|---|---|
| **Cost per productive workspace-hour** | Total allocated cost / productive hours per published proxy | Spend per genuinely useful work time |
| **Idle compute cost ratio** | Idle compute cost / total compute cost | Compute waste share |
| **Suspended storage cost** | Storage/snapshot cost while compute is suspended | Holding cost for stopped workspaces |
| **Workspace utilization** | Usage/requests or active/available time as defined | Are allocations right-sized? |
| **Right-sizing opportunity** | Workspaces chronically under/over profile bounds | Which profiles need tuning? |
| **Quota rejection rate** | Valid requests rejected for quota / total valid requests | Are quotas too restrictive? |
| **Resume latency P50/P95** | From resume request to READY/connectable | Is autosuspend creating friction? |
| **Time-to-first-productive-task** | From opening workspace to passing test/build task | How fast can engineers start? |
| **Cleanup completion rate** | Resources reclaimed/retained per policy / total due for cleanup | Is lifecycle teardown reliable? |
| **Orphaned resource cost** | Cost of resources lacking valid owners or leases | Preventable cost leakage |
| **Budget forecast variance** | Actual or final spend vs. forecast | Are forecasts reliable? |
| **Developer task completion** | Usability study tasks completed / attempted | Do cost controls preserve UX? |
| **Support ticket rate** | Workspace/cost tickets per developer or workspace | Are policies understandable? |

### 19.1. KPI Calculation Example

In one month, a team logs 1,000 compute hours, 250 of which were classified as idle prior to autosuspend. Total compute spend is 200 currency units; idle spend at the same rate equals 50 units.

~~~text
Idle compute cost ratio = 50 / 200 × 100% = 25%
Active compute cost = 200 - 50 = 150 units
~~~

This example is hypothetical. Agree on idle definitions and rate cards upfront; if idle reservations bill differently than active usage, allocation math changes. This KPI excludes storage, dependencies, and shared overhead.

### 19.2. Slice Before Drawing Conclusions

Analyze by team, project type, profile, region, local/remote, workspace age, active/suspended, storage class, and task category. Healthy P50 metrics can hide slow P95 resumes; low average CPU can mask throttled monorepos. Never downsize resources on one global average.

### 19.3. Avoid Perverse Incentives

Charging back compute hours alone pushes teams onto CI or shared services without lowering total spend. Rewarding low workspace counts pushes engineers into keeping one giant workspace running forever. Monitor **cost per successful task**, task completion, build/test latency, utilization, and support tickets together.

## 20. Implementation Roadmap for Platform Teams

1. **Inventory:** existing workspaces, compute, storage, dependencies, gateways, caches, logs, and owners.
2. **Standardize metadata:** workspace ID, team, component, cost center, profile, region, resource IDs, and lifecycle events.
3. **Define profiles:** Small/Medium/Large/specialized backed by usage data, quotas, and support owners.
4. **Define lifecycles:** idle, suspend, resume, max lifetime, retention, delete, and cleanup verification.
5. **Add quotas/fairness:** per-user/team/project caps, bursts, priorities, and capacity dashboards.
6. **Connect billing:** rate cards, billing exports, cost allocation, and reconciliation.
7. **Launch showback:** give developers and teams estimates, actuals, suspended storage, and cost drivers.
8. **Pilot autosuspend/right-sizing:** test per profile; measure task interruptions, resume latency, and savings.
9. **Establish runbooks and budget alerts:** owners, thresholds, exceptions, and triage steps.
10. **Expand under control:** add GPUs, regions, previews, and dependency costs once attribution and lifecycle cleanup prove reliable.

### 20.1. A Useful MVP

An MVP can start with one local/remote profile, one pilot team, workspace ID/owner/cost center metadata, idle suspend plus deletion with verified cleanup, basic quotas, a usage dashboard, and showback estimates. Delay formal chargeback until billing attribution is trustworthy.

First goal: answer **which workspaces are running, who owns them, what resources remain, why anything wasn't deleted, and what estimated/actual spend looks like**.

## 21. Case Study Exercise: Managing Workspaces for the Commerce Group

**Context:** An organization has 120 developers using remote workspaces across a TypeScript frontend, a Java monorepo, and Python data workers. Commerce has 40 developers, Data has 20, Platform has 12, and the rest sit in other teams—each with its own cost center. Workspaces span VMs/Pods, persistent volumes, gateways, image caches, and database sandboxes.

Current snapshot:

- 240 workspace records exist, with 90 having zero sessions in 24 hours.
- 35 idle workspaces still keep compute running.
- Persistent storage totals 8 TiB, 30% of which is rarely used caches/artifacts.
- 18 database sandbox instances have no living workspace owner.
- Morning P95 resume latency hits 7 minutes.
- Data uses GPUs in bursts and occasionally holds accelerators over weekends.
- Monthly spend jumped 28%, while 15% of billed resources lack cost-center tags.

### Requirements

1. **Inventory:** separate workspace records from compute, volumes, DB sandboxes, gateways, and caches; identify which continue accruing costs post-suspend.
2. **Lifecycle:** propose idle timeouts, max lifetimes, retention, and pre-expiry alerts for daily, PR, and GPU workspaces.
3. **Sizing:** define three CPU/RAM/storage profiles plus one GPU profile; explain how to measure before formal rollout.
4. **Quotas/fairness:** propose per-user/team quotas and burst/priority rules for morning resume spikes.
5. **Capacity:** explain why large workspaces sit pending despite spare total CPU; list signals to monitor.
6. **Cost allocation:** specify minimum metadata linking workspaces, provider resources, and cost centers; handle the 15% unallocated spend.
7. **Autosuspend:** design long-test exemptions, grace periods, and resume flows without surveilling terminal content.
8. **Storage:** categorize unpushed source, caches, artifacts, DB volumes, and snapshots; design safe cleanup.
9. **Budgets:** propose 70/90/100% alerts and actions that protect running tasks.
10. **KPIs:** select at least three FinOps KPIs and three Developer Experience KPIs with denominators.
11. **Runbook:** handle the 18 orphaned DB sandboxes and PVCs surviving deleted workspaces.
12. **Pilot:** select one team/profile to trial right-sizing/autosuspend and design before/after comparisons.

### Solution Hints

Do not treat 90 workspaces with zero 24-hour sessions as automatic deletion candidates. Separate idle compute, storage, and dependency leases; check long-running tasks and owners. Start with warned compute suspension, retain volumes per published TTLs, then clean up expired resources by provider ID. Check consumers/retention on orphaned DB sandboxes before deprovisioning.

Quotas must reflect profile mix and concurrency. High morning P95 resume times can stem from node fragmentation, GPU pools, volume attachments, or registry cold starts—inspect pending reasons rather than blindly buying CPUs. Cost attribution needs workspace/resource IDs, team/cost center, profile, region, and timestamps; expose the 15% as unallocated and reconcile it.

For the pilot, compare cost per productive task, idle compute ratio, P95 resume, build/test latency, cleanup completion, and support tickets—never raw total bills alone, since task volume and profile mix shift across periods.

### Evaluation Rubric

| Criterion | Passes When |
|---|---|
| **Lifecycle** | Separates idle, suspend, expiry, delete, and retention |
| **Resource sizing** | Driven by workloads, peak measurements, and latency—not arbitrary guesses |
| **Fairness** | Explicit quotas, queueing, priorities, and bursts |
| **FinOps** | Direct/shared costs, owners, and unallocated spend clearly explained |
| **Data safety** | Never wipes unpushed source or policy-retained resources |
| **Developer Experience** | Covers resume SLOs, warnings, and remediation |
| **Operations** | Tracks provider ID mappings, runbooks, and verified cleanup |

## 22. Self-Check Questions

1. How does a workspace differ from a session and a dependency lease?
2. Why does deleting a Pod not end all workspace costs?
3. Distinguish idle timeout, maximum lifetime, and data retention.
4. Why is low CPU insufficient to decide a workspace can suspend?
5. How do request, limit, usage, and allocatable differ in Kubernetes?
6. Why do quotas not guarantee the scheduler always has capacity?
7. What causes a large workspace to stay pending when a cluster has spare total CPU?
8. What data or work can preemption destroy?
9. Which costs does autosuspend reduce, and which costs can continue?
10. Must the resource owner and cost owner always be the same entity?
11. How does showback differ from chargeback, and why start with showback?
12. Why does shared platform overhead require published allocation rules?
13. How does a budget differ from a quota and from capacity?
14. Why do budget alerts not replace runtime quotas?
15. How should "productive" be defined in cost per productive workspace-hour?
16. Why can right-sizing purely on average CPU worsen Developer Experience?
17. Which costs do prebuilt caches cut, and what new costs or risks do they introduce?
18. While a workspace is suspended, which data can keep accruing charges?
19. Which metadata links billing exports back to workspaces and teams?
20. Why should ownerless resources be flagged unallocated instead of split evenly across teams?
21. Should hitting a budget limit automatically delete volumes? Explain.
22. Which KPI reveals when autosuspend is overly aggressive?
23. How do you distinguish a capacity shortage from node fragmentation?
24. Why track cost per successful task alongside total spend?
25. In what order should a deleted workspace's leftover database sandbox be cleaned up?

## Reference Glossary

| Term | Meaning |
|---|---|
| **TTL** | Maximum lifetime or lease duration of a workspace or resource |
| **Idle timeout** | Inactivity duration prior to suspension |
| **Retention** | Duration data/resources persist following a lifecycle event |
| **Right-sizing** | Adjusting resource allocations to measured workload demand |
| **Quota** | Limit on permitted resource allocations or usage |
| **Fair-share** | Capacity allocation across teams by weights or demand |
| **Headroom** | Buffer capacity reserved for peaks, rollouts, and failures |
| **Fragmentation** | Spare aggregate capacity scattered across nodes so requests cannot fit |
| **Showback** | Surfacing spend to owners to drive awareness and optimization |
| **Chargeback** | Billing or allocating spend directly into team budgets/cost centers |
| **Cost allocation** | Attributing direct and shared costs to owners or cost units |
| **Unit economics** | Cost measured per unit of output or task |
| **Orphaned resource** | Surviving resource lacking a valid owner or lease |
| **Reconciliation** | Cross-checking inventories, lifecycle events, and billing records |

## Conclusion

**Managing workspace lifetimes, resources, and costs** requires governing **compute, storage, dependencies, networks, and data lifecycles** alongside quotas, capacity, owners, and budgets. Idle timeouts, suspend, TTLs, and deletion carry distinct meanings; autoscaling must respect fairness and fragmentation; cost allocation must connect workspaces to provider resources and cost centers; and showback must stay transparent about sources, lags, and assumptions.

In an **Internal Developer Platform**, embed these rules into **development profiles, the service catalog, self-service APIs, the portal, and daily operations**. Developers should see which profile fits, what resources are allocated, when workspaces suspend or expire, and estimated costs. The platform team must verify cost optimizations never harm **time-to-first-task, build/test speed, resume reliability, and task completion**—delivering efficient resource use, transparent attribution, and environments ready whenever engineers need them.
