# Default and System Namespaces

When first accessing a Kubernetes cluster, many people start with `kubectl get pods`, see an empty list, and conclude "the cluster has no Pods yet." Yet after running `kubectl get pods -A`, they see Pods providing DNS, networking, or control plane components. The two commands do not contradict each other: they are **observing two different namespace scopes**.

Namespaces are a mechanism for organizing resources inside **a single cluster**. Understanding the `default` namespace and system namespaces helps you read cluster state accurately, deploy applications in the right place, and avoid accidentally modifying critical components. This is part of the **Namespace and Metadata** chapter, and also lays the groundwork for using `kubectl`, managing Pods/Deployments/Services, networking, storage, scheduling, RBAC, autoscaling, and troubleshooting according to desired-state principles.

After this lesson, you will be able to:

- Explain why `kubectl get pods` may not display system Pods.
- Identify the roles of the four commonly built-in namespaces: `default`, `kube-system`, `kube-public`, and `kube-node-lease`.
- Distinguish the **namespace named `default`** from the **default namespace of a kubeconfig context**.
- Distinguish **namespaced** resources from **cluster-scoped** resources.
- Use `-n`, `-A`, and contexts to observe the intended scope.
- Create two test namespaces, demonstrate that two same-named resources can coexist, and clean up safely.
- Recognize the limitations of namespaces regarding security, resource, and network isolation.

## 1. What Problem Do Namespaces Solve?

A single cluster can serve multiple development teams, environments, or applications. Suppose both team A and team B want to create a Deployment named `web`. If all resources shared a single naming space, naming and authorization would quickly become difficult to manage.

Namespaces provide a **logical naming scope** for many resource types:

~~~text
Kubernetes Cluster
├── namespace: team-a
│   ├── Deployment/web
│   ├── Service/web
│   └── ConfigMap/web-config
├── namespace: team-b
│   ├── Deployment/web
│   ├── Service/web
│   └── ConfigMap/web-config
└── namespace: kube-system
    └── Infrastructure resources, depending on distribution
~~~

Here, `Deployment/web` in `team-a` and `Deployment/web` in `team-b` are **two different objects**, because a namespaced resource's identity includes its namespace. However, both objects still share the underlying resources of the same cluster such as nodes, the API server, and sometimes networking or storage systems.

Namespaces are commonly used to:

| Need | How Does a Namespace Help? | What Else Is Required? |
| --- | --- | --- |
| Grouping an application's resources | Collects Pods, Services, ConfigMaps, Secrets, and PVCs into one scope | Naming conventions, labels, and deployment workflows |
| Allowing duplicate names across teams | Each namespace has its own naming scope for namespaced resources | Names must still be unique within the same namespace and resource type |
| Scoping permissions by team | Roles and RoleBindings can scope permissions to a namespace | Proper RBAC or authorization configuration |
| Managing resource budgets | ResourceQuota and LimitRange apply per namespace | Quota/limit policies configured by administrators |
| Segmenting traffic | NetworkPolicy can control ingress/egress by Pod/namespace | CNI supporting NetworkPolicy enforcement; actual policy config |
| Cleaning up test environments | Deleting a namespace can remove multiple namespaced resources | Check data, finalizers, and impact before deletion |

**A namespace by itself is not a complete security boundary.** Creating a namespace does not automatically create NetworkPolicies blocking connections, grant quotas, isolate nodes, or create a separate cluster. Effective isolation also depends on RBAC, Pod Security Admission, networking, quotas, scheduling, and other governance policies.

### 1.1. Namespace Is a Cluster-Scoped Object

One common misconception: **a Namespace object does not reside inside any namespace**. A Namespace is a cluster-scoped resource, created and listed at cluster level.

~~~bash
kubectl get namespaces
kubectl get namespace default
kubectl describe namespace default
~~~

You do not need `-n default` when retrieving the `Namespace/default` object itself, because Namespace is **cluster-scoped**. The namespace flag is meaningful for namespaced resources such as Pods, Deployments, Services, ConfigMaps, and Secrets.

A Namespace typically has a basic structure:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-demo
  labels:
    owner: learning-team
spec: {}
~~~

