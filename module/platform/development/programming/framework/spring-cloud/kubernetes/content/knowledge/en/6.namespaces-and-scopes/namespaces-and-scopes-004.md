# Multi-Namespace Discovery and Permission Conditions

## 1. When does an application need to see multiple namespaces?

Namespaces establish logical boundaries for Kubernetes resources. Two Services can share the same name while belonging to two different namespaces; ConfigMaps, Secrets, Pods, EndpointSlices, and ServiceAccounts are also namespaced.

A Spring application typically starts with a narrow scope:

~~~text
order-service in namespace shop
    -> discovers inventory-service in namespace shop
    -> calls via Service/DNS
~~~

However, requirements can expand:

- A gateway needs to discover Services across multiple namespaces.
- An internal platform uses Services with matching labels across tenant namespaces.
- A watcher monitors ConfigMaps belonging to multiple teams.
- A controller manages resources across the entire cluster.
- An application needs to call Services of the same name in different namespaces based on configuration.

At that point, two separate questions must be answered:

1. Does the client truly need to read the Kubernetes API across multiple namespaces?
2. If so, how is the workload's identity granted the proper permissions in each namespace?

Expanding discovery scope increases visible data, list/watch request volume, cache complexity, and the impact if credentials are leaked. Do not choose multi-namespace simply because a Service name collides in the current namespace.

This lesson belongs to the **Namespaces and Scopes** section of the **Spring Cloud Kubernetes** module. The goal is to design multi-namespace discovery for DiscoveryClient, ConfigMap, Secret, or Configuration Watcher with minimal RBAC and controllable operational behavior.

## 2. How namespaces affect names and data

Service DNS typically includes the Service name and namespace:

~~~text
inventory-service.shop.svc.cluster.local
~~~

If the client and Service are in the same namespace, the short name may suffice:

~~~text
inventory-service
~~~

If the client needs to call a Service of the same name in another namespace, it must use the fully qualified name or a discovery source with an explicit namespace. Kubernetes does not treat two identically named Services in two namespaces as the same object.

The namespace is also part of the API path. General examples:

~~~text
/api/v1/namespaces/shop/services/inventory-service
/apis/discovery.k8s.io/v1/namespaces/shop/endpointslices
~~~

Changing the namespace in a property does not change permissions. The client must still have an appropriate Role or binding in the target namespace.

Distinguish three ways of selecting a target:

| Approach | What the client needs to know | Is the discovery API required? |
|---|---|---|
| Call a Service in the same namespace | Service name and port | Not necessarily |
| Call a Service in another namespace via full DNS | Service name, namespace, DNS suffix | Not necessarily |
| Retrieve a dynamic instance list | Service/EndpointSlice and filters | Usually yes |
| Watch ConfigMaps/Secrets across multiple namespaces | Resources, namespaces, watch | Yes |

If full DNS meets the need, do not add DiscoveryClient merely to replace a hostname string.

## 3. Client discovery scope

A discovery integration may support one or more modes:

- Current namespace only.
- A single explicitly configured namespace.
- A list of namespaces.
- All namespaces that the ServiceAccount is permitted to read.
- An intermediate controller that aggregates data.

Exact property names and behaviors depend on the Spring Cloud Kubernetes release train. Do not assume an "all namespaces" property always has the same name or semantics. Inspect dependency metadata, the Condition Evaluation Report, and startup logs.

Logical flow:

~~~text
Namespace configuration
    |
    +-- current namespace
    +-- one explicit namespace
    +-- list of namespaces
    '-- cluster-wide
         |
         v
Kubernetes client lists/watches resources
         |
         v
filter Service/EndpointSlice -> ServiceInstance
~~~

If a list of namespaces is configured but RBAC only allows one namespace, the client might start up and return incomplete data, or log errors when reading the remaining namespaces. You must determine whether the integration fails fast or ignores per-namespace errors.

Do not treat "Service not seen" as proof that the Service does not exist. A namespace filter, RBAC, label selector, or cache might be excluding the data.

## 4. RBAC: Roles and RoleBindings per namespace

A Role restricts rules to a single namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: gateway-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

A RoleBinding binds the Role to a ServiceAccount:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: gateway-discovery-shop
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: gateway-runtime
    namespace: platform
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: gateway-discovery-reader
~~~

