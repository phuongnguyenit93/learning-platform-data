# Building Selection Criteria from Workload Types, Scale, and Operational Requirements

Choosing a workload orchestration platform is a decision about how applications are deployed, scheduled, connected, stored, scaled, protected, and recovered throughout their lifecycle. Kubernetes is a popular choice when container orchestration based on desired state is needed, but choosing the right platform also depends on workload types, scale, availability level, team skills, data constraints, and operational costs.

Do not start with the question "which Kubernetes should we use?". Start from the workloads that need to run and the operational outcomes to achieve. A stateless API with fluctuating traffic, a database with large persistent data, a batch job running for several hours, and an agent that must be present on every node have different requirements. The right platform must meet critical requirements with acceptable complexity and cost over many years, including during upgrades, scaling, or migrations.

## Starting from Workload Requirements

Before comparing platforms, create an inventory of expected workloads. Each workload must describe at least its purpose, processing model, resources, data state, load, dependencies, and criticality.

### Workload Classification

| Workload type | Characteristics | Orchestration requirements to consider |
|---|---|---|
| Stateless API/web | Replicas are interchangeable; primary data resides in another service. | Zero-downtime rollouts, readiness, autoscaling, service discovery, and ingress. |
| Asynchronous worker | Reads messages/jobs from a queue; load may grow with backlog. | Concurrency, graceful shutdown, retry/idempotency, scaling on queue metrics, and downstream limits. |
| Stateful service | Requires stable identity, volumes, or startup ordering. | Persistent storage, backup/restore, topology, replication, failover, and consistency. |
| Batch/scheduled job | Runs for a finite duration or on a schedule; may consume large resources over a short time. | Queueing, parallelism, deadlines, retries, quotas, and lower priority than interactive services. |
| Node-level agent | Must run on every node or a group of nodes. | DaemonSet, host access permissions, tolerations, per-node updates, and system-reserved resources. |
| Event-driven/scale-to-zero | Workload starts when an event or request arrives. | Event sources, cold start, concurrency, scale-to-zero, and trigger reliability. |
| GPU/HPC/parallel | Requires accelerators, topology, or high-performance communication. | Device plugins, dedicated node pools, scheduling, drivers, networking, and device quotas. |
| Edge/remote site | Runs at locations with limited or unstable connectivity. | Small footprint, remote management, configuration synchronization, local autonomy, and safe updates. |

A single platform can support multiple workload types, but that does not mean every type should be placed in the same cluster or under the same policies. Databases need backup and data recovery; batch workloads need resource consumption controls; node agents need host permissions; APIs need stable latency. Differences in trust, failure domains, and lifecycles may require separating namespaces, node pools, or clusters.

### Defining Functional and Non-Functional Requirements

Functional requirements describe the capabilities the platform must provide: container deployment, service discovery, storage, scheduling, secret integration, job scheduling, autoscaling, rollouts, or policies. Non-functional requirements describe the qualities to achieve: availability, latency, throughput, security, recoverability, observability, cost, and operational time.

For each workload, explicitly document:

- **Criticality:** impact on users, revenue, data, or internal operations.
- **SLO:** target availability, latency, error rate, and processing time.
- **RPO/RTO:** acceptable amount of data loss and acceptable recovery time.
- **Load:** average load, peak load, growth rate, burst duration, and seasonality.
- **Resources:** CPU, memory, disk, IOPS, network, GPU, and number of Pods/workers.
- **Data:** ephemeral or persistent, size, growth rate, retention, and consistency requirements.
- **Dependencies:** databases, brokers, DNS, external APIs, identity providers, storage, and network paths.
- **Security:** data classification, access permissions, isolation, encryption, audit, and compliance requirements.
- **Operations:** who deploys, handles on-call incidents, upgrades, patches, backs up, restores, and owns costs.

Do not just write "high availability" or "large scale". Translate them into measurable targets—for example, an API requires 99.9% monthly availability, handles a peak of 2,000 requests/second, maintains p95 latency under 250 ms, and recovers within 30 minutes. Targets must reflect real needs and investment capacity.

## Creating a Workload Profile Before Selecting a Platform

A concise workload profile helps teams compare options on the same baseline. The example below is an illustrative internal documentation structure, not a Kubernetes API resource:

