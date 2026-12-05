# Duplicate Resource Names Across Namespaces

Kubernetes allows multiple namespaces to have resources with the same name. `catalog-settings` in the `shop` namespace and `catalog-settings` in the `test` namespace are two different ConfigMaps. `inventory-service` in `shop` and `inventory-service` in `sandbox` are also two different Services, even though they share the same `metadata.name`.

This lesson belongs to the **Namespaces and Scopes** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module covers integrating Spring applications with Kubernetes via `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; understanding name scope is a prerequisite for those features to read the right resources and avoid accidentally picking up configuration or endpoints from another environment.

The objectives of this lesson are:

- distinguish namespaced resource names from cluster-scoped resources;
- understand default namespaces for requests, DNS, and Java clients;
- design explicit resource references across namespaces;
- diagnose `NotFound`, `Forbidden`, and calling the wrong resource with the same name;
- constrain RBAC by namespace and avoid treating a resource name as a cluster-wide identifier.

## 1. A short name is not a complete identifier

The full identifier of a namespaced resource typically consists of:

```text
(apiGroup, resource, namespace, name)
```

For example, two ConfigMaps:

```text
(core, configmaps, shop, catalog-settings)
(core, configmaps, test, catalog-settings)
```

The name `catalog-settings` is identical, yet the namespaces differ so the objects are distinct. For Services, DNS addresses also include the namespace when cross-namespace calls are needed:

```text
inventory-service.shop
inventory-service.test
```

```mermaid
flowchart LR
    A[ConfigMap catalog-settings] --> S[namespace shop]
    B[ConfigMap catalog-settings] --> T[namespace test]
    C[catalog-service] -->|shop/catalog-settings| S
    D[test runner] -->|test/catalog-settings| T
```

An application that only sees a short name via configuration cannot know the target without knowing the namespace and API group. Therefore, every Kubernetes adapter should treat the namespace as part of its input rather than inferring it implicitly from the resource name.

## 2. Namespaced and cluster-scoped resources

Not every resource has a namespace:

| Kind | Examples | Is namespace meaningful? |
|---|---|---|
| Namespaced | Pod, Service, ConfigMap, Secret, Deployment, Role | Yes |
| Cluster-scoped | Node, Namespace, PersistentVolume, ClusterRole | No |

A Role applies only within the namespace where the Role exists. A ClusterRole does not automatically grant permissions to any subject without an appropriate binding. A namespaced `RoleBinding` can reference a ClusterRole, yet the binding scope must still be read from the actual manifest.

Do not add a `namespace` field to a cluster-scoped resource assuming it will narrow the object's scope. Conversely, do not omit the namespace when calling a namespaced resource if the client lacks an accurate default namespace.

## 3. Why duplicate names are useful

Reusing names across namespaces lets each environment keep a stable internal contract:

```text
shop/catalog-settings
test/catalog-settings
staging/catalog-settings
```

Deployments in each namespace can use the same ConfigMap name while holding different data. This is convenient when manifests are templated per environment, yet it also creates risk if an application queries the wrong namespace.

A common pattern:

| Namespace | Application | ConfigMap | Service |
|---|---|---|---|
| `shop` | catalog production-like | `catalog-settings` | `inventory-service` |
| `test` | catalog integration test | `catalog-settings` | `inventory-service` |
| `sandbox` | catalog developer | `catalog-settings` | `inventory-service` |

Stable short names keep code unchanged across environments. The namespace must be injected from the Deployment, context, or deployment profile. Do not hardcode a fixed production namespace in Java code if the same image runs across multiple environments.

## 4. Namespace in ConfigMaps and Secrets

A Pod can only reference ConfigMaps/Secrets in the same namespace via standard `configMapKeyRef`, `secretKeyRef`, or volume references. For example, a Deployment in `shop` references:

```yaml
env:
  - name: CATALOG_MESSAGE
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: welcome-message
```

Kubernetes looks up `catalog-settings` in the Pod's namespace, not an object with the same name in `test`.

Volumes also resolve resource names within the Pod's namespace:

```yaml
volumes:
  - name: catalog-config
    configMap:
      name: catalog-settings
