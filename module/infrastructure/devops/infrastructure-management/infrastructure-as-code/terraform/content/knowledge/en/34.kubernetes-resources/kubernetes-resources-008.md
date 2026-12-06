# Checking Destroy Order to Avoid Losing the API Before Cleaning Up Dependent Resources

The Kubernetes provider needs a functioning Kubernetes API server to read, update, and delete objects such as namespaces, deployments, services, ingresses, custom resources, and Helm releases. If Terraform deletes the cluster or breaks the API access path before cleaning up these objects, remaining destroy operations can fail. State will then retain resources that could not be deleted, while the control plane the provider needs has already vanished.

Terraform builds a dependency graph and normally destroys resources in reverse creation order: dependent resources are created later and destroyed before the resources they depend on. Therefore, you must accurately represent relationships between Kubernetes workloads and the cluster, keep necessary controllers running throughout cleanup, and coordinate pipelines when clusters and workloads live in different root modules or states.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain why the Kubernetes API must remain operational while Terraform deletes Kubernetes resources.
- Describe how Terraform reverses dependency order during destroy.
- Distinguish implicit dependencies, explicit `depends_on`, and dependencies through provider configuration.
- Recognize limitations when configuring the Kubernetes provider from a cluster created in the same apply.
- Design teardown ordering for clusters, node pools, add-ons, workloads, and cloud resources.
- Determine proper ordering for Helm releases, CRDs, custom resources, operators, and admission webhooks.
- Manage namespace finalizers, PVCs/PVs, load balancers, and external resources before deleting the cluster.
- Choose between one root module and multiple roots/states based on lifecycle and provider requirements.
- Plan destroys, protect data, and handle partial failures.
- Use plan, graph, runbooks, and pipeline orchestration to verify destroy ordering.

## 2. Why Must the API Server Stay Alive?

### 2.1. The Kubernetes Provider Calls the API to Delete Objects

Terraform resources in the Kubernetes provider represent objects stored in the Kubernetes API. During destroy, the provider sends requests to the API server to delete objects and waits for completion status.

Examples of resources typically requiring the API:

- `kubernetes_namespace` and `kubernetes_manifest`.
- `kubernetes_deployment`, `kubernetes_service`, and `kubernetes_ingress_v1`.
- `kubernetes_config_map`, `kubernetes_secret`, and service accounts.
- `helm_release` to uninstall charts and track releases.
- Custom resources managed via the Kubernetes provider or `kubectl` provider.

If the API endpoint no longer resolves, the cluster has already been deleted, certificates are no longer valid, or network routes are revoked, the provider may fail to complete delete operations.

### 2.2. Symptoms When the Cluster Is Deleted Too Early

Common errors seen in destroy logs:

- Connection refused or timeout when calling the API endpoint.
- DNS lookup failure because the endpoint no longer exists.
- Unauthorized or certificate errors because identity/certificates were revoked.
- Discovery or REST mapping errors when the API server stops responding.
- Helm uninstall fails because the Kubernetes API is unreachable.
- Namespaces or custom resources still have finalizers so deletion cannot finish.

Terraform may end with a partial destroy error. Some cloud resources have been deleted, while Kubernetes resources remain in state because the provider could not confirm deletion.

### 2.3. State Does Not Clean Up Objects in a Lost Cluster

State only records which objects Terraform manages and details needed for future runs. State is not a copy of the Kubernetes API and cannot delete objects after the API server disappears.

Removing state entries via `terraform state rm` does not delete objects either. It merely removes the binding from state and can leave resources orphaned or require re-importing if the cluster still exists.

### 2.4. The Cluster Control Plane Is Not the Only Dependency

Cleanup may require additional components to remain operational:

- Network routes, security groups, and private endpoints to reach the API.
- Node pools or controllers to process finalizers.
- Load balancer controllers to delete cloud load balancers created by Services/Ingresses.
- CSI controllers or storage integrations to detach volumes.
- Operators required to process custom resource finalizers.
- Admission webhook services when the API server invokes webhooks during object deletion or updates.

