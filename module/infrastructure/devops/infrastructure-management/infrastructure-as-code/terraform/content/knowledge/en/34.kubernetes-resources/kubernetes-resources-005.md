# Recognizing Challenges When a Provider Must Connect to Infrastructure Not Yet Created

## Objectives

Terraform can create a Kubernetes cluster with a cloud provider and then use the Kubernetes or Helm provider to install namespaces, workloads, charts, and policies. Challenges arise when the cluster does not yet exist, yet the Kubernetes provider already needs the API endpoint, CA certificate, and authentication details to initialize its connection. Terraform must build a plan before applying, whereas those connection details are only produced after the cloud resources finish creating. This is a timing and dependency conflict, not merely a missing line of configuration.

If you attempt to create the cluster and Kubernetes resources in a single apply, the provider may not be fully configured when Terraform needs to read schemas, refresh resources, or plan. Adding a dependency onto a workload does not make the provider's endpoint ready before the cluster is created. A reliable deployment pattern typically splits the process into two stages: create the control plane and obtain connection details first; then configure the provider to manage resources inside the cluster.

This lesson belongs to the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph; it also covers protecting state, using backends and locking, detecting drift, testing changes, and integrating CI/CD for controlled infrastructure deployment. Within the **Kubernetes and Services** chapter, this lesson focuses on identifying challenges when a provider must connect to uncreated infrastructure, designing deployment boundaries, and organizing pipelines so clusters and workloads are managed in the right order.

After completing this lesson, you will be able to:

- Explain why the Kubernetes/Helm provider requires the cluster API to be ready before performing many operations.
- Distinguish resource dependencies from provider configuration timing.
- Recognize errors when the endpoint, CA, or credentials are still unknown or nonexistent during planning.
- Explain why adding `depends_on` to a Kubernetes resource generally does not solve provider bootstrapping.
- Design a two-stage workflow: provision the cluster, then deploy Kubernetes resources.
- Pass the endpoint, CA, and cluster identity between the two stages through controlled outputs.
- Configure authentication using cloud identity or an exec credential plugin.
- Handle private endpoints, network reachability, RBAC, and cluster readiness.
- Identify additional schema discovery issues when CRDs are not yet installed.
- Design safe destroy ordering, state boundaries, and CI/CD orchestration.

## The Problem Starts When the Provider Needs to Connect

A Terraform provider is a plugin that communicates with a target API or system. AWS/Azure/Google providers can create cloud infrastructure; the Kubernetes provider communicates with the Kubernetes API server; the Helm provider uses a Kubernetes connection to install and manage Helm releases.

To configure the Kubernetes provider, several pieces of information are generally required:

- API server address, typically an HTTPS endpoint.
- CA certificate to verify the API server's certificate.
- Credentials or a mechanism to obtain credentials.
- Appropriate context/cluster identity.
- Network path from the machine running Terraform to the API endpoint.

Example provider configuration:

~~~hcl
provider "kubernetes" {
  host                   = var.cluster_endpoint
  cluster_ca_certificate = base64decode(var.cluster_ca_certificate)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", var.cluster_name]
  }
}
~~~

The provider needs the endpoint and CA before it can establish a client. An `exec` plugin retrieves a token when needed, but it does not create the cluster's endpoint or CA. If the cluster has not been created yet, these values do not exist or cannot be read yet. The `api_version` value in `exec` must match the `ExecCredential` version actually returned by the plugin; the example above uses `v1beta1` to illustrate the AWS CLI EKS token flow.

### Two Different Lifecycles

In a Terraform-managed Kubernetes system, there are at least two lifecycles:

1. **Cluster infrastructure:** VPC, subnets, security groups, control plane, node groups, identity, and endpoint.
2. **Cluster configuration:** namespaces, service accounts, RBAC, deployments, services, ingresses, Helm releases, CRDs, and custom resources.

The second lifecycle depends on the first. The cluster must exist, the endpoint must be reachable, authentication must work, and the API server must be ready before Terraform can manage Kubernetes resources.

