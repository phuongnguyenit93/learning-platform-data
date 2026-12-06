# Combining Terraform with Helm or GitOps Without Ownership Conflicts

Terraform, Helm, and GitOps can all participate in Kubernetes deployments, yet each tool manages state differently. Terraform records resource state in its state file; Helm tracks chart releases and revisions; a GitOps controller continuously reconciles cluster state with configuration in Git. If multiple tools manage the same Kubernetes object or the same application, they can overwrite configurations, create continuous drift, or delete resources that another tool still expects to exist.

To coordinate safely, the team must establish clear ownership boundaries. Terraform typically manages foundational infrastructure such as clusters, networking, node pools, IAM, and bootstrap components. Helm can manage a release when Terraform owns that release's lifecycle. Alternatively, a GitOps controller can manage application charts and manifests after being bootstrapped. For every object and every release, only one mechanism should be responsible for declaring and updating desired state.

This lesson explains how to choose a Terraform model combined with Helm or GitOps, divide ownership by layer, bootstrap controllers, hand off to GitOps, manage namespaces and CRDs, control drift, and handle upgrades and teardowns. Examples use the Terraform Helm provider and Argo CD for illustration; the same principles apply to Flux and other GitOps controllers.

## 1. Understanding the Three Different Management Mechanisms

Terraform is a stateful infrastructure management tool. Providers read configuration and compare it against state and platform APIs to generate a plan. Terraform does not continuously reconcile the cluster on its own after apply; an out-of-band change may only be detected on the next refresh/plan run.

Helm is a package manager for Kubernetes. A Helm release has a name, namespace, chart, values, and revision. Helm stores release metadata inside the cluster and uses that metadata to upgrade or roll back releases. When Terraform uses the Helm provider, Terraform manages the release lifecycle via the provider and stores release information in Terraform state.

A GitOps controller such as Argo CD or Flux continuously reads configuration from a Git/OCI source, compares it with resources in the cluster, and reconciles according to policy. The controller can self-heal drift, auto-sync new changes, and prune resources no longer present in the source if configured to do so.

| Mechanism | Source of Desired State | How State Is Tracked |
| --- | --- | --- |
| Terraform | HCL and input variables | Terraform state, refresh, and plan/apply |
| Helm | Chart, values, and release revision | Helm release metadata inside the cluster |
| GitOps | Git/OCI repository and controller policy | Sync/health status and reconciliation history |

These mechanisms can coexist within one cluster, but their scopes must be partitioned. A cluster may be created by Terraform, certain platform releases managed by Terraform + Helm, and business applications managed by Argo CD.

## 2. Core Rule: One Object, One Owner

Contention occurs when two tools both treat a Kubernetes object as a resource under their management. Examples:

- Terraform creates a Deployment in the `payments` namespace.
- Argo CD also declares a Deployment with the same name and namespace from Git.
- A Terraform Helm release installs a chart, while an Argo CD Application also installs that chart.
- Terraform manages a ConfigMap that a chart or GitOps controller also updates.
- Two independent Terraform states declare the same remote resource address.

When that happens, one tool can alter an object whose desired state the other tool still claims. Terraform may report diffs or overwrite on apply; GitOps may continuously reconcile it back; a Helm upgrade may replace manifests managed by GitOps.

Build an ownership inventory before deploying:

| Scope | Recommended Owner | Other Tools |
| --- | --- | --- |
| VPC, subnets, firewalls, IAM, cluster, and node pools | Terraform cloud provider | Do not manage the same resources |
| Platform or application namespaces | Pick Terraform or GitOps per namespace | Reference only; do not re-declare |
| GitOps controller and bootstrap components | Terraform + Helm during bootstrap phase | GitOps manages applications after handoff |
| An independent platform chart | Terraform + Helm or GitOps | Do not use both for the same release |
| Business applications | GitOps | Terraform only manages supporting infrastructure outside app objects |
| CRDs and custom resources | Assign owner per API group | Avoid two sources updating the same object |

Ownership is defined per specific object, not merely per namespace or application name. If multiple teams share a namespace, establish clear conventions on who manages each Deployment, Service, Secret, and ConfigMap.

## 3. Choosing the Right Coordination Model

Three models are commonly used:

| Model | Terraform Manages | Helm/GitOps Manages | Suitable When |
| --- | --- | --- | --- |
| Terraform + Helm | Cluster and Helm releases declared in HCL | Helm releases invoked by Terraform | Few releases, change workflow centralized in Terraform |
| Terraform bootstrap + GitOps | Cluster, node pools, IAM, GitOps controller, and bootstrap config | GitOps manages platform apps and workloads | Continuous reconciliation and application reviews via Git are desired |
| Partitioned hybrid model | Foundational infrastructure and specific platform releases | GitOps manages assigned workloads | Platform has multiple teams with clear ownership boundaries |

Do not choose a model based only on tool familiarity. Consider who is responsible for updating charts, who reviews manifests, who handles drift, who holds cluster access, and how rollbacks are executed.

## 4. Model: Terraform Managing Helm Releases

In this model, Terraform uses the Helm provider to install and upgrade each release. Terraform state records the release; chart version or values changes go through Terraform pull requests.

Example:

```hcl
terraform {
  required_providers {
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.17"
    }
  }
}

provider "helm" {
  kubernetes {
    config_path = var.kubeconfig_path
  }
}

resource "helm_release" "metrics_agent" {
  name       = "metrics-agent"
  repository = "https://charts.example.invalid/platform"
  chart      = "metrics-agent"
  version    = "1.8.2"
  namespace  = "observability"

  create_namespace = true
  atomic           = true
  wait             = true
  timeout          = 600

  values = [
    yamlencode({
      replicas = 2
    })
  ]
}
```

This is a structural illustration. In a real project, replace the sample repository with an approved registry, pin the chart version, pin the Helm provider via the lock file, and protect kubeconfig/credentials. Values should live in version control and be reviewed alongside changes.

The `create_namespace = true` attribute lets Helm create the namespace when installing the release, yet it does not create a separate namespace resource in Terraform state. If you need Terraform to explicitly manage the namespace lifecycle, declare a dedicated `kubernetes_namespace_v1` resource, reference the namespace name in the release, and set `create_namespace = false`. If GitOps owns the namespace, let GitOps create and manage it.

When using this model, do not create an Argo CD Application or Flux HelmRelease to manage the same chart release. If GitOps needs to manage the application, transfer ownership through an intentional handoff process.

## 5. When Should GitOps Manage Helm Charts?

GitOps fits when teams want application changes flowing through a repository, continuous reconciliation, and a sync history independent of Terraform runs.

In the Argo CD model:

- Terraform creates the cluster and required permissions.
- Terraform can install the Argo CD controller via a bootstrap Helm release.
- Argo CD reads the platform/application configuration repository.
- Argo CD creates and manages charts or manifests within its assigned scope.
- Application teams review GitOps pull requests rather than modifying the cluster directly.

With Flux, a similar model uses GitRepository, Kustomization, and HelmRelease. Regardless of the controller, the ownership principle remains identical: Terraform stops declaring objects that the controller is reconciling.

## 6. Splitting Terraform Root Modules by Lifecycle

A helpful organization separates foundational infrastructure and in-cluster configuration into distinct root modules or pipelines:

```text
platform/
  infrastructure/
    cluster/
      main.tf
      outputs.tf
      state/
  bootstrap/
    gitops-controller/
      main.tf
      values/
  gitops/
    clusters/
      production/
        applications/
        platform/
```

For example:

- `infrastructure/cluster` manages networking, cluster, node groups, and IAM.
- `bootstrap/gitops-controller` installs the initial controller and supplies connection details.
- `gitops/clusters/production` is the repository or directory watched by the controller.

Root modules with separate states help clarify lifecycles and permissions. Do not split purely to create more states; every boundary needs clear owners, dependencies, backend, access controls, and destroy procedures.

## 7. Bootstrapping the GitOps Controller with Terraform

When a cluster has no controller yet, Terraform can create the cluster first and then install Argo CD or Flux via the Helm provider. This is the bootstrap step: Terraform deploys the component that enables GitOps to begin operating.

Example installing Argo CD:

```hcl
resource "helm_release" "argocd" {
  name       = "argocd"
  repository = "https://argoproj.github.io/argo-helm"
  chart      = "argo-cd"
  version    = var.argocd_chart_version
  namespace  = "argocd"

  create_namespace = true
  atomic           = true
  wait             = true
  timeout          = 900
}
```