Teardown must keep these dependencies intact until the resources needing them have finished cleaning up.

## 3. How Does the Terraform Destroy Graph Work?

### 3.1. Dependency on Creation

If resource B references an attribute of resource A, Terraform understands that B depends on A. On apply, A must be ready before B.

```hcl
resource "aws_eks_cluster" "main" {
  name = "orders-prod"
  # Cluster configuration omitted
}

resource "aws_eks_addon" "network" {
  cluster_name = aws_eks_cluster.main.name
  addon_name   = "vpc-cni"
}
```

In this conceptual example, the addon references the cluster name, so Terraform knows the cluster is a dependency of the addon.

### 3.2. Dependency on Destruction

On destroy, Terraform reverses the relationship: B is deleted before A. This is essential because B needs A to exist for cleanup.

```text
Apply:
Cluster API  --->  Kubernetes workloads
   create first       create after

Destroy:
Kubernetes workloads  --->  Cluster API
      delete first          delete last
```

### 3.3. Implicit Dependency

Terraform automatically infers dependencies from argument references, such as a subnet using a VPC ID or a Kubernetes resource using an output from an existing module. This is the preferred mechanism when data relationships are genuinely expressed in configuration.

### 3.4. Explicit Dependency

`depends_on` declares an ordering relationship when there is no direct data reference, yet one operation still needs to wait for another.

```hcl
resource "kubernetes_namespace" "orders" {
  metadata {
    name = "orders"
  }

  # Provider must already be configured for a reachable cluster.
  depends_on = [aws_eks_cluster.main]
}
```

This example only illustrates a dependency edge in the graph. It does not solve configuring the Kubernetes provider from a cluster that does not exist yet. The provider must be able to initialize and reach the API at the time Terraform needs to evaluate provider configuration.

### 3.5. Do Not Add `depends_on` Mechanically

Overly broad `depends_on` can make plans conservative, defer data source reads, and create unnecessary dependencies. Add explicit dependencies only when there is a clear operational reason that normal input/output references cannot express.

## 4. Provider Configuration Is an Important Constraint

### 4.1. Providers Need Endpoints and Credentials Before Calling APIs

The Kubernetes provider needs connection details such as the API endpoint, CA certificate, authentication method, and network reachability. These values are typically supplied from inputs, environment, workload identity, or metadata of an already-existing cluster.

### 4.2. Avoid Depending on a Cluster Created in the Same Apply for Provider Config

A common design creates an EKS cluster and, in the same root module, uses the new cluster's attributes to configure the Kubernetes provider and create Kubernetes resources. However, provider configuration may need to initialize before Terraform performs resource actions. If the endpoint or certificate is only known after the cluster is created in the same apply, Terraform cannot always configure the provider at the right time.

`depends_on` on a Kubernetes resource does not turn provider configuration into a resource that can arbitrarily defer initialization. Therefore, do not treat a dependency edge as a complete solution for provider bootstrapping.

### 4.3. Two-Stage Model

An easier-to-operate model is:

1. The foundation root module creates the cluster, network, identity, and endpoint.
2. Apply completes and the cluster API becomes reachable.
3. The pipeline retrieves the endpoint/CA/identity through a protected mechanism.
4. The workloads root module configures the Kubernetes/Helm providers and deploys Kubernetes objects.

During teardown, execute in reverse order: clean up the workloads root first, and only after cleanup completes destroy the cluster root.

### 4.4. Provider Configuration from Existing Data

In the workloads root module, the provider can receive the endpoint and CA from input variables or a metadata source readable before planning:

```hcl
variable "cluster_endpoint" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "cluster_ca_certificate" {
  type      = string
  sensitive = true
}

provider "kubernetes" {
  host                   = var.cluster_endpoint
  cluster_ca_certificate = base64decode(var.cluster_ca_certificate)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", var.cluster_name]
  }
}
```

This example illustrates provider configuration; pin CLI/provider versions and use an authentication method suited to the environment. Do not put static tokens in HCL or state. The provider must have network routes and IAM/RBAC permissions to access the cluster.

