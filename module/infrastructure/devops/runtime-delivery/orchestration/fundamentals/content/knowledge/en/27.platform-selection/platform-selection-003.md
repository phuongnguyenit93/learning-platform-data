# Distinguishing Orchestration Platforms from Managed Container Services

## Two Ways to Provide Container Execution Capacity

When migrating applications to containers, an organization must decide how to schedule, launch, monitor, scale, and recover workloads. You can self-operate an orchestration platform like Kubernetes, use a managed Kubernetes service, or use a container service with a provider-operated deployment model.

All of these options run containers, but they differ in the API layer your team uses and the infrastructure layer the provider is responsible for. Choosing a platform that is too low-level requires heavy investment in operating clusters, nodes, networking, and add-ons. Choosing a service that is too abstract may leave teams lacking control over scheduling, networking, storage, or custom extensions.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand workload orchestration platforms, Pod lifecycles, scheduling, discovery, storage, rollouts, self-healing, autoscaling, access control, and observability. Those capabilities help evaluate when the full Kubernetes model is needed, when a managed container service meets requirements, and when multiple models should be combined.

## Distinguishing Platform Models

The market can be viewed along a spectrum of management levels rather than just two buckets:

| Model | API and abstraction | Provider typically manages | User team remains responsible for |
| --- | --- | --- | --- |
| Self-managed Kubernetes | Full Kubernetes API | May provide servers/VMs or compute primitives; does not operate the Kubernetes control plane | Control plane, nodes, upgrades, networking, storage, add-ons, security, and workloads |
| Managed Kubernetes | Full or near-full Kubernetes API | Part or all of the control plane; may offer node management options | Cluster config, node pools per service model, workloads, policies, add-ons, and integrations |
| Managed container orchestration service | Proprietary API such as task, service, revision, or application | Orchestration control plane and much of container infrastructure operations | Images, app config, IAM, networking, storage, scaling policies, secrets, and observability |
| Serverless container platform | Application, job, or endpoint deployment API | Container execution infrastructure and most on-demand scheduling/scaling | Code/images, runtime config, access permissions, data, concurrency limits, and costs |

Commercial product names do not always map cleanly to these categories. A single service may offer multiple modes: managed Kubernetes with customer-managed nodes, managed Kubernetes with automated node provisioning, or a serverless container runtime attached to an orchestrator. Read the responsibility matrix and limitations of the exact service mode selected.

### Self-Managed Kubernetes

With self-managed Kubernetes, the organization builds and operates both the control plane and worker nodes. It can run on physical servers, virtual machines, or cloud infrastructure. The platform team controls API server, etcd, scheduler, controller manager, certificates, network plugins, CSI, ingress, metrics, and upgrade processes.

This model fits when deep control is needed, specialized infrastructure constraints exist, or the team has sufficient capability to maintain the platform. In exchange, the team is responsible for control-plane availability, etcd backup/restore, security, capacity, node lifecycles, and recovery procedures.

Self-managed does not mean writing your own scheduler or container runtime. Kubernetes and ecosystem components remain off-the-shelf software; responsibility lies in deploying, configuring, updating, monitoring, and troubleshooting them.

### Managed Kubernetes

Managed Kubernetes services provide a control plane operated by the provider to varying degrees. Users still interact with the Kubernetes API, declaring Deployment, StatefulSet, Job, Service, Ingress/Gateway, HPA, RBAC, and other resources.

Representative examples include Amazon EKS, Azure Kubernetes Service (AKS), and Google Kubernetes Engine (GKE). Details of the control plane, node provisioning, auto mode, networking, upgrade channels, and add-ons vary by provider, version, and configuration.

Managed Kubernetes reduces the burden of operating certain control-plane components, but does not automatically make applications secure or clusters production-ready. Teams still need to manage:
- Kubernetes versions and upgrade plans;
- node pools, node images, capacity, and autoscaling per the selected model;
- CNI, CSI, DNS, ingress/gateway, and add-ons;
- namespaces, RBAC, NetworkPolicy, and Pod Security;
- requests/limits, quotas, scheduling, and disruption budgets;
- application data backups, secrets, logs, metrics, and traces;
- costs, service limits, and integrations with surrounding infrastructure.

Some services can self-manage nodes or provide automated node provisioning modes. In those cases, the scope of responsibility shifts, yet users must still understand scheduling, storage, networking, and policy limits.

