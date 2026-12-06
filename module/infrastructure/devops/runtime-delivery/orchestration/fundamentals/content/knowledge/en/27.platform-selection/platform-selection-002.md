# Comparing Kubernetes, Docker Swarm, and Nomad at the Orchestration Model Level

Kubernetes, Docker Swarm, and Nomad all help deploy workloads across a group of machines, track desired state, and handle part of operational work such as scheduling, restarts, rollouts, and service discovery. However, they differ in resource models, integration levels, ecosystems, and how many components the operations team must choose and assemble themselves.

Kubernetes provides a highly extensible application control platform through API objects, controllers, and extensions. Docker Swarm focuses on a service/task model built into Docker Engine, with relatively compact declaration and operations. Nomad is a multi-workload scheduler/orchestrator using jobs/groups/tasks/allocations, and is often paired with tools like Consul and Vault when advanced discovery, service networking, or secrets workflows are needed.

There is no single best platform for every organization. Choose based on workload types, scale, operational requirements, acceptable complexity, team skills, and existing systems.

## 1. What Problem Does Workload Orchestration Solve?

When running a container directly on a single machine, operators must manually pick the machine, start the container, check health, wire networking, provision storage, and restart on failure. As the number of machines and workloads grows, these tasks must be automated.

An orchestration system typically handles:

- **Desired state declaration:** which applications should run, how many replicas, how many resources, and what placement constraints.
- **Scheduling:** selecting suitable nodes based on CPU, memory, devices, labels, topology, and constraints.
- **Reconciliation:** comparing actual state against desired state and creating, replacing, or stopping workloads.
- **Health and self-healing:** detecting unhealthy containers or nodes, restarting tasks, or creating replacement instances.
- **Rollouts and rollbacks:** controlled version replacements, readiness tracking, and reverting when deployments fail.
- **Service discovery and networking:** helping clients locate workload endpoints and routing traffic to healthy endpoints.
- **Storage:** attaching volumes and managing data lifecycles when workloads move across nodes or restart.
- **Security and governance:** authentication, authorization, resource limits, and workload configuration controls.
- **Observability:** providing status, events, logs, and metrics for operators to diagnose issues.

All three platforms address most of these needs, though not necessarily with the same components or the same level of built-in integration.

## 2. Three Architectural Models

### Kubernetes: API Objects and Controllers

Kubernetes uses the API server as the cluster management gateway. Users declare objects such as Pod, Deployment, StatefulSet, Job, and Service. Controllers continuously watch the API and compare actual state against desired state. The scheduler assigns unscheduled Pods to suitable nodes. Kubelet on each node receives assigned Pods and instructs the container runtime to run containers.

Conceptual model:

~~~mermaid
flowchart TB
    U[User / GitOps] --> API[Kubernetes API Server]
    API <--> ETCD[(etcd)]
    API --> CTRL[Controllers]
    API --> SCH[Scheduler]
    CTRL <--> API
    SCH --> API
    API <--> KL[Kubelet on node]
    KL --> CR[Container Runtime]
    CR --> POD[Pod]
~~~

Its standout characteristic is an extensible API model: CRDs allow adding custom resource types; custom controllers can automate specialized workflows; admission policies validate objects before persistence. Alongside this come many concepts and components to learn, configure, and operate.

### Docker Swarm: Services and Tasks

Docker Swarm mode is built into Docker Engine. A cluster has managers and workers. Managers maintain cluster state, accept service declarations, schedule tasks, and distribute tasks to nodes. Managers use a Raft-based consensus mechanism to maintain management state; workers execute assigned tasks. Managers can also run workloads if configured to allow it.

Operators declare a service with replica count, image, ports, networks, volumes, and update policies. A service is translated by managers into concrete tasks on nodes. If a task or node fails, Swarm attempts to bring running task counts back to the desired state.