Terraform owns the `argocd` Helm release in this example. Once the controller is active, Argo CD can manage other Applications and workloads. Do not create an Argo CD Application to reinstall the `argocd` release itself while the bootstrap release remains owned by Terraform.

For new clusters, ensure the API server is ready and the provider can authenticate before the Helm release runs. `depends_on` can express Terraform resource dependencies, but it does not replace Kubernetes API readiness checks or verifying the controller is healthy.

## 8. Handing Off Ownership from Terraform to GitOps

Some organizations want to install a chart initially with Terraform and later hand management over to GitOps. Handover must be planned because both tools could write to resources during the transition.

Safe handoff procedure:

1. Identify the release and all Kubernetes objects created by the release.
2. Prepare equivalent manifests/Helm sources in the GitOps repository matching the current configuration.
3. Temporarily disable auto-sync or prune during validation if necessary.
4. Compare rendered manifests against currently running objects.
5. Choose the ownership transition window and an import/adopt procedure suited to the controller.
6. Remove Terraform's management of the release in a way that does not unintentionally uninstall resources.
7. Confirm GitOps recognizes the resources, sync/health stabilize, and no unwanted changes are proposed.
8. Update the ownership inventory and operational documentation.

Do not simply delete `helm_release` from HCL and apply if doing so causes the provider to uninstall the release. Likewise, do not let Terraform and GitOps reconcile concurrently for prolonged periods. With the Helm provider, review lifecycle, state, and uninstall/retain behavior of your active provider version before choosing the transfer method.

If there is no proven adoption workflow for a resource type or controller, plan a dedicated migration in a test environment before transitioning production.

## 9. Do Not Let Terraform and GitOps Manage the Same Helm Release

The two patterns below should be treated as mutually exclusive owner choices:

**Terraform owner**

```hcl
resource "helm_release" "payments" {
  name       = "payments"
  chart      = "payments"
  repository = var.chart_repository
  version    = var.chart_version
  namespace  = "payments"
}
```

**GitOps owner**

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments
  namespace: argocd
spec:
  source:
    repoURL: https://git.example.invalid/platform/apps.git
    path: charts/payments
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: payments
```

These are two alternative choices. If an Argo CD Application manages the `payments` chart, Terraform should not simultaneously declare `helm_release.payments`. If Terraform manages the release, GitOps should not manage the same chart or the child objects of that release.

In the example, `targetRevision: main` tracks the branch head and changes whenever new commits arrive. This is reasonable for continuous delivery if the branch is protected and every commit goes through review. When exact release reproducibility is required, use immutable release tags or approved commit SHAs; record the actual revision in sync evidence.

## 10. Clear Namespace Ownership

A Namespace is both a Kubernetes object and an organizational boundary commonly used for RBAC, quotas, and network policies. Pick an owner:

- Terraform creates foundational namespaces such as `argocd` or `observability`.
- Or GitOps creates application namespaces and manages all accompanying policies.
- If a namespace is created by Terraform, GitOps only deploys workloads inside it; do not re-declare the same namespace in the repository.
- If GitOps owns the namespace, Terraform only references its name/ID when configuring related infrastructure.

Avoid setting `create_namespace = true` across multiple Helm releases targeting the same namespace unless namespace lifecycle responsibility is clear. Uninstalling one release must not drop a shared namespace or shared data.

## 11. Managing CRDs and Custom Resources

A CRD defines a new API type; a custom resource (CR) is an object using that API. Many operator charts install CRDs and a controller, after which teams create CRs to configure the operator.

Example:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: externalsecrets.external-secrets.io
spec:
  group: external-secrets.io
  scope: Namespaced
  names:
    plural: externalsecrets
    singular: externalsecret
    kind: ExternalSecret
```

If Terraform/Helm installs the operator and GitOps creates CRs, establish ordering:

1. CRDs are installed and the API server registers the API.
2. The controller/operator starts and becomes healthy.
3. GitOps syncs custom resources afterward.

Do not let Terraform and GitOps co-manage a CRD. Upgrading or deleting a CRD can impact every custom resource of that kind. Before deleting a CRD, inventory CRs, back up necessary data, and understand Kubernetes cascade deletion behavior.

