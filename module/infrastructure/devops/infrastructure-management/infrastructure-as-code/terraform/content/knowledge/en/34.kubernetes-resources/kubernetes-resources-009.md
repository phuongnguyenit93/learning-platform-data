# Evaluating When to Delegate Continuous Management to Specialized Controllers

Terraform describes the desired state of infrastructure and generates plans to bring resources to their declared configuration. Kubernetes controllers handle a different kind of work: they continuously observe cluster state, compare it against desired state, and take action to maintain or restore that state. When managing Kubernetes with Terraform, you must decide what belongs to Terraform and what should be delegated to specialized controllers.

Terraform is well-suited for provisioning foundations, initial configurations, and resources with relatively clear lifecycles such as clusters, node pools, namespaces, foundational RBAC, storage classes, or installing controllers. Workloads requiring autoscaling, self-healing, rollout orchestration, replica management, or continuous domain operations generally fit Kubernetes controllers such as the Deployment controller, StatefulSet controller, HPA, Cluster Autoscaler, operators, or GitOps controllers.

Delegation requires clear boundaries. If Terraform and a controller both try to manage a field or write to the same resource, they can continuously overwrite each other, generate noisy plans, or destabilize the system. Sound design establishes a single owner per resource and per field group, defines handoff procedures, verifies post-handoff status, and protects the lifecycle of CRDs, custom resources, and related data.

After this lesson, learners will be able to:

- Explain the reconciliation loop of a Kubernetes controller.
- Distinguish a Terraform apply run from continuous state adjustment by a controller.
- Evaluate which resources should be managed by Terraform and which should be delegated to controllers.
- Recognize the roles of Deployment, StatefulSet, DaemonSet, Job, HPA, Cluster Autoscaler, operators, and GitOps controllers.
- Design ownership boundaries between Terraform, Kubernetes controllers, and GitOps.
- Avoid conflicts with field ownership, server-side apply, and `ignore_changes`.
- Install controllers, CRDs, and custom resources in the right dependency order.
- Hand off Terraform-managed resources to a controller without accidentally deleting workloads.
- Test reconciliation, health, drift, deletion, and rollbacks.

## 1. Two Ways of Maintaining Desired State

Terraform and Kubernetes controllers both follow a declarative model, but their operating cycles differ.

Terraform typically runs on demand from a CLI, CI/CD, VCS, or API trigger. Within a run, Terraform reads configuration, state, and provider data, generates a plan, and performs an apply if approved. Once the run finishes, Terraform does not continuously run to fix every external change; a subsequent run is needed to detect and remediate drift.

A Kubernetes controller runs as a long-lived component inside the cluster. The controller watches relevant objects via the API server, receives events or performs periodic resyncs, compares current state with `spec`, and updates resources to achieve desired state. When a Pod fails or replica counts change, the controller can act without needing a new Terraform pipeline run.

| Characteristic | Terraform | Kubernetes Controller |
| --- | --- | --- |
| Cycle | Run-based: plan/apply. | Continuous via reconciliation loop. |
| Source of desire | HCL, variables, modules, and state. | Kubernetes API objects, CRs, or declarative sources watched by the controller. |
| Reaction to runtime failures | Usually requires a subsequent run or external trigger. | Can self-correct upon detecting state divergence. |
| Common scope | Infrastructure, platform, bootstrap, and orchestrated lifecycle configs. | Replicas, rollouts, scheduling, autoscaling, and continuous operational logic. |
| Evidence | Plans, apply results, state, and run history. | Object status, events, controller logs, and metrics. |
| Key risks | Stale plans, drift, state ownership, and unintended replacements. | Failing reconcile loops, overly broad permissions, conflicting configs, and controller outages. |

There is no rule stating Terraform only manages cloud infrastructure or controllers only manage applications. Terraform can create Kubernetes objects; controllers can manage infrastructure through operators. Pick the owner based on lifecycle and the behavior that must be maintained.

## 2. The Kubernetes Reconciliation Loop

A controller typically executes the following steps:

1. Watch relevant objects or events.
2. Read desired state from `spec` or a custom resource.
3. Read actual state from the Kubernetes API or external systems.
4. Compare the two states.
5. Take actions needed to reduce differences.
6. Update status, events, or conditions.
7. Continue observing to process subsequent changes.

```mermaid
flowchart TD
    A[Desired state in Kubernetes API] --> C[Controller observes object]
    B[Actual cluster state] --> C
    C --> D{States match?}
    D -- Yes --> E[Report healthy status]
    D -- No --> F[Reconcile resources]
    F --> G[Update actual state]
    G --> H[Update status / emit events]
    H --> C
    E --> C
```

