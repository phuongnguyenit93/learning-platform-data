# Separating Terraform Cluster Management from Application Deployment Tools

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish the Kubernetes infrastructure and platform configuration layer from the lifecycle of applications running on the cluster.
- Identify the appropriate responsibilities for Terraform, Helm, kubectl, and GitOps tools such as Argo CD or Flux.
- Design resource ownership boundaries to prevent multiple tools from modifying the same object.
- Organize change, verification, and handoff workflows between the infrastructure team and application development teams.

## Why Is Separating Responsibilities Necessary?

A Kubernetes system typically has two groups of changes occurring at different cadences. The first group creates and maintains the environment where workloads can run: networking, control plane, nodes, identities, access permissions, storage, and platform components. The second group delivers application versions into that environment: Deployments, Services, configuration, image versions, replica counts, and release rules.

Terraform is designed to describe infrastructure declaratively, plan changes, and manage resource lifecycles through state. Kubernetes tools such as kubectl, Helm, and GitOps controllers focus on applying or maintaining the desired state of workloads within the cluster. They may interact with the same Kubernetes API, but they serve different operational purposes.

Without agreed-upon ownership, two tools can continuously overwrite each other's changes. For example, Terraform sets a Deployment's replica count to two, while another controller scales it up to four. The next `terraform apply` may reset the replica count back to two; the other controller then adjusts it back to four. The result is unpredictable state, noisy change plans, and complicated troubleshooting.

Clear boundaries ensure each resource has a single primary owner while still allowing Terraform and deployment tools to coordinate within a unified workflow.

## What Does Terraform Manage?

Terraform is well-suited for resources with a relatively long lifecycle that require controlled management across environments, accounts, or deployment regions. In the context of Kubernetes, its scope typically includes:

| Resource Group | Examples | Typical Terraform Responsibilities |
|---|---|---|
| Cluster infrastructure | Kubernetes cluster, managed control plane, node pools, or server groups | Create, configure, upgrade on schedule, and destroy the cluster when approved |
| Networking and connectivity | VPC/VNet, subnets, routes, firewalls/security groups, foundational load balancers | Establish connectivity paths and network policies at the infrastructure layer |
| Identity and permissions | Provider-side IAM/service accounts, cluster access roles, identity bindings | Grant permissions to operators, nodes, and workloads according to the chosen security model |
| Foundational storage | Disks, volumes, storage accounts, CSI integration configuration | Provision storage services and dependencies at the infrastructure layer |
| Platform components | Network add-ons, DNS, ingress controllers, metrics, or policy engines | Install when the component is treated as part of the platform and has a clear owner |
| Shared resources | Platform namespaces, quotas, or certain cluster-level policies | Manage when they belong to the platform operational contract and are not managed by another tool |

The exact scope depends on the provider and architecture. With managed Kubernetes services, Terraform typically creates the cluster, node pools, network configuration, and access permissions via the cloud provider. With self-managed clusters, Terraform can provision virtual machines, networking, disks, and supporting components; a Kubernetes installation tool may handle cluster initialization.

Terraform also has Kubernetes and Helm providers. Therefore, technically, Terraform can create Namespaces, ConfigMaps, Secrets, Deployments, or install Helm charts. This capability does not mean every application object should be placed in Terraform. The decision should be based on ownership and lifecycle: is that resource a stable platform configuration, or is it part of the application release cadence?

## What Do Application Deployment Tools Manage?

Once the cluster is ready, application teams need a frequent release workflow. The tools below support different workflow styles:

- **kubectl** sends manifests or commands directly to the Kubernetes API. It is useful for targeted operations, inspection, and troubleshooting; manual commands should be recorded to avoid creating out-of-band configuration.
- **Helm** packages manifests into charts, allows configuration via values, and manages release versions, upgrades, and rollbacks. Helm is often well-suited for applications with multiple Kubernetes resources that need to be released together.
- **Argo CD or Flux** watches configuration stored in Git and continuously reconciles cluster state with the declared state. This is the GitOps approach, suitable when you want application changes to go through code review and commit history.
- **CI/CD pipelines** run tests, build images, scan images, update manifests or charts, and trigger releases. Pipelines typically orchestrate the tools above rather than becoming the long-term source of cluster state themselves.

Application teams typically own application Deployments, StatefulSets, DaemonSets, application-level Services, Ingress or Gateway routes, ConfigMaps, Secrets provisioned through the organization's security mechanism, HPAs, Jobs, and image versions. The platform team can still enforce standards, policies, and limits on those objects.

There is no single resource list that fits every organization. For example, an Ingress Controller is a platform component, while an Ingress routing to a specific application typically belongs to the application team. Similarly, a Namespace may be pre-created by the platform team, while the Deployments inside it are managed by the application team.