```yaml
workload: order-api
class: stateless-api
criticality: high
availability_slo: 99.9%
latency_slo:
  p95: 250ms
traffic:
  average_rps: 300
  peak_rps: 2000
  burst_duration: 20m
scaling:
  min_replicas: 3
  max_replicas: 30
  signals: [cpu, request-rate]
resources_per_pod:
  cpu_request: 500m
  memory_request: 768Mi
state:
  type: external-database
  rpo: 5m
  rto: 30m
dependencies:
  - orders-db
  - payment-api
  - message-broker
security:
  data_classification: confidential
  identity: workload-identity
operations:
  owner: team-orders
  on_call: required
```

The values in the example are for illustration only. Load figures should come from existing metrics, load tests, or estimates confirmed by the owner. If peak load or RPO/RTO is not yet known, document the assumptions and level of uncertainty rather than treating estimated numbers as commitments.

## Assessing Scale and Load Shape

Scale is not just the total number of Pods. You must understand the number of workloads, clusters, nodes, Pod density, namespaces, objects, rate of state changes, and load on the control plane.

### Scaling Dimensions

- **Horizontal workload scaling:** increasing/decreasing replicas or workers.
- **Vertical workload scaling:** increasing CPU/memory per Pod.
- **Node scaling:** adding/removing nodes or changing node sizes.
- **Cluster scaling:** increasing the number of clusters, separating regions, or separating failure domains.
- **Control-plane scaling:** the capacity of the API server, etcd, scheduler, and controllers to process objects, watches, and requests.
- **Data/service scaling:** scaling databases, brokers, storage, NAT, ingress, and external cluster dependencies.

Autoscaling at one layer does not guarantee other layers scale along with it. HPA can increase replicas, yet database connection limits may be hit first. A node autoscaler can add nodes, yet still fail to resolve IP exhaustion, cloud quotas, storage attach limits, or a node selector with no matching pool.

### Estimating Requests and Node Capacity

For workloads running on Kubernetes, the scheduler uses resource requests to calculate Pod placement capacity. An initial estimate can use:

\[
TotalRequest = Replicas \times (AppRequest + SidecarRequest) + OtherPodOverhead
\]

The minimum number of nodes for a given resource can be estimated as:

\[
Nodes = \left\lceil \frac{TotalRequest}{AllocatablePerNode} \right\rceil
\]

This is only a rough estimate. You must calculate separately for CPU, memory, Pod slots, ephemeral storage, GPU, topology, taints/affinity, DaemonSets, system reservations, and headroom. The scheduler cannot place a Pod if no node satisfies all conditions, even when total cluster-wide resources appear to have spare capacity.

For example, 12 replicas each have a Pod request of 500m CPU and 768Mi memory; a sidecar requests 100m CPU and 128Mi memory. Total requests are approximately 7.2 CPU and 10.5Gi memory. If each node has 3.5 CPU and 14Gi memory allocatable, the CPU limit suggests at least 3 nodes are needed for this group of Pods. This figure does not yet account for DaemonSets, other workloads, headroom, zone distribution, or losing a node. If you need to tolerate losing one node while maintaining load, you must recalculate capacity based on the remaining nodes after failure.

Do not use average CPU usage as a substitute for requests. Usage describes consumption at the time of measurement; requests affect scheduling and Pod placement capability. Measure peaks and percentiles across multiple load cycles, then run load tests to determine appropriate request/limit values.

### Headroom and Fault Tolerance

A cluster needs reserve capacity for rollouts, autoscaling, node maintenance, and infrastructure failures. If every node consistently runs near maximum allocatable capacity, a new Pod may stay Pending during a rollout or when a node is lost.

Determine:

- Headroom levels for CPU, memory, Pod slots, IPs, storage, and network.
- Ability to survive losing a node or a zone while still meeting SLOs.
- Resources required for DaemonSets and system components on every new node.
- Temporary capacity spikes caused by `maxSurge` during rolling updates.
- Ability of the node autoscaler to provision nodes of the right type and in the right zone.
- Cloud/provider quota limits and node provisioning times.

Too little headroom increases disruption risk; too much headroom increases idle cost. Choose based on SLOs, node provisioning time, load patterns, and the cost of each resource type.

## Choosing a Platform Model

Once you have workload profiles and load estimates, compare runtime delivery models. Commercial names vary across providers; compare actual responsibilities rather than just product labels.

