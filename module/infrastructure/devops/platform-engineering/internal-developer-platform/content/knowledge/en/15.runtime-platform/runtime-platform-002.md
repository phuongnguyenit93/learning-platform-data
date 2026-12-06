# Mapping Application Needs to Containers, Virtual Machines, or Managed Services

## 1. Start from Application Needs, Not Technology Names

In an **Internal Developer Platform (IDP)**, developers want to create services, background tasks, scheduled jobs, or data stores with clear requirements: respond to requests within deadlines, process messages without duplication, keep data secure, and operate reliably in the chosen environment. Users do not necessarily want to pick clusters, virtual machines, network subnets, image hosts, or OS patching procedures themselves.

**The runtime platform challenge** is turning those requirements into a sound deployment choice: running the application in orchestrated containers, on virtual machines (VMs), or on a provider-operated execution/managed service. This is part of designing an Internal Developer Platform as an **internal product**: keeping the developer experience focused on workload intent while the platform team builds golden paths, guardrails, self-service APIs, the service catalog, and observability.

For example, an organization needs to deploy:

- `orders-api`: stateless HTTP API, deployed frequently, depends on a database, and requires predictable latency.
- `payment-events-worker`: asynchronous queue consumer, scales with backlog, has idempotency and dead-letter logic.
- `daily-reconciliation`: scheduled reconciliation job with deadlines, CPU-intensive for short bursts.
- `legacy-reporting`: legacy application supporting only a specific OS version, native libraries, and per-host licensing.
- Shared PostgreSQL or message broker: requires backups, replication, patching, recovery capability, and skilled operators.

Putting everything onto Kubernetes simply because "we already have a cluster," or defaulting to VMs because "the app team knows SSH," ignores the execution contract and total operational cost. Conversely, using managed services for everything is not always viable when a workload has specific kernel, runtime, network, or data requirements.

**Core principle:** choose the execution model from **hard constraints → non-functional needs → operational responsibilities → experimental evidence**. Never pick technology solely based on the platform builder's preference.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish containers, VMs, and managed service models by **responsibility boundaries**, not merely packaging format.
2. Gather enough workload requirements to choose a runtime and explicitly record unknowns.
3. Build a decision process with hard constraints, trade-offs, reviews, and exceptions.
4. Map HTTP services, queue workers, scheduled jobs, legacy apps, and stateful data onto appropriate golden paths.
5. Design API contracts and a catalog displaying intent, placement, policy, and actual state.
6. Benchmark, estimate costs, track SLOs, and re-evaluate when requirements change.

## 2. Distinguishing Packaging Layer, Execution Layer, and Managed Level

The terms "container," "virtual machine," and "managed service" often appear in the same list of options, yet **they are not three mutually exclusive categories**.

- **Container** is a way of packaging processes and dependencies; containers still need a host to run on (which may be a VM). Containers can run under an organization-operated orchestration cluster or in a managed container service.
- **VM** provides a virtualized OS/compute environment. A VM can run an application directly, run a container runtime, or serve as a Kubernetes worker node.
- **Managed service** describes **the share of operational responsibility assumed by a provider or platform team**. For example, managed container runtimes, application hosting, function-as-a-service, managed databases, managed queues, and managed Kubernetes control planes all have different responsibility boundaries.

Thus, a workload can simultaneously be a **containerized application running on a managed container service**, while a managed database is still built on underlying compute resources that the application team does not administer directly.

### Four axes to describe independently

| Axis | Typical values | Question |
| --- | --- | --- |
| **Packaging** | Container image, VM image, application bundle, function package | How is the artifact built, pinned, and released? |
| **Compute environment** | VM, container host, Kubernetes, managed execution runtime | Who controls the OS, process lifecycle, and scheduling? |
| **Managed service level** | Self-managed, managed control plane, managed application runtime, fully managed data service | Who patches, scales, backs up, and recovers? |
| **Workload type** | Online service, worker, scheduled/batch job, stateful data service | How do requests, messages, schedules, and data behave? |

This avoids a critical misconception: **raising the managed level reduces your team's infrastructure operations, but does not transfer application correctness, data, IAM, or security configuration responsibility to the provider**.

## 3. Map of Common Runtime Options

| Option | Developer provides | Platform/provider assumes | Points to verify |
| --- | --- | --- | --- |
| **Container orchestrator** (e.g., Kubernetes) | Image, resource profile, probes, identity, deployment intent | Scheduling, rollout, service routing, and cluster services per contract | Cluster operations, policy, capacity, network, observability |
| **Managed container execution** | Container image, entrypoint, service/job config | Product-dependent: compute provisioning, routing, scaling, host patching | Cold start, execution duration, network, state, quota, region |
| **VM with standard image** | Application bundle/container and required config | Hypervisor/VM provisioning; org usually retains guest OS and app responsibility | OS patching, hardening, reboots, backup, autoscaling, agents |
| **Managed application/PaaS** | Code or artifact, runtime config | Build/run/route/scale per service capabilities | Runtime versions, filesystem, connection limits, portability |
| **Functions/event execution** | Handler, dependencies, event bindings | Runtime scheduling/invocation per platform | Timeouts, cold start, concurrency, delivery/retry semantics |
| **Managed database/queue/cache** | Schema, client config, data policy, capacity tier | Partial or most engine operations, patching/backup/replication per tier | Data ownership, HA/DR, access, migration, quotas, restore |
| **Specialized VM/host** | Native binary, OS/drivers, and application lifecycle | VM/host orchestration, network/backup per boundary | Kernel/driver/licensing and operational skills |

The names in this table are **capability categories**, not product guarantees. One managed container service may support long-running jobs while another enforces duration caps; one PaaS may allow private networking configuration while another does not. Final choices must rely on actual features/regions/versions and the terms of the provider approved by the organization.

### Operational responsibilities viewed by layer

~~~mermaid
flowchart TD
    A[Application needs] --> B[Contract: kind, SLO, state, policy]
    B --> C{Hard requirements?}
    C -->|Kernel/OS/native control| D[VM or specialized environment]
    C -->|Supported on managed runtime| E[Managed execution]
    C -->|Needs orchestration/custom controllers| F[Container orchestrator]
    B --> G[Separate data dependencies]
    G --> H{Managed DB/queue eligible?}
    H -->|Yes| I[Managed data service]
    H -->|No| J[Self-managed with clear ownership]
    D --> K[Policy + identity + telemetry]
    E --> K
    F --> K
    I --> K
    J --> K
