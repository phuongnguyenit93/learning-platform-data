# Splitting State or Execution Stages Along Reasonable Lifecycle Boundaries

When managing Kubernetes with Terraform, a single root module can contain many types of resources: foundational networking and IAM, clusters, node pools, namespaces, policies, Helm releases, CRDs, and workloads. Putting everything into one state allows direct references and deployment within a single dependency graph, yet it also means changing one part can lock, plan, or affect the entire state. Conversely, over-splitting increases the number of dependency contracts, pipelines, and operational steps requiring coordination.

Sound design starts from lifecycle boundaries: which resources are created, modified, handed off, and destroyed together; which team owns them; and which components require separate access permissions or deployment cadences. From there, decide whether to keep a single shared state, split into multiple independent states, or simply divide the pipeline into inspection and approval stages.

State is the unit storing mappings between configuration and real resources, as well as the scope for locking and plan/apply operations. An execution stage is a step in a deployment workflow. The two concepts are related but not synonymous: splitting stages in CI does not automatically create a state boundary; splitting state creates independent management units that require explicit contracts and deployment ordering.

## 1. Distinguishing State Boundaries from Execution Stages

| Concept | Meaning | Primary Impact |
|---|---|---|
| Single Terraform state | One set of resources managed with one root module/backend state | Shared plan scope, state lock, access permissions, and lifecycle operations |
| Multiple Terraform states | Resource sets managed independently, typically by separate root modules/backend keys | Can be deployed, authorized, locked, and recovered independently |
| Execution stage | A pipeline step such as validate, plan, policy, approve, apply, or smoke test | Controls ordering and gating conditions for the pipeline to proceed |
| Lifecycle phase | Operational phase of the system such as foundation, cluster, platform services, and workloads | Determines which components must exist before or after others |

For example, a pipeline may have validate, plan, approve, and apply stages while still using a single state. Conversely, a system may have three separate states for networking, cluster, and workloads, each with its own plan/apply pipeline.

Do not call a job `apply-platform` a separate state if that job still operates on the same backend key and root module. Likewise, do not treat multiple Terraform workspaces in the same backend as an automatic security or ownership boundary.

## 2. Choosing Boundaries by Lifecycle

A good boundary groups resources that tend to change and exist together. Questions to ask:

- Which resources are created and destroyed in the same change?
- Which components have a longer lifecycle than the workloads using them?
- Which team owns the configuration, cloud permissions, and incident response?
- Which components require different access permissions?
- Which resources must be deployed first so dependent providers or APIs are ready?
- Which components change frequently without requiring edits to the foundation?
- If an apply fails, what scope needs recovery or investigation?

For example, in a Kubernetes platform, a VPC/VNet and IAM may outlive multiple clusters; a cluster may outlive multiple workload versions; namespaces and Helm releases change along with applications. These groups have different lifecycles, owners, and change cadences, so they typically suit separate management boundaries.

## 3. Benefits of Splitting State in the Right Places

Splitting state can provide:

- **Smaller blast radius:** a plan/apply only affects the resources belonging to that state.
- **Lower lock contention:** networking pipelines do not wait on workload state locks when the two states are independent.
- **Clearer access permissions:** the platform team can manage the cluster; application teams only manage the workload state.
- **Independent lifecycles:** workloads can be upgraded or replaced without planning the entire foundation.
- **Focused recovery:** failures in a workload state have minimal impact on network management operations.
- **Appropriate deployment cadence:** stable foundational components do not re-run at the application release cadence.
- **Clear ownership:** each state has its own owner, backend key, approval workflow, and runbook.

However, every new state also adds backend configuration, access permissions, pipelines, output contracts, monitoring, and migration workflows. Only split when lifecycle, ownership, security, or operational benefits outweigh coordination costs.

## 4. When Should Resources Stay in One State?

Keeping resources in the same state usually makes sense when:

- They are always deployed and destroyed together.
- One team owns all the resources and shares the same permission set.
- Dependencies among them are dense and require direct references.
- Changes frequently occur in the same rollout.
- Total size and plan/apply duration remain within operational limits.
- There is no need to isolate blast radius or maintenance windows.