~~~mermaid
flowchart TB
    U[Docker CLI / Stack file] --> M[Swarm Managers]
    M <--> R[(Raft state)]
    M --> W1[Worker node 1]
    M --> W2[Worker node 2]
    M --> W3[Worker node 3]
    W1 --> T1[Service tasks]
    W2 --> T2[Service tasks]
    W3 --> T3[Service tasks]
~~~

Swarm offers a service/task model that is approachable for teams already familiar with Docker. It has fewer foundational concepts than Kubernetes, but a smaller API extensibility surface and controller/operator ecosystem.

### Nomad: Jobs, Task Groups, and Allocations

Nomad has servers and clients. Servers maintain cluster state, accept job specifications, evaluate requirements, and select suitable clients. Clients execute assigned allocations. Nomad uses Raft among servers to maintain orchestration state and can run multiple workload types via task drivers, not just containers.

A job is the top-level unit of declaration. A job contains one or more task groups; each group describes tasks deployed together and the instance count to run. An allocation is an assignment of a task group onto a client. The scheduler evaluates resources and constraints, then creates or replaces allocations to move toward desired state.

~~~mermaid
flowchart TB
    U[Job specification] --> S[Nomad Servers]
    S <--> R[(Raft state)]
    S --> C1[Nomad Client 1]
    S --> C2[Nomad Client 2]
    S --> C3[Nomad Client 3]
    C1 --> A1[Allocation]
    C2 --> A2[Allocation]
    C3 --> A3[Allocation]
    A1 --> T1[Tasks / Drivers]
    A2 --> T2[Tasks / Drivers]
    A3 --> T3[Tasks / Drivers]
~~~

Nomad is often used alongside other HashiCorp ecosystem components. Consul can provide service catalog, health checks, and service mesh; Vault can issue secrets. Nomad also has its own built-in service discovery capabilities; using Consul or Vault is an architectural decision, not a strict requirement for every Nomad cluster.

## 3. Quick Comparison

| Criterion | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Primary declaration unit | Pod, Deployment, StatefulSet, Job, Service, and API objects | Service, task, stack | Job, task group, task, allocation |
| Control plane | API server, etcd, scheduler, and multiple controllers | Swarm managers and Raft state | Nomad servers, scheduler, and Raft state |
| Node agent | Kubelet and container runtime | Docker Engine/Swarm worker | Nomad client and task drivers |
| Control model | Declarative API and multiple specialized controllers | Service desired state maintained by managers | Job specification executed by scheduler and clients |
| Scheduling | Rich constraints, affinity, taints/tolerations, topology, and resource requests | Replica placement, resource availability, constraints, and preferences | Constraints, affinity, binpack/spread, resource, and device scheduling |
| Workloads | Container-centric; extensible via APIs and operators | Docker services/tasks | Containers and multiple workload types via task drivers |
| Service discovery | Built-in Service, EndpointSlice, and DNS | DNS service discovery, VIP, or DNSRR | Built-in discovery and/or Consul |
| Networking | CNI for Pod network; Service dataplane and ingress/gateway typically require deployed components | Overlay network, VIP/DNSRR, and routing mesh | Host/bridge/CNI networking; discovery and ingress typically paired with other components |
| Storage | PV/PVC and CSI | Docker volumes and volume plugins | CSI volumes and storage plugin integrations |
| Rollouts | Deployment strategies, StatefulSet update policy, and controllers | Service rolling updates and rollbacks | Update stanza, canary/progressive patterns depending on job and integrations |
| Self-healing | Kubelet and controllers | Managers maintain task count, restart policies | Clients/servers maintain allocations and restart/reschedule policies |
| Security model | RBAC, ServiceAccount, admission, Pod Security, NetworkPolicy depending on CNI | Mutual TLS between nodes, manager/worker roles, secrets, and configs | ACLs, TLS, namespaces/policies depending on edition, Vault integration |
| Extensibility | CRDs, operators, admission, scheduler/controller extensions | Focused on built-in service/task API | Task drivers, plugins, Consul/Vault, and ecosystem integrations |
| Ecosystem breadth | Very large | Smaller, Docker-focused | Moderate, often paired with HashiCorp tools |
| Operational complexity | Higher, many components and choices | Relatively low for simple needs | Moderate; depends on integration count and workload types |

