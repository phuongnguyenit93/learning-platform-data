# Explicit Namespace Configuration per Feature

## 1. Namespaces should not be left to default

In Kubernetes, a namespace is a logical scope for namespaced resources. A Spring application in `SPRING_CLOUD_KUBERNETES` can use namespaces for Deployment, Service, ConfigMap, Secret, ServiceAccount, Role, and discovery. If one component uses a default namespace while another uses a configured namespace, the application may start up but read the wrong resource or receive an empty list.

Explicit namespace configuration does not necessarily mean every feature must be in a different namespace. It means each feature has a clear namespace source, is verified, and has corresponding permissions.

```mermaid
flowchart TD
    App[Spring Application] --> Discovery[Discovery namespace]
    App --> Config[ConfigMap namespace]
    App --> Secret[Secret namespace]
    App --> Runtime[Pod and Service namespace]
    Discovery --> RBAC1[Discovery permissions]
    Config --> RBAC2[ConfigMap permissions]
    Secret --> RBAC3[Secret permissions]
```

## 2. Classifying features and resources

| Feature | Commonly used resources | Namespace to specify |
| --- | --- | --- |
| Running workload | Deployment, ReplicaSet, Pod | Deployment namespace |
| Calling service | Service, EndpointSlice | Target service namespace |
| Discovery | Service or discovery resource | Allowed namespaces to search |
| Configuration | ConfigMap | Configuration namespace |
| Sensitive data | Secret | Secret namespace |
| Identity | ServiceAccount | Pod namespace |
| Namespaced permissions | Role, RoleBinding | Protected namespace |
| Watching changes | ConfigMap/Secret watcher | Namespace of watched resources |

An application may use the same `orders-test` for every feature, yet you should still specify it explicitly so you do not rely on defaults. If discovery reads multiple namespaces while Secret only reads one namespace, those two scopes must be represented and granted permissions separately.

## 3. Namespace of Deployment and Pod

Deployment, Pod, Service, and ConfigMap are typically namespaced resources. A Pod's namespace is determined when the Pod is created from the Deployment's template; `serviceAccountName` is looked up in the Pod's namespace.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders-test
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: order-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-service
    spec:
      serviceAccountName: order-service
      containers:
        - name: order-service
          image: registry.example.invalid/team/order-service:replace-me
```

A Pod does not automatically move to another namespace because the application sets a runtime property. Moving a workload is a decision of the manifest or deployment controller. The `order-service` ServiceAccount in `orders-test` is different from a ServiceAccount of the same name in `orders-prod`; the Kubernetes client uses the Pod's identity, so both pieces of information must be checked together.

## 4. Service and DNS by namespace

Short Service DNS names are usually resolved in the current namespace. When calling a Service in another namespace, explicitly specify the namespace in the DNS name:

```text
http://inventory-service.orders-test.svc:8080
http://inventory-service.orders-prod.svc:8080
```

A cluster profile can set explicit URLs:

```yaml
inventory:
  base-url: http://inventory-service.orders-test.svc:8080
```

A Service selector only matches Pods in the Service's own namespace. If `order-service` in `orders-test` calls a Service of the same name in `orders-prod`, that is a DNS request to another namespace, not a cross-namespace selector.

Cross-namespace calls need to be evaluated for NetworkPolicy, routing, auditing, ownership, and the risk of calling the wrong environment. A full URL makes the intent clearer than a short Service name.

## 5. Explicit discovery namespace

DiscoveryClient can search for services in the current namespace, a designated namespace, or multiple namespaces depending on the implementation and version. Do not assume a property from one release applies to every release.

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: true
        namespace: orders-test
```

The snippet above illustrates the idea; property names and multi-namespace support must be cross-checked against the selected version. If a property is not supported, the application may ignore it and use the default.

When discovery reads multiple namespaces, you must answer:

- Which namespaces are allowed to be searched?
- Which resources are read to create a ServiceInstance?
- Is there filtering by labels or annotations?
- Are Pods that are not ready excluded?
- Does the ServiceAccount have permissions in every namespace?
- Does an error in one namespace fail discovery entirely or get skipped?

A broad scope increases permissions and the number of API requests. If you only need to call two services in `orders-test`, a specific namespace is easier to secure than reading the entire cluster.

## 6. Explicit ConfigMap namespace

A ConfigMap must reside in the namespace that the Pod references or that the integration is configured to read. With `envFrom`, the ConfigMap name is resolved in the Pod's namespace:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: orders-test
data:
  INVENTORY_BASE_URL: http://inventory-service.orders-test.svc:8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders-test
spec:
  template:
    spec:
      containers:
        - name: order-service
          image: registry.example.invalid/team/order-service:replace-me
          envFrom:
            - configMapRef:
                name: order-settings
