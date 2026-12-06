# Designing AppProjects by Team, Environment, and Ownership

A shared Argo CD instance can serve multiple teams, environments, and resource layers with different owners. If every Application uses the broad default project, team labels or application names alone do not create verifiable deployment limits.

AppProject design needs to connect three questions: **which team is responsible, which environment can be affected, and which source determines resource configuration**. Only from there should you choose repository scope, destinations, resource kinds, and operational permissions.

This lesson belongs to the **Team Isolation** chapter of the **DEVOPS_ARGO_CD** module, focusing on designing projects around actual responsibilities, avoiding overlapping ownership, and verifying both cross-team and cross-environment boundaries.

## 1. Finalize the unit of responsibility before naming projects

A team may manage multiple services; a service may have staging/production with different releasers and source policies. Projects do not have to map one-to-one with repositories, namespaces, or department names.

Start with a matrix:

| Team | Environment | Trusted source | Intended destination | Resource responsibility |
|---|---|---|---|---|
| Catalog | Staging | Staging config source | Test cluster/Catalog namespace | Application workloads and config |
| Catalog | Production | Reviewed source for production | Production cluster/Catalog namespace | Production workloads per release process |
| Billing | Staging | Billing source | Billing namespace | Billing workloads |
| Platform | Shared | Platform governance source | Assigned scope | CRDs, controllers, or platform resources |

Rows with the same policies and responsibilities can be grouped. Rows with significant differences in permissions should be considered for separation.

### A useful project has a readable contract

```text
Policy owner:
Consumer team:
Environment:
Trusted sources:
Allowed clusters/namespaces:
Resource kinds under responsibility:
People/automation allowed to operate:
Shared resources that are consume-only:
Extension, handover, and revocation process:
```

If you cannot write this contract without adding many “temporary exception” clauses, the project boundary may be bundling incompatible responsibilities.

## 2. AppProject provides logical grouping and Argo CD policy

Every Application belongs to a project; `spec.project` selects the corresponding policy. When no project is specified, the Application uses `default` according to the behavior described in the documentation. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

A project helps restrict sources, deployment targets, resource kinds, and related permissions. It does not automatically create namespaces or promote workloads between environments.

### Do not equate identical names

```yaml
metadata:
  name: catalog-api-staging
  namespace: argocd
spec:
  project: catalog-staging
  destination:
    namespace: catalog-staging
```

| Value | Role |
|---|---|
| metadata.namespace | Where the Application CR resides in the example |
| spec.project | The application's AppProject |
| destination.namespace | Declared target namespace for the workload |

Matching project names and target namespaces is a governance convention, not an automatic relationship created by naming.

### Owner labels aid discovery, not ownership enforcement

A label such as `platform.example.com/team: catalog` can help inventory and select objects for automation. It does not replace source/destination/resource policies or object edit permissions.

If labels are used to select global policies or automated workflows, owners must control who can modify labels. Metadata with operational significance must be governed as a policy input, not just a comment.

## 3. Choosing granularity: by team or by team and environment?

| Split approach | When it may fit | What must be controlled |
|---|---|---|
| One project per team | Applications have fairly similar scopes/workflows | Dissimilar environments are not unintentionally opened together |
| One project per team–environment | Production has distinct sources, targets, or operators | Avoid inconsistent manual duplication of configuration |
| Project for platform layer | Shared resources need a dedicated governance owner | Control plane/cluster permissions are granted strictly per responsibility |
| Project for intentional exceptions | One application has significantly different requirements | Owner, expiration, and termination conditions for the exception |

You do not need a separate project for every microservice if policies are identical. Nor should you lump the entire company into one project just to reduce the number of configuration objects.

### When splitting environments makes boundaries clearer

Suppose project `catalog` allows both staging and production namespaces. A role that only allows updating Applications named with a staging suffix does not itself restrict the destination value that Application can select within the project scope.

If the same principal also has a path to modify the source/Application, the staging name is not a policy preventing production impact. Splitting `catalog-staging` and `catalog-production` expresses each side's scope more clearly when permission needs genuinely differ.

### One team can use multiple projects

