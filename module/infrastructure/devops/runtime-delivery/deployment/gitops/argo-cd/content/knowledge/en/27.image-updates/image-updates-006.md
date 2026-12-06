# Distinguishing Writing Changes to an Application vs. Writing Back to Git

Argo CD Image Updater can find the same new image yet store the result in two different places: parameters on an existing Application or a Git commit. Both approaches can produce the same manifest at a given point in time, yet they differ in write permissions, history, application rebuildability, and relationship with the controller managing the Application.

In the **DEVOPS_ARGO_CD** module, Git is the source of desired state and Argo CD reconciles it with Kubernetes. Therefore, choosing a write-back method is not merely picking whichever changes the image fastest. You must decide where effective image configuration lives, who has permission to change it, and which source wins when the system is recovered or reconciled.

This lesson uses the `ImageUpdater` CRD schema from current stable documentation. Check your Image Updater, CRD, and Argo CD versions before using examples; legacy annotation docs may describe a different flow. All URLs, images, tags, contexts, and resource names below are illustrative and must be replaced with lab data. Never place real credentials in public configuration content.

## 1. The main difference is where the change is stored

| Question | `method: argocd` | `method: git` |
|---|---|---|
| Primary write target | Source parameters on the Application in the management cluster | File in the target Git repository |
| Creates automatic image commits? | Not created by this method | Yes, when write succeeds |
| Is Application YAML in the repo automatically edited? | No | Not by default; depends on selected target |
| How does Argo CD receive the new image? | Spec/overrides on the existing Application | Git revision and rendered inputs the Application reads |
| Requires Git write permissions for this image update? | No | Yes, plus SCM API rights if using PR/MR |
| What else must be checked? | Who manages and might overwrite the Application | Repo/branch/path, merge flow, and override precedence |

The name `argocd` does not mean the updater directly patches containers in a Deployment. It changes Argo CD's inputs; rendering and workload sync remain subsequent steps. Current docs describe updating the Application via the Kubernetes API. See [Image Updater update methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

In this lesson, these are referred to as “Application write-back” and “Git write-back” to distinguish storage locations. Do not confuse this with where the controller runs: both methods can be executed by an Image Updater running in the management cluster.

Declare the method explicitly in configuration so reviewers see the state-storage decision. Never infer the method from an Application pointing to a Git repo: an Application using Git can still have live parameters written to it by the updater.

## 2. Tracking four separate state layers

```mermaid
flowchart TD
    R[Registry has candidate image] --> U[Image Updater selects version]
    U --> A[Parameters on Application]
    U --> G[Config commit in Git]
    A --> M[Argo CD rendered manifests]
    G --> M
    M --> D[Diff and sync decision]
    D --> K[Actual workload in target cluster]
```

The four layers to cross-check are:

1. Git files/commits: chart, values, kustomization, source overrides, and Application declarations.
2. Application object: repo/ref/path along with live parameters or overrides in the management cluster.
3. Desired manifests: what Argo CD renders from effective inputs.
4. Live resources: actual Deployment/Pods in the target cluster/namespace.

A new image in the registry is not yet in any of these four layers until selected. A new commit may not yet be in the revision the Application tracks. An Application spec change also does not mean Pods have rolled out.

With Application write-back, the same Git SHA can render a different image because parameters on the Application changed. Therefore, saving only the config SHA while ignoring overrides may not suffice to reconstruct the same desired manifests.

With Git write-back, record the exact file/branch/commit modified. If the updater writes to a proposal branch while the Application tracks main, the desired state used by the Application has not changed until the change reaches main per workflow.

## 3. Application write-back: altering render inputs on the existing object

Suppose a chart has keys `image.repository` and `image.tag`. The updater can add/update source parameters on the Application in this form:

```yaml
spec:
  source:
    helm:
      parameters:
        - name: image.repository
          value: registry.example.com/training/writeback-demo
          forceString: true
        - name: image.tag
          value: "1.4.1"
          forceString: true
```