For example, a Deployment declares `replicas: 3`. The Deployment controller watches ReplicaSets and Pods. If a Pod is deleted or a node fails, the controller creates a replacement Pod to maintain the desired replica count. Terraform does not need to re-run just to create a replacement Pod because that responsibility belongs to the controller.

### Desired State and Status

Kubernetes objects generally separate:

- `spec`: desired state or configuration set by users/controllers.
- `status`: observed state, typically updated by controllers.

Terraform should avoid trying to write `status` managed by controllers. Placing `status` or controller-generated fields into declarative configuration can cause continuous diffs or ownership conflicts.

### Reconciliation Does Not Always Succeed

A controller can fail to reach desired state due to insufficient quotas, failed image pulls, insufficient node resources, broken webhooks, unavailable external APIs, or missing RBAC permissions. The reconciliation loop keeps retrying with backoff or custom logic; it does not guarantee convergence if external conditions prevent it.

Therefore, monitor controller health, conditions, events, logs, and metrics. Merely seeing an object exist does not prove the controller is operating properly.

## 3. When Should You Delegate to Specialized Controllers?

Consider delegating continuous management to a controller when a workload must react to runtime changes, maintain invariants, or execute recurring operational workflows.

Good indicators:

- Replicas must be maintained when Pods or nodes fail.
- Workloads need batched rollouts, health checks, and rollbacks.
- Replica counts must scale with CPU, memory, or custom metrics.
- Node capacity must adjust dynamically to Pod scheduling demand.
- Resources involve complex domain relationships and must generate multiple dependent objects.
- Configuration needs continuous synchronization from Git or another desired source.
- The system needs self-healing after unexpected changes.
- A specialized API provides a better lifecycle controller than manually managing many low-level objects.

Terraform is generally a better fit when:

- Resources change infrequently and have a clear lifecycle.
- Changes require review, approval, and release-based auditing.
- Resources serve as foundational or bootstrap dependencies for controllers.
- Continuous automated adjustment is not a workload requirement.
- The team wants controlled change via plan/apply rather than letting a controller immediately alter state upon observing divergence.

### Decision Matrix

| Question | Favors Terraform | Favors Controller |
| --- | --- | --- |
| Does state need continuous correction as runtime changes? | No. | Yes. |
| Are changes batched into releases and approvals? | Yes. | Possible, though the controller handles post-release state. |
| Is Pod/replica self-healing needed? | Do not write loops in Terraform. | Yes. |
| Is there domain-specific logic orchestrating multiple resources? | Only bootstrap or initial inputs. | Specialized operator fits well. |
| Is there a Git source needing continuous sync? | Terraform can handle bootstrap. | GitOps controller manages workloads afterward. |
| Is the resource a cluster, node pool, or foundational permission? | Usually appropriate. | Certain operators can manage these if cleanly designed. |

This is a decision guide, not a rigid classification. Both can be used together as long as ownership boundaries do not overlap.

## 4. Common Kubernetes Controllers

| Controller | Primary Responsibility | Why It Suits Continuous Management |
| --- | --- | --- |
| Deployment controller | Maintains ReplicaSets and Pod counts for stateless apps; supports rollouts. | Replaces failed Pods and orchestrates rollouts per strategy. |
| StatefulSet controller | Maintains Pods with stable identities and ordered create/delete. | Manages identity, ordinals, and volume claim templates. |
| DaemonSet controller | Ensures Pods run on eligible nodes. | Automatically updates Pods as nodes are added or removed. |
| Job controller | Ensures configured task executions complete. | Tracks completions, retries, and job Pods. |
| CronJob controller | Creates Jobs on a schedule. | Manages schedules and history retention policies. |
| HPA controller | Adjusts replicas based on metrics. | Reacts to runtime load changes. |
| Cluster Autoscaler | Adjusts node capacity based on unschedulable Pods and utilization. | Reacts to cluster capacity demands. |
| Operator | Manages applications/services via domain-specific APIs. | Executes complex lifecycles like databases, backups, or upgrades. |
| GitOps controller | Syncs resources from Git or declarative sources. | Continuously detects and reconciles drift against desired source. |

Controllers may be built into Kubernetes or installed as extensions. Operators and GitOps controllers usually add custom CRDs/APIs, RBAC, and specialized operational logic.

## 5. Example: Delegating Replica Count to HPA

Suppose an API workload requires a minimum of 2 Pods and can scale up to 10 Pods when CPU utilization is high. Terraform can create the Deployment and HPA, but once HPA is active, the HPA controller must own the replica count.

The Deployment can be created with Terraform:

```hcl
resource "kubernetes_deployment_v1" "api" {
  metadata {
    name      = "orders-api"
    namespace = "orders"
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "orders-api"
      }
    }

    template {
      metadata {
        labels = {
          app = "orders-api"
        }
      }

      spec {
        container {
          name  = "api"
          image = var.api_image

          resources {
            requests = {
              cpu    = "250m"
              memory = "256Mi"
            }
          }
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [spec[0].replicas]
  }
}
```

The HPA is declared separately:

```hcl
resource "kubernetes_horizontal_pod_autoscaler_v2" "api" {
  metadata {
    name      = "orders-api"
    namespace = "orders"
  }

  spec {
    min_replicas = 2
    max_replicas = 10

    scale_target_ref {
      api_version = "apps/v1"
      kind        = "Deployment"
      name        = kubernetes_deployment_v1.api.metadata[0].name
    }

    metric {
      type = "Resource"

      resource {
        name = "cpu"

        target {
          type                = "Utilization"
          average_utilization = 70
        }
      }
    }
  }
}
```

In this example, Terraform creates the Deployment and the HPA object. The HPA controller reads metrics and updates the Deployment scale between 2 and 10 replicas. `ignore_changes` illustrates preventing Terraform from continually resetting the replica count back to the initial value after HPA adjusts it.

Nested attribute paths in `ignore_changes` depend on the Kubernetes provider schema and active version. Check your pinned provider version. If the provider supports omitting management of the `replicas` field from the outset, prefer that approach. Never use `ignore_changes = all` to mask all drift.

### Operational Prerequisites for HPA

- Metrics API or metrics adapter must be operational.
- Containers must declare appropriate CPU/memory requests when using utilization targets.
- The cluster must have enough node capacity or a suitable autoscaler.
- Min/max replicas must align with budgets and service capacity.
- Readiness/liveness probes and rollout strategies must be configured.
- Scaling events and saturation must be observable.

If HPA lacks metrics or workloads lack proper resource requests, autoscaling may not work as intended even though `terraform apply` succeeded.

## 6. Example: Terraform Installs Operator, Operator Manages Custom Resources

An operator typically supplies CRDs to describe domain objects, then runs a controller to create and maintain related Kubernetes objects or external resources.

Database operator example:

```text
Terraform
  ├── creates namespace database-system
  ├── installs database operator and CRDs
  └── creates Database custom resource (or hands CR off to GitOps)

Database operator
  ├── watches Database custom resource
  ├── creates StatefulSet/Service/Secret per contract
  ├── orchestrates backups and failover
  └── updates status/conditions
```

Terraform can install the operator with Helm:

```hcl
resource "kubernetes_namespace_v1" "database_system" {
  metadata {
    name = "database-system"
  }
}

resource "helm_release" "database_operator" {
  name       = "database-operator"
  repository = var.operator_chart_repository
  chart      = "database-operator"
  version    = var.operator_chart_version
  namespace  = kubernetes_namespace_v1.database_system.metadata[0].name

  wait    = true
  timeout = 600
}
```

Once CRDs are installed and the API server recognizes the schema, the custom resource can be created with an appropriate manifest:

```hcl
resource "kubernetes_manifest" "orders_database" {
  manifest = {
    apiVersion = "database.example.io/v1"
    kind       = "Database"

    metadata = {
      name      = "orders"
      namespace = "orders"
    }

    spec = {
      replicas = 3
      storage = {
        size = "100Gi"
      }
      backup = {
        enabled = true
      }
    }
  }
}
```

This is a hypothetical CRD illustration; real API names, kinds, and schemas must come from the documentation of the operator in use.

### Note on CRD and Custom Resource Ordering

`depends_on` can express ordering between a Helm release and a custom resource, yet some providers need to read CRD schemas at plan time. If the CRD does not yet exist in the API server, Terraform may fail to plan `kubernetes_manifest` even when a dependency is declared.

A safe deployment pattern splits bootstrapping into two stages:

1. Install CRDs and the operator; wait for the API server to accept the CRDs and the controller to become ready.
2. Create custom resources after schemas are discoverable.

You can use separate workspaces/modules or separate pipeline stages for the two phases. Do not assume `depends_on` always solves discovery-time dependencies.

### Operators Own Child Resources

Once a custom resource is created, the operator may generate StatefulSets, Services, PVCs, Secrets, or other objects. If the operator owns those child resources, do not re-declare those same objects in Terraform. Terraform should manage the custom resource at the API level exposed by the operator, while the operator handles implementation details.

## 7. Example: GitOps Controller Managing Workloads

A GitOps controller such as Argo CD or Flux continuously compares state in Git with cluster state. Once an approved change lands in the repository, the controller syncs manifests/Helm/Kustomize according to policy.

A common boundary:

| Component | Recommended Owner |
| --- | --- |
| Cluster, node pools, networking, and foundational identity | Terraform or cloud platform automation. |
| Foundational namespaces, bootstrap RBAC, and installing GitOps controller | Terraform/platform bootstrap. |
| Application Deployments, Services, ConfigMaps, and workload policies | GitOps controller. |
| Replica counts adjusted by HPA | HPA controller. |
| Custom resources defined by operators | GitOps or Terraform creates CRs; operator manages child resources. |

If Terraform and Argo CD both manage a Deployment, the two systems can continuously modify the manifest from two different desired sources. One can undo the other's changes, or `terraform plan` will continuously report diffs.

### Bootstrapping GitOps

Terraform can install the GitOps controller and create a root application/bootstrap object pointing to the platform repository. From that point onward, the GitOps controller manages workloads within the designated repo/path scope.

Clearly identify which bootstrap objects remain under Terraform. Do not let Terraform continue managing child applications spawned by GitOps once ownership has been handed over.

### Prune and Deletion Policy

GitOps controllers can be configured to automatically delete resources when manifests are removed from source. Before enabling prune, identify which resources hold persistent data, which have finalizers, and who holds permission to delete. Deleting a file in Git can translate into deleting real production workloads.

## 8. Ownership Boundaries Between Terraform and Controllers

A core rule is that every important resource or field must have a clear owner. Ownership can be divided at the resource or field level, though the more writers acting on the same field, the harder outcomes become to predict.

Example assignment:

| Resource/Field | Owner | What Does Terraform Do? |
| --- | --- | --- |
| Managed Kubernetes cluster | Terraform/cloud platform | Create, configure, and upgrade per release. |
| Node pools | Terraform or cluster autoscaler integration by design | Manage pool config; avoid conflicting with autoscaler. |
| Foundational namespaces | Terraform | Create and manage foundational labels/annotations. |
| Deployment image/version | GitOps or Terraform, pick one | Never manage the same manifest concurrently. |
| Deployment replica count | HPA | Do not continuously overwrite HPA-adjusted values. |
| Pod instances | Deployment/StatefulSet/DaemonSet controller | Never manage individual Pods with Terraform. |
| Database custom resource | Terraform or GitOps | Create CR and manage input spec if chosen as owner. |
| Operator-generated StatefulSet/Service/PVC | Operator | Never re-declare child resources. |
| CRDs and operator releases | Terraform/platform bootstrap | Install, upgrade, and manage versions per lifecycle. |

### Field-Level Ownership

A resource can have different actors managing different fields. For instance, Terraform manages a Deployment's image, ports, and labels; HPA manages `replicas`; Kubernetes controllers update `status`. This requires provider support for appropriate field-level ownership and testing after every provider/controller upgrade.

If fields cannot be safely divided, transfer ownership of the entire resource to a single system. Avoid having two sources write the entire object `spec`.

## 9. Avoiding Conflicts Between Terraform and Controllers

Common symptoms of conflict:

- `terraform plan` continuously wants to change a field just updated by a controller.
- A controller continuously reverts a field applied by Terraform.
- GitOps reports `OutOfSync` even though the Terraform run succeeded.
- HPA scales up, yet the next Terraform apply resets replicas to the old count.
- An operator overwrites a Service/StatefulSet defined by a custom resource.
- Terraform destroys a child resource that the operator still needs.

### How to Resolve

1. Identify which actor truly needs control over the field/resource.
2. Pick a single authoritative owner.
3. Narrow Terraform configuration to what belongs to Terraform's responsibility.
4. Align controller/GitOps configuration with the same ownership contract.
5. Use server-side apply field ownership if appropriate for the API/provider.
6. Use `ignore_changes` only for explicitly handed-off fields.
7. Inspect plans, managed fields, controller events, and GitOps diffs after changes.

### `ignore_changes` Is Not a Cure-All for Conflicts

`ignore_changes` tells Terraform to ignore certain changes while planning. It does not disable controllers, does not transfer ownership in the Kubernetes API, and does not guarantee the controller holds valid permissions to manage that field.

If using `ignore_changes`, document:

- Which fields are ignored.
- Which controller is the owner.
- Who is responsible for verifying runtime values.
- How to detect if the controller stops working.
- How to transfer ownership back if the controller is removed.

Never use `ignore_changes = all` to get a green plan while ownership remains unclear.

## 10. Server-Side Apply and Field Ownership

Kubernetes server-side apply tracks field ownership in `metadata.managedFields`. A field manager sends apply requests for the fields it owns. If another manager tries to write a field already owned by someone else, the API server can return a conflict unless the caller forces ownership with appropriate authority and intent.

This surfaces conflicts instead of letting two systems silently overwrite one another. However, not all Terraform providers/resources use server-side apply in the same manner. Read provider documentation, check `field_manager` if supported by the resource, and verify behavior in a test cluster.