Rows in the table describe common models. Specific features, limits, and support levels depend on version, distribution, plugins, edition, and deployment setup.

## 4. Differences in Workload Declaration

Suppose we need to run a stateless web service with three replicas, a specific image version, and application port 8080. Each platform expresses this differently.

### Kubernetes: Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example.com/web:1.4.2
          ports:
            - containerPort: 8080
~~~

The Deployment controller maintains replica counts via ReplicaSets and Pods. A Service is typically declared separately to provide a stable endpoint for clients. Probe, resource, security, rollout, and placement policies are specified in the Pod template or related objects.

### Docker Swarm: Service in a Stack File

~~~yaml
version: "3.8"
services:
  web:
    image: example.com/web:1.4.2
    ports:
      - target: 8080
        published: 8080
        protocol: tcp
        mode: ingress
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
      update_config:
        parallelism: 1
        order: start-first
        failure_action: rollback
~~~

A Swarm service describes desired task count and update behavior. A stack file groups multiple services into an application. Some fields in Compose/stack files depend on the Docker version and deployment mode; verify support rather than assuming every Compose specification shares identical semantics when deployed with Swarm.

### Nomad: Job and Task Group

~~~hcl
job "web" {
  datacenters = ["dc1"]
  type = "service"

  group "web" {
    count = 3

    network {
      mode = "bridge"
      port "http" {
        to = 8080
      }
    }

    task "web" {
      driver = "docker"

      config {
        image = "example.com/web:1.4.2"
        ports = ["http"]
      }

      resources {
        cpu    = 500
        memory = 256
      }
    }
  }
}
~~~

A Nomad job specifies datacenters, job type, task groups, instance counts, networking, drivers, and resources. This example uses bridge mode, so clients must have CNI and the corresponding bridge plugin configured. Service registration, health checks, secrets, and ingress can be added via stanzas or integrations matching the deployment architecture. In production, use image digests or processes guaranteeing immutable tags so the same job specification does not pull different images over time.

All three examples declare three replicas, yet cannot be compared simply by line counts of YAML/HCL. For equivalent production behavior, you must also configure probes/health checks, resource limits, network exposure, secret handling, persistent data, placement, rollouts, and monitoring.

## 5. Scheduling and Placement

The scheduler decides where workloads run. A workload may fail to schedule if the cluster lacks resources or no node satisfies all constraints.

### Kubernetes

The Kubernetes scheduler evaluates resource requests, node selectors, node affinity/anti-affinity, taints/tolerations, topology spread constraints, volume topology, and scheduling plugins. You can extend the scheduler or use scheduler profiles for specialized needs.

This suits scenarios requiring granular placement control: spreading workloads across zones, avoiding co-locating replicas on the same node, selecting GPU nodes, or restricting workloads to dedicated node pools. Conversely, placement configuration can become complex and hard to diagnose when multiple constraints conflict.

### Docker Swarm

Swarm managers distribute service tasks to nodes based on availability and placement constraints/preferences. You can restrict tasks to labeled nodes, use replicated or global modes, and specify required resources.

This model suffices for many standard container services. Advanced placement requirements, topology policies, or specialized scheduling have fewer extension points than Kubernetes.

### Nomad

The Nomad scheduler evaluates jobs based on resources, constraints, affinities, and workload types. Strategies such as binpack or spread help prioritize packing workloads tightly or distributing them across clients. Task drivers enable running diverse workload types, while device plugins support specialized hardware resources.

Nomad fits when a single scheduler is needed for both containers and non-containerized workloads. Carefully review available task drivers, plugins, and integrations in your target environment.

### Node Selection Example

A service requires three replicas distributed across three zones:

- Kubernetes can use topology spread constraints or anti-affinity.
- Swarm can use node labels and placement constraints; topology control depends on configuration.
- Nomad can use node metadata, constraints, and spread placement.

If the requirement is "never place two replicas in the same zone," verify that the scheduler can express and enforce that rule in the active configuration. Do not infer enforcement capability merely because a platform supports node labels.

## 6. Reconciliation, Self-Healing, and Health

Self-healing does not mean the platform automatically fixes all application bugs. It can only take actions permitted by desired state, health signals, and policies.

| Scenario | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Container process exits | Kubelet handles restart policy; controller may create a replacement Pod when the Pod no longer satisfies replica count | Task is restarted or replaced according to restart policy and desired task count | Task restarts per restart policy; allocation may be rescheduled per policy |
| Node loses contact | Node controller updates conditions/taints; Pod eviction depends on tolerations and controllers | Manager detects node unavailable and can schedule replacement tasks | Server detects lost client/heartbeat and handles allocations per policy |
| Application not ready | Readiness probe can remove Pod from endpoints; liveness can restart container | Health checks and task status help identify unhealthy tasks; replacement behavior depends on config | Service checks/health integrations and task status aid detection; rescheduling depends on job policy |
| Missing replicas | Deployment/ReplicaSet controller creates new Pods | Manager creates tasks to reach replica count | Scheduler creates allocations to reach desired count |

### Distinguishing Restart vs. Reschedule

Restarting starts the container/task again on the same node or within the existing allocation. Rescheduling creates a new task/Pod/allocation in another location. These two actions affect volumes, IPs, local caches, and temporary data differently.

For example, if a web container crashes while the node remains healthy, a restart may suffice. If the node is lost, rescheduling to another node is needed, ensuring storage/network can recover. For databases, rescheduling without fencing and single-writer controls can corrupt data.

### Health Checks Do Not Replace Dependency Health

A health endpoint that only checks whether a process is alive may return OK even if the database connection is lost. Distinguish between:

- Liveness: is the process still running or does it need a restart?
- Readiness/service health: can the instance accept traffic?
- Dependency health: are the database, queue, DNS, or external APIs responding?
- Node health: are the machine and runtime healthy enough to continue running workloads?

Each platform attaches health signals differently. When comparing them, inspect probe semantics, detection times, endpoint removal behavior, restart/reschedule policies, and impact when dependencies fail.

## 7. Rollouts, Canary, and Rollbacks

Deploying a new version requires controlling how many instances change concurrently, conditions for starting new tasks, conditions for halting a rollout, and how to revert to a previous version.

| Capability | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Basic rolling update | Deployment rolling updates; StatefulSet has its own update policy | Service update configuration | Job update stanza |
| Pace control | `maxSurge`/`maxUnavailable` and related parameters | `parallelism`, `delay`, `order`, and `failure_action` | `canary`, `max_parallel`, `stagger`, and health checks depending on job |
| Rollback | Rollout history and undo for Deployments; GitOps can manage rollbacks | Can configure rollback on update failure and update service to prior spec | Can revert job specification/version and use appropriate update strategies |
| Canary/progressive delivery | Typically uses additional controllers or tools like Argo Rollouts/Flagger and a traffic layer | Typically needs pipeline or routing layer support | Can use canary allocations and traffic/service discovery integrations; advanced progressive delivery often needs extra tools |

Identical feature names do not guarantee identical behavior. Check health conditions, how healthy tasks are counted, wait timeouts, database migration handling, and rollback behavior when the new version has already altered schemas or data.

## 8. Service Discovery and Networking

A distributed application needs stable addresses to locate services and network paths to reach healthy instances.

### Kubernetes

Service provides a stable logical name and address. EndpointSlice stores the set of endpoints behind a Service. Cluster DNS typically allows workloads to resolve service names. The Pod network is provided by CNI; Service routing is handled by kube-proxy or an equivalent dataplane. Ingress/Gateway and load balancers typically require additional controllers or implementations.