| Model | Strengths | Trade-offs and limitations | Suitable when |
|---|---|---|---|
| Managed Kubernetes | Provider manages part of the control plane, integrates cloud IAM/network/storage, and may offer control-plane upgrades/backups. | Still requires managing workloads, node pools per service model, policies, data, and costs; subject to provider limits. | Kubernetes API is needed and you want to reduce control-plane operational burden. |
| Self-managed Kubernetes | Full control over control plane, networking, runtime, and configuration. | Team must operate HA, etcd, PKI, upgrades, backups, security, and incidents. | Specific requirements, private environments, or strong SRE/platform capabilities exist. |
| Internal Kubernetes distribution/platform | Can standardize policies, developer workflows, observability, and multi-tenancy. | Requires managing the lifecycle of the distribution, add-ons, and abstractions; risks lock-in to a custom implementation. | Multiple teams need consistent self-service and shared guardrails. |
| Container PaaS/serverless containers | Minimal cluster operations, request/event-based scaling, possible scale-to-zero. | Less control over scheduling/nodes/networking; runtime, execution duration, or configuration limits. | Applications are stateless, event-driven, have variable load, and do not need deep Kubernetes permissions. |
| VM or bare-metal orchestration | Familiar operational model, OS/runtime control, and can suit legacy applications. | Must self-manage deployment, service discovery, scaling, and self-healing at the application level. | Legacy workloads, or specific OS/kernel or hardware requirements. |
| Hybrid/multi-cluster | Meets data residency, latency, region, or separate failure domain needs. | Increases complexity of identity, networking, policies, observability, upgrades, and DR. | Mandatory requirements exist for location, fault independence, or governance. |

Managed Kubernetes does not mean the provider is responsible for the entire application. You must clearly verify who manages the control plane, node OS, CNI/CSI, upgrade windows, backups, logs/audits, support, and recovery. With self-managed deployments, engineering operational labor costs often exceed the VM costs visible on the invoice.

### Do You Really Need Kubernetes?

Kubernetes brings value when you need to orchestrate many container workloads, schedule across multiple nodes, reconcile desired state, provide service discovery, manage rollouts, enable self-healing, enforce policies, and use an extensible ecosystem. However, for a small, infrequently changing service that does not need these capabilities, VMs, container PaaS, or serverless can meet the need with fewer operational components.

Consider Kubernetes when:

- There are many services or workloads with different lifecycles and resource profiles.
- Repeatable deployments across multiple environments or clusters are required.
- Controlled autoscaling, rollouts, service discovery, and self-healing are required.
- Standardizing a platform API across multiple development teams is needed.
- The team has sufficient operational capability or a suitable managed service is available.

Consider a simpler solution when:

- Workloads are few, stable, and do not require complex scheduling.
- A managed service can meet SLOs without managing clusters.
- The team lacks on-call and incident-handling capability for Kubernetes.
- The cost of control plane, nodes, observability, and platform engineering outweighs the benefits received.

Do not choose Kubernetes merely because applications are packaged as containers. Containers are a packaging format; Kubernetes is an orchestration system with its own responsibilities and complexity.

## Technical Criteria to Verify

### Scheduling and Resources

Does the platform support the required resource requests/limits, node labels, taints/tolerations, affinity/anti-affinity, topology spread, priority, quotas, and GPU/device scheduling? Can node pools be separated by workload class, CPU architecture, zone, and trust level?

Also verify practical limits: maximum Pods per node, IPs allocated to Pods, attached volume counts, extended resources, autoscaler node provisioning time, and provider quotas. Having an API that supports GPUs does not mean the required region or node type is currently available.

### Networking and Service Discovery

Define requirements for Pod-to-Pod, Service, DNS, ingress/gateway, egress, private connectivity, load balancing, NetworkPolicy, IPv4/IPv6, and service mesh. Check whether the CNI enforces policies, supports topology, and meets required throughput/latency.

If workloads call databases or APIs outside the cluster, include NAT, firewalls, proxies, private links, DNS resolvers, connection tracking, and quotas. A cluster with good internal networking can still bottleneck at an egress gateway or shared dependency.

### Storage and Data

Evaluate CSI drivers, StorageClasses, volume modes/access modes, dynamic provisioning, snapshots, expansion, topology, encryption, IOPS, throughput, and attach limits. For StatefulSets, verify PVC re-attachment after Pod rescheduling and data recovery procedures.

Kubernetes manages volume object lifecycles according to configured integrations; it does not inherently understand database business consistency. Application- or database-level backup/restore, failover testing, and RPO/RTO definitions are required. Snapshots do not automatically replace independent backups.

### Availability and Disaster Recovery

