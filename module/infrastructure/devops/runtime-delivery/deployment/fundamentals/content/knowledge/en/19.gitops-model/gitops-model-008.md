# Boundaries Between GitOps, CI/CD, and Infrastructure Provisioning Tools

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a deployment platform typically combines three groups of mechanisms: CI/CD pipelines, GitOps controllers, and infrastructure provisioning tools. They are related yet solve different problems. CI/CD validates changes and builds, verifies, and moves artifacts across release stages. GitOps uses desired state stored in Git to synchronize workloads with the running environment. Infrastructure as Code (IaC) tools create and manage platform resources such as networks, clusters, node pools, databases, and IAM.

When boundaries are unclear, multiple tools can modify the same resource. A pipeline might update a Deployment directly while a GitOps controller also manages that Deployment; Terraform might create a resource that a GitOps controller re-applies; manual edits may get overwritten by a controller. The result is unpredictable state, persistent drift, and difficulty determining where to fix issues during incidents.

This lesson clarifies the responsibilities and ownership of each component, the handoff from pipelines to GitOps controllers, separating sources of truth for infrastructure and workload resources, and coordinating bootstrapping, security, drift detection, and recovery.

After this lesson, learners will be able to:

- Distinguish CI/CD, GitOps, and IaC by purpose and execution mechanism.
- Identify the source of truth and owner for each group of resources.
- Design the flow from source code to artifacts, Git configuration, and runtime environments.
- Explain the role of the GitOps controller in pulling, reconciling, and health assessment.
- Separate IaC-managed resources from GitOps-managed resources.
- Avoid conflicts when multiple controllers or pipelines modify the same resource.
- Handle drift, secrets, policies, rollbacks, and failures at the right layer of responsibility.

## 1. Three Models Solving Three Different Problems

**CI/CD** automates integrating, testing, packaging, and moving changes through release stages. Continuous Integration focuses on verifying code changes; Continuous Delivery or Continuous Deployment automates delivering changes to target environments according to defined policies.

**GitOps** is an operating model where the system's desired state is declared in a version-controlled repository. A controller in the target environment watches the declarative source, compares desired state against actual state, and continuously reconciles differences.

**Infrastructure as Code (IaC)** describes infrastructure resources using version-controlled configuration that can be applied repeatably. IaC tools typically manage cloud or platform resource lifecycles through provider APIs and dedicated state.

| Model | Primary question | Typical inputs | Outcomes |
|---|---|---|---|
| CI | Are code changes valid and packageable? | Source code, dependencies, tests | Verified artifact |
| CD pipeline | Which artifact promotes to which environment? | Artifact, release policies, approvals | Release request or deployment config change |
| GitOps | What state should runtime be in, and how is it maintained? | Manifests, Helm values, Kustomize overlays in Git | Workloads reconciled in the cluster |
| IaC | What infrastructure must exist so workloads can run? | Declarative infrastructure, variables, providers | Networks, clusters, databases, IAM, and platform resources |

These models complement one another. GitOps does not replace CI; GitOps controllers usually do not build applications. IaC does not replace GitOps; IaC can provision a cluster without necessarily managing every Deployment inside it. CI/CD does not strictly require GitOps; some systems use pipelines that push directly into environments. GitOps is one way to structure CD around desired state and reconciliation.

## 2. Why Are Clear Responsibility Boundaries Needed?

Each control system needs a single source of truth and a clear scope of owned resources. If two systems manage the same resource, they can continuously overwrite each other's changes.

For instance, Terraform creates a Kubernetes Deployment with 3 replicas. Later, a GitOps controller applies a manifest setting replicas to 5. If Terraform continues reconciling or applies from old state, it may force replicas back to 3. Conversely, the GitOps controller may return replicas to 5 on the next sync cycle. Both tools operate correctly per their own configurations, yet the overall system never reaches a stable state.

Clear boundaries help:

- Know where to make desired changes.
- Identify which tool is responsible for reconciliation.
- Avoid two controllers owning the same resource.
- Reduce permissions required on CI runners and pipelines.
- Know where to inspect audits, plans, diffs, and change histories.
- Choose the right recovery mechanism when deployments fail.

A helpful rule is **each resource has one owner controlling its desired state**. Multiple systems can still read, observe, or inspect the same resource; what to avoid is multiple systems applying modifications to the same configuration slice without a clearly designed ownership mechanism.

