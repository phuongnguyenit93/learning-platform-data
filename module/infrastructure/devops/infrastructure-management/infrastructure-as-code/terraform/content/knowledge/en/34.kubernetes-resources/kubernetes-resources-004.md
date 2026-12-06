# Separating Cluster Lifecycle from Dependent In-Cluster Resources

**Chapter: Kubernetes and Services**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph. When using Terraform to manage Kubernetes, there are two groups of resources with related but distinct lifecycles: the infrastructure that forms the Kubernetes cluster and the objects that exist solely inside that cluster's Kubernetes API.

The first group includes the control plane, node groups, networking, IAM or identity integrations, and foundational components needed for the cluster to operate. The second group includes namespaces, service accounts, RBAC, deployments, services, ingresses, Helm releases, custom resources, and other application objects. The second group requires the cluster and Kubernetes API to be ready before Terraform can create or read them.

If the two groups are combined into a workflow that disregards when the provider can connect, Terraform may fail to generate a plan, fail to initialize the provider, or fail to delete in-cluster objects once the cluster has already been destroyed. This lesson explains how to separate configuration, state, and pipeline boundaries so the cluster is created before dependent resources, and in-cluster resources are cleaned up before destroying the cluster.

## 1. Two Layers of Resources with Different Lifecycles

A Kubernetes platform typically consists of two layers:

| Layer | Examples | Prerequisites to Operate |
|---|---|---|
| Infrastructure and cluster lifecycle | VPC, subnets, security groups, Kubernetes control plane, node groups, cluster identity | Cloud API, networking, and infrastructure admin permissions |
| In-cluster resources | Namespaces, RBAC, Deployments, Services, Ingresses, ConfigMaps, Secrets, Helm releases, custom resources | Kubernetes API of a running and reachable cluster |

With Amazon EKS, the first group may include the EKS cluster, managed node groups, IAM roles, VPC, and service-managed EKS add-ons. The second group may include namespaces, service accounts, role bindings, deployments, services, and Helm releases installed through the Kubernetes or Helm providers.

With GKE or AKS, the division is similar: Terraform creates the cluster and cloud infrastructure; another configuration then connects to the Kubernetes API to manage objects inside the cluster.

Not every add-on belongs to the same layer. An add-on managed by the cloud provider as a cluster add-on can belong to the cluster lifecycle; a chart installed via Helm or a Kubernetes Deployment can belong to the in-cluster resource lifecycle. Determine who owns each object and which tool is responsible for updating it.

## 2. Why Do In-Cluster Resources Depend on the Cluster?

The Terraform Kubernetes provider needs connection and authentication details to call the Kubernetes API. That information typically includes:

- API server endpoint.
- Certificate authority data or trust configuration.
- Credentials or authentication mechanism such as cloud identity/exec plugin.
- Network routes, DNS, and firewalls allowing the runner to reach the API.
- RBAC permissions appropriate for the types of objects to be managed.

This information is usually available only after the cluster is created. For example, the endpoint and certificate authority of a new EKS cluster are outputs of the cluster creation operation.

A Kubernetes resource such as a namespace or deployment cannot be created if the API server does not exist yet or the runner cannot connect. Therefore, the dependency is not just a relationship between two resources in HCL; it is also a condition on when the provider is configured and the execution environment.

## 3. Distinguishing the Dependency Graph from Multi-Stage Deployment Order

Within a single Terraform root configuration, resource attribute references create dependency edges. Terraform can use the graph to create resources in order and destroy resources in reverse order.

For example, a volume attachment references a volume ID and an instance ID, so Terraform knows both objects must exist before the attachment. However, the Kubernetes provider is a component that must be configured to talk to an API server. If the API server endpoint is created during the same apply, the provider may not have a known configuration at the moment Terraform needs to initialize the provider.

This is a critical distinction:

- The dependency graph orders resource operations that Terraform can already plan.
- Provider configuration needs sufficient information to initialize the provider and communicate with the API.
- Multi-stage pipelines guarantee a foundational system is created and ready before dependent configurations begin.

Adding a dependency to a resource does not magically make the Kubernetes API appear sooner, nor does it turn an unknown endpoint into a known value during planning.

## 4. Limitations When Creating the Cluster and Kubernetes Resources in One Apply

A configuration might declare a module creating an EKS cluster and a Kubernetes provider using the endpoint from that module. However, if the endpoint, certificate, or token only becomes available after the cluster is created, the provider may fail to initialize when needed.

Common symptoms include:

- The provider reports a missing host or connection configuration.
- Terraform cannot determine values needed to initialize the provider.
- Data sources used to retrieve cluster information are deferred until apply, while the provider needs that data earlier.
- The first plan fails even though the cluster module has proper dependencies.
- A subsequent apply succeeds because the cluster already exists from before.

Do not rely on re-running apply as an architectural solution. Configurations need a clear boundary between the cluster creation stage and the in-cluster resource management stage.

## 5. Two-Stage Architecture

An easy-to-operate organization splits into two root configurations or two pipeline stages:

1. **Cluster foundation:** creates networking, identity, control plane, node groups, and foundational components.
2. **In-cluster resources:** after the cluster is ready, reads cluster info, configures the Kubernetes/Helm providers, and creates namespaces, RBAC, workloads, and add-ons belonging to this layer.

~~~text
Repository
├── cluster/
│   ├── versions.tf
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
└── in-cluster/
    ├── versions.tf
    ├── providers.tf
    ├── namespaces.tf
    ├── workloads.tf
    └── variables.tf

Pipeline
  1. plan/apply cluster/
  2. verify cluster is ACTIVE and API is reachable
  3. plan/apply in-cluster/
~~~

The two root configurations have separate states. The second stage only begins once the first stage completes and readiness conditions are verified.

Splitting into two stages does not require two repositories. You can use a single repository with two root directories, two pipeline jobs, or two workspaces with clearly orchestrated dependencies.

## 6. Distinguishing Module Boundaries from State Boundaries

Modules are a way to organize and reuse configuration. Child modules called from the same root module still belong to the same Terraform state.

Example:

~~~hcl
module "cluster" {
  source = "./modules/cluster"
}

module "in_cluster" {
  source = "./modules/in-cluster"
}
~~~

Both modules above are still managed within the same root configuration and state. Splitting directories or creating child modules does not automatically create an independent deployment stage.

If you want to separate state, you need independent root configurations/backends/workspaces. In that setup:

- Cluster state owns cloud resources and the cluster lifecycle.
- In-cluster state owns Kubernetes/Helm objects.
- The pipeline passes cluster details from the first stage to the second stage.
- The pipeline must also orchestrate destroy order in reverse.

State boundaries should reflect actual ownership, access permissions, and lifecycles. Do not split state solely to increase the number of workspaces; each additional state introduces data passing, locking, backup, and coordination processes.

## 7. Defining the Contract Between the Two Stages

The cluster stage needs to publish enough information for the in-cluster stage to connect, without exporting long-lived credentials.

A contract may include:

| Value | Purpose |
|---|---|
| Cluster name | Cluster identifier |
| Cloud region/project/resource group | Identifies the cloud scope |
| API endpoint | Kubernetes API address |
| CA certificate data | Verifies the API server |
| Cluster identifier/ARN | Links to the cloud resource and auditing |
| Identity role or access method | How the runner authenticates |

Endpoint and CA data are not credentials replacing IAM/RBAC. Do not expose short-lived tokens or private keys in outputs solely for a downstream stage to consume.

You can pass the cluster name and region via pipeline variables and then use cloud data sources in the in-cluster stage to read the endpoint/CA. This reduces the need to share the entire Terraform state with consumers.

## 8. Limitations of Using Remote State to Pass Information