## 5. Designing Teardown Order for EKS and Workloads

### 5.1. Overall Sequence

A generally sound teardown order:

1. Stop receiving new traffic or migrate workloads off the cluster.
2. Remove ingresses/routes or update DNS per cutover plan.
3. Delete Kubernetes Services/Ingresses so controllers can clean up cloud load balancers.
4. Delete application workloads, jobs, and custom resources per dependency.
5. Wait for finalizers, volume detaches, and external resource cleanup to complete.
6. Uninstall Helm releases/operators once custom resources are gone.
7. Remove CRDs once custom resources are gone and no controller needs them.
8. Delete namespaces and remaining objects.
9. Delete cluster add-ons, node groups, and dependent components per provider requirements.
10. Delete the cluster control plane.
11. Lastly, delete networking, security groups, IAM roles, or KMS resources if no consumers remain.

The exact order depends on controllers, storage classes, managed services, and architecture. Check each add-on's documentation before proceeding.

### 5.2. Why Keep the Cluster API Until the End?

Kubernetes objects are resources managed via the API. If the cluster is deleted first, the Kubernetes provider has no endpoint left to send delete requests. Deleting the cluster control plane is therefore usually one of the final steps after workload cleanup completes.

### 5.3. Node Pools and Add-Ons

Not every workload cleanup requires worker nodes, yet many controllers and finalizers need running Pods to complete their work. If node groups are deleted too early, controllers can stop before load balancers, volumes, or custom resources are cleaned up.

Keep necessary nodes and add-ons running until controllers finish their work. Only then scale down or delete node pools in the appropriate order.

### 5.4. Networking and IAM

The cluster API may be private-only and depend on VPC endpoints, routes, security groups, or DNS. If networking is deleted first, the API server may still exist while the provider from the runner cannot connect.

IAM roles, OIDC providers, KMS keys, and security policies may also be required for provider authentication or controller cleanup. Delete them only after related consumers have stopped.

## 6. Load Balancers and External Cloud Resources

### 6.1. Service Type LoadBalancer

A Kubernetes Service can provision a cloud load balancer through a controller or cloud integration. When deleting the Service, the controller must be running and able to call cloud APIs to delete the load balancer.

If the cluster or controller is deleted first, external load balancers can be left behind. `terraform destroy` may not directly manage that load balancer if it was provisioned by a Kubernetes controller.

### 6.2. Ingress Controller

Ingress objects can create or configure load balancers via an ingress controller. Delete ingresses first, wait for the controller to update external resources, and only then remove the controller/chart and cluster.

### 6.3. Wait for Cleanup to Finish

Do not rely solely on a Terraform resource delete returning success when controllers handle cleanup asynchronously. Check cloud inventory, controller events, load balancer status, and cleanup timeouts per service documentation.

### 6.4. Leftover External Resources

If external resources were created outside Terraform state, establish a dedicated inventory and cleanup procedure. Do not assume destroying the cluster automatically deletes every load balancer, DNS record, static IP, or firewall rule created by controllers.

## 7. Helm, CRDs, and Custom Resources

### 7.1. Custom Resources Depend on CRDs

A custom resource can only be understood by the API server while the corresponding CRD remains registered. Therefore, during teardown, custom resource instances generally need to be deleted before deleting the CRD.

### 7.2. Operators May Need to Run to Process Finalizers

Some custom resources carry finalizers managed by an operator/controller. When the object is deleted, the API server sets a deletion timestamp and the controller performs cleanup before removing the finalizer.

If the operator or chart is uninstalled too early, finalizers may go unprocessed and objects get stuck in `Terminating` state. Keep the operator running until its custom resources have been cleaned up.

### 7.3. Typical Sequence

```text
Custom resource instances
          |
          v
Operator-managed cleanup and finalizers
          |
          v
Helm release / operator deployment
          |
          v
CRD removal after no custom objects remain
```