The advantage is a discovery model deeply integrated with the API and workloads. The downside is operators must select and run CNI, ingress/gateway, DNS, and relevant policies.

### Docker Swarm

Swarm provides overlay networks for multi-node service communication. DNS-based service discovery supports service names; VIP mode assigns a virtual IP to a service, while DNSRR returns task addresses. Routing mesh can accept connections on published ports across nodes and route them to appropriate tasks.

The built-in networking model simplifies deploying services. You must understand the difference between ingress routing mesh and host publish mode, and check firewalling, port exposure, and overlay network encryption requirements.

### Nomad

Nomad supports network modes such as host, bridge, and CNI depending on task driver/runtime. Services can be registered via Nomad's built-in discovery or integrated with Consul for catalogs, health checks, and service mesh. Ingress, gateways, and network policies are typically implemented using suitable architectural components.

Note that Nomad does not imply an all-in-one built-in network/ingress stack identical to Kubernetes or Swarm. Clearly identify which components assign IPs, register endpoints, check health, and route traffic.

### Questions to Verify

- Do clients call services by DNS name, VIP, task IP, or endpoints from a service catalog?
- How quickly is an endpoint removed from discovery when an instance becomes unhealthy?
- Is east-west traffic encrypted and identity-authenticated?
- Where are network policies enforced: CNI, host firewall, overlay, service mesh, or external cluster firewall?
- Does the ingress/gateway have HA, TLS termination, rate limiting, and access logs?
- When the discovery control plane is temporarily unavailable, do clients cache endpoints and retry appropriately?

## 9. Storage and Stateful Workloads

Orchestrating stateless containers is usually easier than workloads that hold data. When a task moves across nodes, volumes must re-attach properly and applications must handle stopping/starting safely.

### Kubernetes

PersistentVolume (PV) represents storage resources; PersistentVolumeClaim (PVC) is a workload's storage request. CSI drivers connect Kubernetes with storage backends. StorageClasses can support dynamic provisioning. StatefulSets provide stable Pod identities and volume claim templates, but do not automatically ensure databases have proper replication or consistency.

### Docker Swarm

Swarm supports mounting volumes and volume plugins. Local volumes tied to a specific node do not automatically migrate data when a task is rescheduled to another node. Making data available across nodes requires a storage backend or plugin with suitable semantics, alongside backup/restore procedures.

### Nomad

Nomad supports CSI volume integration to manage volume lifecycles and attach volumes to allocations, depending on driver/backend. Local and CSI volumes have constraints around topology, access modes, and attach capabilities. Check CSI plugins, node capabilities, and recovery behavior when a client loses connectivity.

### Storage Options Table

| Need | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Node-local volume | Local PV or controlled hostPath; requires proper placement | Local Docker volume; task must be placed on the exact node | Host/local volume; requires placement constraints |
| Networked storage | CSI and StorageClass | Volume plugins or external storage | CSI plugins and storage backends |
| Stateful identity | StatefulSet and stable network identity | Service task identity may change; application manages membership | Stateful job/group patterns and supporting service discovery |
| Backup/restore | Storage/database tools and separate procedures | Storage/database tools and separate procedures | Storage/database tools and separate procedures |

No platform replaces database backup, replication, quorum, or consistency logic. Check RPO/RTO, snapshot consistency, single-writer guarantees, fencing, failover, and data locality.

## 10. Security and Multi-Tenancy

### Kubernetes

Kubernetes provides control layers such as authentication, RBAC, ServiceAccounts, admission control, Pod Security Standards, resource quotas, and NetworkPolicy. NetworkPolicy requires CNI enforcement support. Teams can be organized using Namespaces, though Namespaces are not kernel or VM boundaries; nodes and kernels can still be shared.

High flexibility requires careful design of identity, permissions, admission, and network segmentation. A multi-tenant cluster needs a defined threat model and may require separate node pools or clusters for tenants with differing trust levels.

### Docker Swarm