## 3. Responsibility Matrix Across CI/CD, GitOps, and IaC

A common division in Kubernetes platforms:

| Task or resource | Primary owner | Role of other systems |
|---|---|---|
| Source code and tests | Git repository and CI | GitOps does not build source |
| Container images or packages | Artifact registry | CI builds; GitOps references digests |
| Security scans and provenance | CI/security pipeline | GitOps deploys only approved artifacts |
| VPCs, subnets, firewalls, IAM | IaC | GitOps uses provisioned endpoints and identities |
| Kubernetes clusters and node pools | IaC or cloud platform team | GitOps is bootstrapped once the cluster is ready |
| Namespaces, Deployments, Services, HPAs | GitOps | CI updates desired state via Git |
| Helm releases or Kustomize overlays | GitOps, if designated owner | CI validates and opens PRs updating versions |
| Database schema migrations | Migration pipeline or designated workflow | IaC provisions the database; GitOps deploys compatible apps |
| Secret values | Secret manager | GitOps can manage `ExternalSecret` or references |
| Admission policies | Platform/security policy owner | CI checks early; cluster enforces at admission |

This table is a reference model. Organizations can choose differently, provided ownership is explicitly documented for every resource. For example, if a team manages a Helm release using Terraform, the GitOps controller must not simultaneously manage that same Helm release.

## 4. End-to-End Flow from Source Code to Runtime

A combined architecture typically has two coordinated flows. The infrastructure flow builds the foundation; the application flow produces artifacts and requests GitOps to deploy them.

~~~mermaid
flowchart TD
    A["Source code and IaC repositories"] --> B["CI: test, scan, build"]
    B --> C["Artifact registry: image digest and provenance"]
    C --> D["PR updates environment config repository"]
    D --> E["Review, policy, and approval"]
    E --> F["Merge desired state into Git"]
    F --> G["GitOps controller pulls repository"]
    G --> H["Reconcile Kubernetes API"]
    H --> I["Workload rollout and health checks"]
    J["IaC plan and approval"] --> K["IaC apply"]
    K --> L["Network, IAM, cluster, node pools, database"]
    L --> M["Bootstrap GitOps controller"]
    M --> G
~~~

The infrastructure flow can run before applications are deployed or evolve independently as needed. The application flow does not need cloud admin privileges if the GitOps controller already holds permissions to synchronize workloads in the cluster.

A commit to the config repository only indicates that desired state changed. It does not prove the workload is running successfully. Track reconciliation status, rollouts, readiness, and subsequent business checks.

## 5. CI Responsibilities: Verification and Artifact Creation

CI typically starts when source code changes. It runs tests, linting, dependency checks, vulnerability scans, builds, and packaging.

Common responsibilities:

- Validate source code and dependencies.
- Run unit, integration, and contract tests.
- Build images or packages.
- Tag versions and produce immutable digests.
- Scan artifacts and generate SBOMs or provenance when required.
- Sign artifacts or generate attestations per policy.
- Push artifacts to a registry.
- Store build and test results linked to the commit.

CI should build artifacts once and promote the exact same artifact through staging and production. GitOps manifests should reference specific digests or policy-approved immutable identifiers. If manifests use only overridable tags, runtime may pull content different from the tested artifact.

In GitOps, CI typically does not need permission to update production Kubernetes directly. It can open pull requests updating versions in the config repository. The GitOps controller reads merged changes and performs reconciliation.

## 6. CD Pipeline Responsibilities and Handoff Point

The CD pipeline orchestrates delivering verified artifacts to environments. When using GitOps, the handoff point is usually a controlled change in the repository holding desired state.

A pipeline can:

1. Receive the artifact digest from CI.
2. Verify test, scan, and provenance results.
3. Select the target environment per release policy.
4. Update manifests, Helm values, or Kustomize overlays with the new digest.
5. Open a pull request with release metadata and a change summary.
6. Wait for review or approval if required by policy.
7. Merge the change into a protected branch.
8. Monitor GitOps controller reconciliation and verify the rollout.

The key distinction is that the pipeline does not necessarily call `apply` against the cluster. It updates desired state in Git; the controller in the target environment performs synchronization.

For environments not using GitOps, the CD pipeline may push directly via deployment APIs or release tools. When migrating to GitOps, remove or restrict direct write paths so two mechanisms do not control the same resource.

