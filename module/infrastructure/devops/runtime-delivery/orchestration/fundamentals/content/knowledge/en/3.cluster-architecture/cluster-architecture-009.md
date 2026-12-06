# Distinguishing Self-Managed Clusters from Managed Orchestration Services

When deploying Kubernetes, an organization must decide who is responsible for building and operating the cluster. With a **self-managed cluster**, the operations team installs, configures, and maintains most control plane and worker node components themselves. With a **managed Kubernetes service**, the platform provider handles part of cluster operations—typically the control plane—while the customer configures the cluster, manages workloads, and retains responsibility for many decisions around security, networking, data, and application availability.

Both models can run the same Kubernetes API and the same workloads such as Deployments, StatefulSets, Services, or Jobs. The key differences lie in responsibility boundaries, infrastructure control, operational effort, and how incidents are handled. Understanding these boundaries helps select an architecture aligned with team capability and system requirements.

## What Is a Self-Managed Cluster?

In a self-managed model, the organization takes responsibility for deploying and maintaining the components required for the cluster to operate. Depending on how it is built, the cluster can run on bare-metal servers, virtual machines in a data center, cloud infrastructure, or a combination of environments.

The operations team typically must manage:

- **Control plane:** API server, scheduler, controller manager, and the cluster datastore (typically etcd in standard Kubernetes).
- **Control plane availability:** node count, failure-domain distribution, API server load balancing, etcd quorum, and component failure recovery.
- **Worker nodes:** operating system, kubelet, container runtime, CPU/memory capacity, patching, and node replacement.
- **Networking and storage:** CNI, CSI, DNS, ingress, load balancers, network policies, and volume integration.
- **Cluster lifecycle:** installation, upgrades, certificate rotation, backups, restores, monitoring, and troubleshooting.

Self-management provides deep control over versions, configuration, topology, and infrastructure integration. In exchange, the organization needs reliable operational processes and staff who understand Kubernetes internals. Standing up a working test cluster does not mean you have a production platform capable of tolerating faults, upgrading safely, and recovering data.

## What Is a Managed Kubernetes Service?

With a managed service, a cloud or platform provider offers a service to provision and operate clusters. Common examples include Amazon Elastic Kubernetes Service (EKS), Azure Kubernetes Service (AKS), and Google Kubernetes Engine (GKE). Each service has its own implementation and responsibility scope, so review the selected service's documentation, version limits, SLA, and support terms.

Typically, the provider manages the control plane: deploying the API server, scheduler, controller manager, and underlying datastore; maintaining availability of those components; and handling part of control plane patching and upgrades per service policy. Customers create clusters via the provider's console or API and connect using Kubernetes tools such as `kubectl`.

Worker nodes can be provisioned as customer-configured node pools or node groups. Customers generally select machine types, counts, availability zones, autoscaling settings, and upgrade policies. Some services offer deeper node management modes or ways to run workloads without directly managing host servers. Those modes further reduce infrastructure work while potentially imposing constraints on configuration, workload types, or node access.

Therefore, "managed" does not mean the provider operates the entire application. The provider may own the control plane, yet the customer still manages Kubernetes configuration, access permissions, node pools, images, Secrets, network policies, application data, recoverability, and how the application handles failures.

## Responsibility Boundaries by Layer

Architecture can be divided into layers to clarify who owns which tasks. The table below outlines the common model; specifics vary across providers, service tiers, and node management modes.