### Managed Container Services

Managed container services typically expose a higher-level API than Kubernetes. Instead of directly declaring Pods, ReplicaSets, and Deployments, users may declare tasks, services, applications, revisions, or jobs. The provider operates the orchestration control plane and may manage the underlying container runtime infrastructure.

Representative examples include Amazon ECS, Google Cloud Run, and Azure Container Apps. They do not share the same abstractions or compatibility levels; some focus on task/service orchestration, while others focus on HTTP or event-driven application deployments. Do not assume every service in this category supports daemons, privileged containers, stateful workloads, or arbitrary network policies.

A serverless compute option can also simply be the container execution layer beneath another orchestrator. For example, AWS Fargate provides compute for ECS tasks or EKS Pods; it does not replace the orchestration API of ECS or Kubernetes. When comparing options, separate the orchestration layer (who decides desired state and placement) from the compute layer (who provisions machines and runtimes).

This model fits when applications are primarily stateless services, workers, or jobs, and the organization wants to reduce cluster management effort. Teams typically focus on images, configuration, IAM, networking, scaling, logs, and data.

### Serverless Containers Are a Form of Managed Service

Serverless container platforms typically provision and reclaim compute on demand, sometimes scaling to zero when no requests or events arrive. Users do not manage nodes in the traditional sense.

This reduces idle capacity and node operations, but introduces trade-offs:
- cold starts when the platform must spin up a new instance;
- limits on execution duration, concurrency, CPU/memory, or workload types;
- requirements that applications fit a stateless model or temporary filesystem;
- less control over placement and node-level tuning;
- costs that can climb with processing duration, request volume, networking, or always-on minimums.

Serverless does not mean there are no servers or no application operations. The provider manages most execution infrastructure; the customer still manages reliability, security, configuration, data, and application costs.

## Comparing Across Responsibility Layers

The most important boundary is who operates each layer and who is accountable when that layer fails.

| Layer | Self-managed Kubernetes | Managed Kubernetes | Managed container service |
| --- | --- | --- | --- |
| Control plane | Customer team | Mostly provider-managed | Provider-managed |
| Scheduler/orchestrator | Customer operates Kubernetes | Provider operates Kubernetes control plane | Provider operates proprietary orchestrator |
| Worker nodes/compute | Customer provisions and operates | Service-dependent: customer manages nodes or uses automated mode | Usually provider-managed, may offer compute options |
| Runtime/container host | Customer | Shared per node model | Usually provider-managed |
| Workloads and images | Customer | Customer | Customer |
| Network policy and service connectivity | Customer designs/operates | Shared between service and customer | Per service features and abstractions |
| Storage and app data backups | Customer | Customer alongside storage service | Customer selects and operates data; service may limit volume types |
| IAM and workload permissions | Customer | Shared cloud identity and Kubernetes RBAC | Primarily via platform IAM/service identity |
| Logging/metrics/tracing | Customer integrates | Customer integrates with managed services | Often built-in; customer still configures and monitors |
| Upgrades and patches | Customer | Shared; control plane may be upgraded by provider | Provider manages platform layer; customer updates images and runtime dependencies |

This table is a general model. Specific service agreements may shift a responsibility from the customer to the provider or vice versa. Verify who is responsible for control-plane backups, node upgrades, kernel patches, CNI, CSI, host images, and incident recovery.

### Managed Does Not Mean Fully Managed

A service with "managed" in its name may still require users to:
- create and upgrade node pools;
- install ingress controllers or service meshes;
- configure CNI/CSI;
- operate autoscalers;
- manage certificates and secrets;
- configure policies, quotas, and network isolation;
- monitor logs, metrics, traces, and alerts.

Conversely, a container service that does not expose the Kubernetes API can still automate scheduling, health checks, restarts, rollouts, and autoscaling. The difference is that users control it through a proprietary API and lack Kubernetes's full extensibility.

## Differences in Deployment and Scheduling Models

In Kubernetes, workloads are declared via resources such as Deployment, StatefulSet, Job, and CronJob. Users can set requests/limits, nodeSelector, affinity, tolerations, topology spread, volume claims, service accounts, and security contexts.