~~~

This diagram serves as an **exploration guide**; there is no blanket rule that every app needing OS control must use a dedicated VM. If a managed runtime already satisfies all requirements and policies, it can still be selected.

## 4. Gathering Requirements via a Workload Profile

The platform should ask developers to declare **intent attributes** rather than picking a provider product name too early. Every attribute must have clear meaning and a verification method.

### Input questionnaire

| Requirement group | Questions to ask | Impact on placement |
| --- | --- | --- |
| Execution type | HTTP/gRPC, consumer, scheduled job, long-running process? | Selects the appropriate service/job/worker contract |
| Execution duration | Always-on process or bounded single invocation? | Distinguishes continuous runtimes from jobs/functions |
| State persistence | Needs durable disk, host state, or external database? | Restricts ephemeral execution; requires volume/data service |
| OS & dependencies | Needs kernel modules, specific Windows/Linux, drivers, licenses? | May rule out restricted runtimes |
| Traffic | QPS, request bursts, queue backlog, batch size, and pattern | Autoscaling, capacity, cold-start, and quotas |
| Performance | p95/p99 latency, throughput, GPU, I/O, network jitter? | Placement, warm capacity, specialized hardware |
| Reliability | SLO, RTO, RPO, acceptable maintenance windows? | HA, multi-zone, failover, backup/restore |
| Data | Classification, residency, encryption, audit? | Permitted regions, IAM, networks, and services |
| Connectivity | Public/private ingress, egress, static IP, hybrid/on-prem? | Managed network support, proxies, and routing |
| Release | Deploy frequency, canary/blue-green, downtime tolerance? | Runtimes with suitable rollout and rollback |
| Ownership skills | Does the app team have OS/cluster/DB operational capability? | Managed level and platform support |
| Cost | Budget, peak/idle ratio, predictability requirements? | Pay-per-use, reserved capacity, operations |
| Compliance | Mandatory controls, vendor approvals, data retention limits? | Policy gates and reporting responsibilities |

Not every question needs to be shown to everyone. For example, a worker project template only surfaces queue binding, idempotency, and concurrency; an API template only needs exposure, port, and profile. Detailed technical properties can be derived from a **reviewed golden path**, while letting developers inspect a preview and valid limits.

### Explicitly record unverified assumptions

If a workload lacks production metrics, an approved trial profile can be chosen in dev and measured in practice. Never fabricate "5,000 RPS," "99.99% SLA," or approved data regions. When an attribute is a **hard constraint**, missing information must result in a verification-required state rather than scoring it as if known.

## 5. Distinguishing Hard Constraints from Trade-Off Criteria

Some requirements cannot be compensated by cost savings:

- Data must reside in an approved region or system.
- The runtime must support a specific OS/driver or hold required compliance certifications/scopes.
- The product must not use public ingress or may connect only over private networks.
- The workload must enforce identity, encryption, retention, and auditability per policy.
- Deadlines, execution duration limits, or persistent state needs unsupported by a runtime.
- A provider has not been approved by the organization or lacks an appropriate incident support channel.

If an option **fails to meet hard constraints**, eliminate it from the shortlist. Never use a cheap price score to "balance out" a security or residency violation.

Only then compare trade-off criteria: provisioning speed, customization level, cost, cold start, portability, operational toil, rollout capabilities, and DX. A viable option also needs evidence from POCs, benchmarks, or verified capability documentation.

### Two-gate decision flow

~~~mermaid
flowchart TD
    A[Workload profile input] --> B[Validate owner, policy, data]
    B --> C{Hard constraints clear and met?}
    C -->|No| D[BLOCKED or assessment required]
    C -->|Yes| E[Shortlist eligible runtimes]
    E --> F[Evaluate SLO, cost, ops, DX, portability]
    F --> G[POC with realistic load and failure modes]
    G --> H{Evidence meets acceptance?}
    H -->|No| I[Change profile/placement, request controlled exception]
    I --> E
    H -->|Yes| J[Approved placement + decision record]
    J --> K[Provision via IDP self-service]
    K --> L[Observed state + reassessment]
~~~

Decisions can change as load, data requirements, or provider features evolve. Always store **rationale and evidence**, not just a `runtime=kubernetes` string.

## 6. Container Orchestrator: When Consistency and Control at Scale Matter

A container orchestrator such as Kubernetes fits when the platform already has operational capability and many applications need unified **scheduling, rollouts, service discovery, policies, workload identity, autoscaling, and observability**.

### Commonly beneficial characteristics

- Applications are containerized and most state can live outside the process.
- Multiple services share infrastructure under quotas, namespaces, and security boundaries.
- Repeatable deployments via manifests/GitOps, canary, rollout, rollback, and health checks are needed.
- Always-on services, background consumers, and batch jobs all require orchestration.
- The platform team can handle cluster upgrades, network plugins, storage, admission, and incidents.

### Trade-offs

Containers provide packaging, **not absolute isolation by themselves**. Containers can share the host kernel, making security profiles, runtime isolation, cgroups, RBAC, network policies, and node permissions critical. Applications must still handle config, graceful shutdown, health, and data properly.

The organization also bears operational costs: node capacity, cluster upgrades, add-ons, networking, storage, certificates, observability, and incident response. A managed Kubernetes control plane reduces control-plane toil but does not eliminate node, workload, configuration, or application responsibilities.

### When not to choose it just because a cluster already exists

- The workload is very small, low-traffic, and a simpler managed runtime satisfies all requirements.
- The application requires an OS/driver/kernel incompatible with existing node pools.
- Stateful data demands operational recovery skills and procedures the platform does not yet possess.
- The app requires strict isolation that the current multi-tenant cluster configuration cannot deliver.
- The team lacks runbooks or cluster operational SLOs commensurate with the risk.

These are reasons to **evaluate**, not a blanket claim that "Kubernetes is unsuitable" for every similar scenario.

## 7. Virtual Machines: When Execution Environment Control Is a Core Requirement

VMs can be a sound choice when an application needs a **guest OS, kernel/drivers, filesystem, or software outside the scope of supported container/managed runtimes**. They can also serve as a controlled landing zone for legacy systems that cannot be repackaged immediately.

### Cases where VMs are typically considered

- Legacy applications tied to a specific Windows/Linux version or native binaries/installers unsupported on other runtimes.
- Need for drivers, agents, kernel features, or OS-bound licenses.
- Deep control over boot sequences, filesystems, process supervisors, or network stacks.
- Commercial software requiring a restricted list of supported host environments.
- VM-level partitioning or isolation dictated by a specific risk model and infrastructure provider.