The `terraform_remote_state` data source can read outputs from another state. However, anyone with permission to read remote state can potentially access the entire state snapshot depending on the backend and access mechanism, not just the single output referenced in HCL.

If only the cluster name, region, or an endpoint is needed, consider:

- Passing non-sensitive values via pipeline artifacts/variables.
- Reading resources via cloud provider data sources.
- Using a registry/config store with narrowly scoped access permissions.
- Using remote state only when consumers genuinely need contract outputs and state read permissions are acceptable.

Do not store long-lived Kubernetes tokens in Terraform outputs or remote state. Credentials should be generated based on workload/runner identity with an appropriate expiration.

## 9. Example: Cluster Stage Publishing Cluster Information

The example below illustrates a root configuration creating an EKS cluster through a module. The module source is illustrative; in real projects, choose a module and version approved by your organization.

~~~hcl
module "cluster" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.0"

  cluster_name    = var.cluster_name
  cluster_version = var.kubernetes_version
  vpc_id          = var.vpc_id
  subnet_ids      = var.private_subnet_ids

  eks_managed_node_groups = {
    application = {
      instance_types = ["m6i.large"]
      min_size       = 2
      max_size       = 4
      desired_size   = 2
    }
  }
}

output "cluster_name" {
  description = "Name of the Kubernetes cluster"
  value       = module.cluster.cluster_name
}

output "cluster_arn" {
  description = "Cloud identifier of the cluster"
  value       = module.cluster.cluster_arn
}
~~~

Inputs such as VPC ID and subnet IDs are assumed to already exist from the network foundation. A specific EKS module may require additional IAM, access entries, encryption, logging, endpoint access, and other settings. Configure according to the pinned module version and organizational security standards.

The cluster stage does not need to create application Deployments or Helm releases. It focuses on the foundation so the Kubernetes API can operate.

## 10. Configuring Providers in the In-Cluster Stage

After the cluster exists, the second root configuration can read cluster information using data sources. Example with EKS:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

data "aws_eks_cluster" "target" {
  name = var.cluster_name
}

data "aws_eks_cluster_auth" "target" {
  name = var.cluster_name
}

provider "kubernetes" {
  host = data.aws_eks_cluster.target.endpoint
  cluster_ca_certificate = base64decode(
    data.aws_eks_cluster.target.certificate_authority[0].data
  )
  token = data.aws_eks_cluster_auth.target.token
}

provider "helm" {
  kubernetes {
    host = data.aws_eks_cluster.target.endpoint
    cluster_ca_certificate = base64decode(
      data.aws_eks_cluster.target.certificate_authority[0].data
    )
    token = data.aws_eks_cluster_auth.target.token
  }
}
~~~

This example assumes the cluster already exists before this stage runs, the AWS provider has permission to read cluster details, and the runner has a network route to the Kubernetes API. The token is retrieved via AWS EKS authentication; in real environments, consider short-lived credentials, exec authentication, and how your provider version supports them.

Do not use this example to create the cluster and configure a Kubernetes provider depending on the new endpoint within the same initial apply. The purpose of a separate stage is so the endpoint and connection details already exist before the Kubernetes provider is initialized.

## 11. Creating Namespaces and Workloads in the Dependent Stage

Once the provider can connect, Kubernetes objects can be managed:

~~~hcl
resource "kubernetes_namespace_v1" "application" {
  metadata {
    name = var.namespace

    labels = {
      environment = var.environment
      managed-by  = "terraform"
    }
  }
}

resource "kubernetes_deployment_v1" "application" {
  metadata {
    name      = "application"
    namespace = kubernetes_namespace_v1.application.metadata[0].name
  }

  spec {
    replicas = var.replicas

    selector {
      match_labels = {
        app = "application"
      }
    }

    template {
      metadata {
        labels = {
          app = "application"
        }
      }

      spec {
        container {
          name  = "application"
          image = var.container_image

          port {
            container_port = 8080
          }
        }
      }
    }
  }
}
~~~