This is a conceptual order. A chart may manage CRDs in its own way; read the chart lifecycle and upgrade/uninstall instructions.

### 7.4. Helm Does Not Always Delete CRDs

Helm 3 handles CRDs in the `crds/` directory with distinct semantics and does not automatically delete those CRDs when uninstalling a chart. Hence, removing `helm_release` does not mean CRDs were deleted.

Identify whether CRDs are owned by the chart, the platform team, or standalone Terraform resources. Only delete CRDs after verifying no custom resource instances or other consumers remain.

### 7.5. Admission Webhooks

An admission webhook configuration can require the API server to call an in-cluster service when creating, updating, or deleting objects. If the webhook service or endpoint is removed before objects needing cleanup are deleted, requests can fail—especially when the failure policy is `Fail`.

Keep webhook services and required certificates/configurations operational until dependent objects are handled. If webhook configurations must be modified for teardown, follow a controlled runbook and assess security impact.

## 8. Namespaces, Finalizers, and Storage

### 8.1. Namespace Deletion Can Wait

When deleting a namespace, Kubernetes must delete or finalize all namespaced objects inside it. Finalizers or API discovery failures can leave a namespace stuck in `Terminating` longer than expected.

Inspect remaining objects, APIService/CRD availability, and the controller responsible for the finalizer. Do not strip finalizers en masse merely to complete teardown without understanding what cleanup the finalizer performs.

### 8.2. PersistentVolumeClaim and PersistentVolume

PVCs/PVs have reclaim policies such as `Delete` or `Retain`, depending on the StorageClass and provisioner. Deleting a PVC can delete the backing volume or leave it retained.

Before teardown:

- Determine whether data should be kept or deleted.
- Check reclaim policies and volume snapshots/backups.
- Wait for the CSI controller to detach volumes if needed.
- Verify cloud volumes were deleted or retained per policy.
- Do not destroy the cluster before having a plan for remaining volumes.

### 8.3. Stateful Workloads

For databases, queues, or stateful applications, back up/export data and verify restore capability before deleting PVCs or the cluster. Deleting a Kubernetes object does not mean the data has been backed up.

### 8.4. Storage Controllers

The CSI controller and node plugin may need to stay operational to detach or clean up volumes. Keep these components running until volume lifecycles complete per provider requirements.

## 9. Single Root Module vs. Multiple Root Modules

### 9.1. Single Root Module

When the cluster and Kubernetes objects live in the same root module and state, Terraform can build a shared dependency graph if relationships are expressed accurately.

Advantages:

- One plan displays multiple related changes.
- One state manages resource addresses in the same scope.
- Implicit/explicit dependencies can express creation and destruction ordering.

Risks:

- The Kubernetes provider must be configurable before resource actions execute.
- Provider config depending on a newly created cluster may not work in the same apply.
- Larger state and wider blast radius.
- A provider/API failure can cause a partial teardown.

### 9.2. Multiple Root Modules or States

A common structure splits cluster foundation and Kubernetes workloads into two root modules/states:

```text
cluster-foundation/
  VPC, IAM, EKS control plane, node groups, base add-ons

cluster-workloads/
  namespaces, Helm releases, deployments, services, CRDs, custom resources
```

The workloads root receives the endpoint, CA, and cluster identity from foundation outputs or a publication channel. It only runs after the cluster is created and reachable.

### 9.3. Orchestrating Destroy Across States

Terraform does not automatically create a cross-state transaction or dependency graph between two independent states. The pipeline must orchestrate:

```text
Destroy cluster-workloads
          |
          v
Verify Kubernetes objects and external cleanup
          |
          v
Destroy cluster-foundation
```

Do not run the two destroy jobs in parallel. If workload destroy fails, halt the pipeline and keep the foundation state/cluster alive to remediate.

### 9.4. Remote State Does Not Orchestrate Automatically

`terraform_remote_state` lets consumers read root outputs, yet it does not automatically ensure producers are applied first or destroyed last. The pipeline still needs explicit dependencies and approvals.

## 10. Configuring Dependencies in Terraform