### Non-negotiable operational obligations

For VMs whose guest OS is managed by the organization, the platform or application team must maintain **golden images**, hardening, package management, security patching, vulnerability scanning, inventory, backups, monitoring, configuration management, and update/reboot workflows. Merely "provisioning a VM and handing out SSH" is not a compliant runtime platform.

A VM contract example might require:

~~~yaml
# internal-vm-workload.yaml - illustrative schema, not a built-in cloud API
apiVersion: idp.example/v1
kind: VirtualMachineWorkload
metadata:
  name: legacy-reporting
  ownerRef: group:default/team-finance
spec:
  environment: dev
  baseImageProfile: approved-linux-legacy-compat
  computeProfile: vm-medium
  networkProfile: private-only
  access:
    interactiveLogin: restricted
    managementIdentity: managed-agent
  operations:
    patchWindowProfile: monthly-reviewed
    backupProfile: service-stateful
    monitoringProfile: vm-and-process
~~~

Profile values are placeholders and must map to organization-approved images, VM sizes, and controls. The example does not imply "monthly patching" suffices for every CVE; emergency patches may have to follow severity-based procedures.

### A VM is not automatically "safer than every container"

VMs provide a different virtualization boundary than kernel-sharing containers, yet actual security still depends on the hypervisor, guest patching, IAM, networking, backups, and hardening. A VM with public SSH open or holding long-lived private keys can carry higher risk than a well-configured managed container. Decisions must rest on a **threat model and real controls**, not slogans.

## 8. Managed Container Runtimes, PaaS, and Function Execution

Managed services let developers hand over an image or code and receive an endpoint or job execution without operating nodes or clusters directly. They are especially attractive when the platform wants to offer a **low-parameter golden path** for suitable applications.

### When managed runtimes shine

- The workload uses a language/OS and configuration supported by the provider.
- No kernel control or out-of-contract durable local disk is needed.
- State can be externalized to databases/object stores/queues and restarts are handled cleanly.
- Traffic is bursty or intermittent, making usage-based billing advantageous.
- The provider supports required networking, IAM, artifact policies, logging, deployments, and regions.
- The organization accepts the responsibility boundary and provider dependency.

### Limits that must be measured or verified

| Topic | What to verify on the specific service |
| --- | --- |
| Execution time | Max request/job duration, idle timeout, background process restrictions |
| Startup | Cold start, image pull, startup latency, and warm capacity |
| Concurrency | Requests/invocations per instance, scale limits, and quotas |
| Networking | Private ingress/egress, VPC connectivity, egress IPs, DNS/TLS |
| Storage | Ephemeral filesystem, volume support, file descriptor limits |
| Runtime | Base OS, supported languages, custom images, and native libraries |
| Identity | Workload identity, IAM mapping, secret integration, audit |
| Releases | Traffic splitting, deployment revisions, rollback, and health |
| Observability | Logs/traces, per-instance visibility, queue/job metrics |
| Cost | Per request/CPU-second, idle/warm instances, egress, and pricing tiers |

Do not claim **every** managed runtime scales to zero or supports long-running workers. Some products handle only short invocations, some run continuous container services, and some jobs enforce distinct limits. The IDP must maintain a **versioned capability catalog** for options actually approved.

### Function-as-a-service is not the default for every worker

Function execution fits small, event-driven tasks within provider bounds, but requires checking delivery semantics, burst concurrency, duration, database connections, and invocation costs. If a task runs for hours, maintains long-lived connections, or needs checkpointing/worker loops, a container job or another worker runtime may make more sense. Evaluate empirically rather than relying on the "serverless" label.

## 9. Managed Data Services: A Separate Decision from Compute Placement

A frequent architectural mistake is bundling "database on Kubernetes" or "database on VM" into the same decision as where the HTTP API runs. **The data plane has different characteristics from the compute plane**: durability, recovery, schema migrations, replication, storage, encryption, and auditing.

### Deciding where to operate data

| Component | Common options | Key concerns |
| --- | --- | --- |
| Transactional database | Managed relational DB, self-managed DB on VM/cluster | Durability, HA, backup/restore, schema, IAM, throughput |
| Cache | Managed cache, cache container/VM, local in-process cache | Eviction, consistency, persistence, cost |
| Queue/stream | Managed broker/stream, self-managed broker | Delivery, partitions, retention, DLQ, replay, lag |
| Object storage | Managed object store or equivalent system | Data locality, access policy, retention, lifecycle |
| Search/analytics | Managed engine or self-hosted cluster | Sharding, indexing, upgrades, ingestion, recovery |

A managed database can reduce engine patching and HA infrastructure toil, yet **the application team still owns schemas, queries, transactions, data quality, proper authorization, and recovery testing**. Available backups do not mean restores have been tested; a provider SLA does not guarantee business SLOs if connection pools, queries, or application migrations fail.

### Principles for stateful data

- Never store critical data in an **ephemeral container filesystem** assuming restarts will preserve it.
- Agree on RPO/RTO with the business owner and verify that backup/restore or replication meets the target.
- Explicitly define region, encryption, retention, and deletion policies.
- Track capacity growth, throughput, connection counts, and storage costs.
- Distinguish **backup**, **high availability**, and **disaster recovery**; the three concepts address different failure modes.
- For self-managed data services, prove the operations team has the skill to deploy/upgrade/backup/failover/handle incidents; never pick self-managed solely because license/service fees appear lower.

### A mixed architecture is often appropriate

~~~mermaid
flowchart LR
    A[HTTP API - managed container] --> B[Managed relational database]
    A --> C[Managed event queue]
    C --> D[Background worker - container orchestrator]
    D --> B
    E[Scheduled job - managed batch execution] --> B
    F[Legacy reporting - private VM] --> B
    G[IDP identity, policy, catalog, observability] --- A
    G --- D
    G --- E
    G --- F
~~~

This is an **example of a hybrid model**, not an assertion that all these connections are allowed by default. Networking, identity, data classification, quotas, and latency must be checked; a database should not necessarily be directly accessible by every workload.

## 10. Online Service: Choosing a Runtime by Latency, Traffic, and Rollout

For an HTTP API like `orders-api`, key inputs include traffic shape, p95/p99 latency, private/public exposure, connection behavior, state, deploy frequency, and SLOs.

### Evaluating the three paths

