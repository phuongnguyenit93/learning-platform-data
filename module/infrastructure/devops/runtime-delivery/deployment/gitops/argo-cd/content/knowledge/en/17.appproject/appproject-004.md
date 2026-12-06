# Allowing or Blocking Namespaced and Cluster-Scoped Resource Types

AppProject allows Argo CD to restrict the object types that Applications in the project can manage. This rule helps separate normal workload deployment permissions from permissions to create broad-scoped resources such as Namespace, ClusterRole, or CustomResourceDefinition.

To write a proper policy, answer three questions in order: which API group does the resource belong to, which Kind, and which scope? Then select the appropriate allow or deny list on the AppProject. A rule with the right name placed into the wrong scope's list does not create the intended restriction.

This lesson explains the four policy fields, how to read outcomes when both allow and deny match, boundaries with Kubernetes RBAC, and then practices allowed and denied cases in a dedicated project.

## 1. Scope is determined by the API type

Kubernetes has namespaced and cluster-scoped resources. Namespaces organize objects with namespaced scope; types like Node or Namespace do not sit inside a namespace. [Kubernetes: Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

| Resource | API group | Scope | Common pitfall |
|---|---|---|---|
| ConfigMap | `""` | Namespaced | Core API group is an empty string |
| Service | `""` | Namespaced | Do not use group `v1` |
| Deployment | `apps` | Namespaced | Kind is `Deployment`, not `deployments` |
| NetworkPolicy | `networking.k8s.io` | Namespaced | Does not belong to the core API group |
| Role, RoleBinding | `rbac.authorization.k8s.io` | Namespaced | Contains RBAC in the name yet is namespaced |
| ClusterRole, ClusterRoleBinding | `rbac.authorization.k8s.io` | Cluster | Distinct from Role and RoleBinding |
| Namespace | `""` | Cluster | The Namespace object itself is cluster-scoped |
| CustomResourceDefinition | `apiextensions.k8s.io` | Cluster | API definition, not every instance of that API |
| StorageClass | `storage.k8s.io` | Cluster | Destination namespace does not restrict this object |

Do not determine scope by whether a file contains a `metadata.namespace` line. A Deployment that omits `namespace` is still namespaced; the namespace may be supplied from the deployment context. Adding `metadata.namespace` to a Namespace manifest does not turn it into a namespaced resource.

Inspect API discovery on the target cluster:

```bash
kubectl --context training-target api-resources --namespaced=true -o wide
kubectl --context training-target api-resources --namespaced=false -o wide
```

Check the API version, namespaced, and kind columns. If discovery permissions are missing or the API is not installed yet, note that limitation rather than guessing scope from the directory name containing the manifest.

### CRD and custom resource are two types requiring separate permissions

For example, a CRD defines `Widget` in the `training.example.com` group. The CRD itself is `apiextensions.k8s.io/CustomResourceDefinition`, cluster-scoped. `Widget` objects created under that API are namespaced or cluster-scoped according to the CRD configuration.

Allowing `Widget` does not mean allowing CRD installation. Allowing CRD installation does not automatically allow every `Widget` either. Check the registered API's scope and write rules for each type to be managed. [Kubernetes: Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/).

## 2. Writing `group` and `kind` correctly

A resource type rule uses the API group and Kind, not the entire `apiVersion`:

```yaml
# Workload manifest
apiVersion: apps/v1
kind: Deployment
```

```yaml
# Rule in AppProject
group: apps
kind: Deployment
```

For the core API:

```yaml
# Workload manifest
apiVersion: v1
kind: ConfigMap
```

```yaml
# Rule in AppProject
group: ""
kind: ConfigMap
```

Common mistakes:

| Wrong rule | Reason |
|---|---|
| `group: apps/v1` | Included the version in `group` |
| `group: v1` for ConfigMap | Core group must be empty |
| `kind: deployments` | Used plural resource name instead of Kind |
| `kind: deployment` | Does not match the `Deployment` Kind casing |
| Blocking Namespace in `namespaceResourceBlacklist` | Placed in the wrong scope |
| Blocking NetworkPolicy with `group: ""` | Wrong group for the current API |

Wildcards must be written as YAML strings:

```yaml
group: "*"
kind: "*"
```

The two wildcards here match any group and kind within the list of the corresponding scope. They do not change scope or grant Kubernetes API permissions.

## 3. The four AppProject policy fields

The API field names still use `Whitelist` and `Blacklist`. In explanations, we refer to them as allowlists and denylists.

| Field | Objects evaluated | Role |
|---|---|---|
| `namespaceResourceWhitelist` | Namespaced types | Restricts the allowed set when using an explicit allowlist |
| `namespaceResourceBlacklist` | Namespaced types | Excludes unmanaged types |
| `clusterResourceWhitelist` | Cluster-scoped types | Defines the allowed set |
| `clusterResourceBlacklist` | Cluster-scoped types | Blocks matching types, even when also permitted by allowlist |

These fields are described in the AppProject examples and official API types. Some versions also support restricting cluster-scoped objects by name; this lesson focuses on group/kind and does not require name-based extensions. Check your environment's CRD and server before using version-dependent fields. [Argo CD: Project specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/), [official sample project manifest](https://github.com/argoproj/argo-cd/blob/stable/docs/operator-manual/project.yaml).

### Cluster-scoped resources: must be allowed and not blocked

Decision model:

```text
Permitted by type
    = matching cluster allowlist rule
      AND no matching cluster denylist rule
```

If the cluster allowlist has no rules, no cluster-scoped types are allowed by that list. Adding only a deny rule does not grant permissions for other cluster types.

Example allowing only Namespace at the resource type layer:

```yaml
spec:
  clusterResourceWhitelist:
    - group: ""
      kind: Namespace
```

This does not allow ClusterRole or CRD. Nor does it restrict Namespace names solely to the Application's destination namespace; Namespace is a cluster-scoped object. If finer restrictions are needed, use version-appropriate mechanisms together with suitable Kubernetes RBAC/admission policies.

### Namespaced resources: watch out for omitted allowlist vs empty list

When the namespace allowlist is omitted, the traditional model allows namespaced types except those blocked by the blacklist. When an explicit allowlist is declared, the resource type must be in the allowed set and not blocked by the denylist.

Do not lump "omitted field" and "explicit empty list" into one rule. In the current source code, a `nil` namespaced allowlist and an explicit empty list are distinguished; an empty list yields no allowed types. Inspect the live configuration after passing through YAML/API tooling rather than assuming from an input template. [AppProject source code: IsGroupKindNamePermitted](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/app_project_types.go).

If you want to clearly express "block all namespaced types", a wildcard deny rule is an easy-to-read illustration:

```yaml
spec:
  namespaceResourceBlacklist:
    - group: "*"
      kind: "*"
```

Do not use this snippet to replace an entire running project. When editing a project, preserve the reviewed fields and management scope.

## 4. Allow and deny both match: deny blocks

Suppose:

```yaml
spec:
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
  namespaceResourceBlacklist:
    - group: ""
      kind: Service
```

Result at the resource type layer:

| Type | Matches allowlist? | Matches denylist? | Result |
|---|---|---|---|
| ConfigMap | Yes | No | Allowed |
| Service | Yes | Yes | Blocked |
| Secret | No | No | Blocked because not in the explicit allowlist |
| Deployment | No | No | Blocked because not in the explicit allowlist |

YAML entry order does not make an allow rule beat a deny rule. Do not put a wildcard deny and then add an explicit allow expecting that allow to act as a higher-priority exception.

Cluster example:

```yaml
spec:
  clusterResourceWhitelist:
    - group: "*"
      kind: "*"
  clusterResourceBlacklist:
    - group: rbac.authorization.k8s.io
      kind: "*"
```

ClusterRole and ClusterRoleBinding are blocked by group, yet the wildcard allow still opens many other types. This example illustrates the logic, not a recommended configuration for a normal application project. A narrow allowlist usually makes it easier to see what capabilities a project has been granted.

## 5. AppProject is one control layer, not a replacement for Kubernetes RBAC

For a deployment operation to execute, multiple layers must be considered:

```mermaid
flowchart LR
    U[User or pipeline] --> R[Application operation permissions in Argo CD]
    R --> P[AppProject: sources, destinations, resource types]
    P --> K[Kubernetes API: credentials and RBAC]
    K --> A[Admission and API validation]
    A --> O[Live objects]
```

Comparison table:

| Mechanism | Question |
|---|---|
| Argo CD RBAC | Can this user sync or modify the Application/project? |
| AppProject resource rules | Are Applications in the project allowed to manage this type? |
| Kubernetes RBAC | Can the credentials used on the target cluster perform the verb on the resource? |
| Admission/API validation | Is the object content accepted under policies and API rules? |

Allowing ConfigMap in a project does not grant Argo CD's service account `create` or `patch` permissions on ConfigMaps. Conversely, credentials with broad Kubernetes permissions do not make a resource type blocked by AppProject valid for that Application. Kubernetes RBAC determines permissions based on principals and corresponding API policies. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

AppProject is also not an admission controller for direct requests to the cluster. Users with independent Kubernetes permissions can call the API outside Argo CD according to their permissions. Enforcing restrictions across all write paths requires designing appropriate permission and admission layers.

### Restricting by Kind does not inspect all Pod spec contents

Allowing Deployment means allowing a manifest with a Pod template. Blocking the Pod type in the project does not stop the Deployment controller from creating Pods owned by a valid Deployment. Similarly, blocking Role does not evaluate all permissions of a service account used by a workload.

Requirements such as forbidding privileged containers, forbidding `hostPath`, or restricting service accounts need suitable content policies at the Kubernetes layer. Resource type lists do not replace that.

### Who can edit the project is also part of the permission model

If a team can expand the allowlist themselves or switch an Application to a broader project, initial restrictions can be changed using the permissions they hold. Permissions to edit an AppProject and the Git source managing it must align with operational goals. Do not let normal Applications manage their own AppProject just because both are namespaced resources.

## 6. Choosing a policy for an application project

One design approach is to start with the workload types actually needed, grant no cluster resources without a clear need, and add types deliberately.

Abbreviated example:

```yaml
spec:
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
  namespaceResourceBlacklist:
    - group: rbac.authorization.k8s.io
      kind: Role
    - group: rbac.authorization.k8s.io
      kind: RoleBinding
  clusterResourceWhitelist: []
```

The list above is only an example, not sufficient for every chart. A chart might render ServiceAccount, Ingress, HPA, or Job; inspect actual outputs rather than opening a wildcard just because the first sync reports a missing type.

Listing ReplicaSet/Pod also relates to resource tree observability. Current documentation notes that the namespaced allowlist can filter child resources displayed in the UI tree; a Deployment may be visible while child nodes are hidden if their types are not allowed. The resources may still exist in the cluster. [Argo CD: Projects, resource permissions](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Do not conclude Pods were deleted simply because they do not appear in the tree. At the same time, adding Pod to the allowlist opens direct management of the Pod type to the Application, not merely changing display appearance. Weigh both observability and the permitted type set.

## 7. Lab: three Applications in a dedicated project

The lab separates three Applications so each result is easy to explain:

1. ConfigMap is allowed.
2. Service is in the allowlist but blocked by the denylist.
3. Namespace is in the cluster allowlist but blocked by the cluster denylist; afterward permitted by a controlled project change.

There are no real workloads or Secrets. Namespace `project-types-lab` is pre-provisioned; Namespace `project-types-extra` does not yet exist and is created only during the allowed phase. Do not use or modify the `default` project or shared projects.

### 7.1. Prepare contexts and repository

The lab uses the cluster hosting Argo CD as the target cluster so the URL `https://kubernetes.default.svc` has a clear meaning. If using a remote cluster, replace with the corresponding registered server URL and verify credentials separately.

Commands use Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
PROJECT=resource-types-lab
TARGET_NAMESPACE=project-types-lab

argocd version --argocd-context "$ARGO_CONTEXT"
kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
kubectl --context "$TARGET_CONTEXT" get namespace project-types-extra
```

The last command must show that Namespace `project-types-extra` does not exist yet. If it already exists, do not adopt it into the lab; pick a dedicated name and update the examples consistently. Practitioners need permissions to manage the lab project and corresponding Applications. Argo CD's credentials on the target cluster must be prepared to distinguish project errors from Kubernetes RBAC errors; do not grant `cluster-admin` just to complete the exercise.

Suggested repository layout:

```text
bootstrap/
  resource-types-project.yaml
  resource-types-applications.yaml
lab/
  project-types-allowed/
    configmap.yaml
  project-types-service-denied/
    service.yaml
  project-types-cluster/
    namespace.yaml
```

Bootstrap manifests sit outside the workload paths. Applications have no automated sync, no ApplicationSet, and no parent Application altering configurations during practice.

### 7.2. Initial project

`bootstrap/resource-types-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: resource-types-lab
  namespace: argocd
spec:
  description: "Observe resource type allow and deny policies in an isolated lab"
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: project-types-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
  namespaceResourceBlacklist:
    - group: ""
      kind: Service
  clusterResourceWhitelist:
    - group: ""
      kind: Namespace
  clusterResourceBlacklist:
    - group: ""
      kind: Namespace
```

Namespace is intentionally placed in both allow and deny to observe precedence. This is an illustrative configuration for the lab project, not a template to copy for every team.

Replace the URL with the actual repository and keep it matching the Applications exactly. Pass the manifest through the lab's Git workflow, then create/update the project via the agreed management path. If using the Kubernetes CLI in the lab:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/resource-types-project.yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject "$PROJECT" -o yaml
```

Read back the live configuration. If the CRD/server rejects a field being used, check the version and schema first; do not drop deny rules just to make the apply command succeed.

### 7.3. Three workload manifests

`lab/project-types-allowed/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: project-types-allowed
  namespace: project-types-lab
  labels:
    training.example.com/lab: project-resource-types
data:
  message: "ConfigMap is allowed by this project"
```

`lab/project-types-service-denied/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: project-types-denied
  namespace: project-types-lab
  labels:
    training.example.com/lab: project-resource-types
spec:
  type: ClusterIP
  selector:
    training.example.com/nonexistent-workload: project-resource-types
  ports:
    - name: example
      port: 8080
      targetPort: 8080
```

The Service is only a policy test object; there is no backing workload and no LoadBalancer required.

`lab/project-types-cluster/namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: project-types-extra
  labels:
    training.example.com/lab: project-resource-types
```

Namespace has no `metadata.namespace`. The Application destination namespace is still `project-types-lab`; the Namespace object to create named `project-types-extra` is cluster-scoped. This makes clear that destination namespace and permission to manage Kind Namespace are not the same restriction.

Commit/push the workload files before syncing. Record the revision used in each observation.

### 7.4. Sample Application and its two counterparts

ConfigMap Application example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: project-types-allowed
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: resource-types-lab
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/project-types-allowed
  destination:
    server: https://kubernetes.default.svc
    namespace: project-types-lab
  syncPolicy: {}
```

Create two additional Applications with the same structure, changing only name/path as in the table:

| Application name | Path |
|---|---|
| `project-types-allowed` | `lab/project-types-allowed` |
| `project-types-service-denied` | `lab/project-types-service-denied` |
| `project-types-cluster` | `lab/project-types-cluster` |

All three use the exact project, repository, and destination from the example. Do not enable `CreateNamespace=true`; the target namespace is already provisioned. Auto-creating a Namespace is a separate resource-type operation subject to policy evaluation, not a way to bypass cluster resource restrictions.

### 7.5. Allowed ConfigMap case

```bash
argocd app get project-types-allowed --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app diff project-types-allowed \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync project-types-allowed \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap project-types-allowed -o yaml
```

Expect the ConfigMap to exist with data matching the revision. If a `Forbidden` error occurs, check credentials/RBAC on the target cluster; the project allowlist does not grant missing API permissions.

`app diff` may return an exit code indicating differences exist; read the output to distinguish expected diff from rendering errors. There is no need to enable prune, force, or replace in the lab.

### 7.6. Service blocked despite being in allowlist

```bash
argocd app sync project-types-service-denied \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app get project-types-service-denied --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get service project-types-denied
```

Expect Argo CD to report that the resource type is not permitted by the project and the Service does not exist. Exact messages/conditions may vary by version; record the reason mentioning the relevant resource/project rather than simply writing "sync failed".

If the Service already existed beforehand or appeared via another source, do not conclude the policy permitted it. Cross-check timestamps, UID, and creation source. The lab must start with an unused resource identity.

### 7.7. Namespace blocked by deny

```bash
argocd app sync project-types-cluster \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app get project-types-cluster --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" get namespace project-types-extra
```

Expect the extra Namespace not to exist yet. It matches the cluster allowlist, yet also matches the cluster denylist. A valid destination namespace does not invalidate the deny rule.

Do not add `metadata.namespace` to the Namespace manifest, do not add `SkipDryRunOnMissingResource`, and do not disable validation to force past the error. This is a policy decision, not a missing API or manifest format error.

### 7.8. Allow Namespace with a narrow edit to the lab project

In the lab project, remove only the Namespace rule from `clusterResourceBlacklist`. Example configuration after the edit:

```yaml
spec:
  clusterResourceWhitelist:
    - group: ""
      kind: Namespace
  clusterResourceBlacklist: []
```

Keep the repository, destinations, namespace allowlist, and Service deny rule intact. Push the change through the lab's Git/workflow, re-apply the AppProject, and inspect the live configuration.

Then refresh and sync only the cluster Application:

```bash
argocd app get project-types-cluster --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app diff project-types-cluster \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync project-types-cluster \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" get namespace project-types-extra -o yaml
```

Expect the Namespace to be created if Kubernetes RBAC and admission also allow it. Service remaining denied does not change. If the Namespace still cannot be created, distinguish an effective project error, a Kubernetes permission error, and an admission error before editing the policy further.

### 7.9. Clean up in the right order

The extra Namespace serves only this exercise and must not receive other workloads. Before cleaning up, confirm no one else's workloads/data are inside it; default objects created by Kubernetes are not a reason to absorb unrelated resources into the lab.

Delete the cluster Application while the project still allows it to manage Namespace:

```bash
argocd app delete project-types-cluster --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Verify the extra Namespace is gone. Then cascade-delete the ConfigMap Application; the blocked Service Application created no resources so finish it according to the confirmed scope. Do not delete the target Namespace `project-types-lab` if it was prepared by another process.

Narrow/delete the lab project only after referencing Applications have been handled. Revoking the resource type before cleanup completes can leave existing resources outside the permitted management scope and make cleanup results harder to explain.

The lab report should include server/CRD versions, before/after project configs, workload revisions, per-case results, and target cluster evidence. Do not just screenshot a `Synced` badge or a single error line.

## 8. Changing policy is not a resource cleanup operation

If a Service already exists and the project later blocks Service, do not assume the Service will vanish on its own. Resource permissions are a policy controlling Argo CD resource management; revoking a permission is not equivalent to a Kubernetes object deletion request.

Consider effects on reconciliation, the resource tree, syncing, and resource cleanup for your version. A narrow edit in an AppProject can affect many Applications using that project. Therefore:

- List affected Applications before tightening policy.
- Render sources to know which types are in use, including hooks and custom resources.
- Decide which resources must be kept, transferred in management, or cleaned up first.
- Test in an isolated project/environment, then roll out within the reviewed scope.
- After changes, inspect both Application status and live inventory.

Do not add wildcards to `default` to quickly fix one Application's error. A new requirement should be evaluated by API type, intended purpose, and related permission layers.

## 9. Diagnose from error to control layer

| Symptom | First check |
|---|---|
| `resource ... is not permitted in project` or similar message | Right AppProject name, group/kind/scope, effective allow/deny rules |
| `Forbidden` from Kubernetes API | Principal/credentials, verb, resource, and namespace on the target cluster |
| Kind/API not found | API discovery, installed CRDs, served versions |
| Deployment created yet Pod missing in UI | Is the project filtering child resources, or is the Pod actually not running? Query the cluster directly |
| Namespace allowed yet target namespace not auto-created | Namespace permissions, project policy, and actual namespace creation settings |
| New rule saved yet behavior unchanged | Live configuration, Git source overwriting, inherited project if used, Application refresh |
| Chart upgrade suddenly blocked | Compare rendered manifests before/after to see if new kinds/groups appeared |
| Role forbidden yet workload still holds high privileges | Service account in use, existing bindings, and Pod spec/admission |

Useful read commands:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject "$PROJECT" -o yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application project-types-cluster -o yaml

kubectl --context "$TARGET_CONTEXT" api-resources -o wide
```

When checking Kubernetes permissions with `kubectl auth can-i`, remember that by default it checks the current `kubectl` credentials. It is not automatically the permission of the Argo CD controller or remote cluster credentials. Use impersonation only when authorized and when you know the exact principal to check; do not extrapolate from your personal account being able to create an object.

## 10. Check your understanding

**1. To block all ClusterRoles, can you put the rule in `namespaceResourceBlacklist`?**

No. ClusterRole is cluster-scoped. You must check cluster resource policy, and also inspect relevant Kubernetes RBAC.

**2. `namespaceResourceWhitelist` includes Service, and the blacklist also includes Service. Does changing YAML order let Service through?**

No. Being allowed requires not matching a deny rule; order does not turn an allow into an exception that overrides deny.

**3. A project allows `group: apps, kind: Deployment`. Does that mean only `apps/v1` Deployments?**

This rule identifies group/kind and contains no version. If version/API content controls are needed for specific requirements, another appropriate mechanism must be used.

**4. The destination namespace is `team-a`. Does that automatically restrict a Namespace manifest to creating only the name `team-a`?**

No. The Namespace object is cluster-scoped. Namespace kind permission and destination restrictions are separate parts.

**5. Should an omitted allowlist and an explicitly empty allowlist always be treated as identical?**

No. Read the exact field semantics, version, and live configuration. For the namespaced allowlist, current source code distinguishes these states.

**6. If a project blocks Pod, is the Deployment controller blocked from creating Pods by that same AppProject?**

Not in the way a cluster-wide admission policy works. AppProject governs the Argo CD Application; Kubernetes policy layers are needed to control workload content and creation behavior.

A clear resource type policy requires the right group, the right Kind, and the right scope, along with an explainable set of allow/deny rules. When verifying, always pair the AppProject decision with actual Kubernetes permissions and live resources to see which layer permitted or denied the operation.