For instance, a small module creating a namespace, service account, role binding, and a few policies serving a single application can be managed in the same state. Splitting each resource into its own state would force the pipeline to coordinate many contracts without commensurate benefit.

A shared state is also suitable when resources need to be evaluated as one unified change. Terraform can construct the dependency graph among them and compute a plan in a single operation.

## 5. Signs to Consider Splitting State

| Sign | Why Consider Splitting |
|---|---|
| Resources have different lifecycles | Avoid deleting the cluster when only replacing workloads |
| Different owning teams | Separate permissions and responsibilities independently |
| Different cloud permissions | Reduce pipeline credential scope |
| Apply frequently hits lock contention | Separate groups that do not need to write to the same state |
| Plan is too large or slow | Reduce computation and review scope |
| Foundation rarely changes while workloads change constantly | Avoid re-running stable layers on every release |
| Separate upgrade/destroy order needed | Express lifecycle dependencies more clearly |
| Recovery requires a small blast radius | Limit the state needing investigation and recovery |

Do not use resource count as the sole criterion. A state with many resources that rarely change and share one owner can operate smoothly; a small state containing resources with differing permissions or lifecycles may still warrant splitting.

## 6. Common State Pattern for Kubernetes

One lifecycle-based division looks like:

~~~text
00-foundation state
  VPC/VNet, subnets, routing, IAM, KMS, shared DNS
          |
          v
10-cluster state
  Managed Kubernetes cluster, node pools, cluster identity
          |
          v
20-platform state
  Platform namespaces, CRDs, ingress, storage classes,
  policy controllers, metrics/logging agents
          |
          v
30-workloads state
  Application namespaces, Helm releases, Deployments,
  Services, ConfigMaps, and workload policies
~~~

This is an illustrative split, not a mandatory structure for every organization. Some platforms manage node pools together with the cluster; others separate node pools by autoscaling or ownership. Some CRDs must be installed before custom resources; two separate platform phases may be required so providers recognize new schemas.

What must hold is that the cluster exists and endpoint/credentials are ready before the Kubernetes or Helm provider manages resources inside the cluster. On teardown, workloads and dependent in-cluster components must be cleaned up before deleting the cluster.

## 7. Directory Layout by Root Module and State

Repositories can be organized into independent root modules:

~~~text
terraform/
  environments/
    production/
      foundation/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
      cluster/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
      platform/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
      workloads/
        main.tf
        variables.tf
        outputs.tf
        backend.tf
  modules/
    network/
    kubernetes-cluster/
    platform-addons/
    application/
~~~

The `modules` directory holds reusable modules; the directories under `environments` are root modules initialized and managed with separate states. Each root module has its own backend key or state identity, input contract, and pipeline.

Do not place the same resource address in two root modules intending for both to manage it. A resource should have one clear Terraform owner at any point in time.

## 8. Using Separate Backend Keys per State

With backends supporting distinct keys/paths, each root module must point to its own state identity. For example, backend configuration can use partial configuration:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

The pipeline initializes the backend with a dedicated config file:

~~~bash
terraform init -backend-config=backend-production.hcl
~~~

The backend config file can specify bucket, key, region, role, or other backend parameters depending on the provider. Example keys should indicate the environment and root module:

~~~text
production/foundation/terraform.tfstate
production/cluster/terraform.tfstate
production/platform/terraform.tfstate
production/workloads/terraform.tfstate
~~~

The values above are illustrative key names. Real backends must enable locking/versioning per service capabilities, encryption, least-privilege access, and appropriate backups. Do not store long-lived backend credentials in repositories.

Workspaces can be useful for distinguishing instances of the same configuration, yet they do not automatically establish IAM, retention, or lifecycle boundaries. When independent ownership and security isolation are required, distinct backend keys or separate backends express intent more clearly.

## 9. Designing Contracts Between States

When splitting states, direct references between resources are no longer available as within a single root module. Upstream states must export a stable interface, such as:

- VPC ID or subnet IDs.
- Cluster name, endpoint, and CA data.
- OIDC provider identity or role ARN.
- DNS zone ID or service endpoint.
- Secret/configuration object names containing connection details.

The contract should have stable output names, clear types, descriptions, versioning, and an owner. Export only data needed by consumers; do not export secrets if they can be referenced through a secret manager.

Example outputs for the cluster state:

~~~hcl
output "cluster_name" {
  value       = aws_eks_cluster.main.name
  description = "Kubernetes cluster name for the environment"
}

output "cluster_endpoint" {
  value       = aws_eks_cluster.main.endpoint
  description = "API endpoint of the cluster"
}
~~~

Consumer states must know which environment and cluster that contract belongs to. Do not read outputs from a default workspace or backend key if the pipeline could accidentally point to the wrong environment.

## 10. Referencing `terraform_remote_state` and Security Limits

You can use the `terraform_remote_state` data source to read outputs from another state:

~~~hcl
data "terraform_remote_state" "cluster" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "production/cluster/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
~~~

Consumers can reference outputs:

~~~hcl
locals {
  cluster_name = data.terraform_remote_state.cluster.outputs.cluster_name
}
~~~

Security note: to read outputs, consumers often require permission to read the entire state snapshot in the backend, not merely the referenced outputs. If a state contains sensitive data or consumer teams are not permitted to read the full state, publish contracts via Parameter Store, a secret/configuration manager, a service catalog, or an API with narrower access permissions.

Remote state also introduces operational dependencies: the producer state must be created first and outputs must remain compatible. If a producer renames or removes an output, consumers may fail to plan. Treat outputs as an API contract and change them using backward-compatible procedures.

## 11. Avoiding Circular Dependencies and Implicit Coupling

One state should not require outputs from another state while that other state simultaneously needs outputs back from the first. For instance, the cluster state needs subnet IDs from foundation, yet foundation references an endpoint created by the cluster to configure a network policy. That creates a pipeline-level dependency cycle even though Terraform does not see a single graph.

Solutions:

- Place foundational values in the longer-lived producer state.
- Split consumer configuration into a phase that runs after the producer.
- Use one-way contracts whenever possible.
- Store shared values in a configuration registry or independently managed inputs.
- Avoid reading workload outputs backward to determine foundation configuration.

If a genuine bidirectional dependency exists, consider merging the related resources into the same state or redesigning the interface. Do not build pipeline retry loops around a dependency cycle.

## 12. Distinguishing Splitting State from Splitting Pipeline Stages

Three common organizational patterns exist:

| Approach | When Appropriate | Limitations |
|---|---|---|
| One state, multiple pipeline gates | Separate validation, policy, review, and approval needed | Terraform still plans/applies the entire root module |
| One state, multiple applies via controlled config edits | Stepwise rollout needed while resources share owner/lifecycle | Each run creates a new plan; requires fresh review and approval |
| Multiple root modules/states by lifecycle | Independent ownership, permissions, locking, and lifecycles needed | Must orchestrate dependencies and contracts across states |

A pipeline may have foundation, cluster, platform, and workloads stages, and if each stage acts on its own root module/state, that is both execution sequencing and a state boundary. If every stage operates on the same root module/state, clarify why a single plan/apply cannot be used.

## 13. Terraform Dependency Graph Is Not a Pipeline Orchestrator

Within a single root module, Terraform automatically builds a dependency graph and executes operations in the required order, parallelizing independent resources. Attribute references create implicit dependencies; `depends_on` is used when a real dependency exists that references cannot express.

You do not need to break a pipeline into one job per resource merely to control ordering. Doing so discards the benefits of the graph and forces operators to maintain ordering manually.

When splitting root modules/states, Terraform does not see a graph across states. The pipeline must orchestrate producers before consumers and record metadata on the versions/outputs used.

## 14. Do Not Use `-target` as a Routine Staging Mechanism

`terraform apply -target=...` can be useful in certain recovery or special handling scenarios, but it is not a default tool for splitting a root module into multiple deployment phases.

