# Key-Matched Overrides with the Merge Generator

The Merge generator fits when you already have a base set of Applications and only a subset of applications need parameters different from the defaults. Instead of duplicating the entire configuration, you keep the base parameter set and layer overrides matched by explicit keys.

The decisive point is that **the first generator defines the base set**, while subsequent generators only override sets matching `mergeKeys`. An unmatched override does not create a new application; a key that fails to distinguish datasets uniquely can break generation or produce unintended output.

This lesson belongs to the **Generators** chapter of the **DEVOPS_ARGO_CD** module, focusing on matching keys, precedence order, data uniqueness constraints, and verifying Merge results in a GitOps workflow.

## 1. Merge operates on parameter sets

The process can be described as:

```text
Base set B
→ match override layer 1 by mergeKeys
→ match override layer 2 by same mergeKeys
→ final parameter set
→ ApplicationSet template
→ Application
```

Merge processes data before Applications are rendered. It does not directly patch live Deployments and is not itself a Helm values or Kustomize overlay mechanism.

```mermaid
flowchart LR
    B[Generator 1: base set] --> M[Match by mergeKeys]
    O[Generator 2: group override] --> M
    X[Generator 3: specific exception] --> M
    M --> P[Final parameter set]
    P --> T[Template]
    T --> A[Application]
```

### Three core rules

1. The first generator decides which parameter sets belong to the base set.
2. Subsequent override sets apply only when matching key values match a base set.
3. When multiple layers write the same field, the later layer takes precedence over earlier layers.

