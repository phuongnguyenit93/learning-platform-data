# When You Need ClusterRole and ClusterRoleBinding

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, enabling discovery or Configuration Watcher often raises the question: does the application need cluster-wide permissions? The answer depends on the resources and scope of requests the client actually sends, not on whether the application runs inside Kubernetes.

A distinction to make upfront: **needing a ClusterRole does not mean needing a ClusterRoleBinding**. You can define a shared ClusterRole and grant permissions individually in each namespace using RoleBindings.

This lesson builds two options for a ConfigMap-observing process: reading only two selected namespaces, or reading across the entire cluster. Through this, you will know when to expand scope and how to prove out-of-scope permissions remain denied.

After this lesson, you will be able to:

- Distinguish the scope of Role, ClusterRole, RoleBinding, and ClusterRoleBinding.
- Choose a binding based on request type and resource scope.
- Reuse a ClusterRole while preserving namespace-level boundaries.
- Recognize permission needs arising when enabling multi-namespace discovery or configuration watching.
- Verify permissions with both allowed and denied tests.

## 1. Separate Rule Definitions from Permission Grants

Role and ClusterRole describe **what can be done**. RoleBinding and ClusterRoleBinding attach that rule set to **whom**, within the corresponding scope.

| RBAC Resource | Namespaced? | Purpose |
| --- | --- | --- |
| `Role` | Yes | Defines permissions within a single namespace |
| `ClusterRole` | No | Defines a reusable permission set or permissions requiring cluster scope |
| `RoleBinding` | Yes | Grants permissions within the namespace containing the binding |
| `ClusterRoleBinding` | No | Grants the ClusterRole's permissions at cluster scope |

A Role is a namespaced resource, while a ClusterRole is managed at cluster scope. Merely creating either object does not grant permissions to a workload; an appropriate binding is required. [Kubernetes: Role](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-v1/), [Kubernetes: ClusterRole](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-v1/).

Important combinations:

| Rule Set | Binding | Result |
| --- | --- | --- |
| Role | RoleBinding in the same namespace | Permissions in that namespace |
| ClusterRole | RoleBinding | Namespaced resource permissions within the binding's namespace |
| ClusterRole | ClusterRoleBinding | Permissions per the rules at cluster scope |
| Role | ClusterRoleBinding | Invalid |

A RoleBinding takes effect only within its own namespace, even when referencing a ClusterRole. It cannot reference a Role in another namespace. [Kubernetes: RoleBinding](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/).

A ClusterRoleBinding references only a ClusterRole. It has no namespace to serve as a grant boundary. The namespace in a ServiceAccount subject identifies the recipient identity; it does not turn the binding into permissions scoped to that namespace. [Kubernetes: ClusterRoleBinding](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-binding-v1/).

For example, the following subject is always the same identity:

```yaml
subjects:
  - kind: ServiceAccount
    name: config-observer
    namespace: rbac-control
```

That identity can be granted permissions in `orders-lab`, `payments-lab`, or cluster-wide depending on the binding. Where the ServiceAccount exists does not determine where it is allowed to read data.

## 2. When Is Each Option Needed?

Start with a concrete requirement and compare:

| Requirement | Option to Consider |
| --- | --- |
| Application reads configuration only in its own namespace | Role and RoleBinding |
| Multiple namespaces need the same permission set | Shared ClusterRole, RoleBinding in each namespace |
| One process needs to read two fixed namespaces | ClusterRole and two RoleBindings, if the client sends per-namespace requests |
| Controller responsible for reading every namespace, including future namespaces | ClusterRole and ClusterRoleBinding |
| Process needs to read non-namespaced resources such as Nodes | ClusterRole and ClusterRoleBinding with specific rules |
| Client needs to access non-resource URLs of the API server | ClusterRole and ClusterRoleBinding for the required URLs |
| Application only calls Services via DNS and reads mounted config files | Evaluate whether Kubernetes API read permissions are unnecessary |

