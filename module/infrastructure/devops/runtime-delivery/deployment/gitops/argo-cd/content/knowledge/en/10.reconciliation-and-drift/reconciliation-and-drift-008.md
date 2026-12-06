# Applying Resource Exclusions or Inclusions Based on Monitoring Needs

## Lesson Objectives

After this lesson, you will be able to select the scope of resources Argo CD should discover and monitor, read `resource.exclusions` and `resource.inclusions` accurately, and evaluate impacts on sync and observability. You will also distinguish resource-type filters from field ignores, access permissions, and deletion policies.

This lesson belongs to the **Reconciliation and Drift** chapter of the `DEVOPS_ARGO_CD` module. Configurations in this lesson are design examples at the Argo CD installation level; verify actual scope before applying them to a shared system.

## 1. Resource Tracking Has Scope and Cost

To reconcile applications, Argo CD needs to discover relevant Kubernetes resource types and observe live state. A cluster may contain many objects created by controllers/operators, some of which exist in large numbers or change frequently.

```mermaid
flowchart TD
    A[Kubernetes API: resource types] --> F[Inclusion/exclusion filters]
    F --> C[Argo CD discovery and monitoring scope]
    C --> R[Reconciliation and sync per configuration]
    O[Out-of-scope types] --> X[Require separate management/observation mechanisms]
```

If a resource type does not need Argo CD management, excluding it from scope can reduce tracking load and noise. However, changing scope also reduces what the system can observe and manage; this is an operational trade-off.