Targeted plans can omit other changes in the same state, preventing reviewers from seeing the complete configuration outcome and making final state hard to explain. If you frequently need to target a group of resources, ask:

- Do the resources have independent lifecycles and ownership warranting a separate root module/state?
- Can you use module boundaries and pipeline gates while still applying the full root module?
- Can the rollout be expressed with configuration variables or explicit release steps?
- Is `-target` masking a dependency or an unsuitable state design?

If `-target` is unavoidable during recovery, document the reason, resource addresses, omitted scope, plan output, and a follow-up full plan.

## 15. Deployment Order Across States

When states have dependencies, explicit orchestration order is required:

1. Foundation: networking, IAM, encryption keys, and shared services.
2. Cluster: control plane, node pools, identity, and endpoint.
3. Platform: CRDs, controllers, ingress, storage classes, and observability agents.
4. Workloads: application namespaces, Helm releases, and application resources.

Consumer pipelines only start after the producer apply succeeds and readiness checks pass. The resource existing in producer state does not guarantee the API or service is ready; verify control plane status and endpoint reachability before running consumer providers.

Record the producer's commit SHA, state version, or run ID used by the consumer. This aids investigation if outputs change or a consumer pipeline re-runs after a cluster upgrade.

## 16. Destroy Order Must Reverse Dependencies

During teardown, destroy consumers before producers:

1. Workloads and Helm releases.
2. Custom resources depending on CRDs.
3. Platform controllers, ingress, storage add-ons, and policy agents.
4. Remaining namespaces or cluster-level components.
5. Cluster and node pools.
6. Networking, IAM, and shared foundation only when no other consumers remain.

Actual ordering must reflect the resource graph and each add-on's requirements. Do not delete the cluster before the workload state is cleaned up; once the cluster API is gone, the Kubernetes/Helm provider cannot connect to destroy internal resources.

A shared foundation may serve multiple clusters. Destroy it only after inventorying consumers across all environments and owners confirm it is no longer used.

## 17. CRDs and Custom Resources May Need Two Stages

In Kubernetes, a CRD registers a new API schema. Some providers or tools require API discovery/schemas to be ready before creating custom resources of the new kind. If CRDs and custom resources are installed in the same apply, dependency ordering alone may not refresh provider schemas in time.

A common workflow:

1. Install CRDs or the Helm chart providing CRDs.
2. Wait for the API server to recognize the new resource types.
3. Verify the discovery endpoint or readiness condition.
4. Create custom resources in the subsequent phase.

Two stages can live in the same state if the pipeline performs two controlled plan/apply runs with explicit per-step configuration; if lifecycles and ownership are independent, split root modules/states. Do not assume `depends_on` always solves provider schema discovery.

## 18. Choosing Boundaries by Ownership and Access Permissions

State boundaries provide an opportunity to scope permissions:

| State | Typical Owner | Typically Needed Permissions |
|---|---|---|
| Foundation | Cloud/platform team | Networking, IAM, KMS, and shared services |
| Cluster | Kubernetes/platform team | Managed cluster, node pools, and cluster identity |
| Platform add-ons | Platform operations | Kubernetes API, Helm, and platform namespaces |
| Workloads | Application team | Scoped namespaces and application resources |

Not every team needs read/write permissions across all states. Use backend IAM, per-environment roles, workload identities, and corresponding Kubernetes RBAC. Plan runners and apply runners can also hold different permissions.

When using remote state, remember that permission to read outputs may grant permission to read the entire state snapshot. For strict security boundaries, publish endpoints or identifiers through a contract system with narrower permissions.

## 19. Splitting State Does Not Eliminate Dependency Management

When keeping a single state, Terraform infers dependencies from direct references. When splitting, the pipeline and contracts take responsibility for:

- Running producers before consumers.
- Versioning outputs and preserving compatibility.
- Having consumers verify the target environment and resource identity.
- Assessing consumer impact when a producer changes outputs.
- Stopping consumers when a producer is rolled back or destroyed.
- Handling cases where producer apply succeeds but consumer fails.

