# ServiceInstance ID, host, port, and URI

> Chapter: ServiceInstance and Ports  
> Module: SPRING_CLOUD_KUBERNETES

When calling `discoveryClient.getInstances("catalog")`, the application receives a list of `ServiceInstance` objects. Each element describes a target provided by the discovery mechanism: instance identifier, service identifier, host, port, and URI. Reading these fields accurately helps explain why a Service exposes port 80 while the caller connects to port 8080 on a Pod IP.

This lesson uses the scenario where `orders` discovers `catalog` in the `ports-lab` namespace. The focus is on interpreting the data and constructing accurate request addresses when integrating Spring with Kubernetes; from there, you will know when DiscoveryClient and Spring Cloud LoadBalancer are needed, and when calling through a Service alone is sufficient.

## 1. Objectives and scope

After this lesson, you will be able to:

- Distinguish `instanceId` from `serviceId`, Pod name, and network address.
- Read `host` and `port` in the context of calling a Pod directly versus calling via a Service.
- Interpret `getUri()`, `getScheme()`, and `isSecure()` without mistaking them for a connectivity check.
- Combine request path and query parameters with the instance URI.
- Cross-check discovery results against the Service, Pod, and EndpointSlice when troubleshooting errors.

The Java examples use Java 17 or later, standard Spring Cloud Commons APIs, and a compatible Spring Boot/Spring Cloud set managed by the BOM. The Kubernetes examples assume the cluster has the `discovery.k8s.io/v1` API. Code snippets, IP addresses, UIDs, and JSON outputs in this lesson are illustrative, not measurements from a real cluster.

The main hands-on section uses Fabric8 DiscoveryClient, a Service with a selector, and an HTTP backend. Cases such as ExternalName, multiple namespaces, and IPv6 are called out separately to avoid overgeneralizing from the simple example.

## 2. ServiceInstance is a target access descriptor

### 2.1. Key methods

| Method | Return Type | Meaning to Read |
| --- | --- | --- |
| `getInstanceId()` | `String` | Instance identifier provided by the discovery implementation |
| `getServiceId()` | `String` | Identifier of the discovered service group |
| `getHost()` | `String` | Hostname or IP address of the target |
| `getPort()` | `int` | Port associated with the instance |
| `isSecure()` | `boolean` | Information on whether HTTPS is used for the target |
| `getUri()` | `URI` | URI of the instance |
| `getScheme()` | `String` | Scheme if provided by the implementation |
| `getMetadata()` | `Map<String, String>` | Metadata supporting interpretation and selection |

