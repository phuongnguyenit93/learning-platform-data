# Previewing the Expected Application Set Before Applying Changes

## Objectives and Opening Scenario

A pull request only changes a generator path or a single field in an ApplicationSet template. The diff of the parent file may be very short, yet the output can differ across dozens of Applications: new applications created, old applications dropped from the set, revisions changed, or destinations moved to another cluster.

Even when before and after counts are equal, the change can still have major impact. Two old Applications replaced by two new names are not equivalent to in-place updates. A new name can also collide with an Application currently managed by another actor.

This lesson belongs to the DEVOPS_ARGO_CD scope: Git as the source of desired state, ApplicationSet generating Applications, and Argo CD reconciling workloads with Kubernetes. The goal is to turn a parent change into **a concrete impact set that can be reviewed before applying**.

After this lesson, learners can:

- Generate the expected Application set using a tool appropriate for their version.
- Distinguish `generate`, ApplicationSet dry-run, Kubernetes dry-run, and workload diff.
- Compare the old output, proposed output, and live state.
- Classify new creations, updates, no-longer-generated members, and ownership conflicts.
- Inspect destination, source, policy, and lifecycle beyond counting names.
- Record dynamic data sources and preview timestamps.
- Make deployment decisions based on evidence, not just a "command succeeded" line.

Lab cases are expectations to be verified in the learner's environment. This lesson does not claim to have executed commands on a specific cluster.

## 1. Define What Needs to Be Checked

### 1.1. Three Distinct States Exist

Let:

~~~text
G0 = set of Applications generated from the old declaration.
G1 = set of Applications generated from the proposed declaration.
L  = live Applications currently managed by the parent.
~~~

Three comparisons answer three questions:

| Comparison | Question |
|---|---|
| `G0 → G1` | What is the declaration change expected to do? |
| `G0 ↔ L` | Does live have drift, exceptions, or lag behind the old declaration? |
| `G1 ↔ L` | When reconciling the proposal, what may change on live? |

Comparing only `G0` with `G1` can miss a live child holding an exception revision. Comparing only `G1` with live can mistake old drift for a change introduced by the new pull request.

When the parent does not exist yet, `G0` and `L` can be empty for creation purposes. However, other Applications in the namespace must still be checked to detect name collisions.

### 1.2. Application Identity

In Kubernetes, use the namespace containing the Application CR together with its name as the identity:

~~~text
<application-namespace>/<application-name>
~~~

Do not confuse this namespace with the workload's `spec.destination.namespace`.

In the lab model placing CRs in `argocd`, two identities could be:

~~~text
argocd/catalog-dev
argocd/catalog-test
~~~

If the system supports ApplicationSets/Applications in other namespaces, keep the namespace across all comparisons. Comparing names alone can conflate two different resources.

### 1.3. Name Set Is Not the Full Configuration

An Application keeping the same name while changing project, source, or destination is an update worth reviewing.

Therefore, inspection has two parts:

- **Membership:** which names are new, which are gone, are there duplicates.
- **Content:** how specs and important metadata of each identity change.

Do not treat "no new Applications" as "no deployment impact".

## 2. Preview Layers Do Not Replace Each Other

| Tool or check | Primary check | Not yet proven |
|---|---|---|
| YAML parse/lint | File has readable structure | Generator produces the right set |
| Kubernetes server dry-run of ApplicationSet | API server accepts CR per schema/admission at that moment | Controller rendered all children as intended |
| `argocd appset generate` | Template/generator produces output Applications | Workloads will deploy successfully |
| `argocd appset create --dry-run` | Previews ApplicationSet through supported API path | All live/cleanup actions will match preview |
| G0/G1/L diff | How membership and configs differ | Changes are all business-approved |
| Workload render/diff | Manifests the Application will deploy | Rollout or data migration will succeed |
| Lab or small scope | Actual behavior of deployment mechanism | All of production will behave identically to lab |

### 2.1. Generate Returns Output Applications

Example:

~~~bash
argocd appset generate candidate-appset.yaml --argocd-context lab -o yaml
~~~

