# Comparing DiscoveryClient Behavior and Port Selection After an Upgrade

## Objective and Context

In the **Compatibility and Upgrades** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through verifying that an application still discovers the right backends and calls the right ports after changing Spring Boot, Spring Cloud, Spring Cloud Kubernetes, or deployment manifests. You will cross-check Kubernetes resources, `ServiceInstance` outputs, and actual business requests to determine which changes are significant.

An upgraded build can start up successfully, have Ready Pods, and still return the target name from `getServices()`, yet the client sends requests to the management port. Therefore, compatibility criteria must cover **address, port, protocol, and request behavior**, rather than just service counts.

Java examples use Java 17 or newer. The lab assumes the `demo` namespace already exists and has Spring Boot applications to integrate the code snippets in this lesson.

This lesson uses Spring Cloud Kubernetes **v3.3.3** source code as a baseline for explaining the algorithm and compares port selection against **v3.2.3**. The two tags are reference baselines, not an upgrade path recommendation for every project. In practice, select a Boot, Cloud, and Kubernetes client combination verified compatible by your project. The commands and outputs below are guidelines and illustrative data, not yet executed on your cluster.

## 1. Define the Contract to Preserve Before Upgrading

For a consumer calling `catalog-api`, the discovery contract should answer:

- Which Kubernetes Service, in which namespace, is being looked up?
- Do returned instances belong to the expected backend Pods?
- Is the selected port the business port or the management port?
- Do `secure`, `scheme`, and URI match the actual listener?
- Are unready instances excluded as required?
- Does the consumer use this exact data to make business calls, or is there another transformation layer?

The contract can be expressed by the tuple:

```text
serviceId + namespace + host + port + secure + scheme
```

Include any metadata actually used by the consumer. `instanceId`, list order, or Pod IP can change during a rollout; they must be explained by resource lifecycle rather than applying strict string equality across all situations.

### 1.1. Record What Changed

| Component | Before upgrade | After upgrade | What to cross-check |
| --- | --- | --- | --- |
| Spring Boot, Spring Cloud BOM | Actual version | Target version | Supported dependency set |
| Spring Cloud Kubernetes | Resolved version | Resolved version | Do not look only at directly declared versions |
| Kubernetes client | Fabric8, Java client, or HTTP | Actual type and version | Avoid accidentally switching implementations |
| Discovery API | Blocking or reactive | Actual type called by consumer | Do not use blocking results as proof for reactive |
| DiscoveryServer, if present | Image and config | Image and config | Separate server changes from HTTP client |
| LoadBalancer | Mode and port config | Mode and port config | `POD` and `SERVICE` choose different addresses |
| Helm chart or manifests | Service, Pod, RBAC | Rendered manifests | Port names, labels, selectors, readiness |
| Configuration sources | Files, ConfigMaps, Secrets, env | Effective values | A key can be overridden by another source |
| Kubernetes | Version, active read API | Version, active read API | Endpoints or EndpointSlice |

Do not simultaneously change client, load-balancing mode, port names, and RBAC and attribute every discrepancy to the library version. If deployed together, retain enough data to isolate each cause during investigation.

### 1.2. Compare Three Layers Instead of One Final Result

```mermaid
flowchart LR
    A[Service, Pod, Endpoints, or EndpointSlice] --> B[DiscoveryClient]
    B --> C[ServiceInstance]
    C --> D[LoadBalancer or HTTP client]
    D --> E[Business request]
    A --> F[Resource snapshot]
    C --> G[Discovery snapshot]
    E --> H[Target address and actual response]
```

If Kubernetes resources are identical yet `ServiceInstance` differs, inspect the discovery implementation and configuration. If `ServiceInstance` is identical yet requests differ, inspect LoadBalancer, HTTP client, or proxies. If the Service and backends changed, first confirm whether that was an intentional deployment change.

## 2. Distinguish Service Ports From Backend Ports

Use the following lab setup:

| Component | Value |
| --- | --- |
| Namespace | `demo` |
| Backend Service | `catalog-api` |
| Backend Pod label | `app: catalog-api` |
| Pod business listener | `8081`, HTTP |
| Pod management listener | `9091`, HTTP |
| Service business port | `80`, named `web` |
| Service management port | `9000`, named `ops` |
| Consumers before and after upgrade | `checkout-before`, `checkout-after` |