This is an example of declaring a new namespace, **not documentation of a pre-existing system namespace**. The API server assigns identity and additional metadata upon creation. Labels can be used to classify or select namespaces in policies; the label `owner: learning-team` by itself does not grant permissions or enforce isolation.

## 2. Four Namespaces Commonly Present When a Cluster Runs

Kubernetes initializes several standard namespaces. In a typical cluster, you may encounter four names:

| Namespace | Primary Purpose | Example Resources You May See | Operational Practice |
| --- | --- | --- | --- |
| `default` | Default scope for namespaced resources when the client specifies no other namespace | User-deployed app Pods/Services; the `kubernetes` Service | Fine for learning, but real environments should have clear app namespace conventions |
| `kube-system` | Contains resources supporting Kubernetes system operations | Cluster DNS, CNI components, add-ons, control plane components on some distributions | Mainly observe; modify only following cluster administration procedures |
| `kube-public` | Scope intended for information meant to be broadly readable in the cluster | May contain the `cluster-info` ConfigMap for bootstrap on some clusters | Do not assume data inside is always public or safe for posting secrets |
| `kube-node-lease` | Contains node Leases to support efficient heartbeat updates | `Lease` resources named after each node | Avoid editing; use to observe node status when authorized |

These namespaces can exist even before any applications are deployed. **The exact Pods, ConfigMaps, or Leases are not fixed**: cloud-managed clusters, kubeadm, k3s, kind, or other distributions arrange add-ons differently.

Inspect in practice:

~~~bash
kubectl get namespaces
kubectl get namespaces --show-labels
kubectl get pods -A
~~~

**Illustrative** example output, not the result of your active cluster:

~~~text
NAME               STATUS   AGE
default            Active   21d
kube-node-lease    Active   21d
kube-public        Active   21d
kube-system        Active   21d
~~~

If a cluster has additional namespaces created by the provider, ops teams, or users, that is normal. Do not assume an unfamiliar namespace is invalid simply because it is not among the four standard names.

### 2.1. Illustrating the Relationship Between Cluster and Namespaces

~~~mermaid
flowchart TB
    C["Single Kubernetes cluster"] --> D["Namespace default"]
    C --> S["Namespace kube-system"]
    C --> P["Namespace kube-public"]
    C --> L["Namespace kube-node-lease"]
    C --> A["Application namespace: team-a"]
    D --> D1["Default Pods / Services"]
    S --> S1["System add-ons"]
    P --> P1["Shared info when configured"]
    L --> L1["Node Leases"]
    A --> A1["Deployments / Services / PVCs of team-a"]
~~~

The diagram shows that namespaces are **logical partitions within the same cluster**. It does not assert that Pods in two namespaces run on different physical nodes.

## 3. The `default` Namespace: System Default vs. Client Default

The phrase "default namespace" has **two related but non-identical meanings**:

1. **The Namespace named `default`**: a Namespace object existing in the cluster.
2. **The default namespace selected in a kubeconfig context**: the value the client uses when running a namespaced command without `-n`.

If a context does not declare a namespace, `kubectl` typically uses the **namespace named `default`**. However, when a context is configured with `namespace: team-a`, `kubectl get pods` inspects Pods in `team-a`, **not** `default`.

### 3.1. Checking Active Context and Selected Namespace

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify -o jsonpath='{.contexts[0].context.namespace}'
~~~

The last JSONPath command may print an **empty string** if the context declares no namespace. For namespaced resources, when no other choice is specified, `kubectl` uses the name `default`.

Suppose the current context has namespace `team-a`:

| Command | Actual Scope |
| --- | --- |
| `kubectl get pods` | Pods in `team-a` |
| `kubectl -n default get pods` | Pods in `default` |
| `kubectl --namespace=kube-system get pods` | Pods in `kube-system`, if permitted |
| `kubectl get pods -A` | Pods in all namespaces permitted by read permissions |
| `kubectl get namespaces` | List of cluster Namespaces, independent of context namespace |
| `kubectl get nodes` | Cluster Nodes; Nodes do not reside in a namespace |

`-n` or `--namespace` selects a namespace **for that single command execution**. The `-A` or `--all-namespaces` flag queries across all namespaces for supported resource types; it requires appropriate permissions and does not mean you switched your current-context.

Quick read commands:

~~~bash
kubectl get pods
kubectl get pods -n default
kubectl get pods -n kube-system
kubectl get pods -A -o wide
~~~

If you lack permission to read `kube-system`, you may receive `Forbidden`. That is an **RBAC restriction**, not necessarily an infrastructure failure.

### 3.2. Why Commands Without an Explicit Namespace Can Cause Confusion

Suppose an engineer recently ran:

~~~bash
kubectl config set-context --current --namespace=team-a
~~~

From that point onward, `kubectl get deployments` searches in `team-a` by default. Someone else running the exact same command with a context defaulting to `default` will see different results. Therefore:

- When monitoring or troubleshooting, **explicitly specify `-n`** so command logs remain meaningful independently of personal configuration.
- When a workload appears missing, check `current-context`, the active namespace, and whether `-A` is needed.
- In deployment pipelines, specify cluster/context and namespace explicitly rather than relying on leftover settings from a prior session.

**Do not confuse namespace with cluster.** `kubectl -n production get pods` can query a namespace named `production` on a staging cluster if your current context points to staging. The `-n` flag does not switch clusters.

### 3.3. Namespace in Manifests

Namespaced resources can explicitly state `metadata.namespace`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: team-a
data:
  mode: test
~~~

In this case, the manifest specifies namespace `team-a`. If you pass a `-n` flag that conflicts with the namespace declared in the manifest, the Kubernetes command may return a mismatch error depending on the operation; align them before applying. Avoid relying on an implicit context to decide where resources are written in production deployments.

Conversely, a **manifest for a Namespace object itself** must not include `metadata.namespace`; it is a cluster-scoped resource.

### 3.4. Service and ServiceAccount in `default`

Many clusters have a `kubernetes` Service in the `default` namespace, providing an endpoint for in-cluster workloads to reach the Kubernetes API. When DNS is configured conventionally, `kubernetes.default.svc` resolves to this Service. This is **not** a user-deployed business application.

Every namespace typically has a ServiceAccount named `default` (created by the corresponding controller). **The `default` ServiceAccount is not the `default` Namespace**: for instance, the `default` ServiceAccount in `team-a` is a different resource from the `default` ServiceAccount in `team-b`. Using the `default` ServiceAccount also does not mean having cluster-admin permissions; permissions still depend on RBAC and authentication/authorization policies.

## 4. The `kube-system` Namespace: Cluster Operations Components

`kube-system` is dedicated to resources serving the Kubernetes system. Depending on the distribution, it may contain:

- **CoreDNS** or cluster DNS components: resolve Service names for Pods.
- **CNI** components or network agents running as DaemonSets/Deployments: provide Pod networking.
- **kube-proxy** on clusters using it, or an alternative dataplane: implements Service traffic routing.
- **Add-ons** such as Metrics Server, storage controllers, cloud plugins, or observability components, if installed.
- Some control plane **static Pods** on kubeadm-style clusters; managed clusters may not expose them here to users.

Observe:

~~~bash
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get deployments
kubectl -n kube-system get daemonsets
kubectl -n kube-system get services
kubectl -n kube-system get events --sort-by=.lastTimestamp
~~~

These commands are **read-only status checks**. Do not arbitrarily delete, scale, or edit Deployments/DaemonSets in `kube-system` without identifying the component and its management mechanism (GitOps, Helm, operator, cloud provider, etc.). A seemingly minor change can affect networking, DNS, or control functions across the entire cluster.

### 4.1. Role of `kube-system` When DNS or Networking Fails

Suppose an application Pod is `Running` but cannot resolve `orders.team-a.svc`. A reasonable investigation path is:

1. Read `/etc/resolv.conf` inside the Pod and test DNS queries from within the Pod.
2. Check whether the DNS Service/EndpointSlice matches the DNS system in use.
3. When authorized, inspect the DNS Pods in `kube-system` and related events/logs.
4. Check NetworkPolicy, CNI, or the dataplane if the DNS server is working but traffic cannot reach it.

Do not assume DNS Pods are always named `coredns-*` or that the DNS Service is always `kube-dns` across all distributions. Observe the **actual architecture**.

### 4.2. "System Pod" Does Not Mean "Control-Plane Node"

