# Structure of generators, template, and templatePatch

ApplicationSet describes how to create a set of Applications instead of requiring each Application to be written individually. To read or edit an ApplicationSet manifest accurately, you must distinguish where data is generated, where the shared Application is defined, and where conditional structure is added.

The three main parts are **generators**, **template**, and **templatePatch**. They work together to create Application CRs; only then does Argo CD use these Applications to render Helm/Kustomize and reconcile resources against the cluster.

This lesson belongs to the **ApplicationSet** chapter of the **DEVOPS_ARGO_CD** module, focusing on manifest structure, data types, rendering order, and how to inspect results before rolling out a change across many applications.

## 1. Processing Model: Data → Application → Workload

You can picture two layers of configuration generation:

```mermaid
flowchart LR
    A[List, Git, Cluster, or other source] --> B[Generator creates parameter sets]
    B --> C[Effective template]
    C --> D[Render strings in template]
    D --> E[Render and apply templatePatch]
    E --> F[Application CR]
    F --> G[Argo CD renders Helm/Kustomize]
    G --> H[Reconcile workload with Kubernetes]
```

In the first layer, an example parameter set is:

```yaml
environment: dev
namespace: appset-lab-dev
revision: main
```

The template uses these to produce the Application name, source path, or destination namespace.

In the next layer, the materialized Application points Argo CD to the repository/chart/path and deployment target. Helm/Kustomize does not read `spec.generators` directly to know how many Applications to generate.

### Role of Each Part

| Part | Key question | Output |
|---|---|---|
| spec.generators | Which datasets should be used to create apps? | One or more parameter sets |
| spec.template | Which fields does a standard Application need? | Template for Application metadata and spec |
| Generator's template | Which fields does this generator branch need to override? | Effective template for that branch |
| spec.templatePatch | Which structure needs to be added/changed by parameter? | Patch applied to the rendered Application |

The ApplicationSet controller manages Applications. The application controller manages reconciling each Application's workloads. A successful render result does not prove the workload has deployed successfully.

## 2. Basic Manifest Skeleton

Minimal example using the List generator:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: environment-configs
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
            revision: main
          - environment: stage
            namespace: appset-lab-stage
            revision: main
  template:
    metadata:
      name: 'environment-config-{{.environment}}'
      labels:
        environment: '{{.environment}}'
    spec:
      project: appset-structure-lab
      source:
        repoURL: https://git.example.com/training/appset-labs.git
        targetRevision: '{{.revision}}'
        path: 'configs/{{.environment}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Replace the URL with an actual repository; prepare the appropriate project and namespaces before use. The example does not enable automated sync yet.

The two elements produce two expected Applications:

| Name | Source path | Workload namespace |
|---|---|---|
| environment-config-dev | configs/dev | appset-lab-dev |
| environment-config-stage | configs/stage | appset-lab-stage |

It does not create a single Application containing both destinations. Each parameter set is used to generate one concrete Application.

### Reading Metadata Levels Correctly

The outermost `metadata.name` is the ApplicationSet name. `spec.template.metadata.name` is the name pattern for child Applications.

A label in the ApplicationSet's metadata does not automatically mean every child Application will receive the same label; put metadata meant to be generated inside the template. Similarly, `template.spec` holds the Application's configuration, not another spec for the ApplicationSet.

In this lesson's standard model, the ApplicationSet and generated Applications reside in `argocd`; the destination namespace is the workload namespace. These are two different namespace roles.

## 3. generators Is a List of Parameter Sources

`spec.generators` is a list. Each element describes a generator type according to the supported schema, for example:

```yaml
spec:
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
```

