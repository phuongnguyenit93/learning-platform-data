# Managing ApplicationSets with Git and Determining Ownership

An ApplicationSet can alter an entire group of Applications. Therefore, putting the set's YAML into Git is only the first step: you need to know which object brings that YAML into the cluster, who approves changes, which controller manages each layer, and who is responsible when stopping or handing over the system.

This lesson builds a GitOps workflow with a clear path from commit to ApplicationSet and generated Applications. The lab uses two environments with ConfigMaps to observe ownership, without complex workloads. After this lesson, you can pinpoint the right edit site, prove changes reached each layer, and hand over responsibility without accidentally recreating applications.

## 1. Separating Four Meanings of "Ownership"

In operations, the single word "ownership" often refers to multiple distinct relationships:

| Relationship | Question to answer | Appropriate evidence |
| --- | --- | --- |
| Human responsibility | Which team approves changes, is on-call, and handles incidents? | Ownership record, Git groups, review rules, on-call schedule |
| Declarative source | Which file, repository, and revision define the ApplicationSet config? | Managing Application's source and manifests in Git |
| Argo CD resource management | Which Application is tracking and syncing this ApplicationSet? | Resource tree, Application status, tracking metadata per installation config |
| Kubernetes lifecycle relationship | Which ApplicationSet owns a generated Application? | `metadata.ownerReferences`, including the set's name and UID |

A label like `governance.example.com/delivery-owner: platform-delivery` helps query responsibility. It does not grant Argo CD permissions, add Git reviewers, or replace Kubernetes owner references.

The ApplicationSet controller attaches an owner reference from each generated Application to the set. Deleting the set can thus affect Applications and workloads; also check finalizers and deletion policies. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

For the managing Application → ApplicationSet relationship, Argo CD typically uses resource tracking. Do not expect a Kubernetes owner reference from the set back to the managing Application to trace the Git source. Tracking can use annotations or labels depending on installation settings. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

For example: the platform team owns templates and controllers; the checkout team owns application content. Application `fleet-owner` syncs set `ownership-lab`, and the set generates `owned-config-dev` and `owned-config-qa`. These are complementary roles, not four names for one object.

## 2. Designing the Path from Git to the Cluster

An easy-to-trace structure is:

```mermaid
flowchart TD
    Review[Reviewers and Git rules] --> Repo[Governance repository]
    Repo --> Parent[Application fleet-owner]
    Parent --> Set[ApplicationSet ownership-lab]
    Set --> Dev[Application owned-config-dev]
    Set --> QA[Application owned-config-qa]
    Dev --> DevCM[ConfigMap in owner-dev]
    QA --> QACM[ConfigMap in owner-qa]
```

The managing Application reads a Git directory containing the ApplicationSet. The ApplicationSet controller reads the set configuration existing in the cluster and generates Applications. The application controller continues processing each Application's source/destination to sync workloads.

There are three separate events to verify:

1. The new commit was merged into the revision tracked by the managing Application.
2. The managing Application synced the ApplicationSet manifest from that commit.
3. The set reconciled the Applications; each Application deployed the desired workload revision if workloads changed.

`Synced` on the managing Application only confirms the status of resources managed by that Application. It does not prove all workloads in all child Applications are running properly. Conversely, a Healthy child Application does not prove the set in the cluster matches Git.

Argo CD supports declaring Applications and configs via Kubernetes manifests. Initial bootstrap can be done by an administrator creating the managing Application; afterward files are managed through the agreed Git path. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Place the bootstrap file outside the directory it reads so the Application does not accidentally manage itself in the lab. Specify a narrow source path rather than recursing the entire repository and lumping projects, workloads, and all sets into a single Application.

## 3. Defining Edit and Approval Permissions

Write access to a repository containing ApplicationSets directly impacts what the controller is instructed to create. Templates can change projects, sources, destinations, or Application counts. Therefore, anyone editing governance manifests must be treated as editing a delivery mechanism, not merely editing one workload's config.

ApplicationSet docs require administrators to control edit access to sets and generator data sources, noting especially templated project fields. The lab uses a fixed project, List generator, and protected governance repository to reduce inputs requiring checks. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

A practical responsibility model might include:

| Task | Primary responsible group | Required participants |
| --- | --- | --- |
| Template, generator, lifecycle policies | Platform delivery team | Argo CD ops team, workload owners when impacted |
| Workload code and configuration | Service team | Platform when destination or permissions change |
| Project, cluster credentials, RBAC | Argo CD administrators | Security or cluster admin per organization |
| Approve deleting environments, sets, or renames | Environment owner and platform | Data owners |
| Controller incident response | Platform on-call | Workload owners to assess impact |

This table is a role assignment model, not a permission config. It must be mapped to Git groups, review rules, Argo CD RBAC, and enforced Kubernetes RBAC.

For GitHub, an example `.github/CODEOWNERS`:

```text
/appsets/ownership-lab/ @example/platform-delivery
/bootstrap/ @example/platform-admins
/workloads/ownership-demo/ @example/demo-service
/docs/appset-ownership.md @example/platform-delivery
/.github/CODEOWNERS @example/platform-admins
```

Replace organization and teams with real values. `CODEOWNERS` requests reviews; to require approval before merge, configure matching branch protection on your Git host. On GitHub, listing two owners on one pattern does not automatically require approval from both teams. Design dedicated rules if your organization needs multi-party approval. [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Argo CD API/UI permissions and direct Kubernetes write access are two separate paths. Argo CD rules for `applicationsets` do not replace Kubernetes RBAC for accounts able to `kubectl apply` sets; permission to sync the managing Application is also a path bringing manifests into the cluster. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

A project permitting creation of governance resources in the Argo CD namespace must be treated as privileged scope. Restricting output kinds reduces config mistakes, yet does not make a repository containing ApplicationSets a safe area for arbitrary edits. [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

## 4. Document Ownership Enough for On-Call Use

Records should attach to the stable identity of the set, not merely the author of the initial commit. Example content for the lab's `docs/appset-ownership.md`:

```yaml
identity:
  argoInstance: training-lab
  namespace: argocd
  applicationSet: ownership-lab
  managerApplication: fleet-owner
source:
  repository: https://git.example.com/platform/gitops-training.git
  revisionPolicy: protected-main
  manifestPath: appsets/ownership-lab/ownership-lab.yaml
responsibility:
  deliveryTeam: platform-delivery
  workloadTeam: demo-service
  escalation: platform-oncall
review:
  templateAndGenerator: platform-delivery
  projectAndCredentials: platform-admins
operations:
  runbook: https://docs.example.com/runbooks/ownership-lab
  emergencyChangeRecord: required
  retirementDecisionOwner: platform-delivery
```

This is an organization-defined descriptive record, not a CRD to apply. URLs and team names are examples only.

Other useful details include cluster/namespace scope, expected Application count, generator dependencies, deletion approver, and latest handover evidence. Do not record tokens, passwords, or Secret contents in records or annotations.

Use labels for short filterable keys such as team, environment, and `set-key`. Use annotations for record URLs or runbooks. If you declare metadata on the ApplicationSet and want to see it on child Applications, declare it correspondingly in `spec.template.metadata`; these are two separate metadata layers.

## 5. Git Change Workflow

A good pull request shows reviewers the generated impact in addition to the YAML diff. For each change, state clearly:

- Which Applications are created, updated, or no longer in generator output.
- Whether any Application `namespace/name` identity changes.
- Whether project, source, destination, or auto-sync/prune changes.
- Whether inputs exist outside the Git manifest: cluster labels, SCM, pull requests, plugins, or another generator repository.
- Who must sync and what evidence confirms completion.

The path should be edit manifest → render/preview → review → merge → sync managing Application → observe ApplicationSet → verify relevant Applications and workloads. A successful preview does not prove the controller actually applied it or that workload credentials have sufficient permissions.

Distinguish three policy groups:

| Location | Directly controls |
| --- | --- |
| `Application fleet-owner.spec.syncPolicy` | Syncing the ApplicationSet manifest from Git to the cluster |
| `ApplicationSet.spec.syncPolicy` | Policy on generated Applications and adding workload-preserving finalizers |
| `ApplicationSet.spec.template.spec.syncPolicy` | Each child Application's sync configuration for workloads |

Disabling auto-sync on `fleet-owner` does not stop an ApplicationSet already existing in the cluster. Similarly, omitting workload auto-sync does not stop the set from creating or updating Application objects.

`applicationsSync: create-update` can block the set from deleting Applications when generator output changes. It is not a delete lock on the set itself, and the controller's `--policy` flag can take precedence over per-set policy if overrides are not enabled. Check the effective policy before relying on it for lifecycle protection. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

In the lab, both the managing Application and child Applications sync manually. The set still reconciles normally; `preserveResourcesOnDeletion: true` is chosen for new lab resources. Do not use deletion-policy edits as a substitute for reviewing the list of affected objects.

## 6. Lab: Bootstrapping an Application That Manages an ApplicationSet

### 6.1. Prepare an Isolated Environment

Run examples only in a designated lab cluster. You need Argo CD and a working ApplicationSet controller, server-compatible CLI, `kubectl`, Git, and `jq`. The shell snippets below use Bash; PowerShell requires adjusting variable assignment, line continuation, and quoting. The lesson provides commands for learners to practice.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Confirm the Argo context points to the right installation and the Kubernetes context points to the right management cluster. Destination `https://kubernetes.default.svc` in the lab is the installation's internal cluster, not an arbitrary cluster from your current terminal context.

Prepare a repository readable by Argo CD with this structure:

```text
bootstrap/
  ownership-projects.yaml
  fleet-owner.yaml
appsets/
  ownership-lab/
    ownership-lab.yaml
workloads/
  ownership-demo/
    configmap.yaml
docs/
  appset-ownership.md
.github/
  CODEOWNERS
```

Replace all `git.example.com` URLs with your repository across all manifests and projects. Repository read credentials are configured by administrators via the proper Secret management mechanism; do not put credentials in these files.

Verify that names `fleet-owner`, `ownership-lab`, `owned-config-dev`, and `owned-config-qa` are not already used by other objects in the `argocd` namespace. If they exist, stop and identify the owner first instead of overwriting to "continue the lab". Prepare two dedicated namespaces `owner-dev` and `owner-qa`; do not use namespaces with real workloads.

```bash
kubectl --context "$KUBE_CONTEXT" create namespace owner-dev
kubectl --context "$KUBE_CONTEXT" create namespace owner-qa
```

If a namespace already exists, inspect its contents and confirm it is dedicated to the lab rather than ignoring the error and continuing.

### 6.2. Create Projects with Specific Output Scopes

Contents of `bootstrap/ownership-projects.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: owner-admin
  namespace: argocd
spec:
  description: Admin-controlled ApplicationSet delivery lab
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: ApplicationSet
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: owner-workloads
  namespace: argocd
spec:
  description: ConfigMaps for ownership lab workloads
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: owner-dev
    - server: https://kubernetes.default.svc
      namespace: owner-qa
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project `owner-admin` only lets the managing Application deploy kind `ApplicationSet` in `argocd`. Permission to create ApplicationSets still carries high administrative impact: someone editing the template can request creating Applications in another project unless additional controls exist. Use this project only for trusted governance repositories and approvers.

An administrator bootstraps the projects after reviewing the manifest:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/ownership-projects.yaml
```

### 6.3. Declare the Minimal Workload

Contents of `workloads/ownership-demo/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  labels:
    training.example.com/lab: appset-ownership
data:
  purpose: observe-management-ownership
```

Do not declare a namespace here; the two Applications will deliver the same manifest into two separate namespaces. Two ConfigMaps with the same name in different namespaces are not the same object.

### 6.4. Declare the ApplicationSet in Git

Contents of `appsets/ownership-lab/ownership-lab.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: ownership-lab
  namespace: argocd
  labels:
    governance.example.com/delivery-owner: platform-delivery
    governance.example.com/set-key: ownership-lab
  annotations:
    governance.example.com/owner-document: https://docs.example.com/owners/ownership-lab
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - environment: dev
            targetNamespace: owner-dev
          - environment: qa
            targetNamespace: owner-qa
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'owned-config-{{ .environment }}'
      labels:
        governance.example.com/delivery-owner: platform-delivery
        governance.example.com/workload-owner: demo-service
        governance.example.com/set-key: ownership-lab
        governance.example.com/environment: '{{ .environment }}'
      annotations:
        governance.example.com/owner-document: https://docs.example.com/owners/ownership-lab
    spec:
      project: owner-workloads
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: workloads/ownership-demo
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .targetNamespace }}'
      syncPolicy: {}
```

Application names depend on stable environments, not on the names of responsible teams. When transferring responsibility to another team, metadata and permissions can change while keeping identities intact.

### 6.5. Declare the Managing Application

Contents of `bootstrap/fleet-owner.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: fleet-owner
  namespace: argocd
  labels:
    governance.example.com/delivery-owner: platform-delivery
spec:
  project: owner-admin
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: appsets/ownership-lab
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

This Application has no auto-sync, no deletion finalizer, and reads only the directory containing one set. `FailOnSharedResource=true` helps detect resources already tracked by another Application; it does not check all generator contents or Git write permissions. Do not apply the ApplicationSet separately with `kubectl`: in the lab, the source bringing the set into the cluster is `fleet-owner`.

### 6.6. Preview Before Merging

Run from a checkout containing the proposed changes. Check syntax/CRD with your organization's standardized tools, then preview ApplicationSet output:

```bash
argocd appset generate appsets/ownership-lab/ownership-lab.yaml \
  -o yaml --argocd-context "$ARGO_CONTEXT"

argocd appset create appsets/ownership-lab/ownership-lab.yaml \
  --dry-run -o json --argocd-context "$ARGO_CONTEXT"
```

The `generate` command inspects the rendered Applications. `create --dry-run` previews without saving the set; it is not a step transferring management to the CLI. Check syntax against the exact CLI/server version in use. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [argocd appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Output must contain exact `owned-config-dev` and `owned-config-qa`, project `owner-workloads`, corresponding destinations `owner-dev` and `owner-qa`, and no `automated`. Check labels/annotations on both the set and template; do not check only names.

With current dry-run output containing `status.resources`, you can check count and names like this:

```bash
if ! argocd appset create appsets/ownership-lab/ownership-lab.yaml \
  --dry-run -o json --argocd-context "$ARGO_CONTEXT" > ownership-preview.json; then
  printf '%s\n' 'STOP: preview failed; do not bootstrap'
  exit 1
fi

jq '.status.resources | map(.name) as $names |
    {total: ($names | length), names: $names,
     duplicates: ($names | group_by(.) | map(select(length > 1) | .[0]))}' \
  ownership-preview.json
```

This is an evidence-viewing step, not a complete automated pipeline. Total must equal two, the list must match the two expected names, and `duplicates` must be empty. If the field is missing, JSON is invalid, preview fails, or the result is empty, stop to check versions and data; do not interpret it as "no errors". Do not use `--upsert` to override an object already owned elsewhere.

Save the preview to a separate PR artifact if needed, avoiding leaving temporary generated JSON inside the ApplicationSet manifest directory. Review both the Git diff and the generated Application list. If later using generators that read dynamic sources, record versions or input snapshots; the set manifest's commit does not automatically pin cluster labels or other generator repositories.

### 6.7. Merge, Bootstrap, and Sync the Managing Application

Push the files into the repository, review, and merge before creating the managing Application. Record the approved commit on `main`; confirm the source actually contains directory `appsets/ownership-lab`.

An administrator creates the managing Application once:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/fleet-owner.yaml

argocd app get fleet-owner --refresh --argocd-context "$ARGO_CONTEXT"
argocd app diff fleet-owner --argocd-context "$ARGO_CONTEXT"
```

On the first run, the diff must show creating exact one ApplicationSet `argocd/ownership-lab`. No Projects or workloads should be bundled into this Application. `app diff` may return an exit code indicating differences; distinguish expected diff from connection/render errors. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Once the exact revision and diff are confirmed:

```bash
argocd app sync fleet-owner --argocd-context "$ARGO_CONTEXT"
argocd app wait fleet-owner --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

argocd app get fleet-owner -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{source: .spec.source,
         comparedRevision: .status.sync.revision,
         operation: .status.operationState,
         resources: .status.resources}'
```

Compare the revision of the successful sync operation against the approved commit. The branch may advance between review and sync; if new unreviewed commits arrived, repeat diff inspection and record the exact applied revision. For environments needing a pinned revision, organizations can pin commits in management config and use a dedicated revision-update workflow.

Do not add `--prune` during the lab bootstrap step. The `FailOnSharedResource=true` option is explained in [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/); if it detects a resource already managed by another Application, find the existing management source instead of removing the option to force sync.

### 6.8. Verify Management Relationships at Each Layer

Inspect the set and generated Applications:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset ownership-lab -o yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=ownership-lab \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,PROJECT:.spec.project,DEST:.spec.destination.namespace'
```

The result shows exact two new Applications. In `fleet-owner`'s resource tree, the set appears as a resource it manages. Depending on tracking method, the set's tracking metadata must match the managing Application and installation; read-only to verify, do not manually edit tracking keys.

Retrieve the set's UID and inspect owner references on one Application:

```bash
SET_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get applicationset ownership-lab -o jsonpath='{.metadata.uid}')
DEV_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-dev -o jsonpath='{.metadata.uid}')
QA_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-qa -o jsonpath='{.metadata.uid}')