Determine whether the control plane, workers, storage, and network are distributed across zones/regions. Check how the platform handles node failures, control-plane upgrades, maintenance, cluster outages, and region failures. For multi-cluster setups, define traffic failover, data replication, identity, DNS, and dependency recovery order.

A cluster spanning multiple zones does not automatically create complete DR. If the database, registry, DNS, or secret manager still has a single failure domain, the entire system still shares a single point of failure. DR design must include data and dependent services, not just cluster count.

### Security and Multi-Tenancy

Evaluate RBAC, OIDC/SSO, ServiceAccounts, workload identity, Secret encryption, audit logs, admission policies, Pod Security, image verification, NetworkPolicy, and node isolation. Determine whether namespaces, node pools, or separate clusters are needed based on trust boundaries and data classification.

Namespaces help organize permissions and quotas, but they are not a strong kernel boundary for untrusted workloads. If high isolation is required, consider sandboxed runtimes, dedicated nodes, or separate clusters. Check key management, rotation, image supply chain, and response procedures when credentials are compromised.

### Observability and Operations

The platform must integrate metrics, logs, traces, events, audits, alerting, and dashboards. Determine who receives alerts, how long data is retained, what telemetry costs look like, and whether requests can be traced across services.

Check operational workflows: deploy, rollback, upgrade, node drain, certificate rotation, backup, restore, capacity planning, incident response, and break-glass access. If the platform lacks automation or audit support for routine operations, operational burden grows rapidly with the number of workloads.

## Evaluating Team Capabilities and Ownership Models

A platform that looks good on paper can still fail without people to operate it. Clearly define responsibilities across:

- **Platform team:** cluster lifecycle, node pools, networking/storage integration, identity, policies, observability, and capacity.
- **Application team:** images, manifests, resource requests, probes, rollouts, dependency behavior, and service SLOs.
- **Data/service owner:** databases, brokers, backups, restores, quotas, and consistency.
- **Cloud/provider:** managed components under the service agreement, support, and platform limits.
- **Security team:** baselines, identity, vulnerability policies, audits, and exceptions.

Every capability must have an owner. For example, who renews ingress certificates? Who restores PVCs? Who handles node pools hitting quota? Who decides on rollbacks when schemas have already changed? If there is no answer, that is an operational gap to resolve before choosing.

Assess existing capabilities in Linux, networking, storage, Kubernetes, security, automation, SRE, and incident management. If choosing self-managed Kubernetes, account for on-call rotations and the ability to troubleshoot control plane, etcd, CNI/CSI, certificates, and upgrades. If using a managed service, you still need the capability to operate workloads and understand provider limitations.

## Calculating Total Cost of Ownership (TCO)

Node pricing is not the entire cost of a platform. TCO must include both direct and operational costs:

| Cost category | Components to include |
|---|---|
| Compute | Control-plane fees if any, worker nodes, GPUs, spare nodes, idle headroom, and autoscaling bursts. |
| Storage | Persistent volumes, snapshots, backups, IOPS, throughput, and data retention. |
| Network | Load balancers, NAT, egress traffic, private links, firewalls, and cross-zone/cross-region transfers. |
| Observability | Metrics ingestion/retention, log volume, tracing, alerting, and SIEM/audit. |
| Platform add-ons | Registry, service mesh, ingress, policy engine, secret manager, backup operator, and support. |
| People | Platform engineering, SRE/on-call, security, upgrades, incident response, and training. |
| Reliability | DR environment, replication, backup copies, failover drills, and spare capacity. |
| Migration/exit | Moving workloads, data, networking, CI/CD, training, and parallel-run duration. |

Managed services can reduce control-plane operational work, yet still incur node, storage, network, telemetry, and support costs. Self-managed deployments can reduce some service fees, yet increase staffing and operational risk. Calculate TCO per workload and per year, including peak loads, growth, and costs when workloads are idle.

A fair comparison requires identical assumptions: the same SLOs, zone count, headroom, retention, backups, throughput, and support level. If an option only appears cheaper because it omits DR, on-call, or observability, the comparison will be misleading.

## Using a Weighted Matrix to Compare Options

Once criteria are defined, score each option on a 1–5 scale. Weights reflect importance; scores must be backed by evidence from documentation, testing, or service commitments.