Argo CD documentation notes that exclusions/inclusions affect discovery and sync, not merely hiding a line in the UI. [Resource Exclusion/Inclusion](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#resource-exclusioninclusion).

## 2. Choose the Right Mechanism for the Question at Hand

| Need | Mechanism to Evaluate |
| --- | --- |
| A field managed by HPA/webhook/other controller | Narrowly scoped `ignoreDifferences` |
| A resource type Argo CD does not need to discover/sync | `resource.exclusions` |
| Argo CD installation managing only a defined set of resource types | `resource.inclusions` |
| Reduce reconciles from frequent updates | Appropriate reconcile optimization settings |
| Restrict what an identity can read/write | Kubernetes RBAC and related permission configs |
| Restrict which resource types an Application can deploy | AppProject along with cluster permissions |
| Keep or delete resources outside desired state | Prune/deletion policies and ownership |

For example, a Deployment has `replicas` controlled by HPA while its image still requires GitOps management. Excluding all Deployments from discovery/sync just to avoid a replicas diff would be far broader than intended.

Conversely, ignoring one field across thousands of objects does not necessarily reduce the cost of listing/watching that entire resource type. Choose the mechanism based on measured goals and required management scope.

## 3. resource.exclusions Lives in System Configuration

Rules are declared in the `data` section of Argo CD's configuration ConfigMap, typically `argocd-cm` in the installation namespace.

Example illustrating a temporary record type managed by a CI controller:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  resource.exclusions: |
    - apiGroups:
        - ci.example.com
      kinds:
        - RunRecord
      clusters:
        - https://lab-api.example.com:6443
```

`ci.example.com/RunRecord` and the URL are hypothetical examples to learn matching rules, not existing CRDs or clusters. A rule takes effect properly only when the real group, kind, and cluster address match.

This configuration must be merged into the authoritative source of `argocd-cm`. Do not apply a minimal ConfigMap verbatim over an active installation with existing keys and rules. If Helm, an Operator, or Git manages the configuration, update the authoritative source rather than editing live and letting the next reconcile overwrite it.

## 4. Each Rule Matches API Group, Kind, and Cluster URL

| Field | Data Used for Matching | Examples |
| --- | --- | --- |
| `apiGroups` | API group, excluding version | `apps`, `batch`, `ci.example.com` |
| `kinds` | Object kind | `Deployment`, `Job`, `RunRecord` |
| `clusters` | Cluster URL used by Argo CD | `https://lab-api.example.com:6443` |

When all three dimensions match, the rule applies. Lists contain accepted patterns; multiple rules expand matchable cases. Configuration supports globs such as `"*"`.

Common pitfalls:

- Group `apps` is not `apiVersion` `apps/v1`.
- Kind `Deployment` differs from the plural resource name `deployments` used in some `kubectl` commands.
- `clusters` matches the URL, not automatically the kubeconfig context, Application name, or cluster display name.
- Exclusions/inclusions here do not have `name` or `namespace` conditions to target a single object.

The `argocd-cm` reference notes that omitting one of the group/kind/cluster dimensions can cause that dimension to match all values. Therefore, specify all dimensions when narrow scope is needed and carefully review any wildcards. [argocd-cm configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

## 5. Core API Group and Globs Must Use Valid YAML

For ConfigMap, Secret, or Pod in the core API group, the group is represented as an empty string:

```yaml
- apiGroups:
    - ""
  kinds:
    - ConfigMap
  clusters:
    - https://lab-api.example.com:6443
```

For wildcards, quote the asterisk:

```yaml
- apiGroups:
    - ci.example.com
  kinds:
    - "*"
  clusters:
    - https://lab-api.example.com:6443
```

The second example is broader: it matches every kind in the CI group on that cluster. Do not use `"*"` when only one kind causes issues without reviewing other types in that group.

ConfigMap `data` holds a YAML string inside a `|` block. Two layers must be valid: the ConfigMap's YAML and the rule list YAML inside the string. A valid outer YAML file does not guarantee the controller can parse the inner rule structure.

Cluster URLs must also match the exact registered address. Differences in endpoint, scheme, or port can prevent a rule from matching as intended.

## 6. resource.inclusions Is an Allow-List for Installation Scope

When not restricted by inclusions, groups/kinds are generally included by default after applying effective exclusions. When you explicitly declare inclusions, you define the selected set.

Example of a lab installation needing only a few types on one cluster:

```yaml
data:
  resource.inclusions: |
    - apiGroups:
        - apps
      kinds:
        - Deployment
        - ReplicaSet
      clusters:
        - https://lab-api.example.com:6443
    - apiGroups:
        - ""
      kinds:
        - Pod
        - Service
        - ConfigMap
      clusters:
        - https://lab-api.example.com:6443
```

This example is not a complete allow-list for all applications. It omits Namespace, Secret, PVC, StatefulSet, Job, RBAC, and custom resources. If Applications require those types, they must be evaluated and added accordingly.

Crucially, clusters that do not match any inclusion do not automatically retain their previous scope. A rule mentioning only `lab` in a multi-cluster Argo CD instance can affect clusters not named at all.

Hence, inclusions fit environments with a well-defined managed catalog, rather than acting as a way to add one small exception while overlooking remaining types and clusters.

## 7. Exclusions Are Subtracted from the Inclusions Set

You can think of the configuration logic as:

```text
Set selected by inclusions
       − types matching exclusions
       = remaining scope configured for monitoring/management
```

This rule remains subject to system conditions such as API discovery, permissions, and version/default exclusions. Inclusion does not force Argo CD to read or sync types it lacks permissions for or does not support. [Inclusions and exclusions relationship](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#resource-exclusioninclusion).

A hypothetical verification table:

| Resource in Lab Cluster | Inclusion Match | Exclusion Match | Outcome Under Both Lists |
| --- | --- | --- | --- |
| `apps/Deployment` | Yes | No | Remains in scope |
| `core/ConfigMap` | Yes | Yes | Excluded |
| `batch/Job` | No | No | Not selected |
| `ci.example.com/RunRecord` | Yes | Yes | Excluded |

Do not claim that adding a new inclusion re-enables a type still matched by an exclusion. When multiple patterns exist, list all matching rules to understand the result rather than reading only the last lines of the file.

## 8. Distinguish Type Filters from Access Permissions

An exclusion does not revoke Kubernetes permissions from Argo CD's identity. If the credential still has read/write access, changing configuration filters does not alter Roles, ClusterRoles, or bindings.

Inclusion also does not grant permissions. A type listed in inclusions whose identity lacks required `list`/`watch`/`apply` permissions will still face system access limits.

When the goal is restricting access, actual Kubernetes RBAC and cluster/project scope must be part of the design. Argo CD also provides `respectRBAC` to adjust behavior based on discovery permissions in supported versions/configs; evaluate that separately rather than inferring it from an exclusion rule. [Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#cluster-rbac).

Similarly, AppProject restrictions on Application deployment intent do not replace API server permissions. A resource group may be allowed by a project yet excluded by system filters, or discovered yet blocked by the project from Application deployment.

## 9. Excluding from Tracking Is Not Deleting or Auto-Handing Over

When adding an exclusion for a type with existing live resources, Kubernetes objects do not disappear just because Argo CD stops tracking them. Nor does another controller automatically assume ownership because of that rule.

Before changing scope, answer:

- Who manages existing objects after they are excluded?
- Does Argo CD still have manifest sources trying to create that type?
- How will excluded-resource errors or warnings be observed?
- Who monitors health, capacity, retention, and incidents for the excluded type?
- If the exclusion is removed later, how will current desired state react?

Do not use exclusion as a guarantee protecting resources from every delete operation. It is not a retention guarantee against namespace deletion, other controllers, external tools, or future configuration changes.

If the goal is simply not to prune a managed resource, evaluate lifecycle policies at the right layer. If the goal is delegating a type completely to an operator, assign ownership and verify that the operator works.

## 10. Rendered Sources and Management Scope Are Two Separate Layers

A Helm chart or Kustomization may still emit an excluded resource. Adding a rule does not edit charts, delete templates, or alter artifact contents in Git.

```text
Chart/Kustomize emits RunRecord
        → source manifests contain object
        → type-management filter excludes RunRecord
        → object is excluded from discovery/sync per configuration
```

Thus, seeing a resource in rendered manifests does not prove Argo CD will manage/sync it. Conversely, not seeing a resource in the application tree does not prove the API server lacks that object.

If an Application needs a resource type to operate yet system config excludes it, fix the source/scope design appropriately. Do not accept an excluded warning and report a complete deployment just because other resources synced.

Resources dynamically created by workloads/operators also differ from resources declared directly in source. Classify roles before deciding to exclude an entire kind system-wide.

## 11. Inspect Configuration and API Inventory Before Writing Rules

Illustrative read commands—adjust context and namespace for your environment:

```bash
kubectl --context management-cluster -n argocd get configmap argocd-cm -o yaml
argocd cluster list
kubectl --context lab-cluster api-resources
```

Use actual cluster config to confirm the URL Argo CD uses; do not use kubeconfig context names as `clusters` patterns. `api-resources` helps identify group, kind, and namespaced scope, but does not measure object counts or list/watch overhead for that type.

To evaluate a high-volume type, gather counts, churn rates, and controller/API server impact using authorized observability tools. Do not exclude a broad API group based solely on occasional UI slowness.

Read existing rules alongside installation defaults and version behavior. Some types are excluded by default or via bundled config; writing a new `resource.exclusions` string can wipe out previous entries if not merged carefully.

## 12. Prepare Reviewable Configuration Changes

A concrete proposal should contain:

```text
Resource types and cluster URLs to include/exclude
Rationale and pre-change observational data
Affected Applications/sources
Before/after rule lists, clearly preserving necessary defaults
Party continuing to manage/observe excluded resources
Verification criteria and rollback plan for scope
```

Edit the authoritative source of `argocd-cm`, such as Argo CD installation chart values, Operator resources, or a self-management repository. Review the rendered installation config to check the final effective value, not just the added values snippet.

There is no single universal restart step across all versions and installation methods in this lesson. Check your installation's config-reload mechanism, caches, and rollout requirements, then verify via status and logs. Do not treat a successful ConfigMap write as proof the controller is already using the new scope.

Specifically, if Argo CD self-manages its own configuration, avoid accidentally excluding ConfigMaps or resource types needed by that self-management loop without a separate plan.

## 13. Exercise: Building a Match Table Without Changing Shared Systems

Assume a test installation manages only the lab cluster and has these requirements:

| Type | Creator | Does Argo CD Need to Manage It? |
| --- | --- | --- |
| `apps/Deployment` | Application Git | Yes |
| `core/Service` | Application Git | Yes |
| `core/ConfigMap` | Application Git | Yes |
| `ci.example.com/RunRecord` | Ephemeral CI controller | No, in this hypothetical design |
| `ci.example.com/Pipeline` | Platform Git | Yes |

Propose an exclusion only for `RunRecord` at the lab URL. Use the rule from Section 3, substituting URL/group/kind from real inventory if practicing against a system with matching APIs.

Demonstrate via a match table that `Pipeline` in the same group is not excluded, `Deployment` stays in scope, and the rule does not apply to other cluster URLs.

Next, test changing `kinds` to `"*"` in your draft and predict the outcome: `Pipeline` also gets matched by the exclusion. You do not need to apply that broad change to see the design flaw.

This lesson does not require installing fake CRDs or excluding ConfigMaps from a shared Argo CD instance. The primary goal is verifying match logic and exact change scope.

## 14. Verifying Changes Applied in a Prepared Test Environment

If an appropriate test instance/cluster is available and the configuration change is approved through your process, apply via the authoritative source and verify:

1. Final `argocd-cm` contains the exact rule, valid YAML structure, and preserves existing rules that must remain.
2. Controllers reloaded configuration per your version's mechanism with no parsing/cache errors.
3. The excluded type is no longer part of Argo CD's expected discovery/sync behavior.
4. Control types such as Deployment/Service or Pipeline continue to be observed and managed properly.
5. Excluded objects remain inspected through the appropriate API or management mechanism.
6. Relevant tracking metrics meet targets, not merely a less cluttered UI.

Example inspecting real objects outside the Argo CD tree, if the hypothetical API exists in the lab:

```bash
kubectl --context lab-cluster get runrecords.ci.example.com -A
```

Run the command only when the group/resource actually exists and permissions allow; check plural resource names against inventory. Having no `RunRecord` in the API differs from having real `RunRecord` objects that Argo CD excludes.

When restoring old rules, review both desired state and automated policies before bringing a type back into scope. Changes accumulated while excluded can create diffs needing review.

## 15. Filter Limitations and Troubleshooting

| Symptom / Need | Appropriate Check or Option |
| --- | --- |
| Rule does not match | API group without version, exact kind, and cluster URL |
| Many Applications lose a resource type | System-wide scope, wildcards, and missing inclusions |
| Want to exclude only one namespace/name | Type-based exclusions/inclusions do not express that scope |
| Want to ignore one controller-managed field | Narrow `ignoreDifferences` and proper sync policy |
| Want to reduce status reconcile events | Targeted ignore-resource-updates mechanism |
| Excluded resource still exists | Exclusion is not deletion or automatic ownership transfer |
| Inclusion does not re-enable resource | Check exclusions, permissions, defaults, and API discovery |
| Source emits resource but it does not sync | Check warnings/system filters and scope design |

In supported versions, `resource.selectors` can filter listed/watched objects by label selector; this is a separate mechanism with conditions and limits to review before use. Do not invent `namespace` or `name` fields inside exclusions assuming the controller understands them. [Filtering resources with a label selector](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#filtering-resources-with-a-label-selector).

Also distinguish skipping certain resource updates for reconcile optimization from excluding an entire group/kind. Both have distinct effects on observation and management. [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

## 16. Self-Check

An Argo CD instance manages both lab and production. To reduce noise from CI records, an operator plans to set inclusions to only `Deployment` for the lab URL, and exclusions to all kinds in the CI group. The CI group also contains `Pipeline` managed by Git. They assume a resource vanishing from the UI means it was deleted and read permissions were revoked.

Fix the design:

1. How does the inclusion above affect unmatched resource types and clusters?
2. How should the exclusion limit kind/cluster to preserve Git-managed `Pipeline`?
3. Why does disappearance from the UI not prove the resource was deleted?
4. What must be configured separately to change Kubernetes permissions?
5. Which excluded and control types must be verified before and after the change?

This lesson is complete when you can explain **which resource types on which clusters are tracked, why that scope was chosen, and who is responsible for excluded types**. Filters then serve evidence-backed management and performance design rather than masking part of the system state.
