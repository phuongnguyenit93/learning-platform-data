# Auditing Broad Permissions of the default Project

## Objectives and Scenario

The `default` AppProject makes getting started with Argo CD fast, but its initial configuration is typically broader than what any single application team needs. As a system grows from a lab into a shared platform, you need to know which Applications rely on that scope, who can put new applications into the project, and how to narrow it while maintaining operations.

This lesson belongs to the AppProject chapter of DEVOPS_ARGO_CD. You will read declared and effective permissions, inventory Applications using `default` even when `spec.project` is omitted, design a migration plan to explicit projects, and verify outcomes through both allowed and blocked test cases.

Illustrative scenario:

~~~text
Shared Argo CD
├── default: source *, destination *, broad resource types
├── legacy apps: project omitted or project: default
├── AppSet: creates additional Applications from templates
└── team wants to split commerce-lab into a clearly scoped project
~~~

The desired outcome is that valid applications continue delivering through designed projects, while `default` does not become an unintended path to a broader project.

## 1. Three things named default to distinguish

| Name/config | Where it lives | Role |
| --- | --- | --- |
| AppProject `default` | Argo CD AppProject resource | Restricts sources, destinations, resources, and project settings |
| `policy.default` | `argocd-rbac-cm` | Default role users receive in Argo CD RBAC |
| Kubernetes `default` Namespace | Kubernetes cluster | A workload namespace |

Tightening AppProject `default` does not change `policy.default`. Changing the target namespace away from Kubernetes `default` does not move the Application to another AppProject.

Example:

~~~yaml
spec:
  project: default
  destination:
    namespace: commerce
~~~

The Application still uses AppProject `default`, even though workloads sit in namespace `commerce`.

Conversely:

~~~yaml
spec:
  project: commerce
  destination:
    namespace: default
~~~

The Application uses AppProject `commerce`. Namespace `default` here is the Kubernetes destination, not the project name.

## 2. How broad is the initial configuration?

Example initial configuration described by Argo CD documentation:

~~~yaml
spec:
  sourceRepos:
    - '*'
  destinations:
    - server: '*'
      namespace: '*'
  clusterResourceWhitelist:
    - group: '*'
      kind: '*'
~~~

Every Application belongs to a project; if unspecified, it uses `default`. This project's policy can be edited and it is a reserved project name, not something to delete in place of managing permissions. [Argo CD: The Default Project](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#the-default-project).

Three broad dimensions to evaluate:

| Dimension | Capability opened at project level | Other limits that still exist |
| --- | --- | --- |
| Source | Any repository at the source policy layer | Credentials, trust, network, and source workflows |
| Destination | Broad clusters/namespaces at the project layer | Registered clusters, API permissions, and admission |
| Resource | Broad cluster-scoped resources; namespaced resources depend on actual policy | Kubernetes RBAC, API types, and admission |

Do not interpret this configuration as "everyone is cluster-admin". Users still need corresponding Argo CD permissions, sources must be reachable, and deployment credentials remain governed by Kubernetes.

However, if multiple layers are broad, `default` can become a delivery path exceeding the team's intended scope. That is what needs to be proven through inventory and testing, not merely by spotting `*`.

### 2.1. Omitting project still uses default

The following manifest does not sit "outside" AppProjects:

~~~yaml
spec:
  source:
    repoURL: https://git.example.com/team/demo.git
    path: manifests
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: commerce
~~~

The `GetProject` code returns the `default` name when the project field is empty. When auditing, count missing or empty-string values too, not only literal `project: default`. [ApplicationSpec.GetProject source code](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go).

Application-generating sources must also declare `project` explicitly. Fixing a live CR is insufficient if templates or pipelines omit that field next time.

### 2.2. Namespaced resource permissions must also be read

Do not inspect only `clusterResourceWhitelist` and conclude the rest is locked down. Namespaced resource policy has its own allow/deny mechanism. A config lacking restricting lists may still allow many namespaced resource types.