| Layer | Self-Managed Cluster | Managed Kubernetes Service |
|---|---|---|
| Underlying infrastructure | Organization provisions servers, networking, storage, and failure domains. | Provider supplies service infrastructure; customer selects supported configurations and deployment scopes. |
| Control plane | Organization deploys, secures, monitors, backs up, and upgrades components. | Provider typically operates the control plane per service policy. |
| Cluster datastore | Organization operates etcd or equivalent datastore, including quorum, backup, and restore. | Provider typically manages the control plane's internal datastore; customer must verify backup/restore scope and application data ownership. |
| Worker nodes | Organization installs, patches, scales, and replaces nodes. | Customer typically manages node pools; provider may offer automated provisioning, patching, or deeper managed node modes. |
| Workload networking and storage | Organization selects and operates CNI, CSI, DNS, ingress, load balancers, and network policies. | Provider may offer managed integrations or add-ons; customer still configures connectivity, permissions, capacity, policies, and app availability. |
| Workloads and application data | Organization deploys and operates them. | Customer deploys and operates them; the Kubernetes service does not automatically guarantee app correctness or business data recoverability. |
| Identity and access | Organization designs authentication, RBAC, certificates, and auditing. | Provider may integrate IAM or identity systems; customer still designs cluster, namespace, and service account permissions. |

This boundary is commonly called the **shared responsibility model**. The provider is responsible for the service slice it operates; the customer is responsible for configurations, workloads, and data within their scope. Never assume that because a component is provider-managed, every risk associated with that component has been transferred away.

```mermaid
flowchart TB
    subgraph SELF[Self-managed cluster]
      S1[Operations team] --> S2[Infrastructure and control plane]
      S1 --> S3[Worker nodes and add-ons]
      S1 --> S4[Workloads and data]
    end
    subgraph MANAGED[Managed Kubernetes service]
      P1[Provider] --> P2[Control plane and service infrastructure]
      C1[Customer team] --> C2[Node pools and cluster config]
      C1 --> C3[Workloads, permissions, and data]
      C1 --> C4[Networking, storage, and add-ons per service boundary]
    end
```

## Differences in Day-to-Day Operations

### Installation and Cluster Creation

With a self-managed cluster, the team must choose how to bootstrap the control plane, design the API endpoint, deploy certificates, configure the datastore, set up inter-node networking, and install required add-ons. Those initial choices directly affect scaling and recovery later.

With a managed service, the provider typically provisions the control plane via an API or console. The customer still chooses regions/zones, networking, Kubernetes version, access identities, node pools, Pod/Service CIDR ranges, and add-ons. Cluster creation is simpler, yet misconfiguring CIDRs, IAM, or network connectivity can still stop workloads from functioning.

### High Availability and Fault Tolerance

In a self-managed cluster, the organization must design a fault-tolerant control plane itself. For example, etcd requires quorum to accept writes; multi-member deployments must span failure domains appropriately. The API server needs a stable, load-balanced endpoint. If the control plane or datastore lacks quorum, the cluster can lose the ability to process changes even while existing containers keep running on nodes.

In a managed service, the provider typically owns control plane availability per the service architecture and SLA. This reduces control plane operational burden, yet does not make applications highly available automatically. Customers still must spread worker nodes across zones, configure multiple replicas, readiness probes, disruption budgets, autoscaling, and design applications to tolerate node or zone failures.

A cluster with a highly available control plane but only one worker node can still go down if that node fails. Similarly, multiple replicas placed in the same failure zone provide no resilience against a full-zone outage.

### Upgrades and Patching

With a self-managed cluster, the team decides upgrade schedules and owns version alignment across the control plane, kubelet, container runtime, CNI, CSI, and add-ons. Teams must read compatibility matrices, audit deprecated APIs, test in staging, upgrade in supported order, and prepare rollback or recovery plans.

With a managed service, the provider maintains supported control plane versions and corresponding upgrade workflows. Customers still choose upgrade timing, update node pools, and validate add-ons, APIs, and applications. Some services enforce support windows or automatic upgrades by policy; missing deadlines can result in unexpected upgrades outside planned windows or falling out of support.

### Backups and Recovery

In a self-managed cluster, the organization must schedule etcd backups, protect backup artifacts, verify restore capability, and document control plane recovery procedures. Backups must be consistent and stored somewhere accessible if the cluster infrastructure fails.

In a managed service, the provider typically manages the control plane datastore, though backup/restore scope, retention periods, and how customers request recovery depend on the service. Even when the control plane is protected, customers must still back up application data such as volumes, databases, object storage, configurations, and Secrets to meet system recovery requirements. A backup that has never been test-restored does not prove RPO and RTO objectives.