~~~mermaid
flowchart TD
    A[Cloud network and identity] --> B[Kubernetes control plane]
    B --> C[Cluster endpoint and CA]
    C --> D[Provider authentication]
    D --> E[Kubernetes API reachable]
    E --> F[Namespaces, RBAC and CRDs]
    F --> G[Helm releases and workloads]
~~~

If everything is placed in one root module and one apply, Terraform must resolve the provider configuration while cluster infrastructure is still being created. When the endpoint/CA depends on an unapplied resource, the provider may not initialize at the right moment.

## Provider Configuration Differs from Resource Dependencies

Terraform builds a dependency graph for resources and data sources. A reference such as a subnet ID in an EC2 instance attribute creates a dependency so the subnet is created before the instance. However, a provider configuration is how Terraform knows how to communicate with the API used by that provider's resources.

Example:

~~~hcl
resource "aws_eks_cluster" "main" {
  name     = var.cluster_name
  role_arn = aws_iam_role.cluster.arn

  vpc_config {
    subnet_ids = var.private_subnet_ids
  }
}

provider "kubernetes" {
  host = aws_eks_cluster.main.endpoint
  cluster_ca_certificate = base64decode(
    aws_eks_cluster.main.certificate_authority[0].data
  )
  token = data.aws_eks_cluster_auth.main.token
}

data "aws_eks_cluster_auth" "main" {
  name = aws_eks_cluster.main.name
}

resource "kubernetes_namespace" "platform" {
  metadata {
    name = "platform"
  }
}
~~~

This snippet expresses a logical intent: create an EKS cluster and then use its endpoint and CA to connect. However, `endpoint` and CA are computed attributes available only after the cluster is created. Terraform needs to configure the provider to process Kubernetes resources during plan/refresh; the provider cannot use a nonexistent endpoint to connect to an API server.

### Why Doesn't `depends_on` Solve This?

You might think that declaring:

~~~hcl
resource "kubernetes_namespace" "platform" {
  depends_on = [aws_eks_cluster.main]

  metadata {
    name = "platform"
  }
}
~~~

would force Terraform to create the cluster before the namespace. This dependency only controls execution order between nodes in the graph. It does not turn provider configuration into a resource that can wait until after apply to initialize in a general way. The provider still must be configured so Terraform can read schemas, refresh, or plan resources belonging to that provider.

Similarly, module-level `depends_on` can add dependencies for resources inside a module, but it is not a reliable provider bootstrap mechanism. If a provider requires data generated only after applying a resource in the same run, separate the deployment boundaries.

### Common Symptoms

- The Kubernetes provider reports no cluster configuration or cannot determine the host.
- Plan attempts to refresh Kubernetes resources while the API endpoint does not yet exist.
- The provider fails parsing the CA certificate or sees an empty endpoint.
- The provider initializes, but the API server is not yet ready to accept requests.
- `terraform plan` works after the first apply, yet fails when creating a new cluster from a clean state.
- Destroy fails because the cluster is deleted before the Kubernetes provider deletes internal resources.

The exact error depends on the provider version, resource types, and how Terraform evaluates the graph at that time. Do not treat a configuration happening to work on one version as proof that a single apply is always safe.

## Two-Stage Design

A common deployment pattern splits the cluster and Kubernetes resources into two independent root modules, workspaces, or pipeline stages.

| Stage | Scope | Primary Providers | Outcomes |
|---|---|---|---|
| Stage 1: cluster | Networking, IAM, control plane, node groups | Cloud provider | Cluster endpoint, CA, cluster name/ID, and identity |
| Stage 2: workloads | Namespaces, RBAC, Helm, deployments, services | Kubernetes and Helm providers | Resources inside the cluster |

Stage 1 completes and saves state before Stage 2 is planned. Stage 2 retrieves connection values from published outputs or a service catalog, then initializes the providers.

~~~text
cluster/
  providers.tf
  network.tf
  iam.tf
  eks.tf
  outputs.tf

