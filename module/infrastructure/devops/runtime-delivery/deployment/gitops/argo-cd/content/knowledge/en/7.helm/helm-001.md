# Role of Helm in Generating Manifests for Argo CD

## Lesson Objectives

After this lesson, you will be able to explain where Helm fits into an Application, distinguish rendering from deployment, read the inputs that produce the desired manifest, and observe the result before syncing. You will also practice with a small chart to clearly see how changes in values flow through Argo CD.

This lesson opens the **Helm** chapter of the `DEVOPS_ARGO_CD` module. The focus is on Helm's role in the processing pipeline, without going deep into the full template language or every chart management option.

## 1. Helm Generates Manifests, Argo CD Manages the Application Lifecycle

In a typical integration, Argo CD uses Helm to render charts via the `helm template` mechanism. Argo CD continues to manage comparison, synchronization, and application monitoring. [Helm in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

You can visualize it as follows:

```text
Chart + values + render information
           ↓ Helm
Desired Kubernetes manifests
           ↓ Argo CD
Compare with live resources, perform sync according to policy
           ↓ Kubernetes
Controllers reconcile workloads to the declared state
```

For example, Helm turns `replicaCount: 2` into `spec.replicas: 2` in a Deployment if the template is written that way. Argo CD takes that manifest as input to compare against the cluster. The Kubernetes Deployment controller is the component that goes on to create and manage ReplicaSets and Pods.

Do not attribute every outcome to a single "Helm deployment" step. When investigating, you need to know whether an error occurred while fetching the source, rendering, comparing, applying, or running the workload.

## 2. Chart, Values, Template, and Manifest Are Distinct Objects

| Concept | Role | Example |
| --- | --- | --- |
| Chart | Package of files describing an application/resources | Directory containing Chart.yaml and templates |
| Values | Input data read by templates | message, feature.enabled |
| Template | Formula for generating resources | Using `.Values.message` to populate a ConfigMap |
| Rendered manifest | Concrete Kubernetes YAML output | ConfigMap whose data.message is a string |
| Live state | Resources currently existing on the cluster | ConfigMap read from the Kubernetes API |

Chart structure follows conventions for metadata, values, and templates. [Helm Charts](https://helm.sh/docs/topics/charts/).

A values file is not yet a manifest that can be sent directly to Kubernetes. Conversely, after rendering, a manifest no longer requires expressions like `{{ .Values.message }}` for Kubernetes to understand it.

Separating these layers helps answer a practical question: "Where do I change a value, and which resource will change?" The answer lies in the template that uses that value, not only in the key name in values.

## 3. Argo CD Places Helm at the Desired State Generation Step

General flow of an Application using Helm:

```mermaid
flowchart TD
    S[Application: source, revision, and Helm config] --> R[Repo-server fetches source content]
    R --> H[Helm renders chart]
    H --> D[Desired manifests]
    D --> X[Application controller compares]
    L[Live state from cluster] --> X
    X --> O[Sync status and diff]
    O --> Y[Sync by manual action or policy]
    Y --> K[Kubernetes API and controllers]
```

The repo-server is responsible for fetching sources and generating manifests; the application-controller monitors applications, compares desired with live state, and executes appropriate sync actions. [Argo CD Architecture](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Some results may be cached, so you should not assume that every time you open the UI page a completely fresh Helm run happens. What you need to observe is which source/revision and rendered output Argo CD is using.

Helm does not need permission to modify the cluster just to render a chart at this step. Resource synchronization permissions belong to Argo CD's Kubernetes access flow, along with configured project restrictions and cluster permissions.

## 4. Successful Rendering Does Not Prove Deployment Will Succeed

Break questions down by layer:

| Layer | Verification Question |
| --- | --- |
| Source retrieval | Do the chart and revision exist and can they be read? |
| Rendering | Can templates and values generate manifests? |
| Comparison | How does the desired manifest differ from live? |
| Synchronization | Does Kubernetes accept the operation and resources? |
| Operation | Is the workload ready and serving its intended function? |

A chart may render a Deployment using an API incompatible with the cluster, a nonexistent image, or a configuration that causes the application to fail. Successfully generated YAML only confirms one part of the pipeline.

Similarly, if rendering fails before sync, the workload from the previous deployment may still be serving. Do not equate a failure to generate new manifests with all existing resources disappearing.

The local `helm template` command displays the rendered output and does not perform full Kubernetes server-side checks the way an actual apply does. [helm template](https://helm.sh/docs/helm/helm_template/).

## 5. Which Inputs Affect the Rendered Result?

Do not look at only a single `values.yaml` file. When reproducing a result, you need to identify all relevant inputs:

- Chart content and dependencies at the selected revision/version.
- Default values and the values files being used.
- Overrides declared in the Application or data that generates the Application.
- Release name, namespace, and API/Kubernetes capabilities provided to the render process.
- Helm version, plugins, or tools actually present in the manifest generation environment.

For example, your laptop is at commit A, while the Application tracking a branch has reached commit B. Different render results between the two sides do not prove Helm behaves randomly. You may be feeding two different sets of sources into the tool.

Similarly, a key present in a values file that is also overridden on the Application can produce a result different from what someone only reading the file expects. Before modifying a template, reconstruct the complete set of inputs being used.

A key principle of GitOps is that the desired configuration is traceable. If there are overrides outside the reviewed Git source, you must know where they are managed and who has permission to change them.

## 6. Chart Source Determines How It Is Located, Not the Rendering Role

A chart can live in Git or be published to a Helm repository/OCI registry. Regardless of how it is fetched, Helm still participates in generating manifests for Argo CD to use.

Example of a chart in Git:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: charts/catalog
  helm:
    valueFiles:
      - values-lab.yaml
```

For a chart published in a Helm repository:

```yaml
source:
  repoURL: https://charts.example.com/platform
  chart: catalog
  targetRevision: 0.1.0
```

In the first configuration, `targetRevision` selects a Git revision and `path` selects the chart directory. In the second configuration, `chart` together with the version selects a published package. Having the same field name does not mean a Git commit and a chart version are the same kind of identifier. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The example domains are illustrative. When practicing, use a real accessible source with the proper structure, rather than applying the placeholder URLs as-is.

## 7. A Minimal Chart Makes the Transformation Easy to Observe

The hands-on exercise uses a chart that only generates a ConfigMap. That lets you focus on source → render → diff → sync without having to deal with images or application readiness yet.

In the practice repository, prepare:

```text
charts/
└── catalog/
    ├── Chart.yaml
    ├── values.yaml
    ├── values-lab.yaml
    └── templates/
        └── configmap.yaml
```

### Chart Metadata

File `charts/catalog/Chart.yaml`:

```yaml
apiVersion: v2
name: catalog
version: 0.1.0
description: Minimal chart for observing Argo CD rendering
type: application
```

`version` describes the chart version. In the example of a chart in Git, the Application still selects the source by Git revision; the metadata version does not automatically replace that field.

### Default Values

File `charts/catalog/values.yaml`:

```yaml
message: Default configuration
feature:
  enabled: false
```

### Lab Environment Values

File `charts/catalog/values-lab.yaml`:

```yaml
message: Configuration for lab
feature:
  enabled: true
```

### Resource Template

File `charts/catalog/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-config
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  featureEnabled: {{ .Values.feature.enabled | quote }}
```

`quote` turns the data values into YAML strings. In a ConfigMap, `featureEnabled: "true"` is string data, not a directive telling Kubernetes to automatically enable an application feature.

This template shows that a chart does not have to generate only a Deployment. Helm can generate whatever manifest types the chart defines; the downstream effect depends on the resource type and the components that consume it.

## 8. Render Locally to Verify the Transformation

From the repository root, the following single-line command generates the manifest to stdout:

```bash
helm template catalog-render-lab ./charts/catalog --namespace catalog-lab --values ./charts/catalog/values-lab.yaml
```

Expected resource output:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-render-lab-config
  namespace: catalog-lab
data:
  message: "Configuration for lab"
  featureEnabled: "true"
```

Helm comments/headers may appear; they do not alter the meaning of the resource. What you need to verify are the name, namespace, and data values.

If you omit `--values`, the chart will use its corresponding default values. Predict the output before running: `message` reverts to the default string and `featureEnabled` becomes the string `"false"`.

This step does not create a ConfigMap in the cluster. It confirms what content the chart and values set you selected produce in a local environment. To match Argo CD closely, you also need to align the source, revision, and relevant render inputs.

## 9. Put the Same Chart into an Application

Assume the following are already in place:

- A real repository containing the chart above that Argo CD can read.
- An AppProject `platform-lab` allowing the required source, namespace, and resource kinds.
- Namespace `catalog-lab` prepared on the target cluster.
- No other Application managing a ConfigMap with the same identifier.

Illustrative Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-render-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: charts/catalog
    helm:
      valueFiles:
        - values-lab.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Replace `repoURL` with a real source before applying the configuration to the system. The example uses the `main` branch for easier tracking during the lab; record the resolved commit or choose a specific real commit if you need to pin the source between observation runs.

Automated sync is not declared in the example. Following the lab workflow being used, add the Application to Argo CD and inspect the manifest and diff before syncing.

The default Helm release name in Argo CD is taken from the Application name. In the example, that matches the local command that used `catalog-render-lab`. If you set a different `releaseName`, templates relying on `.Release.Name` may generate different names; review the impact before changing it. [Helm release name](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-release-name).

## 10. Observe the Manifest Argo CD Actually Uses

Observation commands:

```bash
argocd app get catalog-render-lab --refresh
argocd app manifests catalog-render-lab
argocd app diff catalog-render-lab
```

The `app manifests` command lets you view the Application's manifests; compare the source/target and options in use when investigating. [Command Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

On the first run, if the ConfigMap does not yet exist, the diff should show that the resource will be created. Look specifically for:

```text
Name:      catalog-render-lab-config
Namespace: catalog-lab
message:   Configuration for lab
```

Do not expect every byte of local output and Argo CD output to be identical. There may be differences in tracking metadata or formatting. What matters are the fields carrying resource semantics and the cause of any unexplained differences.

After the diff is approved in the lab, trigger a sync using the workflow in place. Inspect the operation and then check the actual resource in the right cluster/namespace. For example, replace `lab-cluster` with the actual target kubeconfig context:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-render-lab-config -o yaml
```

The ConfigMap existing with the right data proves that the lab resource has been applied to the cluster. The exercise has no workload consuming the ConfigMap, so do not infer from this result that a business application is actively running.

## 11. What States Does a Values Change Go Through?

After the first successful sync, change `message` in `values-lab.yaml`, for example to `Configuration for lab revision B`, and push the change into the Git source following the review workflow.

Before the next sync, you may observe:

```text
New Git/source: message B
Argo CD rendered manifest: message B
Live ConfigMap: message A
→ Desired and live currently differ
```

This is the point where Helm has finished generating the new content, but Argo CD has not necessarily applied it yet. The Application may be waiting for a manual sync or the appropriate policy condition.

Once synchronization succeeds:

```text
Desired manifest: message B
Live ConfigMap:   message B
→ Relevant fields match
```

Automated sync and drift self-healing are controlled by policy, not by whether a chart has a values file. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

A changed ConfigMap also does not mean every Pod using it will automatically restart. When applying this to a real application, you must understand how the workload consumes configuration and its corresponding rollout mechanism.

## 12. Why Not Manage in Parallel with the Helm CLI?

An Application using Helm to render is not equivalent to a standalone `helm install` workflow that you operate separately. If you also run `helm upgrade` or `kubectl apply` to modify the same resources outside the source workflow, you can create a live state different from desired.

The consequence depends on policy: Argo CD may detect drift, wait for intervention, or resync according to allowed configuration. Operators then have to distinguish changes reviewed in source from changes applied directly to the cluster.

The `helm list`, `helm history`, and `helm rollback` commands of a separate Helm release do not replace an Application's operation/history either. When an application is managed by Argo CD, start investigations from its source, manifests, operations, and live resources.

If migrating resources from an existing Helm workflow to Argo CD, you need a concrete ownership and lifecycle plan. Do not create two mechanisms simultaneously authorized to modify the same set of resources just because they share a chart.

## 13. Rendering Must Be Deterministic for Diffs to Be Meaningful

A useful reconciliation loop must be able to explain why desired state changed. If the inputs considered fixed remain the same, yet a template generates random values or reads dynamic data, diffs can appear even when no reviewed change occurred.

Situations to watch for:

| Situation | What to Verify |
| --- | --- |
| Template generates random data | Does it change desired state between renders? |
| Dependency on a moving reference | Will the next render fetch different content? |
| Overrides located outside Git | Who manages and changes those values? |
| Laptop and repo-server use different tools | Do rendering capabilities or template behavior differ? |
| Template relies on API information | Do both sides receive the same target cluster information? |

Do not use broad diff ignores just to hide an unexplained result. First identify whether the differing field comes from the template, inputs, or cluster/controller mutations.

For sensitive data, choose a management mechanism supported by your organization and design it so rendering and reconciliation remain controllable. Do not put real passwords in plaintext values examples just to make a diff go away.

## 14. Charts with Hooks, CRDs, or Special Logic Must Be Evaluated Separately

Real-world charts can contain hook Jobs, CRDs, dependencies, or behavior tied to release context. When running under Argo CD, do not assume every event and hook lifecycle behaves identically to the Helm CLI.

Argo CD maps many Helm hook annotations to its own hook mechanism; review the supported list and test the actual ordering/lifecycle before using them for migrations or tasks with side effects. [Helm hooks in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

For CRDs and cluster-scoped resources, review permission scopes, ordering, and an appropriate upgrade plan. Just because a chart can render many resource types does not mean the Application should be granted unrestricted permissions to apply them.

A chart is also configuration-generating code. When using external packages, review the generated resources, permissions, and significant configuration changes before syncing into valuable environments.

## 15. Troubleshooting Errors Along Responsibility Boundaries

| Symptom | First Step to Check |
| --- | --- |
| Cannot read chart/source | URL, revision/version, credentials, and repo-server networking |
| Parse/template error | Template syntax, data types, and values keys being read |
| Works locally but differs in Argo CD | Actual source, commit, overrides, namespace, name, and render tools |
| Renders fine but sync is rejected | APIs, project/Kubernetes permissions, namespace, and validation |
| Synced but workload fails | Workload status, image, runtime configuration, and dependencies |
| Recurring diff with unchanged source | Specific field, dynamic data, and controllers modifying live state |

Render error messages can appear in Application conditions before a new sync operation starts. Read that message and any available manifests rather than reflexively restarting workloads.

Refresh requests an updated observation; hard refresh involves bypassing the manifest cache. They do not fix a broken template, create missing credentials, or guarantee the target API supports a resource.

## 16. Practice Exercises

Using the lesson's ConfigMap chart, answer before acting:

1. If you only change `values.yaml` while `values-lab.yaml` still overrides the same key, will the desired `message` change?
2. If you change `message` in the lab file, which step generates the new manifest and which step updates the live ConfigMap?
3. If local rendering succeeds but Argo CD reports it cannot read the repository, which layer should you inspect?
4. If you change the Application name, what identifiers generated by templates relying on `.Release.Name` could change?
5. Why does a ConfigMap matching desired state not prove that any application is using it?

Hint for the first question: examine the full set of actual inputs and the rendered result; do not assume every edit in a chart changes the final manifest.

You have completed the lesson when you can trace a value from **source and values → template → desired manifest → diff → live resource**, while clearly identifying the responsibilities of Helm, Argo CD, and Kubernetes at each step.
