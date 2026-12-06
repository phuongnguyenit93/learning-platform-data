# Declaring a Kustomize Source in an Application

## Lesson Objectives

After this lesson, you will be able to declare an Application that reads Kustomize configurations from Git, select the proper overlay directory, understand tool detection mechanics, and inspect manifests before syncing. You will also know the role of `source.kustomize` and common pitfalls when the source, path, or namespace does not match.

This lesson belongs to the **Kustomize** chapter of the `DEVOPS_ARGO_CD` module. The example uses a ConfigMap to focus on how an Application selects inputs and generates desired state, without needing an image or running workload yet.

## 1. An Application Selects the Kustomize Build Entrypoint

For a Git source, three main fields work together:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: apps/catalog/overlays/lab
```

Read in order:

```text
Which repository?
  → which Git revision?
    → which Kustomize directory in that revision?
      → which manifests are built?
```

Argo CD fetches the source at the resolved revision, builds the configuration with Kustomize, and compares the manifests against the cluster. The source path is an input directory; it does not directly mean "target namespace" or "workload name". [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

The `example` domain in this lesson is illustrative. When practicing, replace it with a real repository containing the corresponding files and appropriate read permissions.

## 2. `path` Points to a Directory Containing a Kustomization

A common layout:

```text
apps/catalog/
├── base/
│   ├── kustomization.yaml
│   └── configmap.yaml
└── overlays/
    ├── lab/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
```

If you want the lab configuration, the Application points to:

```yaml
path: apps/catalog/overlays/lab
```

Do not point to the file `apps/catalog/overlays/lab/kustomization.yaml`. Do not lazily point to `apps/catalog` expecting Argo CD to pick an overlay automatically based on the destination namespace.

An overlay references a base via its Kustomization. Argo CD only picks the build entrypoint; Kustomize continues reading the resources and patches configured from that entrypoint. Base and overlay concepts let you reuse Kubernetes configuration and then apply environment-specific differences. [Kubernetes and Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

If you point directly to the base, you may render manifests missing environment patches, suffixes, or namespaces. A successful build does not prove the source path matches your intent.

## 3. How Does Argo CD Detect Kustomize?

When no specific tool is forced, Argo CD detects the source based on files at the selected path. Kustomize is detected via `kustomization.yaml`, `kustomization.yml`, or `Kustomization`; a directory containing `Chart.yaml` can be detected as Helm according to the documented precedence. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

You can leave the Application minimal to rely on auto-detection, or explicitly declare Kustomize configuration:

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: apps/catalog/overlays/lab
  kustomize: {}
```

An empty block expresses the intended tool; it does not create a missing Kustomization or fix invalid contents.

Do not configure `directory`, `helm`, and `kustomize` simultaneously on the same source expecting them to run in sequence. Multi-tool or plugin integrations require a dedicated supported design, not arbitrary block combinations.

Also note that an Argo CD installation can disable certain built-in tools. If the source is valid but the tool is disallowed, check the platform configuration with your system administrator.

## 4. A Complete Application Still Needs `project` and `destination`

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-kustomize-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: apps/catalog/overlays/lab
    kustomize: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Assumptions of the example:

- Argo CD is running and manages the corresponding target cluster.
- The real repository has the required structure, with credentials prepared if the source is private.
- AppProject `platform-lab` allows the source, destination, and required resource types.
- Namespace `catalog-lab` has been created by the lab workflow.
- No other Application manages the same resource identifiers.

`metadata.namespace: argocd` is where the Application object resides, distinct from the ConfigMap's target namespace. `destination.server` in the example refers to the local cluster of the installation; do not copy this address if your real target is another cluster. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The example does not enable automated sync. You can inspect desired state and diffs before requesting a sync according to the lab workflow.

## 5. Prepare a Minimal Base in Git

In your practice repository, create `apps/catalog/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  environment: base
  logLevel: info
```

File `apps/catalog/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

ConfigMap is a Kubernetes resource. Kustomization is the build configuration Kustomize reads to generate manifests; in this flow, you do not apply it as a workload requiring its own controller on the cluster.

The base does not hardcode a namespace. The overlay adds environment-specific differences. This organization lets you clearly see which output comes from original resources and which comes from transformations.

There are no real Secrets in this lab. For real applications, choose an appropriate secret management mechanism instead of placing plaintext credentials in a ConfigMap.

## 6. Prepare the `lab` Overlay as the Build Entrypoint

File `apps/catalog/overlays/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: catalog-lab
nameSuffix: -lab
patches:
  - target:
      kind: ConfigMap
      name: catalog-settings
    patch: |-
      - op: replace
        path: /data/environment
        value: lab