workloads/
  providers.tf
  namespaces.tf
  rbac.tf
  helm.tf
  applications.tf
~~~

Separating root modules ensures each plan only requires providers corresponding to infrastructure that is already ready. It also clarifies ownership: the cluster state manages the control plane and node infrastructure; the workloads state manages objects inside the Kubernetes API.

### Stage 1: Create the Cluster and Publish Outputs

Simplified AWS EKS example:

~~~hcl
resource "aws_eks_cluster" "main" {
  name     = var.cluster_name
  role_arn = aws_iam_role.cluster.arn
  version  = var.kubernetes_version

  vpc_config {
    subnet_ids              = var.private_subnet_ids
    endpoint_private_access = true
    endpoint_public_access  = false
  }
}

output "cluster_name" {
  description = "EKS cluster name for the workload deployment stage."
  value       = aws_eks_cluster.main.name
}

output "cluster_endpoint" {
  description = "Cluster API server endpoint."
  value       = aws_eks_cluster.main.endpoint
}

output "cluster_ca_data" {
  description = "CA data published by EKS."
  value       = aws_eks_cluster.main.certificate_authority[0].data
  sensitive   = true
}
~~~

Outputs establish a contract between the two stages. CA data is not a private key, but it should be protected alongside internal metadata. If an output is marked `sensitive`, Terraform redacts it during normal display; raw state and data export channels still require access control.

After Stage 1 apply succeeds, verify:

- Cluster status is `ACTIVE` or equivalent ready state.
- Endpoint and CA have been published.
- Required node groups or compute capacity are ready.
- The API endpoint is reachable from the runner that will execute Stage 2.
- The runner's identity has authentication permissions and appropriate Kubernetes permissions.

Do not launch Stage 2 merely because the cluster resource appears in state. Control planes and node groups may need extra time to finish becoming operational.

### Stage 2: Configure the Kubernetes Provider from Inputs

The workloads root module receives cluster details as inputs:

~~~hcl
variable "cluster_endpoint" {
  description = "Kubernetes API endpoint published by the cluster stage."
  type        = string
}

variable "cluster_ca_data" {
  description = "Cluster CA certificate data."
  type        = string
  sensitive   = true
}

variable "cluster_name" {
  description = "Cluster name used for the credential plugin."
  type        = string
}

provider "kubernetes" {
  host                   = var.cluster_endpoint
  cluster_ca_certificate = base64decode(var.cluster_ca_data)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", var.cluster_name]
  }
}

resource "kubernetes_namespace" "platform" {
  metadata {
    name = "platform"
  }
}
~~~

Variables must have values before Stage 2 runs plan. Credentials are obtained using the AWS CLI `exec` plugin on the runner; the runner needs a valid AWS identity, compatible CLI, and network access to the endpoint. Do not put static tokens into `.tfvars` or source code.

## Passing Outputs Between the Two Stages

There are several ways to pass the endpoint, CA, and cluster identity. Choose the mechanism suited to your backend, access permissions, and audit requirements.

### Remote State

The workloads stage can use a remote state data source to read outputs from the cluster state:

~~~hcl
data "terraform_remote_state" "cluster" {
  backend = "remote"

  config = {
    organization = var.tfc_organization

    workspaces = {
      name = var.cluster_workspace
    }
  }
}

provider "kubernetes" {
  host = data.terraform_remote_state.cluster.outputs.cluster_endpoint
  cluster_ca_certificate = base64decode(
    data.terraform_remote_state.cluster.outputs.cluster_ca_data
  )

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args = [
      "eks", "get-token",
      "--cluster-name",
      data.terraform_remote_state.cluster.outputs.cluster_name
    ]
  }
}
~~~

This example uses the `remote` backend to illustrate consuming outputs; actual backend authentication and workspace permissions must follow your HCP Terraform environment. In many backend designs, remote state data source access requires permission to read the source workspace's state, which may grant broader visibility than a single output. Do not share production state broadly just so consumers can read an endpoint.

