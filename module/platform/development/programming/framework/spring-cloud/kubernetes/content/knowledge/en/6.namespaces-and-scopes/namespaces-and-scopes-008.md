# Narrowing Query Scope with Labels and Filters

## 1. Why does query scope need to be constrained?

A Spring application in `SPRING_CLOUD_KUBERNETES` can query the Kubernetes API for discovery, reading ConfigMaps and Secrets, or watching changes. If the client queries the entire cluster when it only needs a few resources, request cost, data volume, RBAC permissions, and information exposure risk all increase.

Labels, namespaces, and filters turn a vague requirement like "find inventory service" into a scoped query:

```mermaid
flowchart LR
    Need[Application need] --> NS[Restricted namespace]
    NS --> Label[Label selector]
    Label --> Type[Resource type and name]
    Type --> RBAC[Minimal RBAC]
    RBAC --> Result[Discovery/config result]
```

Narrowing scope is not only a performance optimization. It is a security and correctness decision: a client should not see another team's services, unrelated Secrets, or production Pods while running in test.

## 2. Four filtering layers that should work together

| Layer | Question | Example |
| --- | --- | --- |
| Namespace | Search within which scope? | `orders-test` |
| Resource type | Search for which kind of object? | Service, ConfigMap, Secret |
| Label selector | Select only which group? | `app.kubernetes.io/part-of=commerce` |
| Name or field | Is a specific object needed? | `order-settings` |

Namespace is usually the first filtering layer. Labels select a group of resources within the namespace. Resource name is the narrowest filter when the application knows the exact object to read. Not every API or starter supports the same selector types; you must verify the implementation and version.

## 3. Designing queryable labels

Labels should have stable semantics and be applied consistently:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: order-service
    app.kubernetes.io/instance: orders-test
    app.kubernetes.io/component: backend
    app.kubernetes.io/part-of: commerce
    environment: test
```

The `name` label identifies the application, `instance` distinguishes deployments, `component` describes the role, `part-of` groups the system, and `environment` separates environments. Choose labels that controllers and tools actually use; do not stuff long or sensitive values into labels.

Label selectors use structured data to select objects. Annotations are suitable for supplementary information, not as a replacement for selectors. To filter Services by group, place labels on the Service; to filter Pods, place labels on the Pod template.

## 4. Namespace first, labels second

Example searching only for Services in the test namespace:

```text
Namespace: orders-test
Selector: app.kubernetes.io/part-of=commerce
Resource: Service
```

In the application, the namespace should be explicitly configured per profile or environment. Do not let a local kubeconfig implicitly decide the production namespace. The Pod's namespace must also match where the ConfigMaps, Secrets, and Services the client needs to read reside.

Reading multiple namespaces can be a valid requirement, but you must explicitly declare the list and grant corresponding permissions. Do not enable `all namespaces` simply because a specific namespace is returning empty; check the name, selector, RBAC, and readiness first.

## 5. Equality-based and set-based selectors

Equality-based selectors:

```text
app.kubernetes.io/name=order-service
environment=test
```

Set-based selectors:

```text
environment in (test, staging)
tier notin (batch)
```

Equality-based selectors fit when you want an exact value. Set-based selectors are useful when a group of environments shares a policy, but they have a wider scope and can select the wrong objects if labels are inconsistent.

Not every API client or starter accepts selectors under the same property. Some integrations filter Services by label; some only support namespace, name, or annotations under their own model. Distinguish selectors supported by the Kubernetes API from filters that the Spring Cloud Kubernetes implementation actually passes down.

## 6. DiscoveryClient and service filters

DiscoveryClient can supply a list of ServiceInstances to the application. When using Spring Cloud Kubernetes, determine which resources are read, which namespaces are searched, and which labels filter services.

```text
Discovery scope:
  namespace = orders-test
  service label = app.kubernetes.io/part-of=commerce
  environment = test
  readiness = accept only eligible endpoints
```

Do not assume DiscoveryClient always reads Pods directly. An implementation may rely on Services or related resources. Therefore, label filters must be placed on the exact object that the implementation uses.

Spring Cloud LoadBalancer only chooses from the instance list supplied by discovery. If the list already includes resources from the wrong namespace or environment, LoadBalancer cannot fix it automatically. Verify scope before tuning instance-selection strategies.

## 7. ConfigMap and Secret: query by name when known

If the application only needs one specific ConfigMap, reading by name is usually narrower than listing all ConfigMaps and filtering in code:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: orders-test
  labels:
    app.kubernetes.io/name: order-service
data:
  orders.max-items: "20"
```

A Pod in the same namespace can reference the ConfigMap by name:

```yaml
envFrom:
  - configMapRef:
      name: order-settings
```

Secrets also need an explicit name and namespace scope. Do not list all Secrets to search for a needed key. For sensitive data, narrowing query scope also reduces the chance of the client seeing unrelated data.