Swarm uses mutual TLS to protect inter-node communication and provides manager/worker roles. Secrets and configs help distribute configuration to services; manager quorum protects orchestration state. However, built-in authorization and multi-tenancy models are less granular than Kubernetes. If untrusted teams share a cluster, tightly control Docker daemon access, manager privileges, host access, and network separation.

### Nomad

Nomad supports TLS, ACL policies, and tokens to control API access. Advanced namespace and policy capabilities depend on edition and configuration. Vault can issue dynamic secrets or manage credentials; Consul can support service identity and service mesh. These integrations must be deployed and operated separately.

### Security Questions When Selecting a Platform

- Who can create, modify, and delete jobs/services, and who can administer the cluster?
- Can permissions be separated across teams and namespaces/workspaces?
- How are secrets stored, transmitted, mounted, rotated, and audited?
- Is there network segmentation between untrusted workloads?
- Can image provenance, non-root execution, capabilities, and resource limits be enforced?
- Are audit logs sufficient to trace who modified workloads?
- Can workloads access the host filesystem, runtime socket, or metadata endpoints?

If multi-tenancy requirements are strict, evaluate using a threat model and real permission tests. Fewer concepts do not automatically imply stronger default isolation.

## 11. Extensibility and Ecosystem

### Kubernetes

Kubernetes has a broad ecosystem for networking, storage, policy, observability, GitOps, autoscaling, secrets, service mesh, and progressive delivery. CRDs and controllers enable building APIs for internal services. Many cloud providers offer managed Kubernetes services.

The benefit is broad integrations, shared skills, and common tooling. The cost is numerous choices, multiple abstraction layers, complex upgrades, and risk of overlapping configurations.

### Docker Swarm

Swarm offers an experience close to Docker Engine and Compose/stack, fitting relatively simple container services. Its ecosystem for extensions, policies, storage/network integrations, and specialized orchestration tooling is smaller than Kubernetes. Evaluate long-term supportability, scaling needs, and operational strategy before choosing it for a new platform.

### Nomad

Nomad can orchestrate multiple workload types via task drivers and pair with Consul, Vault, and other infrastructure tools. This approach is useful when wanting a relatively compact scheduler for mixed workloads. However, the operations team must design integrations, discovery, secrets, ingress, policies, and observability so components work cohesively.

## 12. Operational Cost and Complexity

Do not measure complexity solely by the number of control-plane processes. Account for the full production platform: networking, storage, identity, secrets, ingress, monitoring, backups, upgrades, policies, and on-call.

| Aspect | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Starting with a simple service | Requires understanding many objects and components | Usually fast if already using Docker | Job declaration is relatively direct |
| Large platform and multiple teams | Rich primitives and governance tooling | May require adding many external systems | Can fit organizations using the HashiCorp stack; requires tenancy design |
| Control-plane upgrades | Requires planning versions, API deprecations, add-ons, and node upgrades | Manage manager/worker Docker Engine and version compatibility | Manage server/client versions, plugins, and integrations |
| Networking/storage | Must choose CNI/CSI and operate add-ons | Basic built-in overlay/volumes, extended via plugins | Network modes/CSI and optional integrations |
| Troubleshooting | Multiple layers of objects/controllers/plugins | Relatively compact service/task model | Analyze jobs, allocations, clients, servers, and integrations |
| Ecosystem | Broad | Narrower | Moderate, strong when paired with related tools |

Total cost of ownership also depends on team skills, managed service usage, cluster scale, workload count, and compliance needs. An easy-to-install platform can become costly if it lacks required governance features and forces you to build many surrounding components yourself.

## 13. Choosing a Platform by Scenario

### When Kubernetes Typically Fits

- There are many microservices and multiple teams deploying onto clusters.
- API extensibility, operators, or custom controllers are required.
- A broad ecosystem for policies, ingress, storage, autoscaling, and GitOps is needed.
- Clear primitives for StatefulSet, Job, Service, RBAC, quotas, and network policies are required.
- The organization has or is willing to invest in Kubernetes operational skills.