| Criterion | Illustrative weight | Evidence to look for |
|---|---:|---|
| Fit with workload types | 20% | Stateful/batch/daemon/GPU support, scheduling, and runtime compatibility. |
| Reliability and DR | 20% | SLOs, zone/region design, backup/restore, failover, and support. |
| Security and compliance | 15% | IAM, isolation, encryption, audits, image policies, and data residency. |
| Operations and skills | 15% | Upgrades, troubleshooting, automation, ownership, and on-call. |
| Scale and performance | 10% | Peak capacity, autoscaling, network/storage throughput, and limits. |
| TCO | 15% | Compute, network, storage, observability, support, and staffing. |
| Portability/exit | 5% | API compatibility, data export, IaC, and proprietary service dependencies. |

Total score can be calculated as:

\[
Score = \sum_{i=1}^{n}(Weight_i \times Rating_i)
\]

If weights use percentages, normalize the total weight to 1 or 100% before calculating. For example, an option scoring 4/5 on a criterion with a 20% weight contributes 0.8 points on a 5-point total scale.

The weights in the table are examples only. For sensitive data workloads, security/data residency may matter more than TCO; for internal batch workloads, throughput and cost may carry higher weights. Do not choose an option solely because of a high total score if it fails to meet a mandatory requirement.

### Separating Mandatory Criteria from Optimization Criteria

Before scoring, identify **hard constraints**: requirements that disqualify an option if unmet—for example, allowed data storage regions, maximum RPO, GPU types, private connectivity, or mandatory compliance certifications.

The remaining criteria are **trade-offs** to optimize: cost, automation level, portability, ease of use, time to deploy, and customization level. Separating the two groups prevents invalid trade-offs—for instance, a good TCO score cannot compensate for violating data residency.

## Running a POC with Real Workloads

A Proof of Concept (POC) must verify the biggest risks using representative workloads, not just running a sample Pod. Select a stateless API, a stateful or storage-integrated workload, and a job/worker if those are critical groups in the system.

POC scenarios should include:

1. **Deploy:** image build/pull, Secret configuration, rollout, and rollback.
2. **Scheduling:** requests/limits, node affinity, taints, topology spread, and Pending Pods.
3. **Scale:** metric-based HPA, node autoscaler, scale-down, and downstream limits.
4. **Network:** DNS, Service discovery, ingress, egress, NetworkPolicy, and private endpoints.
5. **Storage:** PVC provisioning, attach/mount, snapshot, restore, and data verification.
6. **Failure:** killing Pods, node loss, simulated zone loss, slow dependencies, and controlled network partitions.
7. **Security:** RBAC, workload identity, Secret rotation, image signing, and admission policies.
8. **Observability:** metrics/logs/traces, alert routing, dashboards, and runbooks.
9. **Operations:** upgrades, node drains, certificate rotation, backups, and recovery.
10. **Cost:** measuring usage, idle capacity, egress, telemetry, and operational effort.

Record measured results, configurations, versions, assumptions, limitations, and encountered errors. A POC must have pass/fail criteria defined before execution; otherwise, teams easily interpret results subjectively.

## Platform Selection Examples for Three Workload Groups

### Group A: Stateless APIs and Asynchronous Workers

APIs require rollouts, service discovery, HPA, and ingress; workers require queue-depth scaling, graceful shutdown, and idempotency. Managed Kubernetes can fit if the team needs the Kubernetes API, runs many services, and already has platform capabilities. Container PaaS/event-driven services can fit better if workloads are simple and do not need deep scheduling.

Key criteria are latency, scale-up time, database connection pools, broker rate limits, and low-load cost. The POC should test burst traffic, queue backlogs, rollouts while serving requests, and slow dependencies.

### Group B: Databases and Stateful Workloads

Databases need durable volumes, backups, restores, replication, consistency, and failover. StatefulSets help manage per-Pod identity and volume claims; they do not inherently provide valid database replication or backups. If the data team already has a managed database meeting SLOs, using that service can reduce operational burden compared to self-hosting databases in the cluster.

If databases must run on Kubernetes, evaluate CSI, topology, storage performance, operator maturity, backup/restore, upgrade compatibility, fencing, and recovery procedures. The POC must measure IOPS/latency, test node failures, and restore data—not merely confirm a PVC mounts.

### Group C: Batch and Compute-Intensive Workloads

Batch workloads may consume large CPU/memory/GPU resources without requiring interactive latency. Kubernetes Jobs/CronJobs, quotas, priorities, and dedicated node pools can fit well. If thousands of jobs require queueing/fairness, gang scheduling, or complex accelerator allocation, evaluate specialized schedulers/plugins or dedicated batch platforms.