**Managed container/PaaS:** can be ideal when the service is stateless, connects to managed data services, needs an endpoint quickly, scales smoothly, and fits provider limits. Measure cold starts, request timeouts, concurrent requests, private networking, and cost under load.

**Container orchestrator:** often convenient when the organization runs many APIs and needs consistent routing/policy, custom rollouts, service mesh, or advanced scheduling. Account for cluster/add-on operational effort and capacity aligned with SLOs.

**VM:** appropriate when an API depends on a specific OS/driver/vendor stack or cannot yet be safely containerized. Requires an image/patching strategy, multi-instance deployment, load balancing, rollouts, and health checks. A single VM can rarely satisfy high availability requirements regardless of how fast a single machine is.

### Requirements independent of runtime

- The application handles requests with proper semantics, timeouts, and backpressure.
- Appropriate liveness/readiness or health signals; never equate process existence with business health.
- Graceful shutdown during version upgrades or scale-downs.
- Identity, TLS, private networking, rate limiting, and secret references per policy.
- Artifacts pinned by digest/immutable revision, CI/CD operating with least privilege.
- Logs/metrics/traces covering errors, latency, and saturation.

**Conclusion:** if two runtimes both meet hard constraints and SLOs, the IDP can favor the lower-ops managed path; however, it must prove there are no hidden blockers in networking, cold starts, or provider-specific quirks.

## 11. Background Worker: Mapping by Queue, Processing Time, and Backpressure

For `payment-events-worker`, the question is not "does it have an HTTP endpoint?" but rather: can the worker read an authorized queue, execute side effects correctly, acknowledge messages at the right moment, scale with backlog, and drain during rollouts?

### Capability comparison

| Aspect | Container orchestrator | Managed worker/event runtime | VM |
| --- | --- | --- | --- |
| Long-running consumer | Self-managed Deployment/worker contract | Depends on product capability | Can run persistent processes |
| Queue-based scaling | Custom/external metrics or integration | May offer event-driven scaling | Needs separate autoscaling/process orchestration |
| Broker binding | Self-integrated IAM/network/SDK | Depends on supported triggers/connectors | Manual agent, IAM/network setup |
| Shutdown/drain | Hooks, termination grace, consumer coordination | Must verify invoke/termination semantics | Process supervisor + lifecycle scripting |
| Backpressure | Adjust replicas/concurrency | Concurrency limits and quotas | Application/pool controls |
| Operations | Cluster + worker | Depends on provider contract | Guest OS + worker process |

### Non-negotiable constraints

- **Delivery semantics:** at-least-once/redelivery requires idempotent business logic; the compute provider does not solve this for you.
- **Ack/visibility timeout:** must match processing duration and side-effect commit order.
- **DLQ/replay:** who inspects poison messages, how long are they kept, and who is authorized to replay?
- **Concurrency:** adding workers can overload downstreams or break ordering guarantees.
- **Scale-to-zero:** use only if broker wakeup mechanics and latency/retention allow it.
- **Stateful local processing:** needs checkpoints, durable state, or a recovery plan; never rely on volatile local disks.

**Selection example:** a short-lived, stateless consumer with a supported event trigger can fit managed event execution. A worker holding persistent broker sessions, processing continuously, and coordinating partitions may fit better on an orchestrator. A legacy program tied to uncontainerized native libraries can run on a monitored VM with a runbook while planning migration.

## 12. Scheduled Jobs and Batch: Think in Runs, Not Always-On Processes

A job like `daily-reconciliation` runs daily, processes a bounded dataset, and exits. Running a 24/7 VM for a few hours of daily work wastes resources, yet managed jobs still need to satisfy deadlines, networking, data access, and duration limits.

### Deciding factors

| Requirement | Placement implication |
| --- | --- |
| Intermittent, schedule-triggered execution | Managed jobs, Kubernetes Job/CronJob, or batch schedulers all work |
| Tight deadlines, long runtimes | Check execution caps, queue wait times, priority, and capacity |
| Needs GPUs or very high CPU/memory | Evaluate specialized batch pools, VM sizes, quotas, and regions |
| Large data inside private networks | Assess network/egress, data locality, and IAM |
| Re-runnable jobs | Use logical period/run keys and result idempotency |
| Must not overlap | Concurrency policy must actually be enforced by the scheduler |
| Multi-period backfills needed | Define quotas, run history, and backfill load limits |

### Schedules can duplicate or skip runs

Never rely on the word "scheduler" to claim a job runs **exactly once**. In practice, account for missed schedules, retries, downtime, DST, overlaps, and manual triggers. Applications should use a **business period key**, such as `reconciliation:2026-12-01`, so duplicate runs do not double-count results. The runtime contract should record scheduled time, actual start/end, attempt, final status, and output verification.

### Handoff criteria

A registered schedule does not prove the job succeeded. The portal should distinguish `SCHEDULED`, `RUNNING`, `LAST_RUN_SUCCEEDED`, `LAST_RUN_FAILED`, and `MISSED_DEADLINE` with published definitions. Before the first scheduled run occurs, a valid cron expression cannot be labeled "job success."

## 13. Legacy and Specialized Applications: Accepting Time-Bound Exceptions

Not every application can move to the container golden path within a single sprint. A VM or dedicated environment can be a responsible choice when:

- Code does not yet support containers or depends on OS-bound commercial software.
- Kernel/driver/hardware requirements are unavailable on approved managed runtimes.
- Major changes risk breaking business logic or data, requiring a stabilization phase.
- Immediate migration cost outweighs benefit, provided a clear risk-reduction plan exists.

**An exception is not an exemption from governance.** The IDP must still provision/modify VMs through a self-service API with authorization, standard images, auditing, secret management, networking, backups, monitoring agents, and lifecycle tracking. A "give me a VM and let me SSH" ticket breaks the service catalog, ownership, and DX measurement.

### Required exception record fields

| Field | Content |
| --- | --- |
| Reason for bypassing default golden path | OS/driver/vendor constraint or technical evidence |
| Owner and approver | Application team, platform/security per authority |
| Scope | Environment, cloud account, region, resources, and data |
| Compensating controls | Network isolation, patch cadence, EDR, backup, audit |
| Support | Runbook, on-call/escalation, SLO, and support boundaries |
| Re-evaluation deadline | Review milestone, renewal conditions, or migration |
| Exit strategy | Path and rollback once containerization or managed migration is feasible |

Do not apply an arbitrary expiration date across all cases. Deadlines must reflect actual risk level, migration feasibility, and authoritative policy.

