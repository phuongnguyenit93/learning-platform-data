# Reading ConfigMaps or Secrets from a Designated Namespace

## 1. How namespaces affect reading configuration

ConfigMaps and Secrets are namespaced resources. The same resource name can exist in multiple namespaces and contain different data. Therefore, a Spring Cloud Kubernetes application must know:

- which namespace the resource is in;
- what the resource name is;
- whether the data is supplied via environment variables, volumes, or the Kubernetes API;
- which namespace the ServiceAccount belongs to;
- which namespace the RoleBinding grants permissions in;
- whether the application is permitted to read across namespaces.

The checkout-settings ConfigMap in shop is different from the checkout-settings ConfigMap in staging. Reading the wrong namespace can return 404, read the wrong data, or return 403 due to missing RBAC.

A namespace is part of the API scope, not an arbitrary prefix attached to a name. A namespaced object is identified by the pair of namespace and name.

## 2. Three ways to pass configuration into a Pod

### 2.1. Environment or volume

Kubernetes can pass data into a Pod without the application directly calling the Kubernetes API:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  ORDERS_BASE_URL: http://orders:8080
  CHECKOUT_TIMEOUT_MS: "800"
---
apiVersion: v1
kind: Secret
metadata:
  name: checkout-credentials
  namespace: shop
type: Opaque
stringData:
  api-token: replace-me
~~~

Reference in the Deployment:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:1.0.0
          envFrom:
            - configMapRef:
                name: checkout-settings
          env:
            - name: ORDERS_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: checkout-credentials
                  key: api-token
~~~

In this model, the application does not need get ConfigMap permission just to read injected environment variables. A process's environment does not automatically change when the ConfigMap changes. For new values to take effect, a rollout or reload mechanism is usually required.

Volumes have different update behavior, yet the application still has to re-read the files and handle data changes.

### 2.2. Reading directly via integration

Spring Cloud Kubernetes Config or a Kubernetes client can read ConfigMaps and Secrets via the API server. In that case the Pod needs:

- API endpoint and CA;
- an appropriate ServiceAccount;
- a Role or ClusterRole;
- a binding in the right namespace;
- timeouts, retries, and fallbacks;
- a policy for protecting Secret data.

Reading directly does not automatically make runtime configuration safer. It simply adds another Kubernetes API call path into the application.

### 2.3. Watching for changes

If updates must be received when a resource changes, the integration can use list and watch. You must design the resource, namespace, validation, refresh, stale values, reconnect, and rollback.

Not every application needs watch. Controlled rollouts are often simpler if configuration changes infrequently.

## 3. Pod namespace and resource namespace

If checkout runs in shop and reads a ConfigMap in shop, a namespaced Role is easy to constrain:

~~~text
Pod checkout
namespace: shop
ServiceAccount: checkout
        |
        | Kubernetes API request
        v
ConfigMap checkout-settings
namespace: shop
~~~

If the Pod is in app while the ConfigMap is in config:

~~~text
Pod checkout
namespace: app
ServiceAccount: checkout
        |
        | request to namespace config
        v
ConfigMap checkout-settings
namespace: config
~~~

The ServiceAccount still belongs to app, but the permissions must be bound in the config namespace. A Pod running in app does not automatically have permission to read resources in config.

## 4. Configuring namespace in Spring Cloud Kubernetes

Property and starter names depend on the dependency version. At the architectural level, the application needs to know the namespace and resource name:

~~~yaml
spring:
  application:
    name: checkout
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: shop
        name: checkout-settings
~~~

This is an illustrative configuration. Actual keys must be verified against the version in use. One integration may obtain the namespace from the ServiceAccount file, while another allows specifying a namespace or a list of namespaces.

Configuration should explicitly state:

- whether the namespace is fixed or taken from the environment;
- resource name;
- keys to be read;
- precedence order when multiple sources exist;
- behavior when the resource does not exist;
- behavior when the API is interrupted;
- startup vs. runtime reload.

Do not assume properties with the same name have identical behavior across versions.

## 5. Same namespace vs. different namespace

There are three ways to choose the namespace:

1. **Pod namespace**: read resources in the same namespace as the workload.
2. **Designated namespace**: read from an explicitly configured namespace.
3. **Multiple namespaces**: read according to a list and merge rules.

| Choice | Advantages | Risks |
| --- | --- | --- |
| Same namespace | Simple RBAC, small scope | Resources must be managed alongside the workload |
| Explicit namespace | Easy to model a config store | Requires cross-namespace permissions |
| Multiple namespaces | Flexible for shared config | Easy name collisions, confusing merges, broad permissions |

If a single explicit namespace satisfies the requirement, avoid reading multiple namespaces. Cross-namespace config increases coupling between the deployment team and the data-owning team.

## 6. RBAC for reading a ConfigMap in the same namespace

Suppose checkout runs in shop and only reads one ConfigMap:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["checkout-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout
    namespace: shop
roleRef:
  kind: Role
  name: checkout-config-reader
  apiGroup: rbac.authorization.k8s.io
~~~

The rule restricts the resource, name, verb, and namespace. If the integration needs list or watch to function, add the exact required verbs; do not add permissions out of habit.

## 7. RBAC for reading across namespaces

Suppose the checkout Pod runs in app, while the ConfigMap belongs to config. The Role and RoleBinding live in the config namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-shared-config-reader
  namespace: config
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["checkout-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-shared-config-reader
  namespace: config
subjects:
  - kind: ServiceAccount
    name: checkout
    namespace: app
roleRef:
  kind: Role
  name: checkout-shared-config-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Key points:

- The Role protects resources in config.
- The RoleBinding also resides in config.
- The ServiceAccount subject belongs to app.
- The Pod still runs using the checkout ServiceAccount in app.
- A ClusterRoleBinding is not needed if only reading resources in config.

The wrong namespace in a RoleBinding is a common cause of 403 errors. ServiceAccounts with the same name in two namespaces are still two different identities.

## 8. Reading Secrets differs from ConfigMaps

Secrets are also namespaced, but contain more sensitive data:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-secret-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["checkout-credentials"]
    verbs: ["get"]
~~~

Only grant Secret permissions if the integration truly needs to read Secrets via the API. If the Secret is injected via secretKeyRef, the application does not necessarily need get Secret permission.

Do not:

- read all Secrets in a namespace just to find a key;
- log Secret values;
- expose Secrets via actuator;
- grant a ClusterRole to read namespaced Secrets;
- bundle credentials for multiple workloads into a single shared Secret.

Permission to get a Secret usually grants access to read the object's entire data. Separating Secrets by workload or purpose reduces the scope of data exposure.

## 9. ServiceAccount and default namespace

A Pod should assign an explicit ServiceAccount:

~~~yaml
spec:
  serviceAccountName: checkout
  containers:
    - name: checkout
      image: registry.example.com/checkout:1.0.0
~~~

If not specified, the Pod may use the default ServiceAccount. In a dev environment, default permissions might let the application "just work"; in production with stricter RBAC, the application returns 403.

If the application only calls Services via DNS, consider disabling token automounting to reduce unnecessary credentials:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: shop
automountServiceAccountToken: false
~~~

Do not disable it if the Spring Cloud Kubernetes integration needs to call the API. If the Pod has a sidecar that needs the token, evaluate the entire Pod design.

## 10. Network, authentication, and authorization

Reading a ConfigMap across namespaces involves three layers:

| Layer | Question |
| --- | --- |
| Network | Can the Pod reach kube-apiserver? |
| Authentication | Does the token identify the right ServiceAccount? |
| Authorization | Does the RoleBinding allow the resource, verb, and namespace? |

Error classification:

- timeout or connection refused: endpoint, route, NetworkPolicy, or API server;
- TLS error: CA and endpoint;
- 401: token, expiration, audience, or authentication;
- 403: Role, Binding, subject, verb, and namespace;
- 404: resource name, namespace, API path, or lifecycle.

Do not grant additional permissions when the error is a NetworkPolicy issue. Do not change the namespace when a token has expired. Diagnose layer by layer before editing manifests.

## 11. Resource name and key name

Separate:

- resource name: checkout-settings;
- key name inside data: ORDERS_BASE_URL or timeout-ms.

RBAC resourceNames restricts the object name, not individual keys inside the ConfigMap. If a Pod has permission to get a ConfigMap, the response typically includes the object's entire data.

Do not combine sensitive and non-sensitive data into the same ConfigMap or Secret just for convenience. If an application only needs one key, consider splitting resources or using env/volumes with controlled manifests.

## 12. Checking permissions per namespace

Operators can check the Pod's ServiceAccount:

~~~bash
kubectl -n app get pod -l app=checkout -o jsonpath="{.items[0].spec.serviceAccountName}"
~~~

Check authorization in the target namespace:

~~~bash
kubectl auth can-i get configmaps/checkout-settings \
  --as=system:serviceaccount:app:checkout -n config

kubectl auth can-i get secrets/checkout-credentials \
  --as=system:serviceaccount:app:checkout -n config
~~~

A "no" result may be right under the principle of least privilege. auth can-i only checks authorization; it does not prove the Pod has network access, that the token is unexpired, or that the Spring integration is using the right namespace.

Do not grant permission to list Secrets just to test RBAC.

## 13. Startup, reload, and watcher

### Reading at startup

If a ConfigMap is required to create beans, failing startup when the resource is missing can be safer than running with wrong default values. Timeouts and backoff are needed to avoid restart loops.

### Runtime reading

If the application can run from cache, it can keep the process running and use old values for a bounded period. Do not use stale data indefinitely.

### Runtime watch

A watcher needs list/get/watch depending on the implementation, plus reconnect, resync, and validation. When the ConfigMap changes, the application must define which beans refresh and whether in-flight requests use old or new values.

Illustrative policy:

~~~text
ConfigMap missing at startup:
  fail startup because configuration is mandatory.
ConfigMap temporarily unreadable at runtime:
  keep old values within the allowed time limit.
New ConfigMap is invalid:
  do not apply and record a metric.
Watcher loses connection:
  reconnect with backoff, then resync.
~~~

## 14. When resources or namespaces change

A namespace is a lifecycle boundary. When a namespace is deleted, namespaced resources can be deleted with it. Applications reading cross-namespace must define behavior when the target namespace does not exist.

Changes to consider:

- ConfigMap is renamed;
- Secret is rotated;
- resource is deleted during a rollout;
- namespace is recreated;
- RoleBinding changes;
- old resource version is no longer valid.

Do not retry 404 indefinitely when a resource was intentionally deleted. Distinguish a non-existent resource from a transient API error and a wrong namespace.

## 15. Checklist

- Which ServiceAccount does the Pod use?
- Which namespace is the ConfigMap or Secret in?
- Does the application use environment/volumes or the Kubernetes API?
- Does the integration use a default namespace or an explicit namespace?
- Is the resource name exact?
- Is the Role in the namespace protecting the resource?
- Does the RoleBinding subject have the right ServiceAccount name and namespace?
- Do get/list/watch verbs match the integration?
- Were Secret permissions granted more broadly than necessary?
- Are the API endpoint, CA, and network working?
- Are 404, 403, 401, and timeouts properly classified?
- How do startup, cache, and watcher react if a resource is missing or changes?
- Do logs avoid Secret data?

## 16. Conclusion

ConfigMaps and Secrets are namespaced resources. To read them properly, the application must specify the resource name, namespace, reading mechanism, and identity used to call the API. The Pod's ServiceAccount belongs to the Pod's namespace; Roles and RoleBindings must be placed and bound in the exact scope protecting the resource.

If data is injected into environment variables or volumes, the application may not need to read the Kubernetes API. If using Spring Cloud Kubernetes Config or a watcher, you need a ServiceAccount, RBAC, timeouts, reconnect handling, and a refresh policy. Reading across namespaces can be done with a RoleBinding in the target namespace, but it increases coupling and permission scope.

Explicit namespaces, least-privilege permissions, and well-designed behavior for resource changes help Spring applications read the right configuration without turning scope mistakes into hard-to-diagnose failures or granting unnecessary cluster-wide permissions.
