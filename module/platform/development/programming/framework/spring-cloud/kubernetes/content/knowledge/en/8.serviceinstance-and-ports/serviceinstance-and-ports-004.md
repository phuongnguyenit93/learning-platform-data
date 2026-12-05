# Selecting a port when a Service exposes multiple ports

Part of the **ServiceInstance and Ports** chapter, **Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`)** module.

A Kubernetes Service can expose a business HTTP port, an HTTPS port, and a management port simultaneously. Meanwhile, a typical `ServiceInstance` has a single primary `host` and `port` pair representing the call target. Consequently, discovering the right service name is not enough: the application must also choose the right port for its purpose.

This lesson explains how Spring Cloud Kubernetes selects a port when building an instance, how to use the `primary-port-name` label and the `spring.cloud.kubernetes.discovery.primary-port-name` property, and how to observe the outcome. The material connects to Spring Cloud LoadBalancer, RBAC, Pod health, and configuration updates so you do not mistake a port-selection issue for a configuration or network failure.

## 1. Objectives and example scope

After this lesson, you will be able to:

- Distinguish port name, Service port, `targetPort`, and endpoint port.
- Explain the primary-port selection order when multiple options exist.
- Configure a per-Service selection or a default for the discovery client.
- Recognize cases where an invalid label still falls back to another port instead of failing immediately.
- Read `getHost()`, `getPort()`, `isSecure()`, and `getUri()` together to evaluate a call target.
- Distinguish DiscoveryClient port selection from LoadBalancer port selection in `SERVICE` mode.

The example uses the `inventory` Service in the `retail` namespace with three communication channels:

| Purpose | Service Port Name | Service Port | Expected Backend Port |
| --- | --- | --- | --- |
| HTTP business API | `http` | `80` | `8080` |
| HTTPS business API | `https` | `443` | `8443` |
| Management and monitoring | `management` | `9090` | `9090` |

Assume the backend already has the corresponding listeners, the Pods are selected by the Service, and the endpoints are ready. A Service manifest does not create an application or enable TLS for it. The caller application has a DiscoveryClient implementation compatible with the Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions in use.

Configuration rules reference the Spring Cloud Kubernetes documentation; when exact fallback branches and numbers on the endpoint path need to be shown, this lesson uses the Fabric8 implementation and common port resolver at milestone `3.3.3` as a concrete example. Do not infer from this illustrative milestone that your project is running that exact version.

## 2. Understanding the port layers before selecting

### 2.1. Port name is the selection key

Illustrative Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: retail
  labels:
    app: inventory
    primary-port-name: http
spec:
  type: ClusterIP
  selector:
    app: inventory
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: app-http
    - name: https
      protocol: TCP
      port: 443
      targetPort: app-https
    - name: management
      protocol: TCP
      port: 9090
      targetPort: admin
```

