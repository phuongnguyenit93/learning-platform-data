# Naming Applications Uniquely and Applying Governance Labels

An ApplicationSet can generate tens or thousands of Applications from a single template. At that scale, names must both distinguish objects and remain stable across normal changes. Labels enable querying by team, environment, or deployment domain without parsing name strings with scripts.

These two goals are distinct: **name identifies the object**, whereas **labels classify it for querying and operations**. A label does not turn two identically named Applications into two separate objects; a long name stuffed with every detail also does not replace a well-defined label schema.

This lesson establishes naming conventions, handles normalization/collisions, places metadata at the right level of an ApplicationSet, and inspects outputs before applying.

## 1. Within What Scope Must Names Be Unique?

An Application is a namespaced Kubernetes resource. Within the same management Kubernetes cluster, two Applications in the same namespace with the same name share the same API identity; having a different AppProject does not create a separate naming namespace.

| Scenario | Can two Applications be distinguished? |
|---|---|
| Same namespace `argocd`, same name `checkout`, different project | Cannot create two independent objects that way |
| Same namespace, different name | Yes |
| Different namespace, same name | Yes in Kubernetes identity; Argo CD must support/watch those namespaces |
| Different instances in two management clusters | Separate API domains; conventions still help in aggregated views |
| Different ApplicationSets, same output namespace/name | Still collides; each set is not its own naming namespace |