This behavior is documented in [Merge Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

### Base sets without overrides are still kept

If base contains dev and stage while only dev has an override, stage still uses the base values. Merge does not require every base set to have a matching row in every subsequent layer.

If an override contains an extra `billing/dev` entry not present in base, it does not add `billing` to the output. To add an application, change the base set or choose an appropriate generator structure.

## 2. Choosing mergeKeys to identify one exact set

Suppose each Application is identified by application and environment:

```yaml
mergeKeys:
  - application
  - environment
```

An override row must match **both** values. This is a composite key, not two alternatives.

Example:

| application | environment | Matches catalog/dev? |
|---|---|---|
| catalog | dev | Yes |
| catalog | stage | No |
| billing | dev | No |

### Keys must uniquely distinguish data inside each generator

If base contains `catalog/dev` and `billing/dev`, using only `environment` causes both base sets to share the key `dev`. Merge requires each parameter set within a generator to be unique under the chosen keys; it does not treat this as a way to broadcast one override across all dev apps.

To override multiple apps, the override source must emit rows matching sufficiently specific keys, or the data structure must be redesigned.

### Some key choices

| Parameter set unit | Suitable keys |
|---|---|
| One app per environment | `application` + `environment` |
| One app per cluster | `application` + managed cluster identity |
| One app per cluster/namespace | `application` + `server` + `namespace` when those values are the established identity |
| A registration with a stable ID | `registrationId` if IDs are assigned and unique |

These are design choices, not fields automatically created by Merge. Keys must actually exist in the data of the generators being matched.

### Key values must be consistent in type and representation

Use explicit strings for IDs/keys in the contract. Avoid one layer writing a number while another writes a similar string; avoid varying spellings of URLs, names, or environments expecting matching to normalize them automatically.

Do not add fallbacks for missing keys that collapse multiple unidentified sets onto one default value.

## 3. Example base data and two override layers

Base set:

```yaml
- application: catalog
  environment: dev
  namespace: merge-lab-dev
  featureMode: "off"
  banner: "base"
- application: catalog
  environment: stage
  namespace: merge-lab-stage
  featureMode: "off"
  banner: "base"
```

Environment override layer:

```yaml
- application: catalog
  environment: dev
  featureMode: "on"
  banner: "team-default"
- application: catalog
  environment: stage
  featureMode: "off"
  banner: "stage-ready"
```

Final exception layer changing only dev:

```yaml
- application: catalog
  environment: dev
  banner: "dev-exception"
```

Keys across all three layers are `application` + `environment`. `namespace` only needs to be in base since the example does not allow overrides to alter deployment destination.

### Tracing layer by layer

| Set | After base | After environment layer | After exception |
|---|---|---|---|
| `catalog/dev` featureMode | off | on | on |
| `catalog/dev` banner | base | team-default | dev-exception |
| `catalog/stage` featureMode | off | off | off |
| `catalog/stage` banner | base | stage-ready | stage-ready |

A field omitted from an override is not automatically deleted from the base set. The exception layer omits `featureMode`, so dev continues receiving `on` from the environment layer.

### Output count remains two sets

Both base sets are kept, and overrides only modify their matching data. Do not sum the elements of all three generators expecting five Applications.

Do not treat output row order as rollout order. Match by keys and app name; display order of the resulting set is not a deployment orchestration contract.

## 4. Complete ApplicationSet with three child List generators

The example uses List to make each layer clearly visible without needing cluster discovery or a separate data repository:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: merge-parameters-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - merge:
        mergeKeys:
          - application
          - environment
        generators:
          - list:
              elements:
                - application: catalog
                  environment: dev
                  namespace: merge-lab-dev
                  featureMode: "off"
                  banner: "base"
                - application: catalog
                  environment: stage
                  namespace: merge-lab-stage
                  featureMode: "off"
                  banner: "base"
          - list:
              elements:
                - application: catalog
                  environment: dev
                  featureMode: "on"
                  banner: "team-default"
                - application: catalog
                  environment: stage
                  featureMode: "off"
                  banner: "stage-ready"
          - list:
              elements:
                - application: catalog
                  environment: dev
                  banner: "dev-exception"
  template:
    metadata:
      name: 'merge-{{.application}}-{{.environment}}'
      labels:
        lesson: merge-generator
        environment: '{{.environment}}'
    spec:
      project: merge-generator-lab
      source:
        repoURL: https://git.example.com/training/merge-generator-labs.git
        targetRevision: main
        path: charts/config-demo
        helm:
          parameters:
            - name: featureMode
              value: '{{.featureMode}}'
              forceString: true
            - name: banner
              value: '{{.banner}}'
              forceString: true
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
```

Replace the URL with a real repository, and prepare project/namespaces and chart per the lab below. The example does not enable automated sync so Application generation stays separate from workload sync.

### Data is merged before entering the template

The template only sees the final set for each key. It does not inherently know whether `banner` came from base, environment layer, or exception; operators must trace field origins through the layer structure.

Two expected Applications:

| Name | Workload namespace | featureMode | banner |
|---|---|---|---|
| merge-catalog-dev | merge-lab-dev | on | dev-exception |
| merge-catalog-stage | merge-lab-stage | off | stage-ready |

Project, repository, and cluster are kept fixed. Overrides in this example do not open the ability to choose arbitrary project/source/target.

### on/off values are intentionally strings

Quote them in YAML to avoid unintended type inference. Helm parameters also set `forceString` so the chart receives those values as strings.

Do not use empty strings, null, or mismatched booleans as an implicit field-deletion mechanism. When a contract needs other types, verify input types and merge outputs on your specific version.

## 5. Generator order is configuration precedence order

In the complete configuration:

```text
Generator 1: defaults
Generator 2: environment policy
Generator 3: specific exception
```

Swapping generators 2 and 3 puts environment data last, which overwrites dev's `banner` back to `team-default`. This order is part of the business configuration and must be reviewed.

### Distinguish layer order from element order

Layer order determines precedence. Within each generator, elements must be unique by `mergeKeys`; do not place two rows with the same key inside one List expecting the later row to override the earlier row.

To have two override levels for the same key, place them in two child generators in the agreed order, as shown.

### Do not build hard-to-trace exception chains

If one field can be written across too many layers, reviewers struggle to determine the final value and rationale. Name/document layer owners in the governance source and keep exceptions narrowly scoped.

You can specify that each layer may only modify a subset of fields—for instance, a feature layer must not change `namespace`. Merge does not enforce that business rule merely because a layer is named `override-feature`.

### Merging data does not replace deployment permissions

If overrides are allowed to change source/destination/project in another design, they can affect the Application's permission scope. Write access to override sources must match the fields writable there.

Do not treat having a matching key as an authorization mechanism for data editors.

## 6. Unmatched overrides and missing keys create subtle bugs

Suppose the exception layer contains:

```yaml
- application: catalog
  environment: staging
  banner: "special"
```

Base uses `environment: stage`, so this entry does not match `catalog/stage`. It neither updates `stage` nor creates a `staging` Application.

### A mismatch may not fail the overall generation

A typo in an override key can be ignored under Merge rules. Base apps still appear, leading operators to assume the exception took effect.

CI or data checks should flag override keys absent from the base set unless the design intentionally allows them. Preview must inspect final field values, not only app counts.

### missingkey=error does not validate mergeKeys

Go template's option checks lookups during template rendering. Merge matches keys at an earlier stage, so do not rely on this option to catch missing join keys.

Require every set to have complete `mergeKeys` in schema/data validation. Missing keys can cause non-matches, key collisions, or unintended results depending on the dataset and version.

### Do not delete base sets to fix unmatched overrides

Base determines membership. Fix the override's key to match an approved target, or update the contract through process if identity genuinely changed.

Do not drop an app from base just to silence a validation warning about a stale exception.

## 7. Duplicate keys within a single layer are a data error

For example, base has two `catalog/dev` rows differing only in `banner`:

```yaml
- application: catalog
  environment: dev
  banner: "a"
- application: catalog
  environment: dev
  banner: "b"
```

With the two chosen `mergeKeys`, they are not unique. There is no "pick first" or "pick last" rule to rescue this structure.

Merge code checks uniqueness within each generator's sets and errors when two sets share the same key. [Merge generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/merge.go).

### Matching across layers is how merging works

Having `catalog/dev` appear in base, environment layer, and exception layer is intentional. What must be avoided is two `catalog/dev` rows in the same layer.

| Case | Meaning |
|---|---|
| Same key in base and an override layer | Matched to apply override |
| Same key in two different override layers | Later layer wins per field |
| Two sets with same key in one generator | Uniqueness violation |
| Override key absent from base | Does not add a new set to output |

### Two apps in the same environment need granular keys

If base contains `catalog/dev` and `billing/dev`, `mergeKeys` with only `environment` is insufficient. Add `application` or use a managed stable `registrationId`.

Do not add an arbitrary field to `mergeKeys` just to clear an error without ensuring every source emits that value. Keys are matching identities, not a parsing trick.

## 8. Go template and nested key limits

When using `goTemplate: true`, documentation notes a limitation against matching on nested merge keys, such as:

```yaml
mergeKeys:
  - values.selector
```

if `selector` lives inside a `values` object in Go template data.

### Use dedicated flat keys for matching

An easy-to-follow structure:

```yaml
application: catalog
environment: dev
settings:
  featureMode: "on"
```

The matching keys are top-level `application`/`environment`. `settings` can hold other data used through supported mechanisms, without putting a nested path into `mergeKeys` expecting Merge to traverse it like Go template.

The lesson's example keeps config fields flat as well so learners do not have to debug object-merging issues while learning matching rules.

### Do not mix dot-containing flat keys with nested objects

A literal key `values.selector` and an object `values: {selector: ...}` are not the same structure. A data shape working under a legacy configuration does not prove the same expression will work once Go template is enabled.

Standardize the input contract or add top-level matching fields at the authoritative source. Do not disable Go template broadly just to mask an uninvestigated type/key mismatch.

### Child generator and nesting limits

Each item in the generator list should declare one generator type. Do not put `list` and `git` in the same item expecting the controller to combine your intent.

Merge does not process template overrides on child generators the way an author might infer from local templates on top-level sibling generators. Combined generators also have nesting depth limits and do not support arbitrary recursion. These restrictions are listed in [Merge Generator — Restrictions](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/#restrictions).

## 9. How Merge differs from other override mechanisms

| Mechanism | Target operated on | How impact is determined |
|---|---|---|
| Merge generator | Parameter sets | Match `mergeKeys` against base set and override |
| Matrix generator | Child parameter sets | Build combinations per Matrix rules |
| Generator template override | Application template | Precedence per supported template structure |
| `templatePatch` | Rendered Application | Structural patch after template |
| Helm values/parameters | Chart render inputs | Helm input precedence rules |
| Kustomize patches/overlays | Workload manifests | Manifest transformations per Kustomize |

Matrix serves combining data dimensions; Merge serves preserving a base set and adjusting matching sets. Do not use Merge when the real goal is generating all new app/cluster pairs. [Matrix Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/).

### Sharing the word "merge" does not mean identical rules

Do not infer from Merge generator that Helm values lists will append, YAML patches will delete fields, or live resources will apply in a specific order. They operate at different layers.

In the lab, Merge produces the final `featureMode`/`banner`; the template maps those two strings to Helm parameters; the chart renders the ConfigMap. These are three separate steps to check.

### Inspect the Application before blaming the chart

If `banner` in the Application's Helm parameters is already wrong, investigate Merge/template. If parameters are right yet the rendered ConfigMap is wrong, investigate the chart and other Helm inputs.

Do not alter a correct chart to compensate for broken precedence in the generator before identifying the cause.

## 10. Lab: ConfigMap chart and narrow scope

Use a dedicated hands-on Argo CD instance with compatible ApplicationSet controller and CRD/CLI. Prepare namespaces `merge-lab-dev`, `merge-lab-stage` beforehand and a real lab repository.

Project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: merge-generator-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/merge-generator-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: merge-lab-dev
    - server: https://kubernetes.default.svc
      namespace: merge-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace the URL consistently with the ApplicationSet. The project only permits the lab's ConfigMaps in provisioned namespaces; do not open up extra resource kinds just to let an arbitrary test pass. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 10.1. Create the chart in Git

Structure:

```text
charts/config-demo/
  Chart.yaml
  values.yaml
  templates/
    configmap.yaml
```

Chart.yaml:

```yaml
apiVersion: v2
name: config-demo
version: 0.1.0
type: application
```

values.yaml:

```yaml
featureMode: "off"
banner: "chart-default"
```

ConfigMap template:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-settings
data:
  featureMode: {{ .Values.featureMode | quote }}
  banner: {{ .Values.banner | quote }}
```

Commit/push the chart before creating apps. The chart does not hardcode a namespace; the Application supplies the target namespace for namespaced resources in the example.

Helm is used by Argo CD to render manifests per configured source and inputs. [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

### 10.2. Preview before applying

Save the complete manifest from section 4 to a lab file, e.g. `merge-parameters-lab.yaml`. With a supported version, connectivity, and permissions:

```bash
argocd appset generate merge-parameters-lab.yaml -o yaml
```

The command outputs rendered Applications; do not assume it is an offline renderer independent of API or credentials. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Inspect app count, names, destinations, and Helm parameters against the table in section 4. Verify results by identity, not only output ordering.

Preview does not substitute for repo-server rendering the chart, AppProject permitting it, or Kubernetes accepting the workload at sync.

## 11. Lab: comparing Applications and live state

Deliver the ApplicationSet to the cluster via the assigned lab governance source. Do not manually create the two child Applications as a substitute for verifying Merge.

Read the objects:

```bash
kubectl get applicationset merge-parameters-lab -n argocd -o yaml
kubectl get application merge-catalog-dev -n argocd -o yaml
kubectl get application merge-catalog-stage -n argocd -o yaml
```

Inspect conditions, final specs, and `ownerReferences`. Both apps must use the right project/repo/chart path, base namespaces, and overridden values.

### Intentionally sync the baseline

With a suitably scoped identity, inspect source/diff and then execute:

```bash
argocd app get merge-catalog-dev --refresh
argocd app sync merge-catalog-dev
argocd app wait merge-catalog-dev --sync --health --timeout 180
argocd app get merge-catalog-stage --refresh
argocd app sync merge-catalog-stage
argocd app wait merge-catalog-stage --sync --health --timeout 180
```

Read both ConfigMaps with appropriate Kubernetes permissions:

```bash
kubectl get configmap merge-catalog-dev-settings -n merge-lab-dev -o yaml
kubectl get configmap merge-catalog-stage-settings -n merge-lab-stage -o yaml
```

Expected values:

```text
Dev: featureMode=on, banner=dev-exception
Stage: featureMode=off, banner=stage-ready
```

The ConfigMap name relies on Helm release name defaulting to the Application name in this design. If your lab copy overrides `releaseName` or template naming, read the actual resource name rather than running the command blindly.

### Evidence must connect the layers

Record parameter set key, final values, Application spec, and corresponding live ConfigMap. `Operation Succeeded` does not by itself explain which field won precedence.

If `wait` times out, read the specific condition/message. Do not assume a timeout is a Merge key bug when chart rendering or target permissions could be the real cause.

## 12. Tests that clarify override behavior

### 12.1. Remove the final exception layer

In a preview copy, remove the third generator while keeping base and environment layer. Dev `banner` is expected to revert to `team-default`; stage stays unchanged.

Once the diff is understood, you can apply in the lab and intentionally sync dev to verify. App names and namespaces must not change just because one banner-writing layer was removed.

Merge requires at least two child generators. If only one dataset remains, use an appropriate single generator instead of keeping an under-populated Merge.

### 12.2. Add an override absent from base

In a test copy, add a `billing/dev` row in an override layer with its own banner, without adding `billing` to base. The result must not generate a `billing` Application.

This test proves membership is determined by base. In real workflows, leftover overrides should be detected so typos are not silently ignored.

### 12.3. Test duplicate keys within one layer

Create a preview copy with two `catalog/dev` rows inside the same override List. Expect an error about non-unique parameter sets under `mergeKeys`, rather than picking one banner automatically.

Do not push a broken configuration into a deployed baseline just to watch the controller fail. Save the test copy and the error at the right layer; credential errors or missing Generate permissions do not prove the uniqueness check ran.

### 12.4. Test swapping the order of the latter two layers

In a preview copy, place the environment layer after the exception layer. Dev `banner` is expected to change because the environment layer now writes the same field later.

Keep base first in this test so you do not accidentally alter membership. Compare the final fields and explain accurately which source won.

### 12.5. Test underspecified keys

Create a test dataset with `catalog/dev` and `billing/dev`, using `mergeKeys` with only `environment`. Expect a uniqueness violation in base.

Switch to `application` + `environment` and re-check to see that keys must match the data unit. Do not treat an error disappearing as sufficient if final namespaces/resources have not been checked.

## 13. Moving base/override sources to Git or cluster discovery

Once the List example is clear, one or more sources can be replaced with appropriate Git/Cluster generators. Base, key, and precedence rules remain essential.

Before switching, document each source's output contract:

```text
Which sets does the base source produce?
Are matching keys top-level and consistently typed?
Is each source unique by key?
Which overrides have no target in base?
Which sources are permitted to write which fields?
Which fields does the final template read and require?
```

### Dynamic base causes membership to change with discovery

If base selects clusters by selector, a cluster leaving the selection set causes its parameter set to leave the output. Remaining overrides cannot keep a member that vanished from base.

Conversely, adding an override does not register a cluster or create credentials. Discovery sources and target permissions must be governed separately.

### Keep top-level join keys when combining nested data

Git sources can return nested objects in Go template. Provide flat matching fields per contract rather than trying to use an unsupported nested path in `mergeKeys`.

Do not stop at verifying the file parses. Inspect actual parameter sets emitted by the source before merging to avoid key-shape and data-type surprises.

### Observability must identify field origins

With multiple sources, record the revisions/selectors/scopes used and rationale for exceptions. A final Application diff shows what changed, not why or which source held authority to write that field.

Limiting the number of layers and fields each layer can edit makes tracing easier for reviewers and on-call operators.

## 14. Removing overrides vs. removing base has different impacts

Removing an override row typically keeps the base set with values from lower layers. Removing a base row can cause the Application to leave the desired set.

| Change | Impact to watch |
|---|---|
| Remove dev banner exception | Dev reverts to environment layer banner |
| Remove stage environment override | Stage reverts to base parameters for those fields |
| Remove stage from base | Stage may leave the Application set |
| Change application key in base | May change Application membership and identity |
| Change namespace via a writable layer | Changes destination/resource identity; evaluate migration |

### Lifecycle also depends on controller policy

ApplicationSet has create/update/delete policies for Applications; workloads also involve `ownerReferences`, finalizers, and actual deletion paths. Manual sync or `prune: false` does not automatically guarantee preserving all resources when Applications/ApplicationSets are deleted. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Do not remove a base entry to pause synchronization. If syncing must stop, use a mechanism suited to the management source and version.

### Retire exceptions and labs through the authoritative source

Edit the List/Git/template source managing the apps rather than patching child Applications and expecting the state to stick. Inspect desired state after update and workloads after intentional sync.

Before cleaning up the lab, inventory the exact Applications/ConfigMaps/namespaces belonging to the lesson and the chosen preserve/delete behavior. Do not delete a broad group just because multiple labs use similarly prefixed names.

## 15. Troubleshooting by key relationships and precedence layers

| Observation | What to check |
|---|---|
| Override has no effect, app still exists | Complete `mergeKeys`, exact values/types, does override match base? |
| No new app from an override | Is the app present in the base set? |
| Non-unique parameter set error | Duplicate keys within a single generator, too few fields in key? |
| Banner differs from prediction | Generator order and every layer writing the same field |
| Changing `mergeKeys` breaks overrides | Key contract across all sources and missing data |
| Nested key fails to match with Go template | Move join keys to top level per contract |
| Child generator template field has no effect | Template override restrictions in Merge |
| Generate output right but ConfigMap wrong | Helm parameter mapping, chart/values, and sync status |
| App disappears when selector/base changes | New membership set and lifecycle policy |
| Preview reports API permission error instead of data error | Connectivity/permissions/version of Generate before blaming Merge |

An effective debugging method is picking one specific key, listing base and each override for that key, computing the final values, and comparing against the actual Application. Do not change keys, layer order, project, and chart all at once by trial and error.

## 16. Expected outcomes

You must be able to predict membership from base, determine which overrides match the full key, and explain which field wins by layer order. You must also catch missing/duplicate keys, nested key limits with Go template, and distinguish data merging from workload patching/rendering.

An operable Merge design has stable keys, unique data within each layer, clear source ownership, and few overlapping override layers. When output is verified from parameter sets through Applications to live resources, exception mechanisms can be used intentionally in GitOps.