## 14. Security and Shared Responsibility Are Part of Placement

Differences between runtimes go beyond price or performance. Each option divides **operational and security responsibilities** differently.

| Layer | Org-operated container cluster | Application VM | Managed application/data service |
| --- | --- | --- | --- |
| Host/guest OS | Platform operates nodes and runtime config | VM owner or platform operates guest OS | Provider handles part/most per service |
| Runtime patching | Split between platform and app via container/base image | Guest OS + libraries need a clear owner | Provider patches supported runtime; app still manages its own dependencies |
| Application code | Service owner | Service owner | Service owner |
| Identity & access | Platform provides primitives, owner picks valid scopes | IAM/network/agents must be managed | Customer still configures IAM, accounts, policies |
| Secrets | Secret manager/integration and app usage | Secret manager/agent + app usage | Secret integration and permissions defined by customer |
| Data schema/access | Service owner | Service owner | Service owner, even when the DB engine is managed |
| Backup/restore | Split by data service type | Must assign owner and test restores | Provider offers capability; customer sets policy and verifies |
| Observability | Agents/collectors + app instrumentation | Agents + app instrumentation | Provider metrics + app telemetry, access/retention |
| Compliance evidence | Provided jointly by platform and teams | VM owner and relevant teams | Provider assurance + customer config/usage evidence |

Never call a managed service "zero management" or treat a VM as "fully autonomous." The contract must state explicitly who manages encryption keys, IAM roles, schemas, networking, log retention, upgrades, and incident triage.

### Authorization at enforcement points

A template-generated manifest with good settings can still be modified later. Guardrails must exist at the **self-service API**, CI/CD, provider/IAM, network, and admission/policy engine as appropriate. Never hand out broad cluster-admin, VM admin, or database admin credentials just to simplify scaffolding.

### Data residency and connectivity requirements

A managed service may be unavailable in an approved region or lack required private connectivity. In that case, **do not choose it**, no matter how convenient its UI is. If a VM is used to overcome that gap, prove the VM actually satisfies residency and controls; "self-managed" does not waive compliance obligations.

## 15. Performance and Reliability: Choose by Evidence

**Non-functional requirements (NFRs)** must be expressed as executable tests, not vague statements like "the service needs to be fast and stable."

### Tests to include

- **Online:** p95/p99 latency, error rate, throughput, and saturation under representative traffic; cold start and scale-up delay where applicable.
- **Worker:** throughput, oldest message age, lag, retry/DLQ, behavior on broker redelivery, and downstream load.
- **Batch:** queue wait, run duration, deadline misses, cold-start overhead, and concurrency.
- **Stateful data:** query latency, backup window, restore test, replication lag, failover behavior, and integrity.
- **VM/OS-specific:** reboot/patch recovery, process supervisor, network disruption, and agent health.

Never extrapolate production latency from a "Hello World" benchmark when real workloads depend on databases, networks, large datasets, and authorization. POCs need sanitized data, realistic load shapes, and failure-scenario testing.

### Which layer owns which SLO?

| Layer | Contract example | Owner |
| --- | --- | --- |
| Provider | Managed service availability per specific tier | Provider per service agreement |
| Platform | Workload provisioning time, deploy path, quota API, telemetry availability | Platform Team |
| Application | Request success/latency, queue processing time, batch deadlines | Service Owner |
| Business | Completed orders, on-time reconciliation, data consistency | Product/Application Team |

Never add up or reuse a provider SLA number as the entire application's SLO without dependency analysis. An API may depend on a database and a queue; each layer has distinct failure modes. SLOs and error budgets must be decided by accountable teams, not fabricated in templates.

### RTO/RPO for data

**RTO** (Recovery Time Objective) is the target recovery time; **RPO** (Recovery Point Objective) is the maximum acceptable data loss measured in time. Define these with the business owner before selecting a database or volume. Managed backups and replicas do not by themselves prove RTO/RPO are met; appropriate recovery drills are required.

## 16. Cost: Total Ownership Matters More Than Hourly Compute Price

A placement decision incurs costs across many dimensions. Do not compare only published compute rates.

| Cost component | Container orchestrator | VM | Managed runtime/service |
| --- | --- | --- | --- |
| Idle compute | Node capacity, system pods, overprovisioning | VM running while idle | May charge for provisioned/warm capacity or usage |
| Under load | Autoscale nodes/pods, storage/network | VM scale sets or larger instances | Invocation/CPU-memory time/throughput tiers |
| Operations | Cluster upgrades, networking, observability | Guest patching, golden images, backups | Config, quota, vendor features; less OS ops |
| Networking | Cross-zone/region, load balancers, egress | Same, plus NAT/LBs | Private connectors, egress, data transfer per service |
| Data | Storage/backups/snapshots/IOPS | Disks/snapshots/backups | Storage, backups, operations, replicas |
| Risk | Outages/incidents, scarce skills | OS drift, patching toil | Lock-in, quotas, migration, and provider incidents |

### A cost model for estimation, not a price list

Estimate across **compute + network + storage + observability + backup + licensing + human operations + risk buffer**, using real unit rates from approved pricing calculators or contracts. Estimates need at least three scenarios: **idle**, **typical**, and **peak**; add workload growth and outage/failover costs where significant.

Common misconceptions:

- Usage-based serverless is **not guaranteed to be cheap** for steady-state workloads, warm instances, or expensive private networking.
- A VM with a low compute unit rate **does not guarantee low total cost** once the team must patch the OS, run restores, and cover on-call incidents.
- Existing spare cluster capacity does not mean each workload is "free"; opportunity costs, quotas, and shared capacity limits still apply.
- Heavy cross-region or managed-service data transfer fees can dominate the total bill.

When multiple options pass hard constraints, present **an estimated cost range and assumptions**, rather than declaring an unsourced "cheapest" winner.

## 17. Developer Experience: Hide Complexity While Preserving Explainability

A runtime platform delivered as an internal product should provide **golden paths by application type**, rather than forcing developers to fill out Kubernetes manifests, VM launch forms, and cloud console screens and stitch them together manually.

### Suggested self-service interface

The portal/API can ask for:

1. **Workload kind:** HTTP service, background worker, scheduled job, VM-specialized, or data dependency.
2. **Owner, environment, data classification** verified against identity.
3. **Artifact:** source/repository or image digest from the standard pipeline.
4. **Runtime profile:** approved size/latency/capacity tier.
5. **Bindings:** matching database, queue, secret, network, and schedule.
6. **Constraints:** residency, GPU, OS, public ingress, or authoritative compliance needs.
7. **Preview:** selected runtime, rationale, expected resources, quota, cost estimate, and applied controls.
8. **Create:** operation ID, status, real resource IDs, and links.