```

If a Pod needs to read a ConfigMap/Secret from another namespace via the API, the application must call the API with an explicit namespace and the ServiceAccount must have permissions in the target namespace. You cannot use a volume reference to cross namespace boundaries.

## 5. Service DNS when names collide

A Service provides both short and fully qualified DNS forms. If `catalog-service` in `shop` calls `inventory-service`, the resolver typically searches the current namespace first. To call the Service of the same name in `test`, explicitly specify the namespace:

```text
http://inventory-service.shop:8080
http://inventory-service.test:8080
```

The fully qualified name usually takes the form:

```text
inventory-service.shop.svc.cluster.local
```

The cluster domain can be configured differently, so do not treat `cluster.local` as an invariant across every cluster.

```mermaid
flowchart TD
    A[inventory-service] -->|client in shop| B[inventory-service.shop]
    C[inventory-service.test] --> D[Service namespace test]
    B --> E[Service namespace shop]
```

If a client in `shop` calls `inventory-service` and receives an unexpected response, do not immediately conclude the Service is broken. The client might be calling the right name while `shop`'s backend differs from `test`'s backend, or the base URL configuration might point to the wrong namespace.

## 6. Default namespace in a Java client

A Java client can often receive its namespace at multiple layers:

```text
1. Namespace passed directly in the request
2. Namespace set on the resource operation/client scope
3. Namespace from kubeconfig context or in-cluster config
4. Library default namespace
```

The exact precedence and API depend on Fabric8, the Kubernetes Java Client, and the version. When a request omits the namespace, be certain which value is used.

Conceptual example with a fluent client:

```java
ConfigMap settings = client.configMaps()
        .inNamespace("shop")
        .withName("catalog-settings")
        .get();
```

This is safer than relying on an implicit default namespace when a business adapter handles multiple environments. If the namespace comes from configuration, validate the value and never allow untrusted user input to freely select privileged namespaces.

For out-of-cluster clients, the namespace in the kubeconfig context may merely be a default. It does not replace explicitly specifying the namespace required by a feature, especially when discovery or configuration reads across namespaces.

## 7. Duplicate names and Spring `Environment`

Spring can load configuration from packaged files, environment variables, mounted ConfigMaps, or the Kubernetes API. If two ConfigMaps share the same name in two namespaces, the Java client must pick the namespace before data reaches `Environment`.

```text
application startup
  → namespace is selected
  → read namespace/catalog-settings
  → parse data
  → Spring Environment
  → configuration beans
```

A well-formatted value from the wrong namespace can still bind cleanly. This is a subtle failure mode: the application does not crash, yet it behaves differently from the intended environment.

Safely log metadata such as:

```text
config-resource=catalog-settings
config-namespace=shop
config-source=api
```

Do not log Secret values or entire ConfigMap objects if they contain sensitive data. If configuration is mounted as files, file paths do not indicate the namespace; cross-check the Pod's volume source.

## 8. Discovery and namespaces

`DiscoveryClient` can search for Services in one namespace or multiple namespaces depending on configuration and permissions. When two Services share the same name, the discovery list must retain enough namespace metadata or use explicit filtering conventions.

```text
inventory-service/shop
inventory-service/test
```

If an adapter only stores the name `inventory-service` and drops the namespace, instance selection can become nondeterministic. An internal DTO should retain at least:

```java
record DiscoveredTarget(
        String serviceName,
        String namespace,
        String host,
        int port,
        boolean ready) {
}
```

When using Spring Cloud LoadBalancer, the service identifier usually needs a unique convention. If multiple namespaces are discovered together, decide whether the namespace belongs in the service ID, in a filter, or in a dedicated client. Never allow two identically named Services to merge into the same pool unintentionally.

Discovery also requires properly scoped permissions:

```yaml
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

If the Role only exists in `shop`, the client cannot freely list Services in `test`. Granting a ClusterRole merely because multiple namespaces exist widens permissions and makes misconfigurations harder to spot.

## 9. RBAC and namespace scope

Example Role to read ConfigMaps only in `shop`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

The RoleBinding must also reside in `shop` to grant namespaced permissions to the Pod:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-app
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
```

This binding does not grant permission to read `test/catalog-settings`. If the application genuinely needs two namespaces, you can use two constrained RoleBindings or a reviewed ClusterRoleBinding design, but treat that as an intentional scope expansion.

## 10. Cross-namespace references are not always allowed

Some resource fields accept a resource name without supporting another namespace. For instance, a Pod in `shop` cannot use `configMapKeyRef` to reference a ConfigMap in `test` by writing `test/catalog-settings` in the `name` field. That field expects an object name inside the Pod's own namespace.

When data from another namespace is needed, options include:

| Approach | Characteristics |
|---|---|
| Copy data into the application's namespace | Clear scope, requires a sync mechanism |
| Read via the Kubernetes API | Requires a client, cross-namespace RBAC, and cache handling |
| Use a central configuration service | Decouples lifecycles, adds a network dependency |
| Use Secrets/configs mounted in the same namespace | Simple for runtime, manages distribution separately |

Do not embed another namespace into a name field and expect Kubernetes to resolve it automatically. When reading via the API, do not open cluster-wide permissions if only a few namespaces are needed.

## 11. Namespaces in deployment environments

You can reuse the same logical manifest across multiple namespaces by templating values:

```yaml
metadata:
  name: catalog-settings
  namespace: ${TARGET_NAMESPACE}