The Deployment references the namespace resource, giving Terraform an explicit dependency edge. Terraform creates the namespace before the workload and destroys the workload before the namespace when both belong to the same state.

The example is simplified to illustrate the relationship; real configurations need resource requests/limits, probes, security contexts, image pull policies, rollout strategies, and network/security requirements.

## 12. Managing Helm Releases and Namespaces

The Helm provider also needs the Kubernetes API ready. You can manage the namespace separately and then install the chart into that namespace:

~~~hcl
resource "helm_release" "application" {
  name       = "application"
  repository = var.chart_repository
  chart      = var.chart_name
  version    = var.chart_version
  namespace  = kubernetes_namespace_v1.application.metadata[0].name

  create_namespace = false
  wait             = true
  timeout          = 600

  values = var.chart_values
}
~~~

The Helm release references the namespace, so Terraform knows the creation/destruction order. Only one tool should own a release or a Kubernetes object. Do not manage the same Deployment with Helm, the Kubernetes provider, and a GitOps controller at the same time without clear ownership boundaries.

If Argo CD or Flux owns workloads after bootstrapping, Terraform should manage the required foundational layer and hand over application management to GitOps. Avoid letting Terraform and GitOps continuously overwrite each other's configuration.

## 13. Separating Cluster-Scoped and Namespaced Resources

Kubernetes has two object scopes:

- **Cluster-scoped:** not inside a namespace, such as ClusterRole, ClusterRoleBinding, CustomResourceDefinition, and certain policy/network objects.
- **Namespaced:** belonging to a namespace, such as Deployment, Service, ConfigMap, Secret, Role, and RoleBinding.

Cluster-scoped resources can impact multiple workloads or multiple namespaces. Separate owners and administrative permissions should be defined, especially for RBAC and CRDs.

A structure can be organized as:

~~~text
in-cluster/
├── cluster-scoped/
│   ├── crds.tf
│   ├── cluster-rbac.tf
│   └── admission-policy.tf
├── namespaces/
│   └── namespaces.tf
└── applications/
    ├── services.tf
    └── helm-releases.tf
~~~

This is a file layout within a single root configuration; it does not automatically create separate states. If CRDs or cluster-scoped resources have independent lifecycles and owners, consider separate root configurations/states after evaluating coordination overhead.

## 14. CRDs and Custom Resources Need Separate Ordering

A CustomResourceDefinition (CRD) extends the Kubernetes API with a new resource type. A custom resource can only be created once the API server has registered and is serving the schema for the corresponding CRD.

For example:

1. Install an operator's CRDs.
2. Wait for the API server to register the CRDs and the discovery endpoint to be ready.
3. Install the operator controller.
4. Create custom resources managed by the controller.

Simply having a dependency edge between two Terraform resources may not suffice if the provider needs the CRD schema during planning. With certain providers/resources like `kubernetes_manifest`, schema discovery may occur before apply. In that case, creating the CRD and custom resource in the same plan can fail even with references or `depends_on`.

A more reliable solution is splitting into stages:

- Stage A: install CRDs and required API components.
- Stage B: verify CRDs are registered and API discovery works.
- Stage C: create custom resources.

If an operator or chart installs CRDs itself, check the behavior of the chart version and provider. Do not assume that finishing CRD installation means custom resources can be planned immediately.

## 15. Why `depends_on` Does Not Solve Every Problem

`depends_on` adds an ordering relationship in the dependency graph. It is useful when there is a behavioral dependency that Terraform cannot infer from attribute references.

However, `depends_on` does not:

- Create the cluster before the provider needs to initialize.
- Turn an unknown endpoint into a known value during planning.
- Automatically grant RBAC or cloud IAM permissions.
- Automatically ensure the API server is ready to accept every resource type.
- Wait for CRD discovery or controller readiness if the provider lacks corresponding wait logic.
- Establish ordering across two independent root configurations/states.