Do not let a consumer read an unversioned output without knowing which run produced it. You can record state version, pipeline run ID, and commit SHA in deployment metadata.

## 20. Handling Failures Across Multi-State Deployments

A multi-state chain has no global transaction. Foundation can apply successfully, cluster apply can succeed, and platform add-ons can fail. In that case, do not automatically destroy foundation and cluster to roll back everything.

The runbook should:

1. Pause downstream consumer stages dependent on the failing component.
2. Identify which states applied successfully and their current state versions.
3. Keep stable producers intact if the system still requires them.
4. Investigate the state and resources of the failed stage.
5. Generate a fresh plan in the appropriate root module after remediation.
6. Verify contracts/outputs from producers.
7. Re-run policy, review, and approval for the new plan.
8. Resume from the failed stage once dependencies are ready.

If rollback is required, roll back intentionally per state and dependency. Destroying a producer state can render consumers inoperable or unable to clean up.

## 21. Moving Resources from One State to Another

Splitting an existing state must be treated as a migration, not merely moving HCL files. Controlled procedure:

1. Identify resource addresses, resource IDs, and source/destination states.
2. Freeze pipelines and manual operations that could write to either state.
3. Back up/version snapshots of both states.
4. Prepare the destination configuration and import mappings.
5. Import resources into the destination state using a supported mechanism such as an `import` block.
6. Verify the destination state manages the right resource IDs and the plan proposes no unintended creates/deletes.
7. Remove the resource mapping from the source state using supported state operations after the destination is verified.
8. Run separate plans on both source and destination; confirm no unexpected cloud deletions.
9. Record the ownership transfer timestamp and re-enable pipelines in order.

Example `import` block in the destination:

~~~hcl
import {
  to = aws_security_group.application
  id = "sg-0123456789abcdef0"
}
~~~

The ID in the example is illustrative. Use official import identifiers from the provider and real resources. During migration, prevent two pipelines from applying concurrently to the two states. `terraform state rm` only removes the mapping from the source state without deleting the cloud resource; understand this thoroughly before acting.

## 22. Managing Output Contracts and Compatible Changes

Outputs between states should be treated as an API:

- Use stable names with clear descriptions.
- Prefer outputting required IDs/endpoints rather than large whole objects.
- Do not rename or remove outputs before consumers are updated.
- Add new outputs first, migrate consumers, and only then remove old outputs.
- Clearly record the environment, region, and owner of the contract.
- Do not export secrets; reference a secret manager when needed.

When replacing a resource type or cluster, an output name may stay the same while its value changes. Consumers must re-verify endpoint, CA, roles, and identity to avoid connecting to the wrong cluster.

## 23. CI/CD per State

Each root module can have a pipeline:

~~~text
Detect changed root module
          |
          v
Format / validate / tests
          |
          v
Init exact backend and workspace
          |
          v
Create saved plan
          |
          v
Policy and cost checks
          |
          v
Review / protected approval
          |
          v
Apply approved plan
          |
          v
Readiness and output publication
~~~

An overall pipeline orchestrates the order foundation → cluster → platform → workloads. When only workloads change, the pipeline does not need to apply foundation if contracts and dependencies remain valid. When foundation outputs change, identify exactly which consumers need re-planning or redeployment.

Plan artifacts should be tied to commit, state identity, backend key, workspace, Terraform version, and checksum. The apply job uses the exact reviewed saved plan; if state becomes stale or source changes, generate a new plan and re-run policy and approval.

## 24. Distinguishing Source Changes from State Changes

A single module source can be used by many root modules. Modifying a module does not mean every state must apply simultaneously. Determine:

- Which root modules use that module version?
- Does the change alter the resource graph or provider schemas?
- Does it change input defaults or output contracts?
- Do plans differ across environments?
- Is rollout needed per environment group or canary?

Pin module versions or commit references so each root module deployment is reproducible. Do not point to a continuously moving module branch without tracking which state received which version.