Some charts do not automatically upgrade CRDs during a Helm upgrade. Read chart documentation and CRD upgrade procedures; do not assume bumping the chart version updates CRDs.

## 12. Handling Dependency Order Between Terraform and GitOps

Terraform can guarantee ordering among resources in the same graph via references or `depends_on`. However, GitOps reconciliation happens asynchronously after apply finishes.

Example sequence:

```mermaid
flowchart TD
  A[Terraform creates network and cluster] --> B[Verify Kubernetes API ready]
  B --> C[Terraform installs GitOps controller]
  C --> D[Verify controller healthy]
  D --> E[Controller reads Git repository]
  E --> F[Sync CRDs and platform operators]
  F --> G[Sync applications depending on CRDs]
  G --> H[Health and sync verification]
```

Do not rely solely on Terraform resource ordering to conclude an application is ready. The pipeline must wait for controller and workload status against explicit health criteria.

If a single apply creates both the cluster and the controller immediately, the provider may error if the API is not ready. For large environments, split into stages or pipelines to provide clear checkpoints.

## 13. Avoiding Contention over Values and Manifests

Chart values can configure replica counts, images, resource requests, service types, ingresses, annotations, and many other attributes. If Terraform passes values to a Helm release while GitOps manages the same chart, each sync can overwrite attributes from a different source.

When Terraform owns Helm:

- Store values in version-controlled files.
- Pin chart versions.
- Review values diffs alongside HCL.
- Do not modify releases directly with `helm` CLI commands outside the pipeline.
- Explicitly document environment-supplied values and how secrets are protected.

When GitOps owns:

- Store values in the GitOps repository.
- Use reviewed commits or tags.
- Avoid direct edits via `kubectl edit` or `helm upgrade`.
- Use sealed/encrypted secrets or secret manager integrations per organizational standards.

Never use two values files across two different systems to drive the same release.

## 14. Managing Secrets in Helm and GitOps

Helm values, Kubernetes Secrets, and Terraform state can all contain sensitive data. The `sensitive` attribute in Terraform primarily masks values in certain outputs; it does not remove values from state.

Principles:

- Do not commit plaintext secrets into HCL, YAML values, or GitOps repositories.
- Use a secret manager and workload identity whenever possible.
- If secrets must be encrypted in Git, use an organization-approved mechanism with separate key management.
- Restrict read permissions on Terraform state and Helm release metadata.
- Do not print secrets in CI logs or rendered manifest artifacts.
- Explicitly define which controllers may read secrets and which namespaces may use them.

If Terraform creates a Secret for GitOps to read, Terraform owns that Secret. If External Secrets Operator creates a Secret from a secret manager, GitOps should manage the ExternalSecret/SecretStore and the operator creates the Secret by design. Do not let Terraform simultaneously declare the same Secret.

## 15. Managing RBAC and Controller Permissions

GitOps controllers typically need permission to read Git, read the Kubernetes API, and create/update objects in one or more namespaces. Cluster-wide `cluster-admin` permissions expand blast radius if a repository or controller is compromised.

Recommendations:

- Isolate controllers by trust boundary if needed.
- Restrict destination namespaces and clusters.
- Use least-privilege RBAC per resource/API group.
- Separate production sync permissions from development permissions.
- Protect repository credentials and webhook secrets.
- Audit log changes to Applications, sources, and sync operations.
- Review RBAC permissions generated by the controller's Helm chart.

Terraform manages IAM or cloud identities used to connect to the cluster; the GitOps controller uses an in-cluster service account/RBAC. These are two distinct permission layers and should be tracked separately.

## 16. Controlling Drift by Owner

Drift should be resolved in the system that owns the object:

| Object Owner | Where Drift Is Detected | How to Handle |
| --- | --- | --- |
| Terraform | Terraform refresh/plan | Review diff and apply approved HCL |
| Terraform + Helm provider | Terraform plan and Helm release state | Update chart/values through HCL |
| Argo CD | Application sync status and diff | Fix Git source or address unintended manual change |
| Flux | Kustomization/HelmRelease status | Fix Git source and let controller reconcile |

If GitOps automatically fixes an object manually altered by an operator, that is reconciliation working as designed. If Terraform also tracks the same object, the two systems can create a loop. The fix is correcting ownership boundaries, not merely adding `ignore_changes` to hide diffs.