Kubernetes identifies objects by API group/resource, namespace, and name; UID distinguishes different lifetimes of an object. [Kubernetes: Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

With Applications in any namespace, CLI/UI use namespaced names and the object RBAC model changes accordingly. Do not look only at the short name in an aggregated report. [Argo CD: Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

### Application Name Differs from Workload Name

Application `checkout-prod-cluster-a` can deploy a Deployment named `checkout` in namespace `checkout-prod`. Do not force the Application name, namespace, and every workload to be the exact same string.

Conversely, two differently named Applications can still declare a ConfigMap with the same cluster/group/kind/namespace/name. A unique Application name does not guarantee workloads are not managed overlappingly. Check the target resource identities of manifests too.

## 2. Choosing Stable Identity Components

A convention typically has these axes:

```text
<convention-scope>-<app-key>-<environment-key>-<cluster-key>
```

Examples:

```text
names-checkout-dev-lab-a
names-checkout-prod-lab-a
names-catalog-dev-lab-a
```

| Component | Should represent | Should not vary by |
|---|---|---|
| Prefix/scope | Catalog or naming convention distinguishing from other sets | Current generator index |
| App key | Stable application code in catalog | Recently renamed team display name |
| Environment key | Logical environment such as dev/prod | New workload commit |
| Cluster key | Stably governed cluster/target domain code | Endpoint IP, URL, or marketing name that can change |

Do not put image tags, commit SHAs, current timestamps, or random numbers into the name of a long-lived Application. Those values belong in revisions or annotations if needed for observation. If the name changes on every commit, ApplicationSet may see the old output as no longer desired and the new output as needing creation; the delete/create lifecycle can impact workloads.

### Names Must Be Deterministic

The same identifying input set must produce the same name. Do not rely on element order in a List, Git directory order, or API return order to assign `app-1`, `app-2` unless order is a committed identifier.

For instance, inserting an element at the top of a list should not rename all remaining Applications. An explicit key in generator data satisfies this condition better than an index.

### String Concatenation Can Still Be Ambiguous

If every component is allowed to contain arbitrary hyphens, two different parameter sets can concatenate into the same string:

```text
(appKey=foo-bar, envKey=dev)
(appKey=foo, envKey=bar-dev)
```

Using a common separator does not by itself prove the naming function is one-to-one. Use catalog keys with clear rules, an independent application ID when needed, and always check uniqueness across the entire output.

## 3. Syntactic Validity Is Not Uniqueness

Application names must satisfy the corresponding Kubernetes/API rules. Using short lowercase alphanumeric-and-hyphen names is an easy-to-operate convention, then verify against the actual schema/version. Do not apply the 63-character label value limit to all resource names as if they shared the same rule.

ApplicationSet Go Template provides `normalize` to normalize names to the documented DNS subdomain limits, including the 253-character limit and allowed characters. [Argo CD: Go Template functions](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/#available-template-functions).

Example:

```yaml
name: '{{ printf "%s-%s-%s" .appKey .envKey .clusterKey | normalize }}'
```

This is a normalization step, not a system-wide unique ID allocator.

### Collisions After Normalization

Suppose the source has two strings:

```text
payment_api
payment-api
```

If unsupported characters are replaced with hyphens, they can produce the same normalized name. Similarly, lowercasing can collapse two names differing only in letter case into one.

The Git generator provides `path.basename` and `path.basenameNormalized`. Basename is only the final path segment, so:

```text
teams/alpha/checkout
teams/beta/checkout
```

both have basename `checkout`. Using only basename as the name loses the distinguishing parent directory dimension. [Argo CD: Git Generator parameters](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### Collisions After Truncation

Two names with the same very long prefix but different suffixes can lose the distinguishing part when truncated. Blindly truncating the final concatenated string to fit a length limit without preserving identity easily causes collisions.

If shortening is necessary:

1. Define a stable identity string before normalizing/truncating.
2. Use a bounded human-readable part together with a stable secondary identifier where appropriate.
3. Do not truncate away the secondary identifier in a later step.
4. Check for collisions across the whole output set and existing inventory.

A short hash reduces collision probability, though it is not a mathematical proof that collisions can never happen. Nor does it fix choosing the wrong inputs, such as putting a commit SHA into the identity so the name changes every release.

### Advanced Example: Identity-Derived Suffix

On versions supporting the relevant Sprig functions, this can be illustrated as:

```yaml
name: '{{ $id := printf "%s|%s|%s" .appKey .envKey .clusterKey }}{{ $prefix := printf "%s-%s" .appKey .envKey | normalize | trunc 40 | trimAll "-." }}{{ printf "%s-%s" $prefix ($id | sha256sum | trunc 10) }}'
```

The variables here are scoped inside a single string field; do not treat them as shared variables across other template fields. Verify a non-empty prefix, input limits, version-supported functions, and output uniqueness. With short valid catalog keys, simple concatenation is usually easier to read than a complex hash expression.

Do not use random `generateName` as a way to avoid designing names for an ApplicationSet with stable children. Generator/template must know each desired object explicitly to reconcile its lifecycle.

## 4. Governance Labels Should Have a Small, Clear Schema

Labels serve querying along useful dimensions, not dumping all source data. Kubernetes caps label values at 63 characters and enforces character/key rules; longer data or values not needed in selectors usually fit annotations better. [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Example schema:

| Illustrative key | Value | Purpose |
|---|---|---|
| `governance.example.com/team` | `payments` | Find operational owner |
| `governance.example.com/environment` | `prod` | Group by environment |
| `governance.example.com/cluster-key` | `lab-a` | Query by target domain |
| `governance.example.com/app-key` | `checkout` | Link to application catalog |
| `governance.example.com/managed-by` | `applicationset` | Classify management source |
| `governance.example.com/set-key` | `name-governance-lab` | Logical management set for queries |

`example.com` is an example domain; use a prefix managed by your organization in real systems. Avoid writing keys in namespaces owned by another controller or platform without agreement.

### Data Suitable for Annotations

```yaml
annotations:
  governance.example.com/source-repository: https://git.example.com/platform/gitops-training.git
  governance.example.com/runbook: https://docs.example.com/runbooks/checkout
  governance.example.com/description: "Application lab used to inspect generated names and management labels"
```

Do not put tokens, passwords, private keys, or sensitive data in labels or annotations. Metadata can appear in UIs, events, inventories, or support logs.

A good schema specifies who may edit values, what values are valid, and how team/environment changes are handled. Do not let one team write `production` and another write `prod` and then rely on the same selector without data normalization.

## 5. Placing Metadata at the Right Level in ApplicationSet

```yaml
metadata:
  name: name-governance-lab
  labels:
    governance.example.com/object-type: application-set
spec:
  template:
    metadata:
      labels:
        governance.example.com/managed-by: applicationset
```

Two different locations:

| Location | Object receiving metadata |
|---|---|
| `ApplicationSet.metadata` | The ApplicationSet itself |
| `ApplicationSet.spec.template.metadata` | Generated Applications |
| Labels in Application's source manifests | Workload resources created by those manifests |

Labels on an ApplicationSet are not automatically copied down to all Applications. Labels on an Application do not automatically become labels on every Deployment/Pod/ConfigMap. If workload labels are needed, configure them in manifests, charts, or Kustomize per workload requirements.

Do not use `spec.template.spec.source.helm.values` to attach Application labels when that is only chart input for the workload. Know which layer you want metadata applied to.

### Labels Do Not Replace Tracking and Owner References

Generated Applications usually carry an owner reference to the ApplicationSet. That lifecycle relationship differs from a `set-key` label used for queries. Workload resources have their own tracking metadata so Argo CD associates them with an Application. [Argo CD: ApplicationSet Application Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/), [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Do not repurpose `argocd.argoproj.io/tracking-id` or instance tracking keys as governance labels. A label reading `team=payments` also does not grant sync or read permissions; RBAC/AppProject must enforce permissions separately.

If tooling uses labels to select batch sync/delete or Progressive Syncs, labels become operational inputs with real impact. Changing a label then requires checking which selectors consume it, rather than treating all metadata changes as harmless.

## 6. Preview Must Check Both the Generated Set and Existing Objects

An ApplicationSet whose names are unique within itself can still collide with:

- Another ApplicationSet in the same management namespace.
- Standalone Applications created by others.
- Stale objects left behind after policy changes or handovers.

Before applying, verify:

```text
1. Output count matches expectation.
2. Each namespace/name has only one output.
3. Names and labels are valid, with no missing identity fields.
4. Names remain stable when generator order changes.
5. Existing inventory has no object with the same identity from another source.
6. Target workload identities also do not overlap unintentionally.
```

`goTemplateOptions: ["missingkey=error"]` reports missing parameters, but does not check that two different parameter sets cannot produce the same name. Nor does it prove `appKey`/`envKey`/`clusterKey` conform to the catalog.

Preview using `argocd appset generate` or a version-appropriate dry-run mechanism. This is a template evaluation operation, not workload creation; it may still require API permissions and generator access depending on the environment. [Argo CD CLI: appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [appset create --dry-run](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Do not use `--upsert` or edit owner references to push past an unexplained collision. An unintended shared name is an identity/ownership issue to investigate, not a syntax error to bypass.

## 7. Hands-On: Three Applications with Stable Names and Labels

The lab uses the List generator so outputs are clearly visible. Three namespaces already exist: `names-checkout-dev`, `names-checkout-prod`, `names-catalog-dev`. The name `prod` is just a label in the lab; do not use a real production namespace.

The ApplicationSet and Applications live in the `argocd` management namespace. The controller has policy permitting create/update. There is no auto-sync, Progressive Syncs, or other source modifying metadata in this exercise. The workload source contains only a non-secret ConfigMap.

### 7.1. Workload Source

In the lab repo, path `lab/appset-names` contains:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: names-demo
  labels:
    training.example.com/lab: application-names
data:
  purpose: "Inspect Application names and labels independently from workload metadata"
```

Do not set namespace; each Application uses its own destination. These workload labels differ from the Application governance labels so you can clearly observe there is no automatic metadata inheritance.

### 7.2. Lab Project

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: names-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: names-checkout-dev
    - server: https://kubernetes.default.svc
      namespace: names-checkout-prod
    - server: https://kubernetes.default.svc
      namespace: names-catalog-dev
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
```

Replace the URL with an allowed repo and commit/push the source first. The lab uses the cluster hosting Argo CD as the destination; if using a remote cluster, replace the registered endpoint and target context consistently. `lab-a` in the data below is a lab-defined catalog key, not an automatic cluster registration command.

### 7.3. ApplicationSet

Save `bootstrap/appset-names.yaml` outside the workload path:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: name-governance-lab
  namespace: argocd
  labels:
    training.example.com/lab: application-names
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - appKey: checkout
            envKey: dev
            clusterKey: lab-a
            targetNamespace: names-checkout-dev
            teamKey: payments
          - appKey: checkout
            envKey: prod
            clusterKey: lab-a
            targetNamespace: names-checkout-prod
            teamKey: payments
          - appKey: catalog
            envKey: dev
            clusterKey: lab-a
            targetNamespace: names-catalog-dev
            teamKey: commerce
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'names-{{ .appKey }}-{{ .envKey }}-{{ .clusterKey }}'
      labels:
        governance.example.com/team: '{{ .teamKey }}'
        governance.example.com/environment: '{{ .envKey }}'
        governance.example.com/cluster-key: '{{ .clusterKey }}'
        governance.example.com/app-key: '{{ .appKey }}'
        governance.example.com/managed-by: applicationset
        governance.example.com/set-key: name-governance-lab
      annotations:
        governance.example.com/source-repository: https://git.example.com/platform/gitops-training.git
        governance.example.com/description: "Generated Application for the naming lab"
    spec:
      project: names-lab
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: lab/appset-names
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .targetNamespace }}'
      syncPolicy: {}
```

The input keys are short, valid, and unambiguous within the lab set, so normalization is not needed to mask invalid data. With broader catalog data, validate schema and uniqueness beforehand.

Expected list:

| Application Namespace | Name | Team | Environment |
|---|---|---|---|
| `argocd` | `names-checkout-dev-lab-a` | payments | dev |
| `argocd` | `names-checkout-prod-lab-a` | payments | prod |
| `argocd` | `names-catalog-dev-lab-a` | commerce | dev |

### 7.4. Preview Before Creating

Commands use Bash, in the lab working copy:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd

argocd version --argocd-context "$ARGO_CONTEXT"
argocd appset generate bootstrap/appset-names.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Read names, labels, sources, projects, and destinations of all three outputs. Verify template metadata contains no credentials or overly long values.

You can check the identity list from dry-run JSON with a supported CLI. Stop if the preview command fails; do not use an empty file as proof of no collisions:

```bash
if ! argocd appset create bootstrap/appset-names.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > names-preview.json; then
  printf '%s\n' 'STOP: preview failed; do not apply the ApplicationSet'
  exit 1
fi

jq '.status.resources | map([(.namespace // "argocd"), .name] | join("/")) as $ids |
    {total: ($ids | length), duplicates: ($ids | group_by(.) | map(select(length > 1) | .[0]))}' \
  names-preview.json
```

Following the documented dry-run output, read `status.resources` to inspect the name list. Expect total equal to 3 and duplicates empty. Check the output structure of your exact CLI/server if using a different version; do not modify `jq` to ignore an unexplained schema/preview error.

This check examines only the output of the previewed set. Read the existing inventory in the management namespace:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications -o custom-columns=NAME:.metadata.name,PROJECT:.spec.project
```

If a name already exists in the list, inspect its owner references and management source before proceeding. Do not treat a label matching the set name as proof you can take over management of that object.

### 7.5. Create the Set and Observe Labels

After an authorized user creates the lab project and the namespaces and source are ready, apply the exact ApplicationSet:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/appset-names.yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications \
  -l governance.example.com/set-key=name-governance-lab \
  -L governance.example.com/team,governance.example.com/environment,governance.example.com/cluster-key
```

Expect exactly three Applications matching the table, with the corresponding labels and owner references to the set. Inspect one full object:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application names-checkout-dev-lab-a -o yaml
```

Creating the Applications does not automatically create ConfigMaps because the template has no auto-sync. If outputs are missing, read set conditions/events and controller policy; do not patch labels on children to compensate for an unexecuted template.

### 7.6. Multi-Dimensional Queries

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications \
  -l 'governance.example.com/team=payments,governance.example.com/environment=prod'
```

Expect only payments' `checkout-prod` in the lab. Commas between selector conditions represent AND. To select one of several values, use a set-based selector:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications \
  -l 'governance.example.com/team in (payments,commerce),governance.example.com/environment=dev'
```

Expect the two dev Applications. Labels allow querying without splitting names by hyphen count.

Use only read queries in this exercise. Before running any selector-based sync/delete tool, review the selected set and operation permissions; a mis-edited label can alter the scope of a batch action.

### 7.7. Change Ownership Label, Preserve Identity

In the `checkout dev` element, change `teamKey: payments` to `teamKey: commerce`. Do not change `appKey`, `envKey`, `clusterKey`, `targetNamespace`, or the name formula. Preview to confirm the name list is unchanged, then apply the reviewed source.

Re-read the Application and its UID before/after. Expect the Application name and UID to stay the same while the `team` label updates to `commerce` per the controller's update policy. Workloads do not exist yet or remain unchanged because this step only updates Application governance metadata.

This exercise illustrates why mutable team names should not be baked into identity when they are merely governance attributes. If a label is used by an operational strategy/selector, assess the impact of a team change as a behavioral change, not just a text edit.

### 7.8. Application Labels Do Not Cascade to Workloads

Check diff and sync only `checkout dev`:

```bash
argocd app diff names-checkout-dev-lab-a \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync names-checkout-dev-lab-a \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n names-checkout-dev \
  get configmap names-demo -o yaml
```

Expect the ConfigMap to have the lab label from the manifest and tracking metadata matching your installation. It does not automatically inherit all `governance.example.com/*` labels from the Application. If extra metadata appears from another admission/controller, trace its source rather than assuming default inheritance.

`app diff` may exit non-zero to indicate diffs exist; read the content to distinguish from render errors. Prune/force/replace are unnecessary in this lab.

### 7.9. Preview-Only Collision Case

Create a copy of the ApplicationSet file in a local lab directory and intentionally remove `envKey` from the name formula. The two `checkout` dev/prod elements will produce the same name under that formula.

Run `generate`/dry-run only; **do not apply the broken copy**. Preview may be rejected immediately by the server for duplicate outputs or return info exposing the collision depending on the mechanism/version. Either way, the passing criterion is that the pipeline prevents a colliding manifest from reaching `apply`, not "Kubernetes will eventually error for us".

Similarly, preview two app keys `payment_api` and `payment-api` when the formula uses `normalize`. Compare final rendered names rather than only comparing raw input data. Clean up broken preview files afterward to avoid accidental use.

### 7.10. Stability Check When Reordering

On a valid preview copy, reorder the three elements without changing their values. The set of `namespace/name` identities and corresponding labels must remain identical. Compare as a set; do not treat output row order as identity.

If names change based on position, the rule depends on an index or unstable generated data. Fix the design before applying to an Application set already managing workloads.

## 8. Renaming an Application Is a Lifecycle Change

Kubernetes does not offer an in-place rename by editing `metadata.name` on the same object. With ApplicationSet, changing the naming formula can create new identities and remove old identities from the desired set.

Consequences depend on Application management policies, owner references/finalizers, and workload state:

- The new Application may declare the same resources the old Application still manages.
- The old Application may be deleted and cascade workload cleanup.
- Policies preserving the old Application can leave two management sources if handover is not handled.
- Tracking and sync/observation history tied to the old Application must be considered.

Do not change an entire naming formula in production just for prettier names without an inventory and handover plan. A plan may involve previewing old/new lists, pausing writes within proper scope, preserving workloads intentionally, and taking over management with verification. Do not manually edit owner references or tracking annotations to declare a rename complete.

`preserveResourcesOnDeletion` in the lab does not mean every deletion path preserves workloads or that having two Applications manage the same resources is safe. Read live configuration and choose a sequence matching your goal. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

## 9. Explicit Lab Cleanup

If keeping the lab to study further, record the label state after the team-change step. If cleaning up, confirm the set only generated three Applications and each manages only the lab ConfigMap.

You can preserve Applications when ending the set, and then clean up each verified app:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  delete applicationset name-governance-lab --cascade=orphan
```

Re-read owner references and confirm the set can no longer recreate children. Then cascade-delete each specific name:

```bash
argocd app delete names-checkout-dev-lab-a --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app delete names-checkout-prod-lab-a --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app delete names-catalog-dev-lab-a --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Read prompts/scope and verify ConfigMaps in those namespaces are gone if they had been synced. Do not use a broad selector to clean up quickly, and do not delete namespaces prepared by other processes. Update bootstrap sources so the lab is not recreated unintentionally.

## 10. Design and Diagnosis Checklist

| Symptom | Check |
|---|---|
| Two different inputs produce the same name | Identity components, normalization, truncation, delimiters, and hash inputs |
| Name changes every commit | Are revision, timestamp, random values, or indices included in identity? |
| Two projects have Applications with the same name | Are they in the same management namespace? Projects do not create separate name domains |
| Label does not appear on child Applications | Is it placed in top-level metadata or `template.metadata`? |
| Label is on Application but not on Pods | Does the workload manifest/chart define that label? |
| Team label changes and reverts | Template/generator or another management source enforces the desired value |
| Valid name fails creation with collision | Inventory of standalone Applications or other sets in the namespace |
| Different app names but shared-resource warning | Do target resources share cluster/group/kind/namespace/name? |
| Label string rejected by API | 63-char limit, character/key rules, and whether it fits annotations better |
| Batch action selects wrong apps | Label schema, metadata edit sources, and active selectors |

A pre-change checklist should record:

```text
Application management namespace and cluster:
Identity axes and catalog key sources:
Name formula, length limits, and convention version:
Previewed name set and inventory collisions:
Labels/annotations schema and managing source per field:
Selectors/automation consuming labels:
Rename or ownership impact if any:
Stability test across reordering and non-identifying attribute edits:
```

## 11. Check Your Understanding

**1. Are two Applications in different projects but the same namespace/name independent?**

No. A project does not create a separate Kubernetes naming domain for Applications.

**2. Does `normalize` guarantee uniqueness?**

No. It can turn different inputs into the same string; truncation can also strip distinguishing parts.

**3. If the owning team is renamed, must the Application be renamed?**

No, if team is only a governance attribute. You can change the label per policy and keep the identity stable, while checking relevant selectors.

**4. Does putting a team label on an ApplicationSet automatically apply it to workloads?**

No. ApplicationSet metadata, Application template metadata, and workload manifests are three separate layers.

**5. Does a short hash eliminate the collision check step?**

No. Collision probability, bad identity inputs, and existing objects from other sources still remain.

**6. Why must a rename examine finalizers and deletion policy?**

Because changing the output name can turn into creating a new Application and deleting the old Application, pulling in workload lifecycle effects.

Unique names let the controller manage the right objects; stable names prevent unintended lifecycle churn; schema-backed labels let operators query by responsibility and environment. All three must be verified against template outputs and actual inventory before scaling an ApplicationSet.
