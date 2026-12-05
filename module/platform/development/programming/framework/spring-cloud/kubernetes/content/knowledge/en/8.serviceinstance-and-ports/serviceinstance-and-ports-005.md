# Port names and port-priority configuration

> Chapter: ServiceInstance and Ports  
> Module: SPRING_CLOUD_KUBERNETES

A Kubernetes Service can expose a business API, a management port, and a port for another protocol simultaneously. Meanwhile, each `ServiceInstance` carries a single `getPort()` value. `DiscoveryClient` must decide which port the caller will use; finding the right Pod while picking the wrong port can still cause the application to fail or call a different API.

This lesson explains port naming, the relationship between Service port names and Pod port names, and Spring Cloud Kubernetes's `primary-port-name` configuration. The running example features the `orders` application discovering `catalog` in the `port-priority-lab` namespace, with the API port and management port separated.

## 1. Objectives and example prerequisites

After this lesson, you will be able to:

- Read `name`, `port`, and `targetPort` accurately in a Service.
- Choose the appropriate name for `spring.cloud.kubernetes.discovery.primary-port-name`.
- Explain the precedence order between a Service label and the caller's discovery configuration.
- Recognize cases with only one port, no ports, or a nonexistent preferred name.
- Distinguish port selection from HTTP/HTTPS protocol selection.
- Inspect the actual port in `ServiceInstance` before wiring the configuration into a business call path.

The examples use Java 17 or later, a compatible Spring Boot/Spring Cloud set managed by the project BOM, and Kubernetes with the EndpointSlice API `discovery.k8s.io/v1`. The lab uses Fabric8 `DiscoveryClient` reading the Kubernetes API directly; do not mix in Kubernetes Java Client or HTTP DiscoveryClient in the same configuration.

The manifests, Java code, and outputs below are hands-on guides. IPs, port numbers, and expected results are used to explain the mechanism, not as a verified report from a real cluster run.

## 2. Three places where port names must be distinguished

Consider a Service with two ports:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: port-priority-lab
spec:
  selector:
    app: catalog
  ports:
    - name: api
      port: 80
      targetPort: http-app
    - name: management
      port: 9000
      targetPort: http-admin
```

The selected Pod has the declaration:

```yaml
ports:
  - name: http-app
    containerPort: 8080
  - name: http-admin
    containerPort: 9090
```

The fields play different roles:

| Field | Value in Example | Meaning |
| --- | --- | --- |
| `Service.spec.ports[].name` | `api` | Port name in the Service |
| `Service.spec.ports[].port` | 80 | Port exposed by the Service |
| `Service.spec.ports[].targetPort` | `http-app` | Reference to a named port on the Pod |
| `Pod.spec.containers[].ports[].name` | `http-app` | Port name in the Pod |
| `containerPort` | 8080 | Described backend port number |

Here, `api` and `http-app` do not need to be identical. `targetPort: http-app` is what links the Service to the Pod port named `http-app`. If `targetPort` is a number, Kubernetes uses that number; if omitted, the target port defaults to the Service port. See the [Kubernetes ServicePort contract](https://kubernetes.io/docs/reference/kubernetes-api/core/service-v1/).

Declaring `containerPort: 8080` does not open a socket or change process configuration automatically. The application must still actually listen on port 8080.

### 2.1. Naming rules

When a Service has multiple ports, each port must have a name to distinguish it. Service port names must be unique within the Service and valid under Kubernetes rules; for example, `api`, `management`, `http`, `https`. Use lowercase letters, digits, and hyphens; avoid underscores or spaces. See [multi-port Services](https://kubernetes.io/docs/concepts/services-networking/service/#multi-port-services).

Port names on Pods also have their own constraints following `IANA_SVC_NAME` and must be unique within the Pod. Do not assume the validation rules for `ServicePort` and `ContainerPort` names are completely identical. Short names like `http-app` and `http-admin` in the example work well for referencing. See [ContainerPort in the Pod API](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

### 2.2. Names convey semantics but do not configure protocols

Naming a port `http` does not turn an arbitrary TCP process into HTTP. Naming it `https` does not enable TLS automatically. Port names help tools and libraries interpret intent; the backend process, network policies, and HTTP clients must still be configured accordingly.

Similarly, `protocol: TCP` describes the transport protocol. It does not specify whether that port serves plain HTTP, HTTPS, gRPC, or another TCP-based protocol.

## 3. Which port names and numbers does DiscoveryClient see?

For a Service with a selector, Kubernetes manages endpoint data for matching Pods. An EndpointSlice excerpt for the example might be:

```yaml
metadata:
  labels:
    kubernetes.io/service-name: catalog
