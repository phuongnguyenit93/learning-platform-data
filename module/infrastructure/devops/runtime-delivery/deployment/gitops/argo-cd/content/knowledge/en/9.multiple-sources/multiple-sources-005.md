# Handling Duplicate Resource Identities and RepeatedResourceWarning

## Lesson Objectives

After this lesson, you will be able to identify resources declared in duplicate across multiple sources, explain the precedence rule, and distinguish intentional overrides from accidental conflicts. You will also know how to investigate warnings, designate a single authoritative declaration, and evaluate impacts before editing sources.

This lesson belongs to the **Multiple Sources** chapter of the `DEVOPS_ARGO_CD` module. The focus is duplicate resources within the output of one Application; contention between two Applications over the same resource is separated so that the wrong remediation option is not chosen.

## 1. Which resources count as duplicate identities?

In a multi-source Application, Argo CD considers resources duplicates based on these components:

```text
group + kind + namespace + name
```

For example, both sources generate:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: catalog-lab
```

They target the same ConfigMap at the Application's destination, even though they reside in two different files or two different repositories. Renaming a file does not change the Kubernetes resource identity.

Namespace only distinguishes namespaced resources. Two ClusterRoles with the same name in the same cluster are not isolated by placing the Applications in two different destination namespaces. Kubernetes also uses UIDs to distinguish object creations and does not treat source filenames as resource identities. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

When checking, use the **post-render** identity and resolved actual namespace, not only raw names prior to Helm/Kustomize transformations.

## 2. Later source takes precedence and Argo CD emits a warning

The multiple sources documentation specifies: if sources emit the same group, kind, name, and namespace, the later source takes precedence; the Application gets a `RepeatedResourceWarning` but can still sync. [Multiple Sources](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

```mermaid
flowchart TD
    A[Source 1 generates catalog-settings] --> C[Duplicate identity detected]
    B[Source 2 generates catalog-settings] --> C
    C --> W[RepeatedResourceWarning]
    C --> D[Use later source declaration per precedence rule]
    D --> S[Compare and sync per policy]
```

The warning does not automatically mean sync is blocked. Conversely, a successful operation does not prove the duplicate configuration is harmless.

If the later source is not the one the team intended to choose, the desired state can diverge from intent even though sync status looks normal. Therefore, treat the warning as a fact about configuration authority, not mere UI decoration.

## 3. The precedence rule is not a field-by-field merge

Suppose source 1 generates:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: catalog-lab
data:
  mode: passive
  endpoint: https://catalog.example.com
```

Source 2 generates:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: catalog-lab
data:
  mode: active
```

Do not interpret the precedence result as taking `mode` from source 2 while automatically preserving `endpoint` from source 1. This is not a Kustomize patch, Helm values merge, or an additive merge of two ConfigMaps' data.

At the target selection layer, the object from the later source takes precedence. Read that full resource and make sure every required field is present. For complex objects like a Deployment, a declaration with "just a few fields" used as an override can omit required configuration or behave differently than expected.

The final effect on live state also depends on the apply mechanism, field management, and existing state. Do not cite a field still present on live as proof that the two sources were merged. Kubernetes has its own field management mechanisms, such as Server-Side Apply. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

## 4. Reordering sources can change desired state without editing resources

Example:

```yaml
sources:
  - name: baseline
    repoURL: https://git.example.com/platform/catalog-base.git
    targetRevision: main
    path: manifests
  - name: customization
    repoURL: https://git.example.com/platform/catalog-custom.git
    targetRevision: main
    path: environments/lab