In managed container services, similar concepts may be expressed using:
- task definitions or container specifications;
- service desired counts;
- revisions and rollout strategies;
- placement constraints or capacity providers;
- job queues and task retries;
- application scaling rules;
- service discovery and network attachments.

Do not assume these concepts map one-to-one. For instance, a service might support desired counts and health checks without letting users specify Pod topology spread or CSI volumes. If an application relies on a specific Kubernetes feature, check the service's API and limits before selecting it.

### Kubernetes Workload Example

A Deployment can declare three replicas, resource requests, readiness, and a rolling update:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: commerce
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/catalog-api:2.1.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
~~~

Kubernetes controllers continuously reconcile actual state with desired state. Users can extend the model with HPA, PDB, NetworkPolicy, ConfigMap, Secret, Service, and many other resources.

### Proprietary-Abstraction Container Service Example

A container service can express the same intent at a higher level as follows:

~~~yaml
service:
  name: catalog-api
  image: registry.example.com/commerce/catalog-api:2.1.0
  desiredInstances: 3
  port: 8080
  healthCheck:
    path: /ready
  rollout:
    strategy: rolling
    minimumHealthyInstances: 3
  resources:
    cpu: 0.25
    memory: 256Mi
~~~

This is pseudoconfiguration to illustrate the concept, not a specific provider's manifest. Real services have their own schemas, terminology, health checks, placement, and rollout semantics.

When evaluating, try to answer: can Pods be placed on specific nodes; can they spread across zones; can required volumes be mounted; can daemon or privileged workloads run; can retries and disruptions be configured as desired? If not, determine whether those limitations impact application requirements.

## Networking and Service Discovery

Kubernetes provides Services, internal DNS, EndpointSlices, Ingress/Gateway API, and NetworkPolicy (when supported by the CNI). Applications typically connect to stable Service names; Pod IPs can change over the Pod lifecycle.

Managed container services usually provide service discovery, load balancing, and network attachments through their own models. Some services generate DNS names for services; others integrate directly with load balancers or event triggers. Check:
- internal communication across services and namespaces/projects;
- ingress from the internet or private networks;
- egress to databases, APIs, and external services;
- DNS, TLS, certificates, and service identity;
- network segmentation and policies;
- IP, port, load balancer, and throughput limits;
- private connectivity to on-premises systems.

If an organization already relies heavily on NetworkPolicies, service meshes, ingress controllers, and east-west traffic rules on Kubernetes, moving to another container service may require redesign. Conversely, simple applications needing only HTTP ingress and database connectivity may not need the full complexity of Kubernetes networking.

## Storage and Stateful Workloads

Stateless workloads are typically easier to move between platforms because primary state sits in external databases or object storage. Stateful workloads may depend on:
- volumes and access modes;
- zone-aware volume topology;
- snapshots and backups;
- attach/detach semantics;
- filesystem performance;
- local persistent storage;
- stable replica identities;
- startup ordering and data recovery.

Kubernetes provides PersistentVolume, PersistentVolumeClaim, StorageClass, and StatefulSet. Managed container services may support networked volumes, ephemeral disks, or proprietary storage services, though they do not always provide equivalent semantics.

Before migrating stateful workloads, verify data export methods, consistency, downtime, replication, cutover, and rollback. Do not treat a container starting successfully as proof that data migrated safely.

## Autoscaling and Cost Models

Platforms can scale at multiple levels:
- application replica/task/instance count;
- node or compute capacity count;
- concurrency and request handling;
- workers driven by queue depth or event backlog;
- scale-to-zero and scale-from-zero.

Kubernetes provides HPA to change Pod counts based on metrics, Cluster Autoscaler or node provisioning to adjust node counts, and custom/external metric mechanisms when needed. Managed container services may offer target tracking, request concurrency, scheduled scaling, or event-driven scaling.

Identify scaling triggers and limits:
- CPU/memory or request rate;
- queue depth or message age;
- min/max instances;
- instance startup time;
- cold starts;
- quota limits and capacity ramp-up speed;
- graceful scale-in and draining;
- downstream dependency connections as replicas scale up.

### Comparing Total Cost

Do not compare based solely on CPU/memory unit prices. Total cost of ownership (TCO) includes:

| Component | Self-managed Kubernetes | Managed Kubernetes | Managed container service |
| --- | --- | --- | --- |
| Compute | Nodes/VMs/bare metal and headroom | Nodes or compute modes per service | Instances/tasks or resources per execution duration |
| Control plane | Infrastructure, operations, and redundancy borne by organization | Service fee or provider component pricing | Usually bundled into service pricing or billed separately |
| Platform engineering | Higher, must operate many components | Moderate, still manage clusters/add-ons | Usually lower at cluster layer, still operate applications |
| Observability/network/storage | Organization integrates and pays | Organization pays related service fees | May use built-in integrations, yet logs, network, and storage still incur fees |
| Idle capacity | Nodes and headroom may need to stay always-on | Depends on node autoscaling and workloads | Can be reduced via scale-to-zero; may pay for min instances |
| Disruption cost | Impact from self-operated platform failures | Shared with provider | Depends on service limits and provider dependency |

Managed services can lower operational staffing costs but carry higher unit compute or network prices. Kubernetes can leverage bin-packing and multiple workload types on a shared cluster, but requires headroom and a platform team. Serverless can be efficient for request- or event-driven workloads, though cold starts, execution duration, and egress traffic can alter costs.

Calculate costs against realistic load profiles, including baseline load, peak load, idle hours, environment counts, log volumes, storage, egress, support plans, and operational staffing.

## Portability and Vendor Lock-In

Kubernetes provides a standardized API and resource model, giving workloads a path to move across clusters. However, Kubernetes does not guarantee complete application portability. Dependencies can arise in:
- Load balancers, ingress, DNS, and CNI;
- StorageClasses, CSI drivers, and snapshots;
- IAM/workload identity;
- secret managers;
- managed databases, queues, and object storage;
- autoscaling and node provisioning;
- policy engines, service meshes, and observability;
- specialized CRDs and operators.

Managed container services can introduce additional dependencies on the provider's APIs, deployment descriptors, IAM, event integrations, and service discovery. In return, those integrations can substantially reduce operational effort.

Lock-in should not automatically be viewed as negative. If a managed service meets requirements well and helps teams focus on the product, using proprietary APIs can be a sound decision. What matters is knowing the exit cost, which data is hard to move, and how to redeploy or export data when needed.

A practical portability plan should identify:
- whether images can run on another runtime;
- whether configurations are stored in version control;
- whether data can be exported in open formats;
- whether DNS, networking, and identity can map to another platform;
- whether logs, metrics, and traces can move backends;
- time and downtime required for migration;
- which cloud-specific services would have to be replaced.

## Security and the Shared Responsibility Model

Regardless of the chosen platform, the customer remains responsible for application security, data, access permissions, and configuration. The provider is responsible for the infrastructure layers defined in the service agreement.

For Kubernetes, manage:
- Kubernetes RBAC and cloud IAM;
- ServiceAccounts and workload identity;
- network segmentation;
- Pod Security Admission/admission policies;
- image provenance, scanning, and registry access;
- secret management and encryption;
- node patching and control-plane upgrades per service boundaries;
- audit logs and incident response.

For managed container services, verify:
- task/application identity;
- image pull and secret access permissions;
- network ingress/egress;
- volume and data service access permissions;
- isolation across tenants or projects;
- audit log export capability;
- runtime privilege limits and privileged configurations.

Managed services do not eliminate misconfigurations. An improperly exposed public ingress, an overly broad role, or a secret leaked in an environment variable can still cause a security incident.

## Platform Selection Examples by Scenario

| Scenario | Typically suitable option | Rationale and points to check |
| --- | --- | --- |
| Multiple teams using CRDs, operators, policies, and service mesh | Kubernetes, typically managed Kubernetes | Requires extensible APIs, scheduling, and consistent governance |
| Workloads needing topology spread, GPUs, PVCs, and fine-grained placement | Kubernetes | Verify node pools, device plugins, CSI, and capacity |
| Stateless APIs, variable traffic, small team | Managed container service or serverless containers | Reduces node management; check cold starts, concurrency, and networking |
| Event- or queue-driven workers | Managed container job/service or Kubernetes Job | Choose based on retry needs, execution duration, throughput, and control |
| Long-running batch requiring specialized resources | Kubernetes Job or dedicated batch/container service | Check timeouts, retries, checkpoints, storage, and scheduling |
| Stateful services needing operators and volume topology | Kubernetes or managed data services | Evaluate backups, failover, storage, and data ownership |
| Organization without a cluster operations team | Managed container service or highly managed Kubernetes | Reduces operational scope, but still requires app and cloud skills |