## 7. GitOps Controller Responsibilities

The GitOps controller runs inside or near the target environment. It holds read access to configured repositories and apply permissions for resources within its management scope.

A typical reconciliation cycle:

1. Watch commits or poll the repository periodically.
2. Fetch manifests and render templates/overlays.
3. Compare desired state against live state.
4. Determine which resources to create, update, or delete per policy.
5. Submit changes to the Kubernetes API.
6. Observe resource status and perform health assessments.
7. Report `Synced`/`OutOfSync`, `Healthy`/`Degraded`, or equivalent statuses.
8. Repeat to handle drift or new changes.

GitOps controllers commonly follow a pull model: the cluster proactively fetches configuration from Git. This reduces the need to expose cluster access to external CI runners, though the controller still needs protection because it holds permissions to alter resources within its granted scope.

Scope the controller by repository, path, namespace, and resource kind. A controller managing one application in its own namespace should not hold cluster-wide admin privileges by default unless needed.

## 8. Infrastructure Provisioning Tool Responsibilities

IaC tools manage the lifecycle of foundational resources through declarative configuration, such as:

- VPCs, subnets, route tables, and firewalls.
- IAM roles, policies, and workload identity bindings.
- Kubernetes clusters, node groups, and autoscaling configurations.
- Managed databases, storage, backups, and encryption keys.
- DNS zones, load balancers, and certificates.
- Registries, network endpoints, and platform services.

With Terraform or OpenTofu, state maps resources in configuration to real resources. State backends, locking, and plan/apply workflows must be managed carefully. Pulumi or other tools have their own state and lifecycle mechanics.

IaC pipelines typically include validate, plan, review, approval, and apply stages. Changes with broad blast radius—such as deleting subnets, databases, or IAM policies—require dedicated gates and recovery plans.

IaC does not need to own every resource inside the cluster. If IaC provisions clusters and node pools, GitOps can own Deployments, Services, and internal applications. Clearly delineate both cloud resources and Kubernetes resources so no two state managers manage the same object.

## 9. Defining the Source of Truth for Each Resource

The source of truth is the authoritative store of desired state. Live state is the actual state of the resource at observation time. Reconciliation brings live state toward desired state according to policy.

An ownership map should document:

| Resource | Source of truth | Reconciler/apply mechanism | Approver |
|---|---|---|---|
| VPCs and subnets | IaC repository | IaC provider | Cloud/platform owner |
| Clusters and node pools | IaC repository | IaC provider | Platform owner |
| In-cluster namespaces and policies | GitOps config repository | GitOps controller | Platform/security owner |
| App Deployments and Services | Environment config repository | GitOps controller | Service owner |
| Image digests | Artifact registry + release metadata | CI builds, GitOps references | Release policy |
| Secret values | Secret manager | Secret controller or runtime integration | Secret owner |
| Database schemas | Migration history/repository | Migration runner | Data owner |
| Cloud resources managed by Crossplane | Kubernetes custom resources in Git | GitOps controller and Crossplane | Platform owner |

If a resource is managed via Crossplane, GitOps can manage the custom resource declaring desired state while the Crossplane controller provisions the external cloud resource. In this model, explicitly state which layer owns the custom resource and which manages the external resource to avoid adding another IaC tool over the same resource.

Do not list owners by team name alone. Specify exact repositories, paths, controllers, policies, and change procedures.

## 10. Boundaries Between Cloud Resources and In-Cluster Resources

A common split is having IaC provision the foundation outside the cluster while GitOps manages workloads and configurations inside the cluster.

| Resource | Typically managed by IaC | Typically managed by GitOps |
|---|---:|---:|
| Cloud account/project, VPC, subnet | Yes | No |
| Managed Kubernetes control plane | Yes | No |
| Node pools and VM scale groups | Yes | No |
| IAM roles for cluster or workloads | Yes | Manage bindings only if explicitly assigned |
| Namespaces and ResourceQuotas | Possibly | Possibly |
| Deployments, StatefulSets, DaemonSets | No | Yes |
| Services, Ingresses, NetworkPolicies | No | Yes |
| HPAs, PDBs, ConfigMaps | No | Yes |
| CRDs and operators | Possibly bootstrapped | Possibly managed post-bootstrap |
| Managed databases | Yes | Apps only reference them |
| Schema migrations | No | Dedicated migration workflow |