```mermaid
flowchart LR
    T[Catalog Team] --> S[Project catalog-staging]
    T --> P[Project catalog-production]
    S --> SA[Staging Applications]
    P --> PA[Production Applications]
    F[Platform Team] --> FP[Project platform-core]
    FP --> C[Shared platform resources]
```

The diagram describes responsibility/policy. It is not by itself proof that teams' data, networks, or processes are isolated.

## 4. Designing trusted sources alongside Git edit permissions

A production project may allow selected repositories:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/commerce/catalog-production-config.git
```

Selecting a repository is only part of trust. You must determine who can edit contents, who reviews changes, and which dependencies rendering tools use.

### The same repo does not create path-based boundaries

If staging and production share a repository, `sourceRepos` does not replace branch/path protection workflows. Permission to edit part of a source must be governed via Git mechanisms and corresponding workflows.

A convention like `environments/staging` and `environments/production` is easy to read but does not prevent someone with broad write access from editing both.

### When automated sync is enabled

Source write permissions can lead to environment changes via controller auto-sync. Therefore, restricting only the Sync button in the UI does not fully describe who can cause environment changes.

Read these together:

```text
Git write/review permissions
Source and revision selected by Application
AppProject policy
Sync policy and automation
API permissions executed on cluster
```

If an ApplicationSet or governance source generates Applications, determine who controls the final project/source/destination fields. Do not pull sensitive project values from tenant-editable inputs without appropriate constraints/reviews. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 5. Designing destinations as cluster–namespace pairs

Example of two Catalog projects:

| Project | Cluster | Namespace |
|---|---|---|
| catalog-staging | Registered test cluster | catalog-staging |
| catalog-production | Registered production cluster | catalog-production |

A namespace with the same name on two clusters is still two different locations. Record the actual cluster server/name and cross-check against the managed instance inventory.

### Do not use environment wildcards if they do not match responsibility

`namespace: catalog-*` may cover staging, production, or a shared namespace. Patterns do not understand the business meaning of suffixes.

When boundaries matter, start with explicit entries. Open by prefix only when namespace provisioning and ownership processes guarantee that scope has stable meaning.

### Also check namespaces after rendering

An Application's destination namespace does not automatically override every namespace explicitly declared in manifests. Inspect Helm/Kustomize outputs or raw manifests for resources targeting other namespaces.

If an application genuinely needs multiple namespaces, document consumers/owners and allow the corresponding pairs intentionally. Do not open a platform namespace just because a chart uses an unreviewed default value.

### Read effective scope related to clusters

When using project-scoped clusters, current documentation notes that destinations can be implicitly added during evaluation. A cluster's namespaces configuration relates to the breadth of that scope.

Therefore, a file listing only one destination does not necessarily express the full effective scope in a system using this feature. [Project-scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

## 6. Separating responsibility between application and platform resources

| Resource layer | Owner to finalize | Responsibility examples |
|---|---|---|
| Application workloads | Product team | Deployments, app configs, dedicated Services |
| Namespaces and baseline policies | Platform or delegated owner | Namespace provisioning, quotas, baseline policies |
| CRDs/controllers | Shared API management team | API lifecycle, operator upgrades, compatibility |
| Shared credentials/data assets | Corresponding dedicated owner | Provisioning, rotation, consumers, revocation |

Do not assume every team needs CRD/ClusterRole permissions just because a chart contains those manifests. Separate platform packages from application packages when that reflects actual responsibility boundaries.

### Multiple consumers, one management source

Two teams can share an ingress controller or an API provided by an operator. This does not require two Applications to apply the same CRD or the same shared ConfigMap.

```text
Platform maintains shared API/controller.
Catalog maintains Catalog's own resources.
Billing maintains Billing's own resources.
Parties use an agreed compatibility contract.
```

If two Applications render the same group/kind/namespace/name on the same cluster, different projects do not create two independent objects.

Argo CD provides checks like `FailOnSharedResource` for situations detected by its mechanism, but it does not replace a unified ownership design. [FailOnSharedResource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

## 7. Mapping roles to responsibilities, not just team names

A team typically has multiple operational roles:

| Role | Starting scope |
|---|---|
| Observer | get appropriate apps |
| Staging releaser | get/sync staging apps |
| Production releaser | Assigned production apps |
| Per-service pipeline | Exact app and workflow actions needed |
| Policy owner | Edit projects via reviewed governance source |

A person can belong to multiple groups, but effective permissions must be an intentional outcome. Do not assume a smaller staging role automatically revokes other admin/global permissions held by that person.

### Do not combine boundary-editing and boundary-using permissions

A team allowed to sync applications does not automatically need permission to edit AppProjects. Someone allowed to create an Application is also not by default allowed to open any source/destination/resource kind so that Application runs.

AppProject sources should have clear owner reviews and a prepared governance recovery path. Git governance write permissions are a critical part of the model, similar to direct write access to control plane objects.

### Logs and exec may need separate owners

A production releaser may not need terminal access in every Pod. A support team might only need logs. Evaluate runtime data, workload credentials, and app scope before adding those permissions.

Project roles provide the policy/binding structure; field details are in the [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/).

## 8. A project template for a specific team and environment

Example for Catalog staging:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: catalog-staging
  namespace: argocd
  labels:
    platform.example.com/team: catalog
    platform.example.com/environment: staging
  annotations:
    platform.example.com/policy-owner: platform-governance
spec:
  description: Catalog staging workloads with dedicated source and destination scope
  sourceRepos:
    - https://git.example.com/commerce/catalog-staging-config.git
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
  roles:
    - name: observer
      groups:
        - org:catalog-observers
      policies:
        - p, proj:catalog-staging:observer, applications, get, catalog-staging/*, allow
    - name: releaser
      groups:
        - org:catalog-staging-releasers
      policies:
        - p, proj:catalog-staging:releaser, applications, get, catalog-staging/*, allow
        - p, proj:catalog-staging:releaser, applications, sync, catalog-staging/*, allow
```