Service example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: demo
  labels:
    primary-port-name: web
spec:
  selector:
    app: catalog-api
  ports:
    - name: web
      port: 80
      targetPort: api
      protocol: TCP
    - name: ops
      port: 9000
      targetPort: management
      protocol: TCP
```

Corresponding ports in the backend container:

```yaml
ports:
  - name: api
    containerPort: 8081
  - name: management
    containerPort: 9091
```

With Spring Boot, the lab backend application listens per configuration:

```yaml
server:
  port: 8081
management:
  server:
    port: 9091
```

Declaring `containerPort` does not cause the application to open a listener. `targetPort: api` references the Pod's port name; `primary-port-name: web` references the port name used by discovery, which in this scenario is the Service/backend endpoint port name. The two names `api` and `web` serve different roles. Kubernetes supports mapping Service ports to target ports this way. [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/#defining-a-service)

With Pods listening as configured above, backend endpoints are expected to contain the mapping:

```text
web -> 8081
ops -> 9091
```

When routing via Service DNS, the business address is `catalog-api.demo.svc:80`. When discovery returns a Pod IP and selects `web`, the business port is `8081`. Do not pair a Pod IP with `80` just because the Service manifest specifies `port: 80`.

In Fabric8 v3.3.3's Endpoints path, the source builds a port map from endpoint subsets and constructs `ServiceInstance`. You must therefore check the backend port provided by the API rather than assuming `getPort()` always equals the Service port. [KubernetesDiscoveryClient v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/KubernetesDiscoveryClient.java)

With named target ports and Pods undergoing rollout, resolved values can differ across backend groups if container ports change. Always compare each instance against its corresponding endpoint; do not hardcode every instance to a constant based solely on Service name.

## 3. Port-Selection Algorithm: What Must Be Checked on the Exact Version

### 3.1. Rules of the Port-Selection Function in v3.3.3

This table describes `DiscoveryClientUtils.endpointsPort(...)` over the **candidate port map** supplied by the implementation:

| Condition | Result |
| --- | --- |
| No candidate ports | Returns port `0`; no valid business address to call yet |
| Only one port | Selects the single port |
| Multiple ports, preferred name matches | Selects name from `primary-port-name` label, or from property if no label exists |
| Preferred name does not match | Tries name `https` |
| Still not selected | Tries name `http` |
| Still not selected | Logs a warning and picks an entry from the map |

The label is read from the **Service**, not from the Deployment or Pod labels. The value in `spring.cloud.kubernetes.discovery.primary-port-name` is a port name, not the number `8081`. These rules are confirmed in [DiscoveryClientUtils v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DiscoveryClientUtils.java).

"Picking the first entry" from the map is not a guarantee to pick the first port you visually see in YAML. Do not rely on port ordering as a deployment contract.

### 3.2. A Wrong Label Can Mask Valid Configuration

Suppose the Service has:

```yaml
metadata:
  labels:
    primary-port-name: admin
```

And the consumer has:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        primary-port-name: web
```

The backend map contains only `web` and `ops`. In the source baseline for this lesson, the `admin` label was already picked as the preferred name, so the `web` property is not retried as a fallback choice. The algorithm moves on to look for `https`, then `http`, and finally falls back.

That is why "I set the property yet the port did not change" requires inspecting Service labels as well. When only one candidate port remains, the single-port branch runs before preferred-name matching. A naming bug can remain hidden while the Service has one port, then surface once a chart adds a management port.

There are two intentional ways to declare this for the example:

- Set `metadata.labels.primary-port-name: web` on the Service if all discovery consumers should use this business port.
- Omit that label and configure `discovery.primary-port-name: web` on consumers needing their own convention.

If two consumers need two different API surfaces and a Service-wide label causes conflict, consider separating the business Service and the management Service. Each Service then has a clear port contract.

### 3.3. Comparing Old and New Using Evidence

