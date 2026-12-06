# Restricting Destinations by Cluster and Namespace

A namespace name alone is not enough to identify where an application is deployed. `catalog-staging` on a test cluster is different from a namespace with the same name on a production cluster. In an AppProject, a destination must be reviewed as **a cluster and namespace pair**.

Restricting the right pair helps application teams release within agreed boundaries. It also helps distinguish policy errors from connectivity errors, Kubernetes permission issues, or unprovisioned namespaces.

This lesson belongs to the **AppProject** chapter of the **DEVOPS_ARGO_CD** module, focusing on destination declarations, reading allow/deny rules, namespaces in manifests, and verifying allowed or denied cases.

## 1. Separate the Application destination from the AppProject policy

The Application states where it wants to deploy:

```yaml
spec:
  project: catalog-staging
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
```

The AppProject states where deployment is permitted:

```yaml
spec:
  destinations:
    - server: https://kubernetes.default.svc
      namespace: catalog-staging
```

The two configurations serve two different questions:

| Object | Question |
|---|---|
| Application | Which cluster/namespace does this application reconciliation target? |
| AppProject | Which clusters/namespaces lie within the permitted scope? |

An Application is not permitted to pick a target outside the policy just because it declares a schema-valid destination. Conversely, a project permitting a destination does not mean every Application automatically deploys to it.

### The namespace containing the Application is a separate axis

```yaml
metadata:
  name: catalog-api-staging
  namespace: argocd
```

The `argocd` namespace above is where the Application CR resides in the example. It does not become the workload namespace, nor does it override `spec.destination.namespace`.

When reviewing, clearly record the control plane/Application namespace and the application resource namespace. Having the same name in one environment does not merge these two roles into one.

## 2. Each entry permits one pair, not an arbitrary Cartesian product

Example of a project with two destinations:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging
    - server: https://production-api.example.com:6443
      namespace: catalog-production
```

Read row by row pairing cluster with namespace:

| Cluster | Namespace | Permitted by the two entries above? |
|---|---|---|
| staging-api | catalog-staging | Yes |
| production-api | catalog-production | Yes |
| staging-api | catalog-production | No |
| production-api | catalog-staging | No |

Two servers and two namespaces in YAML do not create four permitted combinations. Each destination must match a suitable entry, and must also be evaluated against deny rules and other effective configurations.

Destination rules and allow/deny logic are described in [Projects — Managing Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#managing-projects).

### When should you split the project instead of adding a destination?

If production has different trusted sources or different sync operators than staging, adding production to the same project can expand responsibilities beyond intent. Consider a dedicated project for production with corresponding roles.

If multiple destinations genuinely share the same responsibility, keeping one project can still fit. Base the decision on permissions and operational workflows, not solely on cluster count.

## 3. Identify the right cluster before writing the policy

In an Application, a cluster can be specified by server or by registered cluster name. Example selecting server:

```yaml
destination:
  server: https://staging-api.example.com:6443
  namespace: catalog-staging
```

Or selecting the corresponding registered name:

```yaml
destination:
  name: staging-eu
  namespace: catalog-staging
```

Choose one way to identify the cluster for an Application; do not fill in both `server` and `name` as two independent requirements. See destination structure in the [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Do not confuse cluster names with kube-contexts

| Value | Role |
|---|---|
| Cluster name in Argo CD | Cluster identity registered/looked up by Argo CD |
| Cluster server URL | Kubernetes API endpoint in the target configuration |
| Local kube-context | How `kubectl` on the operator's machine selects cluster/user/namespace |
| Argo CD CLI context | How the CLI selects the Argo CD server endpoint |

These values may be named similarly for convenience, but they do not substitute for each other.

Specifically, `--server` on the Argo CD CLI selects the Argo CD server in that command context; do not take it as proof that `spec.destination.server` points to the right Kubernetes API.

### Read the inventory with targeted commands

```bash
argocd cluster list
argocd cluster list -o json
```

Verify the server, name, registration scope, and connection status of clusters the reader is authorized to view. The `list` command and output formats are described in [argocd cluster list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_list/).

Use the actual URL from the inventory rather than typing a seemingly equivalent hostname. Two endpoints or aliases must be verified against the registration config, not inferred from pointing to the same network infrastructure.

### Server and name in AppProject

The current project specification allows identifying clusters by `server`, `name`, or corresponding fields in `destination`. Current matching code checks `server` **or** `name` for the cluster part; adding both does not turn it into a requirement that both match simultaneously. [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/), [Destination matching implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/app_project_types.go).

This lesson uses `server` in policies to make destination pair matching clear. If using `name`, verify support and matching behavior for your exact API/CLI version; do not mix both expressions to create a restriction that exists only by assumption.

## 4. Start from explicit targets before opening wildcards

An easy-to-review policy:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-api-staging
    - server: https://staging-api.example.com:6443
      namespace: catalog-worker-staging
```