kubectl --context "$KUBE_CONTEXT" -n argocd get application owned-config-dev -o json \
  | jq --arg uid "$SET_UID_BEFORE" \
    '{name: .metadata.name, ownerReferences: .metadata.ownerReferences,
      matchingControllerOwners:
        [(.metadata.ownerReferences // [])[] |
          select(.kind == "ApplicationSet" and .name == "ownership-lab" and
                 .uid == $uid and .controller == true)] | length}'
```

All UID variables must be non-empty, and `matchingControllerOwners` must equal one. Matching names are not enough: UID distinguishes object instances before and after recreation. If owner references point to a different set or old UID, stop to investigate; do not manually edit `ownerReferences` in the lab.

ApplicationSet created the Applications, yet has not deployed ConfigMaps because child Applications do not have auto-sync enabled. Sync each verified Application:

```bash
argocd app sync owned-config-dev --argocd-context "$ARGO_CONTEXT"
argocd app sync owned-config-qa --argocd-context "$ARGO_CONTEXT"

argocd app wait owned-config-dev --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait owned-config-qa --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n owner-dev get configmap ownership-demo -o yaml
kubectl --context "$KUBE_CONTEXT" -n owner-qa get configmap ownership-demo -o yaml
```

Confirm both ConfigMaps exist in the right namespaces. ApplicationSet/template labels do not automatically propagate down to ConfigMaps; workloads carry metadata from workload manifests and Argo CD's tracking mechanism.

Store three separate pieces of evidence: the managing Application's revision, the set's UID/conditions and outputs, and each workload Application's sync revision. Tracking the same `main` branch does not mean all three layers always apply the same commit at the exact same moment.

## 7. Lab: Handing Over Responsibility While Preserving Identity

Suppose `platform-delivery` hands over operations to `runtime-delivery`; `demo-service` continues owning workload contents. This is a human responsibility transfer—there is no need to rename the set or Applications.

Create a PR changing only the relevant details:

1. Change `governance.example.com/delivery-owner` on the ApplicationSet and in `template.metadata.labels` to `runtime-delivery`.
2. Update the ownership record, runbook, on-call contact, and `CODEOWNERS`.
3. Transfer actual group permissions per Git host, Argo CD, and Kubernetes procedures; verify using representative accounts.
4. If `fleet-owner`'s metadata also needs updating, edit the bootstrap file and update through the identified bootstrap owner. In the lab this file is bootstrapped directly by an admin and does not sit inside its own source path.

Do not change `metadata.name`, namespace, generator environments, project, source, destination, or lifecycle policies in this same handover PR. Split technical changes with deployment impact into separate PRs so impacts can be assessed cleanly.

Preview the set again and compare before/after. The two existing names and Application specs must remain unchanged; the expected difference is only responsibility metadata. Merge, then refresh, inspect diff, and sync `fleet-owner` as before. Because this is an Application template change, the set must reconcile labels onto both Applications even while workloads remain manually synced.

After reconciliation, inspect the list:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=ownership-lab \
  -L governance.example.com/delivery-owner,governance.example.com/workload-owner
```

