# Namespace and Metadata of Discovered Services

Part of the **Service Discovery** chapter, **Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`)** module.

When integrating a Spring application with Kubernetes, knowing a service name and target address is not enough to understand the destination. Two namespaces can both have a Service named `inventory`; each Service carries different environment labels, owning teams, and endpoint lists. The application needs to read that context to observe and select the right set of instances.

This lesson focuses on the namespace and metadata provided by DiscoveryClient. It lays the groundwork for using Spring Cloud LoadBalancer intentionally and diagnosing discovery output. Configuration from ConfigMaps, data in Secrets, updates via Configuration Watcher, and Pod health are related concerns, each with its own data source and access permissions.

## 1. Objectives and prerequisites before practice

After this lesson, you will be able to:

- Distinguish the calling application's namespace, the discovered namespace scope, and the returned instance's namespace.
- Explain how Service metadata differs from Pod metadata.
- Read the namespace, Service type, and labels exposed via `ServiceInstance.getMetadata()`.
- Configure prefixes to avoid key collisions among labels, annotations, and port information.
- Handle identical Service names across multiple namespaces without accidentally picking an instance from another environment.
- Reconcile discovery results with the Kubernetes API, RBAC, and endpoint state.

The examples assume the application already has a Spring Cloud Kubernetes DiscoveryClient implementation compatible with the Spring Boot and Spring Cloud versions in use. Configuration snippets describe a client accessing the Kubernetes API directly; if using an HTTP DiscoveryClient, the corresponding scope and filter configuration must be set on the Discovery Server. You do not need to add multiple discovery starters simultaneously just to read metadata.

The manifests and commands below are practice material. They require a test cluster, appropriate namespaces, running workloads, and an operator with matching permissions; creating a Service alone will not produce Pods or ready endpoints.

## 2. Namespace establishes the context of a service name

### 2.1. A Service name is unique only within one namespace

For namespaced resources such as Services, names are scoped to a single namespace. Thus, you can have both `inventory` in `retail-prod` and `inventory` in `retail-staging`. When recording a Service's identity in the same cluster, keep the full `(namespace, serviceName)` pair. [Kubernetes Namespaces documentation](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

Throughout this lesson's examples:

| Namespace | Service | Environment label | Illustrative endpoint |
| --- | --- | --- | --- |
| `retail-prod` | `inventory` | `environment=prod` | `10.42.1.21:8080` |
| `retail-prod` | `inventory` | `environment=prod` | `10.42.2.34:8080` |
| `retail-staging` | `inventory` | `environment=staging` | `10.42.3.18:8080` |

The first two rows describe two instances behind the same Service. The last row belongs to a different Service, even though the short name is identical. If aggregating multiple clusters into an observability system, include a cluster identifier provided by your platform; namespace alone cannot distinguish two clusters.

### 2.2. Easily confused namespaces

| Concept | Example | Meaning in this lesson |
| --- | --- | --- |
| Caller Pod namespace | `retail-apps` | Where the `checkout` application runs |
| Discovery scope | `retail-prod`, `retail-staging` | Namespaces the client is configured to search for services |
| Discovered instance namespace | `retail-prod` | Namespace of the Service containing the instance under consideration |
| Configuration source namespace | `retail-config` | Where a ConfigMap or Secret read by the application lives |

These are independent roles. Placing `checkout` in `retail-apps` does not mean every instance it sees also lives in `retail-apps`. Likewise, being able to read a ConfigMap in `retail-config` does not automatically expand discovery scope to that namespace.

Along the actual call path, answer three separate questions: where is the application running, where is it configured to search, and where does this instance belong? When errors happen, collapsing these three into a single `namespace` variable often makes logs misleading.

### 2.3. DNS name and serviceId are not the same contract

Kubernetes DNS can represent a Service using a namespace-qualified name, such as `inventory.retail-prod.svc.cluster.local` when the cluster domain is `cluster.local`. Short names resolve according to the Pod's search path. The cluster domain may differ in a real cluster. [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

Do not assume that passing that full DNS string into `DiscoveryClient.getInstances(...)` will always work. The examples here use serviceId `inventory`, then inspect the namespace of the results. If you want to call directly via DNS, that is a separate connection choice; be clear about whether you are using DNS or the instance list from DiscoveryClient.

## 3. Where do namespace and metadata appear in DiscoveryClient?

By the Spring Cloud Kubernetes contract, `getServices()` returns deduplicated Service names; identically named Services across multiple namespaces do not become separate names. `getInstances("inventory")` returns a list of `ServiceInstance` objects within the discovery scope. Metadata may contain labels, annotations, named ports, `k8s_namespace`, and `type`. The generic `ServiceInstance` API exposes `getMetadata()`; extended details may also be represented separately by specific implementations. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Do not use the size of `getServices()` to conclude how many namespace-distinct Services exist. In the example, the catalog may list only one name `inventory`, while the instance list contains all three addresses if both namespaces are in scope and their endpoints are accepted.

```mermaid
flowchart LR
    A[checkout application] --> B[DiscoveryClient]
    B --> C[Kubernetes API and discovery cache]
    C --> D[retail-prod / inventory]
    C --> E[retail-staging / inventory]
    D --> F[prod instance 1]
    D --> G[prod instance 2]
    E --> H[staging instance]
    F --> I[Read k8s_namespace and metadata]
    G --> I
    H --> I
    I --> J[Apply instance selection policy]