If your platform supports narrowly scoped output sharing, a service catalog, or a metadata publishing API, consider using that interface. Publish only the fields consumers need; do not expose raw state or other sensitive values.

### Pipeline Variables or Metadata Artifacts

CI/CD can read outputs from Stage 1 and pass them to Stage 2 as protected pipeline variables or metadata files. This approach requires:

- Associating data with the exact cluster, environment, and commit/run ID.
- Protecting CA/config and not storing runtime credentials inside artifacts.
- Restricting who can read and modify variables/artifacts.
- Verifying the endpoint and cluster identity before use.
- Never using artifacts generated by untrusted PRs to configure providers in privileged jobs.

If metadata is persisted long term, manage versions and lifecycles when cluster endpoints/CAs change. Do not reuse a stale kubeconfig file indefinitely.

### Service Catalog or Module Contract

In organizations with many workload teams, the platform team can publish cluster metadata via a service catalog. Consumers receive the cluster ID, API endpoint, CA reference, environment, and authentication instructions. The contract needs an owner, version, read permissions, and a change workflow.

This decouples consumers from state backend details. Application modules only rely on a standardized interface without needing permission to read the entire cluster foundation state.

## Authentication: Avoiding Static Credentials

The Kubernetes provider needs credentials to call the API. Credentials should be retrieved at runtime from cloud identity, an `exec` plugin, or federation mechanisms rather than hard-coding tokens or certificate private keys.

### EKS with AWS `exec` Authentication

The Stage 2 example above uses the AWS CLI to get a token for EKS. Prerequisites:

- The runner is authenticated using an IAM role or OIDC federation.
- The role is permitted to call the token-retrieval action for the cluster.
- The IAM principal is mapped to Kubernetes permissions via the active access entry/RBAC mechanism.
- The AWS CLI and plugin protocol are compatible with the provider version.
- The runner can reach the EKS endpoint.

An IAM permission allowing token retrieval does not automatically grant Kubernetes administrative permissions. Authorization inside the cluster must be configured separately.

### GKE with Google Identity

For GKE, the provider can use the endpoint and CA published by the cluster stage, while credentials are provided via Google Application Default Credentials or an appropriate `exec` plugin. Runners can use Workload Identity Federation to receive a short-lived identity.

Do not create and download service account JSON keys onto runners if workload identity federation meets your needs. Separate permission to read cluster metadata from permission to modify workloads where possible.

### AKS with Azure Identity

For AKS, you can use Azure CLI authentication or an `exec` plugin such as `kubelogin` depending on how the organization manages identity. The runner must log into the correct tenant/subscription and hold permission to read cluster credentials/metadata per policy. Azure RBAC for Kubernetes or Kubernetes RBAC determines permissions inside the cluster.

Do not store admin kubeconfigs or client private keys in repositories. If a pipeline needs a kubeconfig, obtain one using a short-lived identity and protect the temporary file.

### Distinguishing Authentication and Authorization

| Stage | Question | Examples |
|---|---|---|
| Authentication | Who are you? | OIDC role, AWS IAM principal, Azure identity, GCP service account |
| Authorization | What are you allowed to do? | Kubernetes RBAC Role/ClusterRole and bindings |
| Network access | Can you reach the API server? | Private routing, firewalls, DNS, VPN, runner subnet |
| TLS trust | Do you trust the API server? | CA certificate matching the cluster endpoint |

A valid token can still receive `Forbidden` if the principal lacks RBAC permissions. An identity with admin permissions still cannot connect if the runner lacks a route to a private endpoint.

## Network Readiness and Private Cluster Endpoints

A cluster can be created successfully while exposing only a private endpoint. In that case, the runner executing Terraform must reside in a network that can reach the endpoint, such as:

- A self-hosted runner inside an authorized VPC/VNet or subnet.
- A hosted runner connected via an organization-supported VPN/private connectivity.
- A runner in a network hub with appropriate routes, DNS, and firewalls.
- A bastion/proxy designed to support API access if permitted by the platform.

