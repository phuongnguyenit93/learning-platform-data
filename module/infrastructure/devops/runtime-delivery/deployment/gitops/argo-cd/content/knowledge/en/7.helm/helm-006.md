# Verifying Precedence Among Helm Values Sources

When a value in `values-dev.yaml` does not show up in the final manifest, the cause may be another configuration layer overriding it. In Argo CD, values do not come only from files: an Application also has `values`, `valuesObject`, and `parameters`. To edit the right place, you must identify which layer wins and inspect the rendered output.

This lesson walks through tracing a key across sources, distinguishing merging from replacement, and practicing with a chart that only creates a ConfigMap. You can verify the entire exercise before syncing any workload.

The repositories, namespaces, and data in the examples are for practice. Prepare an appropriate project, repository connection, and permissions if creating the Application in a cluster.

## 1. Identifying the Five Primary Configuration Sources

| Source | Where Declared | Common Purpose |
| --- | --- | --- |
| Default values | `values.yaml` in the chart | Chart baseline configuration |
| Values files | `spec.source.helm.valueFiles` | Shared and per-environment configuration |
| String YAML | `spec.source.helm.values` | An inline values block embedded in the Application |
| Values object | `spec.source.helm.valuesObject` | Structured values in the Application |
| Parameters | `spec.source.helm.parameters` | Overriding specific keys |