Overlapping areas such as namespaces, CRDs, Helm releases, and IAM bindings must be agreed upon explicitly. If IaC creates a CRD or operator for bootstrapping and later transfers ownership to GitOps, perform a controlled handoff. Never let two controllers apply the same manifest on different cycles.

## 11. Platform Bootstrapping and Dependency Ordering

A GitOps controller needs a sufficiently ready environment to run. Therefore, the cluster and foundational resources must be provisioned before GitOps can manage all workloads.

A possible bootstrap sequence:

1. IaC creates networking, IAM, cluster, node pools, and baseline storage.
2. Provision repository access and identity for the GitOps controller.
3. Install the GitOps controller using the designated bootstrap mechanism.
4. Register repositories, projects, namespaces, and reconciliation scopes.
5. GitOps manages in-cluster platform components such as ingress controllers, metrics, policy agents, and external secret controllers.
6. GitOps manages application workloads.
7. IaC continues managing cloud resources within its scope.

Bootstrapping needs a recovery plan in case the controller is deleted or the cluster is rebuilt. Information needed to restore the controller must reside in a traceable procedure rather than relying on an individual workstation or undocumented manual steps.

Cluster version, CNI, CSI, admission controller, or node pool changes can affect the GitOps controller itself. Define upgrade order and how to maintain control-plane reconciliation during platform changes.

## 12. Repository Organization and Cross-Environment Promotion

There are multiple ways to structure repositories:

- **Application repository:** source code, Dockerfile, tests, and build configuration.
- **Infrastructure repository:** IaC modules and configuration for networking, clusters, databases, IAM.
- **Environment/config repository:** manifests or overlays describing application desired state per environment.
- **Platform repository:** controller, operator, policy, and shared component configurations.

You can use a monorepo or multiple repositories. What matters is clear access permissions and ownership, reviewed production changes, and controllers reading only their designated paths.

Illustrative layout:

~~~text
application/
  src/
  tests/
  build/

infrastructure/
  modules/
  environments/
    staging/
    production/

environment-config/
  apps/
    checkout-api/
      base/
      overlays/
        staging/
        production/
~~~

Promotion should carry the same artifact digest across environments. CI can open a PR updating the digest in staging; once staging passes checks, another PR updates that digest in production. Never rebuild a different image simply because the target environment differs.

Kustomize overlays or Helm values separate environment configuration. Avoid duplicating entire manifests into independent copies that easily drift apart. Sensitive values should be referenced from a secret manager rather than stored in plaintext in repositories.

## 13. Managing Secrets and Identities Across Components

Each component needs its own identity:

- CI runners need permissions to read source, write artifacts, and open configuration PRs.
- IaC pipelines need permissions to provision cloud resources within a defined scope.
- GitOps controllers need permissions to read repositories and apply resources inside the cluster.
- Secret controllers need permissions to read specific secret paths from the secret manager.
- Application workloads need workload identities for the APIs they call.

Never share a single administrative credential across CI, IaC, and GitOps. Separating identities lets you attribute actions to specific components and limits blast radius if one component is compromised.

Secrets can be supplied using External Secrets Operator, a CSI driver, SOPS, or equivalent mechanisms. If encrypting in Git, manage decryption keys and access controls separately. Never commit plaintext secrets or long-lived tokens into manifests.

GitOps controllers should hold only the permissions needed for their managed resources. A controller managing an application in its own namespace does not need permissions to create IAM roles or edit cluster-wide network policies if those belong to the platform team.

## 14. Policies and Pre-Change Checks

Policies can be checked at multiple layers:

- CI validates manifest schemas, YAML, Helm templates, and Kustomize builds.
- CI runs policy-as-code to detect mutable image tags, privileged containers, or missing resource limits.
- Pull requests require reviews from relevant owners.
- IaC plans are inspected to catch unintended resource deletions or high-impact edits.
- Admission controllers check resources when submitted to the Kubernetes API.
- Runtime policies monitor for drift or non-compliant configurations.

These check layers complement each other. CI catches errors early, yet admission policies remain necessary to protect the cluster because resources can arrive from other sources. The GitOps controller should not be the sole gate validating what is allowed to run.

Maintain separate policies for IaC and workloads. For example, cloud policies may prohibit public database endpoints; Kubernetes policies may prohibit privileged containers or require signed images.

## 15. Drift and Reconciliation