If the organization consistently manages a range of namespaces, globbing may be considered:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging-*
```

Operational meaning depends on which namespaces match the name. Naming conventions must tie into actual namespace provisioning and ownership processes.

| Pattern | Scope to review |
|---|---|
| catalog-staging-api | One specific namespace |
| catalog-staging-* | Namespaces matching the prefix |
| catalog-* | Could include other Catalog environments/responsibilities |
| * | Every namespace in the matched cluster portion |

A pattern does not prove who owns a namespace. If a production namespace also matches `catalog-*`, the pattern string does not know it is production to exclude it.

### Two wildcards open two dimensions

```yaml
spec:
  destinations:
    - server: "*"
      namespace: "*"
```

This scope is very broad. A deny exception for a few namespaces does not make it equivalent to a small allow-list, because new clusters/namespaces appearing later will still be evaluated under that policy.

Use a broad scope only when it matches assigned responsibilities. Do not add a temporary wildcard to work around an unclassified error and then forget to revoke it.

## 5. Use deny to express clear exceptions

Example permitting a group of staging namespaces while excluding one reserved namespace:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging-*
    - server: https://staging-api.example.com:6443
      namespace: "!catalog-staging-reserved"
```

Verification table for the example policy:

| Cluster | Namespace | Expected |
|---|---|---|
| staging-api | catalog-staging-api | Allowed |
| staging-api | catalog-staging-reserved | Denied |
| staging-api | billing-staging-api | Denied because outside the allowed portion |
| production-api | catalog-staging-api | Denied because the cluster is not allowed |

Use the `!` prefix on deny rules per supported syntax; quote strings in YAML. Do not write a deny-only list and assume it is a complete allow-list design.

### Deny is not overridden by placing an allow below it

Do not read the list like a firewall where encountering a final allow line wins. The requirement is to have a matching allow rule and no matching deny rule applied.

A namespace deny rule needs the cluster part properly scoped. To block a namespace only on the staging cluster, express that cluster; a deny with a wildcard server can affect more clusters than intended.

Do not use `!*` as a way to create a policy allowing nothing. To close a scope, use supported configurations and verify effective state instead of crafting a pattern considered invalid by documentation.

### Keep exceptions few enough to understand

A small allow-list is usually easier to audit than many wildcard rules interleaved with negations. If it takes too long to explain why a pair is permitted, consider splitting the project or switching to more explicit entries.

Deny changes should include both allowed and blocked test cases. Testing only a successful case can miss scope that expanded unintentionally.

## 6. The namespace in the manifest is where resources are sent

For example, an Application has destination namespace `catalog-staging`, but the manifest contains:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: shared-services
data:
  mode: staging
```

Do not assume Argo CD will automatically rewrite the namespace above to `catalog-staging`. The destination field provides a default namespace for namespaced resources that do not declare one; namespaces explicitly present in manifests must be inspected separately.

The current controller checks the namespace of namespaced resources against the destination policy when evaluating sync permissions. [Sync permission validation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

### Why reviewing only the Application is not enough

A source can render multiple namespaces. Helm values, Kustomize namespace transformers, or raw manifests can make the final namespace differ from what a reviewer sees in an input file.

Use an inventory table of **rendered outputs**:

| Group/kind | Name | Rendered namespace | Target cluster |
|---|---|---|---|
| ConfigMap | catalog-settings | catalog-staging | staging-api |
| apps/Deployment | catalog-api | catalog-staging | staging-api |
| Service | internal-api | shared-services | staging-api |

The third row must be explained with separate permissions and ownership. Do not open all of `shared-services` in the project just because a chart defaults to that namespace.

### Multi-namespace Applications

If an Application truly needs multiple namespaces on the same cluster, the project must permit the corresponding pairs and manifests must reflect them intentionally.

Clarify the team responsible for each namespace and the impact of modifying/deleting the Application. Being permitted to deploy to multiple locations does not guarantee the lifecycle of all consumers in those locations has been designed.

## 7. Destinations do not replace policies for cluster-scoped resources

Namespace, CRD, ClusterRole, or other cluster-scoped resource types do not live inside a workload namespace the same way a ConfigMap lives inside a namespace.

A specific destination namespace does not restrict the names of cluster-scoped resources an Application can declare. Resource kind policies and corresponding supporting constraints must be checked.

Example of a lab project using only ConfigMap:

```yaml
spec:
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