Pods in `kube-system` may be scheduled onto worker nodes, control-plane nodes, or dedicated nodes depending on taints, affinity, and the distribution. Conversely, `kubelet` and the container runtime are processes on the node and do not necessarily appear as Pods in `kube-system`.

Therefore, do not infer from a namespace which node a resource runs on. To verify, use:

~~~bash
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
~~~

## 5. The `kube-public` Namespace: Purposeful Information Sharing

`kube-public` is designed for resources that may need broad visibility within the cluster. On some clusters using kubeadm bootstrap mechanisms, it may contain a `cluster-info` ConfigMap to support discovery.

~~~bash
kubectl -n kube-public get configmaps
kubectl -n kube-public get configmap cluster-info
~~~

The second command may return `NotFound` if the cluster does not use this ConfigMap, or `Forbidden` if your identity lacks read permissions. Neither is **automatically a cluster error**.

**Do not interpret the name "public" as absolute public access.** Readability of a resource depends on RBAC and cluster-specific configuration. Even when a ConfigMap is broadly readable, do not store tokens, private keys, credentials, or secret data there. Nor do Secrets automatically become safe simply by residing in another namespace; permissions and secret lifecycles must be properly governed.

When inspecting this namespace, the goal is to understand what shared information exists and who can read it, **not to look for a default application deployment target**.

## 6. The `kube-node-lease` Namespace: Node Heartbeats

Kubernetes uses **Lease** objects in the `coordination.k8s.io` API group to support efficient node heartbeats. In a typical cluster, each node renews a correspondingly named Lease in the `kube-node-lease` namespace. This reduces overhead compared to continually updating the entire Node object just to signal liveness.

Observe when authorized:

~~~bash
kubectl -n kube-node-lease get leases
kubectl -n kube-node-lease describe lease NODE_NAME
kubectl get nodes
~~~

Replace `NODE_NAME` with an actual node name. You can see fields like `holderIdentity` and `renewTime` in the Lease's `spec`.

### 6.1. What Leases Tell You and What They Do Not

| Observation | Interpretation |
| --- | --- |
| Lease was renewed recently | There is a heartbeat signal from the component responsible for the node, typically kubelet |
| `renewTime` is stale | Check the node, API connectivity, kubelet, and cluster health |
| Node reports `Ready` | The node controller recorded ready conditions at the time of observation |
| Lacking permission to read Leases | You cannot conclude a node is failing just because of `Forbidden` |

**Leases are not the sole proof of node health.** For diagnosis, also check Node Conditions, Pod events, schedulability, CNI, CPU/memory, and relevant node logs. Timestamps can be affected by system clocks and latency; Lease updates are one signal within the node monitoring mechanism.

Do not edit or delete Leases to test "whether the node recovers": doing so interferes with the heartbeat mechanism and can produce misleading node status signals.

## 7. Which Resources Are Namespaced, and Which Are Cluster-Wide?

A namespace **does not hold every Kubernetes object**. Some types are cluster-scoped because they represent shared resources or cluster-wide organizational units.

| Resource Type | Scope | Example Command |
| --- | --- | --- |
| Pod | Namespaced | `kubectl -n team-a get pods` |
| Deployment / StatefulSet / DaemonSet | Namespaced | `kubectl -n team-a get deployments` |
| Service / Ingress / ConfigMap / Secret | Namespaced | `kubectl -n team-a get services` |
| PersistentVolumeClaim (PVC) | Namespaced | `kubectl -n team-a get pvc` |
| ServiceAccount / Role / RoleBinding | Namespaced | `kubectl -n team-a get serviceaccounts` |
| HorizontalPodAutoscaler (HPA) | Namespaced | `kubectl -n team-a get hpa` |
| NetworkPolicy / ResourceQuota / LimitRange | Namespaced | `kubectl -n team-a get networkpolicies` |
| Node / Namespace | Cluster-scoped | `kubectl get nodes`, `kubectl get namespaces` |
| PersistentVolume (PV) / StorageClass | Cluster-scoped | `kubectl get pv`, `kubectl get storageclass` |
| ClusterRole / ClusterRoleBinding | Cluster-scoped | `kubectl get clusterroles` |
| CustomResourceDefinition (CRD) | Cluster-scoped | `kubectl get crds` |