```

If both sources emit the same ConfigMap, `customization` comes later. Simply swapping the two elements can change which declaration takes precedence.

Accordingly, a PR reordering `sources` is not by default a formatting change. Review it as a change capable of altering desired state, especially when a duplicate warning already exists.

Source order also does not mean deploying all of source 1 first and then applying source 2 like two patch passes. After combination/selection, Argo CD operates on the Application's resource set according to sync rules.

## 5. Common causes of duplication

| Cause | Example to check |
| --- | --- |
| Both directories contain a copy of the same resource | Shared ConfigMap copied into both app and settings repos |
| Chart emits a resource also declared separately | ServiceAccount or ConfigMap with a fixed name |
| Source added twice | Same URL/revision/path appears repeatedly in `sources` |
| Wrong `path` selected | Selecting both a parent aggregate directory and a subset already inside it |
| Transform produces colliding names | Two differently named inputs converge via override/name helper |
| Using values repo with an unintended `path` | Source meant only for values also generates resources |
| Shared configuration owned by multiple units | Namespace or cluster-scoped resource appears in multiple sources |

Do not guess the cause from the warning name alone. Trace back from the warned identity to each source actually generating it at the active revisions.

A resource generated by a template may not appear with its literal name in raw source files. Searching raw files assists investigation, but post-render manifests reveal the final identity.

## 6. Gather Application, warnings, and revisions before editing

```bash
argocd app get catalog-duplicate-lab --refresh
argocd app get catalog-duplicate-lab -o yaml
argocd app get catalog-duplicate-lab --show-operation
argocd app manifests catalog-duplicate-lab
argocd app diff catalog-duplicate-lab
```

Record:

- The resource identity named in the warning.
- The order of `sources` and each source's role.
- Actual resolved revisions/versions.
- Tools and overrides for each source.
- Most recent operation and current live resource.

The `get`/`refresh` commands inspect the Application and its state; they do not fix duplicate sources on their own. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Do not start by deleting the live resource or editing tracking metadata. As long as the sources still emit two declarations, the next reconciliation loop will hit the same configuration issue.

## 7. Manifest output may still contain multiple documents with the same identity

When reading manifest output, do not assume the first document with a matching name is the prioritized target. In manifest aggregation steps/APIs, you may still see documents from multiple sources before the controller resolves duplicates.

Current Application API source code shows manifests being concatenated across sources; exact observable behavior should be verified against your system version. [Application API manifest aggregation flow](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go).

A verifiable reading procedure:

1. List all documents sharing the same group/kind/namespace/name.
2. Identify the source and revision that produced each copy.
3. Apply the documented source precedence rule.
4. Cross-check the target resource in the UI/diff and corresponding operation.
5. Only then compare against live to see what was applied.

If you need to render separately, reproduce that source's exact revision and overrides. With Helm/Kustomize, reading only raw files or building a checkout at a different revision can lead to false conclusions.

Actual manifests may contain internal data or Secrets; store and share them under appropriate access controls during investigation.

## 8. Two-source lab producing only a duplicate ConfigMap

Prepare two test repositories readable by Argo CD.

In repository `catalog-base`, file `manifests/settings.yaml` uses the source 1 ConfigMap from earlier: `passive` mode and an illustrative endpoint.

In repository `catalog-custom`, file `environments/lab/settings.yaml` uses the source 2 ConfigMap: same name/namespace, `active` mode, and no endpoint.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-duplicate-lab
  namespace: argocd
spec:
  project: platform-lab
  sources:
    - name: baseline
      repoURL: https://git.example.com/platform/catalog-base.git
      targetRevision: main
      path: manifests
      directory: {}
    - name: customization
      repoURL: https://git.example.com/platform/catalog-custom.git
      targetRevision: main
      path: environments/lab
      directory: {}
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Replace the example URLs with real repositories. The lab project and namespace must be prepared, source/destination permissions appropriate, and no other Application managing this ConfigMap. Automated sync is disabled in the example.

Apply the configuration per your lab workflow, then inspect warnings and manifests. You can complete the pre-sync observation portion without deleting or altering production resources to learn the mechanism.

## 9. Observe and predict before syncing

With the order `baseline` then `customization`, determine:

```text
Duplicate identity: ConfigMap catalog-lab/catalog-settings
Precedence source:  customization
Target to inspect:  declaration from source customization
Warning:            RepeatedResourceWarning for the duplicate case
```

Do not expect byte-for-byte identical warning text across every version. What needs verification is the repeated identity and the rule determining which source controls the target content.

If you want to test the effect of reversing order, prepare a preview/lab branch and review the new desired state before applying. Do not reorder the list on an Application with automated sync just to see what happens.

Once understood and permitted to sync in the lab, check the operation and inspect live using the real context:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-settings -o yaml
```

Live data shows the actual outcome, but you must account for the apply mechanism when comparing remaining fields. Do not infer from a lingering live field that Argo CD merged the two sources.

## 10. Choose the fix based on ownership intent

### A resource should have only one declaration site

If duplication came from accidental copying, keep the authoritative copy and remove the redundant copy from the generating source. Then re-render all sources to confirm the resource remains in desired state with the right content.

### Wanting to customize an existing resource

If the goal is to tweak a few fields of a chart/base resource, first check values, patch, or overlay capabilities of the tool in use. This usually makes it clear to reviewers which source and transformation produced the resource.

### Needing to override an entire resource across sources

You can use the precedence rule intentionally, but document the overridden resource, the winning source, the rationale, required fields, and how to audit when upstream changes. The warning must still be understood, not treated as proof that the system validated the override as correct.

### Genuinely two separate resources

Rename or change namespace only when the design requires two distinct objects. Check consumers, selectors/references, quotas, data, and permission scope. Renaming purely to silence a warning can inadvertently create a second workload or drop the old resource from desired state.

