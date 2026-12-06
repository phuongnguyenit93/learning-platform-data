# Distinguishing the ApplicationSet Controller and the Application Controller

The ApplicationSet controller manages **the set of Application objects**; the application controller manages **reconciling the resources each Application describes**. Generating an Application via ApplicationSet does not mean the workload has been deployed, and ApplicationSet does not replace the application controller.

The two controllers form chained control loops. When investigating a change that has not reached the cluster, you need to determine whether it stopped at the generator/template layer, the Application layer, or the workload render/sync layer. This lesson explains each layer's responsibilities, policies, and lifecycle, then observes them with a two-Application lab managing only ConfigMaps.

## 1. Two Reconcile Loops, Two Kinds of Output

```mermaid
flowchart LR
    S[ApplicationSet and generator inputs] --> C1[ApplicationSet controller]
    C1 --> A1[Application Blue]
    C1 --> A2[Application Green]
    A1 --> C2[Application controller]
    A2 --> C2
    C2 --> R[Repo-server generates desired manifests]
    R --> C2
    C2 --> K[Target cluster Kubernetes API]
    K --> L[ConfigMap, Deployment, Service, and other workloads]
```

This can be described with two questions:

```text
Loop 1: Do existing Applications match the set of Applications
        described by the ApplicationSet's generator and template?

Loop 2: Do live resources of each Application match
        the desired manifests at its source/revision/path?
```

The integration documentation describes the ApplicationSet controller as a factory for creating Applications, while deploying those Applications' resources belongs to Argo CD. [Argo CD: How ApplicationSet controller interacts with Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

Do not treat an `Application` as a copy of a Deployment. It is an object declaring source, destination, project, and reconciliation policy for one application unit.

## 2. Responsibility Table

| Task | ApplicationSet controller | Application controller and coordinating components |
|---|---|---|
| Read `ApplicationSet.spec.generators` | Yes | Does not use generators to produce Application sets |
| Generate parameters from List/Git/Cluster or other generators | Yes, per generator | Not primary responsibility |
| Apply template to produce desired Applications | Yes | Does not replace ApplicationSet template |
| Create/update/delete managed Applications | Per effective policy | Not the generator/template loop |
| Track Application's source/path/revision | Uses those values when generating spec | Uses spec to reconcile the application |
| Render Helm/Kustomize/manifests | Not the workload deployment loop | Repo-server assists creating manifests for application controller |
| Compare desired/live workloads | Not the job of generating the Application set | Yes |
| Execute Application syncs and hooks | Does not directly apply workloads in generator loop | Yes, per operation/policy and permissions |
| Detect workload resource drift | Does not replace Application's reconciliation loop | Yes |
| Register new clusters and issue credentials | Not done automatically from a generator row | Prepared via separate cluster management flow |