This design separates deploying namespaced workloads from the responsibility of provisioning Namespaces or CRDs. The target namespace is pre-provisioned in the lab.

### Creating a namespace is a separate decision

`CreateNamespace=true` is a sync option for provisioning the target namespace via Argo CD's mechanism. It is not a way to bypass project destinations or grant extra Kubernetes permissions to the controller. See the option behavior at [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

If the source also contains a Namespace manifest, ownership, resource policy, and data inside that namespace upon deletion must also be reviewed. Do not open all cluster resources just to push a one-off namespace creation past an error.

## 8. Effective scope can come from multiple configuration sources

Reading `spec.destinations` is necessary, but may not be sufficient in a system using advanced features.

### Project-scoped clusters

Current documentation describes that a cluster attached to a project can implicitly add destinations during evaluation. If `namespaces` is not restricted on that cluster config, the added scope may be equivalent to all namespaces on that cluster.

These effective entries do not necessarily appear in the spec or UI like directly written entries. Related cluster configurations must be inspected when evaluating scope. [Project scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

Example investigation scenario:

```text
The AppProject file lists only catalog-staging
Yet the cluster is attached to the project with no namespaces restriction
The operator must inspect the scope added during evaluation
```

Do not claim "only one namespace" from the first file alone.

### permitOnlyProjectScopedClusters

The following option restricts cluster usage to the project-scoped range under that mechanism:

```yaml
spec:
  permitOnlyProjectScopedClusters: true
```

It does not mean "only allow the namespaces written in this file" and does not create a small namespace list on its own. You must understand destination matching, project-attached clusters, and the cluster's namespace configuration together.

### Global projects and policy-owning sources

If global projects or inherited policies exist, read the effective configuration of the running version. If the AppProject is generated by Helm, Kustomize, or a management application, fix that owning source.

A live patch not persisted in the source may be reverted. Conversely, an unapplied commit is not proof the controller is already using the new policy.

## 9. Permitting a destination does not guarantee the operation will succeed

Separate the verification layers to avoid opening permissions for the wrong cause:

| Layer | Question |
|---|---|
| Cluster registration | Does Argo CD know and resolve the target cluster? |
| Destination policy | Does the cluster–namespace pair fall within the effective scope? |
| Resource policy | Are the rendered resource types permitted? |
| Argo CD RBAC | Does the user or automation have permission to request the operation? |
| Kubernetes authorization | Does the executing identity have the required API permissions? |
| Admission/API | Is the resource content accepted? |
| Environment state | Are the required namespace, APIs, or controllers ready? |

Cluster management is a separate configuration area from project policies. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

A `Forbidden` error from the API does not prove a destination entry is missing. A non-existent namespace does not prove a server wildcard is needed. A credential error is not solved by permitting all namespaces.

### Control plane namespace must be identified separately

A destination opened to the namespace where Argo CD is installed can give an application the ability to modify components governing the delivery system. The declarative setup documentation treats projects able to deploy into the Argo CD namespace as administrative-level scope. [Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Do not include the control plane namespace in product patterns simply because its name happens to match a convention or because a chart asks to create config there.

## 10. Lab: verify destination with a ConfigMap

The lab does not need production or multiple clusters to observe namespace restrictions. Preparation:

- Argo CD in the `argocd` namespace on the lab cluster.
- Kube-context `workload-lab` verified for this cluster.
- Namespace `destination-lab-a` pre-provisioned; denial test scopes also use only lab namespace names.
- Lab repository reachable from Argo CD.
- Dedicated project receiving no unintended extra destinations from global/project-scoped clusters.

Applications in this exercise do not enable automated sync. The goal is to inspect each case without creating resources outside the permitted scope.

### 10.1. Project permitting exactly one pair

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: destination-lab
  namespace: argocd
spec:
  description: Verify target cluster and namespace pair
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: destination-lab-a
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace the repository with a real address. Create the project via the lab workflow and read back the configuration:

```bash
argocd proj get destination-lab
kubectl --context workload-lab get appproject destination-lab -n argocd -o yaml
```

If the control plane is on a different cluster, the `kubectl` command reading the AppProject must point to the corresponding control plane cluster. In the current lab assumption, both are on the same cluster.

### 10.2. Manifest without a declared namespace

Place in path `labs/destination-policy`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: destination-demo
data:
  purpose: destination-policy-lab
```

Omit `metadata.namespace` in this source to observe use of the destination namespace. Verify the object name is not already managed by another source in the lab namespace.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: destination-demo
  namespace: argocd
spec:
  project: destination-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/destination-policy
  destination:
    server: https://kubernetes.default.svc
    namespace: destination-lab-a
```

Commit/push the source, create the Application through the proper process, review, then sync:

```bash
argocd app get destination-demo --refresh
argocd app diff destination-demo
argocd app sync destination-demo
kubectl --context workload-lab get configmap destination-demo -n destination-lab-a -o yaml
```

Record the actual namespace, UID, relevant tracking metadata, and operation result.

### 10.3. Select a namespace not in the allow-list

Change only the destination namespace of the lab Application to `destination-lab-b` in the Application-owning source. Do not edit the policy to add this namespace.

Refresh and read the condition/message:

```bash
argocd app get destination-demo --refresh
kubectl --context workload-lab get application destination-demo -n argocd -o yaml
```

The expectation is that the destination pair is not permitted by the project. There is no need to force a deployment operation into the denied namespace to prove the policy error.

Restore the Application to `destination-lab-a` and confirm the configuration is valid again. Changing the destination is not a plan for migrating old ConfigMaps; anything already deployed still needs to be observed according to its actual lifecycle.

### 10.4. Valid destination but manifest targets another namespace

Keep the Application destination as `destination-lab-a`. Edit the ConfigMap in the source:

```yaml
metadata:
  name: destination-demo
  namespace: destination-lab-b
```

Commit/push, read the rendered manifest, and review the diff. Within the prepared lab scope, request a sync to observe resource namespace checking; **do not enable prune** for this test.

Record the appropriate resource result/message and verify no new ConfigMap was created in the out-of-policy namespace by that operation. Keeping prune off avoids turning a policy test into a cleanup operation on the previously deployed object.

If `lab-b` has not been provisioned, an API error about the namespace is also data to distinguish. Evidence for destination policy must come from the corresponding permission/scope check message, not merely from not seeing the object.

Restore the source ConfigMap without a namespace as before, commit/push, and reconcile the Application again. Keep the test trace instead of switching to broad credentials to bypass checks.

### 10.5. Open a prefix and add an intentional exception

Once the baseline is restored, update the lab AppProject source:

```yaml
spec:
  destinations:
    - server: https://kubernetes.default.svc
      namespace: destination-lab-*
    - server: https://kubernetes.default.svc
      namespace: "!destination-lab-blocked"
```

Keep other source/resource policies unchanged. Apply and read back the live project before testing.

Prepare the policy verification table:

| Namespace | Expectation in lab cluster |
|---|---|
| destination-lab-a | Allowed |
| destination-lab-b | Allowed by prefix, if other conditions match |
| destination-lab-blocked | Denied due to exception |
| unrelated-lab | Denied because outside allow-list |

Use controlled Application changes, one destination at a time, to inspect the corresponding validation. Do not sync to multiple namespaces just to create illustrative objects. The ability to select a destination and the ability to deploy successfully must be recorded separately.

At the end, restore the lab Application and policy to the chosen state. Clean up only practice resources according to recorded ownership; do not assume pre-provisioned namespaces can be deleted.

## 11. Verify multiple clusters with a matrix before acting

When two registered and permitted lab clusters are available, expand the test matrix across both dimensions:

| Cluster | Namespace | Expected reason |
|---|---|---|
| lab-east | catalog-staging | Matching entry permitting the exact pair |
| lab-west | catalog-staging | No entry permitting this cluster |
| lab-east | billing-staging | Namespace out of scope |
| lab-west | billing-staging | No matching pair |

Do not register production clusters or issue new credentials just to complete a policy exercise. The matrix is still valuable for reviewing configurations; runtime verification requires a prepared environment and permissions.

### What to record when a pair is unexpectedly allowed

```text
Application and project:
Resolved cluster: name + server:
Target namespace or resource namespace:
Directly matching allow entries:
Related deny entries:
Project-scoped cluster/namespaces:
Global policy or inherited sources:
Version and actual message:
```

Do not assume a matching bug just because the first source file has few entries. Locate all parts contributing to the effective policy before editing the scope.

## 12. Manage destination changes through a declarative source

When a team needs a new namespace, the request should specify the cluster–namespace pair, application source, resource types, and responsible owner. Adding a destination changes deployment permissions for Applications using that project.

A reviewable sequence:

1. Inventory Applications currently belonging to the project and the targets they use.
2. Inspect effective source policies and related cluster configurations.
3. State pairs to add/remove along with examples that must be allowed and must be denied.
4. Edit the AppProject source with the smallest scope meeting the agreed need.
5. Read back the live project, verify Applications, and check relevant operation results.
6. Record responsibility for resources already deployed at old or new targets.

### CLI commands and management sources must align

The current CLI syntax to add a destination is:

```bash
argocd proj add-destination catalog-staging https://staging-api.example.com:6443 catalog-staging
```

If using a cluster name where supported by the version, the CLI has a corresponding option; see [argocd proj add-destination](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_add-destination/).

This is an example configuration command, not an instruction to patch live when the project is managed by another GitOps source. In that case, changing the source and reading back effective state is the sustainable path for maintaining policies.

### Removing a destination is not deleting assets

When removing a pair from a project, deployed resources do not automatically turn into a complete cleanup plan. Subsequent operations or observability may be affected by the new scope.

Plan handover/cleanup separately, covering data, consumers, and remaining management capabilities. Do not use a policy change to replace an unprepared namespace or cluster migration.

### Changing an Application's destination is not data migration

An Application targeting a new cluster or namespace can create a set of resources in the new location from source. It does not automatically move PVs, credentials, DNS, or all consumers from the old location.

Before changing, identify resource identities in both places, whether old copies should be kept or reclaimed, and the recovery plan. Avoid combining destination changes with enabling prune before thoroughly reviewing the impact.

## 13. Investigate destination errors by evidence

| Observation | First check |
|---|---|
| Destination not permitted | Do the resolved server/name and namespace match the effective policy? |
| Application uses name yet policy looks wrong | Which server does that name resolve to, and how does this version handle matching? |
| Same namespace name yet one cluster blocked | Does an entry permit that specific cluster? |
| App destination valid yet ConfigMap blocked | What is the rendered namespace of the resource itself? |
| Pattern permits more broadly than intended | Which namespaces/clusters does the glob match, and is there implicit scope? |
| Namespace not found | Has the namespace been provisioned or is a creation mechanism set up? |
| Forbidden from Kubernetes API | Do execution credentials have permissions on that namespace/resource? |
| Cluster connection error | Endpoint, credentials, and cluster registration status |
| Policy edited then reverted | Which Helm/Kustomize/operator/GitOps source is reconciling? |
| Project narrowed then old assets unmanageable | Were lifecycle plans and scope for subsequent operations reviewed? |

When reading results, tie them to the same Argo CD instance, the same target cluster, and the same point in time. A kube-context pointing to another cluster can make commands checking resource existence lead to wrong conclusions.

Do not fix errors by opening `server: "*"` and `namespace: "*"` before knowing which layer rejected the operation. The goal of investigation is to identify the misconfiguration or true permission need, then fix the corresponding source.

## 14. Expected outcomes

You should be able to read a destination as a cluster–namespace pair, explain allow/deny outcomes for specific pairs, and inspect the final namespace of resources after rendering.

A good policy has a clear scope, a stable management source, and test cases verifying both allowed and blocked scenarios. Combined with cluster inventories, execution permissions, and resource lifecycle plans, destination restrictions become a reviewable operational boundary in GitOps.