Key criteria are throughput, wait time, node utilization, preemption/retry capabilities, per-team quotas, and idle costs. The POC should test many concurrent jobs, job failures, node losses, and interactive workloads running alongside batch jobs.

## Reference Architecture for an Orchestration Platform

A shared Kubernetes platform typically includes the following layers:

```mermaid
flowchart TD
    A[Developer / CI pipeline] --> B[Artifact registry and release metadata]
    B --> C[GitOps or deployment API]
    C --> D[Cluster API / control plane]
    D --> E[Scheduler and controllers]
    E --> F[Node pools / container runtime]
    F --> G[Pods and workloads]
    G --> H[Service discovery / CNI / Gateway]
    G --> I[CSI / persistent storage]
    G --> J[Metrics / logs / traces]
    K[Identity / RBAC / policy] --> C
    K --> D
    K --> G
    L[Autoscaler / capacity manager] --> E
    L --> F
    J --> M[Alerting / SLO / operations]
```

The diagram shows the capabilities to consider when selecting a platform, not a requirement that every component come from the same provider. Check integration capabilities, version compatibility, and ownership at the boundaries between layers.

## Planning Phased Rollout and Expansion

After selecting an option, roll out in measurable phases:

1. **Foundation:** network, identity, node pools, storage, registry, observability, and policy baselines.
2. **Pilot:** a representative workload group, clear owners, and measurable SLOs.
3. **Operational readiness:** runbooks, on-call, backup/restore, upgrades, quotas, and cost reporting.
4. **Migration waves:** move workloads by risk level and dependencies; preserve rollback capability in each wave.
5. **Scale-out:** add teams, namespaces, node pools, and automation after policies stabilize.
6. **Continuous improvement:** periodically review capacity, security, SLOs, TCO, and platform experience.

Do not migrate all workloads at once just to finish migration quickly. Stateful workloads, systems with many dependencies, or strict RPO/RTO requirements need dedicated data and cutover plans.

## Portability and Platform Exit Strategy

Portability is not just using the Kubernetes API. Workloads may depend on cloud IAM, load balancer annotations, storage classes, ingress controllers, DNS, secret managers, monitoring agents, or proprietary data services.

To reduce migration risk:

- Version manifests and IaC; separate environment configuration from application images.
- Document provider-specific dependencies and non-standard APIs.
- Use OCI images and artifact digests that can be retained/transferred according to policy.
- Maintain data export, backup, and restore plans on the target platform.
- Check compatibility of StorageClasses, LoadBalancers, ingress, identity, and NetworkPolicies.
- Periodically test deploying sample workloads in an alternative environment if portability is a key requirement.
- Account for egress costs and parallel-run duration when migrating data.

Do not optimize for portability by banning every proprietary integration. A managed service can significantly reduce operational burden; accept deliberate dependencies when the benefits outweigh exit costs and a clear data plan exists.

## Warning Signs an Option Is Not Suitable

- Cannot meet hard constraints on data residency, identity, networking, or RPO/RTO.
- Stateful workloads lack tested backup/restore procedures.
- HPA scales up replicas, but downstream services cannot handle the load or lack a connection budget.
- Node autoscaler cannot provision the required node types within the SLO timeframe.
- No one owns certificates, upgrades, incidents, or costs.
- Multi-team policy relies solely on namespaces without quotas, RBAC, and network controls.
- Observability, egress, support, or staffing costs are omitted from TCO.
- The POC only proves "a Pod runs," without testing failures, rollouts, scaling, storage, and restores.
- There is no way to export data or handle provider dependencies when exiting the platform.

## Key Takeaways

Select a platform based on workload profiles and operational requirements: workload types, load, resources, data, SLOs, RPO/RTO, security, dependencies, team skills, and TCO. Separate hard constraints from trade-off criteria; use a weighted matrix to compare options, but mandatory requirements must never be compensated for by scores on other criteria.

Kubernetes fits when multi-node container orchestration with desired state, scheduling, discovery, rollouts, self-healing, and policies is needed. Managed Kubernetes reduces part of the control-plane burden; self-managed increases control but requires operational capability; container PaaS/serverless or VMs may fit simpler or specialized workloads better. Validate the choice with a POC covering failures, scaling, storage, security, and restores; then roll out in phases with clear owners, SLOs, runbooks, and an exit plan.