With two separate states, ordering must be orchestrated by a pipeline or orchestration system external to Terraform. A `depends_on` in an in-cluster state cannot reference a resource in another cluster state as an internal resource graph edge.

## 16. Orchestrating Apply Order in CI/CD

The pipeline should clearly express stage relationships:

~~~mermaid
flowchart TD
    A[Checkout and resolve versions] --> B[Cluster plan]
    B --> C[Review and approve cluster plan]
    C --> D[Apply cluster]
    D --> E[Verify cluster ACTIVE]
    E --> F[Verify endpoint, auth, and network]
    F --> G[In-cluster plan]
    G --> H[Review policy and workload diff]
    H --> I[Approve in-cluster apply]
    I --> J[Apply namespaces, RBAC, Helm, and workloads]
    J --> K[Smoke tests and rollout observation]
~~~

Do not rely solely on the cluster resource having been created in state. Check readiness at the service layer: control plane operational, node capacity ready, API endpoint reachable, and runner holding necessary permissions.

The pipeline should also serialize runs per state. Two runs writing to the same state need to be queued or locked appropriately to avoid conflicts.

## 17. Destroy Order Must Reverse Provision Order

If in-cluster resources depend on the cluster, they must be cleaned up while the Kubernetes API is still operational.

Decommission order:

1. Stop or migrate workloads according to plan.
2. Destroy Terraform-managed Helm releases and applications.
3. Delete namespaced resources.
4. Delete custom resources before deleting CRDs/operators if required by dependencies.
5. Delete cluster-scoped resources and add-ons managed by the in-cluster state.
6. Verify the in-cluster state is clean and no resources that need to be retained remain.
7. Destroy node groups and the cluster.
8. Destroy networking/identity only when no consumers remain.

~~~mermaid
flowchart TD
    A[Freeze application changes] --> B[Destroy workloads and Helm releases]
    B --> C[Destroy custom resources]
    C --> D[Destroy CRD/operator per dependency]
    D --> E[Destroy RBAC and namespaces]
    E --> F[Verify in-cluster state clean]
    F --> G[Destroy node groups]
    G --> H[Destroy control plane]
    H --> I[Retire networking and identity when safe]
~~~

Do not destroy the cluster state first and then try running `terraform destroy` on the in-cluster state. Once the API server is gone, the Kubernetes provider cannot connect to delete resources, leading to orphaned objects in state or destroy failures.

If data in PersistentVolumes or external services must be retained, have a backup/transfer plan before deleting workloads and PVCs.

## 18. PersistentVolumes and Data Must Not Be Deleted Accidentally

Kubernetes storage involves PersistentVolume (PV), PersistentVolumeClaim (PVC), and StorageClass objects. Data lifecycles can differ from Deployment or cluster lifecycles.

Points to examine:

- Does the PVC belong to the workload about to be deleted?
- Is the PV reclaim policy `Retain` or `Delete`?
- Is the storage backend EBS, cloud disk, file storage, or another service?
- Have snapshots/backups been created and verified?
- When deleting a namespace, will the PVC be deleted with it?
- When deleting a PVC, will the PV or backing disk be deleted?

A `Delete` reclaim policy can result in deleting backing storage after the claim is released. `Retain` keeps the volume for manual handling, but requires a dedicated ownership and cleanup process.

`terraform destroy` should not be used as a generic application cleanup command when a namespace holds data that must be retained. Separate state or resource ownership for critical storage and check reclaim policies before decommissioning.

## 19. Managing Secrets and Sensitive Data

Kubernetes Secrets can be created using the Kubernetes provider, but secret values can appear in Terraform state or plans. Marking something `sensitive` primarily controls display; it does not make data disappear from state.

Principles:

- Do not place passwords/tokens directly in HCL or repositories.
- Prefer an external secret manager and workload identity when appropriate.
- Restrict read access to the in-cluster state.
- Protect plan artifacts and CI logs.
- Avoid outputting secrets to another cluster state.
- Rotate credentials and define an owner.

If using External Secrets Operator or CSI Secret Store, Terraform can manage integration configuration and access permissions while secret material is fetched from the secret manager using runtime identity. Clearly delineate which policies/configurations Terraform manages and which service owns secret values.

## 20. Provider Authentication and Access Permissions

A provider can be configured with tokens, client certificates, cloud identities, or exec plugins depending on the platform. In CI environments, use short-lived identities and least privilege.

With EKS, a runner can authenticate using an IAM identity granted access to the Kubernetes cluster. Kubernetes RBAC or access entries then determine permitted operations. Cloud IAM permission to describe a cluster does not automatically mean holding all permissions in the Kubernetes API.

With GKE and AKS, likewise distinguish cloud resource permissions from Kubernetes API permissions. A runner permitted to read cluster metadata may still lack permissions to create namespaces, deployments, or CRDs.

Do not grant `cluster-admin` to every pipeline just to avoid authorization errors. Identify the exact API groups, verbs, and resources the in-cluster stage actually needs.

## 21. Runners Must Be Able to Reach the Kubernetes API

A cluster may be in an `ACTIVE` state while its endpoint is exposed only inside a private network. A remote runner outside that network will not be able to connect.

Before running the in-cluster stage, verify:

- DNS resolves the endpoint correctly.
- Routes and firewalls allow the connection.
- Security groups/network policies do not block the runner.
- Proxies and certificate trust are configured.
- The agent or self-hosted runner resides in the appropriate network.
- Credentials remain valid for the full duration of the run.
- The Kubernetes API server is ready and not overloaded.

If using HCP Terraform or Terraform Enterprise, agent-based execution can help run inside private networks. An agent only provides the execution environment; it does not automatically create routes, IAM permissions, or RBAC.

## 22. Managing Add-Ons and Ownership

A cluster typically has add-ons such as CoreDNS, kube-proxy, CNI, metrics server, ingress controller, cert-manager, or external secrets operator.

Before managing an add-on, determine:

- Is the add-on managed by the cloud provider or installed by the platform team?
- Is it created via an EKS/GKE/AKS managed add-on resource?
- Is it installed via Helm?
- Is it owned by a GitOps controller?
- Who is responsible for version upgrades and rollbacks?

Do not let two tools own the same add-on. For example, if the cloud provider manages the CoreDNS version, do not simultaneously have another Helm release modify the same object without a clear handoff procedure.

A common pattern is that the Terraform cluster stage manages foundational managed add-ons; the in-cluster stage manages charts or objects owned by the platform team; GitOps manages applications after cluster bootstrapping completes.

## 23. Version Compatibility and Provider Lock File

The Kubernetes API changes with cluster versions. Providers and charts also have their own versions/schemas.

Pin:

- Terraform CLI version.
- AWS/Azure/Google provider versions.
- Kubernetes provider version.
- Helm provider version.
- Module source versions.
- Chart versions and image versions.

Commit `.terraform.lock.hcl` so provider selection is repeatable. The lock file does not pin Terraform module sources or Helm chart versions in place of explicit configuration; manage each dependency via its own mechanism.

When upgrading a Kubernetes minor version, check deprecated/removed APIs, CRD schemas, admission controllers, and chart compatibility before applying.

## 24. Avoiding Ownership Conflicts with kubectl and GitOps

If Terraform, manual `kubectl`, and a GitOps controller all modify the same object, desired state can be continuously overwritten.

Examples:

- Terraform sets replicas to 3.
- HPA scales replicas to 6.
- Terraform plan wants to set replicas back to 3.

Or:

- Terraform creates a Deployment.
- Argo CD also manages the same Deployment from Git.
- Each system continuously reconciles over the other's values.