```

### 3.1. Distinguishing connection attributes from metadata

| Data | How to read from `ServiceInstance` | Used for |
| --- | --- | --- |
| Service name | `getServiceId()` | Grouping instances by Service name |
| Instance identifier | `getInstanceId()` | Identifying a specific result; do not assume a fixed format |
| Address and port | `getHost()`, `getPort()` | Determining the connection address of a result |
| URI and security flag | `getUri()`, `isSecure()` | Inspecting how the client represents the target |
| Namespace | `getMetadata().get("k8s_namespace")` | Distinguishing Services with the same name |
| Service type | `getMetadata().get("type")` | Understanding the represented resource type |
| Labels, annotations, extra ports | Keys in `getMetadata()` | Adding context per metadata export configuration |

`Map<String, String>` metadata is not the entire Kubernetes object serialized into a JSON tree. There is no basis for reading arbitrary paths such as `metadata.get("spec.selector.app")` or casting a map value into a Pod structure.

If your code only depends on `ServiceInstance`, do not call `getNamespace()` directly on variables of this type. Nor should you deduce the namespace by slicing `instanceId`, splitting IP addresses, or guessing from the application name. With different clients or versions, confirm the metadata contract before relying on extended keys.

### 3.2. An illustrative result

Suppose the configuration uses the prefixes `label.`, `annotation.`, and `port.` shown in the next section. This is an illustrative data shape rendered by the application itself, not a guarantee of the framework's default JSON:

```json
{
  "serviceId": "inventory",
  "host": "10.42.1.21",
  "port": 8080,
  "metadata": {
    "k8s_namespace": "retail-prod",
    "type": "ClusterIP",
    "label.app": "inventory",
    "label.environment": "prod",
    "label.discovery": "enabled",
    "annotation.example.com/owner": "stock-team",
    "port.http": "8080"
  }
}
```

All values in the map above are strings, including port numbers. `type=ClusterIP` describes the Service; do not infer from it that `host` in every discovery result is a ClusterIP. When verifying connectivity, inspect the actual address returned by the client.

## 4. Identifying the exact source of metadata

### 4.1. Service labels, Service selector, and Pod labels

Labels are key–value pairs used to attach identifying attributes and select groups of objects. Labels placed on a Service belong to the Service itself; the Service's selector is used to pick matching Pods. Labels on the two objects do not synchronize automatically. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Example Service in `retail-prod`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: retail-prod
  labels:
    app: inventory
    environment: prod
    discovery: enabled
  annotations:
    example.com/owner: stock-team
spec:
  type: ClusterIP
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

There are three locations to read accurately:

- `metadata.labels.environment`: label on the Service, suitable for classifying the whole service by environment.
- `spec.selector.app`: criterion for choosing Pods behind the Service, not a label exported from `metadata.labels`.
- `spec.ports[].name`: port name; when port metadata export is enabled, this name contributes to the generated metadata key.

In the backend's Deployment, Pod labels must be placed under `spec.template.metadata.labels`, for example:

```yaml
spec:
  template:
    metadata:
      labels:
        app: inventory
        release-track: stable