### Monitoring and Troubleshooting

Self-managed teams have deeper access to control plane logs and processes, yet must collect, store, and alert on them themselves. With a managed service, some control plane logs and metrics may be exposed through the provider's monitoring service; granularity and retention vary by product.

In both models, customers must monitor node health, Pods, scheduling, resource usage, DNS, networking, volumes, application errors, and service latency. When an incident happens, determine whether it sits in the control plane, worker nodes, add-ons, underlying infrastructure, or the workload itself. With managed services, provider service health status and support channels become part of the diagnostic workflow.

## Comparison of Decision Factors

| Criterion | Self-Managed Cluster | Managed Service |
|---|---|---|
| Control | High; allows deep customization of topology and control plane components. | Focused on configurations supported by the service; control plane access and tuning are limited. |
| Operational effort | High; requires staff to maintain the control plane and full cluster lifecycle. | Lower on the control plane; still requires operating workloads, nodes, and integrations. |
| Time to deploy | Depends on team automation and engineering capability. | Usually faster via built-in cluster creation APIs and workflows. |
| Upgrades | More control, but compatibility checks and execution are fully self-owned. | Provider maintains platform versions; customer still plans and upgrades their owned components. |
| Control plane availability | Organization designs, tests, and operates it. | Usually provided according to service architecture and SLA. |
| Cost | Infrastructure plus staffing, tooling, on-call rotation, and incident costs. | Service fees and node infrastructure plus workload, support, networking, storage, and customer operational costs. |
| Customization and special environments | Suitable when deep control or restricted environments are required. | Constrained by features, policies, and regions supported by the provider. |
| Provider lock-in | Can reduce orchestration-service lock-in, though still tied to chosen infrastructure and distribution. | May rely on provider-specific IAM, load balancers, storage, networking, and APIs. |

Neither model is universally cheaper. Self-management may avoid service fees while increasing staffing, on-call, and maintenance costs. Managed services carry platform fees while freeing time spent on the control plane. Comparisons should rely on Total Cost of Ownership (TCO) over a meaningful horizon, factoring in outage costs and team capacity.

## Node Management Tiers in Managed Services

Not all managed Kubernetes services manage worker nodes at the same level. Three common tiers exist:

1. **Customer-managed nodes:** the customer provisions VMs or servers, installs node components, and maintains their lifecycle.
2. **Service-assisted managed node pools:** the customer declares machine types, counts, and policies; the service assists with creating, replacing, or upgrading nodes per configuration.
3. **Serverless/node-less workload modes:** the provider provisions execution environments or nodes on demand. Customers focus on Pods and supported policies, while potentially facing constraints on workload types, node access, resources, or scheduling behavior.

Specific names and capabilities vary by provider. When evaluating options, verify who patches the OS, who replaces unhealthy nodes, who handles capacity, how resources are billed, and which customizations are unsupported. Deeper node management reduces infrastructure tasks at the cost of some control.

## Security in the Shared Responsibility Model

With a self-managed cluster, the organization controls more components and must secure a wider surface area: API endpoints, certificates, datastores, nodes, OS, runtime, networking, and access permissions. Teams must restrict admin access, encrypt sensitive data, enforce network controls, apply patches, and retain audit logs.

With a managed service, the provider secures underlying infrastructure and the control plane within service scope; the customer configures identities, Kubernetes RBAC, cloud IAM roles, service accounts, Secrets, images, network policies, and data. IAM integration is convenient, yet overly broad permissions or long-lived credentials must still be avoided.

In both models, critical questions remain: who can reach the API server; which identities workloads use; how Secrets are encrypted and rotated; how nodes and images are patched; whether cross-namespace traffic is restricted; how long audit logs are retained; and whether data can be restored within required timeframes.

## Portability and Platform Dependencies

Kubernetes offers a relatively consistent API and workload model, so Deployments, Services, ConfigMaps, and many standard resources can move between clusters. However, portability does not mean every configuration works identically across environments.