Do not enable a public endpoint merely for pipeline convenience if policy mandates a private control plane. Design runner placement and network paths along security boundaries.

### Network Checklist

- DNS resolves the endpoint to the right address.
- Route tables have a path to the private endpoint.
- Security groups/firewalls/network policies permit HTTPS to the API server.
- NACLs or intermediate firewalls do not block response traffic.
- Proxies/TLS inspection do not break certificate validation.
- The runner is not restricted on egress in a way that prevents auth plugins from reaching identity endpoints.
- Private DNS zones and resolvers work from the runner's subnet.

If a public endpoint uses an IP allowlist, update runner egress ranges from a controlled source. Do not open the API server to the entire Internet to work around a temporary failure.

## Cluster Readiness Does Not Mean Resources Are Ready

The cloud API may return cluster status `ACTIVE` before every supporting component is operational. The Kubernetes API server may accept requests while node groups, CNI, CoreDNS, storage drivers, or ingress controllers are still initializing.

Before deploying workloads, check readiness layer by layer:

1. Control plane is ready and the API endpoint responds.
2. Authentication and authorization are working.
3. Node groups have `Ready` nodes.
4. CNI and core DNS are running.
5. StorageClass/CSI drivers are available if workloads require persistent volumes.
6. Ingress controllers or load balancer controllers are available if manifests depend on them.
7. CRDs have been installed before custom resources are planned/applied.

You can use health checks/API readiness gates in the pipeline to confirm. Bounded Terraform provider retries do not replace readiness gates for application-level dependencies.

## CRD and Schema Discovery Issues

Another related challenge appears when Terraform manages a Custom Resource Definition (CRD) and custom resources in the same plan. The Kubernetes provider or manifest-style resources may need to read the schema from the API server to validate the custom resource. If the CRD has not been installed yet, the API server does not yet know about that custom resource type.

Example:

~~~text
Stage A: create cluster
Stage B: install operator and CRDs
Stage C: create custom resources using CRDs
~~~

For Helm charts installing operators/CRDs, determine whether the chart installs CRDs on first run, how CRDs are upgraded, and whether the provider can discover the schema at plan time. Splitting charts/CRDs and custom resources into separate stages is usually easier to operate.

Do not assume `depends_on` between a Helm release and a custom resource is always enough to resolve schema discovery. The resource graph can order applies, yet the provider may need the schema during planning.

## Organizing Module and State Boundaries

A clear layout:

~~~text
terraform/
  cluster-foundation/
    network/
    identity/
    control-plane/
  cluster-addons/
    crds/
    operators/
    ingress/
  workloads/
    namespaces/
    applications/
~~~

Not every directory needs to be a separate state. Choose boundaries based on:

- Who owns and approves changes?
- Can resources be created/destroyed independently?
- Does a provider depend on outputs from a prior stage?
- Does it need to deploy more frequently than the cluster?
- Are there different state protection or permission requirements?
- Can plan/apply run independently without breaking contracts?

Splitting state clarifies permissions and lifecycles, yet it also adds output contracts, pipeline orchestration, and dependency management. Do not split state just to reduce lines of HCL; split when ownership boundaries, permissions, or execution timing genuinely differ.

### Avoid Having Multiple States Manage One Resource

The cluster foundation state should own the control plane, node groups, and cloud network resources. The workload state should own namespaces, deployments, services, and Helm releases assigned to application teams. Do not import or re-declare the same Kubernetes object in two states.

If two states manage the same resource, each can overwrite the other's changes or generate unexpected delete/update plans. Use outputs/references for consumers to read information rather than duplicating ownership.

## Destroy Order and Provider Lifecycle

Destroy order typically reverses create order:

1. Delete workloads and Helm releases.
2. Delete custom resources/operators/CRDs per dependency.
3. Verify the cluster no longer holds resources that need to be retained.
4. Delete node groups and control plane.
5. Delete networking/identity only when no consumers remain.