### Field Conflict Example

- `terraform apply` sets `spec.replicas = 3`.
- HPA controller adjusts `spec.replicas = 6` based on metrics.
- Next Terraform run attempts to reset it to 3.
- HPA scales it back to 6.

The result can be noisy plans or scaling oscillation. The solution is designating HPA as owner of `replicas` and configuring Terraform not to write that field after handoff.

### Managed Fields Do Not Replace Ownership Design

`managedFields` is helpful evidence of field managers, yet an object can still be managed inconsistently if multiple managers are granted permission to write the same field or configured to force conflicts. Review sources of truth, RBAC, and controller behavior together.

## 11. CRDs and Custom Resources Need Separate Lifecycles

A CRD extends the Kubernetes API with a new object type. An operator typically installs the CRD and its corresponding controller. A custom resource (CR) is an instance of that API type.

A typical dependency chain:

1. Namespace/operator prerequisites.
2. CRD registered in the API server.
3. Controller deployment ready with RBAC.
4. Custom resource created.
5. Operator reconciles and creates child resources.
6. Status/conditions report results.

On deletion, the reverse order usually needs attention: handle custom resources and data first, then remove the controller/CRD. Deleting a CRD while custom resources remain can lose API data or leave controllers unable to process finalizers.

### Finalizers and Deletion

Operators can add finalizers to finish cleanup before Kubernetes deletes a custom resource. If the controller is removed before processing finalizers, objects can remain stuck in `Terminating` state.

Before destroying an operator:

- Check for remaining custom resources.
- Identify external data that must be retained.
- Confirm necessary backups and exports.
- Wait for finalizers to complete per the operator's workflow.
- Remove CRDs only after all CRs and retention requirements are handled.

Do not manually strip finalizers just so `terraform destroy` finishes without understanding the cleanup that the finalizer protects.

## 12. Choosing Controllers by Workload Need

| Need | Suitable Mechanism | What Terraform Typically Manages |
| --- | --- | --- |
| Maintain stateless Pod counts and rollouts | Deployment controller | Deployment spec or workload install per chosen ownership. |
| Maintain identity and volumes for stateful workloads | StatefulSet controller | StatefulSet/CR inputs and foundational storage classes. |
| Run a Pod on every node | DaemonSet controller | DaemonSet spec or Helm/GitOps packaging. |
| Scale replicas by metrics | HPA | HPA object, metrics infrastructure, and workload baseline. |
| Add/remove nodes by scheduling demand | Cluster Autoscaler or node autoscaling service | Cluster/node pools and IAM/network prerequisites. |
| Domain-specific database backup/restore | Database operator | Operator, CRDs, policies, and custom resource inputs. |
| Sync workloads from Git | Argo CD/Flux | Bootstrap controller and repository access permissions. |
| Automated certificate issuance | cert-manager | Install controller, issuer prerequisites, and RBAC. |
| Inject secrets from external vault | External Secrets Operator or CSI driver | Install controller, identity, and secret store access. |

Specialized controllers must be evaluated for maturity, support lifecycle, upgradeability, backup/restore, RBAC, and observability. Do not install an operator merely because a CRD exists; establish an operational owner and runbook.

## 13. Terraform Manages Foundation, Controllers Manage Workloads

A common architecture has Terraform provisioning the foundation and installing controllers, while controllers take responsibility for workload runtime.

```mermaid
flowchart TD
    T[Terraform root module] --> C[Managed Kubernetes cluster]
    T --> N[Namespaces / RBAC / storage classes]
    T --> G[Install GitOps controller]
    T --> O[Install operators and CRDs]
    G --> W[Application manifests from Git]
    O --> R[Custom resources]
    W --> D[Deployment / Service / Config]
    D --> H[Deployment and HPA controllers]
    R --> S[Operator-managed StatefulSet / PVC / Service]
```

In this model:

- Terraform manages the cloud cluster, networking, node pools, and bootstrap dependencies.
- Terraform may create foundational namespaces, RBAC, and storage classes.
- Terraform installs the GitOps controller or operators at pinned versions.
- The GitOps controller manages workload manifests in the repository.
- HPA adjusts replicas based on metrics.
- Operators manage child resources per custom resource contracts.

Critically, do not allow Terraform to keep managing the same workload manifests once GitOps has taken ownership.

## 14. Handing Off Resources from Terraform to a Controller

Transferring ownership requires planning because Terraform state holds mappings between resource addresses and remote objects. If you delete a resource block from HCL while state still tracks it, the plan may propose destroying the object. If the controller starts managing it before Terraform stops writing, the two sides can conflict.

A safe handoff process:

1. **Inventory:** identify resource addresses, Kubernetes object identities, fields, and dependencies.
2. **Choose the new owner:** which controller/GitOps tool will manage the object or field?
3. **Align desired state:** put manifests/specs matching current state into the controller's source.
4. **Verify RBAC and field ownership:** confirm the controller has permissions and will not overwrite out-of-scope fields.
5. **Prepare a change window:** ensure backups/exports and a rollback plan exist.
6. **Execute handoff:** follow an adoption/import mechanism or stop Terraform from tracking the mapping without deleting the remote object.
7. **Enable reconciliation:** the controller begins managing the object.
8. **Verify:** the object is not recreated unexpectedly, the controller is healthy, and status meets requirements.
9. **Check Terraform plan:** Terraform no longer proposes changes to the handed-off object.
10. **Record ownership:** resource/field, owner, timestamp, and accountable person.

### Stopping Terraform Management Does Not Mean Deleting the Object

If you need to remove a resource from Terraform state while keeping the Kubernetes object for a controller to adopt, use an appropriate state handoff procedure. `terraform state rm` removes the mapping from state without calling the API to delete the object; however, this is a sensitive operation requiring confirmation of exact addresses and remote objects first. Simply deleting the block from HCL without addressing state will generally cause Terraform to propose destroying it.

Do not run `terraform state rm` as a default step for every controller. Some providers/controllers provide dedicated adoption workflows; prefer supported methods and document the post-handoff owner.

### Handing Off One Field Instead of the Entire Object

If only transferring the replica count to HPA, you can retain Terraform ownership of remaining fields and drop management of `replicas` using a provider-supported approach. Inspect managed fields and run a plan after handoff to confirm Terraform no longer overwrites HPA's values.

## 15. Managing Drift When Controllers Are Present

When controllers operate, runtime state changes frequently. Not every difference between HCL and a live object is drift that Terraform should fix.

Classification:

- **Expected controller change:** HPA adjusts replica count, Deployment controller manages Pods/ReplicaSets, an operator updates `status`.
- **Unexpected manual change:** a user edits a field out of band, or another controller overwrites outside its ownership.
- **Terraform-owned drift:** a Terraform-owned field was altered outside Terraform.
- **Controller health issue:** the controller is not reconciling, causing actual state to diverge from desired state.
- **Schema/provider normalization:** the provider and API server normalize values differently.

Before applying a plan to remediate a difference, identify the field owner. If HPA owns `replicas`, do not apply to reset `replicas` to its initial value. If Terraform owns a namespace label and the label was edited manually, Terraform may need to reconcile after verifying change policy.

### Do Not Use One Plan Alone to Judge All Drift

`terraform plan` shows how the provider views differences on resources Terraform manages. Controller status/events show the reconciliation process. GitOps diffs show differences between Git and the cluster. Each tool observes a different layer; combine them to diagnose root causes.

## 16. Observing Controllers and Confirming Convergence

After delegating ownership, verify the controller actually works.

Sources of evidence:

- `status.conditions` on custom resources or workloads.
- Kubernetes events related to reconciliation, scheduling, rollouts, and failures.
- Controller logs and metrics.
- Deployment/StatefulSet available/ready replicas.
- HPA current/desired metrics and scaling conditions.
- GitOps sync/health status.
- Operator-specific status, observed generation, and reconciliation errors.
- Child resources created by the controller and owner references.

### `observedGeneration`

Some controllers record `status.observedGeneration` to indicate which spec generation has been processed. If `metadata.generation` remains greater than `status.observedGeneration` for an extended period, the controller may not have processed the new configuration yet or may be failing. Exact interpretation depends on the controller; not every controller implements this field identically.

### Health Is Not Just a Running Pod

A controller Pod can be `Running` yet fail to reconcile due to missing RBAC, broken webhooks, unreachable API dependencies, or a backed-up queue. Check readiness, logs, events, metrics, and the status of resources the controller manages.

## 17. Controller RBAC and Security Boundaries

Controllers often need read/write access to Kubernetes resources. An operator might request cluster-wide permissions, yet you should not grant `cluster-admin` by default if it only manages one namespace or one API group.

Review permissions:

- Which resources does the controller need to watch/list/get?
- Which resources does the controller need to create/update/patch/delete?
- Are cluster-scoped permissions necessary, or is a namespaced Role sufficient?
- Does it need permission to read Secrets? If so, which namespaces and secret types?
- Which external identities can its service account impersonate or access?
- Could an admission webhook block requests from other workloads?
- Could the controller delete resources or data outside its scope?

Terraform can manage Roles, RoleBindings, ServiceAccounts, and prerequisites. When installing a chart/operator, inspect the RBAC generated by the chart and disable unnecessary permissions via supported configuration options.