Kubernetes fits diverse application platform needs, but requires investing in standardizing cluster baselines, network/storage add-ons, security policies, and upgrade processes.

### When Docker Swarm Typically Fits

- Workloads are primarily stateless Docker services with a simple deployment model.
- The team already knows Docker and wants a compact service/task model.
- A broad controller/operator ecosystem or complex multi-tenancy is not needed.
- The team can accept supplementing some policy, observability, storage, and ingress capabilities themselves.

Swarm can be a reasonable choice for small environments or existing systems needing minimal orchestration concepts. Before choosing it for a new long-lived system, verify support roadmaps, scaling capabilities, and future integration needs.

### When Nomad Typically Fits

- Both containers and non-containerized workloads must be orchestrated on the same scheduler.
- A scheduler focused on jobs/tasks with a relatively compact operational model is desired.
- Consul/Vault and related integrations are already in use or the team is ready to operate them.
- Workloads need to be placed across diverse clients or infrastructures.
- The team wants to control discovery, secrets, networking, and ingress components according to its own architecture.

Nomad fits when mixed workload requirements and its scheduler approach match needs. Separately evaluate multi-tenancy, policy, CSI, and service networking capabilities based on the edition and plugins used.

## 14. Decision Matrix

You can use the following matrix as a starting point. This is qualitative guidance; weights should be adjusted to match actual organizational requirements.

| Priority requirement | Kubernetes | Docker Swarm | Nomad |
| --- | --- | --- | --- |
| Broad container/cloud-native ecosystem | Very well suited | More limited | Suitable via integrations |
| Simplicity for small Docker services | Can be too many components | Very well suited | Suitable |
| API extensibility and custom controllers | Very well suited | Limited | Plugins/integrations available, different model |
| Containers and non-container workloads | Primarily containers; extensible depending on solution | Primarily container services | Very well suited via task drivers |
| Deep integration with Consul/Vault | Can integrate | Can integrate externally | Native within ecosystem |
| Cluster-level multi-team governance | Many built-in primitives | Requires supplemental controls | Depends on edition, ACLs, and architecture |
| Stateful workloads with broad CSI ecosystem | Very well suited | Depends on volume plugins/backends | Suitable via CSI and backends |
| Small team wanting fewer concepts | May require significant investment | Often approachable | Relatively compact, depending on integrations |

### Decision Process

1. Inventory workloads: stateless, stateful, batch, daemon, VM/binary, or specialized workloads.
2. Specify availability, scaling, rollout, recovery, network, and storage requirements.
3. Define tenant boundaries, compliance, identity, and audit needs.
4. Check existing systems: cloud, registry, storage, networking, secrets, monitoring, and GitOps.
5. Estimate skills and costs for on-call, upgrades, backups, and incident response.
6. Run a proof of concept with representative workloads, including node failures, failed rollouts, and storage recovery.
7. Choose the platform whose total cost and operational risk fit the expected usage horizon.

## 15. What Should a Proof of Concept Test?

A demo that merely deploys one container successfully is insufficient to evaluate a platform. Test the same set of scenarios on each option:

| Test case | What to observe |
| --- | --- |
| Deploy three replicas | Is the declaration clear, and how are tasks distributed across nodes? |
| One container crashes | Restart or reschedule, and how long does recovery take? |
| One node loses network connectivity | How does the control plane detect it, and is there a risk of duplicate workloads running? |
| Rolling image update | How many instances are disrupted, health gates, and rollback? |
| Unhealthy Pod/task | How long until the endpoint is removed from discovery? |
| Scale from 3 to 10 then back to 2 | Scheduling, resource placement, and scaling latency |
| Workload needing persistent volume | Attach/detach, placement, recovery, and data consistency |
| Secret rotation | How new credentials reach workloads and how old credentials are invalidated |
| Unauthorized tenant accessing another workload | RBAC/ACL, network isolation, and audit |
| Temporary control-plane disconnect | Do running workloads continue serving, and what becomes stale? |
| Node/manager/server upgrade | Rolling upgrade, quorum safety, and rollback |