Replace URLs, servers, and groups with real registered values. The allow-list is only an example baseline; charts needing Jobs, ServiceAccounts, or custom CRs must be reviewed by purpose, not automatically opened for every kind.

In the example, the namespace is pre-provisioned by the platform, so cluster-scoped resources are not opened for Applications to self-create Namespaces.

### Production is not just changing a label

When creating `catalog-production`, review at least:

```text
Trusted sources for production
Actual cluster/namespace
Release groups/automation
Required resource kinds
Git and operational workflows
Project management source and recovery path
```

Project role subjects must change to match the new project name. Do not copy YAML and only change `metadata.name`, leaving policies referencing staging roles/objects.

## 9. Controlling Application and control plane namespaces

In the example, Application CRs live in `argocd` and are created via a controlled governance path. Do not infer that every team should have kubectl permissions to create/edit Applications directly in that namespace.

The documentation treats direct Kubernetes permissions in the control plane namespace—especially Application create/edit permissions—as Argo CD administrative-level power. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

### Declarative self-service requires dedicated design

If placing Applications in team namespaces, you must configure the system-allowed namespace scope and AppProject `sourceNamespaces`, along with Kubernetes RBAC and object identity in Argo CD RBAC.

`sourceNamespaces` specifies where Application CRs reside. It does not replace the workload's destination namespace.

Do not add a tenant-controlled namespace to a broad administrative project and expect other destinations to stay safely bounded automatically.

### Do not open control plane destinations for product projects

