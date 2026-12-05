# Service port, targetPort, and containerPort

## 1. Problem to solve

In the **ServiceInstance and Ports** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson clarifies three port declarations that frequently appear side by side yet serve distinct roles: Service `port`, Service `targetPort`, and Pod `containerPort`.

Suppose the Spring Boot application `orders` listens on port `8080`, while the Kubernetes Service exposes port `80`. A caller can access it through the Service name or use Spring Cloud LoadBalancer to pick a Pod directly. It is the same backend, yet the two call paths require two different address-and-port pairs:

```text
Via Service:     orders.learning.svc.cluster.local:80
Direct Pod call: <Pod-IP>:8080
```

Understanding this distinction helps you read `ServiceInstance` accurately, configure multiple ports, and diagnose situations where discovery returns instances yet requests still fail.

After this lesson, you will be able to:

- Read manifests to identify the client-facing port, the backend port, and the port the application actually listens on.
- Use numbers or names in `targetPort` without confusing them with the Service port's own name.
- Cross-check the Service, EndpointSlice, and `DiscoveryClient` output.
- Distinguish Spring Cloud Kubernetes's Pod-selection path from its Service-call path.
- Keep application configuration, readiness probes, and port metadata consistent during deployment.

This lesson uses a standard selector-based ClusterIP Service and Pods without `hostNetwork`. Headless Services, ExternalName Services, self-managed EndpointSlices, and service meshes have specific details that must be verified against the actual network path.

## 2. Where are the three declarations located and what do they mean?

| Declaration | Typical Location | Role |
| --- | --- | --- |
| `port` | `Service.spec.ports[].port` | The port the Service exposes to clients calling via the Service |
| `targetPort` | `Service.spec.ports[].targetPort` | The port number or port name to look up on target Pods |
| `containerPort` | `Pod.spec.containers[].ports[].containerPort` | Container port declaration; may include a name so other components can reference it |
| `server.port` | Spring Boot configuration | The port the application's web server is actually configured to listen on |