### 10.1. Resource-Level `depends_on`

Within the same root module when the provider is independently configured, you can use `depends_on` to express an operational dependency absent from argument references:

```hcl
resource "kubernetes_namespace" "orders" {
  metadata {
    name = "orders"
  }

  depends_on = [
    aws_eks_cluster.main,
  ]
}
```

During destroy, the namespace will be handled before the cluster per this dependency. However, provider configuration must still point to an accessible API. Do not rely on `depends_on` to delay provider initialization.

### 10.2. Module-Level `depends_on`

You can declare a dependency on a module block so the workloads module depends on the cluster module:

```hcl
module "workloads" {
  source = "./modules/workloads"

  cluster_endpoint = var.cluster_endpoint

  depends_on = [
    module.cluster
  ]
}
```

Module-level dependencies can be broad and make plans conservative. Use them only when truly needed; passing specific outputs typically creates clearer implicit dependencies within a shared graph.

This example also assumes the workloads module's provider can be configured from details already known when Terraform initializes the provider. If the endpoint is created during the same apply, consider splitting stages/root modules.

### 10.3. Do Not Use `-target` as a Teardown Strategy

`terraform destroy -target=...` or apply with `-target` can be helpful in special recovery scenarios, but it is not a routine orchestration mechanism. Targeted operations can skip parts of the graph, leave intermediate state, and mislead operators into thinking teardown completed.

Prefer splitting roots/states by lifecycle and orchestrating pipelines with verified checks.

### 10.4. `prevent_destroy` Does Not Replace Ordering

`lifecycle.prevent_destroy = true` can stop Terraform from destroying a resource while the rule remains in configuration. It is a guardrail against accidental deletion, not a tool guaranteeing workloads are deleted before the cluster.

Once a block is removed from configuration, the guardrail may no longer apply as expected. Combine approvals, backups, plan reviews, and teardown pipelines alongside lifecycle rules.

## 11. Planning a Safe Destroy

### 11.1. Define Scope

Before destroying, identify:

- Root modules, backends, workspaces, and state ownership.
- Cluster name, endpoint, and provider context.
- Kubernetes resources, Helm releases, CRDs, and custom resources.
- Controllers, webhooks, CSI/CNI, and managed add-ons.
- Load balancers, volumes, DNS records, and external resources.
- Data requiring backup or retention.
- Identity and network access needed during cleanup.

### 11.2. Generate a Destroy Plan

```bash
terraform plan -destroy -out=workloads-destroy.tfplan
terraform show workloads-destroy.tfplan
```

Review the plan to confirm the workload root deletes only the expected resources. If workloads and cluster share a state, verify the graph and destroy ordering before applying.

Plan files can contain sensitive data; store them in protected artifacts and never commit them to Git.

### 11.3. Do Not Delete the Cluster While Workload Cleanup Is Unverified

When using multiple states, the pipeline must wait for workload destroy to finish and verify API resources/external dependencies before starting cluster destroy.

When using one state, read the plan to ensure Kubernetes objects have dependency edges causing them to be deleted before the cluster. Also verify the provider remains reachable throughout the destroy phase.

### 11.4. Verify Results

After workload destroy, check:

- Terraform state no longer holds the Kubernetes resources meant to be deleted.
- Namespaces are not stuck in `Terminating` state.
- Helm releases and custom resources have been handled.
- Controller-created load balancers and target groups have been cleaned up.
- Volumes have been retained or deleted per decision.
- No orphaned finalizers or webhook dependencies remain.

Only after required checks pass should you proceed to destroy the cluster foundation.

## 12. Phased Teardown Workflow

### Phase A: Preparation

1. Freeze new changes or enable maintenance mode.
2. Notify owners and set the teardown window.
3. Back up databases, persistent data, and state per policy.
4. Confirm workload/provider identities and API endpoint are still reachable.
5. Generate the destroy plan for the workload scope and review thoroughly.

### Phase B: Workload Cleanup