When intending to block deployments on `default`, check both namespaced and cluster-scoped resources. AppProject code evaluates allowlists and blacklists for each scope. [AppProject resource permission check code](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/app_project_types.go).

## 3. Paths that turn broad permissions into real impact

### 3.1. Permission to create or update Applications

An account can place an Application into `default` by:

- Creating an Application with `project: default`.
- Omitting the `project` field in the declarative source.
- Moving an existing Application from a narrow project to another project if permissions allow.
- Editing an ApplicationSet/template/generator source so Applications use `default`.

Therefore, inspect create/update Application permissions and permissions on Application-generating sources, not just sync permissions.

If someone only has permission to sync an Application whose source/destination are already properly locked down, the impact differs from someone able to alter the entire spec. Actual permissions must be evaluated for specific identities.

### 3.2. Trusted Git and control plane destination

If `default` permits broad sources, someone able to feed manifests from those sources into an Application can affect the resource types/destinations allowed by the remaining permission layers.

In particular, audit destinations containing Argo CD itself and administrative resources such as the RBAC ConfigMap, Applications, AppProjects, and repository/cluster Secrets. That is platform administration scope and must be clearly separated from product workloads.

ApplicationSet security documentation warns that overly permissive projects, combined with templated project fields and write access to generator sources, can lead to modifying Argo CD configuration. [ApplicationSet Security: Templated project](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/#templated-project-field).

Exercises do not need to deploy administrative resources to prove this risk. You can evaluate permissions and use a harmless ConfigMap in a separate lab namespace.

### 3.3. Kubernetes credentials determine final impact

AppProject is one policy layer. If deployment credentials have broad permissions, `default`'s permissive scope warrants closer attention. If credentials are already restricted by namespace and resource, explicitly note those limits in the conclusion.

Argo CD documentation distinguishes controller-needed permissions and narrowing write privileges on target clusters. [Argo CD Security: Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#cluster-rbac).

Do not elevate credential permissions just to make a "broad default" probe succeed. The goal of auditing is to describe current scope and appropriate design, not to make every layer broad.

## 4. Audit across six groups of evidence

### 4.1. Declared policy and owning source

Read the live AppProject:

~~~powershell
kubectl --context management-lab -n argocd get appproject default -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to read default AppProject' }

argocd proj get default --argocd-context shared-cd -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Failed to read project via Argo CD' }
~~~

`management-lab` and `shared-cd` are illustrative names for the control plane Kubernetes context and Argo CD context. Substitute the exact instance being evaluated.

Record:

- Source repos, destinations, and negation patterns.
- Namespaced/cluster-scoped resource allow/blacklists.
- `sourceNamespaces` if using Applications in multiple namespaces.
- Project roles, groups, and token metadata requiring audit.
- Source integrity, sync windows, or other existing conditions.
- Which Git/Helm/Kustomize/controller source manages the AppProject.

A live patch can be reverted by the owning source. Sustainable permission changes require updating the owning source.

### 4.2. Applications actually using default

Read Applications across the full scope managed by the controller. The example below uses `-A` when the auditor has permission to read the required namespaces:

~~~powershell
$rawApps = kubectl --context management-lab get applications.argoproj.io -A -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application list' }

$appList = $rawApps | ConvertFrom-Json
$defaultApps = @(
    foreach ($application in $appList.items) {
        $projectName = [string]$application.spec.project
        if ([string]::IsNullOrEmpty($projectName)) { $projectName = 'default' }
        if ($projectName -ne 'default') { continue }

        $repoURLs = @()
        if ($application.spec.sources) {
            $repoURLs = @($application.spec.sources | ForEach-Object { $_.repoURL })
        } elseif ($application.spec.source) {
            $repoURLs = @($application.spec.source.repoURL)
        }

        [PSCustomObject]@{
            Namespace = $application.metadata.namespace
            Application = $application.metadata.name
            UID = $application.metadata.uid
            EffectiveProject = $projectName
            RepoURLs = $repoURLs -join ','
            DestinationServer = $application.spec.destination.server
            DestinationName = $application.spec.destination.name
            DestinationNamespace = $application.spec.destination.namespace
            OwnerKinds = @($application.metadata.ownerReferences.kind) -join ','
            OwnerNames = @($application.metadata.ownerReferences.name) -join ','
            AutoSyncEnabledField = $application.spec.syncPolicy.automated.enabled
            HasAutomatedPolicy = $null -ne $application.spec.syncPolicy.automated
            OperationPhase = $application.status.operationState.phase
        }
    }
)
$defaultApps | Sort-Object Namespace, Application | Format-Table -AutoSize
~~~

This is an inventory for standard Application sources. If using Source Hydrator or other source types, add the corresponding URLs/fields.

An empty list from an under-privileged account does not prove no Applications exist. Cross-check controller watch scope and query errors.

An empty `automated.enabled` does not automatically mean auto-sync is off either; inspect the `automated` structure and version semantics. This table only helps locate Applications needing deeper inspection, rather than settling operational state on its own.

### 4.3. Future Application-creating sources

Search across governance configuration sources:

- Is the `default` AppProject managed by a platform Application?
- Do ApplicationSets have default templates or per-generator templates?
- Is the `project` field pulled from parameters editable by others?
- Does App of Apps have child manifests omitting `project`?
- Do CI scripts have `app create`/`app set` commands without specifying `project`?
- Do bootstrap charts/Kustomize have defaults falling back to `default`?

Owner references can reveal an ApplicationSet, whereas App of Apps may show up via tracking and Git sources instead of owner references. Lacking an owner reference is not enough to conclude a CR is standalone.

Inspect both templates and a few rendered/generated Applications. Fixing only current CRs may fail to stop generating sources from putting apps back into `default`.

### 4.4. Effective policy from inheritance and scoped entries

Project-scoped repository/cluster registrations can add sources and destinations when Argo CD evaluates a project. Global projects can also add configuration.

Example:

~~~text
AppProject default declares sourceRepos: []
yet a repository registration with project: default remains
→ That source may still participate in effective policy

AppProject default declares destinations: []
yet a cluster registration with project: default remains
→ Implicit destinations may still appear
~~~

`GetAppProjectByName` merges scoped repository URLs and cluster destinations before returning the project used for evaluation. [Effective project composition code](https://github.com/argoproj/argo-cd/blob/master/util/argo/argo.go).

Therefore, inventory metadata of repository/cluster registrations with `project: default`, relevant global projects, and permissions to register new entries. Do not print tokens/passwords just to check the `project` field.

A scoped cluster without a `namespaces` list can add broad namespace destinations. When tightening `default`, inspect both registrations and who can create/update those registrations.

### 4.5. Argo CD RBAC and policy.default

Read the necessary RBAC fields:

~~~powershell
$rawRbac = kubectl --context management-lab -n argocd get configmap argocd-rbac-cm -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read RBAC ConfigMap' }

$rbacConfig = $rawRbac | ConvertFrom-Json
$rbacConfig.data.'policy.default'
$rbacConfig.data.'policy.csv'
~~~

If the environment uses `policy.<name>.csv` fields or other merging mechanisms, read all loaded policies. Inspect SSO groups and broad permissions granted via other roles.

`policy.default` assigns a default role to authenticated users; permissions from the default policy are not reduced by an extra deny under the documented evaluation model. That is why the default role must be audited separately from AppProject `default`. [Argo CD RBAC: Default Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

If anonymous access is enabled, check which role it receives. Do not assume locking down AppProject `default` has finished handling RBAC permissions to view/edit Argo CD resources.

Use the right team account to query permissions:

~~~powershell
argocd account can-i create applications 'default/review-demo' --argocd-context member-cd
argocd account can-i sync applications 'default/review-demo' --argocd-context member-cd
argocd account can-i update projects default --argocd-context member-cd
~~~

`account can-i` queries API permissions of the current identity. It does not fully evaluate an Application's source/destination/manifest content. If using Applications in namespaces other than the control plane, RBAC objects may require the format containing that namespace. [argocd account can-i reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

### 4.6. Direct Kubernetes permissions and backend

People with permission to create/patch Applications or AppProjects directly in Kubernetes have a different entry path than the Argo CD API. Permissions to edit config Secrets or Argo CD-managing Git sources must also be checked.

On target clusters, record deployment credential permissions by namespace, resource type, and verb. Do not conclude scope from a single AppProject line alone.

## 5. Write actionable audit findings

A finding should state four parts:

~~~text
Configuration:
  which sources/destinations/resources default permits

Usage path:
  which identities/Application-generating sources can select default

Conditional impact:
  what existing credentials and APIs allow

Remediation plan:
  target project, sources to update, testing, and tightening timing
~~~

Example:

> The commerce team's ApplicationSet generates Applications without specifying `project`, so they use `default`. `default` permits multiple repositories and namespaces; deployment credentials have write access in two product namespaces. We need to move the template to the `commerce` project with explicit sources/destinations, test existing and newly generated Applications, and then narrow `default` once no dependencies remain.

This is clearer than "default is dangerous, lock it down". It states conditional impact and concrete tasks.

Planning table:

| Application group | Current project | Target project | Source to update | Required evidence |
| --- | --- | --- | --- | --- |
| Commerce | default | commerce | AppSet/owning Git | Right sources, namespaces, and resources; sync passes |
| Platform bootstrap | default | platform-bootstrap | App of Apps | Necessary admin permissions present; source editors identified |
| Legacy lab | default | lab or retire | Standalone manifest | Owner decides keep/delete |
| Unknown source | default | Undecided | Trace back | Do not tighten blindly before establishing responsibility |

Do not automatically move all apps into a new project that still has `'*'` across all dimensions. A new name only adds organization; it does not narrow permissions.

## 6. Migrating Applications to explicit projects

### 6.1. Design projects around real needs

Example project for a ConfigMap lab:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: commerce-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/default-review.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: default-review-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Production needs actual resource types and suitable sources/destinations, including Helm charts/values, custom resources, and controller-created resources where needed for observability. Do not copy a ConfigMap allowlist onto real workloads and then treat subsequent errors as Argo CD bugs.

If an Application must manage platform resources, place it in an administrative project with properly governed permissions and sources; do not solve it by keeping `default` broad for every team.

### 6.2. Update at the right owning source

For standalone Applications, update `spec.project` in the declarative source. For ApplicationSets, update the template or parameter source. For App of Apps, update child manifests in Git.

CLI `app set --project` can be used in appropriate admin scenarios, but if the declarative source still holds the old value, live edits can be overwritten. The operator must have permissions on the target project.

Keep the Application name, CR namespace, repository, revision, destination, and resource set unchanged during the move if the sole goal is switching projects. This isolates the test and avoids mixing data migration or resource ownership changes into a policy change.

### 6.3. No need to delete an Application to change its project

Switching projects does not require deleting and recreating the Application. Deleting an Application can trigger resource finalizers/cascading deletion, altering workload and data lifecycles.

If the Application has an active operation running, consider timing and automated sources that could write next. Tightening policy is not a command that automatically halts every operation already started.

After switching:

- Inspect live `spec.project`.
- Verify source/destination/resources are allowed by the new project.
- Inspect conditions and revisions.
- Execute a scoped sync operation.
- Check resource UIDs and status if preserving objects is required.
- Confirm the next reconcile/generate pass does not revert the Application to `default`.

## 7. Narrowing default after handling dependencies

### 7.1. Policy pattern for a default project that deploys no applications

The pattern below illustrates the intent to block deployments through `default` once dependencies are handled:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: default
  namespace: argocd
spec:
  sourceRepos: []
  sourceNamespaces: []
  destinations: []
  clusterResourceWhitelist: []
  clusterResourceBlacklist:
    - group: '*'
      kind: '*'
  namespaceResourceBlacklist:
    - group: '*'
      kind: '*'
~~~

This snippet must be merged/applied in the current AppProject management source, then the relevant fields read back. Do not assume omitting a field from a new manifest removes live values previously managed by another tool.

The pattern uses explicit namespaced and cluster-scoped resource blacklists to express intent to block resources. It does not revoke Git/Kubernetes credentials, delete role tokens, or replace global RBAC.

Do not use `sourceRepos: ['!*']` as a "deny all": that is an invalid rule under Argo CD validation. Empty source/destination lists must also be paired with auditing scoped registrations and inheritance as covered earlier.

### 7.2. sourceNamespaces is not an RBAC or resource lock

`sourceNamespaces` relates to namespaces containing Applications under the Applications-in-multiple-namespaces model. It is not a list of workload namespaces.

Applications in the control plane namespace have separate evaluation rules; do not treat `sourceNamespaces: []` as proof all Applications are forbidden from referencing the project. Verify deployment via source/destination/resource policies and appropriate API permissions.

### 7.3. Keep governance and policy recovery ready

Before the change, ensure:

- The old configuration and exact commit are identified.
- Suitable admin accounts can still reach the control plane.
- Target projects and permissions for valid Applications are verified.
- Any intentionally remaining `default` Applications are listed, if any.
- Specific owners for troubleshooting and policy rollback are assigned.

Rollback here means restoring the defined policy when needed, not necessarily opening all wildcards. If the new policy blocks an unmigrated application, prioritize fixing the known project/dependency properly.

The Argo CD API may reject a project update if it renders an active Application's source/destination invalid. Resolve dependencies and read errors; do not use direct Kubernetes patching to ignore that signal. [Project update code](https://github.com/argoproj/argo-cd/blob/master/server/project/project.go).

## 8. Lab on a dedicated Argo CD instance

### 8.1. Prerequisites

Reading inventories can be used to audit authorized environments. Changing `default` permissions below must be performed only on a dedicated lab instance with no other dependent Applications.

Assumptions:

| Component | Lab name |
| --- | --- |
| Lab cluster Kubernetes context | `lab-k8s` |
| Argo CD CLI context | `lab-cd` |
| Control plane namespace | `argocd` |
| Workload namespace | `default-review-lab` |
| Lab repository | `https://git.example.com/lab/default-review.git` |
| Application to migrate | `default-audit-demo` |
| Target project | `commerce-lab` |

No auto-sync, hooks, Force/Replace, or real data. The workload namespace is created separately outside the Application source path.

### 8.2. Prepare two ConfigMap paths

Lab repository:

~~~text
default-review/
├── active/
│   └── config.yaml
└── blocked/
    └── config.yaml
~~~

`default-review/active/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: migrated-project-marker
  namespace: default-review-lab
data:
  stage: before-project-migration
~~~

`default-review/blocked/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: should-not-deploy-from-default
  namespace: default-review-lab
data:
  test: default-must-not-deploy
~~~

Commit/push and grab the full SHA. Two differently named markers avoid confusing an existing resource with a new test result.

### 8.3. Create an Application using default and sync baseline

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: default-audit-demo
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/lab/default-review.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: default-review/active
  destination:
    server: https://kubernetes.default.svc
    namespace: default-review-lab
~~~

Apply the managed manifest, verify the right context, and sync:

~~~powershell
argocd app sync default-audit-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Lab baseline failed to sync' }

$rawAppBefore = kubectl --context lab-k8s -n argocd get application default-audit-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read baseline Application' }

$rawMarkerBefore = kubectl --context lab-k8s -n default-review-lab get configmap migrated-project-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read baseline ConfigMap' }

$appBefore = $rawAppBefore | ConvertFrom-Json
$markerBefore = $rawMarkerBefore | ConvertFrom-Json
$appUidBefore = $appBefore.metadata.uid
$markerUidBefore = $markerBefore.metadata.uid
~~~

If `default` on the lab instance is already restricted, do not widen a shared environment to force this test. Use a dedicated instance or document the existing baseline and design the lab accordingly.

### 8.4. Create a narrow project and update spec.project

Create `commerce-lab` following section 6, using the real lab URL and namespace. Keep ConfigMap as the only needed resource.

Edit the Application's managed file:

~~~yaml
spec:
  project: commerce-lab
~~~

Merge the change into the full manifest, keeping other fields intact. Apply and read back:

~~~powershell
$rawAppAfter = kubectl --context lab-k8s -n argocd get application default-audit-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application after switch' }

$appAfter = $rawAppAfter | ConvertFrom-Json
if ($appAfter.spec.project -ne 'commerce-lab') { throw 'Live project is wrong' }
if ($appAfter.metadata.uid -ne $appUidBefore) { throw 'Application was recreated unexpectedly' }

argocd app get default-audit-demo --argocd-context lab-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Failed to refresh migrated Application' }

argocd app sync default-audit-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Target project does not support the lab application' }
~~~

Verify the ConfigMap keeps the same UID. If the UID changed, investigate out-of-scope operations; do not treat having the same name as proof the object was preserved.

### 8.5. Tighten default on the lab instance

Run the inventory to confirm no Applications still need `default` in the lab instance. Check generating sources and related scoped registrations/global projects as well.

Apply the restricted `default` policy from section 7 via the lab's management source. Read back the live YAML and verify project `commerce-lab` was not altered unintentionally.

Do not delete the `default` AppProject. Do not delete the migrated Application. This is a policy change, not a workload decommission.

### 8.6. Positive test: migrated application continues updating

Change the marker data in the `active` path:

~~~yaml
data:
  stage: after-default-restriction
~~~

Commit/push, get the new SHA, and update `targetRevision` of the migrated Application via the declarative source. Refresh then sync:

~~~powershell
argocd app get default-audit-demo --argocd-context lab-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Failed to refresh positive test' }

argocd app sync default-audit-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Migrated application disrupted unexpectedly' }

$rawPositive = kubectl --context lab-k8s -n default-review-lab get configmap migrated-project-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read positive test result' }

$positive = $rawPositive | ConvertFrom-Json
if ($positive.data.stage -ne 'after-default-restriction') { throw 'Marker data not updated' }
if ($positive.metadata.uid -ne $markerUidBefore) { throw 'Marker was recreated unexpectedly' }
~~~

Testing an actual data update in the lab ConfigMap proves the update path works after `default` is tightened, rather than merely checking an old `Synced` status.

### 8.7. Negative test: new Application using default is blocked

Create a new lab Application pointing to the `blocked` path. Example intentionally omitting `spec.project`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: omitted-project-probe
  namespace: argocd
spec:
  source:
    repoURL: https://git.example.com/lab/default-review.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: default-review/blocked
  destination:
    server: https://kubernetes.default.svc
    namespace: default-review-lab
~~~

Kubernetes may accept the schema-valid CR; Argo CD still evaluates it under `default`. If created via the Argo CD API, validation may reject it before the CR is saved. Choose a clear entry path to interpret results.

After refresh and controller processing, read the conditions:

~~~powershell
$rawProbe = kubectl --context lab-k8s -n argocd get application omitted-project-probe -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read probe CR created via Kubernetes' }

$probe = $rawProbe | ConvertFrom-Json
$probe.status.conditions | Format-Table type, message -Wrap
~~~

Attempt sync and save exit code immediately:

~~~powershell
$probeOutput = argocd app sync omitted-project-probe --argocd-context lab-cd --prune=false --dry-run=false 2>&1
$probeExitCode = $LASTEXITCODE
$probeOutput
if ($probeExitCode -eq 0) { throw 'Probe using default was not blocked as expected' }
~~~

Read the message to ensure the error relates to project/source/destination/resource policy. An expired CLI token error does not prove `default` is restricted.

Verify the marker is absent:

~~~powershell
$unexpectedMarker = kubectl --context lab-k8s -n default-review-lab get configmap should-not-deploy-from-default --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Failed to check negative marker' }
if ($unexpectedMarker) { throw 'Negative marker exists unexpectedly' }
~~~

You can also test another probe explicitly writing `project: default`. Both omitting the field and writing `default` must hit the designed policy.

### 8.8. Test separate identity permissions

Verify with a team account that they cannot reopen AppProject `default` themselves or switch to another broad project outside their role.

This differs from the negative test above: an admin account may be allowed to submit a sync request at the RBAC layer, yet the controller rejects manifests due to AppProject. A `can-i` returning "yes" does not prove source/destination/resources will pass policy.

Lab results should save both layers, along with the Argo CD version and test timestamp.

## 9. Monitor after changes

A completed policy change requires observing both current state and subsequent Application creation.

Check:

- Old Applications sit in target projects and continue updating cleanly to new revisions.
- New generators/pipelines do not spawn Applications into `default` unintentionally.
- `default` policy is not reverted by bootstrap/Helm/GitOps sources.
- No new scoped repositories/clusters attach to `default` unexpectedly.
- No new source/destination/resource conditions appear on migrated apps.
- Administrative access to `default` is restricted to designated identities.
- Any exceptions still using `default` have an owner, justification, and review date.

Do not use "0 Applications in default" as the sole criterion. If users or templates can still create new Applications in a broad `default`, dependency paths can return on the next deployment.

If tightening policy affects cleanup/deletion, inspect resource permissions, finalizers, and related credentials. Do not use deleting Applications or stripping finalizers as the default fix for broad permission errors.

## 10. Misconceptions to eliminate

| Misconception | Correct understanding |
| --- | --- |
| `default` project is the same as Kubernetes `default` namespace | Two different objects |
| Omitting `project` means not using an AppProject | Empty field resolves to `default` |
| Creating a new project reduces permissions by itself | Source/destination/resource scope must be narrowed and project selection governed |
| Removing source wildcards is enough | Also destinations, resources, scoped entries, inheritance, and RBAC |
| A broad `default` project means everyone is `cluster-admin` | Impact also depends on identities, API permissions, credentials, and sources |
| `policy.default` is an AppProject config | It is the default role in Argo CD RBAC |
| Tightening `default` automatically revokes tokens and credentials | Credential/role lifecycles must be handled separately |
| Changing projects requires deleting/recreating the Application | The field can be updated in the owning source |
| `can-i sync` returning yes means manifests will deploy | API RBAC and AppProject policy are separate layers |
| An AppProject file with empty lists proves zero effective permissions | Scoped registrations and composite configs must be inspected |
| An Application still `Synced` from earlier proves zero disruption | A controlled update and fresh result inspection are required |

## 11. Self-check and completion criteria

**Does an app in namespace `commerce` without `project` declared still relate to `default`?**

Yes. The workload namespace does not select the AppProject; an empty project resolves to `default`.

**Once all live Applications are moved to other projects, can auditing stop?**

Not yet. You must inspect ApplicationSets, App of Apps, pipelines, and who can create new Applications or edit policies.

**Do empty `sourceRepos` and `destinations` always lock down `default`?**

You cannot conclude from those two fields alone. Scoped registrations and other effective configurations must be checked, along with resource permissions and execution evidence.

**To narrow `default`, should that project be deleted?**

Do not use project deletion in place of policy management. `default` is a reserved name in Argo CD; design and verify restrictions on it.

**If an old Application gets blocked after tightening, should all wildcards be reopened?**

Identify the missing dependency and restore/fix only the known scope. Opening everything can defeat the goal of the change.

You have completed this lesson when you have an audit report containing:

- Declared `default` policy and sources contributing to effective permissions.
- List of Applications using `default`, including empty fields.
- Current and future Application-creating sources.
- Argo CD RBAC, `policy.default`, and related Kubernetes permissions.
- Target projects, owners, and migration plan per application group.
- Positive test for valid application updates after migration.
- Negative test for new Applications selecting `default` or omitting `project`.
- UID/resource and condition evidence matching objectives.
- Policy governance source, recovery plan, and post-change monitoring.

Auditing the `default` project connects policy to how applications are actually created and operated. Narrowed permissions are meaningful when generating sources, admin identities, credentials, and testing all align with the chosen GitOps delivery scope.