addressType: IPv4
ports:
  - name: api
    protocol: TCP
    port: 8080
  - name: management
    protocol: TCP
    port: 9090
endpoints:
  - addresses:
      - 10.42.1.21
    conditions:
      ready: true
```

This is illustrative data to read, not a manifest to apply manually to controller-managed EndpointSlices.

Key points to notice:

- The endpoint port names are `api` and `management`, matching the Service ports.
- The endpoint port numbers are 8080 and 9090, matching the backend.
- The name `http-app` helps Kubernetes resolve `targetPort` but does not become the name `api` in the caller's port-priority configuration.

The mapping flow can be pictured as follows:

```mermaid
flowchart LR
    A["Service: name api, port 80"] --> B["targetPort http-app"]
    B --> C["Pod: http-app = 8080"]
    C --> D["Endpoint: api = 8080"]
    D --> E["Discovery selects api"]
    E --> F["ServiceInstance: Pod IP, port 8080"]
```

Therefore, when you want to select the API in this example, the right configuration is:

```properties
spring.cloud.kubernetes.discovery.primary-port-name=api
```

Setting `primary-port-name=http-app` will not find that name in the illustrative endpoint port table. This misconfiguration can be masked by fallback selection, so the application starting cleanly does not prove the right port was selected.

A Service can generate multiple EndpointSlices. When Pods resolve the same target port name to different numbers, Kubernetes can group them into separate slices. When cross-checking discovery, read all slices and verify how your exact client version handles them. See [EndpointSlice ports and splitting](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

## 4. Port-priority configuration in Spring Cloud Kubernetes

There are two common configuration locations for the discovery path:

| Configuration | Location | Scope Expressed |
| --- | --- | --- |
| `primary-port-name` label | Service `metadata.labels` | Preferred port of that specific Service |
| `spring.cloud.kubernetes.discovery.primary-port-name` | Configuration of the app performing discovery | Global preferred name for that app's discovery |

### 4.1. Property on the caller

In `orders`:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        primary-port-name: api
```

The value is a port name, not a port number, address, URL, or path:

```text
Correct for the example: api

Does not correctly express the port name to select:
8080
http://catalog
/api/products
http-app
```

`http-app` can still be a valid name elsewhere; it is not the Service endpoint port key in this example.

The `primary-port-name` property does not accept a priority list such as `api,management`. Such a string does not mean "try api then try management"; it is not a mechanism for defining an arbitrary fallback chain.

### 4.2. Label on the Service

A Service can specify:

```yaml
metadata:
  name: catalog
  namespace: port-priority-lab
  labels:
    primary-port-name: api
```

Place the label on the Service. Putting that same label under the Deployment's `spec.template.metadata.labels` attaches it only to Pods; that is not equivalent to the Service label read by the port-selection algorithm.

Kubernetes accepts the label as metadata, yet the label itself does not alter `port`, `targetPort`, or how kube-proxy forwards traffic. Spring Cloud Kubernetes is the component that interprets it for port selection.

### 4.3. Service label takes precedence over caller property

If the Service has:

```yaml
metadata:
  labels:
    primary-port-name: management
```

while the caller has:

```properties
spring.cloud.kubernetes.discovery.primary-port-name=api
```

then the preferred name on this discovery path is `management`. With the example data, `ServiceInstance` will use backend port 9090 once discovery observes the change.