If using `spec.sources`, the Helm configuration sits inside the corresponding source entry. Do not arbitrarily combine `spec.source` and `spec.sources`: when the `sources` array is used, the single `source` field is ignored. See [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

These values layers form the input to Helm. The chart still decides which keys are read and how templates use them. A valid YAML key that the chart never references may produce no resource change at all.

## 2. Precedence Order to Remember

From lowest to highest:

~~~text
chart default values.yaml
    < valueFiles in declared order
    < values
    < valuesObject
    < parameters
~~~

Within `valueFiles`, a file appearing later has higher precedence than an earlier file for overlapping keys. Parameters override values from files and inline settings. The rules are described at [Argo CD Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Example:

~~~yaml
helm:
  valueFiles:
    - values-common.yaml
    - values-dev.yaml
  valuesObject:
    replicaCount: 4
  parameters:
    - name: replicaCount
      value: "5"
~~~

Even if lower-precedence sources set `replicaCount` to `1`, `2`, or `3`, the parameter still picks `5` for the render input. Editing the dev file to `6` will not beat that parameter.

The order in which `parameters`, `valueFiles`, and `valuesObject` appear in the Application YAML does not change precedence between them. Moving `valueFiles` to the bottom of the manifest does not make it beat `parameters`.

Read that rule alongside one critical exception: **`valuesObject` and `values` are not two inline blocks that always merge sequentially**.

## 3. When valuesObject Is Present, values Is Ignored Entirely

Consider a configuration intentionally containing both:

~~~yaml
helm:
  values: |
    replicaCount: 4
    inlineOnly: from-values
  valuesObject:
    replicaCount: 5
~~~

When `valuesObject` is used, the string-based `values` section is ignored. Therefore:

- `replicaCount` receives `5` before evaluating parameters.
- `inlineOnly: from-values` is not passed into render inputs from the `values` block.
- If the chart or `valueFiles` defines `inlineOnly`, its value can come from those sources.

Do not explain this as `valuesObject` only overriding colliding keys inside `values`. Argo CD documentation explicitly states that `values` is ignored; selecting one of the two inline forms is also shown in [the Helm values handling source code](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/values.go).

In long-lived configurations, pick one clear inline format. Only put both together in the hands-on exercise to prove the behavior. Adding a `valuesObject` later can accidentally drop keys previously declared only in `values`.

## 4. Merging by Key Does Not Mean Appending All Data

When combining values layers, watch the data types:

- Scalars such as strings, numbers, or booleans are replaced by the higher-precedence value.
- Maps are merged by key when structures are compatible.
- Lists are generally replaced by the higher-precedence list, not automatically merged by a `name` field.

These rules are described in [Helm coalescing source code](https://github.com/helm/helm/blob/v3.18.4/pkg/chartutil/coalesce.go). When changing tool versions, still test with real charts, especially when data types change.

Map example in the common file:

~~~yaml
service:
  type: ClusterIP
  port: 8080
labels:
  owner: platform
  environment: shared
~~~

Dev file:

~~~yaml
service:
  port: 8082
labels:
  environment: dev
~~~

Expected result:

~~~yaml
service:
  type: ClusterIP
  port: 8082
labels:
  owner: platform
  environment: dev
~~~

Overriding only `service.port` does not erase `service.type` in this compatible map example.

With lists:

~~~yaml
# values-common.yaml
allowedOrigins:
  - https://common-a.example.com
  - https://common-b.example.com
~~~

~~~yaml
# values-dev.yaml
allowedOrigins:
  - https://dev.example.com
~~~

The result is a list containing only `https://dev.example.com`. If dev needs all three entries, declare the full desired list or use a chart design supporting a different organization.

Do not apply Kubernetes strategic merge patch rules to Helm values. A values list whose items have a `name` field is not enough for Helm to treat `name` as a merge key.

## 5. Preparing a Chart to Observe Values

Create the structure in the practice repository:

~~~text
labs/values-precedence/
├── Chart.yaml
├── values.yaml
├── values-common.yaml
├── values-dev.yaml
└── templates/
    └── observed-values.yaml
~~~

`Chart.yaml`:

~~~yaml
apiVersion: v2
name: values-precedence
description: Chart to observe Helm values precedence
type: application
version: 0.1.0
appVersion: "1.0.0"
~~~

`values.yaml`:

~~~yaml
replicaCount: 1
image:
  repository: registry.example.com/orders-api
  tag: chart-default
service:
  type: ClusterIP
  port: 8080
labels:
  owner: chart-author
inlineOnly: chart-fallback
objectOnly: chart-fallback
allowedOrigins:
  - https://default.example.com
~~~

`values-common.yaml`:

~~~yaml
replicaCount: 2
image:
  tag: common
service:
  port: 8081
labels:
  owner: platform
allowedOrigins:
  - https://common-a.example.com
  - https://common-b.example.com
~~~

`values-dev.yaml`:

~~~yaml
replicaCount: 3
image:
  tag: dev
service:
  port: 8082
labels:
  environment: dev
allowedOrigins:
  - https://dev.example.com
~~~

`templates/observed-values.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-observed
data:
  replicaCount: {{ .Values.replicaCount | toString | quote }}
  imageRepository: {{ .Values.image.repository | quote }}
  imageTag: {{ .Values.image.tag | quote }}
  serviceType: {{ .Values.service.type | quote }}
  servicePort: {{ .Values.service.port | toString | quote }}
  inlineOnly: {{ .Values.inlineOnly | quote }}
  objectOnly: {{ .Values.objectOnly | quote }}
  labelsJson: {{ .Values.labels | toJson | quote }}
  allowedOriginsJson: {{ .Values.allowedOrigins | toJson | quote }}
~~~

The chart only creates a ConfigMap. The keys `replicaCount`, `image`, and `service` serve as observation data in this lesson; it does not create a Deployment, pull an image, or open a Service. This keeps the focus on determining the final values.

Values in `ConfigMap.data` are emitted as strings, including numbers. Converting them to strings in the template satisfies ConfigMap's data type; do not infer that every numeric Kubernetes field should be quoted as well.

## 6. Application Using All Layers for Testing

Once the chart has been committed, configure the Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: values-precedence-dev
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: labs/values-precedence
    helm:
      releaseName: values-demo
      valueFiles:
        - values-common.yaml
        - values-dev.yaml
      values: |
        replicaCount: 4
        image:
          tag: inline-values
        inlineOnly: from-values
      valuesObject:
        replicaCount: 5
        image:
          tag: values-object
        objectOnly: from-object
        labels:
          team: orders
      parameters:
        - name: replicaCount
          value: "6"
        - name: image.tag
          value: parameter-tag
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: values-lab
~~~

Replace the repository with where your chart lives. Project `labs` must allow the right source, destination, and `ConfigMap` kind; namespace `values-lab` must already exist if there is no separate namespace creation mechanism.

The example keeps auto-sync disabled. `values` and `valuesObject` appear together solely to verify the exception noted earlier. In real configurations, pick the single inline form to maintain.

For a chart in Git, `valueFiles` in the example are paths relative to `spec.source.path`. Filenames do not carry automatic environment meaning: Helm does not read a dev file just because the Application name ends in `-dev`. You must declare the files to use. See fields in [Application Specification — Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 7. Calculate the Outcome Before Viewing the Render

For the Application above, predict:

| Key | Final Value for Render | Deciding Source |
| --- | --- | --- |
| `replicaCount` | `6` | Parameter |
| `image.repository` | `registry.example.com/orders-api` | Chart default; no higher layer changes this key |
| `image.tag` | `parameter-tag` | Parameter |
| `service.type` | `ClusterIP` | Chart default |
| `service.port` | `8082` | Dev file listed after common file |
| `inlineOnly` | `chart-fallback` | `values` block ignored; falls back to remaining sources |
| `objectOnly` | `from-object` | `valuesObject` |
| `labels.owner` | `platform` | Common file |
| `labels.environment` | `dev` | Dev file |
| `labels.team` | `orders` | `valuesObject` |
| `allowedOrigins` | List with one dev origin | Dev file replaces earlier list |

The most important point to notice is `inlineOnly`. If you predicted `from-values`, you are treating `values` and `valuesObject` like two normal merging layers.

The `image` and `labels` maps show that overriding one branch does not wipe out other branches. The `allowedOrigins` list demonstrates the opposite behavior.

When inspecting `labelsJson`, JSON key ordering is not a pass/fail condition. Compare the key names and values; map serialization order may differ from documentation examples.

## 8. Use a Test Matrix to Prove the Winning Layer

Create each variant from the same chart and record desired manifests. Each row below describes the exact layers retained, not arbitrary deletion steps on a production Application.

| Run | Input Layers | replicaCount | image.tag | inlineOnly |
| --- | --- | --- | --- | --- |
| A | Chart defaults only | `1` | `chart-default` | `chart-fallback` |
| B | Chart + common + dev | `3` | `dev` | `chart-fallback` |
| C | B + `values`, no `valuesObject`, no `parameters` | `4` | `inline-values` | `from-values` |
| D | B + `values` + `valuesObject`, no `parameters` | `5` | `values-object` | `chart-fallback` |
| E | Full as in sample Application | `6` | `parameter-tag` | `chart-fallback` |
| F | E excluding only the `image.tag` parameter | `6` | `values-object` | `chart-fallback` |

Two extra experiments:

**Swap file order.** Keep inline layers and parameters as in Run E, but place `values-dev.yaml` before `values-common.yaml`. `service.port` must become `8081` and `allowedOrigins` becomes the common list. `replicaCount` stays `6` because the parameter keeps higher precedence.

**Edit the dev file while the parameter still exists.** Change `replicaCount` in the dev file to another number, such as `9`. In Run E's Application, the result remains `6`. Even after removing the matching parameter, you must account for `valuesObject` before expecting the dev value to appear.

This is evidence-based verification: pick a key, predict the winning source, change one condition at a time, and compare renders. You do not need to sync every time to know which inputs Helm selected.

## 9. Cross-Checking Locally with Helm

You can start from:

~~~powershell
helm lint ./labs/values-precedence
helm template values-demo ./labs/values-precedence --namespace values-lab
helm template values-demo ./labs/values-precedence --namespace values-lab -f ./labs/values-precedence/values-common.yaml -f ./labs/values-precedence/values-dev.yaml
~~~

The last two render commands correspond to Runs A and B. `helm template` generates local manifest output without installing a release. Local rendering does not replace verification in the Argo CD environment. See [helm template](https://helm.sh/docs/helm/helm_template/).

To simulate Run E, create a temporary file `values-object-lab.yaml` containing the exact contents of `valuesObject`:

~~~yaml
replicaCount: 5
image:
  tag: values-object
objectOnly: from-object
labels:
  team: orders
~~~

Then run from the location containing that temporary file:

~~~powershell
helm template values-demo ./labs/values-precedence --namespace values-lab -f ./labs/values-precedence/values-common.yaml -f ./labs/values-precedence/values-dev.yaml -f ./values-object-lab.yaml --set replicaCount=6 --set-string image.tag=parameter-tag
~~~

Do not pass the contents of the `values` block via another `-f` file when simulating Run E. Argo CD ignored that block because `valuesObject` is present. If you pass both as independent local files, the test is no longer equivalent to the Application.

For reliable comparison, you need the exact same chart, dependencies, values, release name, namespace, and parameters affecting rendering. Helm version and Kubernetes API context can also affect templates. Do not treat YAML rendered on a personal machine as proof that Argo CD received the exact same inputs.

Argo CD's Helm wrapper source code shows ordered values files and inline content being passed as an extra values file; see [Argo CD Helm command wrapper](https://github.com/argoproj/argo-cd/blob/master/util/helm/cmd.go). This provides helpful explanatory context, not an expectation that you modify Argo CD code when encountering values conflicts.

## 10. Inspecting the Actual Result Generated by Argo CD

With the practice Application created:

~~~powershell
argocd app get values-precedence-dev
argocd app get values-precedence-dev --hard-refresh
argocd app manifests values-precedence-dev
argocd app diff values-precedence-dev
~~~

`argocd app manifests` reveals the desired Kubernetes manifests generated by Argo CD from the source, letting you cross-check against the prediction table. See [the app manifests command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Three distinct sources of evidence to separate:

| Where to Check | What Does It Tell You? |
| --- | --- |
| Application spec and config source | Which input layers are declared |
| Desired manifests | How the chart rendered those values into resources |
| Live resources | Which configuration the cluster currently holds |

If the desired ConfigMap already has `replicaCount: "6"` while the live ConfigMap still has `"3"`, first check whether the Application has synced. If desired is still `"3"`, investigate inputs and rendering before touching live state.

Hard refresh helps re-read source data and bypass related caches; it does not fix values files by itself. On an Application with auto-sync enabled, detecting a new diff may trigger deployment per existing policy. The lab keeps auto-sync disabled to observe first.

Do not look solely at the parameters panel in the UI and conclude those are all effective values. The UI may not surface every layer or every file-based value. Both final manifests and actual sources must be inspected together.

Sync only after desired manifests match your intended scope. For this exercise, the output should be ConfigMap `values-demo-observed` matching the prediction table.

## 11. Data Types Can Make Results Differ from Expectations

Precedence answers "which source wins"; data type answers "how is the winning value interpreted".

In `valuesObject`:

~~~yaml
valuesObject:
  featureEnabled: false
  labelText: "false"
  servicePort: 8080
  versionText: "1.20"
~~~

Here boolean `false` differs from string `"false"`; number `8080` differs from string `"8080"`. Templates and chart schema dictate which type is required. See [Helm YAML Techniques](https://helm.sh/docs/chart_template_guide/yaml_techniques/).

In parameters:

~~~yaml
parameters:
  - name: featureEnabled
    value: "false"
  - name: labelText
    value: "false"
    forceString: true
~~~

The `value` field in the Application is an input string, but standard parameters can be parsed by Helm into booleans or numbers. `forceString: true` requests string semantics equivalent to `--set-string`. Merely adding quotes around `value: "false"` in the Application YAML does not replace `forceString`.

Do not force strings for all parameters. If a chart expects a number or boolean, forcing a string can break schema validation or cause template expressions to behave differently. Pick types according to the chart contract and verify rendered output.

A related case is a template using the `default` function: boolean `false` can be treated as empty under that function's semantics and replaced by the default. In that case values merged properly, yet the template behaved differently than you thought. Read the template or chart documentation instead of jumping to the conclusion that Argo CD got precedence wrong. See [Helm default and empty](https://helm.sh/docs/chart_template_guide/function_list/#default).

## 12. Null, Duplicate Keys, and Invalid Structures

**Null is not the same as absent.** During coalescing with chart defaults, `null` can be used to remove a default key. For example, switching a probe from `httpGet` to `exec` may require deleting the old branch if the chart is designed that way. See [Helm Values Files — Deleting a default key](https://helm.sh/docs/chart_template_guide/values_files/#deleting-a-default-key).

Do not use `null` as a universal "clear override and return to default" trick across all charts. To remove an override, you normally remove the override entry at the source and re-render; that differs from explicitly passing `null`.

**Duplicate YAML keys are not a layered configuration design.** Some parsers take the last occurrence, while others warn or reject. Avoid:

~~~yaml
replicaCount: 2
replicaCount: 7
~~~

Similarly, keep one authoritative parameter entry per key. Documentation notes cases where duplicate parameter names take the last value, yet intentionally creating multiple entries, mixing string-forcing, and file parameters makes operational intent hard to read. Normalize configuration rather than relying on duplicates.

**Type changes on a branch must be investigated.** If a lower layer defines `service` as a map while an upper layer sets it to a string, a template reading `.Values.service.port` can fail. Having no Kubernetes manifests to sync does not mean you need higher cluster privileges; the bug can sit right in the render inputs.

If the chart includes `values.schema.json`, use schema errors to pinpoint mismatched values. Do not disable schema validation just to ignore an unexplained type error.

## 13. Values from Another Repository Still Follow File Order

Example where chart and values live in two sources:

~~~yaml
spec:
  sources:
    - repoURL: https://charts.example.com
      chart: orders
      targetRevision: "1.4.2"
      helm:
        valueFiles:
          - $config/environments/common.yaml
          - $config/environments/dev/orders.yaml
        valuesObject:
          replicaCount: 4
    - repoURL: https://git.example.com/platform/environment-values.git
      targetRevision: main
      ref: config
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

`ref: config` maps the `$config` variable to the root of the values repository. Referenced paths start with that variable; they are not relative to the chart directory. The values source omits `path` in this pattern so it only supplies values and is not asked to generate extra Kubernetes resources.

Even when files reside in another repository, the order inside `valueFiles` still decides which file wins on duplicate keys. `valuesObject` and `parameters` on the Helm source can still override those files. See [Helm value files from external Git repository](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/#helm-value-files-from-external-git-repository).

This is values precedence within a single chart render. It differs from the rule where multiple sources emit the same Kubernetes resource and the later source's resource is chosen. Do not use a source's array position to explain precedence between individual values files.

To reproduce a deployment, record both the chart version and the values repository revision. Pinning the chart version while letting values move on a branch still allows rendered output to change over time.

## 14. Additional Sources and Easily Overlooked Paths

Beyond the five primary layers, Argo CD supports `fileParameters`, corresponding to passing file contents for a parameter:

~~~yaml
helm:
  fileParameters:
    - name: applicationConfig
      path: files/application.conf
~~~

This does not parse that file as a values YAML and merge its keys. It assigns the file's contents to the `applicationConfig` key for the chart to use. Fields and `--set-file` semantics are described in [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The five-source precedence table earlier in this lesson should not be used to infer every conflict when mixing `fileParameters` and other parameter forms on the same key. Avoid duplicate definitions; when investigating a system that mixes them, check the running version and actual render command.

If a repository uses `.argocd-source.yaml` or Application-specific override files, those can also alter the source configuration used during rendering. Therefore, the Application spec shown on screen may not explain every input. See [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git).

With `ignoreMissingValueFiles: true`, missing files can be skipped so remaining layers still render. This is useful for optional overrides, yet can hide a typo in an environment filename. Verify which files were actually used before explaining why common values are showing up.

Do not assume all Argo CD versions share identical glob support for `valueFiles`. When verifiable behavior is needed, start with an explicit file list and concrete ordering.

## 15. Procedure for Investigating a Value That "Refuses to Change"

Follow this order:

1. Confirm you are reading the right Application, Helm source, cluster, and revision.
2. Search for the key across the chart, values files, inline content, and parameters.
3. Check if `valuesObject` is causing `values` to be ignored.
4. Check file order, missing files, paths, and source override files.
5. Check map/list structures, `null`s, and data types.
6. Verify whether templates actually read that key or apply other logic.
7. Inspect desired manifests before comparing live state.
8. Edit the authoritative source, re-render, and read the diff before syncing.

Example of an old hotfix:

~~~yaml
parameters:
  - name: image.tag
    value: hotfix-2026-11
    forceString: true
~~~

Later, the release team updates `image.tag` in `values-dev.yaml`, yet the desired image stays unchanged. You must evaluate and remove or update the old parameter in the source managing the Application. Editing the live Deployment or syncing repeatedly will not make the dev file override the parameter.

If the Application is generated by an ApplicationSet or parent Application, direct changes may be overwritten. Record and edit at the Application-generating source. CLI updates to parameters also do not create Git commits automatically; maintain one clear configuration source.

Values in Applications, rendered outputs, and config files can contain secrets. Do not use real tokens or passwords in exercises; when gathering evidence from real systems, limit shared data and redact sensitive information.

Template table for tracing a key:

| Source | Has Key? | Value/Type | Used? | Why Did It Win or Lose? |
| --- | --- | --- | --- | --- |
| Chart default |  |  |  |  |
| Common file |  |  |  |  |
| Environment file |  |  |  |  |
| `values` |  |  |  |  |
| `valuesObject` |  |  |  |  |
| `parameters` |  |  |  |  |

The hands-on exercise is complete when you accurately predict matrix A–F, prove the `valuesObject` exception using the `inlineOnly` key, and identify the source to edit when a stale parameter masks changes in an environment file.