### Controllers Hold Production Modification Authority

A misconfigured or compromised controller can continuously reconcile and modify/delete resources. Pin versions, verify image provenance, restrict network egress, protect webhooks, track upgrades, and maintain a permission revocation process.

## 18. Versioning and Upgrading Controllers/CRDs

Controllers and CRDs have independent schemas/lifecycles. Upgrades can alter:

- CRD schemas and validation.
- Conversion webhooks and stored versions.
- RBAC requirements.
- Default values or reconciliation behavior.
- API versions of custom resources.
- How controllers migrate status or external data.

Before upgrading:

1. Read compatibility matrices and upgrade guides.
2. Check CRD versions and stored versions.
3. Back up/export custom resources and external cluster data.
4. Test upgrades on staging.
5. Verify conversion webhooks and RBAC.
6. Check controller health and reconciliation after upgrading.
7. Only then promote to production.

Terraform can pin Helm chart versions and manage the controller rollout, yet it does not automatically prove custom resources migrated safely. Test according to the operator's procedures.

## 19. Deletion Order and Data Protection

When removing a controller/operator, deletion ordering is critical. If a controller manages databases or storage, removing the controller/CRD first can leave custom resources and finalizers unprocessed.

Reference order:

1. Stop creating new custom resources.
2. Identify remaining custom resources and data that must be retained.
3. Back up/export data per application procedures.
4. Delete or migrate custom resources per operator guidance.
5. Wait for finalizers and cleanup to finish.
6. Verify external resources were retained/deleted according to policy.
7. Uninstall the controller release.
8. Remove CRDs only after no managed CRs remain and retention is handled.

Do not assume `terraform destroy` knows the proper domain ordering for every operator. The Terraform graph only knows dependencies expressed in configuration; external finalizers and asynchronous cleanup may require dedicated verification steps.

## 20. Testing Controller Handoffs

Test configuration, reconciliation, and failure behavior alike.

| Test Type | Objective | Evidence |
| --- | --- | --- |
| Static validation | HCL, Helm values, and manifests are valid. | `fmt`/validate/schema checks. |
| Plan review | Terraform only changes resources under its ownership. | Plan shows no unintended destroys/replacements. |
| Controller installation | CRDs, deployments, RBAC, and webhooks are ready. | CRD `Established`, Pods ready, webhooks healthy. |
| Reconciliation test | Controller reaches desired state. | Conditions, observed generation, child resources. |
| Self-healing test | Delete a Pod or alter runtime in a controlled manner. | Controller restores desired state. |
| Conflict test | Change fields delegated to the controller. | Terraform does not overwrite; controller reconciles properly. |
| Negative RBAC test | Controller cannot access out-of-scope resources. | Out-of-scope API requests are denied. |
| Upgrade test | CRDs/controllers upgrade safely. | Stored versions, conversion, and workload health. |
| Deletion test | Finalizers and data retention behave properly. | Cleanup records and data retained per policy. |

### Test on Staging Before Production

Never test an ownership handoff directly in production for the first time. Use a staging cluster with the same Kubernetes/provider/controller versions and a representative workload. Verify plans both before and after enabling the controller.

## 21. Scenarios Where Terraform Should Remain Owner

Not every resource in Kubernetes needs a specialized controller. Terraform can continue managing:

- Foundational namespaces and labels/annotations changing per release.
- `ResourceQuota` and `LimitRange` managed by the platform team.
- Bootstrap RBAC and service accounts for foundational components.
- `StorageClass` or cluster-level configurations that change infrequently.
- Helm releases installing controllers/operators.
- Input custom resources if their lifecycle tracks releases and no other controller writes that `spec`.
- Configuration resources with clear ownership that do not need runtime reconciliation.

If Terraform manages a static ConfigMap or rarely changing policy, adding a controller only increases operational overhead. Choose a controller when reconciliation benefits outweigh installation, security, upgrade, and observability costs.

## 22. Scenarios Where Specialized Controllers Should Take Ownership

Delegate to a controller when you need:

- Replica maintenance and workload self-healing.
- Autoscaling based on metrics or scheduling demand.
- Continuous rollouts with health criteria.
- Orchestrating databases, message brokers, or services with complex stateful lifecycles.
- Backups/restores and failover per domain-specific policies.
- Syncing workloads from Git under a GitOps model.
- Event-driven issuance of certificates, external secrets, or storage attachments.
- Managing resources whose state changes rapidly and requires fast reactions.

Prerequisites before delegating:

- The controller is actively maintained and has operational documentation.
- RBAC/network permissions can be scoped down.
- Observability and alerting are in place.
- Upgrade/rollback procedures exist.
- An owner is accountable when reconciliation fails.
- Backup/restore and deletion handling exist.
- Ownership boundaries with Terraform/GitOps are clearly documented.