Key point: the ServiceAccount is in the platform namespace, while the RoleBinding is created in the shop namespace. This binding allows the platform ServiceAccount to use the Role's permissions inside shop. A Pod running in platform can still be granted permission to read namespaced resources in shop if bound properly.

If three namespaces are needed, you can typically create a corresponding Role and RoleBinding in each namespace:

~~~text
ServiceAccount platform/gateway-runtime
    + RoleBinding in shop
    + RoleBinding in billing
    + RoleBinding in shipping
    -> permissions are scoped individually per namespace
~~~

This approach is more verbose than a single cluster-wide binding, but easier to control in scope. When a new tenant is added, create bindings through the authorization workflow; do not automatically grant all namespaces without a requirement.

## 5. ClusterRole and RoleBinding

A ClusterRole can describe rules usable at a broader scope, yet a RoleBinding can still bind a ClusterRole within a single namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: discovery-reader
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: gateway-discovery-shop
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: gateway-runtime
    namespace: platform
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: discovery-reader
~~~

Even though the rules live in a ClusterRole, the RoleBinding above only grants permissions in the shop namespace. For the same ServiceAccount to read billing, a corresponding binding is needed in billing.

A ClusterRoleBinding has a broader scope:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: gateway-discovery-all
subjects:
  - kind: ServiceAccount
    name: gateway-runtime
    namespace: platform
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: discovery-reader
~~~

This binding can grant permission to read resources across the entire cluster according to its rules. Use it only when the requirement is truly cluster-wide. A gateway calling only three namespaces should not receive a cluster-wide ClusterRoleBinding by default.

Comparison table:

| Model | Permission scope | When to use |
|---|---|---|
| Multiple Roles + RoleBindings | Per namespace | Finite list of namespaces, clear boundaries |
| ClusterRole + multiple RoleBindings | Reusable rules, binding scope remains narrow | Multiple namespaces need the same rules |
| ClusterRole + ClusterRoleBinding | Cluster-wide per rules | Controllers or platforms that are truly cluster-wide |

## 6. ServiceAccount and cross-namespace identity

A Pod has only one namespace. The Pod's ServiceAccount also belongs to that namespace. However, a RoleBinding in another namespace can bind permissions to that known ServiceAccount from the Pod's namespace.

Example:

~~~text
Pod gateway:
  namespace = platform
  serviceAccountName = gateway-runtime

Binding:
  RoleBinding namespace = shop
  subject = platform/gateway-runtime

Result:
  gateway-runtime can read resources allowed by the Role in shop
~~~

Do not create ServiceAccounts with the same name in every namespace and assume they are the same identity. platform/gateway-runtime and shop/gateway-runtime are two distinct subjects.