The application controller continuously observes application state and compares live against desired state. Repo-server takes source info to build manifests, while the API server serves the UI/CLI and operation requests. [Argo CD: Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

The table above describes core responsibilities and does not negate coordinating features like Progressive Syncs. Those features can coordinate when or in what groups Applications are deployed, but reconciling and applying resources still goes through the corresponding Application mechanism. Check which features and versions are enabled rather than assuming a special orchestration model for every ApplicationSet. [Argo CD: Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

## 3. A Generator Is Not a Workload Rendering Tool

Example of a List generator with two elements:

```yaml
generators:
  - list:
      elements:
        - environment: blue
          namespace: appset-loop-blue
          repoPath: lab/appset-loops/v1
        - environment: green
          namespace: appset-loop-green
          repoPath: lab/appset-loops/v1
```

The generator creates two parameter sets. The template uses them to create two Applications:

```text
environment=blue  -> Application appset-loop-blue
                    source.path=lab/appset-loops/v1
                    destination.namespace=appset-loop-blue

environment=green -> Application appset-loop-green
                    source.path=lab/appset-loops/v1
                    destination.namespace=appset-loop-green
```

Only afterward does each Application trigger rendering the ConfigMap from the selected path and reconciling with the target cluster. The List generator does not read the ConfigMap file itself to create ConfigMaps in each namespace.

With the Git generator as well, two Git reading purposes must be distinguished:

| Git read path | Purpose |
|---|---|
| Git generator reading files/directories | Find parameters or the set of Applications to generate |
| Generated Application's source | Produce desired manifests for the workload |

The two paths may use the same repo/branch or different ones. The generator's revision does not automatically mean the workload revision in `template.spec.source.targetRevision`; both configurations must be read. A commit that only edits a workload manifest can make an Application OutOfSync without changing the Application set.

The Cluster generator uses registered cluster information as appropriate input. It does not automatically grant Kubernetes permissions or create cluster credentials just because a new entry appears in the list. [Argo CD: List Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

## 4. Two `syncPolicy` Locations Have Different Meanings

```yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    spec:
      syncPolicy: {}
```

Both are named `syncPolicy` but sit at two different API levels:

| Location | Controls |
|---|---|
| `ApplicationSet.spec.syncPolicy` | ApplicationSet's Application management policy and related lifecycle |
| `ApplicationSet.spec.template.spec.syncPolicy` | The `syncPolicy` value written into child Applications, controlling workload sync |
| Generated `Application.spec.syncPolicy` | The actual configuration the application controller reads for that app |

Example policy for creating/updating/deleting Applications:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
```

Example workload automation passed to child Applications:

```yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: true
          prune: false
          selfHeal: true
```

`applicationsSync: create-update` does not mean "workloads can only be created and updated, not pruned". Conversely, `automated.prune: false` on a child Application does not stop ApplicationSet from deleting that Application itself when the generated set changes according to policy.

### Effective Policy May Depend on Controller Configuration

ApplicationSet has policies such as `sync`, `create-only`, `create-update`, and `create-delete`. They restrict what kinds of changes the controller makes to managed Applications. The `--policy` flag and per-ApplicationSet override settings affect the effective policy; do not look at a single field in YAML and conclude the controller will definitely follow it. [Argo CD: Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

| Policy | Create Application | Update Application | Delete on generated set diff |
|---|---|---|---|
| `sync` | Yes | Yes | Yes |
| `create-only` | Yes | No | No |
| `create-update` | Yes | Yes | No |
| `create-delete` | Yes | No | Yes |

This table is not a guarantee against every Application deletion path, especially when the owner ApplicationSet is deleted. Kubernetes lifecycle must be examined separately below.

## 5. Why Editing a Child Application Can Be Overwritten

ApplicationSet maintains the desired spec of an Application from the generator/template. If you edit `source.path` or `targetRevision` directly on a child Application, the controller can revert it to the template value on the next reconcile when policy allows updates and the field is not ignored.

This differs from Deployment drift:

```text
Manually editing Application.spec.source.path
    -> drift at the ApplicationSet layer managing Applications

Manually editing ConfigMap.data or Deployment.spec
    -> drift at the Application layer managing workloads
```

For durable changes, edit the generator/template source or the Git source managing the ApplicationSet. Do not edit the child and then escalate permissions or restart the controller because changes keep reverting.

There are exceptions like `ignoreApplicationDifferences` or no-update policies. They must be configured intentionally; they also have limitations when patching lists. Do not assume every live Application field is always overwritten or always preserved. [Argo CD: Ignore certain changes to Applications](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/#ignore-certain-changes-to-applications).

In particular, disabling auto-sync directly on a child Application can be re-enabled by the template. To pause a workload, identify which source and policy manage that field, as well as any other sources triggering manual syncs.

## 6. Generating an Application Does Not Mean It Can Deploy

Several valid states exist:

| ApplicationSet | Child Application | Workload | Interpretation |
|---|---|---|---|
| Generated Applications properly | Manual sync, OutOfSync | No ConfigMap yet | Application creation layer succeeded; deployment not yet requested |
| Generated Applications properly | Repo/render error | Desired state not reached | Check source and render path |
| Generated Applications properly | Invalid destination/project | Not deployed | Check policy/cluster registration |
| Generated Applications properly | Sync got Kubernetes Forbidden | Incomplete | Check principal/permissions on destination cluster |
| Template/generator error | Old Applications may remain | Old workloads may keep running | Error generating new set does not describe all runtime state by itself |
| No change in generated set | Application detects new workload commit | OutOfSync | The two loops have independently changing inputs |

A healthy condition on an ApplicationSet mainly provides evidence about generating/applying the Application set via that mechanism. To conclude a rollout succeeded, read the Application's sync/health/operation and live workloads. Do not use "ApplicationSet reconciled successfully" as a substitute for checking service health.

Also distinguish an input-fetching error from a valid empty generator result. An empty result can lead to deleting Applications that are no longer desired when policy permits. Do not treat every "failed to generate apps" case as identical and blindly delete resources to fix it.

## 7. Lifecycle When Removing an Element or Deleting an ApplicationSet

```mermaid
flowchart TD
    G[Generator output no longer includes Application X] --> P{Policy allows deleting Application?}
    P -->|Yes| D[Request deletion of Application X]
    P -->|No| K[Application X may be kept per policy]
    D --> F{Finalizers and lifecycle policy of X}
    F --> W[Clean up or preserve workload per corresponding mechanism]
```

That is one path. Another path is deleting the ApplicationSet object itself: generated Applications usually have an owner reference to the ApplicationSet, so Kubernetes garbage collection can participate in deleting them.

`create-update` or `create-only` is not a button blocking every cascade through owner references when deleting the ApplicationSet. With a resource-cleanup finalizer on the Application, deleting the child can further trigger workload cleanup. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

`preserveResourcesOnDeletion: true` on ApplicationSet serves to retain deployed resources when ending an Application via the described mechanism; it does not disable pruning inside an existing Application. Always read live owner references, finalizers, and policies before deleting, especially if the configuration changed after initial creation.

A label recording the ApplicationSet name helps filter in the lab but does not replace owner references. A row disappearing from a generator does not automatically mean the ConfigMap disappeared in the target cluster; read the result at each layer.

## 8. Hands-On: Two Reconcile Loops with Blue and Green

The lab uses two prepared namespaces: `appset-loop-blue` and `appset-loop-green`. The two Applications only manage a ConfigMap in their respective namespaces, with no real data, Namespace manifests, PVCs, or hooks. Progressive Syncs is not enabled in this lesson.

You need a running ApplicationSet controller with a policy allowing Application creation and updates. If the controller is configured as `create-only` or `dry-run`, document that limitation rather than changing instance-wide settings just to do the exercise. The lab project and destination credentials are prepared with the proper scope by the operator.

### 8.1. Workload Manifests in Git

Repository structure:

```text
lab/
  appset-loops/
    v1/
      configmap.yaml
    v2/
      configmap.yaml
bootstrap/
  appset-loop-project.yaml
  appset-loops.yaml
```

`lab/appset-loops/v1/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: loop-demo
  labels:
    training.example.com/lab: appset-loops
data:
  message: "version one from the Application source"
```

`lab/appset-loops/v2/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: loop-demo
  labels:
    training.example.com/lab: appset-loops
data:
  message: "version two from the Application source"
```

Do not hardcode namespace; child Applications select the destination namespace. Both paths create the same kind/name so that when Blue switches path, the ConfigMap can be updated in place instead of changing identity. Do not manually write tracking metadata into Git.

Commit and push both paths following your lab repository workflow before creating the ApplicationSet. Replace the example URLs in the following steps with a real repository that Argo CD is permitted to read.

### 8.2. Lab Project

`bootstrap/appset-loop-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: appset-loop-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: appset-loop-blue
    - server: https://kubernetes.default.svc
      namespace: appset-loop-green
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
```

The lab uses the cluster hosting the installation as the destination so `https://kubernetes.default.svc` is unambiguous. If using a remote cluster, replace the registered endpoint and target context consistently. Namespaces are prepared separately; `CreateNamespace=true` is not needed.

### 8.3. Baseline ApplicationSet

`bootstrap/appset-loops.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: appset-loops
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - environment: blue
            namespace: appset-loop-blue
            repoPath: lab/appset-loops/v1
          - environment: green
            namespace: appset-loop-green
            repoPath: lab/appset-loops/v1
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'appset-loop-{{ .environment }}'
      labels:
        training.example.com/set: appset-loops
    spec:
      project: appset-loop-lab
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: '{{ .repoPath }}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .namespace }}'
      syncPolicy: {}
```

Use Go Template and `missingkey=error` so missing parameters are reported clearly. All templated fields in the example are strings; do not template an entire `syncPolicy` object or a bool as a string. [Argo CD: Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

The baseline intentionally has no automated sync in `template.spec.syncPolicy`. `preserveResourcesOnDeletion` at the ApplicationSet level helps prevent unintended workload cleanup in the lab; verify live finalizers before relying on it.

### 8.4. Apply the ApplicationSet, Observe the Application Layer

Commands use Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd

kubectl --context "$TARGET_CONTEXT" get namespace appset-loop-blue appset-loop-green
argocd version --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/appset-loop-project.yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/appset-loops.yaml
```

This bootstraps the exact two lab objects by an authorized user; do not grant shared ApplicationSet admin permissions to every developer just to do the exercise.

Read the ApplicationSet and generated Applications:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applicationset appset-loops -o yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications -l training.example.com/set=appset-loops \
  -o custom-columns=NAME:.metadata.name,PATH:.spec.source.path,DESTINATION:.spec.destination.namespace

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application appset-loop-blue -o yaml
```

Expect exactly two Applications, source path v1, matching namespaces, owner references to the ApplicationSet, and no automated sync. ApplicationSet conditions/status names may vary by version; read the message and related generation rather than just looking for a single word like `Ready`.

If no Applications exist yet, investigate ApplicationSet conditions/events, generator/template, Application creation permissions, and controller namespace/watch configuration. Do not jump straight to ConfigMap creation permission errors because execution has not reached that layer yet.

### 8.5. Not Synced Yet: Workload Not Created Under Baseline

```bash
argocd app get appset-loop-blue --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n appset-loop-blue \
  get configmap loop-demo
```

In a fresh lab namespace with no ConfigMap and no other writers, expect the ConfigMap not to exist yet, and the Application to be OutOfSync/Missing. ApplicationSet finished generating the Application but did not directly create the ConfigMap.

If a ConfigMap already exists, check its UID, metadata, history, and automation sources before concluding ApplicationSet auto-synced. Namespaces must be clean fixtures so results remain explainable.

### 8.6. Manual Sync Blue, Keep Green Unsynced

```bash
argocd app diff appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n appset-loop-blue \
  get configmap loop-demo -o yaml

kubectl --context "$TARGET_CONTEXT" -n appset-loop-green \
  get configmap loop-demo
```

Expect Blue to have message v1 while Green has no ConfigMap yet. Both Applications are still managed by the ApplicationSet, but their deployment states are independent per their operations. You do not need to sync the whole set to update one app.

`app diff` may return a non-zero exit code indicating differences exist; read the output to distinguish that from render errors. Do not use prune, force, or replace in this ConfigMap lab.

### 8.7. Change One Generator Parameter, Observe Two Separate Steps

In the ApplicationSet, change only the Blue element's `repoPath` to `lab/appset-loops/v2`; keep Blue's name/environment/namespace and all of Green unchanged. Apply the exact updated ApplicationSet file through your management path.

Read Application Blue:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application appset-loop-blue \
  -o jsonpath='{.spec.source.path}{"\n"}{.spec.destination.namespace}{"\n"}'

argocd app get appset-loop-blue --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n appset-loop-blue \
  get configmap loop-demo -o jsonpath='{.data.message}{"\n"}'
```

Before a new manual sync, expect the Application's `source.path` to already be v2 while the live ConfigMap is still v1. These are two pieces of evidence from two different loops:

```text
ApplicationSet controller: updated desired Application to path v2
Application controller: sees desired workload v2 differs from live v1
No manual sync yet and no auto-sync: live has not been updated
```

After verifying the ConfigMap diff, sync Blue individually:

```bash
argocd app diff appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Re-read the ConfigMap message and UID. Expect message v2, with the UID unchanged if updated in place. Green still points to v1 and does not automatically get a ConfigMap because the lab has not synced it.

If the path did not change, inspect create/update policy, template, ignored fields, and ApplicationSet conditions. If the path changed but live did not update after a sync request, move to the Application's operation/source/permissions; do not repeatedly edit the generator to cure a Kubernetes error.

### 8.8. Edit Only the Workload Manifest, Not the ApplicationSet

Change the message in the Git v2 file to new content, then commit and push to the branch Blue is tracking. Do not touch the generator or template.

Refresh/diff Blue. Expect the Application to detect the new desired workload even though `source.path` is still v2 and the Application set did not change. Manually syncing Blue will apply the new message via the Application reconciliation loop.

This step proves ApplicationSet does not need to be re-applied for every workload commit. Nor does a Git generator need to be involved for an existing Application to track its own source.

### 8.9. Result Sheet

| Milestone | ApplicationSet/Applications | Blue Workload | Green Workload |
|---|---|---|---|
| Apply baseline | Two apps exist, both path v1 | Not present | Not present |
| Manual sync Blue | App set unchanged | v1 | Not present |
| Change Blue parameter to v2 | Blue path v2, Green path v1 | Still v1 before sync | Not present |
| Manual sync Blue again | App set unchanged | v2 | Not present |
| New workload v2 commit | AppSet unchanged, Blue OutOfSync | Pre-sync value | Not present |
| Sync Blue | AppSet unchanged | New value | Not present |

The table assumes lab conditions with no auto-sync or other writers. If results differ, record the actual controlling source rather than editing manually to match the table.

## 9. Cleaning Up the Lab While Understanding Each Layer

You can keep the lab to continue learning. If cleaning up, confirm the exact set has only two Applications and they only manage the lesson ConfigMaps.

One explicit cleanup approach is keeping the Applications first, then terminating each app within the verified scope:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  delete applicationset appset-loops --cascade=orphan
```

The orphan option here preserves dependent Applications when deleting the set. Re-read the Applications and owner references; with the set gone, it will not recreate the children. This does not claim that workloads were cleaned up.

Then use Argo CD to delete each Application with explicit cascade:

```bash
argocd app delete appset-loop-blue --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app delete appset-loop-green --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

CLI cascade may add the finalizer needed for the Application deletion request. Read prompts and scope before confirming; even Green, which had no ConfigMap, must be verified before finishing.

Verify that the Applications are gone and lab ConfigMaps no longer remain in either namespace. Only clean up the project after no Applications reference it; do not delete namespaces prepared by other processes. Update bootstrap sources so the lab is not recreated unexpectedly.

Do not delete a child Application while the ApplicationSet is still generating it and conclude that the delete command "had no effect": the controller may be restoring the desired set. To hand over or stop managing, handle the generating source first.

## 10. Choosing Where to Start Investigation

| Symptom | Layer to check first |
|---|---|
| No Applications generated or wrong count | Generator output, template, ApplicationSet conditions/events |
| Duplicate or invalid Application name | How `metadata.name` is built from parameters and output uniqueness |
| Child source/path/project not updating | Effective update policy, template, and ignore rules |
| Child edit gets reverted | Generator/template source owns the field |
| Application exists but repo/render fails | Source/revision/path and repo-server/credentials |
| Application OutOfSync but not deployed | Manual/automated policy, sync windows, and operation |
| Kubernetes Sync Forbidden | Principal and permissions at destination |
| AppSet healthy but Deployment not Healthy | Application health and relevant workload/controller conditions |
| Child deleted then reappears | ApplicationSet still generating child, not workload self-heal |
| Removing element causes workload cleanup | Application deletion policy, owner references/finalizers, and cascade mechanism |

Useful read commands:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  describe applicationset appset-loops

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application appset-loop-blue -o yaml

argocd app get appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

If logs are needed, identify the actual controller deployment/Pod of your installation and read permissions first. ApplicationSet controller logs cover generator/template/child management; application controller logs cover reconciliation/operations; repo-server logs cover rendering. Do not restart every component as a substitute for reading the right status.

## 11. Permissions and Scope of the Two Controllers

ApplicationSet can create many Applications and choose governance-significant fields such as project/destination/source. Therefore, permission to edit an ApplicationSet or generator source must be controlled appropriately; this permission differs from syncing an existing app. [Argo CD: ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

The ApplicationSet controller primarily operates on Applications within the Kubernetes scope it is configured to watch/manage. The common model places the set and children in the Argo CD namespace; any-namespace features change the supported scope per configuration. Do not turn the default deployment description into a claim that every installation can watch only a single namespace.

Meanwhile, the application controller needs source read access and destination credentials/permissions for workloads. A user allowed to edit a template does not automatically provision new remote credentials. When the two permission layers differ, Applications can be generated without being able to deploy resources; that state must be diagnosed per the right API/principal.

Do not let untrusted generator data freely select broad projects or control-plane namespaces in a template just because the generator automates things. Automating Application creation increases the need to understand field permissions, rather than reducing it.

## 12. Check Your Understanding

**1. ApplicationSet just created two Applications; are both ConfigMaps guaranteed to exist?**

No. You must check manual/automated sync and the outcome of each Application.

**2. A ConfigMap is modified live; which controller detects workload drift?**

The application controller, based on the Application's desired manifests. The ApplicationSet controller does not replace that loop.

**3. Changing a child Application's `source.path` gets reverted; does that mean the workload Git repo is wrong?**

Not yet. ApplicationSet may be restoring the child spec to the template according to the update policy.

**4. Does `applicationsSync: create-update` prevent workloads from being pruned?**

No. It controls how ApplicationSet modifies the Application set; workload pruning is an Application policy/operation.

**5. When editing only the message in a workload path tracked by a child, do you need to re-apply the ApplicationSet?**

Not under the baseline. The existing Application continues tracking its own source/revision and can detect the change.

**6. Why must owner references and finalizers be inspected when deleting a set?**

Because deletion lifecycle flows through ApplicationSet, Application, and workload, with Kubernetes garbage collection and Argo CD finalization operating at different layers.

When looking at a change, point out the input object and output object of each reconcile loop. ApplicationSet manages the set of Applications; each Application continues managing the desired/live state of its workload. Separating them this way helps put policies in the right place and find the right layer when a deployment has not reached its desired state.