## 11. Chart overrides must be re-reviewed on chart upgrades

Suppose the first source is a chart and the later source re-declares a Deployment with the same identity. When a newer chart adds a required field, the full-resource override in the later source can continue masking that change.

A review checklist should compare:

```text
Old chart resource
New chart resource
Current override resource
Final target of the candidate combination
```

Answer: is the override still needed, is it compatible with the new schema/API, and does it omit new permissions, probes, volumes, or references?

Do not use `RepeatedResourceWarning` as a way to patch a resource with an incomplete YAML fragment. It only indicates repeated sources and precedence; validation/apply have their own requirements.

For CRDs, storage, hooks, or migrations, consider operational impact beyond a single object's diff. A successful sync does not by itself verify that data or application functionality was restored properly.

## 12. Distinguish from shared resources across Applications

| Situation | Boundary |
| --- | --- |
| `RepeatedResourceWarning` in multiple sources | Multiple outputs within one Application target the same identity |
| Resource managed by another Application | Multiple Applications contend for management authority over one object |
| Apply field conflict | Field managers/writers have separate ownership conflicts |

Argo CD provides a sync option:

```yaml
syncPolicy:
  syncOptions:
    - FailOnSharedResource=true
```

This option fails the sync when encountering a resource managed by another Application under supported conditions. It does not replace deduplicating sources within the same Application. [Fail On Shared Resource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Similarly, changing tracking labels or annotations does not turn two duplicate specs into a valid patch. Tracking associates resources with an Application; choosing which source declaration wins inside an Application is a different layer. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

## 13. After fixing sources, check both removed resources and prune

There are two distinct cases:

```text
Remove one duplicate, another copy with the same identity remains
→ Resource may stay in desired state, but selected content can change.

Rename or remove all copies of the old identity
→ The old resource may no longer exist in desired state.
```

The second case requires reviewing prune policy, lifecycle annotations, and consumers before syncing. The first case can also alter data/spec significantly even without any resource deletion.

Do not enable prune or manually delete resources just to clear a warning. Duplicate-source warnings are fixed at the inputs; prune governs the lifecycle of live resources that fall out of desired state per configuration. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

If transferring ownership between two Applications, plan ownership separately so one does not prune the object while the other starts managing it. Do not combine ownership transfer and identity renaming into a single unverified operation without diffs.

## 14. Document intentional overrides with evidence

A useful operational record includes:

- Full identity of the duplicated resource.
- Source URL/path/revision of every declaration.
- Order of `sources` and the prioritized source.
- Reason for keeping the override or decision to deduplicate.
- Final target content and impact compared to live.
- Trigger conditions to re-review when chart/base or environment changes.
- Appropriate sync, observation, and recovery procedures.

The revision combination matters because repositories can change independently. Do not simply record "currently using main" and assume that suffices to reproduce an incident.

If a resource is genuinely shared across multiple applications, you may need a dedicated platform Application to manage it and have consumers reference it, rather than re-declaring it in every Application. Design clear lifecycles/permissions and avoid hidden dependencies.

## 15. Practices prone to misinterpretation

| Practice | Problem |
| --- | --- |
| Reordering `sources` by guesswork | Can change the target of multiple duplicate resources |
| Renaming the YAML file | Does not change the resource identity |
| Deleting the live resource | Does not fix the duplicate declaration still in sources |
| Ignoring the warning because status is Synced | Does not prove the winning source matches intent |
| Enabling `FailOnSharedResource` to fix all duplicates | Confuses internal duplication with cross-Application contention |
| Adding `Force`/`Replace` | Does not create merge rules or select the right source |
| Arbitrarily changing namespace | Can create a new object and break references/data |
| Reading only the first document | Can miss the prioritized copy from a later source |

When unsure, narrow the question: which resource, which two sources, which revisions, and which fields in the final target differ from intent? A concrete question helps select the right evidence to gather.

## 16. Self-check

A chart source and a Git source both emit Service `catalog` in the `prod` namespace. Git comes second and declares only the part of the spec the author wanted to change. The Application has `RepeatedResourceWarning`, yet the latest sync succeeded. An operator wants to rename the file and enable `FailOnSharedResource` to fix it.

Explain:

1. Does the filename participate in the duplicate identity?
2. Which source takes precedence, and why is this not a field merge?
3. What did the successful sync prove, and what still needs checking?
4. Which management boundary does `FailOnSharedResource` apply to?
5. If choosing to rename the Service, how must references and prune be reviewed?

You complete this lesson when you can identify **the duplicated resource, the source with authority over the target, and the remediation aligned with ownership intent**. The warning then becomes a signal to clarify configuration rather than a state to hide with cluster-side actions.