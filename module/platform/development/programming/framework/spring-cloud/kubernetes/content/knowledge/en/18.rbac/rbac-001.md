# Least-Privilege Permissions per Spring Cloud Kubernetes Feature

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through translating an integration requirement into a specific Kubernetes permission set. The goal is to deploy DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher with just enough permissions for the chosen execution path.

An application that only calls services via DNS and reads configuration from a volume has vastly different needs from a controller watching changes across multiple namespaces. Therefore, you should not create a single catch-all Role containing every resource and bind it to every Spring application.

Examples of configuration reading modes in this lesson use **Spring Cloud Kubernetes 5.1.0, Kubernetes Java Client** as the baseline. Your project's BOM/release train must manage a compatible set of libraries. With a different version or implementation, verify the actual requests before keeping the same permission set.

## 1. Start from the Required Requests

An authorization requirement can be described using the following set of details:

| Component | Question to Answer | Example |
| --- | --- | --- |
| Subject | Which identity does the process use? | ServiceAccount `orders-runtime` |
| API group | Which API group does the resource belong to? | Core group `""` |
| Resource | Which object type does the application access? | `configmaps` |
| Verb | Which operation does the application perform? | `get` |
| Scope | In which namespace, and which name? | `shop-prod/orders-service` |

The HTTP path helps distinguish RBAC verbs:

```text
GET /api/v1/namespaces/shop-prod/configmaps/orders-service
    -> get a single ConfigMap

GET /api/v1/namespaces/shop-prod/configmaps
    -> list ConfigMaps

GET /api/v1/namespaces/shop-prod/configmaps?watch=true
    -> watch ConfigMap changes
```