At both **v3.2.3** and **v3.3.3**, the port-selection logic reviewed in this lesson uses the single-port branch, preferred name, `https`, `http`, and fallback. Therefore, version differences alone between these two milestones cannot be used to claim the algorithm reversed its port-selection order. [v3.2.3 Source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.2.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DiscoveryClientUtils.java)

This conclusion applies only to the compared algorithm segment. It does not prove full compatibility between both releases, nor does it replace testing backend data, client types, metadata, or actual call paths.

For another version pair, read the release notes and source code at the project's exact tag, then test with representative inputs. Without evidence, record "observed result changed" rather than "the new library always picks the first port."

## 4. A Matching Port Number Is Not Enough: Check secure, scheme, and metadata

### 4.1. Secure Is an Inferred Result, Not a TLS Handshake Test

In the v3.3.3 resolver, an instance is marked secure if any matching condition holds: a `secured` label with a truthy value, a matching annotation, the port number belonging to the configured known-secure ports list, or the port name being `https`. The resolver does not attempt a TLS handshake with the listener. [ServicePortSecureResolver v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/ServicePortSecureResolver.java)

An easily missed consequence: in this resolver, `secured: "false"` does not override all remaining conditions. Port `8443` can still be treated as secure due to the known secure ports list.

Hence, compare all of these together:

```text
host: 10.42.2.17
port: 8081
secure: false
scheme: http
uri: http://10.42.2.17:8081
```

This is illustrative data for the HTTP lab. Simply renaming a port to `https` while the application still serves plain HTTP can trigger TLS failures even though the port number is right. Likewise, TLS termination at an Ingress does not prove the listener at the Pod IP speaks HTTPS.

### 4.2. Metadata Does Not Have to Match the Selected Port

Metadata can include multiple ports such as `port.web` and `port.ops`; that does not mean consumers should pick an arbitrary key instead of `ServiceInstance.getPort()`.

After upgrading, inspect the keys that application code actually reads:

| Change | Potential impact |
| --- | --- |
| Changing `metadata.ports-prefix` | Code looking up `port.web` may miss the old key |
| Disabling `metadata.add-annotations` | Consumers relying on annotations lose data |
| Changing labels/annotations prefixes | Metadata key names change |
| Adding Pod metadata | More data, though call path may not change |
| Changing `instanceId` when Pods recreate | Lifecycle difference; verify against actual Pods |

The 3.3 milestone has properties controlling metadata, namespaces, readiness, and EndpointSlice selection in the [configuration properties appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html). Capture effective values for relevant keys; do not assume a file's presence guarantees its values are active.

If ConfigMaps or Secrets supply discovery configuration, record which source wins when environment variables or CLI flags override them. Collect only technical settings needed for comparison; omit Secret payloads from upgrade records.

## 5. Identify the Actual Client and Load-Balancing Path Used

### 5.1. Direct Clients and HTTP DiscoveryClient

Spring Cloud Kubernetes offers Fabric8, Kubernetes Java client, and HTTP DiscoveryClient via DiscoveryServer. With HTTP DiscoveryClient, Kubernetes query scope and data processing happen server-side; changing namespace properties on the HTTP client is not equivalent to changing server configuration. [Discovery Implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html)

Record the actual bean class along with the list of available implementations. A `CompositeDiscoveryClient` or another discovery starter may contribute to results. Successfully injecting the `DiscoveryClient` interface does not prove only the intended Kubernetes implementation is present.