If the cluster and Kubernetes resources are in two states, destroy the workloads state first, then destroy the cluster state. If the cluster is deleted first, the Kubernetes provider no longer has an API endpoint to refresh or delete internal resources. The workloads state may retain unreachable objects.

### Provider Configuration Must Still Exist During Destroy

Terraform needs the provider to refresh and destroy resources belonging to that provider. Do not remove provider configurations or credentials/network access too early while state still contains Kubernetes resources. Keep the cluster and auth path available until the workloads state is clean.

When a cluster has already been deleted outside Terraform, a controlled recovery procedure may be required to handle leftover state. Do not arbitrarily delete state entries; verify the remote object genuinely no longer exists and record an audit trail before using state removal/reconciliation procedures.

## CI/CD Orchestration for Two Stages

A pipeline can execute sequential jobs:

~~~text
Reviewed commit
      |
      v
Cluster plan
      |
      v
Cluster approval/apply
      |
      v
Wait for cluster readiness
      |
      v
Publish endpoint/CA/cluster identity
      |
      v
Workloads plan
      |
      v
Workloads approval/apply
      |
      v
Post-deploy health checks
~~~

Each stage should use an appropriately scoped identity and permissions. The cluster apply identity holds permission to manage cloud infrastructure; the workloads identity holds permission to access the Kubernetes API and RBAC within assigned namespaces or scopes.

### Pipeline Controls

- Only trigger Stage 2 when Stage 1 succeeds and readiness checks pass.
- Tag metadata with commit SHA, cluster ID, environment, and run ID.
- Do not pass admin kubeconfigs or long-lived tokens through artifacts.
- Use OIDC/federation or `exec` credential plugins whenever possible.
- Limit concurrency per cluster/workspace to prevent multiple pipelines from writing to the same state.
- Protect plans, state, and artifacts; do not print raw state in logs.
- Have separate approvals for production clusters and workload deployments.
- When Stage 1 changes the endpoint/CA/identity, invalidate stale metadata and re-run the Stage 2 plan.
- When Stage 2 fails, do not automatically destroy the cluster foundation if the cluster is still needed for other workloads.

### Changing Cluster Version or Endpoint

Upgrading the Kubernetes version, changing endpoint access, or changing identity can affect provider connectivity. Before applying:

1. Check compatibility of Terraform provider, Kubernetes provider, and Helm provider.
2. Determine whether the endpoint/CA will change.
3. Ensure the runner has a network path to the new endpoint.
4. Verify the credential plugin and RBAC.
5. Run the cluster stage and wait for readiness.
6. Update the metadata contract.
7. Run the workloads stage plan to detect changes.
8. Apply during a change window and monitor health.

Do not reuse provider configs or cached kubeconfigs from an old cluster once the endpoint/CA has changed.

## Common Errors and Resolutions

| Symptom | Common Cause | Resolution |
|---|---|---|
| Provider reports empty or unconfigured host | Cluster endpoint does not exist yet when provider is initialized | Split cluster provisioning and workload deployment into two stages |
| Plan fails before applying cluster | Provider needs to connect during plan/refresh | Use a separate root module/state for Kubernetes resources |
| `depends_on` does not fix provider error | Dependency only orders the resource graph, not creating the endpoint before provider init | Move the provider to a stage running after the cluster is ready |
| TLS/`x509` unknown authority | Incorrect CA, mis-decoded data, or endpoint mismatch | Get CA from the right cluster output, decode exactly once, and verify TLS |
| Connection timeout | Runner lacks route to private endpoint or firewall blocks | Place runner in the appropriate network; check DNS/routes/firewalls |
| Unauthorized | Expired credentials, wrong account, or `exec` plugin failing | Check identity chain, CLI/plugin versions, and token acquisition |
| Forbidden | Authentication succeeds, but RBAC lacks permissions | Grant least-privilege Role/ClusterRole and bind to the right principal |
| Cluster ACTIVE yet resource creation fails | Nodes, CNI, DNS, or API extensions not yet ready | Add readiness gates and wait for supporting components |
| Custom resource unrecognized | CRD not yet installed when provider discovers schema | Split CRD/operator and custom resource into stages |
| Destroy fails because API server is unreachable | Cluster deleted before workloads, or provider auth/network removed | Keep cluster/auth until workloads state is destroyed |
| Stale kubeconfig still used | Runner cache or context not updated | Generate fresh runtime credentials/config and verify cluster identity |
| Two pipelines modify the same namespace/resource | Missing concurrency controls or ownership boundaries | Serialize per cluster and partition namespace/resource owners |
| Remote state access denied | Consumer lacks read access to source state | Provide narrowly scoped output sharing/service catalog or an appropriate read-only role |
| Incompatible provider version | CLI/provider/cluster API versions misaligned | Pin provider versions, check compatibility matrix, and upgrade systematically |