Compare UIDs to detect unintended recreation:

```bash
SET_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get applicationset ownership-lab -o jsonpath='{.metadata.uid}')
DEV_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-dev -o jsonpath='{.metadata.uid}')
QA_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-qa -o jsonpath='{.metadata.uid}')

test -n "$SET_UID_BEFORE" && test "$SET_UID_BEFORE" = "$SET_UID_AFTER"
test -n "$DEV_UID_BEFORE" && test "$DEV_UID_BEFORE" = "$DEV_UID_AFTER"
test -n "$QA_UID_BEFORE" && test "$QA_UID_BEFORE" = "$QA_UID_AFTER"
```

Every check must pass. Unchanged UIDs together with unchanged specs show this handover preserved existing objects. If any UID changed, do not consider the handover complete; inspect delete/recreate actions, generator output, and sync history.

New labels are metadata configuration evidence, not proof that permissions work. The incoming team must test the exact assigned actions, such as viewing status, submitting PRs, getting requested on reviews, and running permitted sync operations. The outgoing team should have unneeded permissions revoked once receivers are verified, while maintaining a transition contact per agreement.

A short record should note:

```text
ApplicationSet: training-lab / argocd / ownership-lab
Manager: argocd/fleet-owner
Git path and merged commit: ...
Outgoing delivery owner: platform-delivery
Incoming delivery owner: runtime-delivery
Workload owner: demo-service
Set/Application UIDs unchanged: ...
Git review and runtime permissions verified: ...
Runbook/on-call verified: ...
Open issues and next action owner: ...
```