Kubernetes requires naming ports when a Service exposes multiple ports so they can be distinguished. `port` is the port exposed by the Service; `targetPort` points to the backend port and can be a number or a Pod port name. [Service: Port definitions and Multi-port Services](https://kubernetes.io/docs/concepts/services-networking/service/).

In the example:

- `http` is the name used to select the Service port.
- `80` is the port number when calling the corresponding Service path.
- `app-http` is the backend port name referenced by `targetPort`.
- `8080` is the backend port number after that name resolves in the example.

The container's port declaration snippet might be:

```yaml
ports:
  - name: app-http
    containerPort: 8080
  - name: app-https
    containerPort: 8443
  - name: admin
    containerPort: 9090
```

This is a snippet inside a Pod template's container spec, not a complete deployment manifest. Declaring `containerPort` also does not cause the process to open a socket automatically; the backend application configuration must do that.

If you want to select the Service's HTTP path, the `primary-port-name` value is `http`, not `80`, `8080`, or `app-http`. Using the backend port name instead of the Service port name is a common mistake when `targetPort` has a different name.

### 2.2. Service address and endpoint address pair with different ports

The same backend API can be reached via two paths:

```text
inventory.retail.svc:80
    -> Kubernetes Service forwarding mechanism
    -> PodIP:8080
```

```text
PodIP:8080
    -> direct connection to the backend listener
```

You cannot swap `80` and `8080` while keeping the same hosts. `PodIP:80` might have no process listening; `ServiceDNS:8080` is also wrong if the Service only exposes port `80` for that API.

An EndpointSlice holds backend addresses together with port details; the port name links to the corresponding Service port name, while the port number describes the backend target. When `targetPort` uses a name and the backend changes its port number across deployments, inspect the actual endpoint data. [Kubernetes EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

In the Fabric8 Endpoints-based example at the referenced milestone, the client reads port data from the endpoint to construct the `ServiceInstance`. Thus, selecting the name `http` produces an instance like `PodIP:8080`, whereas calling the Service via DNS uses port `80`. [Fabric8 KubernetesDiscoveryClient 3.3.3 implementation](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/KubernetesDiscoveryClient.java).

When switching clients or connection modes, re-verify the returned host and port pair. Do not use `spec.ports[].port` alone to infer every `ServiceInstance.getPort()` value.

## 3. Discovery primary-port selection order

### 3.1. General rules

With multiple ports, Spring Cloud Kubernetes lets you specify the port name using a label on the Service or a property on the discovery client. The Service label takes higher priority than the property. When configuration yields no match, the mechanism can look for conventional port names and finally fall back to the first port in the processed set; that last branch should never become an operational contract. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The processing order can be read as follows:

| Situation | Decision to Understand |
| --- | --- |
| No ports in the processed dataset | The common port selector has a branch returning `0`; do not treat that as a valid connection target |
| Only one port | Uses the single port without matching names against primary-port configuration |
| Multiple ports and `primary-port-name` label | Takes the preferred name from the Service label |
| Multiple ports, without that label | Takes the name from `spring.cloud.kubernetes.discovery.primary-port-name`, if configured |
| Preferred name not found | Fallback branches check conventional names |
| No name matches | Can fall back to the first port in the dataset |

The no-port branch in the selector does not mean every Service lacking endpoints produces an instance with port `0`. If there are no eligible addresses or subsets, the instance list can be empty before any call target is built. When you see port `0` or zero instances, inspect the input data rather than attempting to connect.

### 3.2. Specific fallback branch and missing-name errors

In the common `DiscoveryClientUtils.endpointsPort` helper at milestone `3.3.3`, after failing to match the preferred name, the fallback order tries `https`, then `http`, then the first element. The preferred name is taken from the label if present; an invalid label does not make the client fall back to trying the property name. [DiscoveryClientUtils 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DiscoveryClientUtils.java).

For example, suppose the label says `primary-port-name: htpp`, the property is set to `http`, and the Service defines both `http` and `https`. Do not conclude that the property will rescue the typo. In the referenced implementation, the preferred name remains `htpp`; when it fails to match, the fallback branch can pick `https`.

This is why you must verify both conditions: that the intended name actually exists and that the returned port matches your purpose. "Having instances" does not prove "the right port configuration was used". When versions or implementations change, re-verify misconfiguration behavior rather than relying on fallback.

```mermaid
flowchart TD
    A[Multiple ports exist] --> B{Does Service have primary-port-name label?}
    B -->|Yes| C[Take name from label]
    B -->|No| D[Take name from property if set]
    C --> E{Is name in port set?}
    D --> E
    E -->|Yes| F[Select matching port]
    E -->|No| G[Try https then http]
    G --> H{Any match?}
    H -->|Yes| I[Select first matching conventional port]
    H -->|No| J[Use first element and fix configuration]
```

This diagram depicts the multi-port branch of the referenced implementation, not advice to rely on first-element position. Declaration order in a manifest is not guaranteed to survive every map, cache, or client transformation step.

## 4. Configuring the port name proactively

### 4.1. Label for per-Service selection

The sample Service already declared:

```yaml
metadata:
  name: inventory
  namespace: retail
  labels:
    primary-port-name: http
```

This snippet places the choice on the Service itself. It is a label under `metadata.labels`, not an annotation, not a Pod-only label, and not a subfield of `spec.ports`.

This approach is useful when Services follow different port conventions. For instance, `inventory` chooses `http`, while `pricing` may expose its API under the name `api`. Each Service declares its primary port without forcing every client to adopt different global names.

However, a label is shared Service metadata. A business client and an administrative tool should not arbitrarily flip the label back and forth to serve separate requests. If two caller groups need different interfaces, design appropriate access paths or separate Services.

### 4.2. Default property in the discovery client

When a Service does not set a primary-port label, the application can declare:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        primary-port-name: http
```

The corresponding property is `spring.cloud.kubernetes.discovery.primary-port-name`. It is a port name, not a port number and not a setting that makes the backend open a listener. This property belongs to the discovery group and differs from `spring.cloud.kubernetes.loadbalancer.port-name`. [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

With a DiscoveryClient accessing Kubernetes directly, place the property in the caller application's configuration. If using HTTP DiscoveryClient, identify where the instance list is built and perform port selection on the Discovery Server; do not assume a property set on the HTTP client will rewrite the port already received from the server.

For example, namespace scope and port metadata for observation can be configured together:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - retail
        primary-port-name: http
        metadata:
          add-ports: true
          ports-prefix: "port."
```

The example does not mandate Endpoints over EndpointSlice; choose the discovery backend according to your client's capabilities and deployment version. Endpoint port number comparisons in this lesson use the scenario introduced in section 2.

### 4.3. Which configuration wins?

With port names `http`, `https`, and `management`, the table below helps reason before running:

| Service Label | Discovery Property | Expected Selected Port Name |
| --- | --- | --- |
| `http` | `https` | `http`, because the label takes precedence |
| Absent | `http` | `http` |
| `management` | `http` | `management` |
| Absent | `management` | `management` |
| Absent | Absent | Follows the conventional-name branch; the referenced implementation chooses `https` before `http` |
| `htpp` | `http` | Label name does not exist; do not assume the property will be used |

A selection can be algorithmically valid yet wrong for business logic. Selecting `management` and getting HTTP `200` from `/actuator/health` still does not prove that port serves `/api/inventory`.

If a Service has only a single port named `metrics`, do not expect setting the property to `http` to synthesize an HTTP port or exclude that sole port. Port-selection switches only pick from existing data.

## 5. Reading the result through ServiceInstance

### 5.1. One instance has one primary port; metadata can list multiple ports

After selecting `http`, the endpoint result in the example scenario might contain:

```text
serviceId = inventory
host      = 10.42.1.21
port      = 8080
secure    = false
uri       = http://10.42.1.21:8080
```

The address above is illustrative only; never hardcode it in deployments. When port metadata export is enabled with prefix `port.`, you can observe keys such as `port.http`, `port.https`, and `port.management`.

In the referenced Fabric8 implementation, port metadata is built from endpoint data, so a matching example might look like:

```json
{
  "k8s_namespace": "retail",
  "port.http": "8080",
  "port.https": "8443",
  "port.management": "9090"
}
```

This is illustrative metadata, not the entire default framework JSON. Values in the map are strings. Other implementations or the `SERVICE` path may obtain port data at a different layer, so read the exact contract in use.

Do not assume a Pod with three ports becomes three `ServiceInstance` entries, one per port. On the endpoint path discussed here, the primary port is selected to construct the call target, while multi-port details can be retained in metadata. Disabling `metadata.add-ports` affects exporting extra entries, not how the primary port is requested.

### 5.2. Java code to observe the host and port pair

```java
package example.discovery;

import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public class InventoryDiscoveryInspector {

    private static final Logger log =
            LoggerFactory.getLogger(InventoryDiscoveryInspector.class);

    private final DiscoveryClient discoveryClient;

    public InventoryDiscoveryInspector(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<ServiceInstance> inspect() {
        List<ServiceInstance> instances =
                discoveryClient.getInstances("inventory");

        if (instances.isEmpty()) {
            log.warn("No inventory instance discovered");
        }

        for (ServiceInstance instance : instances) {
            var metadata = instance.getMetadata();
            log.info(
                    "service={} namespace={} host={} port={} secure={} uri={} "
                            + "httpPort={} httpsPort={} managementPort={}",
                    instance.getServiceId(),
                    metadata.get("k8s_namespace"),
                    instance.getHost(),
                    instance.getPort(),
                    instance.isSecure(),
                    instance.getUri(),
                    metadata.get("port.http"),
                    metadata.get("port.https"),
                    metadata.get("port.management"));
        }

        return List.copyOf(instances);
    }
}
```

Place the class within component-scan scope and invoke the method during diagnostics in an appropriate environment. This code only observes results; it does not alter discovery logic or another HTTP client's target list.

When evaluating logs, know the discovered namespace, the effective metadata prefix, and the connection mode. If the prefix changes to `endpoint-port.`, the `port.http` lookups in the example must change accordingly; a `null` value alone does not prove the backend lacks a port.

Do not override `getPort()` by grabbing an arbitrary value from metadata and pairing it with the existing host. Metadata may be populated from a broader port set or a different resource layer; before assembling a custom target, ensure the port number belongs to the expected host and protocol.

## 6. Port selection and HTTPS detection are two separate decisions

The selected port name determines the port number; URI construction also depends on secure-connection detection. The referenced implementation inspects signals such as the `secured` label or annotation, the list of known secure ports, and the port name `https`. [ServicePortSecureResolver 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/ServicePortSecureResolver.java).

Therefore, inspect all four parts together:

```text
host + port + scheme + actual listener protocol
```

Failure examples:

- Selecting `http` corresponding to backend `8080`, while a `secured: "true"` label causes the client to treat the target as HTTPS even though the listener only speaks HTTP.
- Selecting `https` and backend `8443` properly, while the certificate is invalid for the address used by the client.
- Selecting a port named `grpc`, then calling it with a standard HTTP client without an appropriate protocol path.

Setting a label or renaming a port does not configure certificates, enable TLS in Spring Boot, or replace client trust configuration. Setting `protocol: TCP` on a Service also does not specify whether the payload is HTTP or HTTPS.

If business and management ports use different protocols, a single Service-level security indicator may not express every desired call path. In that case, separating Services by interface or standardizing connection design is usually easier to control than relying on port-number heuristics.

## 7. Distinguishing DiscoveryClient from LoadBalancer in SERVICE mode

Spring Cloud Kubernetes LoadBalancer has two modes: `POD` and `SERVICE`. In `POD` mode, it uses DiscoveryClient to fetch instances, so discovery port selection directly applies. In `SERVICE` mode, the port of a multi-port Service is chosen via `spring.cloud.kubernetes.loadbalancer.port-name`; the target URL is built from the Service name and namespace. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Example choosing the HTTP path when calling through the Service:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: SERVICE
        port-name: http
```

With the sample Service, the difference can be seen as:

| Connection Path | Port-Selection Property to Check | Illustrative HTTP Target |
| --- | --- | --- |
| Endpoint discovery, used in matching POD path | `discovery.primary-port-name` and Service label | `10.42.1.21:8080` |
| Kubernetes LoadBalancer SERVICE mode | `loadbalancer.port-name` | `inventory.retail.svc.<cluster-domain>:80` |
| Standard HTTP client calling Service DNS directly | Port in the URL supplied by the application | `inventory.retail.svc:80` |

Replace `<cluster-domain>` with your cluster's actual domain. Short hostnames may resolve via the Pod's search path; do not hardcode another cluster's domain.

Do not change `discovery.primary-port-name` and assume every LoadBalancer path has definitely changed ports. First verify the active mode and which component builds the target list. In `SERVICE` mode, configure `loadbalancer.port-name` properly and check the resulting URL.

Likewise, do not assume writing a port into a request's logical URI overrides the port policy of every LoadBalancer implementation. Verify the instance-selection contract and how the HTTP client reconstructs the URI on the actual call path.

## 8. Diagnosing layer by layer

The following commands are an observation guide for a test cluster that already has suitable workloads. There is no need to grant cluster-wide permissions or modify resources before gathering data.

### 8.1. Confirming what the Service exposes

```shell
kubectl get service inventory -n retail -o yaml
```

Read `metadata.labels.primary-port-name` and each `spec.ports[].name`, `port`, `targetPort`, and `protocol`. Confirm the label sits on the exact Service discovery is reading, not a same-named Service in another namespace.

If the property changed while an old label remains, the label may continue to win. If the specified name is a targetPort name, fix the naming contract rather than changing port numbers at random.

### 8.2. Confirming the resolved backend port

For a discovery backend using Endpoints:

```shell
kubectl get endpoints inventory -n retail -o yaml
```

For a backend using EndpointSlice:

```shell
kubectl get endpointslices -n retail -l kubernetes.io/service-name=inventory -o yaml
```

Read the port name and port number together with the address list, not just the Service name. If `targetPort` is a name, verify the Pod declares that port name and the endpoint data reflects the expected port number.

During a rollout, different backend groups can carry different port numbers for the same logical name. Do not take a single number from one endpoint and assume it applies to every remaining Pod without inspecting the full result set.

### 8.3. Confirming the Pod and listener

```shell
kubectl get pods -n retail -l app=inventory -o wide
```

Match the address returned by discovery against the corresponding Pod and its readiness status. A `Ready` Pod does not guarantee every exposed port serves the expected protocol or that every business route exists. Check the listener, probe, and actual requirements of the API being called.

If the backend separates `server.port` and `management.server.port`, cross-check those two settings against the port definitions in the Service. Do not use a successful health endpoint response as proof that the business port was selected properly.

### 8.4. Confirming read permissions and data synchronization

The client needs RBAC permissions matching the Service and endpoint resources it uses. Missing endpoint read permissions can leave no data for port selection; missing Service read permissions can cause label information to be absent. ConfigMap or Secret permissions do not grant these permissions automatically.

Check for `Forbidden` errors, watch errors, and cache refresh timing. Changing a label on a Service must propagate through the implementation's watch or refresh path; do not assume the application sees the new result instantaneously after an update command.

Placing `discovery.primary-port-name` in a ConfigMap also does not guarantee a ConfigMap change recreates every discovery bean. Configuration Watcher, refresh mechanisms, and discovery caches are separate links in the chain. When dynamic reload is not designed for this setting, redeploying the client with the new configuration clearly defines when it takes effect.

## 9. Common port-misconfiguration scenarios

| Symptom | Hypothesis to Test | Evidence-Based Fix |
| --- | --- | --- |
| Property is `http` yet instance uses `https` | Label takes precedence, invalid label hits fallback, or another effective config applies | Read the label, effective property, and returned port name |
| Instance has PodIP while port equals Service port | Data-layer confusion or an instance transformation step | Cross-check endpoints, implementation, and host/port pair before calling |
| HTTP `404` on business path | Management port selected or wrong base path | Compare selected port against listener and actual routes |
| TLS error even though port number looks right | Scheme inferred from label or mismatched certificate config | Inspect `isSecure()`, URI, and check the TLS listener |
| Ports appear in metadata while `getPort()` differs | Metadata describes multiple ports while instance has one primary port | Identify which port name was selected rather than treating every key as primary |
| Changing port order changes behavior | Relying on the first-element branch | Specify an existing name via label or property |
| Changing discovery flag leaves SERVICE LoadBalancer unchanged | Using the property of a different mechanism | Check `loadbalancer.mode` and `loadbalancer.port-name` |
| No instances available to inspect ports | Issue with selector, readiness, namespace, RBAC, or endpoints | Ensure valid backend addresses exist before tuning port policy |

If business and management ports have different network policies, protocols, or consumers, you can create two Services with the same selector where each exposes only the appropriate interface—for example, `inventory` for the API and `inventory-management` for administrative tasks. This design choice avoids forcing callers to share a single primary port for conflicting purposes; access controls must still be configured accordingly.

Splitting Services does not automatically secure or expose a management endpoint. Keep backend configuration, resource-reader RBAC, and network access permissions aligned with the intent of each interface.

## 10. Scenario-based hands-on practice

Prepare the `retail` namespace, a backend with the three listeners from the opening table, and the multi-port Service described above. The caller application discovers only the necessary scope and holds permissions to read the required resources. Perform the following changes sequentially in a test environment; record the effective configuration after each step.

### Scenario A: Using the default property

Remove the `primary-port-name` label from the Service, set the discovery property to `http`, and inspect each instance. On the illustrative endpoint path, expect the backend address pair to carry port `8080`, not the Service port `80` paired with a PodIP.

### Scenario B: Observing label precedence

Keep the property as `http` and set the Service label to `primary-port-name: https`. Confirm the `https` path is selected, then check both the backend port number and the scheme. The backend must actually support TLS to evaluate connectivity; a certificate error does not prove the port-name selection algorithm failed.

### Scenario C: Intentionally selecting the management port

Set the label to `management` in the test environment. Inspect the result using the management path and explain why a client calling the business API will not automatically fall back to the business HTTP port. Afterward, restore the configuration to the intended purpose.

### Scenario D: Invalid name and fallback

Set a nonexistent name such as `htpp`. Record the behavior on your exact implementation and version. Compare it with the fallback branch described earlier, then fix the name to match. The system's success criterion is not "still able to call some port", but "selected the exact requested interface".

### Scenario E: Switching to the SERVICE path

If the application includes Spring Cloud Kubernetes LoadBalancer, test configuring `mode: SERVICE` and `port-name: http`. Confirm the call target uses the Service name with port `80` in the example. Explain why this port number differs from `8080` on the Pod endpoint path yet still reaches the same backend API.

Complete the exercise when you can trace where the requested port name comes from, which rule wins, whether the host/port pair sits at the Service or endpoint layer, whether the scheme matches the listener, and how to verify results after an update. Once those factors are clearly established, multiple ports become an explainable connection contract instead of an arbitrary discovery choice.