This illustrates the shape of the fields to inspect, not the entire Application. The updater does not need to edit `values.yaml` in Git for these parameters to take effect when Argo CD renders.

In the current controller model, ServiceAccount and Kubernetes RBAC govern access/updates to Applications; do not assume an Argo CD UI role alone controls every write via the Kubernetes API. See [Image Updater authentication](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/).

Data on the Application is state persisted in Kubernetes, not in-memory RAM lost as soon as the updater Pod restarts. However, it is not automatically stored in the Application's Git declarative source. If the Application is rebuilt from a source lacking those overrides, or its managing source overwrites that field, the image change can disappear.

Do not assume re-applying an older manifest always deletes every field added by another controller; the result also depends on apply mechanics and field ownership. What must be verified is the effective Application spec after a management action, rather than guessing from the apply command that ran.

Application write-back fits better when Application lifecycles are managed directly via tools/APIs and the organization accepts holding overrides in the control plane alongside appropriate backup/audit mechanisms. For Applications managed by app-of-apps or ApplicationSet, resolve field ownership clearly before letting the updater write concurrently.

## 4. Git write-back: persisting inputs readable from the repository

The Git method creates a commit modifying render inputs. It does not by default hunt for an Application YAML file and edit an image line inside it. The target can be a per-app source override file, Helm values, or Kustomization, depending on configuration and version support.

A common target is a file in the source directory:

```text
charts/demo/
├── Chart.yaml
├── values.yaml
├── templates/deployment.yaml
└── .argocd-source-wb-git.yaml
```

This application-specific file can hold Helm parameters. Argo CD supports source overrides in Git, including per-Application files; when using Applications in any namespace, verify your installed version's namespace filename convention. See [Store Overrides In Git](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git).

An important distinction: `values.yaml` can still contain `1.4.0`, while the committed override file selects `1.4.1` for `wb-git`. Configuration is in Git, yet someone reading only `values.yaml` or running plain Helm without passing the override will see a different result from Argo CD.

If you want values or kustomization to serve as shared inputs for local tools too, pick the corresponding direct write target. This improves visibility for people reading those files, while requiring you to check whether the file is shared across multiple Applications or environments.

Git write-back does not by itself guarantee trustworthy history or approved changes. Bot permissions, rulesets, required checks, policy-compliant commit signing, and merge controls still require design. An existing commit also does not prove the image has good provenance or ran successfully.

## 5. Write permissions, evidence, and Application management sources

| Role | Application write-back | Git write-back |
|---|---|---|
| Read registry | Needed for candidate selection | Needed for candidate selection |
| Read Application/CR | Needed in control loop | Still needed to select app and source |
| Write Application parameters | Primary operation of this method | Not the primary storage for image updates |
| Git clone/fetch | Argo CD still reads source per config | Updater also needs Git access to write |
| Git push | Not used by this method | Required for assigned repo/branch |
| SCM API to create PR/MR | Not used by this method | Required if PR/MR mode is enabled |
| Kubelet pull image | Separate permission in workload cluster | Separate permission in workload cluster |

Credentials Argo CD uses to read repos may be read-only. Do not infer the updater can push just because Argo CD clones successfully. Conversely, registry credentials for reading tags do not grant Git push or Application update rights.

With Application write-back, capture appropriate Kubernetes/control-plane audit logs and retain needed image/release metadata. Never use the absence of a Git diff to conclude the desired state did not change.

With Git write-back, inspect the bot author, diff, branch, commit/PR, and enforced checks. If the bot is allowed to bypass all protections, commit history does not replace the change-approval gate your organization requires.

Examine ownership from the management source: if an ApplicationSet generates the Application's spec, a live override being reconciled back is not a reason to let two controllers overwrite each other repeatedly. Choose inputs read by the declarative source or an appropriate Git method to eliminate write contention.

## 6. Preparing a two-Application lab sharing the same chart

The lab uses a dedicated GitOps repo, branch `writeback-lab`, management cluster context `management`, Application/updater namespace `argocd`, and workload namespace `writeback-lab`. Prerequisites:

- Compatible Argo CD and Image Updater/CRD, with the controller watching namespace argocd and holding required permissions.
- Project writeback-lab allowing only the lab repo/destination/resources; workload namespace and image pull permissions prepared.
- Lab registry holding real image writeback-demo:1.4.0, followed later by publishing candidate 1.4.1 for observation.
- Dedicated Git write credential in Secret writeback-lab-git in argocd allowing the updater to write to the lab branch; registry read credential configured separately if private.
- Neither lab Application is simultaneously having these parameters written by another parent/controller; no other ImageUpdater CR owns them.

Check the schema first:

```bash
kubectl --context management get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context management explain imageupdater.spec.writeBackConfig --recursive
kubectl --context management -n argocd get imageupdaters
```

Repo structure:

```text
writeback-config/
└── charts/demo/
    ├── Chart.yaml
    ├── values.yaml
    └── templates/deployment.yaml
```

`charts/demo/Chart.yaml`:

```yaml
apiVersion: v2
name: writeback-demo
version: 0.1.0
type: application
```

`charts/demo/values.yaml`:

```yaml
replicaCount: 1
image:
  repository: registry.example.com/training/writeback-demo
  tag: "1.4.0"
```

`charts/demo/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
        - name: app
          image: {{ printf "%s:%s" .Values.image.repository .Values.image.tag | quote }}
```

This minimal manifest supports comparing where images are stored; use a real lab image with an appropriate process and add operational requirements if running it. Do not treat this template as production configuration.

Save both Applications to lab file `applications.yaml`, replacing `repoURL` with your real repo:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wb-live
  namespace: argocd
  labels:
    tutorial.example.com/writeback-lab: enabled
spec:
  project: writeback-lab
  source:
    repoURL: https://git.example.com/platform/writeback-config.git
    targetRevision: writeback-lab
    path: charts/demo
    helm:
      releaseName: wb-live
  destination:
    server: https://kubernetes.default.svc
    namespace: writeback-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wb-git
  namespace: argocd
  labels:
    tutorial.example.com/writeback-lab: enabled
spec:
  project: writeback-lab
  source:
    repoURL: https://git.example.com/platform/writeback-config.git
    targetRevision: writeback-lab
    path: charts/demo
    helm:
      releaseName: wb-git
  destination:
    server: https://kubernetes.default.svc
    namespace: writeback-lab
```

Keep automated sync disabled so learners can separate observing inputs, rendering, and syncing. Different release names create distinct Deployments. Sharing the same chart/path in the lab is intentional: the per-app source override file demonstrates that Git write-back does not necessarily modify shared values for both apps.

## 7. Configuring the same image policy with different write-back methods

File `compare-updater.yaml`:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: writeback-compare
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    forceUpdate: false
  applicationRefs:
    - namePattern: wb-live
      labelSelectors:
        matchLabels:
          tutorial.example.com/writeback-lab: enabled
      writeBackConfig:
        method: argocd
      images:
        - alias: app
          imageName: registry.example.com/training/writeback-demo:~1.4
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
    - namePattern: wb-git
      labelSelectors:
        matchLabels:
          tutorial.example.com/writeback-lab: enabled
      writeBackConfig:
        method: git:secret:writeback-lab-git
        gitConfig:
          branch: writeback-lab
      images:
        - alias: app
          imageName: registry.example.com/training/writeback-demo:~1.4
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
```

Both rules have exact, non-overlapping names. Using the same semver/constraint policy compares where writes go rather than comparing image selection algorithms. The Git Secret is prepared in namespace `argocd` and readable by the updater ServiceAccount; YAML holds no secret material.

