# Customizing source, destination, and project with Controlled Parameters

ApplicationSet can create multiple Applications using different repositories, paths, revisions, clusters, namespaces, or AppProjects. This capability is useful when a deployment standard serves multiple teams and environments, yet those same parameters also determine the permission scope of the generated applications.

An expression like `project: '{{.project}}'` only substitutes a value. It does not automatically check who has permission to choose that project. Likewise, a destination that renders valid YAML does not prove the team is permitted to deploy there.

This lesson belongs to the **ApplicationSet** chapter of the **DEVOPS_ARGO_CD** module, guiding parameter design with clear management sources, preserving relationships among source/destination/project, and verifying final Applications in a GitOps workflow.

## 1. Three Field Groups That Must Be Controlled Together

An Application can be described by a set of choices:

```text
Project
+ configuration source and revision
+ target cluster/namespace
```

Example of a valid tuple for Red dev:

```yaml
project: red-dev
sourceRepo: https://git.example.com/teams/red-workloads.git
sourcePath: apps/catalog/overlays/dev
sourceRevision: main
destinationServer: https://kubernetes.default.svc
destinationNamespace: red-dev
```

The names `sourceRepo`, `sourcePath`, and `destinationServer` here are parameters designed for this lesson, not fields automatically provided by every generator.

### Meaning of Each Group

| Group | Common choices | What to know |
|---|---|---|
| source | `repoURL`, `path`/`chart`, `targetRevision`, `values`/`overlay` | Which source is read and rendered? |
| destination | `server` or `name`, `namespace` | Where will resources be applied? |
| project | AppProject name for the Application | Which restrictions and roles apply? |

Checking each string against an independent list may not be enough. Both `red-dev` and `red-stage` are valid namespaces in the system, yet pairing the dev project with the stage namespace violates the design.

### Control a Tuple of Relationships, Not Just Sets of Values

A managed mapping table may specify:

| Team/environment | Project | Repo | Path | Namespace |
|---|---|---|---|---|
| Red/dev | red-dev | red-workloads.git | apps/catalog/overlays/dev | red-dev |
| Red/stage | red-stage | red-workloads.git | apps/catalog/overlays/stage | red-stage |

When adding clusters, `server` is also part of each row. Do not take the Cartesian product of the columns and assume every combination is authorized.

## 2. Choose the Smallest Customization Level That Meets the Need

There are three common design approaches:

| Approach | Suitable case | Required controls |
|---|---|---|
| Fix project/repo/destination, vary only app or revision | One team within a stable boundary | Small input contract, appropriate source edit permissions |
| Fix most fields, select an approved profile | Multiple environments with explicit mappings | Owner-managed profile catalog |
| Template project, source, and destination | Platform-governed generator spanning multiple scopes | Control the entire parameter source and validate outputs |

There is no need to template `project` if each ApplicationSet serves only one project. Splitting ApplicationSets along permission boundaries often makes reviews and access control simpler.

### Tenant Parameters Differ from the Platform Catalog

A self-service form might only let users select:

```json
{
  "application": "catalog",
  "profile": "red-dev",
  "revision": "<verified-commit>"
}
```

The governance system resolves the granted profile to construct the full tuple. Users must not be able to freely swap `profile` to an arbitrary project and be trusted merely because the string has a valid format.

Clearly separate user proposals, approved mappings, and final outputs consumed by the controller. If they live in the same repository, review/merge rules must preserve that boundary.

## 3. Identify Parameter Origin and Owners

Example controlled flow:

```mermaid
flowchart TD
    A[Team proposes app, profile, and revision] --> B[Check permission to use profile]
    C[Platform-managed catalog] --> B
    B --> D[Validate source, destination, project tuple]
    D --> E[Review and merge to protected source]
    E --> F[Generator reads approved data]
    F --> G[ApplicationSet renders Application]
    G --> H[AppProject and cluster permissions enforce scope]
    H --> I[Reconcile workload]
```

Sample ownership table:

| Data | Who may propose | Final decision maker |
|---|---|---|
| Workload revision of a registered app | Application team or assigned pipeline | Environment release reviewer/approver |
| New repository | Application owner | Catalog owner and source policy |
| New cluster/namespace | Team with requirement | Destination owner and platform |
| New project or project move | Application owner | Project/access administrator |
| Template formula and generator scope | Platform | Application generation mechanism owner |

This is an example process design; Argo CD does not create these organizational roles automatically from file names or branch names.

### An approved Label Is Not Approval by Itself

An annotation or field recording a ticket is useful for traceability. If the requester themselves can edit it, that field does not prove a decision by an authorized approver.

Merge conditions must be enforced at the source management system. For example, GitHub has required reviews/checks, and bypass settings must be evaluated against actual permissions. [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

## 4. Customize source Appropriately for the Source Type

For Git containing manifests, Kustomize, or a Helm chart inside a repository:

```yaml
source:
  repoURL: '{{.sourceRepo}}'
  targetRevision: '{{.sourceRevision}}'
  path: '{{.sourcePath}}'
```

`sourcePath` points to where the application configuration is rendered. `sourceRevision` is the workload repository's revision, not automatically the revision the Git generator is tracking.

### Generator Repository and Application Repository Can Differ

For example:

```text
Generator reads: platform/deployment-catalog.git, branch main
Application reads: teams/red-workloads.git, selected commit or branch
```

The Git generator reads data to know which apps to generate. The Application source is used by repo-server to produce workload manifests. The two paths have separate purposes, read permissions, and revision trails.

Do not mark a catalog commit as approved and infer that every workload commit it references has also been approved.

### Git-Hosted Helm Charts and Chart Repositories Differ

If the chart lives in Git, use a Git URL and `path` to the chart. If pulling a chart directly from a Helm repository, use the `chart` field and `targetRevision` as the chart version; do not treat Git `path` as an equivalent chart selector.

Example Helm repository structure:

```yaml
source:
  repoURL: '{{.chartRepo}}'
  chart: '{{.chartName}}'
  targetRevision: '{{.chartVersion}}'
```

Source structures are described in the [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### An Allowed Repository Is Not Per-Path ACL

AppProject restricts source repositories, but does not turn every directory inside a repository into an independent permission boundary. If multiple teams can edit paths affecting the same application, control Git permissions, path templating, and rendered results accordingly.

In the catalog, validate that `path` matches the app/profile rather than merely checking non-empty. A properly quoted value can still point to an unintended source.

### Revisions Must Be Checked by Environment

A branch like `main` keeps changing with new commits. A tag may require its own protection policy. A full commit SHA pinpoints a specific Git source, yet you must still verify the commit exists and meets release conditions.

With chart dependencies, Kustomize remote bases, or multiple sources, understand how actual inputs are resolved. Pinning a SHA does not automatically pin every external artifact or dependency that source reads.

## 5. Customize destination Without Confusing Namespaces

Destinations typically look like:

```yaml
destination:
  server: '{{.destinationServer}}'
  namespace: '{{.destinationNamespace}}'
```

Or selecting a cluster by its registered name:

```yaml
destination:
  name: '{{.destinationName}}'
  namespace: '{{.destinationNamespace}}'
```

Pick one way to identify the cluster in the Application structure; do not fill in both `name` and `server` assuming it checks both conditions simultaneously.

### Clusters Must Be Registered and Have Proper Execution Permissions

A properly rendered URL does not register a cluster or create credentials. Cluster identity, connectivity, credentials, and Argo CD's Kubernetes permissions must be managed at the cluster configuration layer. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

Do not place bearer tokens, kubeconfigs, or per-request credentials into regular parameter files.

### Application Namespace Differs from Workload Namespace

In this lesson's example:

```text
ApplicationSet CR: argocd
Generated Application CR: argocd
Workload: red-dev or red-stage
```

`destination.namespace` specifies where to deploy the workload per the Application mechanism. It does not move the Application CR out of the control plane.

If using the feature to manage Applications outside the control plane, also account for namespace scope and `sourceNamespaces` under that model; do not infer from the workload destination that the feature is enabled.

### Manifests May Already Hardcode a Namespace

Destination namespace does not automatically rewrite every `metadata.namespace` already present in source manifests. When selecting dev/stage profiles, render and read the actual resource namespaces.

A stage overlay pointing to a dev namespace is still bad data to catch, even if the Application name says `stage`. AppProject should check resources against allowed scopes, and the pipeline should flag mapping errors before syncing.

### CreateNamespace Does Not Replace Namespace Provisioning Decisions

This lesson prepares namespaces beforehand. If enabling automatic namespace creation in another design, determine who can provision which namespaces and what metadata/quota policies accompany them.

Do not treat an unconstrained `destinationNamespace` variable combined with `CreateNamespace` as a governed provisioning workflow.

## 6. Customizing project Means Customizing Policy Boundaries

`template.spec.project` selects the AppProject for an Application:

```yaml
spec:
  template:
    spec:
      project: '{{.project}}'
```

AppProject defines application restrictions and associated roles. Therefore, anyone who can influence the `project` parameter can influence which project generated Applications use.

ApplicationSet documentation requires administrators to control generator sources when `project` is not fixed in the template. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

### A Matching Name Prefix Does Not Prove Authorization

Checking that `project` starts with `red-` is not enough to replace an approved profile catalog. A newly created project with a matching name prefix but broader destinations or resource kinds still alters boundaries.

Review both the project's policy and who can edit the project. Catalog data that is safe today can lead to different permissions after a project policy changes.

### Do Not Fall Back to default to Hide Missing Data

For a required `project`, let missing-parameter errors surface. Do not use `default` when the `project` key is missing or no mapping is found.

A fallback can turn a catalog error into an unintended project choice. If a valid default profile exists, define it explicitly in the contract and validate it like any granted choice.

### templatePatch Is Not Used to Switch Projects

Documentation does not support changing `spec.project` via `templatePatch`. Set the project in the appropriate template and control the value source there. [Templates — Template Patch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

This does not make variable source/destination fields automatically safe. They still must be validated in the final tuple.

## 7. Distinguishing the Argo CD API and the Kubernetes Management Path

There are at least two different write paths:

| Path | Primary entry permission layer |
|---|---|
| Argo CD UI/CLI/API creating an ApplicationSet | Argo CD RBAC and API validation checks |
| Management GitOps or `kubectl` writing an ApplicationSet CR | Kubernetes authorization/admission for the writing identity |

Granting permissions on one path is not automatically equivalent to permissions on the other.

### The API Has Restrictions on Templated Projects

Current server code rejects ApplicationSets whose `project` contains a template expression during API validation. The API's Generate path also invokes this validation step; therefore `argocd appset generate` should not be assumed guaranteed to preview manifests with dynamic projects on every installation. [ApplicationSet API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/applicationset/applicationset.go).

This is a point to verify per version, not a reason to grant tenants extra Kubernetes write permissions to bypass API rules.

In this lesson's dynamic-project example, the platform manages the CR through a Kubernetes path authorized in a dedicated lab. Regular users are not granted permission to edit ApplicationSets or projects arbitrarily.

### Keep Fixed Projects When Simple API RBAC Is Desired

An ApplicationSet with a fixed project is generally easier to align with project-scoped `applicationsets` policies. RBAC documentation explains that permission to create an ApplicationSet can lead to creating Applications via the generator. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

When dynamic projects are unnecessary, you can create one generator for `red-dev` and one for `red-stage`. The configuration is slightly longer, but boundaries and review permissions can be clearer.

### Kubernetes RBAC Must Be Examined Separately

Permission to create/update/patch ApplicationSets, AppProjects, or Argo CD configs via Kubernetes must belong to the proper administrative identities. Do not infer from a user lacking Argo CD API permissions that they lack a path to edit CRs.

Kubernetes enforces Roles/ClusterRoles and bindings via its own mechanism. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 8. Sample Platform-Owned Catalog

Example using a separate catalog repository:

```text
platform/deployment-catalog.git
  approved/
    red/
      dev/
        catalog.json
      stage/
        catalog.json
```

Both files are reviewed by the owners of the catalog and target scope. Application teams submit proposals through the process, without uncontrolled direct pushes to the branch tracked by the generator.

Dev file:

```json
{
  "id": "red-catalog-dev",
  "application": "catalog",
  "environment": "dev",
  "project": "red-dev",
  "sourceRepo": "https://git.example.com/teams/red-workloads.git",
  "sourcePath": "apps/catalog/overlays/dev",
  "sourceRevision": "main",
  "destinationServer": "https://kubernetes.default.svc",
  "destinationNamespace": "red-dev"
}
```

Stage file:

```json
{
  "id": "red-catalog-stage",
  "application": "catalog",
  "environment": "stage",
  "project": "red-stage",
  "sourceRepo": "https://git.example.com/teams/red-workloads.git",
  "sourcePath": "apps/catalog/overlays/stage",
  "sourceRevision": "main",
  "destinationServer": "https://kubernetes.default.svc",
  "destinationNamespace": "red-stage"
}
```

The URLs are examples and must be replaced with real sources. `main` simply keeps the lab easy to observe; environments needing release governance may require approved commits or versions per policy.

### This Is Authoritative Data, Not a Freeform Form

The catalog already holds complete tuples. Approvers must verify their relationships, not just JSON formatting.

If moving to profile-based self-service, the full tuple is looked up from a platform-managed mapping. Do not allow a team's request to override fields just resolved from the profile.

### Sample Validation Contract

```text
- Only defined keys, valid string types, and no omitted required keys.
- id is unique, valid, and matches the registered application/environment.
- Profile Red/dev only uses the Red/dev project/repo/path/server/namespace tuple.
- revision exists and meets the environment's requirements.
- Application count in the post-change set stays within granted limits.
- Source does not add unintended tools or external inputs.
```

These are conditions to enforce in CI / catalog governance; the Git file generator itself does not turn them into business policy.

## 9. ApplicationSet Consuming Approved Parameter Sets

Example reading JSON files at exactly two directory levels under Red:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: red-controlled-deployments
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/platform/deployment-catalog.git
        revision: main
        files:
          - path: approved/red/*/*.json
  template:
    metadata:
      name: '{{.id}}'
      labels:
        owner-team: red
        environment: '{{.environment}}'
    spec:
      project: '{{.project}}'
      source:
        repoURL: '{{.sourceRepo}}'
        targetRevision: '{{.sourceRevision}}'
        path: '{{.sourcePath}}'
      destination:
        server: '{{.destinationServer}}'
        namespace: '{{.destinationNamespace}}'
```

The example does not enable automated sync. It generates Applications to inspect and then sync intentionally in the lab. Real designs can enable automated sync after reviewing promotion paths and revision-change permissions.

### missingkey=error Is Neither an Enum Check Nor Authorization

If `sourcePath` is missing, the template can report an error. If `sourcePath` is present yet points to the wrong path, this configuration does not automatically know that choice violates the contract.

Go template helps render and report lookup errors per its options; it does not check permissions of whoever committed the data. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### Check Git Generator Patterns on Your Installation

The lab structure only has dev/stage with a single environment-level pattern. Inspect the actual files matched and Applications generated, especially if your installation uses different globbing options.

Adding a new file inside the generator's scope can add an Application. Deleting/moving a file can drop an Application from the desired set. Path scope is also part of the change to review.

### Do Not Assume an Owner Label Proves Ownership

The template-fixed `owner-team: red` label helps with tracking, but does not replace authorization. A mis-edited template or policy mapping can still generate an app carrying the Red label while targeting somewhere else.

Ownership must be anchored to the catalog, project, workload source, and destination permissions.

## 10. Generator Credentials Must Be Evaluated Separately

If the Git generator needs credentials to read a repository and `project` in the template contains an expression, documentation requires repositories used for that path to be registered without being scoped to a specific project. Do not assume repository credentials scoped to `red-dev` will be used to read the catalog for a dynamic project. [Git Generator — Repository credentials for ApplicationSets](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#repository-credentials-for-applicationsets).

Administrators grant read access to the exact catalog repository via the installation's mechanism; do not embed credentials in JSON. Evaluate the workload repository and rendered project separately against actual credential configurations.

### Source Read Permission Does Not Replace Source Policy

Credentials answer whether Argo CD components can read the repo. AppProject/source policy answers whether the application is permitted to use that source. Both outcomes must be checked separately.

If a repository is readable yet blocked by policy, fix the mapping or propose a policy change through proper channels. Do not open all sources just to mask credential or project errors.

### Do Not Ignore Limits Around Templated Projects

Git generator documentation also notes signature verification limitations when `project` is templated. Therefore, do not treat the presence of source verification in another design as proof that a dynamic catalog automatically has the same verification layer. Verify capabilities for your exact version and source model.

To reduce the need for project-unscoped credentials or narrow catalog breadth, choose a fixed-project design when it satisfies the problem.

## 11. AppProject Restricts Each Source and Destination Tuple

Two lab projects:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-dev
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/teams/red-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-stage
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/teams/red-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

They permit ConfigMaps in the exact namespaces for the lab; namespaces are pre-provisioned. AppProject is the layer restricting an Application's sources, destinations, and resources. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### Each Destination Entry Is a Pair

Do not split lists of servers and namespaces and infer every combination is allowed. In the example, each project has only one explicit pair to observe.

If the environment uses project-scoped clusters or global policies, inventory all related configurations when evaluating effective permissions; do not read only an isolated `destinations` snippet.

### A Project Does Not Know Whether the Requester May Select It

An Application in `red-stage` using project `red-stage` with valid source and destination can pass that project's own policy. That does not prove the person who submitted the request was permitted to pick the stage environment.

Hence, permission to use a profile must be checked before data enters the generator source. AppProject and catalog write permissions protect a design together, each layer answering a different question.

### Evaluate Project Administration Permissions

Changing a project policy can change the permissions of an entire set of apps without touching the template. Permissions to edit AppProject, source registry, cluster registry, and bindings must belong to the proper owners.

Do not handle a new app request by opening wildcard repos/clusters/resources on a project and forgetting about it after the incident passes.

## 12. Multiple Sources Require Controlling the Entire Input Set

If switching from `source` to `sources`, every source must be checked. An app can combine a chart and values from another repo; values data also affects the final manifests.

When `sources` is used, Argo CD ignores the singular `source` field. Do not edit `source.repoURL` and conclude the effective source changed if the Application still has `sources`. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

### Source Contracts Should State Roles Too

For example, a design may specify:

```text
Source 1: approved chart, specific version
Source 2: Red values repo, approved revision, fixed ref
Do not add a third source via normal requests
```

Check URLs, revisions, refs, paths, and rendered outputs across the entire set. Just because only one source produces manifests directly does not make the values source uninfluential.

### Do Not Use templatePatch to Arbitrarily Replace Entire sources from Raw Input

If a dynamic list is needed, serialize/escape with proper types and validate schema/scope first. `toJson` formats strings/structures safely, yet does not decide which sources are allowed.

Do not let a user-supplied `customPatch` field overwrite sources/destinations more broadly than the contract reviewers believe they are approving.

## 13. Inspecting Final Outputs and Rejection Paths

Before a change, build a per-Application inventory:

```text
Application name and namespace:
Final project:
All effective sources, revisions, and paths/charts:
Resolved destination cluster and namespace:
Actual namespace and resource kinds after rendering:
Owners of catalog source, template, and workload:
Sync policy and lifecycle changes:
```

Compare sets before/after: new apps, removed apps, apps changing project, changing source, or changing destination. Do not compare only a few template lines.

### Relationship-Based Checks

A pipeline can perform:

1. Verify schema and the identity of whoever has permission to edit the path/request.
2. Join the request with granted profiles; reject out-of-scope profiles.
3. Verify the full project/source/destination tuple matches the catalog.
4. Check the revision and render the Application via a version-compatible mechanism.
5. Render workloads to inspect resource identities, resource kinds, and actual namespaces.
6. Check effective policies and output the final diff for reviewers.

If valid Kubernetes write paths outside CI must be blocked, use an appropriately scoped admission policy. Kubernetes offers `ValidatingAdmissionPolicy` to declare admission conditions; it does not automatically know business relationships unless expressed in policy/data. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

### Sample Rejection Matrix

| Test input | Expected detection layer |
|---|---|
| Project outside granted profiles | Profile/catalog authorization check |
| `red-dev` paired with destination `red-stage` | Mapping tuple check; project should also reject out-of-scope destination |
| Different repo despite identical path | Source mapping and AppProject source policy |
| Different path inside an allowed repo | Path contract / render checks, not relying on repo allowlist alone |
| Non-existent revision | Pre-merge source check or source read error during reconcile |
| Dev manifest sets `namespace: stage` | Render checks and resource/destination policy |
| Extra file beyond granted app count | Whole-output-set check |
| Tenant edits template/project directly | Appropriate source/Kubernetes governance permissions |

Each test should have an expected outcome at a specific layer. A network or credential failure does not prove the project blocked the bad mapping.

## 14. Lab: Two Profiles, Two Projects, and the Same Catalog Application

The lab uses a dedicated practice instance, with workload namespaces `red-dev` and `red-stage` already provisioned. Platform is the owner of the ApplicationSet CR with dynamic project and the full catalog read by the generator.

Prepare the projects from section 11, catalog from section 8, and ApplicationSet from section 9. Replace URLs consistently; do not use repositories or resources belonging to another deployment exercise.

### 14.1. Minimal Workload Source

The Red repository contains:

```text
apps/catalog/overlays/dev/configmap.yaml
apps/catalog/overlays/stage/configmap.yaml
```

Dev manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: red-dev
data:
  environment: dev
  release: lab-v1
```

Stage manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: red-stage
data:
  environment: stage
  release: lab-v1
```

These are two plain YAML directories for the lab, without needing a Kustomize file yet. If your organization uses Kustomize/Helm, prepare corresponding sources and check namespaces after rendering.

### 14.2. Observe Rendering via Supported Path

With a templated project, do not assume CLI Generate will pass API validation as explained earlier. You can use an appropriate rendering tool verified in CI or an isolated lab controller to observe results.

In this lab, platform creates the CR through the authorized Kubernetes management path; Applications have no automated sync. This is a lab object-creation step to inspect controller outputs, not deploying workloads yet.

Inspect:

```bash
kubectl get applicationset red-controlled-deployments -n argocd -o yaml
kubectl get application red-catalog-dev -n argocd -o yaml
kubectl get application red-catalog-stage -n argocd -o yaml
```

Verify against the table:

| Application | Project | Source path | Destination namespace |
|---|---|---|---|
| red-catalog-dev | red-dev | apps/catalog/overlays/dev | red-dev |
| red-catalog-stage | red-stage | apps/catalog/overlays/stage | red-stage |

Both must use the Red workload repo and granted cluster server. Read actual conditions if apps are missing or the generator reports an error; do not widen permissions before knowing which layer failed.

### 14.3. Intentional Baseline Sync

With a lab identity permitted to read/sync these exact two Applications, inspect source/diff and run:

```bash
argocd app get red-catalog-dev --refresh
argocd app sync red-catalog-dev
argocd app wait red-catalog-dev --sync --health --timeout 180
argocd app get red-catalog-stage --refresh
argocd app sync red-catalog-stage
argocd app wait red-catalog-stage --sync --health --timeout 180
```

An identity with Kubernetes read access checks both ConfigMaps:

```bash
kubectl get configmap catalog-settings -n red-dev -o yaml
kubectl get configmap catalog-settings -n red-stage -o yaml
```

Compare actual namespaces, data, and tracking. Identical ConfigMap names in two namespaces are not the same object.

### 14.4. Test Invalid Mappings Outside the Baseline

First, submit a test proposal pairing project `red-dev` with destination `red-stage` through the catalog check path. Expect the relationship check to fail before merge.

If you need to observe the AppProject layer separately, a lab admin creates a distinctly named test manifest and a scoped test catalog source. Do not modify the baseline and do not enable auto-sync. Read the unauthorized destination error without expanding the project.

To test project selection permissions, try a request where the proposer is not allowed to use the stage profile. It must be rejected at the profile-granting path, even though the `red-stage` tuple is valid with AppProject on its own.

Do not use the fact that a project blocked a bad tuple to infer that every valid project choice is authorized for the requester.

### 14.5. Check the Fixed-Project Alternative

If you want to try project-scoped API/CLI workflows, create a separate design reading only the Red/dev file and fixing `project: red-dev`; do not simultaneously manage the same Applications as the dynamic-project version.

With a fixed-project manifest on a supported version, the CLI can run Generate per granted permissions:

```bash
argocd appset generate red-dev-fixed.yaml -o yaml
```

The preview command still depends on the installation's capabilities, connectivity, and permissions. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Compare permission clarity and governance overhead between both designs before picking a model for production.

## 15. Troubleshooting and Changing Running Scope

| Observation | What to verify |
|---|---|
| Rendered unexpected repo/path | Parameter source, mapping, and effective override/`templatePatch` |
| Catalog readable but workload repo fails | Credentials/permissions for the two separate source paths |
| API rejects templated project | API validation and version's dynamic-project model |
| AppProject rejects repository | Final repo, final project, and source policy |
| Destination name right but wrong cluster | How `name`/`server` is resolved and cluster registry |
| App in dev yet resources specify stage | Actual namespace in manifests/overlays |
| Project permits it yet requester should not pick it | Profile granting path and generator source edit permissions |
| Switched repo/project then app hits permission errors | Credential scope and policies of the new selection tuple |
| New and old apps both manage resources | Application/resource identities and management source changes |

### Changing Destination Does Not Automatically Migrate Resources

Changing a target namespace or cluster can change the identity of desired resource sets. Do not assume this copies data, cleans up the old target, or switches consumers automatically.

Inventory resources/data, ownership, running operations, and how old resources should be retained or cleaned up. If StatefulSets/PVCs exist, data migration is separate work with clear recovery conditions.

### Changing Project Affects Related Permissions

Even when resources stay the same, the new project may have different source/destination/resource policies, different roles, or differently scoped credentials. Also check operators' permissions after moving.

Do not temporarily switch to an overly broad project to "get sync green" and then forget to re-examine what the Git source describes.

### Renaming or Removing Files Still Involves Lifecycle

If generated Application names change or a file leaves generator scope, the controller may process a different set of Applications. Deletion effects still depend on ApplicationSet policies and ownership/finalizer relationships; do not infer them from manual sync being active or prune being off. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Inspect the Application set diff before merging catalog changes. When recovery is needed, fix the authoritative source and inspect both desired state and live resources.

## 16. Expected Outcomes

You should distinguish parameters that change deployment data from parameters that change permission scope. Source, destination, and project must be verified as a coupled selection tied to owners/profiles, not merely as renderable strings.

A satisfactory design has a governed parameter source, clear profile selection permissions, fitting AppProjects, properly scoped credentials, and evidence of the final Applications. When dynamic projects are needed, govern the entire generation source at its corresponding privilege level; when fixed projects meet the requirement, use that simpler boundary to reduce operational overhead.