## 17. Do Not Use `ignore_changes` to Mask Ownership Conflicts

Terraform's `lifecycle.ignore_changes` can be useful when an attribute is intentionally managed by an external system and that boundary is documented. However, using it broadly to ignore attributes modified by GitOps hides drift and prevents reviewers from knowing what Terraform still manages.

Before adding an ignore rule, answer:

- Which attributes does Terraform genuinely own?
- Which system is allowed to modify the ignored attribute?
- Who reviews that change?
- How are out-of-policy values detected?
- Can the entire object simply move to a single owner?

If two tools co-manage the same object, resolve ownership first. An ignore rule does not transfer ownership in state or in the controller.

## 18. Controlled Upgrades of Charts and Controllers

Upgrading a Helm chart can alter Deployments, Services, RBAC, CRDs, webhooks, or default values. The workflow should include:

1. Read release notes and migration guides.
2. Check chart version changes and chart dependencies.
3. Compare default values and values overrides.
4. Determine whether CRDs change.
5. Verify compatibility with the Kubernetes version.
6. Test in a staging/test cluster.
7. Review rendered manifests and policy checks.
8. Roll out by environment or small batch.
9. Verify health, sync status, and logs.
10. Record chart version, commit, and outcome.

If Terraform owns the release, upgrade via HCL/plan/apply. If GitOps owns it, update the chart version in the GitOps repository. Never update the same chart in both places.

## 19. Handling Rollbacks

Rollbacks depend on the owner:

- Terraform + Helm: roll back via Terraform by reverting the chart version/values to an approved version, or use `helm rollback` only if state and Terraform are synchronized afterward.
- Argo CD/Flux: revert the Git commit or pin back to the prior revision/chart version so the controller reconciles.
- Cluster infrastructure: roll back per provider resource and state, evaluating impact on nodes, networking, and workloads.

Do not run manual `helm rollback` on a Terraform-managed release without a state synchronization procedure. Do not manually edit a GitOps-managed resource expecting the edit to survive the next reconciliation.

Rollbacks do not always restore data. Database migrations, persistent volumes, and CRD schemas require separate backup/restore plans.

## 20. Teardown in Reverse Dependency Order

Destroying a cluster while a GitOps controller still manages workloads can prevent the pipeline from cleaning up or create ambiguous states. Before deleting:

1. Freeze new changes and define teardown scope.
2. Clean up GitOps-managed workloads or suspend reconciliation per procedure.
3. Verify persistent data and backups have been handled.
4. Remove platform operators and custom resources in dependency order.
5. Remove the GitOps controller once no workloads need management.
6. Remove bootstrap Helm releases per owner.
7. Lastly, destroy the cluster, node pools, and networking if approved.

Be especially careful with CRDs: deleting a CRD can wipe all custom resources of that kind. Do not assume uninstalling a Helm chart always retains or always deletes CRDs; behavior depends on the chart and how it is packaged.

## 21. Organizing the Deployment Pipeline

A pipeline can be divided into stages:

| Stage | Tasks | Required Evidence |
| --- | --- | --- |
| Infrastructure | Plan/apply network, IAM, cluster, node pools | Terraform plan, approval, state reference |
| Bootstrap | Install GitOps controller and configure Git access | Helm release version, controller health |
| GitOps sync | Controller syncs platform/apps from repository | Commit SHA, sync/health status |
| Verification | Verify workloads, CRDs, services, and policies | Test results, events, health checks |
| Teardown/rollback | Execute per ownership and dependencies | Change record, backups, operation logs |

The pipeline must wait for readiness between stages. A completed `terraform apply` does not mean GitOps has finished syncing every application.

## 22. Checks Before Onboarding an Application into GitOps

Before creating an Argo CD Application or Flux Kustomization/HelmRelease, check:

- Namespace and namespace owner are clear.
- Chart/repository source is trusted and version/revision is pinned.
- No Terraform Helm release manages the same chart.
- No Terraform Kubernetes resource duplicates manifests in Git.
- CRDs and controller dependencies are ready.
- Service account/RBAC has least privilege.
- Secret sources are defined.
- Sync, prune, and self-heal policies match the risk level.
- Health checks and rollback paths have been tested.