All three can use HTTP GET, yet Kubernetes checks three different verbs. Allowing `get` does not automatically allow `list` or `watch`. See how Kubernetes determines request attributes in [Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

An informer typically needs to fetch the initial state and then open a watch stream. Therefore, "only watching changes" is not sufficient grounds to omit `list`. Conversely, reading a single configuration at startup does not create a need for `watch`.

You can use the following note template before writing manifests:

```text
Feature: load orders configuration at startup
Implementation: Kubernetes Java Client, Spring Cloud Kubernetes 5.1.0
Read mode: SINGLE, named source, no profile expansion
Identity: system:serviceaccount:shop-prod:orders-runtime
Required requests: get configmaps/orders-service in shop-prod
Unnecessary requests: list secrets, watch configmaps, modify deployments
```

This note clarifies the reason each rule exists. If you later enable discovery or reload in the same process, you must add the corresponding requirements to the specification.

## 2. Feature and Resource Matrix

The following table is a starting point for designing permissions. The `get/list/watch` combinations are read-operation groups that must be verified per implementation; they are not a mandate to grant them indiscriminately to every application.

| Actually Enabled Feature | Related Resource/API | How to Narrow Scope |
| --- | --- | --- |
| Read ConfigMap by name using `SINGLE` | `configmaps`, core group; single-name read path uses `get` | Restrict namespace and `resourceNames` |
| Read configuration using `BATCH` or label lookup | `configmaps` or `secrets`; includes `list` path | Separate namespaces; consider named sources |
| Watch configuration using an informer | Watched resource; usually includes `list/watch` | Enable only the sources that need watching |
| DiscoveryClient calling Kubernetes API | `services`, `endpoints`, possibly `pods`; check `get/list/watch` | Select only the namespaces to discover |
| Discovery using EndpointSlice | `endpointslices` in `discovery.k8s.io`, plus any other discovery resources still used | Choose the right API; avoid granting both endpoint styles unconditionally |
| LoadBalancer in `POD` mode | Inherits DiscoveryClient requirements | Narrow discovery scope |
| LoadBalancer in `SERVICE` mode | Still has a step to look up the Kubernetes Service via API | Do not treat this mode as pure DNS |
| Configuration Watcher | `configmaps`; add `secrets` when enabled, add discovery when the routing path needs it | Dedicated ServiceAccount for the controller |
| Application receiving Bus notifications | Receiving broker events does not inherently require Kubernetes permissions | Permission to re-read config depends on the loading source |
| DNS, volume/env, standard HTTP probes | Application needs no API permissions just to use these mechanisms | Can disable token mounting if the process makes no API calls |

The [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html) documentation lists resource groups by starter. You should still split them according to enabled features rather than copying an example Role that includes both config and discovery.

**Least-privilege permissions are determined by the execution path, not just by the dependency name.** Having a starter on the classpath does not prove that all of its capabilities are needed.

## 3. Assign the Right Identity to Each Process

A ServiceAccount is a workload's identity. A Role contains rules; a RoleBinding attaches rules to a subject. If a Pod does not specify `serviceAccountName`, Kubernetes picks the `default` ServiceAccount in the namespace. You should declare a dedicated account for each group of applications that share the same permission needs. See [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

Example convention for an e-commerce system:

| Process | ServiceAccount | Expected Needs |
| --- | --- | --- |
| Orders application | `orders-runtime` | Read orders ConfigMap |
| Config watcher controller | `configuration-watcher` | Watch ConfigMaps and locate target applications if needed |
| Deployment pipeline | Dedicated CI/CD identity | Create or update workloads per deployment workflow |

The fact that the controller needs broader permissions than the application is not a reason to share an account. When you need to revoke watch permissions, separate accounts also prevent changing permissions across every service.

The full identifier of the account in the example is:

```text
system:serviceaccount:shop-prod:orders-runtime
```

The namespace in the identifier is where the **ServiceAccount exists**. The namespace of the granted resource may differ; in that case, a RoleBinding is needed in the target namespace.

Identity is not a credential. Never hardcode a ServiceAccount token into Java code, ConfigMaps, or logs. Kubernetes supports mounting credentials for Pods using time-bound token mechanisms; see [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

## 4. Complete Example: Application Reading Only One ConfigMap

### 4.1. Example Assumptions

The `orders-service` application runs in the existing `shop-prod` namespace. It uses the Kubernetes Java Client config starter without enabling discovery, event reload, leader election, or any other API-calling feature. The example only needs to load a single ConfigMap at startup.

The dependency version is managed by the project's BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
```

Configuration placed in `application.yaml` packaged with the application or in a source available prior to import:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: shop-prod
        name: orders-service
        read-type: SINGLE
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
      discovery:
        enabled: false
      reload:
        enabled: false

management:
  health:
    kubernetes:
      enabled: false
  info:
    kubernetes:
      enabled: false
```

`spring.config.import: "kubernetes:"` activates the Spring Cloud Kubernetes Config Data path. Do not mix the legacy bootstrap mechanism into this example at the same time. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Both Kubernetes health and info contributors are disabled so the example does not incur Pod metadata lookups via secondary features. The corresponding properties are described in [Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/pod-health-indicator.html) and [Info Contributor](https://docs.spring.io/spring-cloud-kubernetes/reference/info-contributor.html). Disabling them does not mean disabling all Spring Boot health endpoints.

### 4.2. Configuration and RBAC Manifests

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: shop-prod
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: shop-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-service"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader
  namespace: shop-prod
subjects:
  - kind: ServiceAccount
    name: orders-runtime
    namespace: shop-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: shop-prod
data:
  app.config.revision: "cfg-1"
  app.banner: "Orders production"
```

In the Pod template of the existing Deployment, set:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: true
```

This is an addition to a Deployment, not a complete Deployment. A real deployment still needs the image, containers, ports, and fields appropriate for the application.

Why does the Role only have `get`? With a named source and `SINGLE` in the reference implementation, the reader calls `readNamespacedConfigMap(name, namespace)`. You do not need `watch` just to load configuration at startup. The basis is [KubernetesClientSourcesSingleRead at tag v5.1.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/KubernetesClientSourcesSingleRead.java).

Disabling profile-specific source expansion ensures the queried names match the single permitted name. If you want to additionally read `orders-service-prod` or a shared source, declare them explicitly and update the allowed name list. Do not grant namespace-wide read access just to avoid specifying those names.

### 4.3. Why Can Switching to BATCH Break the Example?

At the reference baseline, the default setting of `ConfigMapConfigProperties` chooses `BATCH`. The batch reader calls `listNamespacedConfigMap(namespace)`, and then processes the data to select the needed sources. See [ConfigMapConfigProperties](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigMapConfigProperties.java) and [KubernetesClientSourcesBatchRead](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/KubernetesClientSourcesBatchRead.java).

Consequently, a configuration that specifies `name: orders-service` while still using batch mode may require `list`, whereas the Role above only allows `get` on a single name. This is a mismatch between query behavior and permissions, not proof that every Spring application needs namespace-reader access.

The two options to evaluate are keeping the single-name read path or accepting batch read scope. For an example with a single fixed source, the `SINGLE` path expresses the requirement more accurately.

## 5. resourceNames and Label Selectors Solve Two Different Problems

`resourceNames` restricts access by object name. If used alongside `list/watch`, the client must send a matching `metadata.name` field selector for the request to be authorized. An informer watching a set of resources is not automatically compatible just because the application ultimately cares about one name.

Label selectors are used to select which data to process. Standard Kubernetes RBAC has no rule meaning "only allow reading ConfigMaps with label team=orders". A client that already has broad list permission can still send a different request. See the limitations of `resourceNames` in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Comparison examples:

| Design | Scope the Identity Can Read |
| --- | --- |
| `get` + `resourceNames: ["orders-service"]` | That named ConfigMap within the binding scope |
| `list configmaps` without name restriction | Set of ConfigMaps within the binding scope |
| `list configmaps` with application-side label filtering | Permission is still list; application filtering does not narrow the rule |
| Role allowing read only in `shop-prod` | Does not automatically grant read access in other namespaces |

For Secrets, listing is a sensitive permission because the response can include Secret data. Do not treat `list` as a "names-only" permission. The [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html) guide also highlights this risk.

If you must use a set of Secrets discovered by labels, evaluate the namespace scope and the reader's identity first. A labeling convention cannot replace an authorization boundary.

## 6. DiscoveryClient and LoadBalancer

### 6.1. Direct Discovery via the Kubernetes API

When an application discovers instances directly via the API, determine whether it uses Endpoints or EndpointSlices, whether it reads Pod metadata, and which cache/informer it relies on.

A sample read rule for the Endpoints-based discovery path is:

```yaml
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
```

This is the typical resource scope for direct discovery. The verb/resource set can be narrowed further if the implementation and enabled features do not use them. Do not attach `configmaps` or `secrets` merely because the application has DiscoveryClient.

If you choose EndpointSlice on a supported version, add the right API group:

```yaml
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

The configuration option in the reference baseline is `spring.cloud.kubernetes.discovery.use-endpoint-slices=true`. Check [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html) before removing the Endpoints rule; other components in the same process might still access it.

### 6.2. Two LoadBalancer Modes

In `POD` mode, Spring Cloud Kubernetes LoadBalancer obtains instances from DiscoveryClient; permission requirements follow that discovery path. In `SERVICE` mode, the implementation still looks up the Service to determine the target and port and construct the service address. Therefore, simply switching `mode=SERVICE` is not enough to remove API permissions. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

A different decision is configuring a standard HTTP client to call directly:

```text
http://inventory-service.shop-prod.svc.cluster.local:8080
```

When the client only uses this DNS address, name resolution is not a Kubernetes API request under the application's identity. Cluster DNS behavior is described in [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

In the orders example, if it only needs to call inventory through a stable Service, using DNS allows keeping the Role limited to reading ConfigMaps. If business logic needs to pick instances by metadata, discovery may be more appropriate and must be granted separate permissions for that need.

### 6.3. Discovery via an Intermediary Server

If you use HTTP DiscoveryClient together with DiscoveryServer, distinguish the two processes. Only the side that actually calls the Kubernetes API needs permission to read discovery resources. An application calling the server over HTTP does not need the same Role because of that.

This design moves the API access point to the intermediary server; you must control what data the server returns to each application group. This is an architectural decision, not a way to automatically restrict data simply by deleting the Role on the client.

## 7. Configuration Watcher Has Its Own Identity and Permission Set

The watcher monitors configuration and emits update signals. Applications receiving the signal reload configuration sources and update beans according to the implemented mechanism.

```mermaid
flowchart LR
    C["ConfigMap / Secret"] --> W["Configuration Watcher"]
    R["Watcher Role"] -.-> W
    W --> H["HTTP refresh or Spring Cloud Bus"]
    H --> A["Receiving Application"]
    S["App Role if reading API"] -.-> A
    A --> D["Reload config from API or file"]
```

For a watcher that only monitors ConfigMaps, the configuration rule portion can start like this:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

This is the **permission portion for configuration sources**. If the watcher uses discovery to find Services/instances receiving HTTP refresh or selects applications by metadata, you need to combine it with the appropriate discovery permissions. Do not treat the snippet above as a complete Role for every watcher deployment style.

In the reference baseline, Secret monitoring is not enabled by default. Only when explicitly enabled via `spring.cloud.kubernetes.secrets.enabled=true` should you evaluate adding Secret rules. Monitoring labels select which resources trigger notifications; labels do not restrict the controller identity's permissions. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Distinguish three permission layers when troubleshooting:

| Layer | Example Condition |
| --- | --- |
| Watcher reading events | ServiceAccount has permission to watch resources in the namespace |
| Watcher delivering notifications | Network, Actuator authentication, or appropriate broker credentials |
| Application reloading configuration | Application Role allows reading API sources, or files are mounted |

The watcher's Kubernetes permissions do not grant API read permissions to the application. Conversely, an application being able to read a ConfigMap does not prove the watcher is allowed to watch that ConfigMap.

If HA/leader election is enabled, you must add a permission entry for the lock used by the implementation. Native leader election can use a Lease or ConfigMap; it needs to update lock state and cannot be satisfied by a read-only config Role. See [Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html). Grant this permission portion only to processes that actually participate in leader election.

## 8. When the Application Needs No API Read Permissions

ConfigMaps and Secrets can be injected into a container via volumes or environment variables. Having kubelet provide them to the Pod does not require the application to have `get/list/watch` on those resources under its own ServiceAccount. However, the process can still see the data exposed inside the container. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) and [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Example Pod template reading a configuration file:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      containers:
        - name: orders
          image: registry.example.com/orders-service:1.0.0
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/orders/application.yaml"
          volumeMounts:
            - name: orders-config
              mountPath: /etc/orders
              readOnly: true
      volumes:
        - name: orders-config
          configMap:
            name: orders-service-files
```

This example assumes the ConfigMap `orders-service-files` already contains the `application.yaml` key. The image is an illustrative placeholder and must be replaced with the actual image. You must disable the `kubernetes:` import path and API-calling features in the application configuration when switching to the file-based approach.

Spring Boot supports importing configuration from files; see [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html). For Secrets where each key is a separate file, `configtree:` can be a better fit than a single combined YAML file.

You must decide how changes are applied: volume updates do not automatically guarantee that beans use the new values; environment variables of a running process do not update with the resource either. You can choose a rollout or a refresh mechanism designed for that loading source.

`automountServiceAccountToken: false` is only suitable when the entire process and related containers do not need an automatically mounted token. It does not revoke an existing RoleBinding and does not block credentials provided through another mechanism.

## 9. Restrict Namespaces Before Expanding Permissions

Suppose orders needs to read an additional source in `shared-config`. Keep the ServiceAccount in `shop-prod`, and create a Role and RoleBinding in the **target namespace**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-shared-config-reader
  namespace: shared-config
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-shared"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-shared-config-reader
  namespace: shared-config
subjects:
  - kind: ServiceAccount
    name: orders-runtime
    namespace: shop-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-shared-config-reader
```

The loading source configuration must also point accurately to `shared-config/orders-shared`. Adding a Role does not make Spring automatically discover a new source; adding a new source does not automatically generate permissions either.

You can use a ClusterRole to reuse a rule set and then bind it with RoleBindings in selected namespaces. A ClusterRoleBinding expands permission scope cluster-wide for the corresponding resources. Prefer namespace-scoped bindings when the requirement is already known. This applies the scope-limitation principle in [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Do not enable `all-namespaces` just to fix a namespace error. A cluster-wide list query has a different authorization scope than multiple namespaced queries; a set of local RoleBindings does not guarantee that every cluster-wide request form is permitted.

## 10. Verify Both Granted Permissions and Required Denials

The commands below run in an operator's terminal with a test cluster context selected. The user running `--as` must have permission to impersonate the corresponding identity. Do not include impersonation permissions in the application's Role.

With the `orders-config-reader` Role from section 4, run sequentially:

```powershell
$rbacIdentity = "system:serviceaccount:shop-prod:orders-runtime"

kubectl auth can-i get configmaps/orders-service --as=$rbacIdentity -n shop-prod
kubectl auth can-i get configmaps/unrelated-config --as=$rbacIdentity -n shop-prod
kubectl auth can-i list configmaps --as=$rbacIdentity -n shop-prod
kubectl auth can-i watch configmaps --as=$rbacIdentity -n shop-prod
kubectl auth can-i list secrets --as=$rbacIdentity -n shop-prod
kubectl auth can-i patch deployments.apps --as=$rbacIdentity -n shop-prod
kubectl auth can-i get configmaps/orders-service --as=$rbacIdentity -n another-team
```

Expected results in an environment containing only the example's permissions:

| Request | Result |
| --- | --- |
| Get `shop-prod/orders-service` | `yes` |
| Get `shop-prod/unrelated-config` | `no` |
| List or watch ConfigMap | `no` |
| List Secret | `no` |
| Patch Deployment | `no` |
| Get same name in another namespace | `no` |

Syntax for checking named resources and impersonation is described in [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/). If the cluster has other bindings granting permissions, actual results may be broader than the expected table.

Next, run the application to verify the real runtime path: the application starts with the expected configuration, no unexpected requests are denied, and no unintended credentials are used. `can-i=yes` only confirms permission for the queried request; it does not prove that the source exists, the network is reachable, or beans have updated.

For the watcher or discovery, verify both startup and long-running operation. Existing caches can make a run look successful while re-opening a watch or performing an initial list still fails.

## 11. Diagnose Errors Using Request Details

An illustrative error:

```text
User "system:serviceaccount:shop-prod:orders-runtime"
cannot list resource "configmaps" in API group ""
in the namespace "shop-prod"
```

The error states that the process performed a `list`. If the design only intends `SINGLE` reads, first check whether properties were loaded at the right time and whether the implementation matches the expected version.

| Symptom | What to Check |
| --- | --- |
| `403 Forbidden` with the right identity | Verb, resource, API group, namespace, and binding |
| `401 Unauthorized` | Credentials, expired token, token in use, or client config |
| Log mentions `default` ServiceAccount | Whether the Pod template specifies the right account |
| Can read but cannot watch | `watch` request, initial list request, and informer config |
| Forbidden for EndpointSlice | Rule uses `discovery.k8s.io`, not the core group |
| Connection or TLS error | API server address, CA, and network connectivity |
| Refresh returns `401/403` from application | HTTP authentication/authorization of the receiving application |
| Errors only in an additional namespace | Binding and loading source in the target namespace |

Do not fix every error by adding `*` or attaching `cluster-admin`. A justified permission change must identify which request is needed and why the feature requires that request.

In Kubernetes RBAC, permissions from bindings are additive. Creating an additional narrow Role does not revoke permissions granted elsewhere. When auditing effective permissions, examine all relevant bindings; the additive principle is stated in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 12. Applying to a Deployment Decision

Suppose the orders team chooses the following setup:

- Read `orders-service` by name via API at startup.
- Read the database password via a mounted Secret.
- Call inventory using Kubernetes Service DNS.
- Use HTTP probes to check application readiness/liveness.
- No automatic refresh needed yet, and no client-side Pod selection needed yet.

From those choices, the application's API permissions can stay at `get` ConfigMap by name as in section 4. There is no need to grant discovery permissions, Secret watching, or workload modification just to perform the listed functions.

If a watcher is added later, create a dedicated identity for the controller and redesign the configuration update path. If a Pod Health Indicator that queries the API is added, explicitly document the new permission portion rather than defaulting to reading all Pods. Kubelet HTTP probes and the application querying the Kubernetes API for Pod details are two separate flows; see probe behavior in [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

A deployment-ready permission specification should answer: which process calls the API, in which namespace, using which verbs, why each resource is needed, and which requests must be denied. Whenever Spring Cloud Kubernetes feature choices change, update the specification and re-verify the corresponding permissions.