```

This is a Deployment excerpt, not a complete manifest to apply. The `release-track=stable` label on Pods does not automatically become `label.release-track` in the flat Service metadata. If a Service selects both stable and canary Pods, you cannot inspect only Service labels and conclude every instance is stable.

### 4.2. Annotations add descriptive metadata

Annotations suit descriptive information or integration-tool data; Kubernetes does not use annotations as label selectors. For instance, `example.com/owner=stock-team` tells operators which team owns the service. [Kubernetes Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/).

Here, `annotation.example.com/owner` is the key formed by prefix `annotation.` plus the original annotation key. The `/` character remains part of the key. When reading the map in Java, pass that literal string; do not treat it as an object path.

Do not store tokens, passwords, or Secret contents in labels or annotations for applications to read via discovery. Such data easily gets copied into logs, diagnostic endpoints, and observability systems. Service descriptive metadata should also not become a dumping ground for full business configuration.

## 5. Configuring scope and metadata export explicitly

With a direct client and the Endpoints variant in the example, the configuration can be expressed as:

```yaml
spring:
  application:
    name: checkout
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - retail-prod
          - retail-staging
        use-endpoint-slices: false
        include-not-ready-addresses: false
        service-labels:
          discovery: enabled
        metadata:
          add-labels: true
          labels-prefix: "label."
          add-annotations: true
          annotations-prefix: "annotation."
          add-ports: true
          ports-prefix: "port."
          add-pod-labels: false
          add-pod-annotations: false
```

The flags `add-labels`, `add-annotations`, `add-ports`, and prefixes control how each data group is added to metadata. The two flags `add-pod-labels` and `add-pod-annotations` control exporting Pod metadata; the annotations flag is spelled `add-pod-annotations`. The example declares values explicitly for readability instead of relying on defaults. [Spring Cloud Kubernetes properties list](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

### 5.1. Search scope, filters, and metadata are three separate things

In the configuration above:

1. The `namespaces` list restricts where the client searches for Services when `all-namespaces` is `false`.
2. `service-labels.discovery=enabled` selects Services carrying that original label.
3. The flags under `metadata` control what data is attached to returned results.

Enabling `add-labels` does not mean only Services with a particular label are searched. Conversely, configuring a label filter does not guarantee labels are exported for Java code to read if label export is disabled.

Prefixes only affect how metadata is represented, not the actual label keys in Kubernetes. Therefore, the input filter remains `discovery: enabled`; do not change it to `label.discovery: enabled`. Only the application reading results uses `metadata.get("label.discovery")`.

When only production needs to be discovered, the simpler configuration is to list only `retail-prod`. Listing two namespaces here serves the learning scenario of recognizing same-named results, not a requirement for every application to discover multiple environments.

### 5.2. Why set prefixes?

Suppose a Service has label `owner=stock-team` and annotation `owner=platform-team`. When exported into the same map without distinguishing prefixes, the application struggles to tell where the `owner` key came from and risks depending on overwrite order.

The design in this lesson creates two independent keys:

```text
label.owner       -> stock-team
annotation.owner  -> platform-team
```

Treat prefixes as part of the contract between discovery configuration and metadata-reading code. If you change `label.` to `svc-label.`, every lookup of `label.environment` must also be updated intentionally. Do not change one side and interpret `null` as "no environment".

### 5.3. When is Pod metadata needed?

Needing to know `release-track` for each Pod under a Service with multiple deployments is a different requirement from knowing labels of the Service as a whole. When enabling Pod metadata export, follow the extended structure of the active implementation and version; do not assume Pod data is merged into the flat map under the Service's prefix.

If you only need to display the Service's namespace and owning team, keep Pod metadata disabled. This keeps the data contract small and avoids building a routing policy on information the application is not actually reading.

## 6. Reading metadata and preserving namespace boundaries in Java

The following example builds a component returning candidates belonging to a requested namespace. It uses the `DiscoveryClient` and `ServiceInstance` APIs without depending on specific Fabric8 or Kubernetes Java Client instance classes.

```java
package example.discovery;