The Spring Cloud Kubernetes documentation describes selecting via the Service label before the global property, followed by conventional names and fallback selection. See [port selection in DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

This is precedence between two data sources within the discovery algorithm. It differs from Spring Boot's property source hierarchy—such as command-line arguments versus environment variables—which resolves the final value of a single application property.

## 5. Understanding the selection branches accurately

Do not memorize the algorithm as "setting `primary-port-name` always gives you that port." Both the number of ports and whether the name exists affect the outcome.

Simplified logic diagram of the referenced implementation:

```text
No ports                   -> special port value, e.g., 0
Only one port              -> use the sole port

Multiple ports:
    preferred name = Service label if present, otherwise discovery property
    preferred name found   -> use the port with that name
    https name exists      -> use https
    http name exists       -> use http
    otherwise              -> take an element according to internal data order
```

In the referenced source code, once the preferred name is chosen from the label or property, if that name is not found, the algorithm moves on to `https` and then `http`. It does not fall back to trying the global property when a Service label was selected but did not match. See [DiscoveryClientUtils and port selection order](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DiscoveryClientUtils.java).

Implementation details can vary across versions. The outcomes below are derived from this selection flow, assuming the corresponding endpoint discovery path is used.

### 5.1. Scenario table

| Available Port Names | Service Label | Caller Property | Expected Outcome |
| --- | --- | --- | --- |
| `api`, `management` | Absent | `api` | Selects `api` |
| `api`, `management` | `management` | `api` | Selects `management` |
| `https`, `http` | Absent | Absent | Selects `https` by convention |
| `https`, `http` | Absent | `http` | Selects `http` |
| `api`, `http` | `missing` | `api` | Does not retry `api` from property; moves to `http` |
| `api`, `management` | `missing` | `api` | No conventional name; falls into fallback element |
| Only `management` | Absent | `api` | Uses the single port |
| No ports | Any | Any | No valid business port target for default use |

In the two rows with `missing`, the configuration does not become valid just because the library still returns a port number.

### 5.2. Priority configuration is not a strict filter

The case where only the `management` port exists while the caller configures `api` is an important example: depending on the implementation branch, the sole port can still be chosen.

If the business requirement is "only call API, never use any other port," setting a preferred name alone is insufficient to enforce that constraint. Add appropriate validation of the configuration/discovery result or split Services so only the desired port group is exposed.

### 5.3. Do not rely on the first element

"First element" in fallback is not a stable contract for picking a business API. Ordering can be influenced by how data is collected and stored inside the library.

Writing `api` above `management` in the manifest is not a fix for a wrong preferred name. Fix the configured name and verify the result.

### 5.4. Misconfigurations can persist silently

Suppose you type `primary-port-name=ap1` instead of `api`:

- If the Service also has an `http` port: the application may still select a port via convention.
- If the Service only has `api` and `management`: the application may select a fallback element.
- In both cases, the application can start up normally.

Therefore, inspect `ServiceInstance.getPort()`, the URI, and the responding API. Never treat the absence of startup exceptions as proof that port selection is configured properly.

## 6. Port selection and HTTPS selection are two distinct steps

After a port is selected, Spring Cloud Kubernetes also determines whether to mark the target as secure. `secured` metadata, the `known-secure-ports` list, and the name `https` can influence this step depending on the implementation. See [ServicePortSecureResolver](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/ServicePortSecureResolver.java).

For example, consider a backend with two ports:

```yaml
ports:
  - name: api
    port: 80
    targetPort: 8080
  - name: api-tls
    port: 443
    targetPort: 8443
```

To prefer `api-tls`, you must select that name. Adding 8443 to `known-secure-ports` only helps interpret an already selected port; it does not tell discovery to switch from `api` to `api-tls`.

Conversely, if a port named `https` is selected via fallback while the backend only serves plain HTTP, the port name can cause the URI to use HTTPS and calls to fail during TLS. Fix any mismatch between port name, actual protocol, and metadata.

If a Service has both an HTTP management port and an HTTPS API, a Service-level `secured` label must also be evaluated against the exact port being selected. Do not use a single label to skip protocol verification for each access path.

## 7. Do not confuse with LoadBalancer port configuration in SERVICE mode

The following two properties do not replace each other:

| Property | Component Reading It | Primary Context |
| --- | --- | --- |
| `spring.cloud.kubernetes.discovery.primary-port-name` | DiscoveryClient | Selecting a port when building an instance from discovery |
| `spring.cloud.kubernetes.loadbalancer.port-name` | Spring Cloud Kubernetes's own LoadBalancer | Selecting a Service port in `SERVICE` mode |

In `POD` mode of the dedicated LoadBalancer starter, the instance list passes through `DiscoveryClient`, so discovery configuration is relevant. In `SERVICE` mode, that component targets the Service and uses its own port configuration; the default name is `http` per the documentation.

Dedicated example for `SERVICE` mode:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: SERVICE
        port-name: api
```

With this lesson's Service, this path selects Service port 80. Direct endpoint discovery selecting `api` yields backend port 8080. Both different numbers can be valid because the hosts and connection paths differ. See [modes and port selection in Kubernetes LoadBalancer](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

The hands-on section below only reads `DiscoveryClient` and does not require installing the dedicated LoadBalancer starter. Do not add `loadbalancer.port-name` and expect it to change the output of `discoveryClient.getInstances()`.

## 8. Preparing the experiment

### 8.1. Required components

The experiment includes:

- Backend `catalog` serving its API on 8080 and Actuator on 9090.
- Service `catalog` with port names `api` and `management` as in section 2.
- Caller `orders` using Fabric8 `DiscoveryClient` to capture the selected port.
- Namespace `port-priority-lab` with API read permissions in that namespace.

The backend needs the web starter and Actuator from your Spring Boot stack. The caller needs the web starter and `spring-cloud-starter-kubernetes-fabric8` under a compatible BOM. Merely inspecting discovery does not require adding a load balancer.

### 8.2. The catalog backend

Backend application configuration:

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

Simple business API, placed under the root package of the Spring Boot application:

```java
package example.catalog;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogController {

    @GetMapping("/api/catalog")
    public Map<String, String> catalog() {
        return Map.of(
                "service", "catalog",
                "purpose", "business-api",
                "pod", System.getenv()
                        .getOrDefault("HOSTNAME", "local"));
    }
}
```

The application needs a standard `@SpringBootApplication` main class. In the lab, this API runs on port 8080; management port 9090 provides the health endpoint.

Replace `CATALOG_IMAGE` with an actual image containing the application:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: port-priority-lab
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
            - name: http-app
              containerPort: 8080
            - name: http-admin
              containerPort: 9090
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http-admin
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
```

The probe uses `http-admin` because that is the Pod port name. The discovery property uses `api` because that is the endpoint/Service port name. These are two different references.

If the application uses security or changes the Actuator base path, adjust the probe to match. Only enable the management routes required for the lab environment.

### 8.3. Caller orders configuration

In `orders`:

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
          - port-priority-lab
        use-endpoint-slices: true
        include-not-ready-addresses: false
        include-external-name-services: false
        primary-port-name: api
        metadata:
          add-ports: true
          ports-prefix: "port."
```

`primary-port-name` is the preferred name; `metadata.add-ports` and `ports-prefix` only display port metadata. Enabling metadata does not re-select the port. See the [discovery properties reference](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

Enable the `port-priority-lab` profile to use the observation controller in the next section. The main class can be:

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

In an HTTP DiscoveryClient architecture via DiscoveryServer, identify which side builds the instance list to configure it there. A property set on the HTTP caller should not be assumed to alter the port-selection algorithm on the server.

### 8.4. Kubernetes API read permissions

Example using a dedicated ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-discovery
  namespace: port-priority-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-reader
  namespace: port-priority-lab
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
  namespace: port-priority-lab
subjects:
  - kind: ServiceAccount
    name: orders-discovery
    namespace: port-priority-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-reader
```

Deployment `orders` runs in the namespace above and specifies `serviceAccountName: orders-discovery`. Pod permissions support the discovery implementation's queries; re-check actual requirements when switching clients or metadata options.

You do not need Secret or ConfigMap read permissions merely to obtain port names and numbers from discovery. A 403 error when reading the API must be fixed in RBAC, not by changing the preferred port name.

## 9. Observing the selected port in Java

The controller below does not call the backend; it displays the discovery result and filtered port metadata:

```java
package example.orders;

import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("port-priority-lab")
public class PortSnapshotController {

    private final DiscoveryClient discoveryClient;

    public PortSnapshotController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/lab/catalog-ports")
    public List<PortSnapshot> snapshots() {
        return discoveryClient.getInstances("catalog").stream()
                .map(this::snapshot)
                .toList();
    }

    private PortSnapshot snapshot(ServiceInstance instance) {
        Map<String, String> ports = new TreeMap<>();
        Map<String, String> metadata = instance.getMetadata();

        if (metadata != null) {
            metadata.forEach((key, value) -> {
                if (key.startsWith("port.")) {
                    ports.put(key, value);
                }
            });
        }

        return new PortSnapshot(
                instance.getServiceId(),
                instance.getHost(),
                instance.getPort(),
                instance.isSecure(),
                instance.getUri().toString(),
                ports);
    }

    public record PortSnapshot(
            String serviceId,
            String host,
            int selectedPort,
            boolean secure,
            String uri,
            Map<String, String> ports) {
    }
}
```

Illustrative output when selecting `api`:

```json
[
  {
    "serviceId": "catalog",
    "host": "10.42.1.21",
    "selectedPort": 8080,
    "secure": false,
    "uri": "http://10.42.1.21:8080",
    "ports": {
      "port.api": "8080",
      "port.management": "9090"
    }
  }
]
```

Metadata containing multiple ports does not mean LoadBalancer tries all of them sequentially. The primary port remains `selectedPort` obtained from `getPort()`.

When multiple endpoint groups have different ports, read the metadata alongside the instance and corresponding endpoint data. Do not grab an arbitrary aggregated metadata map and assign ports manually to every Pod.

## 10. Hands-on: changing priority configuration

The commands below use PowerShell. The namespace, applications, and Service must be deployed first; Deployment `orders` must include the observation controller and enable the right profile.

### 10.1. Verifying source data

```powershell
kubectl get service catalog -n port-priority-lab -o yaml
kubectl get pods -n port-priority-lab -l app=catalog -o wide
kubectl get endpointslices -n port-priority-lab -l kubernetes.io/service-name=catalog -o yaml
```

Verify that the Service has the two names `api` and `management` and that endpoint data carries backend port numbers 8080 and 9090. If endpoints are missing, fix the selector, `targetPort` name, or readiness first.

Do not manually edit controller-managed EndpointSlices to force a result. Fix the Service, Pod, or backend process declaration at the source generating the data.

### 10.2. Reading the result from the caller

Open a port-forward window:

```powershell
kubectl port-forward -n port-priority-lab deployment/orders 18081:8080
```

In another window:

```powershell
curl.exe -s http://127.0.0.1:18081/internal/lab/catalog-ports
```

When there is no `primary-port-name` label on the Service, the caller's `api` property should resolve to backend port 8080 in the example.

The snapshot is observation data from the caller. Port-forwarding to the caller does not create a route from your personal machine to every Pod IP returned in the snapshot.

### 10.3. Letting a Service label override caller configuration

```powershell
kubectl label service catalog -n port-priority-lab primary-port-name=management --overwrite
```

After discovery data updates, read the snapshot again. The expected result is `selectedPort: 9090`, even while the caller property remains `api`.

Changing the label does not require restarting the backend because the backend ports and process have not changed. Discovery still needs time to receive the event; if no update appears, check the watch, cache, and client type in use.

This change is strictly for the lab. You do not need to send business traffic to the management port to prove that the port was selected.

### 10.4. Selecting the right ServicePort name

```powershell
kubectl label service catalog -n port-priority-lab primary-port-name=api --overwrite
```

Read the snapshot again and wait for the port to return to 8080. The `api` label matches the endpoint port name even though `targetPort` is `http-app`.

If you want to investigate a wrong-name error, you can temporarily set the label to `http-app` in the lab and inspect the logs and snapshot. Because `api` and `management` include neither `https` nor `http`, selection falls into the fallback branch; do not assert that it must become 8080 or 9090.

Even if the result happens to remain 8080 by chance, the `http-app` label is still wrong for the port table under study.

### 10.5. Removing the label to use the global configuration

```powershell
kubectl label service catalog -n port-priority-lab primary-port-name-
```

The trailing hyphen in the `kubectl label` command removes the label. Once the label is gone, the caller's `api` discovery property becomes the preferred name source again.

If you want to keep the policy at the Service level instead of removing it, you can re-apply:

```powershell
kubectl label service catalog -n port-priority-lab primary-port-name=api --overwrite
```

Pick a clear final state for the lab and note that value so anyone running tests later does not have to guess.

### 10.6. Verifying what the two ports actually serve

Pick a backend Pod and open a dedicated port-forward:

```powershell
$catalogPod = kubectl get pods -n port-priority-lab -l app=catalog -o jsonpath='{.items[0].metadata.name}'
kubectl port-forward -n port-priority-lab "pod/$catalogPod" 18080:8080 19090:9090
```

In the request window:

```powershell
curl.exe -i http://127.0.0.1:18080/api/catalog
curl.exe -i http://127.0.0.1:19090/actuator/health
curl.exe -i http://127.0.0.1:19090/api/catalog
```

With the sample backend, port 8080 serves the business API, while port 9090 serves health and has no matching business controller on a typical management context.

This check distinguishes "TCP connects" from "right port for the API". Because port-forward goes directly to the Pod, it is not a full verification of the LoadBalancer path or the Service path.

## 11. Choosing a configuration strategy based on requirements

### 11.1. When all services follow the same convention

If Services uniformly expose their business port under the name `api`, you can set the global discovery property to `api`. Exception Services need explicit configuration and verification of the results.

Naming conventions should express a stable purpose. Never name a port `8080` merely to mirror the current number, because an API purpose may move to another port number in a future release.

### 11.2. When each Service has its own convention

A `primary-port-name` label on each Service specifies the port to use for that Service. However, the label affects all callers interpreting this convention, so changing the label must be treated as changing the application's routing contract.

Setting a new label is not a trivial single-field YAML edit: once discovery updates, the same service ID can route callers to a different port.

### 11.3. When callers need different ports

Suppose `orders` needs the API, whereas an admin tool needs the management port. One shared priority label on a single Service cannot express two independent choices for two callers.

Consider two Services selecting the same Pod group while exposing separate purposes:

```text
catalog-api
    exposes only the business API

catalog-management
    exposes the management interface to the appropriate consumers
```

Each caller uses the appropriate service ID. This pattern also makes access policies and traffic observation clearer. Splitting Services does not enforce network access control by itself; appropriate network policies and authentication are still required.

### 11.4. When renaming a port

Renaming `api` to `public-api` requires reviewing all reference points:

- The Service's `primary-port-name` label.
- The caller's discovery property.
- LoadBalancer `SERVICE`-mode port configuration, if used.
- Monitoring tools or other configurations referencing the ServicePort name.
- `targetPort` and probes if Pod port names are also changed.

If only the ServicePort name changes, a probe using the Pod port name `http-admin` does not automatically need changes. If you rename a Pod port and forget to update `targetPort`, endpoints may fail to resolve the target port.

Sequence changes in a backward-compatible way and inspect results at each stage. Do not assume all instances and caches update simultaneously.

## 12. Updating configuration does not mean every component switches immediately

There are two distinct types of changes in this lesson:

| Change | Component Observing | What to Verify |
| --- | --- | --- |
| Editing a label on a Service | Client watching the Kubernetes API | Event is received and the instance list is updated |
| Editing an application property | Active Spring configuration mechanism | Effective value and whether related beans are recreated |

Putting `primary-port-name` in a ConfigMap can help manage configuration, yet editing the ConfigMap alone does not prove `DiscoveryClient` has reloaded and applied the value. Configuration Watcher is only useful when integrated with an appropriate refresh flow; some settings still require a refresh or rollout depending on the running version's design.

The lab uses fixed caller configuration and changes the Service label to separate these two concerns. In production deployments, verify the application's actual reload mechanism rather than assuming every property is dynamic.

A Secret is unnecessary merely to store a preferred port name. A port name is routing configuration, not a password or credential.

## 13. Diagnosing unexpected results

| Symptom | Causes to Investigate | Verification Step |
| --- | --- | --- |
| Configured `api` yet 9090 is selected | Service label prefers `management` | Inspect Service `metadata.labels` |
| Used `http-app` and outcome is confusing | Confusing Pod port name with ServicePort name | Inspect EndpointSlice port names |
| Service with only `management` is still discovered | Single-port branch | Do not treat the priority property as a strict filter |
| Port number is right yet HTTPS scheme is wrong | Metadata or port name mismatches protocol | Check `secure`, URI, and backend config |
| Changing `loadbalancer.port-name` leaves snapshot unchanged | Edited config for a different component | Check whether inspecting `DiscoveryClient` or `SERVICE` mode |
| Service has ports yet endpoints are missing | Selector, `targetPort`, or readiness | Cross-check Pods and EndpointSlices |
| Metadata lists multiple ports yet `getPort` returns one | `ServiceInstance` model behavior | Use the selected port for the corresponding call path |
| Label changed yet snapshot stays the same | Watch delay, cache, or API error | Check discovery logs and watch permissions |
| Caller returns an empty list | Not necessarily caused by port selection | Check namespace, readiness, selector, and RBAC |

Additional inspection commands:

```powershell
kubectl describe service catalog -n port-priority-lab
kubectl get deployment catalog -n port-priority-lab -o yaml
kubectl logs deployment/orders -n port-priority-lab
kubectl auth can-i watch endpointslices.discovery.k8s.io --as=system:serviceaccount:port-priority-lab:orders-discovery -n port-priority-lab
```

The command using `--as` requires the executing account to have impersonation permission. If impersonation is denied, you cannot yet conclude that the caller's ServiceAccount lacks EndpointSlice read permission.

When recording an incident, capture the Service name, namespace, priority label, effective property, endpoint port name, selected port, and URI. This data separates wrong-name selection from network or application failures.

## 14. Reinforcement exercises

### Scenario 1: Confusing targetPort

A Service has `name: rest`, `port: 80`, `targetPort: web`; the Pod has `name: web` and `containerPort: 8080`. Which priority name should the caller configure?

**Hint:** `rest`, because that is the Service/endpoint port name. `web` is the name used to resolve the port on the Pod.

### Scenario 2: Conflicting label and property

A Service has two port names `api` and `admin`, with priority label `admin`; the caller configures priority `api`.

**Hint:** The Service label takes precedence on the inspected discovery path. To change behavior, update the label or change how the service is exposed.

### Scenario 3: Invalid label but valid property

A Service has `api` and `http`, with priority label `missing`; the caller configures `api`.

**Hint:** In the referenced algorithm, after the label fails to match, selection moves to conventional names. Port `http` can be selected; the `api` property is not retried.

### Scenario 4: Backend with only one port

A Service only has `admin`, and the caller sets `api`. Can this be relied on to stop the app from accidentally calling the management port?

**Hint:** No. The single-port branch can still pick `admin`. Express the constraint through Service design or more explicit validation.

### Scenario 5: HTTPS on a custom port

A Service has `api` and `api-tls`. Does adding the backend port number of `api-tls` to `known-secure-ports` automatically make it the preferred port?

**Hint:** No. `api-tls` must be selected first; the secure rule interprets the protocol for the already selected port.

Port names are part of the contract between Kubernetes declarations, endpoint data, and Spring callers. Priority configuration is only reliable when names are placed at the right layer, precedence order is clearly understood, and `ServiceInstance` results are verified against the actual serving target.