1. Stop traffic or shift DNS/routes.
2. Delete Ingresses and Services that create external load balancers.
3. Wait for controllers to complete cloud resource cleanup.
4. Delete application workloads and custom resources.
5. Keep required operators/controllers running to process finalizers.
6. Verify PVCs/PVs, snapshots, and data retention.
7. Uninstall Helm releases/operators in order.
8. Delete CRDs once no custom resource instances remain.
9. Delete namespaces and remaining objects.

### Phase C: Cluster Cleanup

1. Verify workload root destroy succeeded.
2. Verify no controller cleanup still needs the API.
3. Remove managed add-ons and node groups per dependency.
4. Destroy the cluster control plane.
5. Delete network/IAM/KMS dependencies last when no consumers remain.
6. Verify external resources and final state.

### Phase D: Retain Evidence

- Save run IDs, plan summaries, and approvals.
- Record retained resources and reasons.
- Confirm backup locations and restore owners.
- Document any manual resources requiring follow-up.
- Revoke temporary credentials and teardown permissions.

## 13. Handling Partial Destroy and API Errors

### 13.1. Stop When the API Becomes Unreachable

If the Kubernetes provider cannot connect to the API during destroy, halt downstream steps that could remove more dependencies. Do not keep destroying the cluster/network just to force the pipeline to finish.

### 13.2. Restore API Access

If the cluster still exists, restore network routes, DNS, certificates, IAM authentication, or provider credentials. Then re-run plan so Terraform refreshes and resumes cleanup.

### 13.3. If the Cluster Has Already Been Deleted

Once the control plane is gone, the Kubernetes provider cannot delete objects through the old API. Inventory leftover external resources, determine which objects were cleaned up by the cloud and which require manual handling or temporary cluster/API recovery if feasible.

Do not mass-delete state entries to hide errors. Before running `terraform state rm`, verify the real resource is gone or ownership has been transferred and log an audit record.

### 13.4. Stuck Finalizers

Check controller logs, finalizer owners, dependent resources, and API discovery. If manual finalizer removal is unavoidable, understand which cleanup will be skipped and follow an approved incident/runbook procedure.

### 13.5. Leftover External Load Balancers or Volumes

Cross-check cloud inventory with Kubernetes Service/Ingress/PV records and controller events. Delete or retain per ownership, backup, and billing policy. Do not assume every external resource resides in Terraform state.

## 14. Error-Prone Practices

| Practice | Risk | Better Approach |
|---|---|---|
| Destroying cluster before workloads | Kubernetes API vanishes before provider deletes objects | Destroy workloads first, cluster after |
| Deleting node pools before controller cleanup | Controllers/finalizers have no Pods left to run | Keep needed nodes/controllers until cleanup finishes |
| Uninstalling operators before custom resources | Finalizers can get stuck | Delete custom resources while the operator is still running |
| Deleting CRDs before custom objects | API loses schema to process objects | Clean up instances first, then delete CRDs |
| Removing webhook services too early | API requests can fail when webhooks are unavailable | Keep webhook service/config until dependent objects are cleaned up |
| Deleting network before cluster | Provider loses route to private API | Keep network/API path until the end |
| Using `-target` as primary runbook | Skips dependencies and leaves intermediate state | Use dependency graph and lifecycle-based pipelines |
| Using `state rm` to sweep errors away | Real resources can be orphaned | Verify remote objects and ownership before editing state |
| Destroying multiple states in parallel | Cluster may be deleted while workload cleanup is running | Orchestrate sequentially and gate on verified results |
| Assuming `prevent_destroy` guarantees total safety | Guardrail disappears once the block is removed | Combine approvals, plan reviews, and backups |

## 15. Inspecting Destroy Order with Terraform Tools

### 15.1. Viewing the Dependency Graph

```bash
terraform graph -type=plan-destroy
```

The destroy graph shows dependency edges in the destruction plan. Syntax and graph types may vary by Terraform version; check `terraform graph -help` for your pinned CLI.

### 15.2. Reading the Destroy Plan

```bash
terraform plan -destroy
```