Reading cluster-scoped resources or non-resource URLs cannot be solved with a namespaced RoleBinding. ClusterRole supports those rule types. [Kubernetes: Role and ClusterRole](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#role-and-clusterrole).

"Needed" here means an established business and technical requirement. A `403` error caused by mistakenly enabling `all-namespaces` is not proof that the application should have cluster-wide permissions. The right choice may be narrowing the client configuration.

## 3. Multiple Namespaces Differ from One All-Namespaces Request

Suppose `config-observer` should only read `orders-lab` and `payments-lab`.

Two separate requests look like:

```http
GET /api/v1/namespaces/orders-lab/configmaps
GET /api/v1/namespaces/payments-lab/configmaps
```

A single request listing ConfigMaps across all namespaces looks like:

```http
GET /api/v1/configmaps
```

Namespace is a request attribute evaluated by the authorization system. A cluster-wide request carries no namespace for a single-namespace RoleBinding to match. [Kubernetes: Request attributes used in authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/#request-attributes-used-in-authorization).

Therefore, two RoleBindings for two namespaces do not make the third request "return only the permitted subset". Kubernetes RBAC does not automatically filter a cluster-wide list down to results matching the caller's RoleBindings.

```mermaid
flowchart TD
    SA["ServiceAccount rbac-control/config-observer"] --> R1["RoleBinding in orders-lab"]
    SA --> R2["RoleBinding in payments-lab"]
    CR["ClusterRole to read ConfigMaps"] --> R1
    CR --> R2
    R1 --> O["Read ConfigMaps of orders-lab"]
    R2 --> P["Read ConfigMaps of payments-lab"]
    SA -. "Not granted in this option" .-> A["List ConfigMaps cluster-wide"]
```

To find which resource types are namespaced, you can run:

```powershell
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
```

ConfigMap, Secret, Pod, and Service are examples of namespaced resources; Node and Namespace are examples of non-namespaced resources. Distinguish the `Namespace` object from resources contained inside a namespace. [Kubernetes: Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

If a client is pre-configured with a list of two namespaces, it typically does not need `list namespaces` permission just to use those names. However, if the client actually calls the API to list Namespaces to discover its scope dynamically, that request must be evaluated separately.

## 4. Mapping to Spring Cloud Kubernetes

### 4.1. DiscoveryClient and Spring Cloud LoadBalancer

DiscoveryClient supports selecting the current namespace, a list of namespaces, or all namespaces. With a direct Kubernetes client, enabling `spring.cloud.kubernetes.discovery.all-namespaces=true` can lead to cluster-wide read permission requirements. If using HTTP DiscoveryClient, examine the permissions of DiscoveryServer, which actually calls the Kubernetes API. [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Example restricted configuration:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - orders-lab
          - payments-lab
```

Identify the exact client and the resources it uses: Service, Endpoints, Pod, or EndpointSlice according to features and version. Do not grant all of them just because a sample deployment includes them.

Spring Cloud LoadBalancer selects instances from the configured list source. Using LoadBalancer does not inherently require reading Nodes or managing cluster-level resources. If the instance source goes through another discovery component, evaluate permissions at the component executing Kubernetes requests.

### 4.2. Configuration Watcher

The scope of configuration sources watched by the watcher and the scope of instances receiving notifications are two choices to inspect separately. In current Configuration Watcher documentation, the source namespace list is configured via `spring.cloud.kubernetes.reload.namespaces`. [Spring Cloud Kubernetes: Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Example source configuration snippet:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        namespaces:
          - orders-lab
          - payments-lab
      secrets:
        enabled: false
```

This is only the scope-related configuration snippet, not a full watcher Deployment. Check against your image version, notification mechanism, and enabled features before merging into a deployment.

A watcher that needs to read ConfigMaps in two namespaces does not by default need cluster-wide Secret read access. If the watcher locates instances via discovery, add the corresponding discovery permissions and namespaces. If leader election is also used, permissions for the lock object must be determined separately.

Granting Kubernetes API permissions also does not automatically allow calling the application's `/actuator/refresh`. That endpoint belongs to the application server and is governed by its own HTTP authentication configuration and network path.

## 5. Lab A: Using a ClusterRole While Restricting to Two Namespaces

### 5.1. Goal and Prerequisites

The lab focuses on verifying RBAC scope without deploying a full watcher yet.

Design:

| Component | Value |
| --- | --- |
| Identity namespace | `rbac-control` |
| ServiceAccount | `config-observer` |
| Readable namespaces | `orders-lab`, `payments-lab` |
| Control namespace | `outsider-lab` |
| Permitted resource | `configmaps` |
| Permitted verbs | `get`, `list`, `watch` |
| Disallowed scope | Outside those two namespaces, Secrets, Nodes, and writing config |

You need a lab cluster with RBAC and `kubectl` pointing to the right context. The operator applying manifests must be allowed to create the corresponding RBAC resources; the user running impersonation tests must be allowed to impersonate the identity and groups.

### 5.2. Manifests

Save the following illustrative content as `observer-scope-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: rbac-control
---
apiVersion: v1
kind: Namespace
metadata:
  name: orders-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: payments-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: outsider-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-observer
  namespace: rbac-control
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: sck-configmap-observer
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sck-configmap-observer
  namespace: orders-lab
subjects:
  - kind: ServiceAccount
    name: config-observer
    namespace: rbac-control
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: sck-configmap-observer
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sck-configmap-observer
  namespace: payments-lab
subjects:
  - kind: ServiceAccount
    name: config-observer
    namespace: rbac-control
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: sck-configmap-observer
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: orders-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  demo.message: "orders-r1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: payments-runtime
  namespace: payments-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  demo.message: "payments-r1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: outsider-runtime
  namespace: outsider-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  demo.message: "outsider-r1"
```

Apply using the deployment identity:

```powershell
kubectl apply -f observer-scope-lab.yaml
kubectl get clusterrole sck-configmap-observer
kubectl describe rolebinding sck-configmap-observer -n orders-lab
kubectl describe rolebinding sck-configmap-observer -n payments-lab
```

A ClusterRole has no `metadata.namespace`. The two RoleBindings have different namespaces yet reference the same ClusterRole and the same ServiceAccount.

The lab creates no Pods so it does not need mounted tokens. When using this ServiceAccount for a real watcher, attach `serviceAccountName: config-observer` on the Pod template and provide appropriate in-cluster credentials. Disabling automount does not strip the identity's RBAC permissions; the tests below use impersonation.

## 6. Verify the Restricted Option Using Impersonation

### 6.1. Prepare Impersonation

In PowerShell:

```powershell
$observerIdentity = 'system:serviceaccount:rbac-control:config-observer'
$observerGroups = @(
    '--as-group=system:authenticated'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:rbac-control'
)
```

The groups are included in the tests to account for bindings granted via groups. The tester's account must have permission to impersonate those values. An error denying impersonation is an error in test setup, not a permission result for `config-observer`. [Kubernetes: User impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation).

### 6.2. Verify Both Allowed and Denied Permissions

```powershell
kubectl auth can-i get configmaps/orders-runtime -n orders-lab --as=$observerIdentity @observerGroups
kubectl auth can-i list configmaps -n orders-lab --as=$observerIdentity @observerGroups
kubectl auth can-i watch configmaps -n payments-lab --as=$observerIdentity @observerGroups
kubectl auth can-i list configmaps -n outsider-lab --as=$observerIdentity @observerGroups
kubectl auth can-i list configmaps -n rbac-control --as=$observerIdentity @observerGroups
kubectl auth can-i list configmaps --all-namespaces --as=$observerIdentity @observerGroups
kubectl auth can-i list secrets -n orders-lab --as=$observerIdentity @observerGroups
kubectl auth can-i patch configmaps/orders-runtime -n orders-lab --as=$observerIdentity @observerGroups
kubectl auth can-i list nodes --as=$observerIdentity @observerGroups
kubectl auth can-i list namespaces --as=$observerIdentity @observerGroups
```

Expected results in order:

```text
yes
yes
yes
no
no
no
no
no
no
no
```

`kubectl auth can-i` checks an action at the authorization layer. To ask about a request across all namespaces, use `--all-namespaces` instead of checking individual namespaces and inferring cluster-wide permission. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Two noteworthy results in the lab:

- The ServiceAccount resides in `rbac-control`, yet cannot read ConfigMaps there because no binding grants it there.
- Having permissions in two namespaces still does not allow `list configmaps --all-namespaces`.

### 6.3. Send Real Read Requests

```powershell
kubectl get configmaps -n orders-lab -o name --as=$observerIdentity @observerGroups
kubectl get configmaps -n payments-lab -o name --as=$observerIdentity @observerGroups
kubectl get configmaps -n outsider-lab -o name --as=$observerIdentity @observerGroups
kubectl get configmaps --all-namespaces -o name --as=$observerIdentity @observerGroups
```

The first two commands succeed; the last two must be denied if no extra permissions exist outside the manifests.

This check verifies authorization for the impersonated identity and the submitted requests. It does not yet test Pod tokens, watcher network connectivity, HTTP/Bus notifications, or whether applications applied the new configuration.

If using `--watch` to test an actual watch session, also verify establishing a new connection after permission changes. Data already read into a cache is not purged just because a binding was revoked.

## 7. Lab B: When ClusterRoleBinding Is Truly Needed

Suppose the platform team runs a central controller tasked with watching ConfigMaps across the entire cluster, including namespaces created after the controller is deployed. This is a different contract from Lab A.

For a clear comparison, use a second ServiceAccount `global-config-observer`. Do not expand the permissions of the two-namespace restricted identity.

Save the following illustration as `observer-global-lab.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: global-config-observer
  namespace: rbac-control
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: sck-configmap-observer-global
subjects:
  - kind: ServiceAccount
    name: global-config-observer
    namespace: rbac-control
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: sck-configmap-observer
```

This manifest reuses the ClusterRole created in Lab A:

```powershell
kubectl apply -f observer-global-lab.yaml
$globalObserverIdentity = 'system:serviceaccount:rbac-control:global-config-observer'

kubectl auth can-i list configmaps --all-namespaces --as=$globalObserverIdentity @observerGroups
kubectl auth can-i list configmaps -n outsider-lab --as=$globalObserverIdentity @observerGroups
kubectl auth can-i list configmaps -n kube-system --as=$globalObserverIdentity @observerGroups
kubectl auth can-i list secrets --all-namespaces --as=$globalObserverIdentity @observerGroups
kubectl auth can-i list nodes --as=$globalObserverIdentity @observerGroups
kubectl auth can-i create configmaps -n orders-lab --as=$globalObserverIdentity @observerGroups
```

Expected results:

```text
yes
yes
yes
no
no
no
```

Because the rule set only permits reading ConfigMaps, this ClusterRoleBinding does not grant reading Secrets, reading Nodes, or creating ConfigMaps. It widens the **application scope** of the rule set; it does not turn every permission into admin access.

Comparison table:

| Test | `config-observer` | `global-config-observer` |
| --- | --- | --- |
| Read ConfigMap in `orders-lab` | Allowed | Allowed |
| Read ConfigMap in `payments-lab` | Allowed | Allowed |
| Read ConfigMap in `outsider-lab` | Denied | Allowed |
| List ConfigMaps in all namespaces | Denied | Allowed |
| Read Secret | Denied | Denied |
| Modify ConfigMap | Denied | Denied |

The second identity's scope also includes ConfigMaps in namespaces created later. If the requirement is merely adding a third namespace to a finite list, consider adding a RoleBinding there instead of switching to cluster-wide permissions.

To test revoking the cluster-wide grant in the lab, delete the exact binding created:

```powershell
kubectl delete clusterrolebinding sck-configmap-observer-global
kubectl auth can-i list configmaps --all-namespaces --as=$globalObserverIdentity @observerGroups
```

The post-revocation result should be `no` if no other binding grants permission. Keep the ClusterRole because the two RoleBindings from Lab A still use it.

## 8. Cases Where ClusterRoleBinding Serves Cluster-Scoped Resources

### 8.1. Reading Nodes or Namespaces

An infrastructure inventory process may need to read Nodes. A ClusterRole rule dedicated to that responsibility can be:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: sck-node-inventory-reader
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list"]
```

To grant this permission to the inventory identity, use a ClusterRoleBinding referencing `sck-node-inventory-reader`. A RoleBinding in `orders-lab` cannot turn Node into a resource belonging to that namespace.

Do not use this example to open permissions for business applications. An application checking whether it is ready rarely needs permission to read all Nodes; identify which health data is truly needed and which component provides it.

Similarly, if a controller needs to list Namespace objects, the rule must specify `resources: ["namespaces"]`. Cluster-wide ConfigMap read permission does not automatically include permission to list Namespaces.

### 8.2. Custom Resources

For custom resources, check the scope declared in the CRD:

| Custom Resource Scope | How to Reason About It |
| --- | --- |
| `Namespaced` | Can be restricted with per-namespace RoleBindings |
| `Cluster` | Requires granting appropriate permissions via ClusterRoleBinding |

Do not infer scope solely from the resource name or from the fact that an operator is installed in one namespace.

For example, an operator whose Pod runs in `operators` can manage cluster-scoped custom resources; conversely, a central operator might still be granted permissions only on namespaced resources in two selected namespaces.

### 8.3. API Server Non-Resource URLs

A ClusterRole can define rules for non-resource paths. An example illustrates a permission set for a component that needs to read metrics from the API server itself:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: sck-apiserver-metrics-reader
rules:
  - nonResourceURLs: ["/metrics"]
    verbs: ["get"]
```

Non-resource URL permissions require a cluster-scoped binding. They apply to URLs on the Kubernetes API server, not identically named paths on an application Service.

Therefore, adding `nonResourceURLs: ["/actuator/refresh"]` to a ClusterRole does not configure authentication for Spring Boot Actuator. When a watcher calls an application's management endpoint, HTTP permissions must be handled in the application and along the associated network path.

## 9. Unintended Ways Permissions Get Widened

### 9.1. Treating Label Selectors as Security Boundaries

A watcher may care only about ConfigMaps labeled `spring.cloud.kubernetes.config: "true"`. That does not mean RBAC forbids the identity from reading unlabeled ConfigMaps.

In Lab A, the Role allows reading every ConfigMap in two namespaces. In Lab B, read permissions apply to every namespace. If someone uses the credentials directly to send a different request, the identity still holds its granted RBAC scope.

Selectors help filter data for a feature; they do not become label-based permission boundaries. If tighter boundaries are needed, consider splitting namespaces or using named-source read mechanisms and matching permissions.

### 9.2. Assuming Read-Only Secret Permission Is Low-Impact

`list` and `watch` permissions on Secrets can expose Secret contents, not just resource names. Avoid adding `secrets` to a shared ClusterRole when the requirement is only watching ConfigMaps. [Kubernetes: Listing secrets](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#listing-secrets).

The following rules do not match the contract of either lab:

```yaml
# Do not use for the read-only ConfigMap labs in this lesson.
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

Wildcards can also grant permissions on resources or verbs introduced later. Explicitly choosing API groups, resources, and verbs provides control points when expanding features.

### 9.3. Creating a Narrow RoleBinding While Leaving a Broad Binding Active

RBAC permissions are additive. A new RoleBinding allowing reads only in `orders-lab` does not override an existing ClusterRoleBinding allowing reads across all namespaces. [Kubernetes: RBAC API objects](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#api-objects).

When results exceed expectations, check all of:

- Bindings attached directly to the ServiceAccount.
- Bindings attached to the ServiceAccount's namespace group.
- Bindings attached to broader groups the identity belongs to.
- Other authorization mechanisms if the cluster does not rely solely on RBAC.

Always re-run negative tests after changes. Seeing a narrow RoleBinding in a manifest is not enough to conclude effective permissions are narrow.

### 9.4. Editing a Shared ClusterRole Without Checking Every Binding

In Lab A and Lab B, multiple bindings reference `sck-configmap-observer`. If write permissions are added to that ClusterRole, subjects bound to that role gain those permissions within their respective binding scopes.

If only the cluster-wide controller needs a new capability, consider a separate ClusterRole instead of changing the shared permission set for all ConfigMap readers.

A binding's `roleRef` is immutable. When switching a binding to a different rule set, plan to replace the binding; do not assume you can patch `roleRef` in place. [Kubernetes: ClusterRoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-binding-v1/).

Runtime business permissions must also be separated from permissions to create or bind RBAC resources. A workload reading ConfigMaps does not need permission to create ClusterRoleBindings to fix its own access errors.

## 10. From Access Errors to the Right Decision

A diagnostic workflow can follow five steps:

1. Record the actual identity of the calling Pod or process.
2. Read the verb, API group, resource, and namespace in the denied request.
3. Compare that request against the agreed business requirement.
4. Choose to narrow the client or add the exact right rule and binding.
5. Re-run both positive and negative tests.

Example error:

```text
User "system:serviceaccount:rbac-control:config-observer"
cannot list resource "configmaps"
in API group ""
at the cluster scope
```

If the requirement is still only two namespaces, check whether the client is calling the cluster-wide path. Adding a third RoleBinding will not fix this kind of request.

If the requirement has expanded to cluster-wide watching, choose an appropriate identity and ClusterRoleBinding while explicitly accepting the broader data scope. Do not use `cluster-admin` to skip defining the permission set.

Common situations:

| Symptom | Explanation to Check |
| --- | --- |
| Reads in one namespace, errors in the second | Missing RoleBinding or client targeting the wrong namespace |
| All per-namespace tests pass yet `-A` fails | Cluster-wide request has not been authorized |
| ClusterRoleBinding exists yet still denied | Wrong subject, wrong roleRef, or missing resource/verb |
| Has ConfigMap permission yet discovery errors | Missing the right discovery resource permissions |
| Granted EndpointSlice permission yet still errors | Check API group `discovery.k8s.io` and which client mechanism is active |
| API read works yet HTTP refresh fails | Application authentication, endpoint, or network must be checked separately |
| `can-i` passes yet watcher still errors | Check whether the Pod uses the right ServiceAccount and credentials |

Specifically, the namespace in a subject and the namespace on a RoleBinding answer two different questions: **who receives the permission** and **where the permission takes effect**.

## 11. Narrowing from Cluster-Wide Permissions Back to a Finite List

When discovering that a watcher serves only two namespaces yet has a ClusterRoleBinding, design the transition in order:

1. Finalize the list of source namespaces and discovery namespaces actually needed.
2. Prepare RoleBindings in the target namespaces with the appropriate permission set.
3. Configure the client to send per-namespace requests; deploy that configuration.
4. Confirm startup, listing, and watch establishment all succeed.
5. Remove the overly broad binding for that subject after the alternative access path works.
6. Verify cluster-wide requests and out-of-list namespaces are denied.

Verify fresh connections and fresh startups. A process holding stale cached data does not prove post-transition permissions are sufficient.

If the identity still receives broad permissions through another binding or group, removing one ClusterRoleBinding may not complete the restriction. Do not delete a shared ClusterRole to revoke permissions for a single subject; other workloads may depend on it.

## 12. Practice Exercise and Completion Criteria

Execute on a lab cluster:

1. Apply Lab A and save the results of all ten permission checks.
2. Explain why `config-observer` cannot read ConfigMaps in the namespace containing its own ServiceAccount.
3. Compare the two per-namespace requests against the `--all-namespaces` request.
4. Apply Lab B and compare the two identities using the same set of checks.
5. Revoke Lab B's cluster-wide binding and confirm the cluster-wide check is denied.
6. For a specific Spring application, identify which feature truly calls the Kubernetes API and which component is responsible for calling it.

Acceptance table:

| Criterion | Evidence |
| --- | --- |
| Right binding type chosen | Can explain why RoleBinding or ClusterRoleBinding is used |
| Finite scope works | Reads both target namespaces, cannot read the control namespace |
| Distinguishes cluster-wide requests | `can-i` and real read requests yield matching results |
| Rules not widened unnecessarily | Secrets, config writes, and Nodes remain denied in both labs |
| Clear identity | ServiceAccount and subject namespace are accurately documented |
| Verified revocation | Tests after removing the binding show effective permissions changed |
| Justified Spring integration | Namespace config, client type, and required resource permissions are aligned |

Use a ClusterRole to describe a reusable or cluster-scoped permission set. Only use a ClusterRoleBinding when the grant scope genuinely requires it; for a finite list of namespaces, a ClusterRole combined with RoleBindings expresses the boundary more clearly.