Define a single owner for each field/object. If HPA owns `replicas`, Terraform may need appropriate `lifecycle` `ignore_changes` configuration for that attribute, but only use it when ownership is explicitly designed and the team understands the drift impact.

`ignore_changes` is not a universal fix to mask every conflict. It tells Terraform to ignore certain attribute changes during planning; document who owns the value and how actual state is verified.

## 25. When Can a Single State Be Used?

A single root configuration can manage both cluster and in-cluster resources in some scenarios:

- The cluster already exists before Terraform manages workloads.
- Provider configuration can be fully determined during planning.
- The runner has network access and permissions to the API.
- The provider can operate reliably across the lifecycle of the resources.
- The dependency graph clearly expresses creation and destruction ordering.

Even when using one state, evaluate cluster replacement. If the cluster is replaced or the endpoint changes, the Kubernetes provider may need to reconnect and internal resources may require migration.

For clusters created fresh in the same apply, or systems needing clear separation of permissions/ownership and lifecycles, two root configurations/states are generally easier to control.

## 26. Bootstrapping a New Cluster

A deployment workflow can proceed as follows:

1. Create networking and identity prerequisites.
2. Create the cluster control plane.
3. Create node groups or compute pools.
4. Configure managed add-ons needed for the cluster to function.
5. Wait for the cluster and node capacity to become ready.
6. Verify the API endpoint, certificates, and runner network.
7. Grant Kubernetes permissions to the in-cluster runner.
8. Initialize the in-cluster state and providers.
9. Create foundational namespaces, RBAC, and policies.
10. Install CRDs/operators in stages if needed.
11. Create Helm releases and workloads.
12. Run smoke tests, rollout verification, and observability checks.

Do not treat the cluster `ACTIVE` status as the sole readiness condition. Node groups may not be ready yet, CNI may not be operating yet, or the runner may lack RBAC.

## 27. Upgrading or Replacing a Cluster

Cluster replacement can occur when changing architecture, versions, or networking. For stateful workloads, a data migration and cutover plan is needed.

A blue/green deployment approach:

1. Create the new cluster and add-ons.
2. Verify versions, networking, identity, and policies.
3. Deploy workloads onto the new cluster.
4. Sync data or connect shared services.
5. Verify health, traffic, and observability.
6. Shift traffic according to the approved strategy.
7. Monitor stability and keep the old cluster during the rollback window.
8. Clean up old workloads.
9. Destroy the old cluster after confirming no consumers remain.

Do not delete the old cluster immediately after the new cluster finishes creating. Verify that workloads, data, DNS, ingress, secrets, and dependent connections have been migrated.

## 28. Troubleshooting When the Two Stages Are Out of Sync

| Symptom | Common Cause | Resolution |
|---|---|---|
| Kubernetes provider has no host | Cluster does not exist yet or endpoint is unknown | Run the cluster stage first; pass valid cluster name/endpoint |
| Provider cannot connect | Private endpoint, DNS, routes, or firewall | Check runner/agent network |
| Unauthorized | Cloud identity or token invalid | Verify identity and credentials |
| Forbidden | Missing Kubernetes RBAC/access entry | Grant least-privilege permissions for the exact API resources |
| Namespace not found | Workload stage ran before namespace | Declare reference or sequence stages properly |
| CRD schema unavailable | CRD not registered at plan time | Split CRD and custom resource into stages |
| In-cluster destroy fails | Cluster already destroyed or API unreachable | Restore cluster access if possible, then clean up state/resources in a controlled manner |
| Orphaned object | State deleted or resource left outside Terraform | Import/reconcile per ownership and state backup |
| Terraform and GitOps continuously overwrite | Multiple tools own the same object/field | Pick one owner and define field ownership |
| PVC/PV data loss | Improper reclaim policy or namespace cleanup | Check retention, snapshots, and storage ownership before destroy |