## 8. When Repository, Path, or Owning Controller Must Change

Changing responsible humans differs from migrating technical management sources. Moving repositories, switching managing Applications, or moving Applications from one set to another requires its own plan.

### 8.1. Moving Files or Repositories While Keeping the Same Managing Application

The easiest-to-track approach is keeping `fleet-owner` and identity `argocd/ownership-lab`, preparing equivalent contents at the new source, and then updating the managing Application's source through the bootstrap owner. Check credentials, project `sourceRepos`, path, revision, and outputs before syncing.

Capture the full diff between old and new sources. Do not let a second managing Application adopt the same ApplicationSet simultaneously. If the new source omits a manifest, having prune enabled can turn a path change into a request to delete the set. During transition, define explicit sync checkpoints and expected resource lists; do not infer identical contents just from matching file names.

After moving, confirm tracking still points to the chosen managing Application, the set and child Applications keep their planned UIDs, and no old source continues recreating or editing objects. Save the commit, new bootstrap config, and timestamp when write access on the old source ended.

### 8.2. Moving to Another Managing Application or ApplicationSet

This is a controller handover, potentially changing tracking or owner reference relationships. You must inventory every object, define how writes from the old owner stop, conditions for the new owner to adopt, finalizer impacts, and rollback plans.

There is no universally safe procedure like "apply the same YAML under a new set name". The new set has a different UID; old Applications carry owner references to the old set. Two declarations with the same Application name can conflict, and two differently named Applications can still manage the same workload concurrently.