Record results by recovery time, failed request count, affected tasks/Pods, required manual actions, and clarity of logs/events. Compare both developer experience and the workload placed on platform/on-call teams.

## 16. Common Misconceptions

- **All three platforms only differ in YAML/HCL syntax:** false. They differ in API models, schedulers, networking, storage, and ecosystems.
- **Having desired state means every failure self-heals:** false. Recovery depends on health signals, controllers, schedulers, storage, and policies.
- **Container restart equals task reschedule:** false. Restart may keep the same node; reschedule creates a new allocation/task and may change nodes.
- **Swarm lacks service discovery:** false. Swarm has DNS-based discovery, VIP, and DNSRR.
- **Nomad strictly requires Consul and Vault:** false. These are common integrations, but other discovery/secrets mechanisms can be chosen; define your actual needs.
- **Kubernetes automatically provides all networking and storage:** false. CNI, CSI, ingress/gateway, and backends typically need separate deployment.
- **StatefulSet alone guarantees safe databases:** false. StatefulSet provides identity and volume association; databases still require quorum, replication, fencing, and backups.
- **High replica counts always guarantee availability:** false if replicas share the same node/zone, share dependencies, or lack sufficient resources.
- **Fewer components always result in lower total cost:** false if missing governance, audit, storage, or observability must be built in-house.
- **Managed control planes eliminate operational responsibility:** false. Application teams remain responsible for workloads, network policies, storage, secrets, backups, and recoverability.

## Self-Check

**Scenario 1:** An organization has 40 microservices, 8 development teams, and needs namespace-scoped RBAC, security policies, and GitOps. Which characteristics make Kubernetes worth evaluating first?

**Scenario 2:** A small team runs 6 stateless Docker services across a few machines without needing custom controllers or multi-tenant governance. Why might Swarm fit? What long-term limitations should be verified?

**Scenario 3:** An organization needs to run containers, legacy binaries, and batch workloads on the same scheduler while already operating Consul and Vault. What advantages does Nomad offer here?

**Scenario 4:** A service has three replicas. One node loses connectivity to the control plane but still reaches the database. What could happen if the scheduler creates a replacement replica on another node? Which mechanisms need checking?

**Scenario 5:** A workload uses a node-local persistent volume. Why cannot you assume the task will restart on another node and continue using the same data after a node failure?

**Scenario 6:** All three platforms successfully deploy an image. Propose at least five tests to evaluate production readiness.

Suggested answers:

1. Kubernetes provides API objects, Namespaces, RBAC, admission, quotas, and rich GitOps and policy ecosystems. Evaluate team skills and operational costs for control plane/add-ons.
2. Swarm provides built-in services/tasks and overlay/discovery, a compact model for Docker services. Check support roadmaps, multi-tenancy, policies, storage, observability, and scaling needs.
3. Nomad offers task drivers and a job model for multiple workload types; Consul/Vault can integrate service discovery, health, mesh, and secrets.
4. Two instances could run simultaneously during a network partition. You need fencing, application-level quorum/leader election, single-writer storage controls, and a way to verify the old node has stopped writing.
5. Local volumes are tied to a node; rescheduling to another node does not automatically move data. You need shared/replicated storage backends, placement constraints, or restore procedures.
6. You can test node failures, crashes/restarts, rollouts/rollbacks, service discovery when unhealthy, scaling, persistent storage recovery, secret rotation, tenant isolation, and control-plane outages.

Choose an orchestration platform by comparing workload models, control loops, scheduling, networking, storage, security, and operational costs on the same scenario. Kubernetes fits extensible application platforms and large ecosystems; Swarm fits relatively simple Docker services; Nomad stands out when a scheduler for mixed workloads and HashiCorp ecosystem integration are needed. The final decision should rest on a proof of concept covering failure and recovery scenarios, not just a single successful deployment.