Do not resolve errors by immediately deleting state. State removal does not delete real resources and can cause Terraform to lose management of objects. Before using `import`, `state rm`, or `force-unlock`, clearly determine remote state and ownership.

## 29. Controlling State and Permissions by Lifecycle

Separating cluster state and in-cluster state helps scope permissions by responsibility:

- Cloud/platform team holds permissions to manage networking and cluster foundation.
- Kubernetes platform team holds permissions to manage cluster-scoped resources.
- Application team holds permissions to manage assigned namespaces/workloads.
- CI identity only holds permissions to read state and execute runs within the needed scope.

In-cluster state may contain Secret configurations or sensitive data. Cluster state may contain endpoints, certificate data, network metadata, and identity information. Both require encryption, access control, locking, backups, and auditing.

Do not grant read access to every state just because one pipeline needs a cluster name. Use narrow output contracts or data sources whenever possible.

## 30. Lifecycle Boundary Design Checklist

- [ ] Classified cluster foundation, managed add-ons, and in-cluster resources.
- [ ] Identified an owner for every resource/object.
- [ ] Chosen one or multiple root configurations/states based on lifecycle and trust boundaries.
- [ ] Kubernetes/Helm providers are initialized only once endpoints and credentials are ready.
- [ ] Cluster stage publishes a contract sufficient for dependent stages.
- [ ] Long-lived tokens/secrets are not shared via outputs or artifacts.
- [ ] Runners have DNS, routes, certificate trust, and network access to the API.
- [ ] Cloud IAM and Kubernetes RBAC are distinguished and granted per least privilege.
- [ ] Namespaces, RBAC, and workloads have clear dependencies.
- [ ] CRDs are installed and verified before custom resources when providers require schemas.
- [ ] Terraform and GitOps do not co-own an object/field outside handoff workflows.
- [ ] PersistentVolumes/PVCs have clear reclaim policies, backups, and owners.
- [ ] Provider, module, chart, and CLI versions are pinned.
- [ ] CI/CD orchestrates applies in order: cluster first, in-cluster after.
- [ ] Destroy is executed in reverse order while the API remains operational.
- [ ] State is protected with encryption, locking, backups, and auditing.

## 31. Pre-Cluster-Destroy Checklist

- [ ] Traffic has been stopped or shifted as planned.
- [ ] In-cluster state has been planned and destroyed while the API is still reachable.
- [ ] Helm releases, workloads, and custom resources have been handled.
- [ ] CRDs/operators are deleted in proper dependency order.
- [ ] Namespace cleanup will not destroy PVCs/PVs or data that must be kept.
- [ ] Backups/snapshots and restore paths have been verified.
- [ ] No controller/GitOps pipeline is recreating objects during destroy.
- [ ] No workloads or consumers still depend on the cluster.
- [ ] Cluster state plan destroys only the intended resources.
- [ ] Node groups, control plane, networking, and identity are deleted only when no consumers remain.

## 32. Conclusion

A Kubernetes cluster and the resources inside it are dependent on one another, yet they should not necessarily share a single deployment lifecycle. Terraform can manage cloud infrastructure in one root configuration/state and manage Kubernetes/Helm resources in another root configuration/state. This separation allows providers to be configured after the cluster exists while also isolating permissions and ownership between platform and workloads.

When deploying, create the cluster first, verify API readiness, networking, and RBAC, and only then run the in-cluster stage. When decommissioning, clean up workloads, custom resources, CRDs, namespaces, and dependent objects before destroying node groups and the control plane. The pipeline must orchestrate ordering across states because a single state's dependency graph cannot order resources belonging to a different state.

Separating state does not automatically protect data or resolve every dependency. You must separately manage PersistentVolumes, Secrets, provider authentication, CRD discovery, GitOps ownership, and state access. When each layer has clear owners, contracts, and provision/destroy workflows, Terraform can manage Kubernetes lifecycles safely and predictably.