```

A Deployment in `orders-prod` cannot simply reference `order-settings` in `orders-test` via `configMapRef`. To use configuration from another namespace, you need to create a managed copy in the target namespace or have the integration read via the API with explicit permissions.

If Spring Cloud Kubernetes reads ConfigMaps via the API, the namespace configured for the integration and the resource namespace must match. Distinguish `NotFound` from `Forbidden`; the two errors require different handling.

## 7. Secret namespace and sensitive data

A database Secret in `orders-test` cannot automatically be used by a Pod in `orders-prod` just because it has the same name:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: order-database
  namespace: orders-test
type: Opaque
stringData:
  username: orders_test
  password: replace-me
```

The manifest only illustrates the structure; do not commit real passwords. Namespaces help partition administration, but do not replace encryption at rest, RBAC, and log redaction.

If the integration reads Secrets via the API, only grant permissions in the namespace containing the Secret. If using env or volumes, the Pod spec and kubelet distribute the data; the application does not need API permissions just to read mounted values.

## 8. RBAC by feature namespace

A namespaced Role only grants permissions within the Role's namespace. A RoleBinding is also created in that namespace to assign permissions:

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
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: orders-test
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: orders-test
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
```

The subject is the Pod's ServiceAccount; the Role represents permissions in `orders-test`. If discovery needs to read Services in `inventory-test`, you must grant permissions in that namespace or use a cluster-scoped design with clear justification.

Do not resolve cross-namespace errors with `cluster-admin`. Explicitly document which resource, which verb, and which namespace each feature requires.

## 9. Configuration Watcher and scope

The watcher needs to know which resources and namespaces are being watched. If the `order-settings` ConfigMap is in `orders-test`, the watcher must read that exact namespace. If the watcher runs in a separate Pod, the watcher's ServiceAccount may differ from the application's ServiceAccount.

```text
Watcher ServiceAccount → get/list/watch ConfigMap in orders-test
Application ServiceAccount → discovery or Secret permissions for the application
```

Do not combine all permissions into the application's ServiceAccount just because the watcher and the application are in the same system. Separating identities makes auditing and revoking permissions easier.

Watch events, reconnects, and resyncs may depend on version. A broad scope causes the watcher to receive more events and increases API cost. Choose the smallest scope that satisfies refresh requirements.

## 10. Namespace and Spring profiles

Profiles help local, test, and cluster environments use clear namespaces:

```yaml
# application-local.yml
spring:
  cloud:
    kubernetes:
      enabled: false
app:
  target-namespace: local
```

```yaml
# application-cluster.yml
app:
  target-namespace: orders-test
inventory:
  base-url: http://inventory-service.orders-test.svc:8080
```

`app.target-namespace` is an application property in the example, not a guaranteed Spring Cloud Kubernetes property. If the integration has its own namespace property, you must use the exact name supported by the version.

Do not hardcode the production namespace inside the image. The environment's Deployment or ConfigMap should supply the value. At the same time, do not leave it empty by default and let the client guess when guessing could read the wrong resource.

## 11. Configure one namespace per target

| Target | Explicit configuration |
| --- | --- |
| Running Pod | `metadata.namespace` of Deployment |
| Calling Service | URL with Service and namespace |
| Reading ConfigMap | ConfigMap name and namespace |
| Reading Secret | Secret name and namespace |
| Discovery | List of allowed namespaces to search |
| Watcher | Namespace and resources to watch |
| RBAC | Role/RoleBinding in the relevant namespace |

Do not use a single `NAMESPACE` variable for every feature if the features have different scopes. If all features truly share the same namespace, still explicitly declare the namespace in manifests, profiles, or deployment configs so the contract can be reviewed.

## 12. Diagnosing namespace errors

| Symptom | Check first |
| --- | --- |
| ConfigMap not found | Pod namespace, integration name and namespace |
| Secret not bound | Whether the Secret is in the Pod's namespace, whether the key is correct |
| `403 Forbidden` | ServiceAccount, RoleBinding, and Role namespace |
| Empty discovery | Scope, list/watch permissions, Service, and readiness |
| Calling wrong environment | DNS URL, active profile, and ConfigMap |
| Watcher not receiving events | Scope, watch permissions, and reconnect |
| Service has no endpoints | Service namespace, selector, and readiness |

```text
kubectl get deployment order-service -n orders-test
kubectl get service inventory-service -n orders-test
kubectl get configmap order-settings -n orders-test
kubectl get secret order-database -n orders-test
kubectl auth can-i get configmap/order-settings \
  --as=system:serviceaccount:orders-test:order-service \
  -n orders-test