If Configuration Watcher needs to monitor a group of ConfigMaps, a label selector can be useful when the implementation supports it. If watching only a single ConfigMap, watching by name or specific resource is usually easier to audit than watching the entire namespace.

## 8. RBAC must match the filter

A label selector does not replace RBAC. The selector narrows the results requested by the client; RBAC decides whether the client is allowed to call the API.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: orders-test
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
```

`resourceNames` permissions fit when the application knows the exact ConfigMap. If the implementation requires `list` to filter by label, the Role must include list permission; in that case, evaluate whether listing across the entire namespace exposes metadata too broadly.

Do not grant `cluster-admin` to fix a selector error. Do not grant `list` on Secrets if the application only needs `get` on one Secret. Filters and permissions must be designed together.

## 9. List, get, and watch are not the same

| Operation | Purpose | Scope risk |
| --- | --- | --- |
| `get` by name | Read a resource with a known name | Narrowest |
| `list` with selector | Fetch a group of resources | Can return large metadata |
| `list` without selector | Fetch all resources in scope | Broad, expensive in API calls and permissions |
| `watch` with selector | Track changes for a group | Long-lived connection and continuous events |
| Broad `watch` | Track many resources | Increases load and hard to audit |

Choose operations according to requirements. A watcher needing resync may list periodically, yet its scope must be bounded. A startup request needing only a single ConfigMap should not open a namespace-wide watch.

## 10. Filters and namespaces by profile

Local, test, and cluster profiles should each have their own scope:

```yaml
# application-test.yml
app:
  kubernetes:
    namespace: orders-test
    service-selector: app.kubernetes.io/part-of=commerce
```

```yaml
# application-prod.yml
app:
  kubernetes:
    namespace: orders-prod
    service-selector: app.kubernetes.io/part-of=commerce
```

`app.kubernetes.*` in the example is application configuration, not default property names of the integration. Spring Cloud Kubernetes properties must use the exact names supported by the version.

Do not embed a production selector inside an image used for testing. The environment's Deployment or ConfigMap should provide the namespace and selector. Also verify the effective value when multiple configuration sources define the same key.

## 11. Avoid filtering in code after listing everything

An anti-pattern is listing an entire namespace and using a Java stream to filter `app` or `environment`. This causes the client to receive unnecessary data, requires broader permissions, and can expose metadata before filtering.

A better approach is pushing the selector down to the API if the client and implementation support it:

```text
API request:
  namespace = orders-test
  labelSelector = app.kubernetes.io/name=order-service

Application receives:
  only resources matching the scope
```

If the starter does not support the required selector, consider reading resources by name, adjusting the label contract, or creating an adapter that restricts the data. Do not treat post-fetch filtering as equivalent to server-side query scoping.

## 12. Annotations are not selectors

Annotations can hold checksums, release identifiers, or directives for controllers. Services and DiscoveryClient only filter by annotation if a specific implementation supports it. Do not place selection criteria in annotations and expect label selectors to read them.

```yaml
metadata:
  labels:
    app.kubernetes.io/name: order-service
  annotations:
    app.example.com/release: "2026.11.24.1"
```

In this example, labels are used for service selection; annotations are only for observation or processing by controllers that support that key. Sensitive data should never be placed in labels or annotations.

## 13. Filters for Services and Pods

Service selectors typically select Pods. Discovery may read Services. These two layers need consistent labels, though not necessarily identical selectors:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: order-service
  namespace: orders-test
  labels:
    app.kubernetes.io/name: order-service
    app.kubernetes.io/part-of: commerce
spec:
  selector:
    app.kubernetes.io/name: order-service
    environment: test
```

The Pod template must have the labels required by the Service selector. If DiscoveryClient filters Services by `part-of=commerce`, the Service must also carry that label. If the Service selector filters Pods by `environment=test`, Pods must carry the corresponding label.

Changing identifying labels can cause endpoints to disappear or discovery to stop seeing a service. Review label changes as behavioral changes, not mere metadata tweaks.

## 14. Filters and readiness

Labels only state which group a resource belongs to; readiness states whether a Pod is ready to serve. Discovery or Services need to combine both aspects according to the implementation's behavior:

```text
Right namespace + right labels + right selector + Pod Ready
        → endpoint eligible to serve
```

A Pod with the right labels that fails readiness should not be considered a healthy endpoint. Conversely, a Ready Pod cannot fix wrong labels. When discovery is empty, inspect scope, selectors, and endpoint status together.

## 15. Configuration Watcher and filters

The watcher needs to constrain namespace and resources so it does not receive every change. When watching by label, labels must remain stable throughout the resource's lifecycle. If labels change mid-rollout, the watcher may stop tracking a resource or pick up unexpected resources.

Test the watcher against these cases:

1. Resources in the right namespace with the right label emit events.
2. Resources in another namespace do not emit events to the application.
3. Resources without the label are not selected when the selector requires that label.
4. Data changes trigger the proper refresh path.
5. Reconnects do not create duplicate watchers.
6. Events do not log Secret values.

Do not assume every version shares the same filter properties. Read the documentation for the release in use and verify behavior in a test namespace.

## 16. Cross-namespace and filters

Reading multiple namespaces can be valid for a shared platform, yet requires an explicit list:

```text
discovery namespaces = [orders-test, inventory-test]
config namespace     = orders-test
secret namespace     = orders-test
```

Do not use `all namespaces` if only two namespaces are needed. Multi-namespace access may require a ClusterRole or multiple RoleBindings, complicating permissions and auditing.

Calling a Service cross-namespace via DNS is one thing; listing Secrets or ConfigMaps cross-namespace via the API is another. Both require appropriate NetworkPolicies or RBAC along their respective paths.

## 17. Observation and diagnostics

| Symptom | Check |
| --- | --- |
| Discovery sees too many services | Namespace, label selector, and resource type |
| Empty discovery | Namespace, selector, readiness, RBAC, and implementation |
| ConfigMap cannot be read | Name, namespace, key, and get/list permissions |
| Watcher receives unrelated events | Scope, selector, and resource labels |
| `403 Forbidden` after adding a filter | Verbs needed for selector and RoleBinding |
| API server overloaded | List/watch scope, Pod count, and retries |
| Calling wrong environment | Profile, full DNS, and environment label |

Illustrative diagnostic commands:

```text
kubectl get services -n orders-test -l app.kubernetes.io/part-of=commerce
kubectl get pods -n orders-test -l app.kubernetes.io/name=order-service
kubectl get configmaps -n orders-test -l app.kubernetes.io/name=order-service
kubectl auth can-i list services --as=system:serviceaccount:orders-test:order-service -n orders-test
```

Always specify the namespace and selector when checking. A result from the default namespace does not represent test or production workloads.

## 18. Testing query scope

Integration tests should use an isolated namespace and fixtures with explicit labels:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-it-example
  labels:
    purpose: integration
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-service
  namespace: orders-it-example
  labels:
    app.kubernetes.io/part-of: commerce
    environment: test
```

Tests must prove that services with matching labels are selected, services with different labels are excluded, and services in other namespaces do not leak into results. Tests should also verify permissions when a selector requires list instead of get.

Do not run tests against production namespaces or use production Secrets to prove filters. Cleaning up by test namespace prevents stale fixtures from skewing results.

## 19. Release-specific limitations

Support for passing label selectors, namespace lists, resource types, and watcher filters can vary by Spring Cloud Kubernetes version and client implementation. When upgrading versions:

1. Read the target version's configuration reference.
2. Confirm filter properties are still supported.
3. Check whether selectors are pushed to the API or filtered after listing.
4. Check whether RBAC needs `get`, `list`, or `watch`.
5. Run tests across multiple namespaces and labels.
6. Observe API requests, startup logs, and discovery results.

Do not copy filter properties from old blog posts. If a filter is unsupported, use resource names, an explicit adapter, or adjust the label contract rather than opening cluster-wide scope.

## 20. Self-check

### How do namespaces and labels differ?

Namespaces establish logical scopes; labels select and group resources within those scopes. The two mechanisms complement rather than replace each other.

### Do selectors replace RBAC?

No. Selectors narrow query results; RBAC decides whether the client is allowed to call the API with that resource and verb.

### Why is listing an entire namespace and filtering in code bad?

The client already receives overly broad data, needs broader permissions, wastes API calls, and can expose unnecessary metadata. Filtering at the API or reading by name is usually narrower.

### Can annotations be used for a Service to select Pods?

Service selectors use labels. Annotations only take effect if a specific controller or implementation supports them.

### When is multi-namespace discovery needed?

When the application genuinely needs to find services in multiple namespaces. You must configure an explicit list, grant matching permissions, and test to avoid cross-environment mix-ups.

### Do matching labels guarantee an endpoint is ready?

No. You must also check readiness, Service selectors, ports, and endpoint status.

## Conclusion

Narrowing query scope using namespaces, resource types, label selectors, and resource names helps `SPRING_CLOUD_KUBERNETES` reduce API load, minimize RBAC permissions, and avoid reading the wrong data. DiscoveryClient, ConfigMap, Secret, and Configuration Watcher each need a dedicated scope per feature; Spring Cloud LoadBalancer only operates on the instance list provided by discovery.

Push selectors down to the API when supported by the implementation, use `get` by name when the resource is known, avoid listing an entire scope and filtering in code, and test labels, namespaces, readiness, and RBAC in an isolated namespace. Clear filters turn query scope into a contract that can be reviewed and operated reliably.