A project able to write into the Argo CD namespace can affect administrative configurations/objects. The declarative setup documentation notes this scope is administrative-level. [Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

If the platform manages Argo CD with GitOps, use a separate governance path with appropriate sources and owners, rather than mixing it into ordinary workload projects.

## 10. Lab: two teams and two environments expressed separately

The lab only simulates boundaries using new objects. Namespaces `red-dev-lab`, `blue-dev-lab`, and `red-prod-lab` are pre-provisioned on the practice cluster. The name `prod` in the lab does not make it real production.

Two practice repositories controlled by their respective owners, Argo CD in `argocd`, test groups with appropriate claims, and no global/project-scoped configurations granting unintended extra permissions are required.

### 10.1. Three small projects

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-dev-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/red-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-dev-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: releaser
      groups:
        - org:red-dev-releasers
      policies:
        - p, proj:red-dev-lab:releaser, applications, get, red-dev-lab/*, allow
        - p, proj:red-dev-lab:releaser, applications, sync, red-dev-lab/*, allow
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: blue-dev-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/blue-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: blue-dev-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: releaser
      groups:
        - org:blue-dev-releasers
      policies:
        - p, proj:blue-dev-lab:releaser, applications, get, blue-dev-lab/*, allow
        - p, proj:blue-dev-lab:releaser, applications, sync, blue-dev-lab/*, allow
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-prod-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/red-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-prod-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: releaser
      groups:
        - org:red-prod-releasers
      policies:
        - p, proj:red-prod-lab:releaser, applications, get, red-prod-lab/*, allow
        - p, proj:red-prod-lab:releaser, applications, sync, red-prod-lab/*, allow
```

Replace sources/groups with real lab values. Red dev/prod share a repo in this exercise to emphasize that splitting projects does not replace Git content protection workflows between environments.

### 10.2. Prepare separate resource sources

The Red repository has two paths:

| Path | ConfigMap | Namespace |
|---|---|---|
| environments/dev | red-settings | red-dev-lab |
| environments/prod | red-settings | red-prod-lab |

The Blue repository has path `environments/dev`, ConfigMap `blue-settings`, namespace `blue-dev-lab`.

Example Red dev manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: red-settings
  namespace: red-dev-lab
data:
  team: red
  environment: dev
```

The other two sources use the corresponding names/namespaces/data in the table. Ensure paths do not unintentionally render the same shared object.

### 10.3. Applications bound to the right projects

Red dev template:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: red-demo-dev
  namespace: argocd
spec:
  project: red-dev-lab
  source:
    repoURL: https://git.example.com/training/red-config.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: red-dev-lab
```

Create the remaining Applications with explicit values:

| Application | Project | Repository | Path | Destination namespace |
|---|---|---|---|---|
| red-demo-dev | red-dev-lab | red-config | environments/dev | red-dev-lab |
| red-demo-prod | red-prod-lab | red-config | environments/prod | red-prod-lab |
| blue-demo-dev | blue-dev-lab | blue-config | environments/dev | blue-dev-lab |

Do not enable automated sync in the lab so each operation can be observed. Administrators prepare projects/apps; team testers use granted permissions to review and sync within scope.

### 10.4. Verify cross-team and cross-environment boundaries

Under an identity belonging only to the appropriate Red dev group, not an admin:

```bash
argocd account get-user-info
argocd account can-i sync applications red-dev-lab/red-demo-dev
argocd account can-i sync applications blue-dev-lab/blue-demo-dev
argocd account can-i sync applications red-prod-lab/red-demo-prod
```

The lab design expects only the Red dev line to be allowed. If other permissions appear, inspect combined global/default/project/group policies before continuing.

Repeat verification with Blue dev and Red prod identities per the matrix. Do not execute forbidden syncs as tests; permission queries do not alter workloads.

### 10.5. Verify source and destination policies

Within admin-controlled lab scope, prepare an isolated change for Red dev:

- Changing source to the Blue repository is not allowed.
- Restore source, then change destination to the Blue namespace.
- Restore, then change destination to the Red prod namespace.

Change only one factor at a time, keep automated sync off, and do not open policies to fix an intentional denial. Read the Application condition/message and then restore the valid configuration.

Record results at the right layer: requester RBAC and Application policy are two different checks.

### 10.6. Results record

| Boundary | Required evidence |
|---|---|
| Between Red and Blue | Users cannot cross-sync; apps cannot use cross-team repos/destinations |
| Between Red dev and Red prod | Separate release groups; separate destinations; source policy explained |
| Resource ownership | ConfigMaps in correct namespaces/UIDs, no two sources declaring the same object |
| Governance source | Live projects match reviewed manifests |
| Test limitations | Does not prove cluster network/data/runtime isolation |

After practice, retire only lab objects with confirmed ownership. Pre-provisioned namespaces or shared assets do not become deletable just because Applications are cleaned up.

## 11. AppProject does not replace full tenant isolation mechanisms

AppProject is part of the boundary at the GitOps control plane. Runtime still requires other policies depending on cluster sharing requirements:

| Layer | Responsibility examples |
|---|---|
| Kubernetes API | RBAC for users/ServiceAccounts/execution credentials |
| Network | Workload connectivity policies as supported by the CNI |
| Compute resources | Appropriate resource quotas and limits |
| Pod/runtime | Admission, service accounts, and container privileges |
| Data | Volumes, credentials, backups, and consumers |
| Delivery control plane | Trusted sources, admin permissions, and instance scope |

Kubernetes multi-tenancy describes multiple layers that must work together; a namespace or application grouping does not solve every isolation aspect by itself. [Kubernetes Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

### Same or different project does not determine networking

Two Applications in different projects can still run workloads on the same cluster. If cross-team connectivity must be prevented, corresponding network/runtime designs and separate verification are required.

Nor should you assume a separate namespace protects every credential or off-cluster asset that workloads can access.

### When requirements exceed a logical boundary's capacity

If teams have significantly different trust levels or governance/isolation needs, revisit instance/cluster and credential architecture rather than continuing to add exceptions to a shared AppProject.

This is an architectural decision based on actual requirements. Not every team needs a separate instance, but a long list of projects does not itself prove a shared control plane satisfies all desired boundaries.

## 12. Standardizing projects while keeping scopes specific

As the number of teams grows, governed templates/generators can create projects from finalized matrices. Rendered outputs still need specific source/destination/role values and must be reviewed.

Conditions to check in governance workflows:

```text
Project names and role subjects match.
Sources and destinations match team/environment.
Control plane is not accidentally opened to product projects.
Cluster-scoped resource kinds have justification and owners.
Roles are not opened with wildcards beyond need.
Multi-source Applications are fully inventoried.
Desired resource identities are not contested across multiple sources.
Both allow and deny test cases exist.
```

Checks must tie to actual requirements. A template that only generates different names while keeping all wildcards does not yet create useful boundaries.

### Reducing duplication does not mean merging permissions

Sharing policy generation methods or naming conventions aids maintainability. It does not require all projects to have the same permission level.

If using global projects, specify which policies are inherited and verify effective scope. When editing a shared policy, assess all affected projects/applications.

## 13. Handing over ownership and ending team/project lifecycles

When a service changes teams, do not just change the team label or project name. You must finalize the policy management source, repositories, authorized people/automation, and resource/data owners.

A handover checklist:

| Component | Outgoing party | Incoming party | Completion evidence |
|---|---|---|---|
| Application source | Old owner/reviewer | New owner/reviewer | Git permissions and reviews |
| Application/project | Old policy | New policy | Valid apps and verified permissions |
| Runtime resources | Old management source | Receiving source | UID/data/tracking and operations |
| Credentials | Old tokens/secrets | New issuance path | Tested rotation/revocation |
| Shared resources | Old consumer | Continuing consumer | Updated contracts and lifecycle |

### Changing project does not move resources

Changing `spec.project` selects a new policy for the Application. It does not move workloads to another namespace/cluster and does not migrate data.

The new project must allow the required sources, destinations, and resource kinds. If migrating execution location at the same time, plan resources/data separately.

### Narrow access after a handover path is in place

When removing the old team's permissions, verify the new team can perform needed tasks and old credentials have been handled. Do not reopen all old permissions if a verification step fails; find the exact missing dependency.

When retiring a project, inventory remaining Applications and resources, shared assets, and data to retain. Deleting a policy file from Git is not proof that assets and responsibilities have ended.

## 14. Expected outcomes

You need to choose project boundaries by shared responsibility, separate environments when policies differ, and connect sources/destinations/resource kinds to clear owners.

A compliant design has both valid release permissions and blocked cross-team/cross-environment cases. When managed via a governance source and paired with Kubernetes policies, AppProject enables multiple teams to share GitOps while keeping permission scopes and ownership explainable, reviewable, and verifiable.