The interface allows `getInstanceId()` and `getScheme()` to return null via default implementations. Not every DiscoveryClient is required to generate IDs or additional data in the same way. See the [Spring Cloud Commons ServiceInstance contract](https://github.com/spring-cloud/spring-cloud-commons/blob/main/spring-cloud-commons/src/main/java/org/springframework/cloud/client/ServiceInstance.java).

### 2.2. Example from the application's perspective

A data snapshot can be represented as follows:

```json
{
  "serviceId": "catalog",
  "instanceId": "e3a9a88e-19e1-4567-8a45-4d41e3d9a101",
  "host": "10.42.1.17",
  "port": 8080,
  "secure": false,
  "scheme": "http",
  "uri": "http://10.42.1.17:8080",
  "namespace": "ports-lab"
}
```

How to read it:

- `catalog` is the service the caller wants to find.
- The ID identifies the element according to the discovery implementation; it is not a DNS name.
- `10.42.1.17:8080` is the network target in this example.
- The URI represents the scheme together with the access target.
- The namespace adds context and does not automatically appear in every service name.

Nothing in this JSON proves that a business request has just succeeded. A syntactically valid address can still be blocked by a NetworkPolicy, point to a stopped process, or sit in stale discovery data that has not yet been updated.

## 3. instanceId: an element identifier, not an address to call

### 3.1. Distinguishing types of names and IDs

| Value | Example | What it is used for |
| --- | --- | --- |
| Service name | `catalog` | Finding the service in Kubernetes |
| Service ID in discovery | `catalog` | Logical parameter for discovery or LoadBalancer |
| Pod name | `catalog-7d8f6b95cf-q2h7m` | Identifying a Pod for logs, describe, and operations |
| Pod UID | `e3a9a88e-...` | Distinguishing the lifecycle of a Pod object |
| Instance ID | Value returned by discovery | Matching an element in discovery data |
| Network target | `10.42.1.17:8080` | Establishing a connection to a host and port |

Do not make HTTP calls to `http://<instanceId>` just because the ID looks like a hostname string. Address construction must rely on the instance's connection data and URI.

### 3.2. Instance ID in a specific Kubernetes implementation

In the referenced Fabric8 source code using the Endpoints API, the ID is taken from the `targetRef` UID if present; when missing, the implementation falls back to the Service UID. The endpoint host is normally taken from the endpoint IP.

This is a detail of the inspected implementation branch, not a guarantee that every client, every endpoint API, and every version generates IDs the same way. See [Fabric8's ID and host supplier](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/Fabric8InstanceIdHostPodNameSupplier.java).

A practical consequence is that you should not split an ID by hyphens to extract the namespace, Pod name, or port. If you need those values, read the corresponding field or metadata instead.

### 3.3. Lifecycle of an ID

Kubernetes assigns a UID to each object. Recreating a Pod with the same name produces an object with a different UID; restarting a container inside the same Pod does not mean creating a new Pod. See [Kubernetes object names and UIDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

If the discovery implementation uses the Pod UID as the instance ID, a Pod replacement can change the ID. Therefore:

- Do not use the instance ID as a customer ID, order ID, or business key.
- Do not persist a Pod's IP and ID long-term as a substitute for re-discovering the service.
- When logging errors, include the service ID, instance ID, host, and port for context.
- When using multiple clusters or namespaces, also record the observation scope.

The instance ID should also not be assumed to be a unique key across every combination of service and port. One Pod can belong to multiple Services; a fallback value may be shared across multiple endpoints. If a key is needed for diagnostic snapshots, you can use the combination of scope, service ID, instance ID, host, and port.

## 4. serviceId: the service group the caller is looking for

In Spring Cloud Kubernetes, the service ID normally corresponds to the Service's `metadata.name`. It does not have to match the backend's `spring.application.name`.

For example, the backend might run with:

```yaml
spring:
  application:
    name: catalog-backend
```

yet sit behind a Service named `catalog`. In that case, the name to query in the example is still:

```java
List<ServiceInstance> instances =
        discoveryClient.getInstances("catalog");
```

Do not assume that setting `spring.application.name` creates a Kubernetes Service or registers a Pod with a Service. Kubernetes still requires a matching selector, Pod labels, and endpoint data.

If discovery reads across multiple namespaces, the name `catalog` may appear in multiple places. To keep the meaning unambiguous for the hands-on lab, the caller only discovers the `ports-lab` namespace. In multi-namespace systems, you must define scoping rules before treating the service ID as sufficient to identify a target.

## 5. host: the address belonging to the right call path

### 5.1. Host does not contain an embedded scheme, path, or port

Valid host values can look like:

```text
10.42.1.17
catalog.ports-lab.svc.cluster.local
catalog.partner.example
fd00:10:42::17
```

The following strings are URIs or authorities, not plain hosts:

```text
http://10.42.1.17
10.42.1.17:8080
http://10.42.1.17:8080/api/products
```

If you construct `DefaultServiceInstance` yourself or write a custom implementation, do not put an entire URL into `host`. For data received from a library, understand the contract of that exact instance type instead of rewriting the string arbitrarily.

### 5.2. Pod IP differs from Service address

When discovery returns Pod endpoints, the host is usually a Pod IP. This IP is different from:

- The Service's `spec.clusterIP`.
- The IP of the node running the Pod.
- An external LoadBalancer address outside the cluster.
- The ingress hostname accessed by browser users.

A personal workstation might be able to read discovery data without having a route to Pod IPs. Succeeding when accessing the ingress from a personal machine does not prove you can connect directly to `10.42.1.17`.

With ExternalName, the target may be a domain name outside the cluster. Discovery of this Service type must be enabled explicitly depending on the version's capabilities; port and URI representation may also follow special conventions. The lab keeps `include-external-name-services: false` to examine only regular Pod endpoints.

### 5.3. Request path

```mermaid
flowchart LR
    A["orders wants to call catalog"] --> B{"How the target is resolved"}
    B --> C["Kubernetes Service DNS"]
    C --> D["ClusterIP and Service port"]
    D --> E["Pod and backend port"]
    B --> F["DiscoveryClient returns ServiceInstance"]
    F --> G["LoadBalancer selects instance"]
    G --> E
```

Both branches can end at the same backend, but the address the caller connects to differs in each branch. To explain host and port, first determine which branch you are looking at.

## 6. port: read alongside host to know the connection target

### 6.1. Example of Service port 80 forwarding to Pod port 8080

Illustrative Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: ports-lab
  labels:
    primary-port-name: http
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
    - name: management
      port: 9000
      targetPort: management
```

The backend Pod defines named ports:

```yaml
ports:
  - name: http
    containerPort: 8080
  - name: management
    containerPort: 9090
```

`containerPort` declarations describe the ports; the application must still actually listen on those ports. The business HTTP call path in the example is:

```text
Via Service:
catalog.ports-lab.svc.cluster.local:80
    -> Pod 10.42.1.17:8080

Via ServiceInstance as a Pod endpoint:
10.42.1.17:8080
```

Kubernetes uses `port` for the Service port and `targetPort` for the target port. If `targetPort` is a name, that name is resolved against the ports on the Pod. See [Kubernetes Service port mapping](https://kubernetes.io/docs/concepts/services-networking/service/).

### 6.2. Cross-checking with EndpointSlice

An EndpointSlice snippet might look like this:

```yaml
metadata:
  labels:
    kubernetes.io/service-name: catalog
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
  - name: management
    protocol: TCP
    port: 9090
endpoints:
  - addresses: ["10.42.1.17"]
    conditions:
      ready: true
    targetRef:
      kind: Pod
      namespace: ports-lab
      name: catalog-7d8f6b95cf-q2h7m
      uid: e3a9a88e-19e1-4567-8a45-4d41e3d9a101
```

This is data to inspect, not a manifest to apply manually to controller-managed slices. The port in the slice is the backend port. A Service can have multiple slices, so you must retrieve all slices carrying the corresponding Service label when cross-checking. See [EndpointSlice structure and grouping](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

In the endpoint-based discovery path, the selected `http` port in the example is 8080. Do not replace it with 80 just because the Service exposes 80: keeping the Pod IP while switching to the Service port can produce a completely wrong target.

### 6.3. One instance has one selected port

A Service having multiple ports does not mean each `ServiceInstance` carries multiple business URIs. `getPort()` returns a single integer; discovery must select one port for that element.

When there are multiple ports, Spring Cloud Kubernetes provides a selection mechanism via the Service label `primary-port-name` or the property `spring.cloud.kubernetes.discovery.primary-port-name`, followed by fallback rules. The Service label takes precedence over the global configuration. You should name ports and configure selection explicitly rather than relying on element ordering. See [port selection logic in DiscoveryClientUtils](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DiscoveryClientUtils.java).

Caller configuration can specify:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        primary-port-name: http
```

In the Service in section 6.1, the label `primary-port-name: http` also expresses that choice. If the two places conflict, check the precedence order; do not just read the caller configuration and conclude the result is wrong.

Cases with no port can result in a special value such as 0 depending on the implementation. Do not assume port 0 is the port the HTTP backend is listening on, and do not hardcode 8080 to mask data errors.

## 7. URI, scheme, and secure

### 7.1. The instance URI is a base address

Example:

```text
http://10.42.1.17:8080
│      │          │
scheme host       port
```

This URI does not yet contain a business path. To fetch product `SP-01`, the caller might need:

```text
http://10.42.1.17:8080/api/products/SP-01?currency=VND
```

`getUri()` does not know controller paths, context paths, API versions, or request queries. Those details belong to the API contract between caller and backend.

In the referenced `DefaultKubernetesServiceInstance` implementation, the scheme is derived from `secure` for standard HTTP/HTTPS cases. Special ports have separate handling branches; therefore, do not treat `scheme + host + ":" + port` as a universal formula for every instance type. See [URI implementation of KubernetesServiceInstance](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DefaultKubernetesServiceInstance.java).

### 7.2. secure describes protocol selection

The `secure` flag can be influenced by the `secured` label/annotation, the `known-secure-ports` list, and the port name `https` depending on the implementation. This is a metadata/port interpretation mechanism, not a TLS handshake verifying the backend. See [ServicePortSecureResolver](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/ServicePortSecureResolver.java).

For example, the ingress may serve `https://shop.example` while internal connections to Pods use HTTP 8080. In that case, an `http` scheme on the Pod endpoint URI can be completely valid. The ingress scheme does not automatically apply to every downstream hop.

Conversely, if the instance URI is HTTPS, the caller must also satisfy the trust store, certificates, and target hostname verified by TLS. Changing a label to `secured: "true"` does not automatically enable TLS on the backend process.

### 7.3. Port in the URI may be omitted

In Java `URI`, `getPort()` returns -1 when the URI does not include an explicit port component. Both `http://catalog.example` and `http://catalog.example:80` can describe HTTP access, yet they do not return the same `URI.getPort()` value.

Therefore, when comparing `ServiceInstance.getPort()` with `ServiceInstance.getUri().getPort()`, you must consider the scheme and the implementation's conventions. Do not conclude data is corrupted from a bare integer comparison alone. See [URI components in Java](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URI.html).

### 7.4. IPv6 and manual string concatenation

An IPv6 URI requires a form such as:

```text
http://[fd00:10:42::17]:8080
```

Concatenating a host manually using colons can produce a URI that is hard to parse or invalid. Use library-provided URIs and URI component utilities. If a discovery version builds an IPv6 URI incorrectly, record the host, port, and URI construction error to address it at the proper version level rather than patching it by splitting on `":"`.

## 8. Building a request URI from an instance

### 8.1. Example with DefaultServiceInstance

The following example creates in-memory data to understand the API; it does not perform Kubernetes discovery:

```java
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.DefaultServiceInstance;

ServiceInstance instance = new DefaultServiceInstance(
        "demo-instance-a",
        "catalog",
        "10.42.1.17",
        8080,
        false
);

System.out.println(instance.getInstanceId());
System.out.println(instance.getServiceId());
System.out.println(instance.getHost());
System.out.println(instance.getPort());
System.out.println(instance.getUri());
```

Corresponding illustrative output:

```text
demo-instance-a
catalog
10.42.1.17
8080
http://10.42.1.17:8080
```

`DefaultServiceInstance` is a convenient implementation of the abstraction, not proof that a real instance from Kubernetes always shares the same internal structure. See [DefaultServiceInstance source code](https://github.com/spring-cloud/spring-cloud-commons/blob/main/spring-cloud-commons/src/main/java/org/springframework/cloud/client/DefaultServiceInstance.java).

### 8.2. Appending path and query with a builder

The following class applies to the lesson's scope of standard HTTP/HTTPS Pod endpoints:

```java
package example.orders;

import java.net.URI;
import java.util.Map;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.web.util.UriComponentsBuilder;

public final class CatalogUris {

    private CatalogUris() {
    }

    public static URI product(ServiceInstance instance, String sku) {
        if (instance.getPort() < 1 || instance.getPort() > 65535) {
            throw new IllegalArgumentException(
                    "Instance does not have a valid backend port");
        }

        URI base = instance.getUri();
        String scheme = base.getScheme();

        if (!base.isAbsolute()
                || base.getHost() == null
                || !("http".equalsIgnoreCase(scheme)
                    || "https".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException(
                    "Instance does not have a suitable HTTP/HTTPS URI");
        }

        return UriComponentsBuilder.fromUri(base)
                .pathSegment("api", "products", "{sku}")
                .queryParam("currency", "{currency}")
                .encode()
                .buildAndExpand(Map.of(
                        "sku", sku,
                        "currency", "VND"))
                .toUri();
    }
}
```

With `sku = "SP 01"` and the example instance URI, the result is:

```text
http://10.42.1.17:8080/api/products/SP%2001?currency=VND
```

Using URI variables encodes data as values instead of treating special characters in the SKU as URL structure. Do not pre-encode the SKU and then encode it a second time. See [URI building and encoding in Spring Framework](https://docs.spring.io/spring-framework/reference/web/webflux/uri-building.html).

The method above assumes the API resides under the declared path. If the backend has a context path, include that context path in the URI-building convention; discovery does not infer that path from controllers automatically.

### 8.3. getUri does not select an instance

Reading the URI from one element does not load-balance across the list. Calling `instances.get(0)` on every request can concentrate traffic on the first element and fail when the list is empty.

If client-side selection is needed, use an appropriate LoadBalancer, handle the empty-instance case, and use the corresponding HTTP client. Once a physical URI has been chosen, avoid passing that URI into an HTTP client that interprets hosts as service IDs.

Example distinguishing address formats:

| Client usage | Input address |
| --- | --- |
| Client integrated with Spring Cloud LoadBalancer | `http://catalog/api/products/SP-01`, where `catalog` is the service ID |
| Standard HTTP client, after selecting an instance | `http://10.42.1.17:8080/api/products/SP-01` |
| Standard HTTP client calling via Service | `http://catalog.ports-lab.svc.cluster.local/api/products/SP-01` |

A URL-like string alone does not tell you whether the host will be treated as DNS or as a service ID; that also depends on the configured client and interceptors/filters. See [HTTP client integration with Spring Cloud Commons](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html).

## 9. Practice: capturing all instance fields

### 9.1. Configuration and dependencies for orders

The caller requires the Spring Boot web starter and `spring-cloud-starter-kubernetes-fabric8`. If performing client-side load balancing, add `spring-cloud-starter-loadbalancer` under a compatible BOM; merely reading the instance list does not require calling LoadBalancer.

Main application:

```java
package example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Illustrative configuration for `orders`:

```yaml
server:
  port: 8080

spring:
  application:
    name: orders
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - ports-lab
        use-endpoint-slices: true
        include-not-ready-addresses: false
        include-external-name-services: false
        primary-port-name: http
```

This scope restricts inspection to ready Pod endpoints within a single namespace. Depending on the version and DiscoveryClient type, where configuration is applied may differ; with HTTP DiscoveryClient via DiscoveryServer, check configuration on the server side. See the [DiscoveryClient guide for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 9.2. Observation endpoint using a dedicated DTO

There is no need to expose the raw discovery implementation object or all metadata over HTTP. The following DTO presents only the data relevant to this lesson:

```java
package example.orders;

import java.util.List;
import java.util.Map;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("ports-lab")
public class InstanceSnapshotController {

    private final DiscoveryClient discoveryClient;

    public InstanceSnapshotController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/lab/catalog-instances")
    public List<InstanceSnapshot> snapshots() {
        return discoveryClient.getInstances("catalog").stream()
                .map(this::snapshot)
                .toList();
    }

    private InstanceSnapshot snapshot(ServiceInstance instance) {
        Map<String, String> metadata = instance.getMetadata();
        String namespace = metadata == null
                ? null : metadata.get("k8s_namespace");

        String uri = null;
        String uriError = null;
        try {
            uri = instance.getUri().toString();
        } catch (IllegalArgumentException exception) {
            uriError = exception.getClass().getSimpleName();
        }

        return new InstanceSnapshot(
                instance.getInstanceId(),
                instance.getServiceId(),
                namespace,
                instance.getHost(),
                instance.getPort(),
                instance.isSecure(),
                instance.getScheme(),
                uri,
                uriError);
    }

    public record InstanceSnapshot(
            String instanceId,
            String serviceId,
            String namespace,
            String host,
            int port,
            boolean secure,
            String scheme,
            String uri,
            String uriError) {
    }
}
```

Enable the `ports-lab` profile for the caller. This controller only reads discovery data; it does not send requests to each URI. `uriError` lets you observe invalid URI construction cases while keeping the host and port for comparison.

### 9.3. RBAC for the single-namespace example

Use a dedicated ServiceAccount for `orders`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-discovery
  namespace: ports-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-reader
  namespace: ports-lab
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-discovery-reader
  namespace: ports-lab
subjects:
  - kind: ServiceAccount
    name: orders-discovery
    namespace: ports-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-reader
```

The caller Deployment must specify `serviceAccountName: orders-discovery`. Pod permissions satisfy the implementation's Pod queries; re-check permissions if you switch clients or enable additional metadata. The example does not grant ConfigMap or Secret permissions because reading ID, host, port, and URI does not require those two resources.

### 9.4. Preparing the backend and Service for comparison

The `catalog` backend in the lab uses the web starter and Actuator, configured as:

```yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
```

The application can provide a sample API:

```java
package example.catalog;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    @GetMapping("/api/products/{sku}")
    public Map<String, String> product(
            @PathVariable("sku") String sku,
            @RequestParam(name = "currency",
                    defaultValue = "VND") String currency) {
        return Map.of(
                "sku", sku,
                "currency", currency,
                "pod", System.getenv()
                        .getOrDefault("HOSTNAME", "local"));
    }
}
```

Place the controller under the root package of a Spring Boot application. Once the image is built, use the following illustrative Deployment, replacing `CATALOG_IMAGE` with your environment's actual image:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: ports-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: CATALOG_IMAGE
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
```

The `ports-lab` namespace must already exist. Use the Service from section 6.1. The probe here provides a ready backend for observation; do not interpret the management port as the product API port.

If Spring Security is present or the Actuator base path is changed, the probe configuration must match the actual access path. You do not need to include the health check path in the product URI construction logic.

## 10. Comparing results in the cluster

The following commands use PowerShell and serve as a hands-on guide.

### 10.1. Reading Service, Pod, and EndpointSlice

```powershell
kubectl get service catalog -n ports-lab -o yaml
kubectl get pods -n ports-lab -l app=catalog -o wide
kubectl get endpointslices -n ports-lab -l kubernetes.io/service-name=catalog -o yaml
```

Record:

1. Service name and namespace.
2. Service port and its corresponding `targetPort`.
3. IP of each Pod.
4. Backend port in each slice.
5. `targetRef.name`, `targetRef.uid`, and endpoint readiness.

If the cluster or library uses the legacy Endpoints API, read the exact resource the client watches. Do not compare one data source against a client reading a different source and assume they must match at every instant.

### 10.2. Reading the snapshot from orders

Assuming the `orders` Deployment includes the controller and configuration above, runs in `ports-lab`, and uses the proper ServiceAccount and profile:

```powershell
kubectl port-forward -n ports-lab deployment/orders 18081:8080
```

In another window:

```powershell
curl.exe -s http://127.0.0.1:18081/internal/lab/catalog-instances
```

Expected values once the data converges:

| Field | Value to verify |
| --- | --- |
| `serviceId` | `catalog` |
| `namespace` | `ports-lab` |
| `host` | Backend endpoint address, which in this example is the Pod IP |
| `port` | 8080 because the `http` port is selected |
| `secure` | false if no configuration marks this port as HTTPS |
| `uri` | HTTP URI with the backend host and port 8080 |
| `instanceId` | Value provided by the implementation; cross-check against UID when appropriate |
| `uriError` | null when the URI is constructed successfully |

Port-forwarding to the caller lets you read the snapshot from a personal workstation. It does not create a route from your personal machine to every returned Pod IP. Direct backend connectivity checks must be performed from a location with an appropriate network path.

### 10.3. Testing a change to the Service's preferred port

In the lab environment, change the preferred port label:

```powershell
kubectl label service catalog -n ports-lab primary-port-name=management --overwrite
```

Wait for the resource watch mechanism to update, then read the snapshot again. In this example, the observed change is that the port switches to 9090 and the URI uses that port. The host may remain unchanged; the instance ID may also remain unchanged because port selection does not recreate Pods.

At this point, sending a product request to that URI may return 404 or a management-port response. This is an API target selection error, even though the URI is valid and the port is reachable.

Restore immediately after the experiment:

```powershell
kubectl label service catalog -n ports-lab primary-port-name=http --overwrite
```

This experiment also shows that the caller's global `primary-port-name: http` property does not override the Service label. When investigating, check both places.

### 10.4. Testing a Pod lifecycle change

In the lab, you can perform a planned rolling restart and capture snapshots before and after. You do not need to preserve a fixed Pod IP for the experiment to succeed.

After Pods are replaced, compare the fields instead of only counting elements. The instance count may still be two, while the IDs and addresses have changed. Do not assume list ordering reflects Pod age, health, or priority order.

## 11. Common misconceptions

| Misconception | Consequence | How to handle |
| --- | --- | --- |
| Using instance ID as a hostname | Resolution failure or calling the wrong address | Use the instance's URI/host/port |
| Assuming service ID always equals application name | Querying the wrong name | Cross-check against the actual Service |
| Combining Pod IP with Service port | Connecting to a backend port that is not listening | Read the endpoint port and `targetPort` |
| Selecting the management port for business APIs | Connection succeeds but returns 404 or wrong content | Name ports and configure port selection explicitly |
| Adding `https` because the ingress uses HTTPS | TLS error on an internal HTTP hop | Check the protocol of the backend itself |
| Using `getScheme()` without handling null | Failures when switching discovery implementations | Check the client contract and actual URI |
| Caching the URI once at startup | Retaining the address of a replaced Pod | Use appropriate discovery/load-balancing mechanisms |
| Assuming a valid URI means a healthy backend | Missing network or readiness errors | Check health status and connectivity separately |
| Passing a physical IP to a client that treats host as service ID | Re-discovery using an invalid name | Separate logical client usage from direct client usage |
| Splitting a URI by colons | Breaks with schemes, IPv6, and omitted ports | Use `URI` or a URI builder |

When a real error occurs, collect the service ID, namespace, instance ID, host, port, secure flag, URI, and timestamp together. Then classify the issue by service lookup, endpoint selection, URI construction, connection, TLS, or HTTP handling.

## 12. Limitations of ServiceInstance data

A snapshot is discovery's view at a single point in time. It does not guarantee that:

- The Pod still exists when the caller connects.
- A recent readiness change has propagated to all caches.
- The returned address is reachable from every machine.
- The instance URI already includes business paths.
- The instance ID remains stable across Pod replacements.
- `secure` proves the certificate is valid.

With Spring Cloud Kubernetes's own LoadBalancer starter, `POD` and `SERVICE` modes also affect whether Pod endpoints or the Service address are used. Always check the active mode and call path before comparing host/port. See [Spring Cloud Kubernetes LoadBalancer modes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

If you only need to call an internal service via DNS and do not need client-side instance selection or metadata, calling through the Kubernetes Service can meet your needs. When instance data is needed, DiscoveryClient provides finer visibility and must be accompanied by RBAC, handling of changing data, and a clear error policy.

ConfigMap and Secret can supply configuration to the caller, while Configuration Watcher supports configuration refresh flows in suitable architectures. They do not alter the meaning of instance IDs, do not turn external addresses into Pod IPs, and do not automatically make a business URI valid.

## 13. Self-check exercises

### Scenario 1: Service port 80, instance port 8080

Service `catalog` has `port: 80`, `targetPort: http`; the Pod has port `http` at 8080. Discovery returns host `10.42.1.17` and port 8080.

Should you change the URI to `http://10.42.1.17:80` to "match the Service"?

**Hint:** No. The address is a Pod IP, so you must use the corresponding backend port. If you want to use the Service port, use the Service address and call path.

### Scenario 2: Instance ID unchanged while port changes

After changing the preferred port label from `http` to `management`, the ID and host stay the same while the port switches from 8080 to 9090.

Is this necessarily a discovery bug?

**Hint:** No. An instance can still represent the same underlying object while the selected port changes. Check the labels and port selection configuration.

### Scenario 3: URI is HTTP while users access HTTPS

Users reach the ingress over HTTPS, while the snapshot reports `http://10.42.1.17:8080`.

Can you conclude from that information alone that the URI is wrong?

**Hint:** No. Check the protocol used on the caller-to-backend hop; TLS may terminate at the ingress.

### Scenario 4: Address is correct but personal machine cannot connect

The snapshot returns a URI matching EndpointSlice, yet `curl` from a personal machine times out.

What should you check before changing the host?

**Hint:** Check the network path from the request origin to the Pod IP, and then examine NetworkPolicy, the listening port, and backend status. Discovery data does not create cross-cluster network routes.

### Scenario 5: Two namespaces both have a catalog Service

Discovery is enabled for two namespaces, and both contain a Service named `catalog`.

Is logging only `serviceId=catalog` enough to trace an error?

**Hint:** Not enough. You need the namespace/cluster scope together with the instance ID and network target. The search scope is part of interpreting the data.

Reading a `ServiceInstance` effectively means combining three layers of information: identifiers to know which element is being observed, host/port to know the connection target, and the URI together with the API contract to know where the request is sent.