## Provider Bootstrap Design Checklist

- [ ] Separate cluster infrastructure and Kubernetes resources by lifecycle/ownership.
- [ ] Provider configs only use endpoints/CAs that already exist before planning.
- [ ] Do not rely on resource-level `depends_on` to bootstrap providers.
- [ ] Cluster stage publishes minimal outputs with clear ownership.
- [ ] Workloads stage receives endpoint, CA, and cluster identity from a trusted source.
- [ ] Do not store long-lived tokens or admin kubeconfigs in repositories/tfvars.
- [ ] Runner has network path and DNS to the API endpoint.
- [ ] Authentication and Kubernetes RBAC are verified separately.
- [ ] Cluster readiness is verified prior to workload plan/apply.
- [ ] CRDs are installed before planning custom resources needing that schema.
- [ ] Remote state/output access is restricted per least privilege.
- [ ] State ownership does not overlap between cluster and workloads.
- [ ] CI concurrency is scoped per cluster/workspace.
- [ ] Destroy workloads before the cluster and keep provider access until the end.
- [ ] Maintain a runbook for when a cluster is deleted outside Terraform or state becomes stale.

## Self-Check Exercises

1. What information does the Kubernetes provider need to connect to the API server?
2. Why might the endpoint and CA of a newly created cluster not be usable during the same plan?
3. How does a resource dependency differ from provider configuration timing?
4. Why does adding `depends_on` to a namespace not guarantee the provider can initialize?
5. What problem does the two-stage model separating cluster and workloads solve?
6. When passing outputs through remote state, what read-permission risk must be considered?
7. What does it mean when authentication succeeds but `Forbidden` is returned?
8. Why does a private cluster endpoint require the runner to be in an appropriate network?
9. Why should CRDs and custom resources be separated if the provider requires schema discovery?
10. During destroy, why must workloads be deleted before the cluster?

You have mastered this lesson when you can design a pipeline that creates a new Kubernetes cluster from a blank state, safely publishes the endpoint/CA, initializes the Kubernetes provider in a downstream stage, deploys workloads, and destroys in reverse order without leaving behind orphaned state or resources.

When a provider needs to connect to infrastructure not yet created, the core issue is that the provider requires the endpoint, CA, authentication, and network path before it can manage resources. Create the cluster first, verify readiness, and only then run the root module using the Kubernetes/Helm provider. Separate states by ownership, pass minimal outputs, use runtime credentials, manage CRDs separately when schema discovery requires it, and always destroy workloads before the cluster.

## References

- [Terraform: Provider configuration](https://developer.hashicorp.com/terraform/language/providers/configuration)
- [Terraform: Data sources](https://developer.hashicorp.com/terraform/language/data-sources)
- [Kubernetes provider for Terraform](https://registry.terraform.io/providers/hashicorp/kubernetes/latest/docs)
- [Helm provider for Terraform](https://registry.terraform.io/providers/hashicorp/helm/latest/docs)
- [Amazon EKS: Cluster authentication](https://docs.aws.amazon.com/eks/latest/userguide/cluster-auth.html)
- [Kubernetes: API access and authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