## Recommended Responsibility Boundaries

An easy-to-operate division is to treat Terraform as managing **where the application runs**, and deployment tools as managing **how the application runs**.

```mermaid
flowchart TB
    subgraph TF[Terraform - platform lifecycle]
        A[Cloud account and networking]
        B[Kubernetes cluster and node pools]
        C[Identity and access permissions]
        D[Shared platform add-ons]
        A --> B
        B --> C
        B --> D
    end
    subgraph APP[Application deployment tools]
        E[Application Git repository]
        F[CI: testing and image packaging]
        G[Helm or GitOps controller]
        H[Deployment, Service, and application config]
        E --> F --> G --> H
    end
    B -->|Provides endpoint and access details| G
```

Terraform creates the cluster and provides necessary outputs such as the endpoint, CA certificate, or reference details so the deployment workflow can connect. Credentials should be obtained through short-lived identity mechanisms or an appropriate secret manager; avoid writing sensitive tokens directly into source code or state outputs with broad access.

Once the cluster is ready, pipelines or GitOps controllers deploy the application. Application workflows can run independently many times without needing `terraform apply` whenever an image or replica count changes. Conversely, node pool or network changes should not force application teams to re-release all workloads.

Example repository structure:

```text
infrastructure/
  environments/
    dev/
    staging/
    production/
  modules/
    network/
    kubernetes-cluster/
    cluster-addons/

applications/
  catalog-api/
    chart/
    values-dev.yaml
    values-production.yaml
  checkout-worker/
    base/
    overlays/
```

This is an illustrative organization approach. You can use separate repositories for infrastructure and applications, or a monorepo with separate review permissions. What matters is that the change workflow, write permissions, and owner of each directory must be clear.

## When Can Terraform Manage In-Cluster Resources?

There are valid cases for Terraform to manage Kubernetes resources or Helm releases:

1. The resource is a prerequisite for the cluster to function, such as a foundational add-on needed before workloads are deployed.
2. The resource has a lifecycle tightly coupled to the cluster and changes infrequently, such as certain platform Namespaces, cluster-level policies, or integration configurations.
3. The platform team is responsible end-to-end and has designated Terraform as the sole declarative source for those resources.
4. The cluster creation and platform component installation workflow has a clear ordering that handles dependencies and access permissions.

For example, a Helm chart for a shared monitoring component can be installed by Terraform if the platform team manages both the chart version and its configuration. In that case, GitOps or another pipeline must not simultaneously manage the same release.

Conversely, business applications often release multiple times a day and have their own rollback workflows. Putting all application Deployments and Helm releases into the same Terraform state as networking and the cluster increases the blast radius of every apply. A simple image change could force operators to run a workflow that holds broader infrastructure modification permissions than necessary.

If you still choose Terraform to manage workloads, clearly scope modules, state, access permissions, and review workflows. Do not allow Terraform and GitOps to write to the same object or manage the same Helm release concurrently.

## Avoiding Conflicts Between Tools

Kubernetes allows multiple clients to send updates to the API server. Therefore, merely naming tools in documentation is not enough; ownership must be defined at the resource and field levels.

Some practical principles:

- **One owner per object:** define which tool is responsible for creating, updating, and deleting each Deployment, Helm release, Namespace, or add-on.
- **One declarative source per managed field:** avoid having Terraform set `spec.replicas` while another controller continuously writes that field. If using a Horizontal Pod Autoscaler, design the configuration so the scaling controller and deployment tool do not contend for replica ownership.
- **Separate state by lifecycle and permissions:** cluster infrastructure state should have scope and access permissions appropriate for network, node, and IAM changes; applications should have a release workflow with narrower permissions.
- **Define add-on boundaries:** list add-ons installed by Terraform, add-ons managed by the cloud provider, and add-ons managed by GitOps. Do not place a single chart under two installation mechanisms.
- **Manage secrets properly:** do not commit kubeconfigs, tokens, or passwords. Minimize sensitive data in state, protect the backend, encrypt at rest, and control who can read state.
- **Establish a handoff process:** Terraform only marks the cluster and platform dependencies ready after verification succeeds; application pipelines only deploy when endpoints, permissions, and required add-ons are operational.
- **Handle drift intentionally:** distinguish out-of-band changes from valid automated changes such as replicas adjusted by HPA. Do not apply a plan just to erase every difference before understanding the root cause.

When ownership needs to be transferred, execute it as a planned change: identify the new tool, stop reconciliation from the old tool, import or hand off state through the appropriate mechanism, and verify the new tool adopts the object correctly. Do not delete a running object merely to clean up state without assessing the impact.

## Coordinated Workflow from Cluster Creation to Release

A sample workflow can include the following steps:

1. **Prepare infrastructure changes.** The platform team updates Terraform, formats and validates the configuration, checks providers/modules, and runs `terraform plan` to inspect resources to be created, modified, or destroyed.
2. **Review the plan.** Authorized reviewers inspect the impact, especially changes replacing the cluster, node pools, networking, IAM, and storage. Only apply an approved plan.
3. **Create or update the cluster.** Run `terraform apply` through a controlled workflow. Then verify the cluster is reachable, nodes are ready, and required platform integrations are functioning.
4. **Provide connection details.** Export or distribute the endpoint and secure authentication mechanism to pipelines/GitOps. Avoid sharing access credentials more broadly than necessary.
5. **Release the application.** The pipeline tests and pushes the image; Helm or the GitOps controller updates workloads according to reviewed configuration. Monitor the rollout and verify health/readiness.
6. **Monitor and roll back.** If a rollout fails, the application team rolls back the application version using the release tool's mechanism. If the root cause lies in infrastructure, the platform team addresses it via the corresponding Terraform workflow.

Both workflows can be automated within a single CI/CD system, but they should have permissions, approvals, and change histories commensurate with the impact level of each resource type.

## Scenario Example

A team deploys the `catalog-api` service onto a Kubernetes cluster. The cluster runs on cloud infrastructure with three worker nodes, a shared ingress controller, and a GitOps controller.

| Change | Appropriate Tool | Reason |
|---|---|---|
| Scale node pool from three to five nodes | Terraform | Changes infrastructure capacity and node lifecycle |
| Create a new subnet for nodes | Terraform | Belongs to foundational networking |
| Upgrade the shared ingress controller version | The tool currently owning the add-on, e.g., Terraform or GitOps | Must follow the single designated owner |
| Release a new `catalog-api` image version | Application pipeline and Helm/GitOps | It is an application version change |
| Increase replica count based on traffic | HPA | This is a runtime adjustment handled by the autoscaler |
| Create a managed database outside the cluster | Terraform or data infrastructure workflow | It is an infrastructure service with a lifecycle independent of application releases |

Suppose Terraform manages the `catalog-api` Deployment with two replicas, while HPA adjusts the replica count based on CPU. If the Terraform configuration continuously asserts a replica value of two, an apply may conflict with HPA. The design must agree that HPA is responsible for the replica count at runtime and the deployment configuration does not reclaim this field. The exact representation depends on the provider and resource version; planning behavior must be tested before applying.

This scenario shows that boundaries do not lie solely in tool names. They also lie in which tool is permitted to control a specific field throughout the resource's lifecycle.

## Pre-Change Checks

Before adding a Kubernetes resource to Terraform or moving it to Helm/GitOps, answer:

1. Does the resource belong to the shared platform or to a specific application?
2. Who is responsible for creating, updating, rolling back, and deleting the resource?
3. Which tool currently manages the object, and which fields does it write?
4. Is there an HPA, operator, or another controller that also adjusts this state?
5. Does the resource need to change independently of the cluster or application releases?
6. Are state, access permissions, secrets, and recovery procedures aligned with the blast radius?
7. Can the change be verified through a plan, review, rollout status, and post-deployment checks?

If you cannot answer who owns the object, you should not bring that object under a new management tool yet. Agree on the owner and handoff procedure before changing configuration.

## Common Misconceptions

**"Terraform has a Kubernetes provider, so every manifest should live in Terraform."** A provider only supplies management capability. Whether to use it depends on change cadence, permissions, state, and resource ownership.

**"Helm replaces Terraform."** Helm manages chart releases inside Kubernetes; it does not replace provisioning networks, clusters, node pools, or cloud-provider-layer permissions.

**"GitOps automatically resolves every conflict."** GitOps reconciles state against Git, but conflicts still happen if Terraform or another controller modifies the same object. Clear ownership boundaries are still required.

**"Simply separating two Git repositories is enough."** Two separate repositories help with permissions and reviews, but they do not prevent two systems from writing to the same resource. Ownership inside the cluster must also be controlled.

**"Terraform plan always reflects every runtime change."** A plan reflects how Terraform sees resources through the provider and state. Controllers, autoscalers, and out-of-band changes can create differences; understand drift before applying.

## Conclusion

Terraform is usually the right tool for creating and maintaining Kubernetes infrastructure along with long-lived platform components. Helm, kubectl, CI/CD pipelines, and GitOps are generally better suited for the application release lifecycle. Terraform can still manage certain in-cluster resources, provided that scope is clearly defined and each object has only a single controlling owner.

When designing workflows, start from the resource's lifecycle and ownership, and only then choose the tool. This approach enables the platform team to modify the cluster in a controlled manner, allows application teams to release independently, and lets both coordinate without overwriting each other's state.