```

How variables are substituted depends on the deployment tool; the snippet above is illustrative. What must be controlled is that all related resources use the same target namespace:

```text
Deployment namespace N
  → ServiceAccount namespace N
  → ConfigMap/Secret namespace N
  → Service namespace N
  → Role/RoleBinding namespace N
```

A Deployment in `shop` and a Service in `test` may both apply cleanly without forming the intended system. Likewise, a RoleBinding in `shop` does not grant permissions to the `catalog-app` ServiceAccount in `test` if the subject namespace is wrong.

## 12. Verifying when names collide

When an application reads the wrong resource, inspect the full identifying key:

```text
cluster/API server
apiGroup
resource type
namespace
name
resourceVersion if needed
```

A verification workflow:

1. Identify the running Pod and ServiceAccount.
2. Identify the Pod's namespace from runtime metadata.
3. Identify the namespace passed by the client in the request.
4. Record the resource name and API group.
5. Compare objects of the same name in each namespace.
6. Check the identity's Roles/RoleBindings.
7. Inspect non-sensitive data or metadata to prove the source.

If using an out-of-cluster kubeconfig, also inspect the context and endpoint. Many "wrong namespace read" bugs actually happen because the client is calling a different cluster where the resource name also exists.

## 13. Symptom matrix

| Symptom | Possible cause | How to distinguish |
|---|---|---|
| `NotFound` even though resource "exists" | Right name, wrong namespace/cluster | Print cluster/namespace metadata safely |
| Read succeeds but configuration is wrong | Duplicate name in another namespace | Compare non-sensitive values and request namespace |
| DNS calls right name but wrong backend | Same-named Service in current namespace | Use explicit FQDN/namespace |
| `Forbidden` when reading another namespace | Role only covers the current namespace | Run AccessReview against target namespace |
| Pod cannot mount ConfigMap | ConfigMap in different namespace or wrong key | Volume references always follow Pod namespace |
| Discovery missing instances | Wrong permissions/resource/namespace filter | Inspect Service, EndpointSlice, and readiness |
| CI reads differently from local | Different context/current namespace | Log filtered context/endpoint |
| Watch receives changes from wrong environment | Watch scope too broad or wrong namespace | Record resource + namespace in events |

`NotFound` and `Forbidden` should not be lumped together as "resource unusable." `NotFound` may indicate a wrong name or wrong namespace; `Forbidden` shows the request was rejected by authorization.

## 14. Designing clearly scoped configuration properties

An application configuration can keep the namespace as an explicit attribute:

```yaml
spring:
  cloud:
    kubernetes:
      client:
        namespace: shop

catalog:
  settings:
    name: catalog-settings
    namespace: shop
```

Illustrative property names must be mapped to the actual starter/version. If the namespace is shared, avoid declaring two independent values that can drift apart. You can create an internal configuration record:

```java
record KubernetesResourceRef(String namespace, String name) {
    KubernetesResourceRef {
        if (namespace == null || namespace.isBlank()) {
            throw new IllegalArgumentException("namespace is required");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("resource name is required");
        }
    }
}
```

The adapter accepts `KubernetesResourceRef` instead of taking only a name and implicitly pulling the namespace from global context. This makes testing and code review easier.

## 15. Resource names in ConfigMap, Secret, and Service

You can follow the same naming convention in every namespace, but never treat a name as globally unique:

```text
shop/catalog-settings
shop/catalog-credentials
shop/inventory-service

test/catalog-settings
test/catalog-credentials
test/inventory-service
```

A log entry showing only `resource=catalog-settings` is not enough to trace the source. Logs should record `namespace=shop` and `resourceType=ConfigMap`, without logging Secret values.

When building caches, keys must include the namespace:

```text
Wrong: cache["inventory-service"]
Right: cache["shop/inventory-service"]
```

If a discovery cache omits the namespace, data from one environment can overwrite another environment inside the same process or shared cache backend.

## 16. Namespace and Configuration Watcher

The watcher must have a clear scope. If the watcher monitors `catalog-settings` in `shop`, an event from `test/catalog-settings` must not trigger a refresh on the `shop` Pod.

```text
watch key = (apiGroup, resource, namespace, name)
  → MODIFIED event with matching key
  → update cache/beans for the right application