## 25. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Approach |
|---|---|---|
| One state holding foundation, cluster, and all workloads | Large blast radius and lock contention | Split by lifecycle/ownership when benefits are clear |
| One state per resource | Too many contracts and pipelines | Group resources sharing owner/lifecycle |
| Using workspaces as a security boundary | Backend permissions may remain overly broad | Use separate IAM/backend keys when isolation is needed |
| Using `-target` as a routine stage | Plans omit the full desired state | Split root modules or run full plans |
| Two states managing the same resource | Drift and conflicting operations | Each resource has one Terraform owner |
| Bidirectional remote state cycles | Dependency cycles and hard-to-coordinate pipelines | One-way contracts or merge boundaries |
| Deleting cluster before workload state | Provider cannot connect to clean up | Destroy consumers before producers |
| Removing outputs without notice | Consumer plan/apply fails | Version and migrate contracts |
| Auto-rolling back all states when one stage fails | May destroy resources still needed | Recover per state and dependency |

## 26. Decision Example for a Kubernetes Platform

A team has one shared VPC serving three clusters. Each cluster has its own upgrade schedule; the platform team manages clusters and add-ons; application teams deploy Helm releases on independent schedules.

A suitable design can include:

- One foundation state for VPC, subnets, shared IAM, and KMS.
- One cluster state per cluster for independent upgrades and recovery.
- One platform state for shared add-ons within each cluster.
- Separate workload states per application or application group with a shared owner.

Foundation publishes subnet IDs and role identities via contract. Each cluster state reads that contract and publishes its cluster endpoint/name. Each platform state waits for cluster readiness and installs CRDs/controllers. Workload states only run after required namespaces and APIs are ready.

If an application changes an image or replica count, only the corresponding workload state needs plan/apply. If a Kubernetes version upgrade is needed, the cluster state is reviewed and applied first; afterward, platform add-ons and workload compatibility are verified per the upgrade plan.

When decommissioning one cluster, clean up its workload and platform states first, then destroy the cluster state. Foundation is cleaned up only once all three clusters and any other consumers have stopped using it.

## 27. State Boundary Selection Checklist

- [ ] Do the resources share the same creation, upgrade, and destruction lifecycle?
- [ ] Do they share the same owner and permission scope?
- [ ] Do they need independent blast radius, locking, or deployment schedules?
- [ ] Can dependencies among resources be expressed via stable contracts?
- [ ] Does splitting state introduce circular dependencies or unwieldy coupling?
- [ ] Is each shared resource managed by a single state?
- [ ] Are deployment order and teardown order clearly defined?
- [ ] Have backend keys, locking, versioning, and IAM been designed?
- [ ] Do output contracts avoid secrets and restrict read permissions?
- [ ] Are migration, recovery, and ownership-transfer runbooks in place?

## 28. Execution Stage Design Checklist

- [ ] Clearly distinguish CI stages from state identities.
- [ ] Validate and static checks run before planning.
- [ ] Policy/cost checks evaluate the exact saved plan to be applied.
- [ ] Approvals are bound to the exact commit, environment, and artifact.
- [ ] Producer stages run before consumer stages.
- [ ] Readiness checks confirm API/services are ready before running downstream providers.
- [ ] `-target` is not used as a routine staging mechanism.
- [ ] Apply failures have a runbook to resume from verified state.
- [ ] Teardown executes in reverse dependency order.
- [ ] Evidence exists of which producer versions/outputs consumers used.

## 29. Best Practices

Choose state boundaries based on lifecycle, ownership, access permissions, change cadence, and blast radius. Keep resources that are always managed and destroyed together in one state; separate foundation, clusters, platform add-ons, and workloads when they require independent lifecycles or permissions. Every resource has one state owner.

Use execution stages to gate validation, planning, policy, approval, apply, and readiness. Across multiple states, design one-way output contracts, orchestrate producers before consumers, and tear down in reverse order. Do not use workspaces or `-target` as substitutes for a cleanly designed ownership boundary.

During migration, back up states, freeze writers, import, and verify the destination before removing mappings from the source. When a stage fails, recover based on applied state and real dependencies rather than automatically rolling back the entire system. This design keeps Terraform management of Kubernetes well-scoped, independently deployable, and resilient to operate.