```

This overlay performs three observable actions:

1. Loads resources from the base.
2. Sets the namespace and name suffix for the output.
3. Replaces `data.environment` with `lab` using a patch targeting the corresponding ConfigMap.

The path `../../base` is resolved from the overlay's Kustomization location, not from your laptop root or the Application's namespace. Keep the repository structure consistent and verify all paths are committed at the revision the Application uses.

In this simple example, the expected output is ConfigMap `catalog-settings-lab` in namespace `catalog-lab`, with `environment` set to `lab` and `logLevel` set to `info`.

A wrong path or wrong patch target can cause the build to fail. Do not enable error-ignoring flags or switch to Directory just to silence messages without understanding what the configuration is supposed to build.

## 7. Build the Right Overlay Locally Before Declaring It in Argo CD

From the repository root:

```bash
kubectl kustomize apps/catalog/overlays/lab
```

If using the standalone Kustomize CLI suitable for your environment:

```bash
kustomize build apps/catalog/overlays/lab
```

These are two ways to generate manifests, not a requirement to run both in every scenario. The tool embedded in `kubectl` can differ in version from the standalone CLI or `repo-server`, so note the tool used when reproducing results.

Expected resource portion:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings-lab
  namespace: catalog-lab
data:
  environment: lab
  logLevel: info
```

Key ordering and formatting may vary while the meaning remains equivalent. Check `kind`, `name`, `namespace`, and `data`; do not merely check that the command exits successfully.

This step does not create the ConfigMap on the cluster. It confirms what desired state the overlay and local checkout generate before comparing with Argo CD.

## 8. `targetRevision` Must Contain the Right Directory and Dependent Files

With a Git source:

```yaml
targetRevision: main
```

The Application follows a repository reference, not the uncommitted working tree on your machine. If you just added a local overlay without pushing it to the remote revision in use, Argo CD cannot read those files yet.

Common choices are branch, tag, or commit. If tracking a branch, the source can advance to new commits; if you need to pin specific inputs, choose a verified real commit per your team's workflow. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

When local builds succeed but Argo CD cannot find the path, verify:

- Is the repository URL correct?
- Is the branch/tag/commit correct?
- Does the path exist at that revision, including exact letter casing?
- Are the base, patches, and data files included in the committed source?
- Do any inputs exist only on a personal machine or outside readable scope?

Do not enter a random SHA as a practice configuration. The revision must resolve in the real source and contain the desired configuration.

## 9. `source.kustomize` Adds Inputs at the Application Level

Certain settings can be declared under `source.kustomize`, such as:

| Group | Impact to Understand |
| --- | --- |
| `namePrefix`/`nameSuffix` | Changes how resource names are generated |
| `images`/`replicas` | Overrides supported workload inputs |
| `commonAnnotations`/`commonLabels` | Adds metadata; labels may affect selectors depending on options |
| `patches`/`components` | Adds transformations or shared configuration modules |
| `namespace` | Instructs Kustomize to handle namespaces |
| `version` | Selects a Kustomize version pre-configured in the system |