## 23. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Terraform keeps resetting replicas | Terraform and HPA both write `spec.replicas`. | Transfer `replicas` ownership to HPA and configure the provider not to write that field. |
| GitOps keeps reporting `OutOfSync` | Terraform and GitOps both manage an object or field. | Pick one owner; stop the other writer via controlled handoff. |
| Operator does not create child resources | CRD/controller not ready, missing RBAC, or invalid CR spec. | Check CRDs, events, controller logs, and conditions. |
| Terraform cannot plan custom resource | CRD was not discoverable at plan time. | Split CRD/operator bootstrap and CR creation into two stages. |
| Custom resource stuck `Terminating` | Finalizer not processed by controller. | Restore controller/permissions and follow runbook before touching finalizers. |
| Deleting operator breaks data management | Controller/CRD removed before handling CRs and backups. | Restore deletion order, backup, and retention process. |
| Controller Pod `Running` yet not reconciling | RBAC, webhook, API dependency, or queue failure. | Inspect logs, metrics, events, and controller conditions. |
| Terraform plan shows many status diffs | Provider attempts to manage controller-updated fields. | Separate spec/status ownership and check provider schema. |
| `ignore_changes` hides critical changes | Overly broad ignore list or lacking an owner. | Narrow ignore list, document owner, and monitor the field. |
| HPA does not scale | Missing Metrics API, improper requests, or faulty metric query. | Check HPA conditions, metrics, and resource requests. |
| Cluster Autoscaler does not add nodes | Quotas, node group limits, scheduling constraints, or cloud permissions. | Check unschedulable Pods, autoscaler logs, and node pool config. |
| Controller upgrade breaks CR compatibility | CRD schema/conversion or stored version changed. | Check compatibility, back up, and test upgrade on staging. |

## 24. Ownership Decision and Handoff Workflow

1. **Describe the need:** does the resource require continuous maintenance, self-healing, autoscaling, or syncing?
2. **Evaluate the controller:** maturity, support, security, upgrades, backups, and observability.
3. **Define ownership:** resource owners and field owners across Terraform, controllers, and GitOps.
4. **Check dependencies:** cluster, namespace, CRDs, webhooks, RBAC, and network access.
5. **Prepare manifests:** the controller's desired state must reflect reviewed state.
6. **Plan the handoff:** adoption/import, state mapping, rollout, and rollback.
7. **Install the controller:** pin version, restrict permissions, and verify readiness.
8. **Hand off objects/fields:** prevent concurrent writers; preserve needed resources and data.
9. **Verify reconciliation:** conditions, events, logs, metrics, and child resources.
10. **Verify Terraform plan:** no diffs remain outside Terraform's scope.
11. **Test failure modes:** self-healing, controller restarts, RBAC denials, and deletion.
12. **Record ownership:** owner, fields, desired source, runbook, and escalation path.
13. **Monitor:** alert on reconciliation failures, drift, and controller health.

## 25. Review Checklist

**Choosing a controller**

- Is continuous reconciliation or runtime reactivity needed?
- Is the controller maintained, supported, and backed by a compatibility matrix?
- Do benefits outweigh operational and security overhead?

**Ownership**

- Do Terraform, GitOps, and controllers have clear owners for every resource/field?
- Is any resource managed concurrently by two systems?
- Is `ignore_changes` scoped to exact fields with a replacement owner?
- Are `spec` and `status` properly separated?

**Bootstrap and lifecycle**

- Are CRDs ready before custom resources are created?
- Are operator/GitOps versions pinned?
- Are RBAC and network permissions least privilege?
- Are finalizers, deletion order, and data retention defined?
- Are backup and rollback plans in place?

**Operations**

- Are controller health, conditions, events, logs, and metrics observed?
- Have self-healing and negative RBAC been tested?
- Is `terraform plan` stable after handoff?
- Does a CRD/controller upgrade procedure exist?
- Is there an owner and runbook when reconciliation fails?

## Conclusion

Terraform excels at managing foundations and changes orchestrated through plan/apply. Kubernetes controllers excel at work requiring continuous state observation and adjustment such as replicas, rollouts, autoscaling, GitOps, and domain-specific operator lifecycles. Delegate to a controller when the workload genuinely needs reconciliation, the controller is trustworthy, and the organization can operate it. Most importantly, establish one clear owner for every resource and field, install CRDs/controllers in proper order, hand off without accidentally deleting objects, and verify both reconciliation and Terraform plans afterward. Clear ownership boundaries let Terraform and Kubernetes controllers complement each other instead of continuously overwriting each other.