The scope of each **custom resource** is defined by its CRD; a cluster-scoped CRD can declare **namespaced or cluster-scoped custom resource instances**. Therefore, do not guess resource scope solely from names containing "Cluster" or "Namespace".

You can query API discovery directly for resource types:

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

This command retrieves information from the API server; if RBAC, connectivity, or API discovery has issues, you might not get the complete list. When using CRDs, check the actual `NAMESPACED` field.

### 7.1. Resource Names Are Unique Only Within the Appropriate Scope

Creating ConfigMap `app-config` in `team-a` does not prevent creating ConfigMap `app-config` in `team-b`. However, within the same `team-a`, you cannot have **two ConfigMaps with the same name**, even if they have different labels.

A Deployment named `web` and a Service named `web` can coexist **in the same namespace** because they are two different resource types. Which Pods a Service selects is not determined by sharing a name with a Deployment, but typically by `spec.selector` matching Pod labels.

### 7.2. Relationship to Networking and Storage

Service `web` in `team-a` can be accessed using names like `web.team-a.svc` from another namespace if DNS and networking allow. The full domain suffix is typically `cluster.local`, though it can be configured differently.

Service DNS names do not turn namespaces into network firewalls. To restrict traffic between namespaces, you need appropriate NetworkPolicies and a CNI supporting enforcement; without restricting policies, Pods in two namespaces can still communicate.

For storage, a Pod must use a PVC **in its own namespace**. PVs are cluster-scoped resources, while PVCs are namespaced; you cannot directly reference a PVC in another namespace merely by changing a name in `claimName`. Data sharing must be designed through storage systems, access modes, and dedicated mechanisms.

## 8. Safe Practice: Two Namespaces with Two Same-Named ConfigMaps

This lab uses ConfigMaps so you **do not need to pull images, run Pods, or touch system namespaces**. You need `kubectl` connected to a test cluster and permissions to create/delete Namespaces and ConfigMaps. If you lack permission to create Namespaces, perform the read steps and mark write steps as `BLOCKED: RBAC`; do not request `cluster-admin` just to complete the exercise.

### 8.1. Check Cluster and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create configmaps --namespace=ns-demo-a
kubectl get namespaces
~~~

Note that `can-i` results for a non-existent namespace may only check the described permission request; admission policies, quotas, or other constraints could still reject actual creation.

**Proceed only if** the context is a test cluster you are permitted to use, the names `ns-demo-a` and `ns-demo-b` do not already exist, and you have permissions to create/delete the needed resources.

### 8.2. Create Two Namespaces

~~~bash
kubectl create namespace ns-demo-a
kubectl create namespace ns-demo-b
kubectl get namespaces
~~~

Expect both Namespaces to be in `Active` status. Inspect metadata:

~~~bash
kubectl get namespace ns-demo-a -o yaml
kubectl describe namespace ns-demo-b
~~~

If namespace creation fails, read the `Forbidden`, `AlreadyExists`, or admission error message; do not delete someone else's existing namespace to work around a name collision.

### 8.3. Create Same-Named ConfigMaps in Both Namespaces

~~~bash
kubectl -n ns-demo-a create configmap app-config --from-literal=owner=team-a
kubectl -n ns-demo-b create configmap app-config --from-literal=owner=team-b
kubectl -n ns-demo-a get configmap app-config -o yaml
kubectl -n ns-demo-b get configmap app-config -o yaml
~~~

Expected results:

- Both ConfigMaps are named `app-config`, but their `metadata.namespace` values are `ns-demo-a` and `ns-demo-b` respectively.
- The `data.owner` fields are `team-a` and `team-b` respectively.
- There is no name collision between the two namespaces.

To demonstrate how selecting a namespace changes read results:

~~~bash
kubectl -n ns-demo-a get configmap app-config -o jsonpath='{.data.owner}'
kubectl -n ns-demo-b get configmap app-config -o jsonpath='{.data.owner}'
kubectl -n default get configmap app-config
~~~

The third command may return `NotFound` if the `default` namespace has no ConfigMap with that name. This is an **expected result**, not a ConfigMap creation failure: the resources live in the two test namespaces. If `default` already had a ConfigMap with the same name beforehand, the output would differ; that does not affect the two resources in this lab.