According to the Kubernetes API, `targetPort` accepts a number or a name; if omitted, the value of `port` is used as the target port. See [ServicePort definition in the Kubernetes API](https://kubernetes.io/docs/reference/kubernetes-api/core/service-v1/).

What must be verified in operations is **whether the process is actually listening on the target port**. Declaring `containerPort: 8080` does not start the web server, does not modify `server.port`, and does not create any port translation inside the application. Nor does Kubernetes treat a missing `containerPort` declaration as a firewall rule blocking the port. See [container ports field in the Pod API](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

With Spring Boot, the web server port can be set via `server.port`; in manifests, the `SERVER_PORT` environment variable is commonly used. See [Spring Boot application properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html).

### 2.1. Which values must match?

For a typical HTTP application within the scope of this lesson:

```text
The backend port that targetPort resolves to
    must match the port the process is listening on.

Service port
    can differ from the backend port.

containerPort
    should accurately describe the process; if referenced by name,
    that name must exist and point to the right port number.
```

There is no general requirement that `port = targetPort = containerPort`. Having all three equal `8080` is merely one convenient configuration choice.

## 3. Running example: Service 80 to application 8080

### 3.1. Spring Boot backend

Assume the project includes Spring Boot Web and uses Java 17 or later. The example below creates a `/hello` endpoint to distinguish replicas; the code is packaged into an image that the cluster can pull.

```java
package example.orders;

import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @GetMapping("/hello")
    public Map<String, String> hello() {
        return Map.of(
                "service", "orders",
                "instance", System.getenv().getOrDefault("HOSTNAME", "local"));
    }
}
```

In the lab environment, assume the `learning` namespace already exists. Replace the illustrative image `registry.example.com/learning/orders:1.0` with your application's actual image before applying the manifest.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/learning/orders:1.0
          env:
            - name: SERVER_PORT
              value: "8080"
          ports:
            - name: app-http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /hello
              port: app-http
            initialDelaySeconds: 5
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: learning
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: app-http
      protocol: TCP
```

There are two different port names, and this is intentional:

- `http` is the name of the port entry on the Service.
- `app-http` is the port name on the Pod that the Service references via `targetPort`.

### 3.2. Tracing a request

Suppose a Pod has the illustrative IP `10.244.1.10`:

```mermaid
flowchart LR
    C["Client"] --> S["orders:80"]
    S --> E["Eligible endpoint: 10.244.1.10:8080"]
    E --> A["Spring Boot listening on 8080"]
    T["targetPort = app-http"] -. "resolve name on Pod" .-> E
    P["containerPort: 8080, name: app-http"] -. "describes port" .-> A
```

`targetPort` is part of the mapping configuration, not an intermediary server with its own socket. There is also no extra translation step from `8080` to `containerPort` once the request reaches the right Pod port.

| Call Target in Example | Port Used | Explanation |
| --- | --- | --- |
| `orders` in the same namespace | `80` | Calls the Service using the port exposed by the Service |
| `orders.learning.svc.cluster.local` | `80` | Same Service path, written as a full DNS name |
| `10.244.1.10` | `8080` | Calls the backend directly on the application port |
| `orders` | `8080` | This Service does not expose that port |
| `10.244.1.10` | `80` | The example Pod has no process configured to listen on that port |

The domain `cluster.local` is a common assumption in examples; your cluster may use another domain. Connectivity also depends on network policies and network infrastructure, even when the address and port pair is already correct.

## 4. Numeric, omitted, and named targetPort

### 4.1. Numeric: the target is the declared port number

The Service ports section can be replaced with:

```yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
    protocol: TCP
```

In this example, the backend must still listen on `8080`. Kubernetes does not need to look up the name `app-http` to determine the target port.

Practical consequence: if `targetPort` is the number `8080`, declaring `containerPort: 9090` will not automatically redirect requests to `9090`. If the process still listens on `8080`, requests can succeed even though the container manifest description is inconsistent. If the process switches to `9090`, the `8080` mapping must be updated accordingly.

### 4.2. Omitted targetPort: no automatic detection of the application port

```yaml
ports:
  - name: http
    port: 80
    protocol: TCP
```

For the regular Service in this lesson, the target port defaults to `80`. There is no automatic step that reads `server.port`, picks a single `containerPort`, or probes the application's open sockets.

This is a common way to introduce bugs: the application runs on `8080`, the Service exposes `80`, and the manifest author omits `targetPort`. The Service can still be created successfully while requests hit the wrong backend port.

### 4.3. Named: looking up the port name on each Pod

```yaml
# On the Service
ports:
  - name: http
    port: 80
    targetPort: app-http
```

```yaml
# On the Pod's container
ports:
  - name: app-http
    containerPort: 8080
```

Kubernetes allows the same named `targetPort` to resolve to different port numbers on different Pods. This is useful when changing the backend port across versions while keeping the Service port stable. See [Service port definitions and named targetPort](https://kubernetes.io/docs/concepts/services-networking/service/#port-definitions).

Distinguish clearly:

```text
Service.spec.ports[].name = http
Service.spec.ports[].targetPort = app-http
Pod container port name = app-http
```

The Service port name `http` is not a keyword telling Kubernetes to automatically select a container port named `http`. The link to the Pod lives in `targetPort`.

`targetPort: 8080` is a number, whereas `targetPort: "8080"` is a string. A string is treated as a port name and must obey naming rules; putting quotes around a number is not an equivalent way to declare a numeric port. Use meaningful names such as `app-http` when referencing by name.

## 5. Named ports when changing ports during a rolling update

Suppose the old version runs on `8080` and the new version runs on `8081`. Both declare the name `app-http` and both match the Service's selector:

| Pod Version | Application Port | Pod Port Name | Service targetPort |
| --- | --- | --- | --- |
| Old | `8080` | `app-http` | `app-http` |
| New | `8081` | `app-http` | `app-http` |

For the new Pod, update both the application configuration and the port declaration together:

```yaml
env:
  - name: SERVER_PORT
    value: "8081"
ports:
  - name: app-http
    containerPort: 8081
```

The Service port remains `80`. Clients calling through the Service do not need to know which backend port number each replica uses.

With EndpointSlice, endpoints with different port sets may be organized into separate slices. Consumers must read the port paired with each endpoint group; never take a single port number and pair it arbitrarily with every IP. See [how EndpointSlices are grouped by port](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Illustrative expectation during the transition window:

```text
orders:80 -> old Pod 10.244.1.10:8080
          -> new Pod 10.244.2.20:8081
```

This is an expectation from the example configuration, not an observed execution result. Check readiness and actual endpoint contents. If the caller picks individual Pods itself, verify that the discovery implementation returns the right port for each endpoint before adopting this port-change strategy.

Changing only `containerPort` without changing `SERVER_PORT` points the port name to a port where the app is not listening. Conversely, changing only `SERVER_PORT` leaves mappings or probes referencing the old name pointing to a port number that is no longer valid.

## 6. ServiceInstance must pair the right host and port

`ServiceInstance` is the Spring-side model describing a call target, carrying fields such as host, port, URI, and the secure flag. Always read the host/port pair together instead of reading `getPort()` in isolation and assuming it is the Service port.

For the discovery path returning Pod endpoints in the example:

```text
host = 10.244.1.10
port = 8080
uri  = http://10.244.1.10:8080
```

For the path calling through the Service:

```text
host = orders.learning.svc.cluster.local
port = 80
```

Combining a Pod IP with port `80` or combining Service DNS with backend port `8080` breaks consistency of the call target. A backend port does not automatically become the port exposed by the Service.

### 6.1. Port selection when discovery sees multiple ports

The Spring Cloud Kubernetes documentation describes name-based port selection: the `primary-port-name` label on the Service takes precedence over `spring.cloud.kubernetes.discovery.primary-port-name`; when unconfigured, fallback rules check for HTTP/HTTPS port names and finally the first port. See [DiscoveryClient port rules in branch 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

Example selecting the business port using a Service label:

```yaml
metadata:
  name: orders
  namespace: learning
  labels:
    primary-port-name: http
```

Or configuration on the DiscoveryClient consumer side:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        primary-port-name: http
```

The value `http` in both examples is the **Service port name**, corresponding to the endpoint port name selected by discovery; it is not `app-http`, which is used to resolve `targetPort` on the Pod.

If both the label and the client property are present, check the effective precedence and whether the value matches an existing port name. Do not rely on YAML ordering to define the business port of a multi-port Service.

### 6.2. Logging DiscoveryClient results in the lab

You can add the following configuration to a caller application that already has an appropriate discovery starter. The example prints the host/port pair and URI when the runner executes:

```java
package example.caller;

import org.springframework.boot.ApplicationRunner;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DiscoveryPortDiagnostics {

    @Bean
    ApplicationRunner printOrdersInstances(DiscoveryClient discoveryClient) {
        return args -> discoveryClient.getInstances("orders").forEach(instance ->
                System.out.printf(
                        "serviceId=%s host=%s port=%d secure=%s uri=%s%n",
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.isSecure(),
                        instance.getUri()));
    }
}
```

This runner does not send HTTP requests to the backend. Having instances does not prove the socket is listening or that the network path permits connections. If instances do not appear immediately at startup, check synchronization state, namespace, and read permissions instead of changing ports randomly.

This lesson uses the Spring Cloud Kubernetes 3.3 branch as a reference point when explaining properties. Projects on another branch should check their corresponding documentation and BOM-managed dependencies; the examples do not claim any particular version is the latest.

## 7. Distinguishing POD and SERVICE modes of LoadBalancer

Spring Cloud Kubernetes LoadBalancer has two modes: `POD` and `SERVICE`. According to the 3.3 documentation, `POD` uses DiscoveryClient to obtain instances; `SERVICE` builds the target from the Service DNS and Service port. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

| Target Selection Path | Host in Example | Matching Port | Next Backend Selector |
| --- | --- | --- | --- |
| Discovery endpoint / POD | Pod IP | `8080` | Caller picks the instance; request goes to that endpoint |
| SERVICE | Service DNS | `80` | Kubernetes routes Service traffic to a backend |
| Direct DNS HTTP client | Service DNS | `80` | Kubernetes; DiscoveryClient is not needed just for a DNS call |

Example configuration for the corresponding Kubernetes LoadBalancer starter:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: SERVICE
        port-name: http
```

`loadbalancer.port-name` selects the Service port in `SERVICE` mode. It differs from `discovery.primary-port-name`, which governs how DiscoveryClient chooses a port. Adding a property alone does not alter the path of an HTTP client that is not integrated with LoadBalancer.

This example also assumes the Service has a port named `http`. If the Service has only one port, selection is simpler; if it has multiple ports, name them and specify the desired port explicitly. Cross-check both host and port after switching modes to avoid carrying a backend port number from the `POD` path into the `SERVICE` path.

## 8. Multiple ports: separating business APIs and management

Suppose a variant of the backend serves its API on `8080` and its management server on `9090`. With Spring Boot Actuator and appropriate configuration:

```yaml
server:
  port: 8080
management:
  server:
    port: 9090
```

This configuration belongs to the multi-port variant; the initial `/hello` backend does not automatically include a management server unless the Actuator dependency and configuration are added.

The Pod declares two ports:

```yaml
ports:
  - name: app-http
    containerPort: 8080
  - name: admin-http
    containerPort: 9090
```

The Service can map them as follows:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: learning
  labels:
    primary-port-name: http
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: app-http
      protocol: TCP
    - name: management
      port: 9001
      targetPort: admin-http
      protocol: TCP
```

In a multi-port Service, each entry needs a clear name to distinguish it. See [Kubernetes multi-port Services](https://kubernetes.io/docs/concepts/services-networking/service/#multi-port-services).

Comparison table for this variant:

| Purpose | Via Service | Direct to Pod |
| --- | --- | --- |
| Business API | `orders:80` | `<Pod-IP>:8080` |
| Management | `orders:9001` | `<Pod-IP>:9090` |

If a caller accidentally selects the management port and calls `/hello`, the HTTP error can look different from a connection error. That port may be open yet not serve the required business endpoint. Always verify both endpoint functionality and the selected port.

Declaring a management port in the Pod does not require the business Service to expose that port. Whether a separate management Service is needed is a deployment decision; business discovery should explicitly select the required API port.

## 9. Probes, protocols, and application configuration

### 9.1. Readiness probes use the Pod port

In the manifest at the start of the lesson:

```yaml
readinessProbe:
  httpGet:
    path: /hello
    port: app-http
```

The probe references the Pod port name `app-http`, which resolves to `8080`. Do not use Service port `80` for this probe simply because external Pod clients call `orders:80`.

If you change the probe to `port: 80` while the Pod only listens on `8080`, the Pod can remain marked unready. When that happens, check the probe and the application's listening socket before concluding that discovery cannot find the Pod.

If a separate management server is used, a probe on the management port might succeed while the business API path is broken. The probe path you choose should reflect the traffic-serving capability you want to evaluate.

### 9.2. TCP, HTTP, and TLS are separate layers

`protocol: TCP` on a Service represents the transport protocol. It does not turn HTTP into HTTPS or generate certificate configuration for Spring Boot.

Similarly, naming a port `https` does not cause the application to start listening for TLS. Discovery may use port names or metadata to decide the scheme, but the call path still requires an actual TLS server at the connection destination.

Example of a false inference to avoid:

```text
Service port 443 -> targetPort 8080
=> the backend must already have HTTPS
```

Port mapping alone proves no such thing. Determine where TLS terminates: the application, a proxy, or another component. In the opening example, the backend uses HTTP and ports are named for HTTP.

### 9.3. ConfigMap does not replace port synchronization

If `SERVER_PORT` comes from a ConfigMap, inspect the effective value inside each Pod after deployment. Updating a configuration value does not automatically update `targetPort`, named container ports, or readiness probes.

Nor should you assume a Configuration Watcher refresh event will safely rebind a running web server to a new port. Listener changes must be handled according to the application's capabilities and deployment process, usually requiring Pod recreation with consistent configuration.

You do not need to read Secrets or expand RBAC permissions simply to fix a mismatched Service port mapping. A TLS Secret, if present, supplies credentials/certificates; it does not replace deciding the correct port and scheme.

## 10. Verification workflow in the lab cluster

The following steps are a hands-on guide, not already-executed output. Assume the `learning` namespace contains the example Deployment/Service and a utility Pod named `netcheck` with `curl`.

### 10.1. Inspecting the Service and Pods

```shell
kubectl get service orders --namespace learning --output yaml
kubectl get pods --namespace learning --selector app=orders --output wide
kubectl get deployment orders --namespace learning --output yaml
```

Cross-check in order:

1. Does the Service selector match the Pod labels?
2. What is the Service `port`?
3. Is `targetPort` a number or a name?
4. If it is a name, does the Pod declare that exact name?
5. Do the effective application configuration and startup logs show the listener on the right port?

A manifest expresses configuration intent. If environment variables or other startup arguments override it, inspect the running process and application startup output.

### 10.2. Inspecting EndpointSlice

```shell
kubectl get endpointslices --namespace learning --selector kubernetes.io/service-name=orders --output yaml
```

With the opening configuration, part of the expected output looks like:

```yaml
ports:
  - name: http
    port: 8080
    protocol: TCP
endpoints:
  - addresses:
      - 10.244.1.10
    conditions:
      ready: true
```

This is an illustrative excerpt, not a complete EndpointSlice manifest to apply. The number `8080` is the backend port; the name `http` corresponds to the mapped Service port. `app-http` was already consumed when resolving the named `targetPort`.

If transitioning to a version running on `8081`, inspect all slices rather than only the first line. For discovery implementations still using Endpoints, also verify the exact resource the implementation watches and the corresponding ServiceAccount's `get/list/watch` permissions.

### 10.3. Comparing the Service path and the Pod path

Call the Service from the utility Pod:

```shell
kubectl exec --namespace learning netcheck -- curl -fsS --connect-timeout 2 http://orders:80/hello
```

Replace the illustrative IP with an actual Pod IP and test directly:

```shell
kubectl exec --namespace learning netcheck -- curl -fsS --connect-timeout 2 http://10.244.1.10:8080/hello
```

If direct Pod calls work while the Service call fails, focus on the selector, endpoints, Service port, and Service networking path. If both fail, check the application listener, readiness, routing, and policies before blaming the Service for everything.

`curl -f` reports an error on HTTP error status codes; therefore, inspect both the error message and the HTTP status code when diagnosing. Timeouts, connection refused, TLS errors, and HTTP 404 point to different hops rather than a single fixed root cause.

### 10.4. Using port-forward with the right expectations

From a machine with cluster access:

```shell
kubectl port-forward --namespace learning service/orders 18080:80
```

In another terminal:

```shell
curl http://localhost:18080/hello
```

`18080` is a local port chosen by the operator; `80` is the Service port specified so the tool can locate the corresponding backend port. It does not mean the Pod starts listening on `18080` as well.

Port-forwarding to a Service picks one Pod and forwards traffic over the tool's channel. Success via port-forward does not fully verify the DNS/ClusterIP path between Pods. To test that path, send requests from a utility Pod as in the previous step.

## 11. Controlled fault experiments

Run the following variations only against the lab configuration. Record the baseline so you can restore it after each test; change one factor at a time.

| Variation | Hypothesis to Test | What to Observe |
| --- | --- | --- |
| Change `targetPort` to numeric `8081` while backend stays `8080` | Service points to a port with no listener | Endpoint port and request error |
| Keep numeric `targetPort: 8080`, change only `containerPort` to `9090` | Nothing automatically changes the target to `9090` | Actual socket, requests, and inconsistent manifest |
| Change `targetPort` to a name absent from the Pod | Desired target cannot be resolved | EndpointSlice, events, and selected backend state |
| Omit `targetPort` when Service port is `80` | Target defaults to `80` within the example's scope | Endpoint port, direct Pod call, and Service call |
| Rename Service port from `http` while keeping old port-selection config | Must verify client port-selection rules | `ServiceInstance`, supplier, and resulting URI |
| Point readiness probe to port `80` | Probe fails to check the `8080` listener | Pod condition and eligible endpoints |

Do not treat a single log line containing an IP as complete proof. For each variation, record this set of details:

```text
Service:      port name / port / targetPort
Pod:          port name / containerPort / actual listener port
Endpoint:     address / port / ready condition
Spring:       host / port / uri / secure
Request:      call origin / actual target / result
```

If `ServiceInstance` is correct yet the request fails, check the URI-building layer and whether LoadBalancer actually uses that instance. If `DiscoveryClient` returns an empty list due to missing API permissions, that is a metadata access issue; it differs from failing to connect to the backend's HTTP socket.

## 12. Quick diagnostic table

| Symptom | Check First | Fix Matching Confirmed Root Cause |
| --- | --- | --- |
| Service exists, requests are refused | Backend listener and `targetPort` | Align application port with endpoint port |
| Pods exist, no eligible backends | Selector, `targetPort` name, and readiness | Fix the selection/resolution condition rather than guessing numbers |
| Direct Pod call works, Service call fails | Service port, endpoints, policies, and Service path | Inspect the corresponding forwarding path |
| Discovery sees Pod IP with unexpected port | Endpoint source and discovery port selection | Use clear port names and choose the right primary port |
| API accidentally hits management server | Selected host/port and request URI | Select the business port and separate management concerns |
| TLS handshake fails after renaming a port | Scheme, TLS listener, and TLS termination point | Match the actual protocol with the URI, not just the port name |
| Port-forward works while Pod calls fail | DNS, ClusterIP, routing, and policies | Measure the Pod-to-Service path directly |
| Changing `containerPort` changes nothing | Effective `server.port` and numeric `targetPort` | Update both declarative intent and required listener config |

When preparing a Service for a Spring application, decide upfront whether callers target the Service or select Pods directly. Then give ports meaningful names, keep target ports aligned with listeners, verify probes, inspect resolved endpoints, and cross-check the host/port pair that Spring actually uses. These steps clarify the exact responsibilities of Kubernetes and the application along the same request path.