Do not manually copy tracking annotations, delete owner references, or strip finalizers to bypass ownership checks. Those operations alter evidence/lifecycle without syncing Git, access permissions, and controller behavior. Design a migration tailored to your version and actual inventory, test it in a lab, and execute per an approved runbook.

## 9. Handling Drift and Emergency Changes

When a direct edit gets overwritten, identify which layer is reconciling before editing again:

| Symptom | Source to check first |
| --- | --- |
| Edited ApplicationSet in cluster and it reverted | Git and sync policy of the managing Application |
| Edited child Application spec and it reverted | Template/generator and effective policy of the ApplicationSet |
| Edited workload ConfigMap and it reverted | Manifest and auto-sync/self-heal of the workload Application |
| Changed owner label yet team lacks permissions | Corresponding Git host, SSO/Argo CD RBAC, Kubernetes RBAC |
| Merged in Git yet set is still old | Revision, sync operation, render/repo error on managing Application |
| Set is right yet Application count is wrong | ApplicationSet conditions, generator output, collisions, and policy |

An emergency operation needs an accountable owner, scope, and expiration. Record desired/live before editing; identify which controller could overwrite the change; choose control mechanisms matching your version and active runbook. Stopping auto-sync on the managing Application does not stop reconciliation loops underneath it.

If direct edits are permitted during an emergency, reconcile valid changes back into the Git source or actively restore live to desired once the incident ends. Document exactly which fields are held temporarily and who will remove exceptions. Do not add broad ignore rules just to make diffs vanish.