### 8.4. Observe Across Multiple Namespaces

~~~bash
kubectl get configmaps -A
kubectl get namespaces --show-labels
kubectl config current-context
kubectl config get-contexts
~~~

Since `-A` requires permission to list ConfigMaps broadly, if this command returns `Forbidden`, use the two `-n ns-demo-a` and `-n ns-demo-b` commands instead. Namespace-level RBAC restrictions do not invalidate creating and reading separately in each namespace.

There is no need to run `kubectl config set-context --current` in this lab, as that modifies the default namespace saved in kubeconfig and could affect subsequent commands. The `-n` flag suffices to demonstrate namespace selection without changing user configuration.

### 8.5. Cleanup

After recording your results and verifying both namespaces contain only resources created by this lesson:

~~~bash
kubectl -n ns-demo-a get all
kubectl -n ns-demo-a get configmaps
kubectl -n ns-demo-b get all
kubectl -n ns-demo-b get configmaps
kubectl delete namespace ns-demo-a ns-demo-b
~~~

Deleting a Namespace is an operation **that can destroy many resources**. `kubectl get all` does not list all resource types, so make sure you own both namespaces and know exactly what was created inside them before deleting. Delete only the two lab namespaces you created and that hold no data needing retention.

If a namespace remains in `Terminating` status, do not rush to remove finalizers manually. Inspect the namespace conditions and why cleanup is blocked (e.g., resources still having finalizers or an unavailable APIService), then fix the responsible controller.

## 9. Namespaces Do Not Automatically Create Complete Isolation

Namespaces named `dev`, `test`, and `prod` do not mean the cluster has three independent environments. They can still share nodes, CNI, storage systems, the control plane, and various dependencies.

### 9.1. RBAC: Identities and Permissions Are Separate

Namespaces help scope **Roles** and **RoleBindings**, but users can still be granted permissions in multiple namespaces or cluster-wide. For example, a RoleBinding in `team-a` may grant `get/list` Pods to an identity in that namespace, while a ClusterRoleBinding may grant broader permissions depending on policy.

Check permissions:

~~~bash
kubectl auth can-i list pods -n default
kubectl auth can-i list pods -n kube-system
kubectl auth can-i create deployments -n ns-demo-a
~~~

Receiving different results across namespaces is normal. Passing `-n kube-system` in a command **does not grant the identity extra permissions**.

### 9.2. ResourceQuota and LimitRange

To limit the Pods, CPU, memory, or storage a team can consume, administrators can configure:

- **ResourceQuota:** caps total counts or total requests/limits of resources in a namespace.
- **LimitRange:** sets defaults and bounds for objects such as containers, Pods, or PVCs in a namespace, depending on type.

Observe:

~~~bash
kubectl -n default get resourcequota
kubectl -n default get limitrange
kubectl -n kube-system get resourcequota
~~~

Having no ResourceQuota does **not** mean a namespace is guaranteed unlimited resources. The cluster is still constrained by node capacity, infrastructure quotas, admission policies, and the scheduler. A request exceeding a quota may be rejected by the API server, which differs from a Pod staying `Pending` because the scheduler lacks node resources.

### 9.3. NetworkPolicy and Pod Security Admission

NetworkPolicy can select Pods by label and use `namespaceSelector` to express sources/destinations from namespaces. Actual enforcement depends on a policy-supporting CNI. **Creating a new namespace does not automatically block traffic between its Pods and Pods in other namespaces**.

Namespace labels can also participate in configuring **Pod Security Admission**, such as the `pod-security.kubernetes.io/enforce` label with an appropriate policy value. However, simply naming a namespace `secure` or `production` does not activate these security requirements.

System namespaces may contain special workloads needing host/network/volume access; do not apply a new security policy to `kube-system` without understanding its impact on running add-ons.

## 10. Troubleshooting Namespace-Related Issues