Drift is the difference between desired state in the source of truth and live state. Drift can stem from manual actions, other controllers, cloud provider updates, or partial apply failures.

In GitOps, the controller can detect and auto-correct drift if self-heal is enabled. This means a manual edit on the cluster may be overwritten on the next reconcile cycle. This is intended behavior when Git is the source of truth, though it can surprise operators who misunderstand ownership.

With IaC, drift detection typically relies on refresh or plan to compare state against the provider. Do not run `apply` immediately upon seeing drift before understanding the cause; a resource may have changed unintentionally or source configuration may not yet reflect an approved change.

Drift handling workflow:

1. Identify the resource and its owning controller.
2. Compare desired state, live state, and change history.
3. Determine whether the change is legitimate, an emergency, or out of policy.
4. If legitimate, update the source of truth via a PR or IaC change.
5. If illegitimate, let the right controller reconcile back to desired state.
6. Record audits and verify post-reconcile state.

In break-glass scenarios, operators may need direct edits to mitigate incidents. Afterward, record the change in the source of truth or revert temporary edits. Otherwise, the controller may revert the system to its prior state or operators will be unable to reproduce the state post-incident.

## 16. Distinguishing Sync Status from Application Health

A GitOps controller may report manifests as synced while the application still malfunctions. For example, a Deployment is applied yet Pods are not Ready; Pods are Ready yet database connections fail; a Service exists yet traffic does not reach healthy backends.

Distinguish:

- **Synced:** live resources match desired state per controller mechanics.
- **Healthy:** resources meet health conditions evaluated by the controller or platform.
- **Application verified:** smoke tests, SLIs, and business checks confirm proper operation.
- **Release accepted:** responsible people or policies accept the release.

A release workflow should monitor both GitOps status and post-deployment checks. CI/CD can wait for the controller to report sync, then run smoke tests or synthetic transactions. Results should link to commits, digests, and deployment IDs.

## 17. Handling Failures and Rollbacks at the Right Layer

When a deployment fails, identify the failing layer before altering state.

| Failure | Handling layer | Appropriate action |
|---|---|---|
| Unit/integration tests fail | CI | Stop build or promotion |
| Artifact scan fails | CI/security | Block publishing or release |
| IaC plan deletes unexpected resources | IaC | Halt approval/apply and review the plan |
| IaC apply partially fails | IaC | Inspect state and actual resources before proceeding |
| GitOps fails to render manifests | GitOps config | Fix source manifests/values |
| Controller cannot apply | GitOps/platform | Check RBAC, APIs, dependencies, and controller health |
| Pod rollout fails | Workload release | Revert desired state or select a stable artifact |
| Incompatible schema migration | Data/release workflow | Halt rollout, evaluate roll-forward or data recovery |
| Cloud network or cluster outage | IaC/platform | Restore infrastructure per dedicated plan and runbook |

Git rollback usually means reverting a commit or returning desired state to a previous digest/config revision. The controller then reconciles the cluster to the restored Git state. However, reverting manifests does not automatically reverse database migrations, sent messages, processed payments, or deleted cloud resources.

Do not treat reverse Terraform apply as a generic rollback button. Some infrastructure changes replace resources, lose data, or disrupt services. Evaluate state, backups, dependencies, and dedicated recovery plans.

## 18. Example: Deploying Checkout API on Kubernetes

An organization runs Checkout API on Kubernetes. Cloud infrastructure and clusters are managed via IaC; application workloads are managed via GitOps.

**Foundation provisioning:** IaC creates the VPC, subnets, cluster, node pools, IAM roles, database, and secret manager integration. The IaC pipeline runs plan, review, and apply per policy.

**Bootstrap:** the platform team installs the GitOps controller and configures repositories and namespace permissions. The controller receives read access to `environment-config` and management permissions in the `checkout` namespace.

**Build:** a developer merges code into the application repository. CI runs tests, scans, builds the image, signs the artifact, and pushes the image digest to the registry.

**Staging promotion:** the CD pipeline opens a PR updating the image digest in the staging overlay. After review, the commit merges. The GitOps controller detects the commit, renders manifests, and reconciles the Deployment, Service, HPA, and NetworkPolicy. Smoke tests verify checkout works.

**Production promotion:** the pipeline opens a PR updating the same digest in the production overlay. Production approval follows policy. After merging, the GitOps controller rolls out the new version and reports sync/health status.