These are initial suggestions, not rigid rules. An organization may use Kubernetes for a shared platform, a managed container service for simple APIs, and serverless services for event-driven tasks.

## Platform Evaluation and Selection Process

### Step 1: Describe Workloads

Classify applications:
- HTTP/API, worker, scheduled job, batch, or stateful service;
- stateless or stateful;
- execution duration and concurrency;
- CPU, memory, GPU, storage, and network requirements;
- HA, latency, recovery, and SLO requirements;
- dependencies and service discovery methods;
- code and tenant trust levels.

### Step 2: Identify Mandatory Capabilities

List non-negotiable requirements:
- whether Kubernetes API/CRDs/operators are required;
- scheduling by node, zone, taint, or affinity;
- volume access modes and storage topology;
- network policies, private networking, and service mesh;
- scale-to-zero or queue-based scaling;
- job retries, deadlines, and graceful shutdown;
- IAM, auditing, compliance, and data residency;
- portability or hybrid/on-premises execution requirements.

### Step 3: Assess Organizational Operational Capability

Evaluate:
- whether a platform/on-call team exists;
- who is responsible for upgrades and patching;
- who handles CNI/CSI, node, and control-plane incidents;
- whether backup/restore and disaster recovery procedures exist;
- whether cost management, observability, and security capabilities exist;
- engineering time available for platform work vs. product work.

### Step 4: Test Representative Workloads

Use a real service and another workload with different characteristics—for instance, a stateless API alongside a worker. Verify:
- deployments and rollbacks;
- scale-out/scale-in and time to capacity;
- Pod/task failures and self-healing;
- dependency outages;
- networking and storage;
- logging, metrics, traces, and auditing;
- access permissions and isolation;
- costs under normal and peak loads.

### Step 5: Evaluate TCO and Risks

Calculate compute, control plane, networking, storage, observability, support, and operational staffing. Also review migration costs, downtime, lock-in, and skills to hire or train.

### Step 6: Document the Decision

A platform decision record should include:
- requirements and assumptions;
- evaluated options;
- reasons for selecting the option and rejecting alternatives;
- provider and customer responsibilities;
- accepted technical limitations;
- projected costs;
- operational, upgrade, and recovery plans;
- conditions that trigger revisiting the decision.

## Pre-Onboarding Checklist for Workloads

1. Determine whether workloads need the Kubernetes API or simply need to run containers and scale.
2. Identify who operates the control plane, nodes, and runtime.
3. Verify scheduler/placement, zone spread, GPUs, and Pod/task limits.
4. Verify networking, service discovery, ingress, egress, and private connectivity.
5. Check storage, persistence, backups, and data portability.
6. Define health checks, rollouts, retries, disruptions, and graceful shutdown.
7. Check autoscaling, scale-to-zero, cold starts, and quotas.
8. Design IAM, workload identity, secrets, audits, and network isolation.
9. Verify logs, metrics, traces, alerting, and investigation capabilities.
10. Calculate TCO including compute, idle capacity, networking, storage, telemetry, and staffing.
11. Document proprietary APIs/services that create vendor dependencies.
12. Define data export, migration, and rollback plans.

## Selection Principles

- Choose Kubernetes when rich orchestration APIs, fine-grained scheduling, CRDs/operators, or multi-team governance are required.
- Choose managed Kubernetes when the Kubernetes API is required but you want the provider to operate part of the control plane.
- Choose a managed container service when provider abstractions adequately cover workloads and the organization wants to minimize cluster management.
- Choose serverless containers when workloads fit a request/event-driven model, runtime limits, and on-demand scaling.
- Evaluate actual responsibilities per service and per mode rather than relying on the word "managed" in the name.
- Compare TCO and operational capability, not just compute pricing.
- Verify networking, storage, security, observability, and recoverability with representative workloads.
- Document intentional lock-in and a migration plan if business conditions change.

Orchestration platforms offer deep control over how workloads are declared, scheduled, connected, stored, and recovered. Managed container services provide higher-level abstractions and take on additional operational responsibility from the provider. The right choice depends on workload requirements, platform engineering capability, required control, total cost, and service limits. When these criteria are validated against real workloads, an organization can choose the right abstraction level for each application type and operate it consistently across its lifecycle.