When deployment or observation fails, distinguish **scope** errors from **workload state** errors.

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| `kubectl get pods` prints "No resources found" | Current context namespace has no Pods | Check `kubectl config get-contexts`; try `-n` with the right namespace or `-A` if permitted |
| `pods "web-..." not found` | Wrong namespace, Pod name changed, or Pod was deleted | `kubectl -n NS_NAME get pods -o wide`, check related Deployment/ReplicaSet |
| `namespaces "team-a" not found` | Namespace does not exist yet, wrong name, or wrong cluster | `kubectl get namespaces`, `kubectl config current-context` |
| `Forbidden` when viewing `kube-system` | Identity lacks read permission | `kubectl auth can-i list pods -n kube-system` and RBAC procedures |
| Deployment has Pods but Service is unreachable | Service/Pod in wrong namespace, selector, or readiness/network | Check `metadata.namespace`, Service selector, EndpointSlice, DNS, and NetworkPolicy |
| Pod cannot see PVC | PVC is in another namespace or does not exist | `kubectl -n NS_NAME get pvc`; inspect Pod volume `claimName` |
| HPA cannot find Deployment | HPA and scale target must be in the appropriate namespace | Check namespaces of both HPA and Deployment |
| Namespace stuck in `Terminating` | Remaining resources/finalizers or API discovery/cleanup error | `kubectl describe namespace NS_NAME`; resolve related controller/CRD |
| Nodes not shown when using `-n` | Node is cluster-scoped, not filtered by namespace | `kubectl get nodes`, check cluster permissions |

### 10.1. The Four-Question Workflow

For any command returning unexpected results:

1. **Which cluster?** Are `kubectl config current-context` and the active API endpoint right?
2. **Which namespace?** The `-n` flag, context's namespace field, or `metadata.namespace` in the manifest?
3. **Is the resource namespaced or cluster-scoped?** Check `kubectl api-resources`.
4. **Does the identity have permissions, or is the resource actually failing?** Distinguish `Forbidden`, `NotFound`, `Pending`, `CrashLoopBackOff`, and Events.

Without answering these four questions, deleting Pods, restarting Deployments, or changing RBAC may worsen the problem without fixing the root cause.

### 10.2. Concrete Example: DNS Pods Not Visible

Suppose the command:

~~~bash
kubectl get pods
~~~

returns an empty list. Do not conclude CoreDNS is not running. First try:

~~~bash
kubectl config get-contexts
kubectl -n kube-system get pods
kubectl -n kube-system get services
~~~

Even if you do not see Pods named `coredns`, the cluster may use another DNS mechanism. To verify **DNS is working**, test resolving a Service name from inside a Pod, inspect resolver configuration, and check network paths rather than just looking for one fixed Pod name.

## 11. Safe Operations with System Namespaces

Standard namespaces are used by the system to maintain critical functions. Good habits to adopt include:

1. **Observe before changing:** confirm context, namespace, resource type, owner/references, labels, and workload management mechanism.
2. **Use `-n` explicitly in sensitive commands:** e.g., `kubectl -n team-a rollout status deployment/web` to avoid relying on the default context.
3. **Do not delete system namespaces:** `default`, `kube-system`, `kube-public`, and `kube-node-lease` are not test namespaces to clean up.
4. **Do not use `kube-system` for arbitrary business apps:** infrastructure administration and application lifecycles should follow team policies.
5. **Do not arbitrarily alter system permissions, quotas, policies, or add-ons:** changes to NetworkPolicy, Pod Security, or DNS Deployments can impact the entire cluster.
6. **Do not store sensitive Secrets in broadly readable locations:** especially data intended for `kube-public`.
7. **Automation discipline:** specify context and namespace explicitly in CI/CD; verify before `apply`, `delete`, `scale`, or `rollout restart`.

These cautions tie directly to real operations: deleting a namespace can cascade-delete PVCs and cause backend storage to reclaim volumes per reclaim policy; deleting DNS Pods can disrupt name resolution; modifying Leases can skew node heartbeat signals. That is why the lab uses dedicated lab namespaces and treats system namespaces as **read-only**.

## 12. Practice Exercises