**Infrastructure changes:** if Checkout API needs extra database capacity or subnets, changes happen in the IaC repository with a separate plan. Once infrastructure is ready, workloads adopt the new endpoint or capacity via GitOps configuration.

**Incidents:** if new Pods fail readiness, the team checks GitOps status and workload events. If the new image is buggy, the team reverts the config commit to a stable digest and verifies controller reconciliation. If the fault lies in database migrations or network infrastructure, it is handled via the corresponding data or IaC runbook.

This example preserves separate sources of truth for cloud infrastructure, artifacts, and workload configuration. Each layer has matching review processes, identities, and recovery mechanisms.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| CI both builds and applies directly to production clusters | Runners need broad privileges and create write paths bypassing GitOps | Let CI build artifacts and open desired-state PRs |
| Terraform and GitOps both manage the same Deployment | Two controllers overwrite each other | Designate one owner per resource |
| GitOps controller has unrestricted `cluster-admin` | A misconfiguration can affect the whole cluster | Scope RBAC by project/namespace/resource |
| Using mutable image tags | Runtime may run an artifact different from the tested one | Pin immutable digests |
| Committing plaintext secrets into config repos | Secrets leak through Git history | Use a secret manager or key-managed encryption |
| Treating a successful Git commit as a successful deployment | Workloads may not be Ready or business logic may fail | Monitor reconciliation and verification |
| Editing live state directly without updating Git | Drift gets reverted or cannot be reproduced | Use audited break-glass and sync source of truth |
| Using IaC to manage every Kubernetes resource without boundaries | Complex state and ownership conflicts | Separate cluster foundation from workload lifecycles |
| Reverting Git assuming all side effects undo | Databases and external systems retain changes | Maintain layered rollback/roll-forward runbooks |
| Not designing controller bootstrap/recovery | Losing the controller disrupts reconciliation | Document bootstrap procedures and recovery access |
| Enabling prune without scoping | Resources get deleted when manifests disappear | Review deletions and configure prune policies |
| Failing to link audits across pipelines and controllers | Hard to trace changes from source to runtime | Link commits, digests, release IDs, and deployment IDs |

## 20. Checklist for Designing Ownership Boundaries

### CI/CD and artifacts

- [ ] CI builds, tests, scans, and produces artifacts with immutable digests.
- [ ] CD promotes the exact same artifact across environments.
- [ ] Pipelines update GitOps desired state via PRs or approved mechanisms.
- [ ] CI runners do not hold `cluster-admin` permissions unnecessarily.
- [ ] Release metadata links source commits, artifact digests, and config revisions.

### GitOps

- [ ] Git repository/path is the source of truth for designated workloads.
- [ ] Controllers have clear repository, namespace, and resource scopes.
- [ ] Sync, self-heal, and prune policies are defined.
- [ ] Health checks and post-reconcile verification exist.
- [ ] Bootstrap and recovery procedures exist for the controller.

### IaC

- [ ] IaC clearly owns cloud and foundational resources.
- [ ] State backends, locking, plans, and approvals are protected.
- [ ] No resources are managed redundantly by both IaC and GitOps.
- [ ] Destructive changes require review, backups, and recovery plans.
- [ ] Drift is inspected before applying.

### Security and operations

- [ ] CI, IaC, GitOps, and workload identities are separated.
- [ ] Secrets are never stored in plaintext in Git.
- [ ] Policies are checked in CI and enforced at runtime where needed.
- [ ] Break-glass actions are time-bounded and audited.
- [ ] Dashboards cover pipelines, reconciliation, workload health, and IaC applies.
- [ ] Rollbacks are categorized across artifacts, configs, data, and infrastructure.

## 21. Conclusion

CI/CD, GitOps, and IaC work together to carry changes from source code to running environments. CI/CD verifies and packages artifacts, then passes release details to the desired-state source. The GitOps controller reads approved configuration and reconciles workloads in target environments. IaC tools provision and manage the foundational resources workloads rely on.

Reliable boundaries begin with clear per-resource ownership, a single source of truth, and appropriately scoped identities. When pipelines do not bypass GitOps, IaC does not contend for workload management, secrets are handled separately, and drift is resolved at the right layer, organizations can trace and recover changes far more easily. Git commits, IaC applies, and `Healthy` statuses are distinct forms of evidence; combine them with application verification to confirm a release is genuinely complete.