Rule wb-git intentionally omits writeBackTarget to observe the default per-Application override file. Rule wb-live declares method argocd explicitly. Write-back configuration is chosen at the Application reference level and can override the global default; you do not choose a different method per container within the same Application. See [Application write-back configuration](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/#configuring-the-write-back-method).

These examples use explicit CRD fields. If your installation uses `useAnnotations: true`, check the actual annotation configuration being read rather than expecting writeBackConfig in the CR to control behavior as shown here. Consult [Migration Guide](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/) when working with legacy configuration.

## 8. Running the lab and comparing evidence in both places

### 8.1. Baseline before enabling the updater

Commit the chart to branch writeback-lab first. Create both Applications from the lab source, then inspect diff/sync with prepared permissions:

```bash
kubectl --context management apply -f applications.yaml
argocd app get wb-live --refresh
argocd app diff wb-live
argocd app sync wb-live
argocd app get wb-git --refresh
argocd app diff wb-git
argocd app sync wb-git
```

Verify both apps report the right image repository, baseline 1.4.0, and working workload conditions. If images fail to pull or Applications do not report images yet, fix the root cause first; never enable forceUpdate just to force the experiment forward.

```bash
kubectl --context management -n argocd get application wb-live \
  -o jsonpath='{.status.summary.images}'
kubectl --context management -n argocd get application wb-git \
  -o jsonpath='{.status.summary.images}'
```

In an observer clone of the GitOps repo, record the branch tip and values before updates:

```bash
git fetch origin writeback-lab
git rev-parse origin/writeback-lab
git show origin/writeback-lab:charts/demo/values.yaml
```

### 8.2. Enabling the lab CR and publishing a candidate

```bash
kubectl --context management apply --dry-run=server -f compare-updater.yaml
kubectl --context management apply -f compare-updater.yaml
kubectl --context management -n argocd get imageupdater writeback-compare -o yaml
```

Dry-run checks resource submission/schema/admission; it does not fully verify push credentials, registry candidates, or Helm key effectiveness. Once the configuration is accepted, use lab CI to publish 1.4.1 to the selected repository. If higher versions exist in the same constraint branch, record the real tag set and actual candidate chosen by the updater.

Read controller status/conditions/logs per your installation. The two rules may complete at different times; never use wb-live's status as proof that wb-git pushed successfully.

### 8.3. Inspecting the Application and Git separately

```bash
kubectl --context management -n argocd get application wb-live \
  -o jsonpath='{.spec.source.helm.parameters}'
kubectl --context management -n argocd get application wb-git \
  -o jsonpath='{.spec.source.helm.parameters}'
```

For wb-live, look for `image.repository`/`image.tag` placed on spec by the updater. For wb-git, the primary storage for image updates is the Git file; the Application spec does not need to mirror every override in that file.

In the observer clone:

```bash
git fetch origin writeback-lab
git log --oneline origin/writeback-lab -5
git show origin/writeback-lab:charts/demo/values.yaml
git show origin/writeback-lab:charts/demo/.argocd-source-wb-git.yaml
```

The generated Git override file can have a structure equivalent to:

```yaml
helm:
  parameters:
    - name: image.repository
      value: registry.example.com/training/writeback-demo
      forceString: true
    - name: image.tag
      value: "1.4.1"
      forceString: true
```

This is a structural example for recognizing output, not a request to create the file manually to fake updater success. Cross-check the real file/commit, selected values, and updater reports.

### 8.4. Inspecting render before deciding to sync

```bash
argocd app get wb-live --refresh
argocd app manifests wb-live --source git
argocd app diff wb-live
argocd app get wb-git --refresh
argocd app manifests wb-git --source git
argocd app diff wb-git
```

`--source git` here requests desired manifests from Argo CD's render pipeline, which still involves understanding the Application's effective parameters/overrides. Do not treat it as rendering a fresh Application solely from default chart values.

Both desired manifests can select image 1.4.1, yet the storage evidence differs:

| Layer | wb-live | wb-git |
|---|---|---|
| Chart values.yaml | Still 1.4.0 in lab | Still 1.4.0 in lab |
| Image parameters on Application | Updated live | Not the primary storage for Git method |
| Dedicated source override file in Git | Not created by wb-live rule | `.argocd-source-wb-git.yaml` exists |
| Render in Argo CD | Uses live override to yield candidate | Uses committed override to yield candidate |
| Running Pods | Cannot infer until synced/rolled out | Cannot infer until synced/rolled out |

Because both apps share the same branch, the Git revision both observe can advance due to wb-git's commit. The new revision does not turn wb-live's live override into data stored in Git.

After reviewing and approving the lab diffs, sync each app and inspect rollout/actual Pod images. Never equate “write-back succeeded”, “Synced”, and “application satisfies business requirements”.

## 9. Testing input reconstructibility without deleting Applications

The goal is to prove where the selected image is persisted. You do not need to delete an Application to test persistence, as deletion can trigger managed resource cleanup and distract from the lesson focus.

Before the test, pause selection of both apps in the updater config source: change label conditions on both rules to a value neither Application matches, apply via lab workflow, and confirm the controller observed the change with no writes in progress. Skipping this step lets the updater reapply the override right after you clear it and hides the test outcome.

In this lab, Helm parameters consist solely of the two image fields added by the updater. After confirming exact scope and that no other business parameters must be preserved, you can clear the live parameters list to simulate an Application reverting to its original declaration:

```bash
kubectl --context management -n argocd patch application wb-live \
  --type merge --patch '{"spec":{"source":{"helm":{"parameters":[]}}}}'
```

Do not clear the entire list on real apps holding other parameters. When multiple fields exist, craft a change preserving non-image parameters and review the resulting spec beforehand.

Refresh wb-live and read desired manifests. Since chart values are still 1.4.0 and no other override remains, the desired image reverts to 1.4.0. With automated sync disabled, this is primarily an input/desired-state change; Pods do not automatically revert simply because the parameter-removal patch was sent.

Meanwhile, wb-git continues reading `.argocd-source-wb-git.yaml` from the current branch and rendering the committed candidate. The absence of image parameters on the Application spec does not lose configuration already in Git.

You can also observe with plain Helm:

```bash
helm template wb-git ./charts/demo --namespace writeback-lab
```

This command does not automatically apply Argo CD's `.argocd-source` file, so against the baseline it still reads values 1.4.0. Reproducing the same output outside Argo CD requires supplying the same overrides or choosing a direct-values write design. This reflects a difference between Argo CD-specific inputs and raw Helm inputs, not proof that Git write-back failed.

Conclude the experiment by returning the lab config source to an intentional desired state. Record expected images for each app, check diffs, and sync if needed; re-enable the updater only after deciding which policy is permitted to alter images next.

## 10. Choosing the right Git file, branch, and review flow

Target types serve different contracts:

| Target | Stored data | Direct reader |
|---|---|---|
| Default | Per-Application source overrides | Argo CD when rendering that application |
| `helmvalues:<path>` | Image keys inside a Helm values file | Helm/Argo CD when that values file is used |
| `kustomization:<directory>` | Image settings inside Kustomization | Kustomize/Argo CD when building that path |

The target does not replace image key mapping or source selection. Writing the right file when the Application does not read that file/branch still leaves desired manifests unchanged.

### 10.1. Writing per-Application values

A variant for wb-git is creating a dedicated `values-wb-git.yaml`, adding that file to the Application's Helm source, and using target:

```yaml
writeBackConfig:
  method: git:secret:writeback-lab-git
  gitConfig:
    branch: writeback-lab
    writeBackTarget: helmvalues:/charts/demo/values-wb-git.yaml
```

wb-git's Helm inputs must include that values file alongside `releaseName`:

```yaml
helm:
  releaseName: wb-git
  valueFiles:
    - values-wb-git.yaml
```

A target path starting with `/` is relative to repo root per updater behavior, whereas `valueFiles` in the example is read relative to the chart. Prepare a valid values file first. Never switch targets while an old source override still exists without checking effective precedence across all inputs.

Do not pick the shared `charts/demo/values.yaml` just because the path is shorter if you only want to change wb-git. When both Applications share those defaults, a single write can affect wb-live once its live override is cleared.

### 10.2. Written branch must flow to read branch

If an Application pins commit C0, writing a new commit C1 to the branch does not change C0. If writing to a separate proposal branch, changes must merge into the branch the Application tracks. When the chart source is a Helm repository or an app has multiple sources, identify the actual Git repo/values/source being read; setting a repository override on the updater does not automatically create a data-consumption link.

Git/target options depend on schema and updater version. Consult [Git write-back examples](https://argocd-image-updater.readthedocs.io/en/stable/examples/) and check your installed CRD before adding variants to the lab.

### 10.3. Distinguishing direct push, proposal branch, and PR/MR

Git write-back does not by default mean opening a PR. Direct push to the branch tracked by an Application can advance desired state on the very next refresh cycle. Pushing to another branch does not yet establish a review gate without a workflow opening/merging proposals and running corresponding checks.

Current Image Updater docs cover provider-specific Git PR/MR configs. Check version support and SCM API credentials; an SSH deploy key sufficient for push does not carry a token for API calls to create PRs. When using current PR mode, set the base branch per schema; do not mix `base:target` syntax with `pullRequest` if the schema forbids it.

Enforce reviews/required checks when the organization requires them, verify the actual merge commit/revision read by the Application, and never report “deployed” right when a PR opens. These decisions belong to the desired-state approval workflow, separate from tag/image selection algorithms.

## 11. Write-back does not replace sync, self-heal, or rollback

After write-back, Argo CD may detect a new desired image and report OutOfSync. Without automated sync, trigger sync per permissions/process. With automated sync enabled, the controller acts according to configured policy. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Self-heal handles drift of live resources away from Argo CD's current desired state. It does not automatically write a new image back to Git, verify provenance, or arbitrate source parameter ownership between competing controllers.

For example, suppose desired image is 1.4.1 via a live parameter. Patching the Deployment back to 1.4.0 does not remove that parameter; an active sync/self-heal can bring the Deployment right back to 1.4.1. Conversely, lasting recovery requires updating the input holding the desired image.

With Git write-back, configuration rollback is usually a new commit changing the reference/override back to an approved artifact, or reverting the selected change after reviewing the diff. Preserve exact repository/digest/tag, artifact availability, and relationships with data/dependency changes.

With Application write-back, update/remove the effective override and record the decision wherever the organization maintains state. Editing Git values while leaving a higher-precedence image parameter pointing to the faulty build may leave rendering unchanged.

Before rolling back, handle updater scope/candidate policy so the new image is not re-selected on the very next cycle. Pausing image selection does not revert prior commits or abort running syncs; monitor outcomes and act on the intended source.

Never attempt rollback by deleting an entire override file/list when it holds other settings that must remain. A sound recovery action has a bounded diff, verified image evidence, and subsequent rollout checks; it does not guarantee databases roll back alongside the application.

## 12. Switching methods without letting two sources fight over ownership

Merely changing `method: argocd` to `method: git` does not automatically migrate existing live overrides into Git, nor does it remove them. Perform a controlled state transition.

A procedure for migrating from Application write-back to Git:

1. Inventory Applications/managing sources, live image overrides, effective renders, values/source override files, and currently approved artifacts.
2. Pause the updater for the migration scope; wait until the paused config is observed and verify no write operations are still running.
3. Prepare Git changes containing the exact desired image in the file/branch the Application will read; run render and policy checks.
4. Put the change through required review/merge flows and record the actual commit merged into the target branch.
5. Remove or separately reconcile old live image overrides while preserving out-of-scope parameters; compare effective renders before and after.
6. Declare the Git method/credential/target in the updater's managing source and confirm no other writer owns the same field.
7. Re-enable a narrow scope, observe one update cycle or a controlled lab candidate, then expand once sufficient evidence exists.

For Helm values, Argo CD precedence is parameters, valuesObject, values, valueFiles, then chart values.yaml. A live parameter can shadow a newly updated values file. See [Helm value precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

For `.argocd-source` files or multi-layer source overrides, check your installed version's merge rules and actual output rather than guessing a universal order for every case. The verification target is the image reference in the final manifest, not merely seeing an old field disappear from one UI screen.

When migrating in the opposite direction, decide what happens to image data remaining in Git and how Application reconstruction works. Leaving both Git overrides and live overrides active without clear role separation misleads operators about which source governs the current image.

Changing chart versions, renaming Helm keys, or moving source paths also requires repeating the inventory. A Git override file that still exists but is no longer read by the new Application name/path will not restore configuration as before.

## 13. Diagnosing by where writes should have gone

| Symptom | Evidence to inspect | Appropriate action |
|---|---|---|
| No commit yet rendered image changed | Effective method, Application parameters | Determine whether Application write-back is active |
| Application parameters revert after a while | Parent app/ApplicationSet/field ownership | Resolve source managing the same field |
| Updater Pod restarts yet parameters remain | Application spec in Kubernetes | This state is not held solely in updater RAM |
| Git push fails even though Argo CD clones | Read vs. write permissions, branch protection | Provision proper Git credentials/workflow |
| Commit exists yet values.yaml unchanged | `.argocd-source` file or another target | Read the exact file selected by the updater |
| Local Helm render differs from Argo CD | Source overrides, effective values/parameters | Supply matching inputs or change target design |
| New commit did not change desired image | Application ref/path/source, overrides, refresh | Check resolved revision and final manifests |
| New values file shadowed by image parameter | Helm parameters spec and precedence | Reconcile overrides per ownership |
| Another app also changed image | Shared values/base file | Narrow write-back target and evaluate dependencies |
| CR accepted yet nothing written | Selection/image status/candidate/effective method | Do not treat API acceptance as operational success |
| New PR exists yet workload stays old | Merge state and branch read by Application | Continue scoped approval/sync workflow |
| New image reappears right after rollback | Updater still selecting that candidate per policy | Adjust/pause proper scope before recovery |

Collect evidence from a point-in-time snapshot: CR spec/status, Application source and overrides, repo/branch/commit or PR, rendered image, and running Pods. Do not mix a commit from an earlier run with an Application spec just altered by another writer and draw wrong conclusions about the method.

If logs report success yet the desired image isn't visible, verify whether the log refers to candidate selection, Application update, commit push, or PR creation. These milestones mean different things and should be recorded separately.

When Git contention occurs, preserve other writers' diffs and use controlled retry/merge mechanics; never force push just to make write-back “green”. With Application write-back, concurrent updates to the same field also require conflict handling rather than treating API retries as unilateral authority over business changes.

## 14. Choosing a method based on how desired state is maintained

| Context | Option to consider | Accompanying conditions |
|---|---|---|
| Lab or directly created app accepting live overrides | Application write-back can fit | Audit/backup, ownership, and rebuild strategy are clear |
| Application managed from Git/app-of-apps | Prefer keeping image inputs in Git | Target/ref actually read, avoid conflicting live overrides |
| Application generated by ApplicationSet | Align with template/input source and Git write-back | Prevent generator and updater fighting over fields |
| Production needing review/checks before image changes | Git with branch/PR/MR per policy | Bot cannot bypass mandatory gates |
| Wanting local Helm/Kustomize to share inputs | Appropriate values/kustomization target | Isolate file scope, reproducible renders |
| Source lives in repo/chart without commit rights | Design an authorized location for overrides | Never assume a fork/new repo is read by the Application |

The hands-on exercise is complete when you can prove two Applications pick the same candidate yet store data in two different places, explain what happens when live overrides are lost, and point to which commit/file reconstructs the Git input.

For real systems, add proof that the Application's managing source does not conflict with the updater, credentials match roles, changes pass required gates, and sync/rollout are observed separately after write-back.

The right decision starts with where the organization wants to persist approved images. Application write-back puts overrides on the existing object; Git write-back saves changes so configuration sources remain readable. Both still require verifying effective rendering, ownership, and workload state to know the application runs the intended image.