import java.util.List;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public class NamespacedServiceCatalog {

    private static final String NAMESPACE_KEY = "k8s_namespace";

    private final DiscoveryClient discoveryClient;

    public NamespacedServiceCatalog(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<ServiceInstance> requireInstances(
            String serviceId, String targetNamespace) {

        if (serviceId == null || serviceId.isBlank()) {
            throw new IllegalArgumentException("serviceId must not be blank");
        }
        if (targetNamespace == null || targetNamespace.isBlank()) {
            throw new IllegalArgumentException("targetNamespace must not be blank");
        }

        List<ServiceInstance> selected = discoveryClient.getInstances(serviceId)
                .stream()
                .filter(instance -> targetNamespace.equals(
                        instance.getMetadata().get(NAMESPACE_KEY)))
                .toList();

        if (selected.isEmpty()) {
            throw new IllegalStateException(
                    "No discovered instance for "
                            + targetNamespace + "/" + serviceId);
        }

        return selected;
    }
}
```

The snippet uses `Stream.toList()`, requiring Java 16 or later; modern Spring Boot projects typically choose Java 17 or a version matching their release train. Calling code might ask for:

```java
List<ServiceInstance> productionInstances =
        catalog.requireInstances("inventory", "retail-prod");
```

`targetNamespace` should come from configuration or an application-controlled policy. Never let an arbitrary HTTP parameter decide the target namespace across every namespace the application's account can read.

There are three explicit design decisions in the example:

- Compare the entire namespace string for equality; do not use `contains`, prefixes, or suffixes.
- An instance missing `k8s_namespace` is not treated as belonging to the requested namespace.
- If no candidates exist, fail with an exception; do not fall back to an unfiltered list or switch to staging.

This is a candidate-selection layer, not an HTTP client or load balancer. Calling this method does not automatically alter the instance list used by a `@LoadBalanced RestClient`, `WebClient`, or another client. If using Spring Cloud LoadBalancer, the namespace policy must be integrated into the instance-list supplier actually used by the call path; inspect that data path separately.

Diagnostic logging can pick only the necessary fields:

```java
for (ServiceInstance instance : productionInstances) {
    var metadata = instance.getMetadata();
    logger.info(
            "discovery service={} namespace={} host={} port={} environment={}",
            instance.getServiceId(),
            metadata.get("k8s_namespace"),
            instance.getHost(),
            instance.getPort(),
            metadata.get("label.environment"));
}
```

The snippet assumes the caller already has a logger. Logging a curated list of keys aids diagnostics without copying all Service annotations.

## 7. RBAC: seeing metadata requires read permissions on the right resources

Configuring a namespace list does not grant Kubernetes API permissions. In RBAC, a Role scopes permissions to one namespace; a RoleBinding in the target namespace can grant those permissions to a ServiceAccount in another namespace. The verbs `get`, `list`, and `watch` allow reading objects, listing them, and watching changes. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Suppose `checkout` runs with ServiceAccount `checkout-discovery` in `retail-apps`. Example granting read access in `retail-prod` for the Endpoints variant:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-discovery
  namespace: retail-apps
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-reader
  namespace: retail-prod
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-discovery-reader
  namespace: retail-prod
subjects:
  - kind: ServiceAccount
    name: checkout-discovery
    namespace: retail-apps
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-reader
```

The namespaces in the example must exist. `checkout`'s Deployment must actually set `spec.template.spec.serviceAccountName: checkout-discovery`; creating a ServiceAccount alone does not change the identity of a Pod using another account.

The resource list should be checked against the active implementation and enabled features. The example Role includes `pods` to support clients needing Pod information; do not treat this as a universal minimum permission set for every variant. When using EndpointSlices, read access is needed for the `endpointslices` resource in API group `discovery.k8s.io`, for example:

```yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
```

This rule supplements or replaces the endpoint portion depending on the client variant; it is not a standalone manifest. Do not assume a Role granting `endpoints` automatically grants `endpointslices`.

If the discovery scope includes `retail-staging`, matching read permissions are needed in that namespace too. You can create corresponding Roles and RoleBindings in the target namespaces. Enabling `all-namespaces` does not turn two namespace-scoped Roles into cluster-wide listing permissions.

Reading Service metadata does not require granting read access to `secrets` merely because the same module also supports Secrets. Similarly, do not add Service write permissions to troubleshoot a read-only discovery failure.

## 8. Cross-checking data layer by layer

Run the following commands on a test cluster with matching workloads. This is an observation workflow; there is no need to modify labels or enable cluster-wide discovery just to begin diagnostics.

### 8.1. Confirm resources and namespaces

```shell
kubectl get service inventory -n retail-prod -o yaml
kubectl get service inventory -n retail-staging -o yaml
kubectl get services -n retail-prod -l discovery=enabled --show-labels
```

Check `metadata.namespace`, `metadata.labels`, `metadata.annotations`, and `spec.ports`. If only the production Service carries `discovery=enabled`, the active filter may exclude the staging Service even though the staging namespace is configured.

### 8.2. Confirm endpoints and readiness

For the Endpoints variant selected in the example configuration:

```shell
kubectl get endpoints inventory -n retail-prod -o yaml
kubectl get pods -n retail-prod -l app=inventory -o wide
```

For the EndpointSlice variant, inspect with:

```shell
kubectl get endpointslices -n retail-prod -l kubernetes.io/service-name=inventory -o yaml
```

Finding zero instances can stem from a selector not matching Pods, unready Pods, or stale endpoint data. Enabling label export will not fix any of those causes. Also, a label such as `health=up` is static data written by someone; it is no substitute for readiness or application health checks.

### 8.3. Verify the exact ServiceAccount identity

```shell
kubectl auth can-i list services -n retail-prod --as=system:serviceaccount:retail-apps:checkout-discovery
kubectl auth can-i watch endpoints -n retail-prod --as=system:serviceaccount:retail-apps:checkout-discovery
kubectl auth can-i list pods -n retail-prod --as=system:serviceaccount:retail-apps:checkout-discovery
```

Repeat for other target namespaces and the endpoint resources your client uses. Running `--as` requires impersonation rights; if impersonation is denied, that error does not prove the application's ServiceAccount lacks discovery permissions. An operator reading a Service with a personal account likewise does not prove the application Pod can read it.

### 8.4. Observe application output

Record per instance: serviceId, namespace, host, port, and a few necessary metadata keys. Compare against the Kubernetes objects just inspected. With the sample configuration and initial illustrative data, three candidates appear before applying the namespace policy; after requiring `retail-prod`, two production candidates remain.

If data recently changed, consider the implementation's cache or watch synchronization delay. Do not hard-code a fixed wait time and treat it as guaranteed across every cluster. Observe updates and resource-watch errors before concluding metadata is missing.

## 9. Diagnosing common scenarios

| Symptom | Hypothesis to check | How to verify |
| --- | --- | --- |
| `getServices()` shows only one name `inventory` | Names are deduplicated across multiple namespaces | Inspect the namespace on each item in `getInstances("inventory")` |
| No instances in staging | Out of scope, missing permissions, failed filter, or no ready endpoints | Check config, RBAC, Service labels, and endpoints in order |
| Reading `environment` yields `null` | Config uses `label.` prefix or label is only on Pods | Look up `label.environment` and verify the label's source |
| Missing `label.release-track` | Label is on Pods and not exported under Pod metadata contract | Verify label placement and client's extended data structure |
| Instance lacks `k8s_namespace` | Result came from another client, wrapper dropped key, or version contract differs | Inspect DiscoveryClient source and data before transformations |
| Service is visible but calls time out | Discovery list has data, yet network or backend is unresponsive | Check host/port, reachability, NetworkPolicy, and backend health |
| Calls hit the wrong environment | Call path uses a list without the namespace policy applied | Trace the exact list fed into the active instance selector |
| Annotation edited yet app shows stale data | Sync delay, watch error, or display layer caches separately | Compare direct API, watch logs, and data at each layer |

Do not use namespace or environment labels as sufficient evidence for user authorization. They help applications choose targets and observe topology, while access control must be enforced by the layers responsible for it. RBAC controls Kubernetes API permissions; backend reachability also depends on networking and service authentication.

## 10. Relationship to configuration, updates, and feature selection

Discovery metadata answers "which service does this instance belong to and what context does it carry". ConfigMaps or Secrets provide configuration data through the chosen mechanism. Seeing an annotation does not mean Spring loaded it into `Environment`; seeing a ConfigMap name in metadata likewise does not mean the application read that ConfigMap's contents.

When changing exported Service labels or annotations, check updates along the discovery path. When changing ConfigMap or Secret data and wanting the application to receive updated configuration, check the configuration path and chosen refresh mechanism, such as Configuration Watcher. Never use success on one path as proof the other path is working.

If an application only needs to call one fixed Service via DNS and does not need to inspect or filter individual instances, evaluate whether DiscoveryClient is needed at all. If you have an instance-selection policy based on namespace or metadata, document the policy, the data it depends on, and how it behaves when data is missing. Adopting Spring Cloud Kubernetes should align with this concrete requirement.

## 11. Self-check lab exercise

Use a test cluster with `inventory` in two namespaces as in the example, with ready backends and matching Service labels. Run the application only with the scope and RBAC you intentionally set up.

1. Observe the names returned by `getServices()` and list every instance of `inventory`. Record each `(namespace, address)` pair; do not count only service names.
2. Reconcile `label.environment` with `metadata.labels` on each Service. Confirm `annotation.example.com/owner` preserves the original key after the prefix.
3. Request the `inventory` list in `retail-prod` using the Java component in this lesson. Verify every result has `k8s_namespace=retail-prod`.
4. Request namespace `retail-missing`, which does not exist in the lab data. Observe the missing-candidate error and confirm the application does not return staging instances as a fallback.
5. Identify where namespace selection sits along the live call path. If using LoadBalancer, prove its input list has the policy applied rather than only observing a standalone helper method.

You have completed the exercise when you can explain which namespace each instance came from, which object each metadata key originated from, where read permissions are granted, and why a result is chosen or excluded. A list of callable addresses is only the beginning; understanding each address's context is what enables controlled discovery operations.
