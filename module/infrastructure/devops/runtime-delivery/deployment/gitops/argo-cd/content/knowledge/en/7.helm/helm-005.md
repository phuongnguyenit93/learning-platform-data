# Passing Values via valueFiles, valuesObject, or parameters

A Helm chart only generates concrete deployment configuration after receiving input values. In Argo CD, the three common approaches are selecting files with `valueFiles`, declaring a YAML object with `valuesObject`, and overriding individual values with `parameters`. Understanding how these sources combine helps you explain why the rendered manifest differs from a file you just edited in Git.

This lesson belongs to the **Helm** chapter of the **DEVOPS_ARGO_CD** module and focuses on the path values take from GitOps declarations to Kubernetes resources. The goal is to choose the right mechanism, predict the final value, preserve proper data types, and verify changes before synchronizing.

## 1. Values Are Chart Inputs

Charts can read configuration from `.Values`, such as:

```yaml
# Excerpt from a Deployment template in an illustrative chart
spec:
  replicas: {{ .Values.replicaCount }}
```

If `.Values.replicaCount` ends up as `3`, the generated manifest will have `spec.replicas: 3`. Values do not modify running resources directly; they affect the rendering process, and Argo CD then compares and syncs the resulting manifests.

Key names are defined by the chart. `replicaCount`, `image.tag`, or `service.port` are common conventions, not a mandatory universal API across all charts. Passing a key that templates do not read may produce no change at all. Before configuring, inspect default values, schemas, and documentation for that exact chart version. [Helm Values Files](https://helm.sh/docs/chart_template_guide/values_files/).

In the following examples, assume the `payments-api` chart supports:

```yaml
replicaCount: 1
image:
  repository: registry.example.com/team/payments-api
  tag: "stable"
service:
  type: ClusterIP
  port: 80
```

URLs, repositories, images, and versions under `example.com` are illustrative data. When practicing, replace them with real sources and use the exact keys of your chosen chart.

## 2. Choosing the Right Mechanism

| Mechanism | Where Is Data Placed? | Suitable When | Points to Control |
|---|---|---|---|
| `valueFiles` | YAML files accessible to Argo CD from a declared source | Multi-field environment configs reviewed as separate files | Paths, file order, and revision holding the files |
| `valuesObject` | YAML object inside the `Application` | Small overrides needed directly inside the app manifest | Data types and avoiding repeating the same key across places |
| `parameters` | List of key names and values in the `Application` | Overriding specific keys, explicit automation inputs | Highest precedence and how Helm parses types |

In all three cases, long-lived configuration should be kept in Git. Entering values via the UI or CLI should be understood as changing the live Application declaration; Git history will only reflect changes if you bring them back into managed configuration.

## 3. Using valueFiles for Per-Environment Configuration

Suppose the chart is stored in Git:

```text
delivery-config/
└── charts/
    └── payments-api/
        ├── Chart.yaml
        ├── values.yaml
        ├── values-common.yaml
        ├── values-staging.yaml
        └── templates/
            ├── deployment.yaml
            └── service.yaml
```

`values-common.yaml` holds shared configuration:

```yaml
replicaCount: 2
service:
  port: 8080
```

`values-staging.yaml` holds staging differences:

```yaml
replicaCount: 3
image:
  tag: "2026.11.0"
```

The Helm configuration section in the `Application`:

```yaml
spec:
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: main
    path: charts/payments-api
    helm:
      valueFiles:
        - values-common.yaml
        - values-staging.yaml
```

This is a source configuration snippet, not a full `Application`. With this Git source, file paths are resolved relative to the chart directory `charts/payments-api`. Therefore, `values-staging.yaml` points to `charts/payments-api/values-staging.yaml` in the repository. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The order of the two files expresses configuration intent: start with the shared baseline, then apply staging overrides. Since `replicaCount` appears in both, the last file determines the value `3`. The chart still supplies defaults that are not overridden, such as `image.repository`.

### When a File Does Not Exist

By default, a listed file that does not exist causes rendering to fail. If your configuration model intentionally allows optional files, you can declare:

```yaml
helm:
  valueFiles:
    - values-common.yaml
    - values-optional.yaml
  ignoreMissingValueFiles: true
```

In this example, if `values-optional.yaml` is absent, Argo CD skips that file. Use this option only when a missing file is an intended state. For instance, if a mandatory production file defining resource limits has a typo in its filename, ignoring it could silently leave the application on unintended defaults. [Values Files in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#values-files).

## 4. Using valuesObject for Configuration Directly Inside the Application

`valuesObject` takes a YAML object rather than a string containing YAML:

```yaml
spec:
  source:
    helm:
      valuesObject:
        replicaCount: 4
        image:
          tag: "2026.11.1"
        service:
          type: ClusterIP
```

The practical advantage is that reviewers see the application declaration and a few key overrides in one place. For large objects spanning hundreds of lines, splitting into values files usually improves readability and reuse.

Note that the following two structures are different data types:

```yaml
# Correct: YAML object
valuesObject:
  replicaCount: 4
```

```yaml
# Wrong type for valuesObject: a multi-line string
valuesObject: |
  replicaCount: 4
```

The `|` character creates a YAML string. Argo CD's string-based inline mechanism is named `values`, not `valuesObject`. When choosing an object, use the object structure matching the CRD schema. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

If the API server rejects the `valuesObject` field, check the Argo CD version and installed `Application` CRD. Installing newer binaries while leaving an older CRD in place is one possibility to check during upgrades; do not arbitrarily change data types to work around a schema error.

## 5. Using parameters to Override Individual Keys

`parameters` is a list of entries with a path name and value:

```yaml
spec:
  source:
    helm:
      parameters:
        - name: replicaCount
          value: "5"
        - name: image.tag
          value: "0012"
          forceString: true
```

The two entries request these outcomes:

- `replicaCount` is set to the number `5` per Helm's standard parameter parsing.
- `image.tag` is preserved as the string `0012` thanks to `forceString: true`.

A parameter's `value` is represented as a string in the `Application` declaration. Quotes around `"5"` give that field the proper YAML schema type, but do not require Helm to keep the final value as a string. When Helm must preserve a string, declare `forceString`. [Argo CD Helm Parameters](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-parameters).

Dots in `image.tag` separate object nesting levels. For a key that literally contains a dot, escape that dot. For example, suppose the chart passes `service.annotations` to Service metadata:

```yaml
parameters:
  - name: 'service.annotations.prometheus\.io/scrape'
    value: "true"
    forceString: true
```

Here, the target annotation is `prometheus.io/scrape`, not a nested structure `prometheus -> io/scrape`. Single-quoting the parameter name preserves the `\` character in YAML. For complex map keys, `valuesObject` is usually easier to read:

```yaml
valuesObject:
  service:
    annotations:
      prometheus.io/scrape: "true"
```

### Connection to the CLI

The following commands illustrate modifying parameters of a test application:

```bash
argocd app set payments-staging -p replicaCount=5
argocd app set payments-staging --helm-set-string image.tag=0012
```

`--helm-set-string` expresses the intent to keep the value as a string. For applications generated by an `ApplicationSet` or managed by a parent Application, direct changes may be reverted by the managing controller. In that case, update the appropriate source template or manifest in Git. [argocd app set](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

## 6. Precedence Order and Calculating the Result

The precedence order from lowest to highest is:

```text
chart's default values.yaml
    < valueFiles
    < values
    < valuesObject
    < parameters
```

Within `valueFiles`, later files have higher precedence than earlier files. `parameters` can cause an edit in a values file to have no impact on the final output. [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

```mermaid
flowchart LR
    A[Chart defaults: replicaCount 1] --> B[Common file: 2]
    B --> C[Staging file: 3]
    C --> D[valuesObject: 4]
    D --> E[parameters: 5]
    E --> F[Deployment manifest: replicas 5]
```

Full example combining mechanisms to observe precedence:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: main
    path: charts/payments-api
    helm:
      valueFiles:
        - values-common.yaml
        - values-staging.yaml
      valuesObject:
        replicaCount: 4
      parameters:
        - name: replicaCount
          value: "5"
        - name: image.tag
          value: "0012"
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Combining with default values and the two files from earlier sections, the results to verify are:

| Key | Final Value | Deciding Source |
|---|---|---|
| `replicaCount` | `5` | `parameters` |
| `image.repository` | `registry.example.com/team/payments-api` | Chart default values |
| `image.tag` | String `0012` | Parameter with `forceString` |
| `service.type` | `ClusterIP` | Chart default values |
| `service.port` | `8080` | `values-common.yaml` |

This is an example for learning the rules. In operational configs, minimize declaring the same key across files, objects, and parameters so reviewers do not have to compute an entire override chain.

### When Both values and valuesObject Are Present

`values` is the inline method using a YAML string:

```yaml
helm:
  values: |
    replicaCount: 6
  valuesObject:
    image:
      tag: "2026.11.1"
```

When both `values` and `valuesObject` are set, Argo CD prioritizes `valuesObject` and ignores the `values` block. Do not interpret this as `replicaCount: 6` being retained simply because the object does not mention that key. Choose one of the two inline forms; in the example above, move `replicaCount` into `valuesObject` if you want it to take effect. [Values precedence rules](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

## 7. Data Types Are Part of Configuration

In a values file or `valuesObject`:

```yaml
replicaCount: 3
featureEnabled: false
image:
  tag: "0012"
```

The three values are a number, a boolean, and a string, respectively. Writing `featureEnabled: "false"` creates a string, not a boolean. Depending on the template, using a string where a boolean is expected can produce unexpected behavior; using a string where Kubernetes requires a number can cause the manifest to be rejected. [Helm YAML Techniques](https://helm.sh/docs/chart_template_guide/yaml_techniques/).

Some practical rules:

- Quote image tags, identifiers, and data that must keep string representation.
- Keep integers for keys where the chart expects numbers, such as `replicaCount` or ports.
- With `parameters`, use `forceString` for strings that Helm might interpret as another type.
- Check the chart schema rather than guessing types from key names.

`forceString` cannot fix an unsuitable template. For instance, the chart must still render a valid image reference and place the right types in Kubernetes fields. [Helm Values Best Practices](https://helm.sh/docs/chart_best_practices/values/).

### Maps and Lists Do Not Merge the Same Way

For maps, keys can be merged across nesting levels. Example defaults:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
```

Environment file only specifies:

```yaml
resources:
  requests:
    cpu: 200m
```

The typical result preserves `memory: 128Mi` and replaces CPU with `200m`.

For lists like `tolerations`, an overriding list typically replaces the old list; do not assume two lists are appended element by element. If an environment needs to retain multiple tolerations, write the full desired list and inspect the rendered manifest. Helm's underlying rule is that scalars and arrays are replaced, while maps are merged. [Helm values coalescing source](https://github.com/helm/helm/blob/main/pkg/chart/common/util/coalesce.go).

## 8. Chart from Helm Repository, Values from Another Git Repository

If the chart comes from a Helm repository while environment files live in Git, declare both sources using `spec.sources`. Do not specify a local filename and expect Argo CD to locate the repository containing it on its own.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  sources:
    - repoURL: https://charts.example.com/platform
      chart: payments-api
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $values/environments/common/payments.yaml
          - $values/environments/staging/payments.yaml
    - repoURL: https://git.example.com/team/environment-values.git
      targetRevision: refs/tags/config-2026.11.0
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

This is an alternative to the Git-source `Application` in earlier sections, not a second application to deploy simultaneously to the same destination.

Key points of this declaration:

- `ref: values` defines the `$values` prefix for the corresponding Git repository.
- Everything after `$values/` is always resolved from the root of the referenced Git repository.
- `$values` appears at the start of the path; it is an Argo CD source reference, not a shell environment variable you need to substitute yourself.
- The Git source has no `path`, so it only supplies values files; if you add `path`, Argo CD may also attempt to generate manifests from that source.
- Using `sources` replaces the single `source` configuration; chart version and the Git revision holding values are managed independently.

Both repositories must be permitted and accessible from Argo CD. The multi-source pattern for Helm values from Git has been available since Argo CD 2.6; on older environments, verify support before adopting it. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

## 9. Verifying Configuration via Manifests

Do not look at just one values file to conclude how many replicas a Deployment should have. The full verification path is:

```text
Current Application
    → current chart/revision
    → values files and their order
    → inline values and parameters
    → rendered manifests
    → resource state in the cluster
```

Once you have prepared a real chart, URLs, and access permissions, you can inspect the lab application:

```bash
kubectl apply -f payments-staging.yaml
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

From the manifests, verify at least two results in the example: the Deployment has `replicas: 5` and the image has tag `0012`. If the chart constructs resource names from the release name, find the Deployment generated by the chart instead of guessing its name.

`argocd app manifests` outputs manifests from the application source; `argocd app diff` compares against cluster state. In scripts, distinguish a diff-present status from rendering or connectivity errors. These two commands answer different questions: "what will be created?" and "where does it differ from the cluster?". [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/), [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Sync according to environment policy only after approving the diff. If the application has auto-sync enabled, a values change can be applied as soon as Argo CD detects the new desired state; review processes must account for that policy.

When saving manifest outputs for review or evidence, use locations approved for storing sensitive configurations. Charts can render `Secret` resources, so outputs are not guaranteed to contain only public configuration.

## 10. Failure Scenarios and Tracing Root Causes

| Scenario | What to Check | Grounded Fix |
|---|---|---|
| Edited `values-staging.yaml` but replicas remain `5` | Is there a higher-precedence `replicaCount` parameter? | Edit or remove the override in the source managing parameters |
| `valuesObject` rejected by API server | Is the field an object or string? Does the CRD support it? | Fix the type or upgrade CRDs alongside the Argo CD version |
| Image tag loses expected formatting | Are values quoted as strings? Does parameter use `forceString`? | Preserve string type in the right mechanism and re-check rendered manifest |
| Listed file not found | Is the path relative to the chart directory or `$ref` root? | Recalculate the path based on source type |
| Production uses unintended baseline defaults | Is the override file missing and allowed to be skipped? | Restore the required file and review `ignoreMissingValueFiles` usage |
| Adding one toleration wipes out old tolerations | Did the list override replace the entire list? | Declare the complete desired list |
| Annotation parameter produces wrong object shape | Were dots in the key treated as nesting separators? | Escape the key properly or move that map to `valuesObject` |
| Changed parameter via UI/CLI and it reverted | Is the Application managed by a controller or another Git source? | Edit the manifest/template at the authoritative configuration owner |
| No diff after changing a key | Does the chart template actually use that key? | Read the right chart version and choose the right values path |
| Rendering succeeds but workload fails | Are values valid for app logic, resources, or connectivity? | Inspect manifests, events, and workload logs per actual error |

Distinguish three failures that often get lumped together: **unable to read values**, **read successfully but overrides do not apply as expected**, and **rendered properly but the application fails at runtime**. Each requires evidence at a different stage.

## 11. Organizing Values for Easy Operations

A practical structure for many teams is keeping defaults in the chart, shared settings in one file, and environment-specific differences in the last file. Use `valuesObject` for a few deliberate small overrides; reserve `parameters` for keys that automation genuinely needs to control.

Recommended review conventions:

1. Each important key has one clear authoritative owner.
2. The file list reflects the order from shared baseline to specific environment.
3. Pull requests clearly show which manifests changed after rendering.
4. A release records both the chart version and the revision containing values.
5. Credentials and secrets are supplied through the system's secrets management mechanism; values only reference them when supported by the chart.

When reverting to an older configuration, restore all layers that changed. Reverting only the staging file while leaving a higher-precedence parameter at a new value may fail to bring manifests back to the previous state.

## 12. Practice Exercise: Predicting Before Rendering

With the `payments-staging` example, follow these steps in the lab environment:

1. Predict `replicaCount` when keeping all files, object, and parameter. Expected result: `5`.
2. Remove the `replicaCount` parameter from the managed manifest and re-render. Expected result: `4`.
3. Next remove `valuesObject.replicaCount`. Expected result: `3`.
4. Swap the order of `values-common.yaml` and `values-staging.yaml`. Expected replica result: `2`.
5. Restore the file order and change the image tag to a string that must be preserved verbatim. Verify its type and representation in the manifest.
6. Try a wrong file path to observe the render error, then fix it by determining the exact path root.

Before viewing each result, write down your predicted value and the source deciding it. You have completed the exercise when you can explain every final value from the `Application` configuration, rather than guessing file edits until the cluster changes.