1. A cluster has an `api` Pod in namespace `payments`. Why might `kubectl get pods` fail to show that Pod? Write two verification commands.
2. A context has default namespace `dev`. Which namespace does `kubectl -n kube-system get pods` query, and does it modify kubeconfig?
3. Why can two ConfigMaps named `app-config` be created in two different namespaces, while two ConfigMaps with the same name cannot be created in the same namespace?
4. State the primary roles of `default`, `kube-system`, `kube-public`, and `kube-node-lease`. Why should you not assume the exact Pod layout in each namespace is fixed across all distributions?
5. A Pod in `team-a` references a PVC `shared-data` that only exists in `team-b`. Why might the Pod fail to mount the volume? Can this be fixed by adding a namespace to `claimName`?
6. An operator receives `Forbidden` when viewing Pods in `kube-system` but can view Pods in `default`. Does that prove system components are failing? Which layer should be checked?
7. If you create a namespace named `secure`, does it block all Pod connections from other namespaces by default? What mechanism is needed to enforce network policies?
8. Why is `kubectl get nodes -n kube-system` not a way to filter "nodes of `kube-system`"?
9. Testing Pod deletion in a lab namespace finishes, but when trying to delete the lab namespace it gets stuck in `Terminating`. What should you inspect before touching finalizers?
10. What is the difference between the `Namespace` resource and the `metadata.namespace` field on a Deployment?

### Suggested Answers

- **Q1:** The context may be set to `default` or another namespace; run `kubectl -n payments get pods` and `kubectl config get-contexts`, or `kubectl get pods -A` if permitted.
- **Q2:** It queries `kube-system` for that single command; it does not alter the saved context.
- **Q3:** Names are unique within the same resource type and namespace; two namespaces are two independent naming scopes.
- **Q4:** `default` is the fallback namespace when none is chosen; `kube-system` is for the system; `kube-public` is for configured shared info; `kube-node-lease` holds node heartbeat Leases. Add-ons and layouts vary by cluster.
- **Q5:** A Pod can only reference a PVC in the same namespace; `claimName` has no namespace field to point to a PVC in another namespace.
- **Q6:** No; `Forbidden` is an authorization/RBAC check. Do not infer Pod health from denied read access.
- **Q7:** No; NetworkPolicy and an enforcing CNI are needed, along with configured ingress/egress rules.
- **Q8:** Nodes are cluster-scoped and do not belong to a namespace.
- **Q9:** Check `describe namespace`, remaining resources, finalizers, and API discovery/controller health; avoid manually stripping finalizers before understanding the impact.
- **Q10:** `Namespace` is a cluster-scoped object defining a scope; `metadata.namespace` is a field selecting which scope contains a namespaced resource.

## 13. Checklist When Onboarding to a New Cluster

| What to Verify | Suggested Command | What to Understand |
| --- | --- | --- |
| Active cluster/context | `kubectl config current-context` | Target environment is correct |
| Context default namespace | `kubectl config get-contexts` | Explicit namespace set or `default` fallback |
| List of namespaces | `kubectl get ns` | Four standard namespaces plus application namespaces |
| Workloads in `default` | `kubectl -n default get pods` | May be empty; do not conclude cluster is empty |
| System components | `kubectl -n kube-system get pods -o wide` | Add-on status; RBAC may restrict access |
| Broadly published info | `kubectl -n kube-public get configmaps` | Cluster-dependent; `cluster-info` is not guaranteed |
| Node heartbeats | `kubectl -n kube-node-lease get leases` | Observe Leases if authorized |
| Namespaced resource types | `kubectl api-resources --namespaced=true` | Do not confuse with cluster-wide resources |
| Permissions per namespace | `kubectl auth can-i list pods -n NS_NAME` | Verify permissions in the target namespace |
| Isolation posture | Check RBAC, quotas, NetworkPolicy, Pod Security | Namespaces do not enforce policies automatically |

## Key Takeaways

**`default`, `kube-system`, `kube-public`, and `kube-node-lease` are standard namespaces with distinct roles within the same Kubernetes cluster.** `default` is the namespace commonly used when clients do not specify one, though a kubeconfig context can select another namespace as default. `kube-system` serves Kubernetes infrastructure; `kube-public` is for configured shared information; `kube-node-lease` stores Leases supporting node heartbeats. Namespaces organize namespaced resources and can be paired with RBAC, quotas, NetworkPolicy, and Pod Security to delegate permissions and apply policies. During operations, always **verify the right cluster, namespace, resource scope, and access permissions**, read system state by explicit namespace, and practice mutating changes only in authorized environments.