`ignoreApplicationDifferences` is a limited mechanism when comparing Applications generated by a set; it does not eliminate the full management relationship and does not automatically protect all edits inside lists. If used, identify exact fields, MergePatch limits, and post-incident restoration impacts. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Reverting a commit brings declarative config back to an earlier version. It does not guarantee restoring data or fully recreating deleted resources. After reverting, still verify parent, set, each Application, and workloads—do not look only at merge status.

## 10. Retiring the Set and Cleaning Up the Lab

Removing the ApplicationSet file from Git can lead to pruning the set when the managing Application syncs with prune. If the set is deleted, `ownerReferences` and finalizers govern subsequent steps. `preserveResourcesOnDeletion: true` preserves workloads by not adding deletion finalizers to new Applications; it does not guarantee child Applications themselves survive deleting the set. Always inspect live finalizers. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

In this lab, clean up layer by layer without chained pruning:

1. Inventory the set, two Applications, and two ConfigMaps. Confirm no non-lab data/resources need to be kept.
2. Create a Git change removing `fleet-owner` bootstrap config and the set from the active management flow. You may save a reference copy in a documentation location outside the source path. Ensure no external bootstrap controller keeps recreating the managing Application.
3. Delete the managing Application non-cascadingly, keeping the set for explicit handling next.
4. Delete the set with orphan so child Applications remain temporarily.
5. Verify child Applications are no longer controlled by an existing set, then cascade-delete each lab Application to clean up workloads.

Run delete commands only after confirming the inventory:

```bash
argocd app delete fleet-owner --cascade=false \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset ownership-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-dev owned-config-qa -o yaml
```

Wait for orphan detachment to settle and inspect actual `ownerReferences`/`finalizers`. Afterward, when intentionally deleting lab ConfigMaps too:

```bash
argocd app delete owned-config-dev --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
argocd app delete owned-config-qa --cascade=true \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n owner-dev get configmap ownership-demo
kubectl --context "$KUBE_CONTEXT" -n owner-qa get configmap ownership-demo
```

`--cascade=true` requests deleting resources managed by the Application, even if the set previously configured workload preservation. The CLI may add a deletion finalizer to fulfill this request. This is an explicit deletion decision by whoever is cleaning up the lab; do not use that flag if trying to preserve workloads. See [argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

The final expected outcome is that the set, three Applications, and two ConfigMaps are gone; namespaces may still remain. Remove lab projects or namespaces only after verifying no other objects use them. If resources remain, check `deletionTimestamp`, finalizers, permissions, and controller errors before deciding next steps; do not strip finalizers as a default cleanup habit.

## 11. Check Your Understanding

**1. Once an ApplicationSet file is in Git, does that mean it is managed via GitOps?**

Not yet. There must be a path delivering that revision into the cluster, clear owners, review controls, and reconciliation evidence. A YAML stored in a repository while still applied ad hoc from multiple laptops does not establish consistent governance.

**2. Is the author of the initial commit the permanent owner?**

No. You need the currently responsible team, actual permissions, operational contacts, and handover records. Git history shows who made a change, not current responsibility assignment.

**3. Why is an owner label not enough to prove an Application belongs to a set?**

Labels serve governance and queries. Controller ownership of generated Applications must be verified via `ownerReferences`, specifically the set's UID. User permissions are checked in the corresponding access-control systems.

**4. Can you stop a set by disabling auto-sync on the managing Application?**

No. An existing set can still reconcile. Identify each layer needing control and use the mechanism matching that scope.

**5. Why shouldn't renaming a team entail renaming Applications?**

Responsibility can change while identity and workloads stay the same. Changing identity can trigger new lifecycles and impact old resources; use metadata and records to represent responsibility transfers.

**6. Does Parent Synced prove both lab ConfigMaps have been deployed?**

No. You must inspect child Applications and ConfigMaps at the destinations; the lab intentionally leaves child Applications manually synced to observe the difference.

**7. Besides YAML content, what must be checked when moving a file to a new repository?**

Credentials, project source permissions, revision/path, tracking, whether the old source still writes, reviewer permissions, and prune impact. Also inspect UIDs and status after the move.

A well-governed ApplicationSet must answer three questions: which configuration is currently in effect, which controller is permitted to modify objects, and which team is accountable for that change. Git, metadata, and ownership records provide the evidence together, while actual permissions and reconciliation loops determine how the system operates.