Common sources of platform dependency include:

- Authorization mechanisms and identity integration with the provider's IAM.
- Load balancers, ingress controllers, DNS, and IP allocation methods.
- StorageClasses, CSI drivers, snapshots, and storage policies.
- CNI, network policies, routing, and private network connectivity.
- Node autoscaling, scheduling policies, and serverless node modes.
- Logging, monitoring, secrets managers, and external data services.

If portability matters, package workloads with manifests or Helm charts, manage configuration via GitOps, standardize CI/CD workflows, and isolate platform-dependent settings into a separate layer. Test data recovery and traffic cutover as well, since stateful data is usually harder to migrate than workload manifests.

## Choosing the Right Model for Each Scenario

A self-managed cluster fits organizations that need deep control over the control plane or infrastructure, must run on-premises or in connectivity-restricted environments, have specialized customization needs, and maintain a team capable of continuous operations. It also fits teams with mature automation, monitoring, backup, and incident response practices.

A managed service usually fits teams wanting to focus on products and workloads, needing fast cluster creation, preferring not to maintain etcd and the control plane, or wanting built-in integration with IAM, networking, storage, and cloud services. It is often a practical choice for small teams or organizations standardizing on a single provider.

Use the following questions to guide the decision:

1. Does the team have on-call capacity and skills to handle the control plane, datastore, and Kubernetes upgrades?
2. Are there strict requirements around data residency, air-gapped environments, hardware, or control plane tuning?
3. Does the provider support the regions, versions, add-ons, networking, and storage required by workloads?
4. Who owns backup, restore, and meeting RPO/RTO for both the cluster and application data?
5. What is the total cost across infrastructure, service fees, staffing, tooling, support, and outage risk?
6. What degree of portability across clouds or between cloud and on-premises does the organization require?

Some organizations adopt a hybrid approach: managed Kubernetes for standard workloads and self-managed clusters for specialized or edge environments. Hybrid models increase the number of platforms requiring standardization and monitoring, so deployment practices, security policies, logging, and incident workflows must stay aligned.

## Example Pre-Production Evaluation Workflow

Suppose a development team wants to deploy a customer-facing API with three replicas, autoscaling, and a defined data recovery timeframe. Before picking a model, the team should:

1. Define requirements for load, availability, RPO/RTO, deployment regions, and data compliance.
2. List required components: control plane, node pools, CNI, ingress, CSI, monitoring, logging, IAM, and backups.
3. Explicitly assign who creates, patches, upgrades, monitors, and restores each component.
4. Estimate TCO over the operational horizon, including on-call staffing and service fees.
5. Build a staging environment, deploy workloads, and test rollouts, autoscaling, node failures, network failures, and restores.
6. Document incident runbooks, alert thresholds, provider support contacts, and failover criteria.

After creating a cluster, verify connectivity and inspect baseline resources with standard Kubernetes commands:

```bash
# Check API endpoint and cluster info
kubectl cluster-info

# View nodes and readiness status
kubectl get nodes -o wide

# View workloads across all namespaces
kubectl get pods -A

# View configured storage classes
kubectl get storageclass

# View recent events in the current namespace
kubectl get events --sort-by=.metadata.creationTimestamp
```

These commands inspect Kubernetes state, yet do not replace checking underlying infrastructure and managed service status. For self-managed clusters, also inspect control plane health, datastore health, backups, and load balancer endpoints. For managed clusters, monitor service health, node pools, upgrade policies, and provider alerts.

## Summary

Self-managed clusters grant deep control while requiring the organization to operate the control plane, datastore, worker nodes, and platform integrations. Managed Kubernetes services offload part of that work—typically the control plane—to a provider; customers remain responsible for nodes per their chosen tier, cluster configuration, workloads, security, and application data.

When choosing, compare actual responsibility boundaries, control needs, team capability, availability, recoverability, TCO, and platform lock-in. A cluster is production-ready only when every layer has a clear owner and upgrade, monitoring, backup, and restore workflows have been tested.