If an API picks a managed runtime, that should not force developers to learn another cloud API. If specialized requirements mandate a VM, the portal should still bring owner, patch/backup profile, IAM, monitoring, and support channels into the same unified experience.

### Is automatic runtime selection mandatory?

Not necessarily. **Auto-placement** is only helpful once constraints and the capability registry are trustworthy. Early on, the platform can support **one default path** per workload and allow **a few reviewed specialized choices**. Optimize for explainability and safety before optimizing complex automated ranking.

## 18. Designing a Provider-Neutral Intent Declaration

The self-service layer can use an **intent contract** to decouple application needs from resource provisioning mechanics. This is an **illustrative internal schema**, not a built-in CRD or standard API from Kubernetes, Backstage, or any cloud provider.

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  workload:
    kind: onlineService
    artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_DIGEST
    ports:
      - name: http
        containerPort: 8080
  environment: dev
  requirements:
    networkExposure: internal
    dataClassification: internal
    regionPolicy: approved-region-set
    latencyProfile: interactive
    availabilityProfile: standard
    execution:
      needsKernelCustomization: false
      persistentLocalFilesystem: false
  capacity:
    profile: small
    scalingProfile: http-standard
  bindings:
    databaseRef: checkout-orders-dev
  operations:
    deploymentProfile: rolling
    monitoringProfile: standard-http
~~~

An input such as `needsKernelCustomization: false` **is not proof** that the code can run safely on every runtime. Conditions must be verified against the workload contract, image/tests, and policies. Nor does a caller automatically gain access to `approved-region-set` or a database binding simply by naming them correctly.

### From intent to explainable decision

~~~yaml
# placement-decision.yaml - illustrative placement policy output
operationId: op-8127
workloadRef: component:default/orders-api
decision:
  selectedProfile: managed-container-dev
  placementClass: managed-container-execution
  status: approved
  reasons:
    - Stateless HTTP request path matches approved profile
    - Private network and workload identity verified
    - No guest OS control required
  verifiedConstraints:
    - organization-policy-v5
    - runtime-capability-profile-v3
  evidence:
    capabilityRevision: cap-rev-42
    validationRunRef: sandbox-run-123
~~~

All values above merely illustrate an **audit/explanation** structure. If no POC exists yet, `status` must show unverified rather than falsely claiming `approved`. In a real implementation, record policy version, capability version, decision actor, and timestamp.

## 19. Selection Mechanism: Hard Filters First, Then Priority Comparison

A placement engine can follow a straightforward sequence:

~~~typescript
// Pseudocode; interfaces must be backed by real inventory/policies.
async function decidePlacement(intent: WorkloadIntent, caller: Identity) {
  const owner = await identity.resolveOwner(intent.metadata.ownerRef);
  await authorization.assertCanDeploy(caller, owner, intent.spec.environment);

  const requirements = validateIntent(intent);
  const candidates = await capabilityRegistry.listApprovedRuntimeProfiles();

  const eligible = [];
  for (const candidate of candidates) {
    const check = await policy.checkHardConstraints({
      intent: requirements,
      candidate,
      owner
    });
    if (check.allowed && check.evidenceComplete) {
      eligible.push(candidate);
    }
  }

  if (eligible.length === 0) {
    return {
      status: "ASSESSMENT_REQUIRED",
      reasons: ["No approved runtime meets all verified hard constraints"]
    };
  }

  const ranked = await evaluator.rankWithDeclaredPriorities(
    eligible, requirements
  );
  return approval.createExplainableDecision(ranked, requirements);
}
~~~

Key takeaways in this example:

- Never let **low cost** override a denied hard constraint.
- Never score a candidate lacking evidence as if it passed requirements.
- Never treat `ownerRef` from the payload as proof of caller authorization.
- Never treat this function as deployment authorization: **the provisioning backend/provider** still re-validates when creating resources.

### Weighted comparison after clearing mandatory gates

You can evaluate across criteria like latency fit, operational effort, total cost, migration complexity, scalability, and DX. If scoring is used, publish **scales, weights, assumptions, and data sources**. The result informs the decision; it **does not replace POCs and reviews** for high-risk workloads.

For instance, for a stateless API: both managed containers and Kubernetes meet policy; managed containers are simpler to operate, while Kubernetes offers more customizable canary controls. The final choice depends on SLOs, deploy frequency, cost, networking, and platform team capacity at evaluation time. There is no universal chart saying "Kubernetes is always better than managed" or vice versa.

## 20. Policy, Provisioning, and Observed Runtime State Must Match

After selecting placement, the IDP must ensure **actual resource provisioning** adheres to the approved decision. The system may use APIs, IaC/GitOps, or orchestrator controllers, but it needs an operation record and idempotency.

~~~mermaid
sequenceDiagram
    participant D as Developer Portal
    participant A as IDP API
    participant P as Identity + Policy
    participant C as Capability Registry
    participant E as Placement Engine
    participant R as Runtime Provider
    participant S as Service Catalog
    D->>A: Submit workload intent
    A->>P: Validate owner, policy, quota
    A->>C: List approved profiles and limits
    C-->>A: Versioned capability data
    A->>E: Select eligible placement
    E-->>A: Decision + evidence
    A->>R: Provision with scoped identity
    R-->>A: Resource IDs + observed state
    A->>S: Register owner, runtime and links
    A-->>D: Operation status + real URLs
~~~

### Idempotency and partial failures

If the API creates the workload successfully but catalog registration times out, do not report "no resources" and unconditionally create duplicates. Store provider IDs and step states, and reconcile before retrying. If the user cancels before handoff, apply cleanup rules aligned with resource ownership; **never delete a database containing data just because a project creation operation failed**.

### Output status contract

| Status | Meaning |
| --- | --- |
| `VALIDATED` | Basic input and policy are valid; does not mean provisioned yet |
| `PLACEMENT_APPROVED` | Profile selected with sufficient evidence per contract |
| `PROVISIONING` | Creating/updating resources at the provider |
| `CONFIGURED` | Desired configuration has been written |
| `RUNTIME_VERIFIED` | Provider state read back and corresponding smoke test passed |
| `PARTIAL_FAILURE` | Some resources created, remaining steps incomplete |
| `BLOCKED` | Policy/capability/approval or permissions not satisfied |
| `READY` | All published handoff conditions satisfied |