```

If watching multiple namespaces, the event payload or cache key must preserve the namespace. On reconnect, resyncs must keep the exact same scope; do not list the whole cluster and filter by short name.

Using separate watchers per namespace can simplify RBAC and processing, at the cost of more connections. A cluster-wide watcher can reduce watch count, but broadens permissions and complexity. Choose based on namespace count, resource count, and security requirements.

## 17. Namespace and Spring Cloud LoadBalancer

If discovery returns multiple Services with the same name from multiple namespaces, LoadBalancer needs an unambiguous service ID. Possible approaches include:

```text
inventory-service@shop
inventory-service@test
```

or creating a discovery client pinned to a single namespace so the service ID remains `inventory-service` within each application. Do not mix the two strategies in the same process without clear precedence rules.

When calling DNS directly, the namespace is in the hostname. When using discovery, the namespace may be in a filter or metadata. The two models must not be treated as the same configuration string:

| Model | Target identifier |
|---|---|
| DNS | `inventory-service.shop` |
| Single-namespace discovery | `inventory-service` with scope `shop` |
| Multi-namespace discovery | service ID + namespace/metadata |

## 18. How do duplicate cluster-scoped resource names differ?

Namespace itself is a cluster-scoped resource. Two Namespaces cannot share the same name in a single cluster. Nodes, PersistentVolumes, and ClusterRoles are also not isolated by namespaces.

This affects RBAC:

- A namespaced Role cannot manage the Namespace resource;
- reading Namespaces requires permissions on a cluster-scoped resource;
- a ClusterRoleBinding can grant a very broad scope;
- do not use a namespace field to "narrow the scope" of a cluster-scoped resource.

If an application only needs to read ConfigMaps in `shop`, do not grant permissions to list Namespaces or perform cluster-wide discovery unless a feature genuinely requires it.

## 19. Lab exercise to verify duplicate names

A safe practice exercise can use non-sensitive data:

1. Create namespaces `shop` and `test`.
2. Create the `catalog-settings` ConfigMap in both with `environment: shop` and `environment: test`.
3. Use the same short name in two clients configured with different namespaces.
4. Use the fully qualified Service name for a cross-namespace call.
5. Grant a Role only in `shop` and attempt to read `test`.
6. Test discovery with a namespace filter.
7. Modify the `test` ConfigMap and confirm the `shop` watcher does not refresh.

Results to record:

```text
request namespace
resource name
identity
response status
non-sensitive environment value
```

Do not use real Secrets and do not use cluster-admin permissions for the lab.

## 20. Manifest and code review checklist

- [ ] Every namespaced resource has an explicit namespace or derives it from a controlled source.
- [ ] `metadata.name` is not treated as unique cluster-wide.
- [ ] Cross-namespace DNS uses hostnames with the appropriate namespace.
- [ ] ConfigMap/Secret references inside a Pod point to the same namespace per Kubernetes rules.
- [ ] Client API calls explicitly pass the namespace for important requests.
- [ ] Cache keys and discovery identities include the namespace when needed.
- [ ] Roles/RoleBindings specify the correct namespace and subject.
- [ ] Cross-namespace permissions are granted intentionally without arbitrary wildcards.
- [ ] Watch events and resyncs preserve full namespace scope.
- [ ] Logs include resource type/name/namespace without secret data.
- [ ] Tests cover two resources with the same name in two namespaces.
- [ ] `NotFound`, `Forbidden`, `Unauthorized`, and DNS errors are clearly distinguished.

## 21. Conclusion

A resource name in Kubernetes only has complete meaning when paired with the resource type, API group, and—if namespaced—its namespace. Having `catalog-settings` or `inventory-service` in two namespaces is normal; bugs happen when applications drop the namespace in requests, DNS, caches, discovery, or watchers.

Spring Cloud Kubernetes must treat the namespace as part of both configuration and permissions. Pass scope explicitly, use qualified DNS for cross-namespace calls, constrain Roles by namespace, keep the namespace in cache/discovery keys, and verify against the actual runtime identity.

When reviewing a Kubernetes integration, asking "what is the resource name?" is not enough. The right questions are: what resource type is it, which API group does it belong to, which cluster, which namespace, which identity accesses it, and which verb is the request using? Answering all of these prevents reading the wrong environment and keeps permissions strictly to what is necessary.