When checking \`403 Forbidden\`, write out the full subject:

~~~text
system:serviceaccount:platform:gateway-runtime
~~~

Then inspect the RoleBinding in the resource's namespace, not only the Pod's namespace. This is a common troubleshooting mistake in multi-namespace systems.

## 7. Granting permissions for the right resources and API groups

Multi-namespace discovery typically involves Services and EndpointSlices. ConfigMaps and Secrets are separate resources:

| Capability | API group | Common resources |
|---|---|---|
| Service discovery | core API group | services |
| Endpoint discovery | discovery.k8s.io | endpointslices or endpoints |
| ConfigMap | core API group | configmaps |
| Secret | core API group | secrets |
| Pod metadata | core API group | pods |

Do not grant permissions to read Pods, ConfigMaps, and Secrets just because discovery needs Services. Do not grant cluster-wide list on Secrets to a gateway just to find ServiceInstances.

Verbs must also match:

- get for a single resource with a known name.
- list to retrieve a collection of resources.
- watch to receive changes.
- create/update/patch/delete only when the workload genuinely manages resources.

A client using list/watch across multiple namespaces can generate significant load on the API server. If you only need to call fixed Services, DNS avoids both those permissions and that load.

## 8. Multi-namespace discovery and Spring Cloud Kubernetes

DiscoveryClient provides an abstraction for Spring applications to query ServiceInstances. When scaling to multiple namespaces, determine:

1. Does the Service ID include the namespace or only the Service name?
2. If two namespaces share the same Service name, which metadata does the client use to distinguish them?
3. Are port and scheme taken from the Service or from the EndpointSlice?
4. How are non-ready endpoints filtered?
5. Which namespaces' data are cached together?
6. Does a 403 on one namespace fail discovery entirely?
7. Does changing the namespace list require a restart or support dynamic refresh?

Example of expected data:

~~~text
shop/inventory-service
billing/inventory-service
shipping/inventory-service
~~~

If an application simply calls inventory-service while three namespaces share that name, a single ServiceInstance name is not enough to represent the target. You need a namespace-qualified service ID, a dedicated property, or distinct Service names to avoid misrouting.

Do not assume Spring Cloud LoadBalancer understands namespaces automatically. LoadBalancer only selects from the instance list supplied by its supplier. The namespace must be preserved in ServiceInstance metadata or already resolved into an explicit host/DNS name.

## 9. Caching, watching, and scaling costs

Suppose a gateway watches 20 namespaces, each with one or more list/watch streams. The cost is not merely the number of Services:

~~~text
number of namespaces
  x number of resource types
  x number of client replicas
  x number of connections/watches
  -> load on API server, network, and cache
~~~

Consider:

- Does a client use a shared watch or a separate watch per namespace?
- Does it re-list on reconnect?
- Is the cache partitioned by namespace?
- How is a namespace handled if permissions are lost?
- What is the convergence time after a Service/endpoint changes?
- Do multiple replicas create duplicate watches?

Watch is not an event queue with exactly-once guarantees. Clients must tolerate lost connections, resyncs, and temporarily stale state. Do not rely on the discovery cache to make irreversible transactional decisions without timeouts and fallbacks.

If there are many namespaces with few Services, a gateway/controller that aggregates data can be used instead of having every application watch the entire cluster. The intermediary component still requires operations and permissions, but can reduce the number of clients accessing the API directly.

## 10. ConfigMaps and Secrets across multiple namespaces

Multi-namespace configuration needs tighter scope constraints than discovery. For instance, a gateway might need to read each tenant's ConfigMap while being barred from reading Secrets.

Separated permission design:

~~~text
gateway-runtime
  -> RoleBinding shop: read services/endpointslices
  -> RoleBinding billing: read services/endpointslices
  -> no permissions on secrets
~~~

If a central watcher reads ConfigMaps or Secrets, use a dedicated ServiceAccount for the watcher. Do not reuse the gateway's ServiceAccount with elevated permissions just to share manifests.

When reading Secrets across multiple namespaces:

- List the exact Secrets and why they need to be read.
- Consider resourceNames if the client uses get by name.
- Do not grant cluster-wide list on secrets unless required.
- Do not log Secret values in errors or metrics.
- Consider a secret manager or mounted files instead of API access.

A ConfigMap/Secret in namespace A does not automatically take effect in a Pod in namespace B. The client must read the right resource, or a synchronization mechanism must copy the data under a clear policy.

## 11. DNS and discovery API do not replace each other

DNS can reach a Service in another namespace:

~~~text
http://inventory-service.shop.svc.cluster.local:8080
~~~

This approach does not require the application to list Services or EndpointSlices just to find an address. Kubernetes Services and the network layer handle backend routing.

The Discovery API is useful when the application needs:

- A concrete list of instances.
- Metadata for instance selection.
- Dynamic Service IDs.
- Integration with Spring Cloud LoadBalancer.
- Tracking multiple Services by label or namespace.
- Client-side distribution logic.

Selection table:

| Requirement | Approach to consider first |
|---|---|
| Call a Service in a known namespace | Full DNS |
| Call multiple namespaces with a fixed list | Configure multiple URLs/DNS names |
| Find Services by metadata | Discovery API with restricted RBAC |
| Track dynamic tenants | Controller/watcher or scoped discovery |
| Config from another namespace | Config integration with dedicated binding |
| Kubelet health checks | Probes, no discovery API needed |

Do not add cluster-wide discovery simply because a DNS name is longer.

## 12. Troubleshooting multi-namespace issues

When a Service appears in one namespace but not another:

1. Confirm which namespace list the client is actually configured with.
2. Confirm the Service exists in the target namespace.
3. Check the RoleBinding in the namespace containing the Service.
4. Check the Pod's ServiceAccount.
5. Check the API group/resource/verb.
6. Check label selectors and filters.
7. Check EndpointSlices and readiness.
8. Check logs for per-namespace errors vs. whole-client failure.
9. Check the cache and refresh timing.
10. Check whether service IDs collide in name.

Inference table:

| Symptom | Possible cause |
|---|---|
| Current namespace works, other namespace returns 403 | Missing RoleBinding in the other namespace |
| Both namespaces are empty | Wrong property, client, API endpoint, or token |
| Service is visible but instances are empty | No ready endpoints, missing EndpointSlice permission, or wrong filter |
| One namespace causes entire startup to fail | Fail-fast integration or retries without isolation |
| Same Service ID calls the wrong tenant | Missing namespace in identity/service ID |
| Only works locally | Local kubeconfig has broader permissions than the Pod |
| Watch disconnects periodically | Proxy, idle timeout, or reconnect/resync |

A permission check command must use the exact subject and resource namespace:

~~~text
kubectl auth can-i list services \
  --as=system:serviceaccount:platform:gateway-runtime \
  -n shop

kubectl auth can-i list services \
  --as=system:serviceaccount:platform:gateway-runtime \
  -n billing
~~~

The result in one namespace does not represent another namespace.

## 13. Designing fault isolation

In multi-namespace discovery, an error in one namespace should not necessarily remove all Services from the application. Know whether the integration supports:

- Caching stale data per namespace.
- Ignoring single-namespace errors with a warning.
- Independent per-namespace retries.
- Per-namespace timeout bounds.
- A separate health indicator for discovery.
- Falling back to DNS or static configuration.

If all namespaces share one request/stream, a single error can affect the entire cache. If each namespace has its own watcher, connection count increases but isolation improves. This is a trade-off that must be measured against workload and API server capacity.

Do not use liveness to restart a Pod just because one tenant namespace is temporarily unreachable. Readiness should reflect the ability to serve critical requests, not every optional dependency.

## 14. Common mistakes

### "A ClusterRole is always needed for multiple namespaces"

Not necessarily. Multiple RoleBindings sharing a ClusterRole can still constrain scope per namespace.

### "A Role in the Pod's namespace applies to all namespaces"

A Role is strictly namespaced. Reading another namespace requires a corresponding binding in the namespace containing the resource.

### "ServiceAccounts with the same name are the same identity"

Identity includes the namespace. platform/gateway-runtime is different from shop/gateway-runtime.

### "If discovery sees the Service, calls will definitely succeed"

EndpointSlices, ports, readiness, networking, and connection behavior are also required. Service metadata alone does not prove the backend is working.

### "A Service ID does not need a namespace"

If multiple namespaces use the same name, the Service ID must have a way to distinguish them; otherwise the client may pick the wrong instance.

### "Granting cluster-wide read is just read access"

Cluster-wide read still exposes metadata, endpoints, and configurations, while increasing the blast radius if credentials are leaked.

### "DNS does not need a namespace because the Service name is enough"

Short names only work when the search domain and namespace context match. Cross-namespace calls should use full names or explicit configuration.

## 15. Multi-namespace design checklist

- Does the application truly need API discovery, or is DNS sufficient?
- Where is the namespace list configured, and does it change dynamically?
- Does the Service ID distinguish namespaces when names collide?
- Which namespace does the Pod's ServiceAccount belong to?
- Does each resource namespace have a RoleBinding for the right subject?
- Does the Role specify the exact Service/EndpointSlice resources and get/list/watch verbs?
- Were ConfigMap/Secret/Pod permissions accidentally granted?
- Is a ClusterRoleBinding genuinely necessary?
- How do caches, watches, reconnects, and re-lists scale with the number of namespaces?
- Does an error in one namespace cause the entire application to fail?
- Are timeouts and retries independent per namespace?
- Are endpoint readiness and ports verified?
- Do local tests use broader credentials than production?
- Do metrics show which namespace failed without exposing Secrets?
- When a tenant is deleted or loses permissions, how is stale cache data evicted?

Multi-namespace discovery is simultaneously a decision about data scope, RBAC permissions, and operational cost. When the namespace is explicitly built into identity, bindings, and caches, Spring Cloud Kubernetes can support multi-tenant discovery and configuration while preserving access boundaries, debuggability, and predictable behavior when a namespace experiences an outage.
