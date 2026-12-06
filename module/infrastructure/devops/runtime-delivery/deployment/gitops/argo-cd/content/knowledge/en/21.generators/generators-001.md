# Using the List Generator for Explicit Parameter Sets

The List generator is suitable when you know in advance which Applications need to be created and want to declare each parameter set directly in the ApplicationSet manifest. Each element describes a specific selection such as application, environment, revision, or namespace; the template uses that dataset to create an Application.

The advantage of this approach is that it is easy to read, easy to review, and does not depend on directory or cluster discovery to determine the application set. In return, maintainers must update the list whenever choices are added or removed.

This lesson belongs to the **Generators** chapter of the **DEVOPS_ARGO_CD** module, covering how to write a List generator, bind parameters to the template, verify Application count and identity, and practice modifying the declared set in GitOps.

## 1. Each element is a complete parameter set

Example data:

```yaml
list:
  elements:
    - application: catalog
      environment: dev
      namespace: list-lab-dev
    - application: catalog
      environment: stage
      namespace: list-lab-stage
```

There are two elements, each containing three keys. With a valid template and no filter excluding items, two corresponding Applications are expected.

Do not read this list as "every application multiplied by every environment." The catalog/dev and catalog/stage pairs are written explicitly.

```mermaid
flowchart LR
    A[Element catalog dev] --> T[Shared template]
    B[Element catalog stage] --> T
    T --> D[Application list-catalog-dev]
    T --> S[Application list-catalog-stage]
```

### Key names are chosen by design

`application`, `environment`, and `namespace` are not built-in required fields of the List generator. You can choose appropriate keys and reference those exact names in the template.