List is suitable when you want to see the data clearly in a small manifest. The Git generator pulls data from directories or files. The Cluster generator uses information from registered clusters. Other types serve corresponding discovery sources. [ApplicationSet Generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

### Multiple Sibling Generators Do Not Automatically Create a Cartesian Product

For example, if there are two sibling List generators, one producing two sets and one producing three sets: do not read this as six combinations. Sibling branches produce separate groups of results and contribute them to the Application set.

If two dimensions of data need to be combined, use the appropriate combining generator type. Matrix creates combinations of parameter sets from two child generators; Merge combines/overrides data by its merge keys. They have their own rules and limitations and do not replace each other just by renaming keys. [Matrix Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/), [Merge Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

### Parameter Names Are Not Built-In Fields Across All Generators

In the List above, `environment` and `namespace` exist because they were declared in the elements. They do not appear automatically from the namespace where Argo CD is installed.

The Git directory generator has its own path parameters; when Go template is enabled, forms like `.path.path` and `.path.basename` are commonly used. The Cluster generator has a different parameter set. Read the output schema of the generator you are using instead of copying an expression from another type.

Keep input names, data types, and usage sites as a small contract for easy review.

## 4. template Is the Shared Application Structure

The template contains the fields to be generated on the Application:

```yaml
template:
  metadata:
    name: 'catalog-{{.environment}}'
    labels:
      owner-team: platform-lab
  spec:
    project: appset-structure-lab
    source:
      repoURL: https://git.example.com/training/appset-labs.git
      targetRevision: '{{.revision}}'
      path: 'configs/{{.environment}}'
    destination:
      server: https://kubernetes.default.svc
      namespace: '{{.namespace}}'
```

Fixed values like project or repository help apps share a standard. Template expressions make selected places vary by parameter set.

Do not wrap an extra `kind: Application` or redundant `spec` inside `template.spec`. The template already represents the metadata/spec portion to be created for the Application.

### Separating Stable Fields and Varying Fields

Design example:

```text
Stable: project, repository, cluster server, owner-team
Varying: environment, provisioned namespace, revision, values files
```

This is a design choice for a group of apps, not a hard limit for every ApplicationSet. If project/repo/destination are allowed to vary, parameter sources must be governed with corresponding permissions.

Do not use templates as a way to bypass AppProject or RBAC. The final Application must still comply with the installation's policies and permissions.

### Valid Names Must Still Be Unique

You can normalize names with helper functions like `normalize`, but normalization does not guarantee uniqueness. Two different inputs can become the same name after character replacement or truncation.

Compute the expected names across the entire input set and check for duplicates. Changing the naming formula can also cause the controller to see a different set of Application identities than before.

## 5. Go Template and Data Types

This lesson explicitly uses:

```yaml
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
```

With Go template, parameter references have a leading dot:

```yaml
name: 'catalog-{{.environment}}'
```

Do not mix with legacy fasttemplate expressions like `{{environment}}` and expect both engines to interpret them the same way.

Go template in `template` is processed per string field; it is not a single template pass over the entire YAML. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### A String Output Does Not Turn into a Boolean Field

Incorrect example for creating a boolean:

```yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: '{{.autoSync}}'
```

`enabled` is a boolean field in the Application schema. Putting a string expression there is not a supported boolean templating mechanism. Removing quotes also does not solve having an unrendered expression in a boolean-typed field in YAML.

You can put a fixed boolean directly in the template. When a data-driven variable boolean is needed, use `templatePatch` properly.

### Do Not Open a range in One Field and Close It in Another

Strings are rendered independently. The following structure cannot generate a dynamic number of elements:

```yaml
parameters:
  - name: '{{range .parameters}}'
  - name: '{{.name}}'
  - name: '{{end}}'
```

If an entire list needs to be generated, render that structure inside a patch block or normalize the data appropriately.

### Missing Keys Must Be Handled Intentionally

`missingkey=error` helps detect missing required fields. For optional fields, use a lookup with fallback rather than accessing a non-existent key first and piping into `default`.

Example of reading an optional suffix:

```yaml
name: 'catalog-{{.environment}}{{dig "suffix" "" .}}'
```

Do not use fallbacks to hide a missing project, destination, or critical required field. Decide upfront which fields are optional and what their default values are.

## 6. Generator Templates Override the Shared Part

Some generators support local templates. With List, it sits in `list.template`, at the same level as `list.elements`:

```yaml
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
            revision: main
        template:
          metadata: {}
          spec:
            source:
              path: 'configs/special/{{.environment}}'
  template:
    metadata:
      name: 'environment-config-{{.environment}}'
    spec:
      project: appset-structure-lab
      source:
        repoURL: https://git.example.com/training/appset-labs.git
        targetRevision: '{{.revision}}'
        path: 'configs/default/{{.environment}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

This is an illustrative spec snippet to place into an appropriate ApplicationSet. For the dev set, the effective source path is `configs/special/dev`; repo, revision, project, and destination are taken from the shared configuration as shown in the example.

The generator's template takes precedence for fields with corresponding values; fields present on only one side are still used. This placement and relationship are described in the [ApplicationSet Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

### Template Override Does Not Mean Every Patch Behavior Is Identical

Do not use generator templates while assuming empty strings, null, or lists will delete or merge fields under the exact same rules as `templatePatch`. It is a distinct template selection/merging mechanism.

If you want an explicit variant, set specific fields with specific values and inspect the final Application. Avoid multiple layers of overrides editing the same field when it can be expressed more simply.

### Child Generators Have Their Own Limitations

Matrix does not process template overrides on child generators the same way as local templates on top-level sibling generators. Do not put `list.template` deep inside Matrix and assume it will take effect.

When using combined generators, check the limitations of that type and your actual version. Organize the structure around the number of apps and needed variants, not relying on YAML order as deployment order.

## 7. templatePatch Adds Structure After Rendering

`spec.templatePatch` is a string containing a JSON or YAML patch. With YAML, it is usually written as a block scalar `|`:

```yaml
spec:
  goTemplate: true
  templatePatch: |
    metadata:
      annotations:
        example.com/generated-by: application-set
```

The patch is rendered with the parameter set and then applied to the Application rendered from the effective template. The documentation requires enabling `goTemplate: true` for this feature. [Templates — Template Patch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

Because the entire patch is a string block before being parsed into structure, you can use `if`, `range`, and produce valid booleans/objects/lists in the result.

### The | Marker Belongs to the Outer Manifest; the Inner Structure Belongs to the Patch

Two indentation layers must be distinguished:

```yaml
templatePatch: |
  spec:
    syncPolicy:
      automated:
        enabled: true
```

`spec` inside the block is the spec of the Application being patched. `templatePatch` sits at the same level as `template` and `generators` in the ApplicationSet spec, not inside `template.spec`.

### Valid YAML Can Still Render a Schema-Invalid Patch

For example, a patch producing `enabled: "true"` is parseable YAML but has string type. Application expects a boolean. Similarly, `valueFiles` expects a list of strings, not a comma-separated string.

Verify the data types of the Application after patching, not just that the ApplicationSet file parses.

## 8. Complete Example: List Values and Conditional Automated Sync

The next example creates two Applications using a Helm chart in Git. Dev has automated sync, while stage stays manual based on the base values.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: template-structure-demo
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: appset-lab-dev
            autoSync: true
            prune: false
            valueFiles:
              - values.common.yaml
              - values.dev.yaml
          - environment: stage
            namespace: appset-lab-stage
            autoSync: false
            prune: false
            valueFiles:
              - values.common.yaml
              - values.stage.yaml
  template:
    metadata:
      name: 'template-demo-{{.environment}}'
      labels:
        environment: '{{.environment}}'
        lesson: appset-structure
    spec:
      project: appset-structure-lab
      source:
        repoURL: https://git.example.com/training/appset-labs.git
        targetRevision: main
        path: charts/config-demo
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
      syncPolicy:
        automated:
          enabled: false
          prune: false
          selfHeal: false
  templatePatch: |
    spec:
      source:
        helm:
          valueFiles: {{ .valueFiles | toJson }}
    {{ if .autoSync }}
      syncPolicy:
        automated:
          enabled: true
          prune: {{ .prune }}
          selfHeal: true
    {{ end }}
```

Replace repoURL and prepare the chart/project/namespaces according to the lab below. Your installation must have a controller and CRD supporting the example's fields.

### Why Are Boolean and List Types Preserved in List?

The example uses Go template with elements having real booleans and real lists. The current List handling code preserves element data for the Go template branch; the legacy fasttemplate branch handles strings differently. [List generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/list.go).

Do not infer from this example that every version or every generator source returns the same types. Check actual datasets when moving from List to Git, Cluster, or another source.

### Boolean Data Differs from a String Containing false

The condition:

```gotemplate
{{ if .autoSync }}
```

works on real booleans in the example. If the input is the string `"false"`, that is a non-empty string and can be evaluated as truthy in the condition.

For an all-string input contract, use an explicit comparison:

```gotemplate
{{ if eq .autoSync "true" }}
```

Choose one type contract and validate it; do not mix `false`, `"false"`, and missing fields as if they were synonymous.

## 9. Tracing the Dev and Stage Results

For dev, the rendered patch is equivalent to:

```yaml
spec:
  source:
    helm:
      valueFiles:
        - values.common.yaml
        - values.dev.yaml
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

For stage, the `if` branch does not emit `syncPolicy`. The `automated.enabled: false` value in the base template remains; `valueFiles` is still patched.

| Field in final Application | Dev | Stage |
|---|---|---|
| metadata.name | template-demo-dev | template-demo-stage |
| spec.project | appset-structure-lab | appset-structure-lab |
| spec.source.path | charts/config-demo | charts/config-demo |
| helm.valueFiles | common, dev | common, stage |
| destination.namespace | appset-lab-dev | appset-lab-stage |
| automated.enabled | true | false |
| automated.prune | false | false |
| automated.selfHeal | true | false |

Keeping the base value `enabled: false` gives the stage branch clear meaning when parameters change. If the base template already had auto-sync enabled, a patch without `syncPolicy` would not automatically disable it.

### Processing Order Determines the Final Field

The order to trace is:

```text
Shared template + generator's template
→ render template with a parameter set
→ render templatePatch with that parameter set
→ apply patch
→ final Application
```

This render-then-patch order is shown in [ApplicationSet template processing](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/controllers/template/template.go).

This is why you cannot fix a base template missing a required key by merely adding that field in the patch later: the error can already occur at the render step before the patch is applied.

## 10. A Patch Is a Structure with Merge Rules, Not Text Concatenation

Current handling code converts YAML to JSON and applies a strategic merge patch onto the Application. Afterward, it preserves the project from the pre-patch Application. [Template patch implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/controllers/template/patch.go).

Do not treat `templatePatch` as a list of JSON Patch operations with `op`, `path`, and `value`. A patch object must match the Application structure being modified.

### Lists Do Not Automatically Append to Base Lists

For list fields like `helm.valueFiles`, build the full final list you want to use. Do not assume patching in one values file will preserve and append to all elements from the base template.

For example, if you want to use common then dev, the patch outputs both, as in the full example. The order of values files also matters when Helm processes value sources.

### Avoid Emitting Empty Parent Fields from Conditional Branches

An error-prone pattern:

```yaml
templatePatch: |
  spec:
  {{ if .autoSync }}
    syncPolicy:
      automated:
        enabled: true
  {{ end }}
```

When the condition is false, the result leaves `spec:` with no content. Documentation warns that such a patch can delete existing fields. Do not treat an empty parent field as a safe way to say "change nothing".

In the full example, `spec.source.helm.valueFiles` is always emitted so it never leaves an empty spec. For a fully conditional patch, ensure each branch produces a valid patch object—such as emitting `{}` for the no-op branch—and preview both branches on your target installation.

### spec.project Cannot Be Changed via templatePatch

Put the desired project in the template, including an appropriate local generator template. Do not rely on a patch to switch projects.

This does not replace governing permissions for editing templates and parameter sources. If project is templated from inputs that a team edits directly, permission boundaries must be evaluated at that source itself.

## 11. Strings in Patches Must Be Escaped and Validated

A value inserted directly into a YAML patch may contain quotes, colons, or newlines. When that happens, the content is no longer just a single value as the author intended.

Example annotation data:

```yaml
templatePatch: |
  metadata:
    annotations:
      example.com/description: {{ .description | toJson }}
```

`toJson` produces a properly escaped string representation instead of inserting raw strings into the YAML structure. In the `valueFiles` example, `toJson` produces a JSON array, which is also valid YAML structure.

### Escaping Does Not Replace Input Policy

A properly quoted path can still point to an unintended source. A YAML-valid destination may still not be granted to the team. Properly serialized data still needs checks for content, type, scope, and ownership.

Allow only fields that genuinely need to vary to come through input sources. Keep project, credentials, or critical destinations fixed when there is no need for self-service on those fields.

### Do Not Re-Evaluate Data as Arbitrary Templates

A user-supplied string should be treated as data. Do not add mechanisms to re-evaluate that string as a template unless there is a clear requirement, ownership, and control.

When `templatePatch` takes input that is not fully trusted, review every field the final patch can alter. Do not only review the fields displayed in the input form.

## 12. Two Engines When ApplicationSet Is Packaged with Helm

Both ApplicationSet and Helm use `{{ ... }}` delimiters. If an ApplicationSet manifest sits inside a Helm chart's `templates` directory, Helm renders the outer layer first.

Expressions meant for ApplicationSet can be consumed by Helm or cause unknown-function errors. For example, a generator's `.environment` is not Helm data at packaging time.

You can preserve expressions for the ApplicationSet layer using a Helm string literal:

```yaml
metadata:
  name: 'template-demo-{{`{{ .environment }}`}}'
```

After Helm renders, the expected output retains:

```yaml
metadata:
  name: 'template-demo-{{ .environment }}'
```

Documentation explains how to preserve expressions when [deploying ApplicationSet resources as part of a Helm chart](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#deploying-applicationset-resources-as-part-of-a-helm-chart).

### Inspect Each Layer's Output Separately

At the Helm packaging layer: the ApplicationSet YAML must still contain the intended generator/templatePatch expressions. At the ApplicationSet layer: the final Applications must contain concrete values. At the workload layer: the application's chart/overlay must render the right resources.

Do not escape every brace indiscriminately. Identify which engine each expression belongs to and at which step it should be evaluated.

## 13. Lab: Observing Generated Structure Before and After Patch

Use a dedicated practice instance with the ApplicationSet controller, matching CLI/CRDs, and permissions granted for the lab. Pre-create namespaces `appset-lab-dev` and `appset-lab-stage`; do not use real serving workloads.

### 13.1. Prepare a Narrow Project

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: appset-structure-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/appset-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: appset-lab-dev
    - server: https://kubernetes.default.svc
      namespace: appset-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace `repoURL` along with the ApplicationSet. This project is sufficient for the lab's ConfigMap chart, not for arbitrary charts.

### 13.2. Prepare the Helm Chart in Git

Repository structure:

```text
charts/config-demo/
  Chart.yaml
  values.yaml
  values.common.yaml
  values.dev.yaml
  values.stage.yaml
  templates/
    configmap.yaml
```

`Chart.yaml`:

```yaml
apiVersion: v2
name: config-demo
version: 0.1.0
type: application
```

`values.yaml`:

```yaml
release: base
owner: platform-lab
```

`values.common.yaml`:

```yaml
owner: appset-training
```

`values.dev.yaml`:

```yaml
release: dev-v1
```

`values.stage.yaml`:

```yaml
release: stage-v1
```

`templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-settings
data:
  release: {{ .Values.release | quote }}
  owner: {{ .Values.owner | quote }}
```

The workload manifest does not hardcode a namespace; the Application destination provides the namespace for namespaced resources in the example. Commit and push the chart before creating the ApplicationSet.

This is the workload's Helm template. Do not escape this chart's expressions like the ApplicationSet expressions preserved through a packaging Helm chart in the previous section.

### 13.3. Preview the ApplicationSet

Save the complete example from section 8 into an appropriate lab file. With a supported CLI/server, run:

```bash
argocd appset generate template-structure-demo.yaml -o yaml
```

This command generates the rendered Application output; check connection settings, permissions, and tool versions. Do not assume this is an offline renderer independent of your installation's services or credentials. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Verify:

```text
Application count: 2
Names: template-demo-dev, template-demo-stage
Project: appset-structure-lab
Source: same repo and chart path
Destination: each app has its right namespace
valueFiles: right list and order
Dev enabled: boolean true
Stage enabled: boolean false
Prune: boolean false in both
```

Preview does not by itself prove the workload repository is readable across all components, that AppProject allows syncing, or that the chart renders/applies successfully. Continue checking at those corresponding layers.

### 13.4. Apply in the Lab and Read Live Applications

Create/sync the ApplicationSet through the lab management path. Because dev has auto-sync enabled in the example, it may deploy once the Application is created and conditions are met.

Read the objects using an authorized identity:

```bash
kubectl get applicationset template-structure-demo -n argocd -o yaml
kubectl get application template-demo-dev -n argocd -o yaml
kubectl get application template-demo-stage -n argocd -o yaml
```

Compare fields against the table in section 9. Check conditions and `ownerReferences` to see which source manages the Application.

Observe dev:

```bash
argocd app get template-demo-dev --refresh
argocd app wait template-demo-dev --sync --health --timeout 180
```

Stage stays manual. After reviewing the source and diff in the lab, an authorized user can run:

```bash
argocd app sync template-demo-stage
argocd app wait template-demo-stage --sync --health --timeout 180
```

Read the ConfigMap in each namespace and verify the corresponding `release`. Application count, Application configuration, and workload output are three separate kinds of evidence.

### 13.5. Try Scoped Changes

Change dev's `autoSync` value to boolean `false` in the ApplicationSet source, preview, and apply. Verify `automated.enabled` on the Application returns to `false` thanks to the base value, rather than only noticing the omitted patch branch.

Try omitting a required key on an unapplied lab copy to see the render error. Try a different `valueFiles` list in preview only to see how the patch builds the final list.

Do not delete an element currently managing a workload just to test syntax; changing the identity set also involves lifecycle effects.

## 14. Distinguishing Errors by Processing Layer

| Symptom | Where to check first |
|---|---|
| ApplicationSet YAML rejected by API | Indentation, schema fields, CRD/version, and data types outside patch |
| No parameter sets produced | Generator input, selectors, credentials, and discovery source |
| Missing key error | Parameter name/type, Go template leading dot, and required field contract |
| Boolean template reports type error | Is a string placed directly into a boolean field in template? |
| False branch still triggers | Is autoSync a non-empty string instead of boolean false? |
| Patch parse error | Does the rendered patch have valid YAML/JSON, indentation, and quotes? |
| Source/destination lost after patch | Is there an empty/null parent field or unintended broad patch? |
| Old values file missing from app | Does the final list in patch contain all desired elements? |
| Path differs from shared template | Does the generator have a template override or source patch? |
| Changing project in patch has no effect | Project must be defined in the template |
| Application exists but sync fails | AppProject, destination permissions, repo/chart/values, and actual workload |
| Editing Application gets overwritten | ApplicationSet keeps regenerating the field from template/patch source |

### Do Not Treat API Validation as Running Every Render Step

Kubernetes may accept a schema-valid ApplicationSet, while the controller only discovers parameter or template errors during processing. Preview helps check generated output; conditions/logs pinpoint errors occurring on the installation.

When reading logs, extract only what is needed and avoid putting credentials or full sensitive data into reports. Generator data can contain internal information.

### Debug with One Specific Parameter Set

Pick the failing app, write down its parameter set, and trace effective template → rendered strings → patch → final Application. Do not change generators, patches, and values files all at once and then infer from a single new sync result.

Comparing a failing app with a working app is only useful when you identify which fields and data types differ.

## 15. A Template Change Is a Change Across a Set of Applications

Before updating a shared source, inspect whether the Application name set and final fields change. A new name formula can create different identities; a shorter generator list can cause apps to leave the desired set.

ApplicationSet's `spec.syncPolicy` controls creating/updating/deleting Applications according to controller policy. `spec.template.spec.syncPolicy` is the Application's policy toward workloads. Two identically named levels do not have the same job.

Similarly, `prune: false` inside an Application is not by itself a policy to retain resources when the Application/ApplicationSet is deleted. Lifecycle planning must account for controller policy, ownership relationships, finalizers, and data to retain. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Permission to Edit Parameter Sources Also Has Deployment Impact

If parameters control destination, source, or auto-sync, someone editing the source can alter the behavior of many apps. Keep ownership and scope checks aligned with the fields permitted to vary.

With dynamic generators, review both the expected app count and the resource identities each app renders. Different Application names do not prevent two sources from targeting the same live resource.

### Anchor Recovery at the Right Source

When a new template causes an issue, fix or revert the corresponding ApplicationSet source rather than batch-patching child Applications. Re-verify the identity set and live state before letting reconciliation proceed as intended.

Restoring an old template does not automatically undo all side effects of already-deployed workloads. If data migrations ran or resources were deleted, a separate recovery plan is required.

## 16. Expected Outcomes

You should be able to read which generator each parameter set comes from, how the effective template is selected, and which fields `templatePatch` modifies after rendering. You must also distinguish string types from booleans/lists/objects and inspect the final Application before evaluating the workload.

An operable ApplicationSet has clearly typed inputs, unique names, an understandable shared template, and a small patch with all branches observed. When these parts are clear, scaling the number of applications preserves reviewability, permission boundaries, and incident response in GitOps.