If upgrading the HTTP client and DiscoveryServer in two separate waves, test old/new combinations during the transition window. Compare data returned by the server with data received by the application; DiscoveryServer exposes `/apps/{name}` to inspect instances per Service. [DiscoveryServer](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html#_endpoints)

For reactive applications, check the `ReactiveDiscoveryClient` path actually used by the request flow. Snapshots taken from the blocking interface are evidence only for that blocking interface.

### 5.2. LoadBalancer POD and SERVICE Do Not Share the Same Port-Selection Logic

| Call path | Address selection source | Lab port |
| --- | --- | --- |
| Direct Kubernetes DNS | Service DNS and port written in URL | `catalog-api.demo.svc:80` |
| LoadBalancer `POD` mode | Instances provided by `DiscoveryClient` | Pod IP with `8081` |
| LoadBalancer `SERVICE` mode | Service and LoadBalancer port rules | Service DNS with `80` |

In the 3.3 milestone, `POD` mode uses `DiscoveryClient`. `SERVICE` mode chooses from Service ports and uses `spring.cloud.kubernetes.loadbalancer.port-name` when a Service has multiple ports; the default value is `http`. When unmatched, a branch picks the first port, so explicit configuration remains essential. [LoadBalancer 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html)

With port name `web`, configuration for the `SERVICE` path can be:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: SERVICE
        port-name: web
```

While the `POD` path needs proper discovery selection:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        primary-port-name: web
      loadbalancer:
        mode: POD
```

These are two alternative configurations for two call paths. `discovery.primary-port-name` does not replace `loadbalancer.port-name` in `SERVICE` mode. Do not assume the `primary-port-name` label handles every call mechanism in the application.

If you only need calls via Kubernetes Service DNS and do not need client-side load balancing behavior, you can keep direct DNS. There is no need to add a LoadBalancer layer just to handle multi-port Services.

## 6. Capture Kubernetes Inputs and Check Permissions Before Comparing

### 6.1. Collect Data Within the Same Time Window

Commands on the control machine using PowerShell:

```powershell
kubectl -n demo get service catalog-api -o yaml
kubectl -n demo get pods -l app=catalog-api -o wide --show-labels
kubectl -n demo get endpoints catalog-api -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog-api -o yaml
kubectl -n demo get deployment checkout-before -o 'jsonpath={.spec.template.spec.containers[*].image}'
kubectl -n demo get deployment checkout-after -o 'jsonpath={.spec.template.spec.containers[*].image}'
```

Record the capture timestamp, actual Pod image digests, and `resourceVersion` of relevant resources. If a new chart renames Services or changes ports, save both before and after inputs so comparisons retain context.

For EndpointSlices, check `ports[].name`, `ports[].port`, addresses, namespaces, and endpoint conditions. When a named target port resolves to different numbers across Pods, endpoints may be grouped into separate slices. Do not take one slice's port and apply it to addresses in other slices. [Kubernetes EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)

Check readiness before concluding instances disappeared after an upgrade. A Running Pod does not prove a Ready Pod; a new probe hitting the wrong port can drop backends from the candidate pool.

### 6.2. Distinguish Missing Permissions From Wrong Port Selection

```powershell
kubectl -n demo get deployment checkout-before -o 'jsonpath={.spec.template.spec.serviceAccountName}'
kubectl -n demo get deployment checkout-after -o 'jsonpath={.spec.template.spec.serviceAccountName}'
kubectl auth can-i list services -n demo --as=system:serviceaccount:demo:checkout-discovery
kubectl auth can-i watch endpoints -n demo --as=system:serviceaccount:demo:checkout-discovery
kubectl auth can-i list endpointslices.discovery.k8s.io -n demo --as=system:serviceaccount:demo:checkout-discovery
kubectl auth can-i watch endpointslices.discovery.k8s.io -n demo --as=system:serviceaccount:demo:checkout-discovery
```

Replace `checkout-discovery` with the actual confirmed ServiceAccount; if both consumers use separate accounts, check them separately. Running `--as` requires appropriate impersonation permissions. With HTTP DiscoveryClient, check the Kubernetes permissions of **DiscoveryServer** rather than assuming checking the consumer's account is enough.

A Role for the Endpoints discovery path may include:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-discovery-reader
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
```

The Role requires a RoleBinding to the right ServiceAccount. If the active implementation and version support and are configured to read EndpointSlices, add the following item under `rules`:

```yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
```

Endpoints permissions do not cover EndpointSlices. Conversely, the cluster having EndpointSlices does not prove a client switched to reading that API. In the 3.3 milestone, `discovery.use-endpoint-slices` defaults to `false`; verify which implementation actually consumes this property rather than guessing from its key name.

Discovery does not need Secret read permissions just to list Services and backends. If the application also loads configuration via the API, scope permissions for that feature separately based on actual sources read.

## 7. Creating Comparable ServiceInstance Snapshots

### 7.1. Lab Observation Endpoint

The Java snippet below uses Spring MVC and the blocking interface. The project needs the web dependency along with **one** matching discovery starter, version-managed by the selected BOM. For instance, with Fabric8, the discovery starter is `spring-cloud-starter-kubernetes-fabric8`; do not add the Java client starter too just for comparison.

Place the controller in a package scanned by the application and enable the `discovery-compare` profile on both lab consumers. This profile is an additional condition alongside the project's existing profiles.

```java
package example.checkout;

import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("discovery-compare")
public class DiscoverySnapshotController {

    private static final String SERVICE_ID = "catalog-api";

    private static final List<String> SETTINGS = List.of(
            "spring.cloud.kubernetes.discovery.primary-port-name",
            "spring.cloud.kubernetes.discovery.include-not-ready-addresses",
            "spring.cloud.kubernetes.discovery.use-endpoint-slices",
            "spring.cloud.kubernetes.loadbalancer.mode",
            "spring.cloud.kubernetes.loadbalancer.port-name");

    private static final List<String> METADATA_KEYS = List.of(
            "k8s_namespace", "type", "primary-port-name", "secured",
            "port.web", "port.ops", "port.http", "port.https");

    private final DiscoveryClient selectedClient;
    private final List<DiscoveryClient> availableClients;
    private final Environment environment;

    public DiscoverySnapshotController(
            DiscoveryClient selectedClient,
            List<DiscoveryClient> availableClients,
            Environment environment) {
        this.selectedClient = selectedClient;
        this.availableClients = availableClients;
        this.environment = environment;
    }

    @GetMapping("/internal/discovery/catalog-api")
    public DiscoverySnapshot snapshot() {
        Map<String, String> declaredSettings = new TreeMap<>();
        for (String key : SETTINGS) {
            declaredSettings.put(key,
                    environment.getProperty(key, "<unset>"));
        }

        List<InstanceView> instances = selectedClient
                .getInstances(SERVICE_ID)
                .stream()
                .map(this::view)
                .sorted(Comparator.comparing(InstanceView::namespace)
                        .thenComparing(InstanceView::host)
                        .thenComparingInt(InstanceView::port)
                        .thenComparing(InstanceView::scheme))
                .toList();

        return new DiscoverySnapshot(
                selectedClient.getClass().getName(),
                selectedClient.description(),
                availableClients.stream()
                        .map(client -> client.getClass().getName())
                        .distinct()
                        .sorted()
                        .toList(),
                declaredSettings,
                instances);
    }

    private InstanceView view(ServiceInstance instance) {
        Map<String, String> metadata = instance.getMetadata() == null
                ? Map.of() : instance.getMetadata();
        Map<String, String> selectedMetadata = new TreeMap<>();
        for (String key : METADATA_KEYS) {
            if (metadata.containsKey(key)) {
                selectedMetadata.put(key, metadata.get(key));
            }
        }

        return new InstanceView(
                instance.getServiceId(),
                Objects.toString(instance.getInstanceId(), ""),
                metadata.getOrDefault("k8s_namespace", ""),
                instance.getHost(),
                instance.getPort(),
                instance.isSecure(),
                Objects.toString(instance.getScheme(), ""),
                safeUri(instance),
                selectedMetadata);
    }

    private String safeUri(ServiceInstance instance) {
        try {
            return Objects.toString(instance.getUri(), "");
        }
        catch (RuntimeException ex) {
            return "<unavailable:" + ex.getClass().getSimpleName() + ">";
        }
    }

    public record DiscoverySnapshot(
            String selectedClient,
            String description,
            List<String> availableClients,
            Map<String, String> declaredSettings,
            List<InstanceView> instances) {
    }

    public record InstanceView(
            String serviceId,
            String instanceId,
            String namespace,
            String host,
            int port,
            boolean secure,
            String scheme,
            String uri,
            Map<String, String> metadata) {
    }
}
```

The controller outputs a pre-selected subset of metadata and configuration keys. If your system changes prefixes or reads other metadata, adjust the list to match the contract under test.

`declaredSettings` reflects values visible through `Environment`. `<unset>` does not assert the feature is disabled or its default is empty: defaults may also be declared on the library's properties class. Cross-check version-specific defaults alongside actual instance results.

If proxies or composites exist, the captured class may be a wrapper. Use bean details, auto-configuration conditions, and startup logs to identify the underlying implementation. The observation point must live on the exact consumer/Pod being verified; do not measure a different service and extrapolate to the whole system.

### 7.2. Capture Two Snapshots Against the Same Backend Pool

In two separate terminals, open access to both lab consumers:

```powershell
kubectl -n demo port-forward deployment/checkout-before 18080:8080
```

```powershell
kubectl -n demo port-forward deployment/checkout-after 18081:8080
```

In a third PowerShell terminal:

```powershell
$Before = Invoke-RestMethod -Uri 'http://localhost:18080/internal/discovery/catalog-api'
$After = Invoke-RestMethod -Uri 'http://localhost:18081/internal/discovery/catalog-api'

$Before.selectedClient
$After.selectedClient
$Before.instances | Format-Table serviceId, namespace, host, port, secure, scheme
$After.instances | Format-Table serviceId, namespace, host, port, secure, scheme
```

Wait for both versions to initialize discovery/caches per their mechanisms, then capture snapshots while backends are stable. If the internal endpoint requires authentication, supply an identity suitable for the lab.

Both consumers should share the same discovery namespaces, filters, permissions, and source data. If any of those factors is the test variable, explicitly note it as the changing variable.

### 7.3. Normalize Meaningful Fields

When backends do not roll out between the two captures, you can compare the following set:

```powershell
function Get-DiscoveryContractRows {
    param($Snapshot)

    @($Snapshot.instances | ForEach-Object {
        '{0}|{1}|{2}|{3}|{4}|{5}' -f $_.serviceId, $_.namespace, $_.host, $_.port, $_.secure, $_.scheme
    } | Sort-Object)
}

$BeforeRows = @(Get-DiscoveryContractRows -Snapshot $Before)
$AfterRows = @(Get-DiscoveryContractRows -Snapshot $After)

if ($BeforeRows.Count -eq 0 -or $AfterRows.Count -eq 0) {
    throw 'Lab expects ready backends; investigate empty snapshot.'
}

Compare-Object -ReferenceObject $BeforeRows -DifferenceObject $AfterRows
```

Zero differences here means only that the selected fields match across both snapshots. It is not yet proof that HTTP requests follow the right path or that other metadata does not affect the consumer.

If backends rolled out, map addresses back to their Pod UIDs/workloads before evaluating. Do not simply drop the `host` field to make results look "identical": that can hide picking the wrong Pod or namespace.

Illustrative comparison example:

| Field | Before | After | Assessment |
| --- | --- | --- | --- |
| Service ID | catalog-api | catalog-api | Unchanged |
| Namespace | demo | demo | Unchanged |
| Host | 10.42.2.17 | 10.42.2.17 | Same backend |
| Port | 8081 | 9091 | Wrong serving surface |
| Secure | false | false | No TLS change |
| URI | http://10.42.2.17:8081 | http://10.42.2.17:9091 | Port selection must be investigated |

These IPs are illustrative only. Do not hardcode them as long-lived expected values.

### 7.4. Compare Against Independent Expectations

Two versions yielding the same output does not prove both are right. With the lab's HTTP contract, verify port and protocol on both:

```powershell
foreach ($Snapshot in @($Before, $After)) {
    if (@($Snapshot.instances).Count -eq 0) {
        throw 'No instances for lab expecting Ready backends.'
    }

    foreach ($Instance in $Snapshot.instances) {
        if ($Instance.serviceId -ne 'catalog-api' -or
            $Instance.namespace -ne 'demo' -or
            $Instance.port -ne 8081 -or
            $Instance.secure -ne $false -or
            $Instance.scheme -ne 'http') {
            throw 'Instance does not satisfy the lab discovery contract.'
        }
    }
}
```

Add a check verifying that hosts belong to the Ready endpoint set of the expected workload at that same timestamp. When target ports change during a rollout, replace the constant `8081` with a per-instance endpoint lookup; do not apply this simplified check universally across all architectures.

## 8. Verifying the Real Call Path and Impact on Configuration Watcher

### 8.1. Use Business Responses With Identifying Markers

The lab backend can expose an endpoint:

```java
package example.catalog;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogProbeController {

    @GetMapping("/api/catalog/ping")
    public Map<String, String> ping() {
        return Map.of(
                "component", "catalog",
                "surface", "business",
                "pod", System.getenv().getOrDefault("HOSTNAME", "local"));
    }
}
```

Place this class in a package scanned by the backend application. Run the backend with separate business and management listeners as shown in section 2.

From the consumer, call `/api/catalog/ping` through the HTTP client and load-balancing mechanism **actually used by the application**. Verify:

1. Does the final destination address match Pod IP or Service DNS per the configured mode?
2. Do port and protocol match the snapshot or `SERVICE` mode rules?
3. Does the response contain `component=catalog` and `surface=business`?
4. Does the responding Pod belong to the expected workload?
5. Are errors, timeouts, or redirects masked by retries?

Calling `/actuator/health` and seeing 200 does not substitute for this test. The management port can also return healthy while the business path is misrouted. If a service mesh or TLS termination is present, record which connection segment is observed and which mechanism determines the protocol.

If only one consumer Pod was tested via `port-forward`, continue checking remaining consumer Pods during the canary wave. Inconsistent configuration or caches across replicas can cause intermittent failures.

### 8.2. Watcher Is Also a Consumer of Discovery Data

Configuration Watcher can find the right Service yet construct a refresh URL with an unexpected port if discovery information changes. For the lab's separate management endpoint, the Service can publish:

```yaml
metadata:
  annotations:
    boot.spring.io/actuator: "http://:9091/actuator"
```

This is an addition to the backend Service's metadata, assuming Actuator uses the default `/actuator` base path. On the 3.3 milestone, Watcher reads management metadata to build the URL and appends the strategy endpoint; do not include `/refresh` in this base path. [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html#_non_default_management_port_and_actuator_path)

After upgrading, inspect Watcher's logs for the actual URLs and verify management reachability on each Pod. If the application supports live configuration, make a non-sensitive change in the ConfigMap and confirm the new config revision takes effect. For Secrets, use non-sensitive markers or behavioral results rather than printing secret values.

The refresh test and business invocation test are two distinct pieces of evidence. Both must preserve the right serving surface when used together in the same system.

## 9. Valuable Test Matrix for Upgrades

There is no need to generate every conceivable combination. Select the branches your system uses and the branches that changed in the release:

| Test case | Expectation to record beforehand | Bugs it can catch |
| --- | --- | --- |
| Single backend port | Selects the sole port | Confusing Service port with target port |
| Multiple ports, valid label | Selects name from Service label | Missing label or attached to wrong resource |
| Multiple ports, no label, valid property | Selects name per consumer config | Property source changed or overridden |
| Label pointing to nonexistent name | Detects configuration violating contract | Silent fallback masking misconfiguration |
| Both `http` and `https`, no clear preference | Check against exact tag rules and real TLS | Right port number, wrong protocol |
| Two namespaces with same Service name | Sees only authorized scope | Environment bleed or inflated instance count |
| Unready or terminating Pod | Candidate pool matches chosen policy | Readiness or endpoint-handling changes |
| Switching Endpoints to EndpointSlice | Accurate data, RBAC, and per-group ports | Empty cache, unauthorized API |
| `POD` vs `SERVICE`, if changing mode | Correct address/port per mode | Using the wrong port-selection property |
| Metadata with custom prefix | Consumer reads the right keys | Payload changes even while URI stays right |

A misconfigured case must be evaluated against the project's contract. The library may pick a fallback and continue running; verification should still fail if that port is not the intended surface.

When using HTTP DiscoveryClient, include old/new client-server combinations that coexist during the deployment window. When using reactive, run the relevant cases through the actual reactive path.

## 10. Three Post-Upgrade Investigation Examples

### 10.1. Chart Adds a Management Port; Consumer Starts Picking 9091

**Evidence:** previously the Service had only one port; the new chart added `ops`. The `primary-port-name` label was dropped in the rendered manifest. The two port names are `web` and `ops`, and the consumer did not set a preferred name.

**Explanation:** input moved from the single-port branch to the multi-port branch with no explicit selection. If the post-upgrade snapshot gives 9091, that is an observed outcome of that run, not a guarantee that fallback always picks the management port.

**Fix per lab contract:**

```powershell
kubectl -n demo label service catalog-api primary-port-name=web --overwrite
```

Apply the corresponding change in your lab's manifest/chart source so future deployments preserve the convention. Once discovery updates, verify `port=8081`, `scheme=http`, and business requests return the right markers on both versions.

### 10.2. Port Stays the Same, but Client Starts Using HTTPS

**Evidence:** before and after snapshots share the same port number, yet `secure` turned true; the Service gained a `secured` label, changed port name, or the known secure ports list changed via a new config source.

**Explanation:** port number alone does not describe the full contract. TLS termination at an upstream proxy also does not turn the Pod's plain HTTP listener into TLS.

**Resolution:** confirm the intended TLS architecture, then fix the port name, metadata, or inference settings accordingly. Verify both the snapshot and a business connection. Do not disable certificate verification to mask picking the wrong scheme.

### 10.3. New Snapshot Is Empty After Switching Endpoint Sources

**Evidence:** backend Pods are Ready and the Service is intact, yet the new client logs errors listing/watching `endpointslices.discovery.k8s.io`. The ServiceAccount only has permissions for `endpoints`.

**Explanation:** this is a data-source and permissions issue; there is no port data yet to compare. Increasing backend connection timeouts cannot fix an API read permission failure.

**Resolution:** grant properly scoped permissions for the chosen implementation, or retain the old API path if the migration plan is incomplete. Wait for the cache to populate, retake the snapshot, and only then check the port contract. Do not enable cluster-wide discovery to work around a missing namespace permission.

## 11. Deployment Sequence and Acceptance Criteria

A verifiable sequence includes:

1. **Lock down the contract on the current version:** identify Service ID, namespace, port, scheme, and valid backend set.
2. **Eliminate ambiguous configuration:** establish clear port naming and precedence rules; verify the current version still works.
3. **Run a canary of the new dependency set:** keep Kubernetes inputs stable to isolate changes from consumer libraries and config.
4. **Roll out related infrastructure changes:** update charts, discovery API, or RBAC in discrete steps with clear expectations.
5. **Verify the parallel coexistence window:** both old and new consumers must reach backends during the transition window.
6. **Expand rollout:** monitor errors, latency, readiness, instance sets, and management paths if using Watcher.

If port numbers or names must change in the same wave, prepare a compatibility phase so both old and new versions remain functional. Remember a shared Service is a shared input: rolling back the consumer image does not revert modified Services, ConfigMaps, or RBAC.

Acceptance criteria should have sufficient evidence:

- Versions and implementations are identified from reliable runtime data or build records.
- Snapshots match the independent contract and corresponding Kubernetes resources.
- Business port, management port, `secure`, and `scheme` align with the architecture.
- Namespace scope, filters, and API permissions are not broadened beyond necessity.
- Business requests succeed through the real client path across canary replicas.
- Configuration updates via Watcher remain effective if the system uses that feature.
- Differences are clearly explained; rollback covers all modified resources.

You can summarize results concisely using this template:

```text
Consumer / backend: checkout / catalog-api
Version set before / after: <Boot, Cloud BOM, SCK, actual client>
Implementation and discovery API: <class, blocking/reactive, Endpoints/Slice>
Cross-checked config sources: <required technical keys>
Contract: demo + valid backend + 8081 + HTTP
Mode and port rules: <POD or SERVICE, preferred name>
Snapshot: <equivalent or explained differences>
Business request: <target address and response marker>
Watcher, if used: <refresh URL and effective config result>
Conclusion: <pass or fail, missing evidence>
```

The purpose of this comparison is to preserve the behaviors a deployment requires: calling the right backend, the right serving surface, and the right protocol. When that evidence is clear, differences in list ordering or lifecycle metadata can be weighed properly, while port changes and discovery scope shifts will not stay hidden behind a clean startup.