For scheduled jobs, "schedule registered" and "first run succeeded" can be **two separate milestones**. The portal must not use a single `READY` badge to imply an unscheduled/not-yet-run job has succeeded.

## 21. Migrating Between Containers, VMs, and Managed Runtimes

Placement is not an immutable decision. Growing traffic, changing provider limits, application refactoring, or new data rules can trigger a migration.

### Controlled transition steps

1. **Identify the reason:** performance, cost, OS end-of-life, security, portability, or operational toil.
2. **Measure the baseline:** latency/throughput, queue lag, RTO/RPO, resource usage, failure rate, and TCO.
3. **Evaluate runtime differences:** filesystem, process signals, env/config, identity, networking, health, scheduler, and telemetry.
4. **Externalize state where needed:** move local files, databases, sessions, and caches to durable services/volumes with clear contracts.
5. **Build new artifacts and IaC:** pin digests/versions, scan, and test startup/shutdown and policies.
6. **Run contract tests:** API consumers, message delivery, scheduled runs, data, and idempotency.
7. **Canary or controlled parallel run:** prevent double writes/duplicate message side effects; manage traffic routing or consumer group ownership.
8. **Cut over and observe:** verify routes, queue bindings, run schedules, provider IDs, and new data.
9. **Rollback/roll-forward:** plan for code, state, and downstreams; never assume data reverses automatically.
10. **Decommission old resources:** only after checking ownership, retention, dependencies, and approvals.

### Stateful scenarios to watch carefully

| Migration | Risk | Mitigation |
| --- | --- | --- |
| VM API → managed container | Local files/sessions lost | Externalize state and test session behavior |
| Container worker → managed event runtime | Different ack/retry/concurrency | Contract tests, idempotency, bounded retries |
| VM cron → managed scheduler | Time zones, missed runs, overlapping triggers | Logical period keys, rehearsals, and backfills |
| Self-managed DB → managed DB | Schema, replication cutover, downtime | Backup/restore tests, CDC/migration plan, and reversible cutover |
| Kubernetes service → VM | Different health/routing/scaling | New deployment/HA/patch policy and runbooks |

For databases or side-effecting jobs, rollback is not just swapping back to an older image. Prevent split-brain, double consumption, lost data, or duplicate processing. If risk cannot be reduced via canary, schedule a maintenance window with proper approvals.

## 22. Testing and Accepting Placement in a Sandbox

Knowing "this runtime supports Docker images" is not enough to prove real workloads will operate safely. The platform team needs **shared golden-path tests** and **runtime-specific tests**.

### Acceptance matrix

| Test | Container orchestrator | VM | Managed runtime |
| --- | --- | --- | --- |
| Artifact deploys exact revision | Image digest/manifest and rollout | VM image/app revision | Deployment revision/image mapping |
| Identity and secrets | ServiceAccount/workload identity, secret refs | Agent/IAM/secret manager | Provider identity and secret integration |
| Networking | Ingress/egress, DNS, policy | Firewall/SG, route/DNS | Private connector, ingress/egress |
| Health/lifecycle | Readiness, restarts, graceful termination | Agent, supervisor, reboot recovery | Health, startup/cold start, platform termination |
| Scale/capacity | Replicas, autoscale, node quotas | Scale group, image boot time | Concurrency/scale limits |
| Failures | Node loss, rollout failure | Guest crash/reboot, disk full | Provider throttling, quotas, invocation timeouts |
| Observability | Logs/metrics/traces/alerts | VM agent + app telemetry | Native telemetry + app instrumentation |
| Data durability | PV/managed DB backup & restore | Disk/snapshot/backup | Managed data backup/restore |
| Cost | Idle, peak, network/add-ons | Idle, patching, backups, licenses | Usage/tiers, warm/egress |
| Policy | Admission/IAM/ruleset | Guest hardening/IAM/network | Provider policies + permissions |

### BDD for online service

~~~text
Given: orders-api declares a private HTTP workload and small profile
And:   the image digest is approved
When:  the IDP deploys to the candidate runtime
Then:  scoped identity and private route are provisioned
And:   test requests meet contract under representative load
And:   observed revision matches the chosen artifact
When:  an instance stops or a new version rolls out
Then:  traffic handling and shutdown match test SLOs
~~~

### BDD for worker

~~~text
Given: payment-events-worker receives an event with business key K
When:  the worker commits side effects and restarts before Ack
Then:  the runtime/broker can redeliver per verified contract
And:   the handler creates no duplicate side effects for K
When:  backlog grows within downstream limits
Then:  scaling and retry/DLQ behavior match the approved profile
~~~

### BDD for scheduled job

~~~text
Given: daily-reconciliation is scheduled at 02:00 UTC daily
And:   the business period is identified by a logical run key
When:  the scheduler starts a run and tests duplicate triggers
Then:  no duplicate business results occur
And:   status, duration, and deadline are recorded
And:   overdue or skipped runs alert per contract
~~~

POCs should use sandbox environments, least-privilege identities, sanitized test data, and clear quotas. Never run destructive fault injection in production. **Results must be tied to profile/capability versions**, because a provider limit change or platform upgrade can invalidate old assumptions.

## 23. Comprehensive Scenario: Checkout Architecture on an IDP

**Illustrative context:** an enterprise wants to operate an ordering API, payment event processing, a reconciliation job, a legacy reporting app, and shared data components. One group already runs a container orchestrator; the organization has also approved certain managed services and supports VMs.

### Conditional preliminary recommendations

| Workload | Assumed constraints for the example | Shortlist | Initial candidate and rationale |
| --- | --- | --- | --- |
| `orders-api` | Stateless HTTP, private, frequent deploys | Managed container; Kubernetes | **Managed container** if private network, startup latency, and SLOs hold, to reduce overhead |
| `payment-events-worker` | Long-lived consumer, queue lag scaling, drain | Kubernetes worker; managed worker | **Kubernetes worker** if consumer groups/long-lived sessions fit better and cluster support exists |
| `daily-reconciliation` | Scheduled batch, independent runs, deadlines | Managed job; Kubernetes CronJob | **Managed job** if duration/quota/network/period semantics match |
| `legacy-reporting` | Native libraries and fixed OS version | VM; specialized container runtime | **Standard hardened VM** if managed/container profiles cannot support it |
| Orders database | Transactional data, mandatory backup & restore | Managed relational DB; self-managed DB | **Managed DB** when residency, RTO/RPO, connectivity, and cost fit |
| Payment queue | Delivery semantics, DLQ, retention, replay | Managed queue; self-managed broker | **Managed queue** when semantics and access policy fit |