The command uses the capabilities of the corresponding CLI/server. It may require Argo CD connectivity, credentials, and permissions, rather than being a purely offline renderer. [appset generate reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Authentication or timeout errors differ from a generator returning an empty set. Do not replace errors with an empty output and continue comparing.

### 2.2. Create Dry-Run Is a Distinct Mode

Documented example:

~~~bash
argocd appset create --dry-run candidate-appset.yaml --argocd-context lab -o json
~~~

This path previews the ApplicationSet via the API; the returned status can list the Applications to be managed. On versions supporting the documented format:

~~~bash
argocd appset create --dry-run candidate-appset.yaml --argocd-context lab -o json | jq -r '.status.resources[].name'
~~~

A name list helps for a quick glance, but is not enough to review sources, destinations, or lifecycle. Check `--help` and behavior with an existing parent; if an upsert option is needed for your version, keep `--dry-run` and verify its meaning before using.

Do not drop `--dry-run` just to make the command "succeed". [appset create reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

### 2.3. Kubernetes Dry-Run Does Not Run the Full Controller

~~~bash
kubectl --context platform-lab apply --dry-run=server -f candidate-appset.yaml
~~~

This command sends a dry-run request to the Kubernetes API. It does not persist a parent and wait for the ApplicationSet controller to reconcile as in a real deployment. Thus, a CR passing dry-run does not prove every output Application is valid. [Kubernetes apply and dry-run](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

Similarly, `kubectl diff` on the parent mainly shows changes to the parent CR; it does not automatically expand the diff to all children and workloads.

## 3. Pin Inputs So Results Are Reproducible

### 3.1. Record Revisions and Environment Configuration

Before previewing, record:

~~~text
Argo CD client/server versions:
ApplicationSet namespace and name:
Old declaration revision:
Proposed revision:
Generator sources and revision of each source:
Relevant cluster/SCM inventory:
Effective project and controller policy:
Preview timestamp:
Identity used for preview:
~~~

If the parent is rendered by Helm or Kustomize, the input to `generate` must be the ApplicationSet manifest after that rendering layer. Reviewing chart inputs without inspecting the parent output can miss values actually used.

### 3.2. Generator Source and Workload Source Differ

For example, a Git generator reads an inventory repository, while the Application template points to another chart or workload repository.

Previewing the Application set requires accessing generator data; it does not necessarily fully verify every workload repository, every chart dependency, or the revision contents to be deployed.

Record explicitly:

~~~text
Source deciding which Applications exist:
Workload source of each Application:
Revision used at each layer:
~~~

Do not take the parent revision as representative of all workload sources if they track separate refs.

### 3.3. Dynamic Sources Can Change After Preview

The Cluster generator depends on the current cluster/label set. The Git generator depends on the revision being read. PR/SCM generators depend on external service state and whatever data credentials can see.

A preview at `T0` can differ from reconciliation at `T1` if inputs change. That is why you need to:

- Pin revisions appropriately when the design permits.
- Record the inventory or parameter sets as needed.
- Re-run preview close to deployment time when sources fluctuate.
- Verify live state after applying and maintain clear stop criteria.

Do not call dynamic output an immutable plan just because it was saved to a JSON file.

## 4. Collect Live State with Proper Ownership

### 4.1. Labels Are a Convenience; Owner UID Is Key Evidence

A label like `app.kubernetes.io/part-of` helps quick lookups, yet can be missing, edited, or reused. Do not use it as the sole criterion to identify a parent's children.

Fetch the parent UID and Applications in the namespace:

~~~bash
kubectl --context platform-lab -n argocd get applicationset catalog-fleet -o json

kubectl --context platform-lab -n argocd get applications -o json
~~~

Match each Application's `metadata.ownerReferences` against the parent UID. The same parent name with a different UID after deletion/recreation is a relationship needing separate investigation.

Owner references are not the whole of governance, yet they are key input for seeing which resources a controller owns and how lifecycle may affect them.

### 4.2. Snapshot Example with Bash and jq

The commands below create evidence files on the learner's machine without applying changes to the cluster. Use a dedicated lab directory and avoid overwriting old reports.

~~~bash
kubectl --context platform-lab -n argocd get applicationset catalog-fleet -o json > parent-live.json

kubectl --context platform-lab -n argocd get applications -o json > applications-all-live.json

APPSET_UID=$(jq -er '.metadata.uid | select(type == "string" and length > 0)' parent-live.json)
~~~

Proceed only when read commands succeed and the UID is valid. In real scripts, handle exit codes and avoid using stale leftover files when a new command fails.

Filter children:

~~~bash
jq --arg uid "$APPSET_UID" '
  .items |= map(
    select(
      any(.metadata.ownerReferences[]?;
        .kind == "ApplicationSet" and .uid == $uid
      )
    )
  )
' applications-all-live.json > applications-owned-live.json
~~~

Keep the `all-live` snapshot as well to check name conflicts with Applications outside the parent. Keeping only filtered children would miss standalone Applications occupying a name `G1` wants to create.

### 4.3. Distinguish Lost Ownership from No-Longer-Member

An Application absent from the owned snapshot may be:

- Not created yet.
- Deleted.
- Owned by a different parent.
- Orphaned.
- Carrying an owner reference no longer matching the current parent UID.

Do not "reclaim" it by editing owner references just because its name matches output. Use an ownership transfer procedure and inspect live configuration.

## 5. Normalize Output Without Stripping Meaning

### 5.1. Why Normalize?

Live JSON/YAML contains `status`, `resourceVersion`, `managedFields`, and metadata that change over time. Diffing raw files usually produces a lot of noise.

However, stripping all metadata or `syncPolicy` to shorten diffs can hide important changes. Use two reports:

- Declarative comparison projection: identity, managed metadata, and spec.
- Lifecycle/ownership check: owner references, finalizers, `deletionTimestamp`, UID, and relevant policies.

Keep the original snapshot as evidence; the normalized view does not replace it.

### 5.2. Normalize Format Before Automating

Depending on CLI/version, JSON may be an array, a List object, or a stream of objects. Inspect actual output and errors before picking a filter.

An illustrative `jq` filter supporting common shapes, saved as `normalize-applications.jq`:

~~~jq
def applications:
  if type == "array" then
    .[]
  elif type == "object" and .kind? == "Application" then
    .
  elif type == "object" and (.items? | type) == "array" then
    .items[]
  else
    error("unsupported Application JSON shape")
  end;

[
  .[]
  | applications
  | if .kind? == "Application" or has("spec") then .
    else error("input contains a non-Application object")
    end
  | {
      namespace:
        (if (.metadata.namespace // "") == ""
         then $app_namespace
         else .metadata.namespace
         end),
      name: .metadata.name,
      labels: (.metadata.labels // {}),
      annotations: (.metadata.annotations // {}),
      spec: .spec
    }
]
| sort_by(.namespace, .name)
~~~

The filter uses `jq -s` to read inputs into an array of documents and then turns it into a normalized array of Applications.

The fallback namespace value should only be used once you have confirmed the output omits namespace and the lab creates Applications in the declared namespace. Do not use fallback to guess in multi-namespace systems.

This filter is a technical example, not a full validator across all versions. Check names/specs, counts, and format before using it as a deployment gate.

### 5.3. Do Not Strip Default Differences Without Understanding Them

Some absent fields and fields with default values can have equivalent or differing meanings by version. Before adding normalization rules, prove that equivalence.

Do not ignore `automated.enabled`, `prune`, or all of `sources` just because they create multi-line diffs. Those may be the exact fields needing review.

Map key ordering can be stabilized with `jq -S`. Do not arbitrarily sort every list: the order of sources, patches, or configs can be significant.

## 6. Comparing Created, No-Longer-Generated, and Updated

### 6.1. Set Operations by Identity

Let `K0`, `K1` be the identities in `G0`, `G1`:

~~~text
Declaratively newly created = K1 - K0
No longer generated         = K0 - K1
Retained identity           = intersection of K0 and K1
~~~

"No longer generated" does not automatically mean "definitely deleted immediately". ApplicationSet policy, owner references, and live state determine actual behavior.

In the retained-identity group, compare spec and metadata to detect updates. A new destination needs review even if the name did not change.

### 6.2. Duplicate Names Must Be Detected Before Using Set Operations

If you immediately convert a name array into a set, duplicates will disappear in the comparison.

Before that, check:

~~~text
Total output Application count.
Unique namespace/name identity count.
Identity groups with more than one entry.
~~~

With the normalized array:

~~~bash
jq '
  group_by([.namespace, .name])
  | map(select(length > 1) | {
      identity: (.[0].namespace + "/" + .[0].name),
      count: length
    })
' candidate.normalized.json
~~~

The result must be inspected even if the controller has duplicate error reporting. Do not wait until `apply` to hunt down why an Application is missing.

### 6.3. Check Collisions Against Live Apps Outside the Parent

Every newly created identity in `G1` must be checked against `all-live`. If the name already exists yet does not belong to the current parent UID, that is an ownership conflict requiring a stop to investigate.

Do not call that resource an old child just because a label matches. Do not manually patch owners or overwrite specs to "resolve collisions".

### 6.4. Reporting Content Changes

Fields to inspect:

| Field group | Review question |
|---|---|
| CR name and namespace | Did identity change or create a collision? |
| Project | Did permission boundaries shift? |
| Source/sources | Did repo, revision, chart, path, ref, or values change? |
| Destination | Did target cluster or workload namespace change? |
| Sync policy | Did auto-sync, prune, self-heal, retry, or sync options change? |
| Ignore/preserved | Were exceptions created or closed? |
| Metadata | Do labels/annotations affect selectors, ops, or lifecycle? |
| Finalizer/ownership | If removing a member, which resources might be cleaned up? |

A report listing only created/deleted names is insufficient to decide whether a source or destination change is safe.

## 7. Preview Lab: Unchanged Count, Different Set

### 7.1. Scope and Data

This lab can be done at the preview step without applying the parent. Use Argo CD context `lab` pointing to the right server and a CLI supporting `generate`.

The repository URL in the example is a placeholder. Replace with an appropriate source when deeper checks are needed; List `generate` is not proof that workload sources are readable or projects are ready.

Save `before-appset.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: catalog-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: catalog-dev
            revision: main
          - env: test
            namespace: catalog-test
            revision: main
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'catalog-{{.env}}'
      labels:
        app.kubernetes.io/part-of: catalog-fleet
    spec:
      project: catalog-lab
      source:
        repoURL: https://github.com/example/catalog-lab.git
        targetRevision: '{{.revision}}'
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

There is no child auto-sync. Depending on the environment, preview permissions and validation may require matching project/namespace setup; handle errors at the right layer rather than opening a broad project to bypass them.

### 7.2. Create the Proposal

Copy to `candidate-appset.yaml` and change only the List data to:

~~~yaml
elements:
  - env: dev
    namespace: catalog-dev
    revision: release-lab
  - env: stage
    namespace: catalog-stage
    revision: main
~~~

The element count is still two, yet the expected result is:

| Group | Application | Change |
|---|---|---|
| Retained identity and updated | `argocd/catalog-dev` | Revision `main` → `release-lab` |
| No longer generated | `argocd/catalog-test` | Member `test` removed |
| Declaratively newly created | `argocd/catalog-stage` | Destination `catalog-stage` |

Do not call `test` → `stage` an in-place rename. Different Kubernetes resource names create different identities.

### 7.3. Generate Output and Check for Errors

~~~bash
argocd appset generate before-appset.yaml --argocd-context lab -o json > before.generated.json

argocd appset generate candidate-appset.yaml --argocd-context lab -o json > candidate.generated.json
~~~

Proceed only when both commands succeed and output files have valid structure. In automation, handle exit codes; redirection can create empty files even when the command fails.

Keep `stderr` for investigation without mixing error messages into JSON. Check context/server to avoid comparing two outputs from two different environments.

### 7.4. Normalize and Read Diff

With the illustrative filter above and confirmed lab namespace:

~~~bash
jq -s -S --arg app_namespace argocd -f normalize-applications.jq before.generated.json > before.normalized.json

jq -s -S --arg app_namespace argocd -f normalize-applications.jq candidate.generated.json > candidate.normalized.json

diff -u before.normalized.json candidate.normalized.json
~~~

`diff` can return exit code `1` when differences exist; that is not automatically a tool error. Distinguish expected diffs from unreadable files or parse errors.

Read both the name set and revisions. Because the array is sorted by identity, the diff is easier to read, though it does not automatically classify every business impact properly.

### 7.5. Summarize the Name Set with jq

~~~bash
jq -n \
  --slurpfile old before.normalized.json \
  --slurpfile new candidate.normalized.json '
  ($old[0] | map(.namespace + "/" + .name)) as $old_names
  | ($new[0] | map(.namespace + "/" + .name)) as $new_names
  | {
      added: ($new_names - $old_names),
      no_longer_generated: ($old_names - $new_names),
      retained_identity: ($old_names - ($old_names - $new_names))
    }
'
~~~

Expect `catalog-stage` in `added` and `catalog-test` in `no_longer_generated`. `retained_identity` includes `catalog-dev`, yet you must read the content diff to see that `revision` changed.

Do not use this report to replace the duplicate check: array/set operations on names are not uniqueness checks.

### 7.6. Negative Cases

Test on copies of the proposal without applying live:

| Change | What to catch |
|---|---|
| Remove `namespace` from one element | Missing key error when template accesses it |
| Two elements share `env`, producing same name | Duplicate identity |
| Namespace changed to `argocd` | Out-of-scope administrative destination |
| All elements removed | Empty set requiring investigation/approval per workflow |
| Template name prefix changed | Entire identity set may be replaced |
| Template enables auto-sync/prune | Workload blast radius increases |
| Element added targeting another cluster | Cluster boundaries and credentials need review |
| New name collides with Application outside parent | Ownership collision |

`missingkey=error` does not block syntactically valid administrative namespace strings. Policy and AppProject checks are still required separately. [Go Template and missing key](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

If you only ran `generate`, no live parent/children were created by the preview step to clean up. No cluster resources need deleting to end this lab.

## 8. Reconciling Against Live State and Effective Policy

### 8.1. Do Not Equate no-longer-generated with delete

ApplicationSet policy can permit or restrict create/update/delete. For example, `create-update` allows updates while blocking deleting children due to generated-set changes under that mechanism.

When `G1` drops `test` yet `L` still contains `test`, that can be the result of policy, not a broken generator. The report should state:

~~~text
No longer in G1:
  catalog-test

Effective policy:
  Does not permit ApplicationSet to delete children on set changes.

Consequence to manage:
  Child may remain live and continue operating under its own config.
~~~

This policy does not automatically protect against all deletion paths when the parent is deleted via owner references. [Application management policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### 8.2. Ignore Rules Can Intentionally Diverge Live from Template

If a child currently ignores revision, a candidate template with `main` will not necessarily pull live back to `main`. Conversely, closing an ignore rule can cause a change reviewers will not see if they only inspect the generator.

Inspect `ignoreApplicationDifferences`, `preservedFields`, and related global policies. With a `sources` list, consider MergePatch limits and the risk that a list update resets an excepted field.

### 8.3. Finalizers Determine Workload Deletion Impact

An Application no longer generated can be deleted by the controller if policy allows. Downstream impact on workloads depends on finalizers and lifecycle settings.

`preserveResourcesOnDeletion` is not a kill switch for every deletion path; inspect live children and config sources. Changing that field on the parent is not proof all old finalizers were removed. [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

For stateful applications, review namespaces, PVCs, PVs, and storage policies separately. Application preview does not prove data is recoverable.

### 8.4. Destination and Project Are Mandatory Checks

Verify the project exists and permits the source, cluster, namespace, and resource kinds per effective configuration. Do not just read a project name and assume every member is valid. [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

A candidate moving an application to an administrative cluster must be reviewed as a permission and environment change. Do not treat it as a harmless string field in a diff.

## 9. Dynamic Generators Raise Verification Requirements

### 9.1. Git Directory or File

Changing globs, excludes, revisions, or directory structure can grow or shrink the member set. Inspect generator output after changes, not just template diffs.

The Git generator also has polling/caching/refresh behavior depending on configuration. Record the revision and time read; do not unknowingly rely on stale data. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 9.2. Cluster and Selectors

Changing a label selector can pull in production clusters. Adding a label to a cluster can also alter the set even when the ApplicationSet manifest did not change.

Therefore, permission to edit cluster metadata is part of controlling generator inputs. Preview should record the actual selected clusters/labels and verify permitted destinations.

### 9.3. Matrix and Combinations

If one dimension has `N` elements and another has `M` independent elements, combinations can scale as `N × M`. Dependent conditions or filters can alter the actual count; always count actual output.

One dimension growing from 5 to 50 can multiply Applications across the whole system. Establish per-team/environment count thresholds alongside destination reviews, not just global caps. [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/).

### 9.4. PR and SCM

A new PR or external metadata change can change preview output between two points in time. Determine which repositories/PRs credentials can see, which sources are trusted, and who can influence the data.

ApplicationSet security docs require controlling sources that decide output, especially when `project` is templated. A clean preview at one moment does not replace controlling those sources. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 10. Reviewing Workloads After the Application Set Is Clear

Generate returns Application CRs, not the full Deployments/Services rendered from each source.

For each group of Applications with distinct configs, check further:

~~~text
Is the workload source accessible?
Do the revision/chart/path exist?
Are Helm values or Kustomize overlays right?
Do final manifests belong to allowed namespaces and resource kinds?
Are there hooks, prunes, replace/force, or migrations?
Do stateful apps require transition plans?
~~~

Do not directly apply output Applications to "pre-test" if ApplicationSet will be the actor managing them. Doing so can create unplanned ownership and deployment actions.

If a live lab check is needed, apply the parent in a prepared scope, keep auto-sync off when the goal is only checking children, and then verify workloads in an approved step.

## 11. Integrating Preview Results into the Deployment Workflow

### 11.1. Tie Evidence to the Commit

A report should record:

~~~text
Candidate commit:
Baseline commit:
Generator source revisions:
Preview timestamp:
Client/server versions:
Parent namespace/name/UID if already existing:

Application counts:
Added identities:
No-longer-generated identities:
Updated identities and fields:
Collisions:
Unexpected destinations/projects:
Lifecycle impact:
Policy/ignore/preserved exceptions:
Workload validation still required:
Reviewer conclusion:
~~~

Approval for commit A does not automatically prove commit B added later was reviewed. If the generator uses dynamic sources, record everything not pinned by the parent commit too.

### 11.2. Automated Gates Must Avoid "False Greens"

Conditions to distinguish:

- Preview command errored.
- Output failed to parse.
- Output is valid yet empty.
- Output is non-empty and has expected changes.
- Output contains out-of-scope fields/destinations.
- Failed to fetch full live state due to missing permissions.

Do not turn the first cases into empty arrays and report "no changes". When required data is missing, the report must state there is insufficient evidence.

Gates should check counts, identities, contents, and policies. A change keeping the count constant while shifting every destination must still be flagged.

### 11.3. Avoid Changing Sources Mid-Measurement

If baseline files, candidate files, or inventory change between steps, re-run the affected checks. Hashes or commits pinpoint the exact artifact previewed.

For dynamic sources, a short deployment window and an immediate pre-apply check may be needed. Do not promise atomicity when the system provides no such mechanism.

## 12. Re-Verify Live State After Applying

Preview reduces surprises, but does not replace live checks:

1. Confirm live parent matches the reviewed revision/spec.
2. Inspect ApplicationSet conditions/events.
3. Re-fetch children by owner UID.
4. Compare names and specs against `G1` plus valid exceptions.
5. Verify no-longer-generated Applications were handled per policy.
6. Inspect sync/health/workloads for each application group.
7. Assess any changes from dynamic sources that appeared after preview.

A successfully saved parent does not prove all children updated successfully. A child with the right spec does not prove the rollout succeeded.

If results diverge, classify the cause: input changed, policy blocked update/delete, ignore active, ownership conflict, generator error, or workload error. Do not immediately delete children or widen permissions to force the count to match.

## 13. Diagnosing Confusing Results

| Symptom | What to check |
|---|---|
| Count matches yet apps differ | Before/after identities and naming algorithm |
| Empty preview | Is source genuinely empty or was a read error masked? Are selector/revision right? |
| Application missing in live | Policy, errors, collisions, namespace, and controller permissions |
| No-longer-generated still exists | Delete policy, reconciliation, ownership |
| New name already exists | Owner UID, other management source, orphaned Application |
| Generate succeeds yet source fails | Preview did not fully verify workload source |
| Spec diff is noisy | Normalization, defaulting, metadata; do not strip sensitive fields |
| Live revision doesn't match G1 | Ignore, update policy, override, or another writer |
| Second preview differs from first | Dynamic source/cache/ref changed or different server |
| Deleting child takes workload with it | Unreviewed finalizer and lifecycle |
| `kubectl` dry-run passes yet `generate` fails | Two different check steps |
| CLI permission error | Preview identity insufficient; do not interpret as empty set |

When logs are needed, protect source details, credentials, and sensitive metadata. Do not attach entire Secrets to prove a repository error.

## 14. Self-Check Questions

1. Why are three states `G0`, `G1`, and `L` needed instead of comparing only candidate against live?
2. How can two sets with the same count have different impacts?
3. Why must an Application's namespace be included in its identity?
4. Are labels enough to prove ownership? Which situation does UID resolve?
5. Why must duplicates be checked before running set operations?
6. Does "no longer generated" always mean deleted immediately?
7. Does a Kubernetes dry-run of the parent fully verify the generator?
8. Does `generate` prove a workload chart or path deploys successfully?
9. Why record revisions and timestamps when generator sources are dynamic?
10. How do ignore exceptions or `create-only` affect comparisons against live?
11. How should a new name colliding with a standalone Application be handled?
12. What evidence does a reviewer need to approve destination or lifecycle impacts?

The hands-on lab achieves its goal when the learner produces lists of created, updated, no-longer-generated, and colliding Applications; explains impacts under live policies; and states clearly what preview has not yet verified.

## Reference Documentation

Verify against your exact CLI, server, and CRD versions. `stable` links can update; output formats and preview features should be confirmed before automating.

- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) and [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/)
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/) and [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/)
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/) and [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) and [Kubernetes apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/)