In particular, enabling `prune` can delete objects missing from the Git source. Before enabling it, verify the repository contains every object the controller is authorized to manage and no shared out-of-scope objects.

## 23. Example Ownership Inventory

A concise inventory helps teams review before applying:

| Resource or Release | Owner | Source of Truth | Notes |
| --- | --- | --- | --- |
| Managed Kubernetes cluster | Terraform | HCL and Terraform state | Cloud provider |
| Node group | Terraform | HCL and Terraform state | Capacity and instance types |
| Namespace `argocd` | Terraform bootstrap | HCL/Helm release | Do not re-declare in GitOps |
| Argo CD controller | Terraform + Helm | Helm chart version and values | Bootstrap owner |
| Namespace `payments` | GitOps | Git repository | Argo CD creates and manages |
| Deployment `payments-api` | GitOps | Git repository | No duplicate Terraform resource |
| ExternalSecret `payments-db` | GitOps | Git repository | Operator creates Kubernetes Secret |
| Secret `payments-db` | External Secrets Operator | Secret manager | Do not declare in Terraform |

The inventory is an operational document that must be updated whenever ownership changes. It does not replace state or controller status, yet it helps teams know where to fix drift.

## 24. Common Pitfalls

**Terraform and Argo CD both installing the same chart.** Both can update resources created by the chart. Pick one owner for the release.

**Terraform deleting the bootstrap Helm release while GitOps depends on it.** The controller can stop reconciling. Establish teardown order and ownership before destroy.

**Creating namespaces in multiple places.** Terraform, Helm, and GitOps can all create or delete namespaces. Assign a single owner.

**Creating CRs before CRDs are ready.** The API server does not yet recognize the new API, or the operator is not running yet. Separate stages and verify readiness.

**Enabling prune without verifying scope.** GitOps can delete objects absent from the repository. Review source and destination before enabling.

**Using `ignore_changes` to mask drift.** The ownership problem remains and important diffs are hidden. Fix the management boundary.

**Using Helm CLI to modify a Terraform-managed release.** Terraform state may not reflect the change. Apply changes through the designated owner or follow a clear sync workflow.

**Assuming `terraform apply` means applications are healthy.** GitOps sync and workload readiness happen asynchronously. Add a verification step.

## 25. Pre-Deployment Checklist

- [ ] Ownership inventory exists for cluster, namespaces, releases, and objects.
- [ ] Every Kubernetes object has a single declarative owner.
- [ ] Terraform manages foundational infrastructure and bootstrap within proper scope.
- [ ] Every Terraform-managed Helm release has chart version and values pinned.
- [ ] GitOps does not reinstall Helm releases owned by Terraform.
- [ ] GitOps repository does not declare objects managed by Terraform.
- [ ] Namespaces have clear owners and lifecycles.
- [ ] CRDs are installed prior to custom resources and have an upgrade plan.
- [ ] Secrets have clear sources and access controls.
- [ ] Controller RBAC follows least privilege.
- [ ] Sync/prune/self-heal policies have been reviewed.
- [ ] Drift is resolved in the system owning the object.
- [ ] Rollback and teardown follow dependency order.
- [ ] Pipeline includes readiness checks between Terraform and GitOps.
- [ ] Logs, commits, versions, and approvals exist for change traceability.

## 26. Self-Check Questions

1. How do Terraform, Helm, and GitOps differ in how they store and reconcile state?
2. Why should a Kubernetes object not have two declarative owners?
3. When should Terraform manage a Helm release?
4. When should Argo CD or Flux manage a chart?
5. How can Terraform bootstrap a GitOps controller?
6. What should be checked when handing off a Helm release to GitOps?
7. Why do namespaces and CRDs require dedicated ownership?
8. How should the order of CRDs, operators, and custom resources be organized?
9. Why does Terraform `depends_on` not prove that GitOps workloads are healthy?
10. Should drift be fixed in Terraform or GitOps?
11. Why does `ignore_changes` fail to resolve ownership contention?
12. In what order should cluster teardown proceed to avoid leaving orphaned resources or losing data?

When you can answer these questions, you can divide responsibilities between Terraform, Helm, and GitOps, bootstrap controllers in a controlled manner, prevent two systems from reconciling the same object, and execute upgrades, rollbacks, drift handling, and teardowns through the rightful owner.