Check the exact list and behavior against your Argo CD version. Do not assume this block accepts every `kustomization.yaml` field or every CLI flag. [Kustomize options](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

For example, replace the empty block with:

```yaml
kustomize:
  commonAnnotations:
    example.com/team: platform
```

The output can add the annotation alongside transformations already in the overlay. If adding `namePrefix` or `nameSuffix`, review the resulting identifiers and how they interact with values already declared in the Kustomization.

Be consistent about whether configuration lives in the overlay or the Application. If a value is managed in multiple places, reviewers must know which one determines the result. Read the final manifest when investigating, not just a single source file.

## 10. Kustomize Namespace and `destination` Must Match Intent

There are three commonly seen locations:

```text
Application metadata.namespace
Overlay or source.kustomize.namespace
Application destination.namespace
```

The namespace holding the Application is the management layer. The namespace in Kustomize participates in building the output. The destination namespace only supplies a namespace for namespaced resources when the manifest still lacks that field.

Argo CD advises using `source.kustomize.namespace` when you want Kustomize to handle namespaces; if both it and `destination.namespace` are set, the value generated by Kustomize takes precedence in the manifest. [Setting manifests namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#setting-the-manifests-namespace).

In this lesson, both the overlay and destination use `catalog-lab`, keeping the intent clear. If an overlay outputs a different namespace from `destination`, do not expect `destination` to overwrite every existing field. Check the manifests, related references, and actual permission scope.

The target namespace must also exist or be created by an appropriate process, such as the `CreateNamespace` sync option where supported. Kustomize rendering a namespace string does not automatically create a Namespace object on the cluster.

## 11. Register the Application and Inspect Argo CD Output

Once the files exist in the chosen Git revision, register the demo Application in Argo CD following the lab procedure. Complete credential and project setup before concluding an error is caused by Kustomize.

Inspection commands:

```bash
argocd app get catalog-kustomize-lab --refresh
argocd app manifests catalog-kustomize-lab
argocd app diff catalog-kustomize-lab
```

Check:

- Do the tool and source show Kustomize and the `lab` overlay?
- Does the actual revision contain the prepared changes?
- Does the manifest include ConfigMap `catalog-settings-lab` in `catalog-lab`?
- Is `environment` set to `lab` and `logLevel` set to `info`?
- Were any unintended resources added or removed?

The `manifests` command lets you view the Application's rendered output; `diff` compares target against live using Argo CD's mechanism. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/), [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

On the first run, the missing ConfigMap may appear as a resource to be created. `diff` is not a sync command; applying desired state to the cluster follows configured operations, policies, and permissions.

## 12. Sync and Verify on the Target Cluster

When the manifests and diff are approved in the lab, perform a sync following your workflow. Read the operation status and the actual resource on the target cluster.

For example, replace `lab-cluster` with your real kubeconfig context:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-settings-lab -o yaml
```

A ConfigMap with matching data confirms the lesson's resource reached the target. Since the lesson has no workload consuming the ConfigMap, it does not yet prove a business application is running or picking up configuration.

Next, you can change `environment` in the `lab` patch, review the Git change, and inspect the new desired state before syncing. Until manual sync runs, desired state can differ from live while the old ConfigMap remains on the cluster.

Do not additionally run `kubectl apply -k` against the same resources in parallel with a managed Application. Direct edits can create drift and hinder traceability. Update the authoritative source and observe the proper reconciliation flow.

## 13. The `repo-server` Build Environment Differs from Your Laptop

To compare outputs, you need to know the actual Kustomize version and build options. `source.kustomize.version` selects a version registered by administrators; it does not automatically download and install arbitrary binary names you write.

Certain build options are managed in `argocd-cm` rather than declared directly for every flag inside an Application. Changing global configuration can affect many Applications, so do not use it as a quick fix for an unclear overlay error.

For private remote bases, there are authentication limitations: Argo CD documentation states that remote bases inherit the application repo's credentials and must work with those same credentials, rather than pulling credentials from all other registered repos. [Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

A pinned primary Git commit also does not guarantee immutability for a remote base tracking a moving branch or external data. When reproducibility is needed, determine the full source and revision of all relevant inputs.

## 14. Source Structure Should Express Management Scope

One Application typically selects one overlay for one clear target. `lab` and `prod` overlays can share a base while having separate Applications, policies, and permissions by design.

Example mapping:

| Application | path | Destination |
| --- | --- | --- |
| catalog-lab | apps/catalog/overlays/lab | Lab namespace/cluster |
| catalog-prod | apps/catalog/overlays/prod | Production namespace/cluster |

Changing `path` does not just change an environment label. It can replace the entire set of desired resources. If switching from an overlay to a base or to another application, inspect removed resources and prune policies.

Also check whether a shared chart/base includes cluster-scoped resources or fixed names. Two different namespaces do not guarantee the entire resource set is isolated.

For an ApplicationSet or an Application managed from Git, edit the corresponding template, data, or authoritative source. Modifying a child Application directly may be overwritten by its parent controller.

## 15. Diagnose Errors by the Failing Layer

| Symptom | Priority Check |
| --- | --- |
| Path does not exist | `repoURL`, revision, and path from Git root |
| Kustomization not found | Filename, source directory, and tool detection |
| Using Directory/Helm instead | Forced tool block, marker files, and platform configuration |
| Base or patch unreadable | Relative paths, commit contents, and read restrictions |
| Patch fails to target resource | Kind/name/target criteria and actual resources |
| Local succeeds but Argo CD differs | Revision, Application overrides, version, and build options |
| Cannot access remote base | Network, URL, and credentials compatible with inheritance rules |
| Renders fine but sync rejected | Project, Kubernetes permissions, namespace, and schema/API |

A successful build, `Synced` status, and `Healthy` status answer different questions. A valid source does not guarantee a healthy workload; conversely, an old workload still running does not prove the new source builds cleanly.

Refresh updates observation, and hard refresh involves the manifest cache. Neither creates uncommitted files, fixes a wrong patch target, or grants missing permissions.

## 16. Self-Check

A repository has a base and a `prod` overlay. The Application points to the base, and the destination namespace is `prod`. An operator adds a patch to the overlay on their laptop without pushing the change to Git, and sees that Argo CD does not update the manifests.

Explain:

1. Why does the destination namespace not make Argo CD automatically pick the `prod` overlay?
2. Where must `path` point to build the overlay?
3. Why do files only on the laptop not affect Argo CD's desired state?
4. Which inputs must be compared when local build results differ from `repo-server`?
5. Before changing the source path, which added or removed resources must be reviewed?

You have completed this lesson when you can declare **the correct repository, revision, and Kustomization directory**, and then prove via manifests that the Application builds the exact environment configuration intended for deployment.