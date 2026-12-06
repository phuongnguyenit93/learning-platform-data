# Separating the Application Lifecycle from Helm Release Management

When choosing Helm as a deployment source in Argo CD, Helm generates manifests from the chart and input values. Argo CD uses those manifests to reconcile, sync, and track Kubernetes resources. Therefore, an application using a Helm chart can run normally without appearing in `helm list`.

This boundary determines which tool to use when upgrading, viewing history, rolling back, or deleting an application. This lesson helps you identify the true deployment controller, distinguish different types of revisions, and build a controlled process for handing resources over from Helm to Argo CD.

The exercise uses a chart that only creates a ConfigMap to observe the mechanism. Repository and environment names are examples; do not apply them directly to workloads managed by other teams.

## 1. Understanding Chart, Release, and Application

A **Chart** is a package of templates and default configuration. A chart can be stored in Git, a Helm repository, or an OCI registry. One chart can be reused multiple times with different names and values.

A **Helm release** is an installation of a chart managed by Helm in a cluster and namespace. Helm uses the release name along with stored release records to track install, upgrade, and rollback operations. Chart and release concepts are described in [Introduction to Helm](https://helm.sh/docs/intro/introduction/).

An **Argo CD Application** is a resource declaring the source, destination, and sync policy. An Application can use Helm for rendering while still being managed by Argo CD just like applications using Kustomize or plain manifests.

| Object | Example | Question Answered |
| --- | --- | --- |
| Chart | `orders` version `1.4.2` | Which template package is being used? |
| Helm release | `orders` in namespace `orders-dev` | Which installation is Helm managing? |
| Application | `orders-dev` in namespace `argocd` | Which source is Argo CD reconciling with which destination? |
| Kubernetes resource | Deployment `orders-api` | Which actual object is the cluster running? |

The Application name and the release name used for rendering can be the same, but that does not make the two object types one and the same. A label containing the word `Helm` on a Deployment is also not sufficient to conclude that Helm is controlling upgrades for that Deployment.

## 2. Comparing the Two Deployment Paths

Path where Helm manages the release:

~~~mermaid
flowchart LR
    A["Chart + values"] --> B["Helm install or upgrade"]
    B --> C["Kubernetes resources"]
    B --> D["Helm release metadata and history"]
    E["Helm rollback / uninstall"] --> D
    E --> C
~~~

Path where Argo CD uses a chart as source:

~~~mermaid
flowchart LR
    A["Application: source + values + destination"] --> B["Repo-server uses Helm to render"]
    B --> C["Desired manifests"]
    C --> D["Argo CD compare and sync"]
    D --> E["Kubernetes API"]
    E --> F["Live resources and health"]
    F --> D
    D --> G["Application status and history"]
~~~

In the second path, Argo CD uses Helm as a templating engine, then deploys the output using Argo CD's own mechanism. It does not perform a `helm install` or `helm upgrade` to maintain a corresponding Helm release. This is why `helm list` and `helm history` are not where you look for the history of a new Application created by Argo CD from a chart. See [Argo CD FAQ on Helm applications](https://argo-cd.readthedocs.io/en/stable/faq/#after-deploying-my-helm-application-with-argo-cd-i-cannot-see-it-with-helm-ls-and-other-helm-commands).

The model above applies to Argo CD's standard Helm integration. If an organization intentionally builds a plugin or hook that invokes Helm to manage releases, that is a different architecture that must be documented separately; do not infer the behavior of the standard integration from such a custom architecture.

## 3. Division of Responsibilities by Task

| Task | Helm Managing Release | Argo CD Using Helm to Render |
| --- | --- | --- |
| Generate manifests from chart | Helm | Helm used by repo-server |
| Select desired state to deploy | Inputs to the Helm command and operational workflow | Source, revision, values, and parameters in the Application |
| Write resource changes | Helm via Kubernetes API | Argo CD via Kubernetes API |
| Track release revisions | Helm release storage | Argo CD Application history |
| Continuous drift reconciliation | Requires an extra mechanism beyond a one-off Helm CLI run | Argo CD controller according to configuration |
| Deployment rollback | Helm rollback from release history | GitOps workflow or Application rollback |
| Resource deletion | Helm uninstall by release | Argo CD prune or Application deletion with corresponding policy |

Kubernetes continues to manage the lifecycle of objects inside the cluster. The Deployment controller creates ReplicaSets and Pods; the scheduler places Pods; kubelet runs containers. Argo CD does not replace those controllers. It acts on the desired configuration of resources within its management scope.

For example, if a Deployment has synced but Pods fail to start, you must inspect both the Application status and the workload errors. A chart rendering successfully only indicates that one step completed; it does not prove that the image exists, PVCs bind, or the application meets requirements.

## 4. Reading an Application Using a Chart in Git

Suppose a Git repository contains:

~~~text
runtime-config/
├── charts/
│   └── orders/
│       ├── Chart.yaml
│       ├── values.yaml
│       ├── values-dev.yaml
│       └── templates/
└── applications/
    └── orders-dev.yaml
~~~

The Application can be declared as:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: charts/orders
    helm:
      releaseName: orders
      valueFiles:
        - values-dev.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Meaning of the names and paths:

- `metadata.name: orders-dev` is the Application name.
- `helm.releaseName: orders` is the name passed into chart rendering.
- `destination.namespace` is the target namespace; `metadata.namespace: argocd` is where the Application object resides.
- `targetRevision: main` selects a Git revision because this source is Git; it does not select a Helm release version.
- `path` selects the chart directory in the repository; the values file in the example is located inside that directory.

There is no `automated` section in the example, so auto-sync is not enabled by this manifest. Namespaces, projects, repository connections, and deployment permissions must be prepared separately.

If the source is a Helm repository with a `chart` field, `targetRevision` represents a chart version or supported version expression. Therefore, you must read the source type first before interpreting the revision. Source field structure is described in [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The Application also needs to be managed sustainably. If it is generated by an ApplicationSet or a parent Application, direct changes made via CLI can be overwritten by that owner. When changing a chart version or values, locate the exact source generating the Application.

## 5. A Release Name Used for Rendering Does Not Create a Helm Release

Charts commonly use template objects like `.Release.Name` and `.Release.Namespace` to set names or labels. Helm also defines `.Release.Revision`, `.Release.IsInstall`, and `.Release.IsUpgrade` for release context. See [Helm Built-in Objects](https://helm.sh/docs/chart_template_guide/builtin_objects/).

In Argo CD, setting `releaseName` primarily controls a rendering input. It does not create release history queryable with:

~~~powershell
helm history orders -n orders-dev
~~~

If the Application was newly created by Argo CD and there is no standalone Helm release with the same name, this command may report that the release was not found. In that case, inspect using:

~~~powershell
argocd app get orders-dev
argocd app history orders-dev
argocd app manifests orders-dev
~~~

Do not create an extra Helm release just to make a row show up in `helm list`. Doing so introduces a second configuration-writing workflow onto the same set of resources.

Changing `releaseName` after deployment can rename resources, selectors, Secret names, or cross-object references, depending on the chart. This can be a structural deployment change, so read the diff before syncing.

Additionally, having different Application and release names can affect the `app.kubernetes.io/instance` label if Argo CD uses a tracking mode that writes that label. Do not apply label warnings mechanically to every installation: Argo CD supports tracking by annotation, annotation combined with label, and label. Check the active tracking configuration, then verify actual selectors. See [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 6. Do Not Use One Number for Multiple Revision Types

A single deployment can involve all of the following values:

| Value | Example | Meaning |
| --- | --- | --- |
| Configuration Git commit | `8c2f...` | Version of Git content being read |
| Chart version | `1.4.2` | Package version recorded in `Chart.yaml` |
| Chart `appVersion` | `2.8.0` | Metadata about the application the chart describes |
| Image tag/digest | `orders-api:2.8.1` | Container artifact selected by the workload |
| Argo CD history ID | `7` | An entry in the Application deployment history |
| Helm release revision | `3` | A revision in release history managed by Helm |
| Kubernetes rollout revision | `5` | Rollout revision of a Deployment |

There is no rule requiring these values to increment together. Changing values can produce a new deployment without changing the chart version. One Git commit can modify multiple Applications. A chart can reference an image different from `appVersion` if values allow overrides.

In Helm, history represents release revisions along with status and related chart information. That is the data `helm history` queries, not Application history. See [helm history](https://helm.sh/docs/helm/helm_history/).

When logging an incident, avoid writing "rolled back to revision 3" without specifying the revision type. Record the full Application or release, namespace, configuration source, and the content you want to revert to.

With a chart sourced from Git, do not look only at `Chart.yaml.version` to identify deployed content. If the version stays the same while templates or values change between two commits, the manifests can still change. Chart release policies and review rules must make this clear.

## 7. Argo CD Sync Lifecycle

For an Application using a chart, the operational flow typically consists of:

1. Reading the source and revision declared by the Application.
2. Preparing the chart, dependencies, and values.
3. Rendering desired manifests.
4. Comparing against live resources and computing sync status.
5. Executing sync when requested or when an automated policy applies.
6. Monitoring the operation, hooks, and resource health.

Distinguish three axes:

- **Sync status** indicates whether live state matches desired state according to the comparison logic.
- **Operation status** indicates whether a sync operation is running, succeeded, or failed.
- **Health** indicates how resources are evaluated according to health check logic.

A successful operation can leave an application in an unhealthy state. A Synced Application can also experience Pod errors due to external dependencies. When troubleshooting, do not use one status label to replace all three questions.

If auto-sync is enabled, `selfHeal` and `prune` control different behaviors. `selfHeal` handles direct changes made on the cluster; `prune` handles deleting managed resources that are no longer in desired state. Detailed configuration must follow [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Modifying a Deployment directly with Helm, kubectl, or another pipeline can become drift to Argo CD. Even when `selfHeal` is off, a subsequent sync or source change can still overwrite the configuration. "Not immediately reverted" does not mean management authority has been transferred.

## 8. Upgrading and Rolling Back with the Right Mechanism

When Argo CD manages an application, upgrades typically start with a source change: chart version, Git revision, values, or image reference. Operations teams review desired manifests and diffs before permitting deployment according to policy.

For example, a repository chart is on `1.4.2` and needs to be upgraded to `1.5.0`:

1. Read chart changes and compatibility requirements.
2. Update the reference and required values in the source managing the Application.
3. Check for renamed resources, immutable fields, CRDs, and migrations.
4. Sync in a staging/test environment, then verify health and application behavior.
5. Promote following the agreed workflow.

That is upgrading an application with Argo CD, even though the input package is a Helm chart.

There are two ways to revert to a previous configuration:

**Change the source back to a known state.** For example, create a commit reverting the chart version and values to a verified set of inputs. This keeps operational intent in the configuration source and allows Argo CD to continue normal reconciliation.

**Rollback from Application history.** Argo CD provides a command to select a history ID:

~~~powershell
argocd app history orders-dev
argocd app rollback orders-dev 7
~~~

The number `7` is just an example; read the real history and inspect that entry's contents before running it. The command changes the cluster and does not automatically edit Git. See [argocd app rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_rollback/).

Argo CD does not allow performing an Application rollback while automated sync is enabled. If an incident procedure uses history rollback, you must handle the automated policy at the proper management source and then bring the configuration source back to a consistent state; see [automated sync semantics](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics).

Do not use `helm rollback` to roll back an Application that is only rendered from a chart by Argo CD. Nor should you treat `kubectl rollout undo` on a single Deployment as a rollback of the entire application configuration: Services, ConfigMaps, and other resources may not revert to the same version.

Reverting to old manifests does not automatically restore data, database schemas, or external service state. Migrations require a separate compatibility and recovery plan.

## 9. Hooks Do Not Preserve All Helm Release Semantics

Helm has hook phases tied to release install, upgrade, rollback, and delete. Argo CD has phases such as PreSync, Sync, PostSync, and others depending on version. The two models have similarities but are not identical. Refer to [Helm Chart Hooks](https://helm.sh/docs/topics/charts_hooks/) and [Argo CD Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

For example, `pre-install` and `pre-upgrade` hooks are mapped by Argo CD to PreSync. Because Argo CD operates on syncs, do not rely on a hook name containing "install" to conclude it runs strictly once. Hooks must tolerate re-execution and must be tested in the Argo CD lifecycle. The compatibility table is in [Argo CD Helm hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

Questions to answer when receiving a chart:

- Which hooks will actually run on the Argo CD version in use?
- Do the hooks mutate data or call external systems?
- Will re-running after a failure produce duplicate results or corrupt state?
- Which step stops if a hook fails, and where is diagnostic information preserved?
- Who manages cleaning up Jobs and extra resources created by hooks?

Performing a selective sync for a few resources is not equivalent to running the Application's full hook workflow; hooks do not run during selective sync. Do not rely on that action if a migration must run before the workload.

If a chart combines Helm hook annotations with Argo CD's native hooks, review precedence rules in the documentation; do not assume both sets of hooks always execute. Similarly, do not treat support for a hook-delete annotation as a guarantee of identical cleanup timing as Helm in every case.

## 10. Deleting an Application, Pruning, and Helm Uninstall Are Three Different Actions

**Prune** during a sync handles resources under Argo CD management that are no longer in desired state, according to selection and relevant policy. It is not a Helm release deletion command.

**Deleting an Application** can happen with or without deleting its resources. The `resources-finalizer.argocd.argoproj.io` finalizer mechanism allows the controller to delete the Application's resources. When deleting non-cascading, resources may remain and keep running, having lost the Application object managing them. See [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

**Helm uninstall** uses Helm release data to delete associated resources. If Helm never created a release for that application, the command does not become an Application removal tool. If an old release still exists, the command can affect resources you are migrating to Argo CD management. See [helm uninstall](https://helm.sh/docs/helm/helm_uninstall/).

Before deleting, determine:

1. Which object holds the authoritative management intent: Git, ApplicationSet, a parent Application, or a Helm workflow?
2. Should workloads or data be preserved after removing management?
3. Are there resources that need protection from pruning or Application deletion?
4. Will another controller recreate the deleted Application or resources?
5. Who is responsible for any remaining resources?

Resource retention options in Argo CD must be evaluated separately for pruning and Application deletion. For instance, `Prune=false` and `Delete=false` serve two different contexts; do not substitute a vague "keep" annotation for understanding the policies. See [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

For PVCs, CRDs, namespaces, or shared resources, verify both the impact on data and dependent objects. Successful deletion in the deployment tool does not mean all external cluster resources were properly reclaimed.

## 11. Avoid Two Workflows Writing the Same Configuration Set

A common confusing scenario:

~~~text
Desired in Git/Argo CD: replicaCount = 2
Helm pipeline runs upgrade: replicaCount = 4
Argo CD syncs again: replicaCount = 2
~~~

The result can be misinterpreted as Helm "failing to keep configuration" or Argo CD "rolling back by itself". In reality, two different sources of intent are acting on the same resource.

The operational principle is to define a single authoritative owner for the deployment configuration of a resource set. Helm can be the packaging and rendering tool in the Argo CD workflow; a CI pipeline can lint charts and publish artifacts. Those tasks do not conflict as long as CI does not also run a second deploy stream against the same objects.

This still permits field-level delegation with Kubernetes controllers or operators when explicitly designed. For example, an HPA controlling replica count must be coordinated with values and Argo CD's diff/sync configuration. Intentional delegation differs from two independent pipelines overwriting an entire Deployment.

`FailOnSharedResource=true` can help detect resources already managed by another Argo CD Application. It is not a global lock preventing the Helm CLI or external systems from writing resources. The option's limits are described in [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

## 12. Migrating from a Helm Release to an Application Under Control

Adopting a workload previously installed by Helm is a change of control authority. Simply creating an Application with the same chart name does not complete the handover.

A recommended workflow:

**Step 1 — Inventory the current state.** Confirm cluster, namespace, release name, chart version, effective values, and actual resources. You can inspect with read commands:

~~~powershell
helm list -n orders-dev
helm history orders -n orders-dev
helm get values orders -n orders-dev --all
helm get manifest orders -n orders-dev
helm get hooks orders -n orders-dev
~~~

Outputs of values and manifests may contain sensitive data. Handle them with appropriate permissions and storage; do not copy them verbatim into Git or public reports.

**Step 2 — Establish the durable source.** Prepare the chart/revision, values, and Application in the intended management source. Do not omit settings previously passed via `--set` or separate files in the old pipeline.

**Step 3 — Preserve identity first.** During initial adoption, try to keep the render release name, namespace, and resource names unchanged. Renaming the chart or changing fullname at the same time can make Argo CD see a new set of objects.

**Step 4 — Stop the old write flow as planned.** Prevent old pipelines or scheduled jobs from running upgrade, rollback, side-effect tests, or uninstall during the handover. Document who is authorized to perform emergency actions.

**Step 5 — Compare before syncing.** Create the Application with auto-sync disabled and check desired manifests, diff, tracking, hooks, and immutable fields. Differences must have explanations; do not assume every change is merely metadata.

**Step 6 — Adopt verified scopes incrementally.** Execute sync according to plan, monitoring operations and resources. Enable automated policy only after the configuration source and sync behavior are accepted.

**Step 7 — Finalize old Helm state.** Argo CD does not automatically update or clean up old release metadata. Helm defaults to storing release info in Secrets within the release namespace, though other backends exist; see [Helm storage backends](https://helm.sh/docs/topics/advanced/#storage-backends). Keeping, archiving, or removing that metadata requires a separate plan and must prevent old Helm commands from causing unintended effects.

Do not run `helm uninstall` as a default "history cleanup" step after Argo CD adopts resources. Helm metadata may still reference active objects. Nor should you bulk-delete release Secrets as proof of handover: that action does not verify diffs, resources, or the new management source.

Complete the handover when Argo CD manages the exact target scope, the old write flow is disabled per procedure, and the operations team knows exactly which tool to use for the next change.

## 13. Hands-On Exercise: A Chart with Helm Labels but No Helm Release

Create a chart in a test repository:

~~~text
labs/lifecycle/
├── Chart.yaml
├── values.yaml
└── templates/
    └── settings.yaml
~~~

`Chart.yaml`:

~~~yaml
apiVersion: v2
name: lifecycle
description: Chart to observe Helm and Argo CD boundary
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

`values.yaml`:

~~~yaml
message: hello-from-chart
~~~

`templates/settings.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-settings
  labels:
    app.kubernetes.io/name: lifecycle
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
    app.kubernetes.io/managed-by: {{ .Release.Service | quote }}
data:
  message: {{ .Values.message | quote }}
  renderReleaseName: {{ .Release.Name | quote }}
~~~

Verify the chart locally:

~~~powershell
helm lint ./labs/lifecycle
helm template lifecycle-demo ./labs/lifecycle --namespace helm-lifecycle-lab
~~~

Local `helm template` produces rendered output; it does not install or create release history. Local render results also do not validate all APIs and cluster conditions; see [helm template](https://helm.sh/docs/helm/helm_template/).

Prepare namespace `helm-lifecycle-lab` and AppProject `labs` allowing the source, destination, and kind `ConfigMap`. After committing the chart, declare:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-demo
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: labs/lifecycle
    helm:
      releaseName: lifecycle-demo
      valuesObject:
        message: managed-by-argocd
  destination:
    server: https://kubernetes.default.svc
    namespace: helm-lifecycle-lab
~~~

The example Application is managed standalone; replace the URL with the repository containing your chart. Auto-sync is not enabled yet. Before proceeding, confirm no other Helm release or Application manages a ConfigMap of the same name in this namespace.

Observation steps:

1. Create the Application, inspect desired manifests and diff.
2. Perform a sync in the test environment.
3. Inspect ConfigMap `lifecycle-demo-settings` and Application history.
4. Run `helm list` in the same namespace.
5. Edit `message` in the source managing the Application, inspect the diff, and sync again.
6. Compare Application history with Helm release information.

Read commands:

~~~powershell
argocd app get lifecycle-demo
argocd app manifests lifecycle-demo
argocd app history lifecycle-demo
kubectl -n helm-lifecycle-lab get configmap lifecycle-demo-settings -o yaml
helm list -n helm-lifecycle-lab
~~~

What needs explaining is that the ConfigMap can carry the label `app.kubernetes.io/managed-by: Helm` because the chart uses `.Release.Service`, while Argo CD's Application and operations are where deployment is tracked. Template labels do not create release metadata.

If `helm list` shows a release, verify which activity created it. A release may have existed in the environment beforehand; do not use a single line of output to conclude Argo CD just created it.

When cleaning up the lab, decide whether to keep the ConfigMap or delete it with the Application. Use the Argo CD deletion mechanism chosen for the exercise, then check remaining resources; do not run `helm uninstall` just because the chart carries a Helm label.

## 14. Diagnosing Common Misconceptions

| Observation | Understanding to Check | Appropriate Action |
| --- | --- | --- |
| Application runs but `helm list` has no matching row | Application is rendered by Argo CD from a chart | Inspect Application, history, manifests, and workload |
| `helm history` stays on an old version after many Argo CD syncs | Old release metadata is not updated by Argo CD | Investigate handover status and block old Helm operations |
| Helm upgrade gets overwritten by Argo CD | Two control flows target the same configuration | Identify the authoritative source and edit that source |
| Changing `releaseName` creates new resources | Chart derives names from release name | Read diff, preserve identity, or plan a migration |
| Rollback ID does not match expectations | Confused Helm revision, Git commit, or Argo history ID | Check the right history system and corresponding content |
| Hook runs on resync | Hook is mapped to an Argo CD phase | Verify idempotency, phase, and cleanup policy |
| Sync succeeds but Pods fail | Apply and workload runtime are separate steps | Check health, events, logs, image, and dependencies |
| Deleted Application but resources still run | Non-cascade deletion or retention policy may have been used | Check finalizers and initial lifecycle decision |
| Resources vanish after an old Helm command | A release still references those resources | Stop the old flow, assess impact, and restore from the right source |

A handover record should clearly document the following information:

~~~text
Application name/namespace:
Destination cluster/namespace:
Chart source and pinned revision:
Values and parameter source:
Render releaseName:
Argo CD tracking mode:
Automatic sync policy:
Deployment history used:
Previous Helm release, if any:
Owner of deployment changes:
Rollback procedure:
Deletion and data-retention procedure:
~~~

You have completed the lesson when you can choose the right place to view history, identify the source to edit for an upgrade, explain the impact of a rollback, and confirm that no independent Helm workflow continues controlling the same configuration set.