```

Always specify `-n` when inspecting namespaced resources. A command succeeding in the default namespace does not prove the test or production workload is correct.

## 13. Intentional cross-namespace access

Cross-namespace access can be valid, but you must explicitly specify the source namespace, target namespace, Service name, port, NetworkPolicy, timeout, auditing, and ownership.

```text
order-service.orders-test.svc → inventory-service.shared.svc
```

Do not let cross-namespace calls happen simply because a short Service name gets resolved via search domains. A full URL reduces the risk of calling the wrong service with the same name.

Reading a ConfigMap or Secret cross-namespace via the API requires permissions in the target namespace. If only configuration data is needed, controlled copying into the workload namespace is often easier to audit than granting broad cross-namespace read permissions.

## 14. Namespace and Spring Cloud LoadBalancer

LoadBalancer receives a ServiceInstance from discovery or another source. The namespace must be decided before building the instance list. If the same service name exists in multiple namespaces, a short name can create ambiguity.

```text
DiscoveryClient → ServiceInstance within the selected scope
Spring Cloud LoadBalancer → selects an instance
HTTP client → selected endpoint
```

Tests need to verify that instances belong to the right namespace, use the right port, and that Pods have passed readiness. Adding LoadBalancer does not fix discovery scope errors; it only selects from the source list provided by discovery.

## 15. Namespace in integration tests

Integration tests should use a dedicated namespace such as `orders-it-<run-id>`. Test resources, ServiceAccounts, and Roles all reside within a clear scope; cleanup is done by namespace or label.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-it-example
  labels:
    environment: test
    purpose: integration
```

Do not run tests that read production Secrets. Do not use the default namespace for parallel runs if fixtures can collide in name. If a test needs multi-namespace discovery, create simulated target namespaces and grant permissions with the appropriate scope.

## 16. Release limitations

Property names for namespaces, multi-namespace support, and discovery/config behavior can change across versions. When upgrading Spring Cloud Kubernetes:

1. Read the configuration reference of the new version.
2. Check whether the namespace property is still supported.
3. Determine the default namespace and how the in-cluster client obtains the namespace.
4. Check which resources and verbs RBAC requires.
5. Test resources in different namespaces.
6. Verify cross-namespace URLs and watchers.

Do not copy a property from an old blog post and conclude the client is using an explicit namespace. Startup logs, the dependency graph, and integration tests provide the proper evidence.

## 17. Configuration workflow

```mermaid
flowchart LR
    Func[Feature] --> Scope[Determine namespace]
    Scope --> Resource[Identify resource]
    Resource --> Identity[Choose ServiceAccount]
    Identity --> RBAC[Grant minimal Role]
    RBAC --> Config[Configure starter/profile]
    Config --> Test[Test isolated namespace]
    Test --> Runtime[Observe runtime and audit]
```

Practical workflow:

1. List discovery, config, Secret, watcher, and service calls.
2. Record the namespace of each resource.
3. Determine whether each resource is namespaced or cluster-scoped.
4. Choose a ServiceAccount per workload or watcher.
5. Grant minimal permissions in the required namespaces.
6. Write full Service URLs when crossing namespaces.
7. Set explicit profiles and properties.
8. Test `NotFound`, `Forbidden`, empty discovery, and wrong-namespace calls.
9. Review logs to ensure Secrets are not leaked.

## 18. Self-check

### Where is a Pod's namespace taken from?

The namespace is declared on the resource that creates the Pod, usually a Deployment. An application cannot move a Pod on its own via a runtime property.

### Does a Service select Pods in another namespace?

A Service selector operates within the Service's namespace. To call a service in another namespace, the client uses DNS or cross-namespace endpoints according to the design.

### Are ConfigMaps with the same name in two namespaces the same?

No. They are two different resources; a Pod only references the exact resource within its designed scope.

### Does a Role in `orders-test` grant permissions in `orders-prod`?

No. A namespaced Role only grants permissions within its own namespace. Cross-namespace access requires permissions in the target namespace or a controlled cluster-scoped design.

### Why can discovery return empty?

The client may be searching the wrong namespace, filtered out by selectors, lacking list/watch permissions, or seeing no ready Services. Check scope and RBAC before adding starters.

### Should a single namespace variable be used for all features?

Only when all features truly share the same scope. If discovery, Secret, or watcher have different scopes, separate configurations help avoid hidden assumptions.

## Conclusion

Explicit namespace configuration gives each feature of `SPRING_CLOUD_KUBERNETES` a clear scope, resource set, and permissions. Deployments/Pods have a runtime namespace; Services require properly scoped DNS and selectors; ConfigMaps and Secrets must be in the referenced namespace; DiscoveryClient and Configuration Watcher need a scope supported by the version; and RBAC must grant permissions according to actual namespaces.

Make namespaces part of the deployment contract rather than letting the client guess from local contexts or defaults. When scope, identity, and resources are clearly separated, `NotFound`, `Forbidden`, empty discovery, and wrong-environment calls become much easier to detect and fix at the right layer.