Inspect delete actions and dependency relationships. Do not merely count how many resources will be deleted; confirm cluster/API/network dependencies remain intact until Kubernetes resources have been processed.

### 15.3. Checking State Inventory

```bash
terraform state list
terraform state show kubernetes_namespace.orders
```

State inventory shows which resource addresses Terraform still manages. It does not prove objects still exist or the API is reachable; cross-check with the cluster and provider reads.

### 15.4. Combining Pipeline Gates

Multi-state pipelines should enforce clear gates:

- Workload destroy exits successfully.
- Verify via Kubernetes API and inventory that no resources needing cleanup remain.
- Confirm external load balancers/volumes were retained or deleted as intended.
- Only then allow cluster foundation destroy to proceed.

Do not rely solely on fixed sleep delays. Use bounded polling with timeouts or actual status checks via API/cloud inventory in governed pipelines.

## 16. Example Pipeline Orchestrating Two Root Modules

```text
stage: teardown-workloads
  - select workspace: cluster-workloads-prod
  - create destroy plan
  - require review
  - apply destroy plan
  - verify namespaces, Helm releases and external cleanup

stage: teardown-cluster
  depends_on: teardown-workloads
  condition: workload_cleanup_verified
  - select workspace: cluster-foundation-prod
  - create destroy plan
  - require review
  - apply destroy plan
  - verify cluster and network cleanup
```

This is a pseudo-pipeline, not syntax for a specific CI vendor. The `workload_cleanup_verified` gate must rely on verifiable, auditable evidence rather than solely on the previous stage returning exit code 0.

## 17. Teardown Review Checklist

- [ ] Correct root module, backend, workspace, and state owner confirmed.
- [ ] Kubernetes API endpoint remains reachable throughout workload cleanup.
- [ ] Provider authentication, certificates, DNS, and network routes remain valid.
- [ ] Destroy graph shows workloads deleted before the cluster.
- [ ] Cluster foundation is not destroyed in parallel with the workload root.
- [ ] LoadBalancer Services and Ingresses are deleted before controllers/cluster.
- [ ] External load balancers and DNS are verified after cleanup.
- [ ] Custom resources are deleted while operators/controllers are still running.
- [ ] CRDs are deleted only after custom resource instances are gone.
- [ ] Admission webhook services remain operational during required phases.
- [ ] Namespaces and finalizers have completed.
- [ ] PVC/PV reclaim policies, snapshots, and data retention confirmed.
- [ ] Required CSI/CNI or add-ons remain until cleanup finishes.
- [ ] Node groups are not deleted before required controllers finish.
- [ ] Network, IAM, and KMS dependencies remain until providers no longer need them.
- [ ] Destroy plan has been reviewed and approved.
- [ ] Partial failures have a runbook to restore API access or handle orphaned resources.
- [ ] State entries are removed only after remote ownership is verified.
- [ ] Run IDs, approvals, backups, and cleanup evidence are stored.

## 18. Self-Assessment Questions

1. Why does the Kubernetes provider need the API server running during destroy?
2. How does Terraform reverse dependency order when destroying resources?
3. How do implicit dependencies and `depends_on` differ?
4. Why does `depends_on` not fully solve provider configurations depending on a newly created cluster?
5. Why can separating cluster foundation and workloads into two roots/states be easier to operate?
6. Why must Services/Ingresses be deleted before uninstalling a load balancer controller?
7. Why do custom resources typically need cleanup before operators and CRDs?
8. Under what circumstances can a finalizer get stuck?
9. Why must PVC/PV reclaim policies be checked before destroying a cluster?
10. Why should `-target` not be used as a routine teardown strategy?
11. If the cluster is already lost while Kubernetes resources remain in state, how should this be handled?
12. What evidence is required before a pipeline is permitted to destroy the cluster foundation?

Learners are ready to control Kubernetes teardowns when they can read destroy graphs, keep the API and necessary controllers operational during cleanup, handle external resources and finalizers in proper order, and delete the cluster only after the workload state and dependencies have been verified clean.