You do not need to declare `cluster` or `url` keys if the template does not use them. Legacy List examples often used those two names; the current structure supports other keys for parameter sets. [List Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

### Having a key name does not mean the Application field receives the value

An element containing `namespace: list-lab-dev` does not automatically switch the destination namespace. There must be an expression using it at `template.spec.destination.namespace`.

Similarly, a `revision` key does not automatically change the source revision if the template still hardcodes a fixed value.

## 2. When should you choose List?

List fits small or manually decided target sets: a few lab environments, a pre-provisioned group of clusters, or exception cases that need to be clearly visible.

| Need | Suitability of List |
|---|---|
| Two known environments, each with its own path | Suitable, declare each row clearly |
| A few individually approved app/target pairs | Suitable, avoids generating every combination |
| Automatically discover every new directory in Git | Need to evaluate Git generator |
| Automatically select clusters by registry/labels | Need to evaluate Cluster generator |
| Every combination of two datasets | Need to evaluate Matrix or an appropriate combining structure |
| Hundreds of similar rows requiring repetitive updates | May need another data source or generator |

### Explicitness helps review but does not guarantee correctness

Reviewers seeing each element is an advantage. However, the list can still contain a wrong path, an out-of-scope namespace, or duplicate Application names.

You must inspect the values and the resulting output set, not just look at the YAML line count.

### List does not discover or provision clusters

An element specifying a server URL does not create a cluster in the Argo CD registry, does not create a kubeconfig, and does not grant Kubernetes permissions. The target must be registered and have execution permissions according to the installation's model.

In this lab, both environments use the existing local cluster and pre-created namespaces.

## 3. Complete manifest for two environments

The following example uses Go template and string parameters for easy tracking:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: explicit-list-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - application: catalog
            environment: dev
            destinationNamespace: list-lab-dev
            sourcePath: apps/catalog/dev
            revision: main
          - application: catalog
            environment: stage
            destinationNamespace: list-lab-stage
            sourcePath: apps/catalog/stage
            revision: main
  template:
    metadata:
      name: 'list-{{.application}}-{{.environment}}'
      labels:
        lesson: explicit-list
        environment: '{{.environment}}'
        owner-team: platform-lab
    spec:
      project: list-generator-lab
      source:
        repoURL: https://git.example.com/training/list-generator-labs.git
        targetRevision: '{{.revision}}'
        path: '{{.sourcePath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.destinationNamespace}}'
```

Replace `repoURL` with a real source. Prepare the project, namespaces, and corresponding source per the lab before using. The example does not enable automated sync.

### Fixed fields and variable fields

| Field | Value source in the example |
|---|---|
| Application name | Combines the element's `application` and `environment` |
| Project | Fixed `list-generator-lab` |
| Repository | Fixed lab repository |
| targetRevision | `revision` from the element |
| source.path | `sourcePath` from the element |
| destination.server | Fixed local cluster |
| destination.namespace | `destinationNamespace` from the element |

Keeping project/repo/server fixed keeps the lesson scope clear. If those fields need to vary, permissions to edit the corresponding parameters must be governed.

### Expected output

| Application | Source path | Workload namespace |
|---|---|---|
| list-catalog-dev | apps/catalog/dev | list-lab-dev |
| list-catalog-stage | apps/catalog/stage | list-lab-stage |

The ApplicationSet and child Applications reside in the lab's control plane model in `argocd`. Workload namespaces are separate destination values; do not confuse them with where the Application CR lives.

## 4. Binding keys with Go template and detecting missing data

With Go template, use a leading dot when looking up a key:

```yaml
name: 'list-{{.application}}-{{.environment}}'
```

Do not mix legacy syntax like `{{application}}` with `goTemplate: true` and expect them to be equivalent.

The option:

```yaml
goTemplateOptions:
  - missingkey=error
```

helps detect keys that are looked up but do not exist. The Go template mechanism is described in [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### Missing key example

If an element is written as:

```yaml
- application: catalog
  environment: stage
  destinationNamespace: list-lab-stage
  revision: main
```

but the template looks up `.sourcePath`, fix the missing data according to the contract instead of disabling the check and accepting an empty path.

`missingkey=error` does not check whether the path exists in Git or whether the namespace has been provisioned. Those are separate preconditions.

### Optional fields need an appropriate lookup method

Suppose `suffix` is optional; you can use:

```yaml
name: 'list-{{.application}}-{{.environment}}{{dig "suffix" "" .}}'
```

Do not let an arbitrary suffix change the identity of a running application without review. Define the meaning of the field as well, not just the fallback value.

### Quote values that are meant to be strings

If the contract requires strings such as a version or a text-based flag, quote them so YAML does not infer an unintended type:

```yaml
revision: "1.2.3"
featureLabel: "false"
```

When a value is a true boolean, keep it as a boolean intentionally. Do not treat `false` and `"false"` as the same type.

## 5. Data types and nested data

The main example uses all keys at a flat level. When you need to group data in the appropriate Go template branch, you can declare:

```yaml
- application: catalog
  environment: dev
  values:
    tier: sandbox
    owner: team-red
```

The string template reads:

```yaml
metadata:
  labels:
    tier: '{{.values.tier}}'
    owner-team: '{{.values.owner}}'
```

In the Go template branch, current List code preserves element structure; the legacy fasttemplate branch handles string values and `values` differently. Check your version when using booleans/lists/objects, especially when migrating from legacy configurations. [List generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/list.go).

### Standard templates still have field type limits

Having a boolean in the input data does not make a boolean field on the Application automatically support string expressions. For example:

```yaml
enabled: '{{.autoSync}}'
```

is not a directly valid way to template a boolean inside an Application template.

You can use a fixed boolean or `templatePatch` when a variable value is genuinely needed. There is no need to add that complexity for a List that only varies path and namespace.

### Conditions with the string false can be misleading

If the input is:

```yaml
autoSync: "false"
```

then `if .autoSync` sees a non-empty string, not boolean false. For an all-string contract, compare explicitly against allowed strings. For a boolean contract, validate the type and use true booleans.

Do not arbitrarily change types across elements. Explicit data must be consistent so the template can be understood and verified.

### Input values are not automatically Helm values

The `values` key of an element is only generator data when declared as above. It does not automatically become `spec.source.helm.values` or `valuesObject` on the Application.

If the goal is to pass Helm configuration, the template or patch must map properly typed data to the Helm fields. Inspect the rendered Application to verify rather than inferring from key names.

## 6. Designing stable identity for each element

In the example, the Application name depends on:

```text
application + environment
```

It does not depend on the element's position in the array. Reordering two elements while keeping all data unchanged does not mean Application names need to change.

### Do not use index as long-term identity unnecessarily

If an app name is tied to first/second position, inserting an element can cause the names of subsequent apps to change. Choose keys with more stable meaning such as app, environment, and provisioned target.

When multiple clusters are needed, the name must include enough context to avoid collisions. Cluster names used in app names must be normalized and checked for uniqueness.

### Two different elements can still generate the same name

Example data:

```yaml
- application: catalog
  environment: dev
  sourcePath: apps/catalog/dev-a
- application: catalog
  environment: dev
  sourcePath: apps/catalog/dev-b
```

If the naming formula only uses application/environment, both will attempt to create the same name. Changing the path does not automatically differentiate Application identity.

Inspect the entire expected name set. Do not treat List as an automatic deduplication mechanism by app name.

### Different Application names can still target the same resource

Two apps can render the same group/kind/namespace/name, especially when sharing a source path. For example, two Applications both render `ConfigMap/catalog-settings` in the same namespace.

Cross-check both Application identity and workload identity. In the lab baseline, the workload namespaces differ, so the two identically named ConfigMaps remain two distinct objects.

## 7. What do adding, editing, and reordering elements mean?

| List source change | What to observe |
|---|---|
| Add element with a new resulting name | A new Application is expected to appear |
| Change revision/path, keep name unchanged | Desired spec of the existing Application changes |
| Change a field included in the naming formula | May create a new Application identity and remove the old name |
| Reorder elements, keep datasets unchanged | Not a deployment ordering mechanism |
| Remove element or filter out of results | Application may leave the desired set; lifecycle must be reviewed |

A static List does not automatically read an external inventory file to learn about new members. If the List lives in Git, the governance mechanism must deliver ApplicationSet manifest changes to the cluster; the generator uses the data currently held by the controller.

### Adding an app in a provisioned namespace

After preparing a separate source and resource name, you can add an element:

```yaml
- application: billing
  environment: dev
  destinationNamespace: list-lab-dev
  sourcePath: apps/billing/dev
  revision: main
```

Expect `list-billing-dev` to be added while the two catalog apps keep their names. The new path must render a distinct resource, such as `billing-settings`; do not reuse catalog's ConfigMap.

### Changing revision does not mean immediate sync in every configuration

ApplicationSet updates the Application's desired spec according to its policy. Whether the workload syncs immediately also depends on manual/automated sync, sync windows, permissions, and system state.

In this lesson, automated sync is not enabled so learners can distinguish the Application generation/update step from the workload deployment step.

### Array order is not rollout order

Placing dev before stage does not automatically force stage to wait for dev to become Healthy. If deployment coordination is required, design an appropriate mechanism rather than using element position as a dependency.

A parameter list itself is not a multi-step workflow.

## 8. Selector filters parameter sets after generation

You can use a post selector when you only want elements matching a condition:

```yaml
generators:
  - list:
      elements:
        - application: catalog
          environment: dev
          destinationNamespace: list-lab-dev
          sourcePath: apps/catalog/dev
          revision: main
        - application: catalog
          environment: stage
          destinationNamespace: list-lab-stage
          sourcePath: apps/catalog/stage
          revision: main
    selector:
      matchLabels:
        environment: dev
```

`selector` sits at the same level as `list` in the generator item, not inside `list.elements`, and it is not a Pod label selector.

In the example with no other generator, only the dev set remains to create an Application. This mechanism is described in [Post Selector all generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Post-Selector/).

### Selector uses parameter data

The `environment` key must appear in the parameter set in a way supported by the generator. Putting an environment label on the outer ApplicationSet does not automatically add that key to each element.

When counting results, count the elements after filtering. Do not see two elements in YAML and conclude the controller must create two apps.

### Changing the selector can shrink the Application set

If the baseline has already created stage, applying a dev-only selector can cause stage to leave the desired set. This is not merely changing how a list is displayed in the UI.

Do not apply a filter to "hide" a running app without reviewing create/update/delete policies and resources that must be preserved. In a lab with workloads, test the filter via preview or a separate copy first.

## 9. Single List, multiple Lists, and dynamic lists differ

Two elements in one List are two explicit sets. Two sibling List generators also contribute separate groups of results; they do not automatically take pieces of each other to combine into one set.

If you need to combine data, you must use an intentional combining generator. Do not split `applications` into the first List and `namespaces` into the second List and expect ApplicationSet to infer the relationship between the two arrays.

### elementsYaml is a different option from basic inline lists

ApplicationSet supports `elementsYaml` to accept a YAML/JSON list, which can be combined with another generator source. That is an extension option when data is no longer written directly as `elements` like the baseline.

Do not simply change the field name, pass a file path, and expect List to read the file automatically. `elementsYaml` takes list content according to the mechanics of its configuration.

Current code appends elements from `elementsYaml` to `elements` results when both contain data. Therefore, avoid treating the two fields as mutually exclusive replacements; check counts and name collisions when using both simultaneously.

### Only switch to dynamic when the need is clear

If the goal is managing a few manually approved parameter sets, inline List is easier to read than a multi-layer combined structure. If the count grows and requires repetitive edits, evaluate an appropriate data source while keeping the key/type/naming contract stable.

Do not switch sources by letting two ApplicationSets manage the same set of Applications/workloads without an ownership handoff plan.

## 10. Preparing a narrow lab to observe the full flow

The lab uses a dedicated Argo CD instance with a compatible ApplicationSet controller, CRD, and CLI. Prepare:

```text
Control plane: argocd
Workload namespaces: list-lab-dev, list-lab-stage
Repository: lab source with real repoURL substituted
Project: list-generator-lab
ApplicationSet: explicit-list-lab
Application names: list-catalog-dev, list-catalog-stage
```

The operator must have lab admin permissions to create the project/ApplicationSet and read/sync permissions for the corresponding apps. Do not use resources owned by someone else as test subjects.

### 10.1. AppProject scoped to lab resources

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: list-generator-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/list-generator-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: list-lab-dev
    - server: https://kubernetes.default.svc
      namespace: list-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace the URL consistently with the ApplicationSet. The two namespaces are pre-provisioned; the project does not allow lab apps to deploy Namespaces or other resource kinds.

AppProject restricts an Application's source, destination, and object kinds; a valid List does not bypass these restrictions. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 10.2. Workload sources per element

The repository contains:

```text
apps/catalog/dev/configmap.yaml
apps/catalog/stage/configmap.yaml
```

Dev manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: list-lab-dev
data:
  environment: dev
  release: v1
```

Stage manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: list-lab-stage
data:
  environment: stage
  release: v1
```

These are two plain YAML directories; Helm or Kustomize is not needed yet. If another rendering tool is used, keep the resulting resources/namespaces compliant with the project.

Commit/push the source before generating and syncing Applications. If using a revision other than `main`, update the elements to reference the actual existing source.

## 11. Preview, create Applications, and sync workloads

### 11.1. Preview the Application set

Save the complete manifest from section 3 to a lab file, e.g. `explicit-list-lab.yaml`. With a supported version and permissions, run:

```bash
argocd appset generate explicit-list-lab.yaml -o yaml
```

Configure connection to the right server/context and corresponding permissions. This is not a promise that the tool is an offline renderer requiring no API/credentials. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Verify:

```text
Application count: 2
Names: list-catalog-dev, list-catalog-stage
Project: list-generator-lab
Repo: actual lab repository
Path: dev/stage matching elements
Revision: matching each element's value
Destination: corresponding provisioned namespace
No unintended automated sync
```

Preview only checks part of the flow. Repo-server still must read/render the source, AppProject must allow it, and Kubernetes must accept the workload during sync.

### 11.2. Create the ApplicationSet via the lab governance source

Apply through GitOps or the Kubernetes governance mechanism assigned for the lab. Do not manually create the two child Applications as a substitute for verifying List.

Inspect the created objects:

```bash
kubectl get applicationset explicit-list-lab -n argocd -o yaml
kubectl get application list-catalog-dev -n argocd -o yaml
kubectl get application list-catalog-stage -n argocd -o yaml
```

Check conditions, spec, and `ownerReferences`. If no apps appear, identify parameter generation/rendering errors or controller permission issues before moving on to workload errors.

### 11.3. Sync and read the actual ConfigMaps

With an identity holding scoped permissions, inspect the app/diff and then execute:

```bash
argocd app get list-catalog-dev --refresh
argocd app sync list-catalog-dev
argocd app wait list-catalog-dev --sync --health --timeout 180
argocd app get list-catalog-stage --refresh
argocd app sync list-catalog-stage
argocd app wait list-catalog-stage --sync --health --timeout 180
```

Read both ConfigMaps with appropriate Kubernetes permissions:

```bash
kubectl get configmap catalog-settings -n list-lab-dev -o yaml
kubectl get configmap catalog-settings -n list-lab-stage -o yaml
```

Cross-check `data.environment`, revision, and actual tracking. Two existing Applications do not by themselves prove that source path, destination, and workload are all correct.

If `wait` times out, read the specific condition/message. A timeout does not by itself identify the failure layer.

## 12. Hands-on exercises modifying the parameter set

### 12.1. Add billing/dev

Prepare path `apps/billing/dev` with a separate ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings
  namespace: list-lab-dev
data:
  application: billing
  release: v1
```

Add the billing/dev element from section 7 to the List source. Preview is expected to show three names: the two existing catalog apps and the new `list-billing-dev`.

After the ApplicationSet source is updated, verify that the new app is managed by the ApplicationSet. Intentionally sync billing and then inspect the new ConfigMap; do not let it take over the `catalog-settings` identity.

### 12.2. Modify the revision of one element

Create a new workload commit, record the real SHA, and then change the revision of only catalog/dev to that SHA. Preview must keep the app name and destination unchanged, changing only the source revision as intended.

Verify that the stage app does not automatically adopt the same revision just because it sits next to it in the List. If the template still sets a fixed `targetRevision`, editing the element will have no effect on that field; that is a mapping bug to catch.

### 12.3. Test missing key and duplicate name errors via preview

Create an unapplied test copy removing `sourcePath` from one element; observe the error from `missingkey=error`. Create a test copy with two entries sharing the same application/environment; verify that the two entries are not accepted as two apps with distinct identities.

Do not use source repo errors or missing API permissions as a substitute for duplicate/render check results. Record which layer each test hits and the actual result from that layer.

### 12.4. Observe reordering

Swap the order of elements in a preview copy while keeping the data unchanged. Compare the rendered name set and specs, not just the output display order.

This result demonstrates that a parameter set is different from a deployment command sequence. There is no need to re-run workload sync just to prove YAML order changed.

## 13. Removing an element is a lifecycle change to understand first

When an element is deleted, the corresponding Application may no longer remain in the desired set generated by ApplicationSet. Whether the controller deletes/updates the Application depends on the active policy.

Whether workloads are preserved when an Application/ApplicationSet is deleted also involves `ownerReferences`, finalizers, and the actual deletion method. Manual sync or `prune: false` on an Application does not by itself guarantee every resource is kept across those deletion paths. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Do not delete an element to pause sync

If the goal is to stop syncing, use a sync control mechanism appropriate to the management source and version. Removing from the list changes membership of the Application set, not an equivalent pause button.

If generated apps have auto-sync in another design, temporarily editing a child Application also requires accounting for ApplicationSet overwriting it from the template.

### Retire the lab with a plan

Before removing billing or catalog, record the Applications/resources belonging to the lab, data to keep, and expected deletion behavior. Clean up within the exact scope and confirm the source does not recreate them.

Do not select the entire control plane namespace or every Application via wildcard just because the lab uses some shared labels. Lifecycle practice should maintain identities as clearly as at creation.

### Permission to edit List is permission with deployment impact

Adding/changing an element can create a new app or change deployment target/source, depending on the template. Permission to edit the ApplicationSet and its source belongs to the corresponding governance owner; do not treat List as a low-privilege form simply because its syntax is simple.

The documentation emphasizes controlling both the ApplicationSet and the sources that can affect the generator. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 14. Layered troubleshooting and expected outcomes

| Observation | What to check |
|---|---|
| No Applications generated | Controller, ApplicationSet conditions, generator and template structure |
| Non-existent key error | Key name, Go template leading dot, each element and required fields |
| Fewer apps than elements | Selector, render errors, duplicate names, and actual input set |
| Key present but app unchanged | Does the template use the key in the right field or hardcode a value? |
| Correct app name but deployed to wrong target | Final destination and actual namespace in manifest |
| List contains server but cluster missing | Cluster registry/credentials; List does not register clusters |
| Boolean behaves as true despite writing false | Is it a true boolean or a non-empty string? |
| Child Application edits get overwritten | List/template source still generates the old field |
| Adding an app causes resource conflict | Rendered resource identity, source path, and namespace |
| Removing element causes deletion impact | ApplicationSet policy and ownership/finalizer lifecycle |

When debugging, pick one specific element and trace key set → template → final Application → workload manifest → live state. Do not change keys, project permissions, and sync options all at once by trial and error.

You complete this topic when you can predict the Application set from a List, explain which fields are fixed vs. variable, and demonstrate that changing one element impacts only its intended scope. The List generator delivers its value when each parameter set is easy to read, consistent in types, stable in identity, and verified across the entire resulting set.