**This is not an absolute "best practices" list.** The constraints in the table are assumptions for practicing the methodology; verify real environment capabilities, loads, and policies before approving or provisioning resources.

### Step-by-step decision flow

**Step 1 — Record workload profiles.** Checkout describes service behavior, state, networking, and latency/lag/deadline needs. Finance confirms periods, data, and reconciliation permissions. Application owners do not need to pick cloud service names upfront.

**Step 2 — Hard constraint screening.** The IDP checks owner, region, classification, runtime/OS capabilities, private connectivity, approvals, and quotas. If a managed job does not support the required duration, eliminate it without letting "ease of use" score compensate.

**Step 3 — Compare trade-offs.** Between managed containers and Kubernetes for the API, estimate cold starts, rollouts, cost, networking, and platform effort. For the worker, measure queue lag, rebalancing, draining, and concurrency. For the job, measure wait time, deadlines, and duplicate triggers.

**Step 4 — POC.** Build a pinned artifact, deploy to sandbox, run smoke/contract tests, fault injection, and cost observation. Record evidence in the decision record along with the runtime profile version.

**Step 5 — Publish golden path.** The portal surfaces approved runtimes, profiles, and explicit conditions. When a user clicks Create/Deploy, the API checks permissions and returns an operation ID, resource IDs, and real links.

**Step 6 — Handoff and observability.** The catalog reflects owner, placement, artifact revision, and dashboards. The API tracks request SLIs; the worker tracks lag/DLQ; the job tracks last successful logical period. The VM tracks patch/backup status and runbooks.

**Step 7 — Periodic reassessment.** If API traffic surges, a managed service hits a ceiling, or a VM OS approaches end-of-life, the owning team and platform open a new decision record to evaluate migration rather than changing runtimes silently.

## 24. Anti-Patterns to Avoid

| Anti-pattern | Why it is harmful | Replace with |
| --- | --- | --- |
| "Everything must go on Kubernetes" | Ignores feature fit, toil, and managed options | Workload classification + constraints |
| "Managed is always cheaper/safer" | Cost/features/compliance and customer config still matter | TCO, capability, threat model, POC |
| "VMs are fastest, just SSH and edit" | Drift, secrets, lack of reproducibility and patch control | Golden images, IaC, agents, auditing |
| "Container = VM, either works" | Different boundaries and OS control | Define isolation and responsibilities |
| "Run the database inside an app pod" | Data lacks durability/restore contracts | Separate data service, backup/RTO/RPO |
| "Provider has an SLA so the app meets SLO" | Apps/dependencies can still fail | Multi-layer SLI/SLO, end-to-end tests |
| "Functions fit every task" | Duration, cold start, and delivery constraints | Select by workload behavior |
| "Infinite autoscale fixes queue lag" | Can break downstreams and spike cost | Concurrency limits + backpressure |
| "Rendered manifest equals deployed" | Desired and observed state can diverge | Readback, smoke tests, readiness |
| "Store only runtimeType in catalog" | Missing owner/revision/profile/evidence | Versioned placement decision + links |
| "Pick cheapest by hourly CPU price" | Ignores ops, network, data, backups, risk | TCO across idle/typical/peak |
| "Avoid managed services to avoid lock-in" | Increases ops toil without guaranteeing lower migration cost | Targeted portability assessment |
| "Updating template upgrades old VMs/apps" | Snapshots/repos/runtimes have separate lifecycles | Inventory and separate migrations |
| "No exception path" | Developers bypass IDP, losing policy and audit | Clear exception process with expiry/review |

## 25. Golden Path Design and Decision Record Checklist

### Before selecting a runtime

- [ ] Workload classified: online, worker, scheduled/batch, stateful, legacy, or specialized.
- [ ] Owner, environment, data classification, residency, networking, and durable state identified.
- [ ] Hard constraints evaluated before ranking options.
- [ ] Capability registry lists actually org-supported managed/orchestrator/VM profiles and their versions.
- [ ] Application compute placement separated from DB/queue/cache/object store decisions.
- [ ] SLO, RTO/RPO requirements or explicit "unverified" status documented without fabricated numbers.

### During evaluation and deployment

- [ ] Shortlist includes rationale and trade-offs across cost, operational effort, portability, and security.
- [ ] Cost estimated with idle/typical/peak assumptions, networking, and data.
- [ ] POC or compatibility testing under realistic load produced archived results.
- [ ] Self-service API validates owner, permissions, profile, quota, and policy on the backend.
- [ ] Provisioning uses scoped credentials, approved image/VM refs, and standard IaC/GitOps.
- [ ] Output returns provider resource IDs/observed state rather than fabricated links.
- [ ] Service catalog displays owner, placement profile, artifact revision, monitoring, and support route.
- [ ] Dedicated acceptance criteria exist for API, worker, job, VM, and data service.
- [ ] Rollback, data migration, and decommission procedures align with responsibility boundaries.
- [ ] Non-golden-path cases have reviews, compensating controls, and a reassessment schedule.

### Self-study questions

1. A low-traffic HTTP API requires private networking: what must you verify before selecting a managed container?
2. A worker holds broker connections for hours and may receive duplicate messages: why might short-lived function invocations be a poor fit?
3. Can a legacy app running on a VM be considered "platform engineering complete" once the VM is provisioned? What contract elements are still missing?
4. A managed database has scheduled backups: what must be tested to prove system RTO/RPO?
5. An API was scaffolded from a new template, yet production still runs an old digest: how should the catalog display status?
6. When both a container orchestrator and a managed runtime qualify, which criteria belong in a TCO and DX comparison?
7. An aggressively autoscaled worker overloads the database: is this a capacity-control failure, business-logic failure, or both?
8. When an approved region lacks a proposed managed service, why can it not win on cost score?

**Conclusion:** mapping application needs to containers, virtual machines, or managed services is a **contract design and responsibility-allocation decision**, not picking a technology label. The IDP should start from a workload profile, eliminate options that violate policy, verify performance and cost, and then provide a self-service, observable, and supportable golden path. Containers standardize packaging and orchestration, VMs help when OS control or legacy support is needed, and managed services offload operational burden where capabilities fit. What matters most is that developers understand **why a runtime was chosen, what is guaranteed, and who owns the outcome when reality diverges from expectations**.
