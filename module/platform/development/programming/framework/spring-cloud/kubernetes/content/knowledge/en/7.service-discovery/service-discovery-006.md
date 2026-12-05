# Selecting Only Ready Endpoints and the Impact of Readiness

> Chapter: Service Discovery  
> Module: SPRING_CLOUD_KUBERNETES

An application may already be running, have an IP address assigned, and match a Service selector, yet still not be eligible to receive requests. For a Spring system running on Kubernetes, discovering an address is only the first step; the caller also needs a suitable candidate list for routing business traffic.

This lesson focuses on the relationship between Pod readiness, Kubernetes endpoint data, and the `ServiceInstance` objects provided by Spring Cloud Kubernetes. The examples use an `orders` service calling `catalog`; both reside in the `readiness-lab` namespace. The content falls within integrating Spring with Kubernetes via DiscoveryClient, monitoring Pod health, configuring RBAC permissions, and choosing only the load-balancing approach actually needed.

## 1. Objectives and lab prerequisites

After this lesson, you will be able to:

- Explain why `Running`, an open TCP port, and `Ready` are distinct signals.
- Trace a readiness transition from the application to EndpointSlice and DiscoveryClient.
- Keep unready addresses out of the list used for business traffic.
- Identify the effects of `publishNotReadyAddresses`, caching, and existing connections.
- Design behavior when no ready endpoints remain.

The Java examples assume Java 17 or later, a compatible Spring Boot/Spring Cloud set managed by your project's BOM, Spring Boot Actuator, and a Kubernetes cluster with the `discovery.k8s.io/v1` EndpointSlice API. Do not mix Fabric8 and Kubernetes Java Client starters in the same example. Property names should be verified against the documentation for the exact version your application uses.

The code snippets and commands below are reference material for learners to deploy in a test environment. They are not live output from a cluster run recorded in this lesson.

## 2. Readiness is the condition for accepting traffic

### 2.1. Three distinct questions

| Signal | Question answered | What cannot yet be concluded |
| --- | --- | --- |
| Pod has phase `Running` | Has the Pod been scheduled to a node and does it have a running or restarting container? | Does not prove the application can process requests |
| Liveness probe succeeds | Is the container still alive according to the defined check? | Does not prove it should accept business traffic |
| Readiness probe succeeds | Has the container passed the readiness check? | Does not guarantee every network path from callers is open |
| Pod condition `Ready=True` | Does the entire Pod meet readiness criteria? | Does not guarantee every copy of discovery data has updated |

A Pod can be `Running` while still loading data. A Pod can also be healthy overall yet need to temporarily step out of the traffic-receiving pool.

If `readinessGates` are declared, container readiness alone is not enough: the conditions referenced by the gates must also pass. Therefore, when investigating why a Pod is not ready, inspect `status.conditions` instead of looking only at phase or a single HTTP endpoint. See [Pod lifecycle and readiness](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

### 2.2. Distinguishing the three probe types

| Probe | Role | When failures reach the threshold |
| --- | --- | --- |
| `startupProbe` | Gives the application time to finish starting up | Container may be restarted according to the restart policy |
| `livenessProbe` | Detects states requiring recovery via restart | Container may be restarted |
| `readinessProbe` | Temporarily admits or removes a container from the ready pool | Container keeps running; readiness status changes |

When a startup probe is present, kubelet waits for it to succeed before running liveness and readiness probes. A failing readiness probe by itself does not trigger a container restart. Refer to [configuring Kubernetes probe types](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

In the `catalog` example, a per-Pod cache being rebuilt could be a valid reason to pause incoming traffic. If all three Pods depend on a shared service that is failing, pulling all three out of the pool must be weighed alongside fallback responses, load shedding, and the behavior `orders` expects.

## 3. How does readiness reach the endpoint list?

`Service` declares a selector and serving ports. For a typical Service with a selector, the controller manages the backend list in EndpointSlices. The selector decides which Pods belong to the target set; readiness helps decide whether an endpoint should receive traffic.

You can visualize the signal path as follows:

```mermaid
flowchart TD
    A["catalog application publishes status"] --> B["Kubelet runs readiness probe"]
    B --> C["Pod Ready condition changes"]
    C --> D["Controller updates EndpointSlice"]
    D --> E["Service infrastructure updates backends"]
    D --> F["Spring Cloud Kubernetes updates discovery data"]
    F --> G["DiscoveryClient returns candidate list"]
    G --> H["Spring Cloud LoadBalancer selects instance"]
```

Each arrow is a data propagation or processing step, not an atomic transaction. When investigating an incident, record the timestamp of each step.

### 3.1. Endpoints and EndpointSlices

| Data | Normal serving addresses | Unready addresses |
| --- | --- | --- |
| Legacy `Endpoints` API | `subsets[].addresses` | `subsets[].notReadyAddresses` |
| `EndpointSlice` API | `endpoints[].conditions.ready` describes readiness | Endpoint may still exist with `ready: false` |

Therefore, seeing an IP in an EndpointSlice does not mean that IP is currently a candidate for traffic. You must also read the endpoint's conditions. The Endpoints API has been marked deprecated since Kubernetes 1.33; new deployments should evaluate EndpointSlice support in the library being used. See [Service and endpoint APIs](https://kubernetes.io/docs/concepts/services-networking/service/) and [Endpoints structure](https://kubernetes.io/docs/reference/kubernetes-api/core/endpoints-v1/).

### 3.2. Reading EndpointSlice conditions

Illustrative data example, not a manifest to apply manually to controller-managed resources:

```yaml
endpoints:
  - addresses: ["10.42.1.10"]
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      name: catalog-a
  - addresses: ["10.42.2.11"]
    conditions:
      ready: false
      serving: false
      terminating: false
    targetRef:
      kind: Pod
      name: catalog-b
```

`ready` indicates ability to receive traffic according to the endpoint manager. `serving` reflects serving capability, while `terminating` indicates the endpoint is ending its lifecycle. For a normal Service, a terminating Pod may still have `serving: true` while `ready: false`.

Do not equate a missing field with `false`: the API contract specifies that omitted `ready` and `serving` values are interpreted as true, while an omitted `terminating` value is interpreted as false. If writing a custom EndpointSlice reader, obey this contract and aggregate all slices for the same Service. See the [EndpointSlice API](https://kubernetes.io/docs/reference/kubernetes-api/discovery/endpoint-slice-v1/).

## 4. Spring Cloud Kubernetes policy

### 4.1. Excluding unready addresses

The core configuration of this lesson is:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - readiness-lab
        include-not-ready-addresses: false
        use-endpoint-slices: true
        primary-port-name: http
```

`include-not-ready-addresses` defaults to `false` according to Spring Cloud Kubernetes documentation. Setting it explicitly makes the caller's policy clear to readers. `use-endpoint-slices: true` selects EndpointSlices as the data source when supported by the library version and cluster; it does not replace a readiness probe.

Do not set `include-not-ready-addresses: true` just to make the list contain more addresses. That option is useful for observation tools that need to see unready instances, but an observation list should not be used as-is for business requests. Refer to [Spring Cloud Kubernetes DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The first thing to determine when troubleshooting is where discovery runs. This lesson's example runs Fabric8 DiscoveryClient directly inside `orders`. In architectures using DiscoveryServer and an HTTP DiscoveryClient, inspect both configuration and data on the server side supplying discovery results.

### 4.2. There is no HTTP check per getInstances call

The call:

```java
List<ServiceInstance> instances = discoveryClient.getInstances("catalog");
```

reads the list provided by the discovery mechanism. Do not interpret this call as meaning the caller just sent an HTTP readiness probe to every address. An instance appearing in the list can still fail on connection or during business processing.

This is why connection timeouts, response read timeouts, and an error-handling policy are all needed together. When considering retries, evaluate operation safety: retrying an order-creation request can cause duplicate side effects without idempotency.

## 5. Two traffic paths to distinguish

### 5.1. Calling through a Service

Example `orders` calling:

```text
http://catalog.readiness-lab.svc.cluster.local:8080/whoami
```

This is the DNS name of a ClusterIP Service in the example. Service networking infrastructure picks the backend for the connection. Successful DNS resolution does not prove ready backends remain; the Service IP can still exist when no eligible Pods remain. For a headless Service, DNS records represent backend addresses, so readiness and DNS caching must also be considered. See [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

### 5.2. Calling endpoints directly from DiscoveryClient

When Spring Cloud LoadBalancer fetches `ServiceInstance` objects from DiscoveryClient, the caller can connect directly to a Pod IP and port. Endpoint selection happens inside the application. A stale list at the caller can continue holding an address that just turned unready.

Spring Cloud Kubernetes' dedicated LoadBalancer starter has two modes: `POD` and `SERVICE`. `POD` mode uses discovery to select endpoints; `SERVICE` mode uses the Service address. If using that starter, know which mode is active before blaming an endpoint-filtering layer. See [Spring Cloud Kubernetes LoadBalancer](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

In the lab below, the caller uses the standard `spring-cloud-starter-loadbalancer` alongside Fabric8 DiscoveryClient. No dedicated LoadBalancer starter mode property is needed for that configuration.

## 6. The publishNotReadyAddresses case

The business Service in this lesson uses:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: readiness-lab
spec:
  publishNotReadyAddresses: false
  selector:
    app: catalog
  ports:
    - name: http
      port: 8080
      targetPort: http
```

`publishNotReadyAddresses` defaults to false. When set to true, Kubernetes can publish endpoints regardless of unready state; the Service's EndpointSlices have `ready` set to true even when the Pod is not Ready. An application looking only at `ready` can no longer infer normal Pod readiness.

A typical use case is peer discovery during bootstrap in distributed systems. When needed, separate the Service for peer discovery from the Service for business traffic, and verify callers use the right name. See [EndpointSlice readiness conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

These two properties live at different layers:

| Property | Configured on | Effect on filtering |
| --- | --- | --- |
| `spec.publishNotReadyAddresses` | Kubernetes Service | Affects published endpoint data |
| `spring.cloud.kubernetes.discovery.include-not-ready-addresses` | Spring application | Affects whether unready addresses enter discovery results |

Setting the Spring property to false does not restore readiness semantics overridden by the Service's publication policy. During an investigation, check both.

## 7. Building the catalog backend for the experiment

### 7.1. Application components

`catalog` requires `spring-boot-starter-web` and `spring-boot-starter-actuator`. Place the classes below under the root package of a `@SpringBootApplication`. Enable the `readiness-lab` profile when running the example.

The following HealthIndicator provides an in-memory traffic admission switch per Pod:

```java
package example.catalog;

import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component("trafficAdmission")
@Profile("readiness-lab")
public class TrafficAdmissionHealthIndicator implements HealthIndicator {

    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public void setAccepting(boolean value) {
        accepting.set(value);
    }

    @Override
    public Health health() {
        return accepting.get()
                ? Health.up().build()
                : Health.outOfService().build();
    }
}
```

Experiment controller:

```java
package example.catalog;

import java.util.Map;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("readiness-lab")
public class CatalogLabController {

    private final TrafficAdmissionHealthIndicator admission;

    public CatalogLabController(TrafficAdmissionHealthIndicator admission) {
        this.admission = admission;
    }

    @GetMapping("/whoami")
    public Map<String, String> whoami() {
        return Map.of("pod",
                System.getenv().getOrDefault("HOSTNAME", "local"));
    }

    @PostMapping("/internal/lab/readiness")
    public Map<String, Boolean> readiness(
            @RequestParam("accepting") boolean accepting) {
        admission.setAccepting(accepting);
        return Map.of("accepting", accepting);
    }
}
```

This switch only controls the health indicator. It does not shut down the HTTP server or reject `/whoami`. That behavior makes it possible to observe the difference between a Pod that is still directly reachable and a Pod that is no longer selected through discovery.

The control endpoint belongs to the test profile; do not expose it in production management paths. If the application uses Spring Security, configure appropriate access permissions for the probes and for the lab control path.

### 7.2. Health group configuration

Illustrative settings for `catalog`'s `readiness-lab` profile:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        readiness:
          include: readinessState,trafficAdmission

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

server.shutdown: graceful
```

To keep configuration tidy, you can also nest `shutdown: graceful` under the same `server` mapping instead of using a dotted key; do not declare the same property twice.

The probe paths on the main port are `/livez` and `/readyz`. The readiness group combines Spring Boot's readiness state with `trafficAdmission`; liveness does not depend on this switch. Spring Boot does not automatically include every health indicator in the readiness group. See [Spring Boot health groups and Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

If management runs on a separate port, checking only the management port can miss failures on the business serving port. Exposing probes on the main port tests closer to the application's actual request-handling path.

### 7.3. Illustrative Deployment

Replace `CATALOG_IMAGE` with an actual image containing the application above. The `readiness-lab` namespace must already exist.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: readiness-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: catalog
          image: CATALOG_IMAGE
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: readiness-lab
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
```

The values above are chosen for observation: readiness requires two consecutive failures, while startup has a nominal budget of roughly `60 × 2 = 120` seconds. Do not treat that as an exact timing guarantee across all nodes. Actual timing also depends on probe scheduling, timeouts, and system load.

Setting `maxUnavailable: 0` expresses the goal of keeping available Pods during a rolling update; it does not by itself guarantee every request succeeds when the network or application has errors.

## 8. Caller orders: observing discovery and calling the service

### 8.1. Dependencies and API read permissions

`orders` needs the web starter, `spring-cloud-starter-kubernetes-fabric8`, and `spring-cloud-starter-loadbalancer`, using compatible BOM versions. Discovery configuration uses the YAML snippet in section 4.1.

Here are the single-namespace read permissions for the Fabric8 example using EndpointSlices:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-discovery
  namespace: readiness-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-reader
  namespace: readiness-lab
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
  namespace: readiness-lab
subjects:
  - kind: ServiceAccount
    name: orders-discovery
    namespace: readiness-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-reader
```

The `orders` Deployment must specify `spec.template.spec.serviceAccountName: orders-discovery` and run in the namespace above. The `pods` permission supports Pod queries made by the discovery implementation; check the exact requirements of your client and enabled metadata options. This example does not grant read access to Secrets or ConfigMaps because they are unnecessary for the readiness goal.

If falling back to the legacy Endpoints API, adjust permissions for `endpoints` in the core empty API group. Do not resolve a 403 error by opening cluster-wide permissions when the task only needs one namespace.

### 8.2. Configuring an HTTP client with timeouts

```java
package example.orders;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration
public class CatalogClientConfiguration {

    @Bean
    @LoadBalanced
    RestTemplate catalogRestTemplate() {
        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1500);
        factory.setReadTimeout(2500);
        return new RestTemplate(factory);
    }
}
```

These two timeouts bound the connect and read phases individually; they do not replace an overall time budget if retries are added later.

### 8.3. Observation endpoint and simulated business endpoint

```java
package example.orders;

import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.server.ResponseStatusException;

@RestController
@Profile("readiness-lab")
public class OrdersLabController {

    private final DiscoveryClient discoveryClient;
    private final RestTemplate catalogRestTemplate;

    public OrdersLabController(DiscoveryClient discoveryClient,
                               RestTemplate catalogRestTemplate) {
        this.discoveryClient = discoveryClient;
        this.catalogRestTemplate = catalogRestTemplate;
    }

    @GetMapping("/internal/lab/instances")
    public List<InstanceView> instances() {
        return discoveryClient.getInstances("catalog").stream()
                .map(instance -> new InstanceView(
                        instance.getInstanceId(),
                        instance.getHost(),
                        instance.getPort()))
                .toList();
    }

    @GetMapping("/call")
    public String callCatalog() {
        try {
            return catalogRestTemplate.getForObject(
                    "http://catalog/whoami", String.class);
        } catch (RestClientException | IllegalStateException exception) {
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Catalog is currently unable to serve requests",
                    exception);
        }
    }

    public record InstanceView(String id, String host, int port) {
    }
}
```

Enable `readiness-lab` for `orders`. The HTTP port in the example is 8080. Both applications must run inside the cluster with network reachability to `catalog` Pod IPs.

`/internal/lab/instances` shows the data DiscoveryClient is currently supplying. `/call` goes through LoadBalancer. Seeing the observation endpoint change while calls still hit the old Pod is a sign to inspect the supplier chain, caching, or connections along the actual call path.

You can disable Spring Cloud LoadBalancer's own cache layer in the lab for easier observation:

```yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: false
```

Merge this snippet into the existing `spring` mapping. Disabling the LoadBalancer cache does not remove other state-holding layers, such as informers or the discovery cache. In real deployments, cache choices must balance acceptable staleness against data-source query frequency. See [Spring Cloud LoadBalancer caching](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

## 9. Experiment: toggling readiness on a single Pod

The commands below use PowerShell. Run each observation window in parallel; the `catalog` image does not need to include a shell or `curl`.

### 9.1. Capture initial state

```powershell
kubectl get pods -n readiness-lab -l app=catalog -o wide
kubectl get service catalog -n readiness-lab -o yaml
kubectl get endpointslices -n readiness-lab -l kubernetes.io/service-name=catalog -o yaml
```

Wait until all three Pods have expected readiness. Record the Pod names and IPs; do not rely on the illustrative addresses in this lesson.

Watch Pod changes:

```powershell
kubectl get pods -n readiness-lab -l app=catalog -w
```

In another window, watch EndpointSlices:

```powershell
kubectl get endpointslices -n readiness-lab -l kubernetes.io/service-name=catalog -w -o yaml
```

Each Service may have multiple EndpointSlices. Always fetch all resources matching the Service label when cross-checking.

### 9.2. Open the caller observation path

With the `orders` Deployment running, open a port-forward in a separate window:

```powershell
kubectl port-forward -n readiness-lab deployment/orders 18081:8080
```

Request-sending window:

```powershell
curl.exe -s http://127.0.0.1:18081/internal/lab/instances
1..12 | ForEach-Object {
    curl.exe -s -H "Connection: close" http://127.0.0.1:18081/call
    Start-Sleep -Milliseconds 300
}
```

The `Connection: close` header here applies to the connection from the test machine to `orders`; it makes no guarantee about connections from `orders` to `catalog`. Count by Pod identity in the responses rather than expecting each batch of 12 requests to have an exact equal distribution.

### 9.3. Pick one Pod and fail its readiness

In a separate window:

```powershell
$catalogPod = kubectl get pods -n readiness-lab -l app=catalog -o jsonpath='{.items[0].metadata.name}'
kubectl port-forward -n readiness-lab "pod/$catalogPod" 18080:8080
```

Keep the port-forward open. In the request-sending window:

```powershell
curl.exe -i -X POST "http://127.0.0.1:18080/internal/lab/readiness?accepting=false"
curl.exe -i http://127.0.0.1:18080/readyz
curl.exe -i http://127.0.0.1:18080/livez
curl.exe -i http://127.0.0.1:18080/whoami
```

Expected behavior of the sample application:

- `/readyz` reports not ready, typically HTTP 503 under the default health status mapping.
- `/livez` still succeeds if there is no other liveness issue.
- `/whoami` over port-forward still responds because the controller does not block direct requests.
- After the probe failure threshold and propagation delay, the Pod transitions to Not Ready; restart count does not increase solely because of the readiness toggle.

Continue calling `orders`'s observation endpoint and `/call`. Once data has converged, the selected Pod's IP is no longer in the instance set used for this call path, while the other two Pods keep serving.

Do not use the fact that `/whoami` over port-forward still returns 200 to conclude readiness is broken. Port-forwarding to a specific Pod bypasses Service and DiscoveryClient backend selection.

### 9.4. Return the Pod to serving traffic

```powershell
curl.exe -i -X POST "http://127.0.0.1:18080/internal/lab/readiness?accepting=true"
curl.exe -i http://127.0.0.1:18080/readyz
```

Watch the Pod, EndpointSlice, and the list at `orders`. The Pod must pass the probe's success threshold before the change propagates to the remaining components.

### 9.5. Recording results table

| Milestone | Application readiness | Pod Ready | EndpointSlice | DiscoveryClient after convergence | Expectation for new requests |
| --- | --- | --- | --- | --- | --- |
| Initial | Passing | True | Three ready endpoints | Three addresses | Any Pod may be chosen |
| Right after enabling reject switch | Failing | May not have changed yet | May not have changed yet | May still hold old address | Window remains where that Pod can be hit |
| Change converged | Failing | False | Corresponding endpoint not ready | Two addresses remain | Selection among remaining two Pods |
| After recovery and convergence | Passing | True | Endpoint ready again | Three addresses | Recovered Pod can be chosen |

This is an expected-behavior table for the lab configuration, not measured telemetry. If actual results differ, inspect each layer before changing properties.

## 10. Convergence latency and draining from the traffic pool

An estimation for analysis:

```text
Observed time to remove an address
≈ probe detection time
+ Pod and EndpointSlice update time
+ propagation time to discovery or network infrastructure
+ latency from caching layers on the call path
```

This is a model for locating delays, not an SLA formula. For instance, if a readiness probe runs every three seconds and requires two failures, you cannot assume the endpoint is removed the instant the health indicator changes state.

Readiness also does not cancel requests already being processed, automatically close WebSockets, or terminate every keep-alive connection to the Pod. Therefore, when preparing to stop an application, allow time to step out of the traffic pool and finish in-flight requests.

For terminating endpoints, `serving` and `terminating` allow supporting components to perform draining. Some Service dataplanes handle terminating endpoints with specific rules, such as continuing to use a still-serving endpoint when no other choice exists. Do not extrapolate kube-proxy's behavior as the default behavior of every Spring client. See [EndpointSlice conditions and terminating endpoints](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

In the example, the application has a 20-second shutdown budget and the Pod has a 30-second grace period. If a `preStop` hook is added, hook execution also consumes the Pod termination budget; recalculate the total budget instead of adding an arbitrary sleep duration.

## 11. When all endpoints are unready

This scenario needs explicit caller behavior:

1. A call path with no candidates must fail within a bounded time.
2. The caller returns a response understood by upstream clients; the sample maps `catalog` call errors to HTTP 503.
3. Signals to monitor include visible instance count, instance selection errors, timeouts, and probe status.
4. If retries are enabled, retry count and time budget must be finite; mutating operations require duplicate-prevention mechanisms.

A Service with no ready backends does not automatically produce an HTTP 503 across every network path. Errors may surface as connection refused, timeouts, or ingress/proxy responses. In the lab, HTTP 503 on `/call` is an explicit decision by the `orders` controller.

To test the all-Pods-unready case, repeat the port-forward control action on each Pod in the lab environment. Keep a direct recovery path open and reset the switches after the experiment.

Do not turn on `include-not-ready-addresses` to mask an outage with zero candidates. Determine why the application is unready and whether the readiness condition accurately expresses desired serving capacity.

## 12. Layer-by-layer diagnostics

| Symptom | Layer to check | Next cross-check |
| --- | --- | --- |
| Pod Running but absent from discovery | Pod readiness | Read probes, events, and readiness gates |
| Pod Ready but discovery has no addresses | Scope and access permissions | Check namespace, selector, port, and RBAC |
| EndpointSlice updated but DiscoveryClient holds old IP | Resource-watching mechanism | Check watch, informer, cache, and API errors |
| DiscoveryClient removed IP but calls still hit it | Actual call path | Check supplier, cache, connections, or mesh |
| Readiness fails yet endpoint stays ready | Publication policy | Check `publishNotReadyAddresses` and slice manager |
| HTTP probe reports 401/403 or timeout | Probe path | Check security, path, port, and timeouts |
| No candidates remain and caller hangs | Failure policy | Check timeouts, retries, and total budget |

Some cross-check commands (replace `POD_NAME` with the actual name):

```powershell
kubectl describe pod POD_NAME -n readiness-lab
kubectl get pod POD_NAME -n readiness-lab -o yaml
kubectl logs POD_NAME -n readiness-lab
kubectl get service catalog -n readiness-lab -o yaml
kubectl get endpointslices -n readiness-lab -l kubernetes.io/service-name=catalog -o yaml
kubectl auth can-i list services --as=system:serviceaccount:readiness-lab:orders-discovery -n readiness-lab
kubectl auth can-i watch endpointslices.discovery.k8s.io --as=system:serviceaccount:readiness-lab:orders-discovery -n readiness-lab
```

The `auth can-i --as` commands require the running account to have matching impersonation permissions. If rejected at the impersonation step itself, that result does not prove the `orders` ServiceAccount lacks resource read permissions.

Kubernetes API permission errors and having no ready endpoints are two different causes. Depending on deployment, discovery errors may prevent startup or stall updates; never treat them all as equivalent to a valid empty list.

## 13. Decisions to document before deployment

Before introducing endpoint selection into a system, the development team should answer:

- Does traffic go through the Service or does the caller connect directly to Pods?
- Is the discovery source Endpoints or EndpointSlices, in which namespace, and watched by which component?
- Which local conditions must readiness reflect so the application safely accepts requests?
- If a shared dependency fails, should the application withdraw from the pool or keep serving partial functionality?
- How long does it take for a readiness change to reach the live call path?
- How does the caller behave when no candidates remain?
- How are in-flight requests completed when a Pod terminates?

There is no need to add DiscoveryClient solely for internal DNS if calling through a Service already meets requirements. When application-side instance selection or metadata is required, Spring Cloud Kubernetes can supply that data; in exchange, the system must manage API read permissions, list freshness, and failure behavior.

ConfigMaps, Secrets, and Configuration Watcher can participate in configuring applications, but they do not replace readiness probes or endpoint filtering. If a configuration change requires a Pod to rebuild state, the application should actively reflect the unservable period through an appropriate readiness condition.

## 14. Knowledge check

1. Why can a Pod that is Running and returning 200 via port-forward still be absent from discovery results?
2. If `include-not-ready-addresses: false` is set while the Service sets `publishNotReadyAddresses: true`, does Spring's filtering layer guarantee excluding unready Pods?
3. When EndpointSlice has updated yet the caller still hits an old IP, which components would you inspect?
4. Why is changing readiness alone insufficient to complete a graceful shutdown workflow?
5. When all three Pods are unready, where is the HTTP 503 error in the example generated?

Answer guide: port-forward goes directly to the Pod; the Service's publication policy can override normal endpoint readiness semantics; discovery and the call path may hold separate copies of the data; existing connections and requests must be drained; HTTP 503 at `/call` is mapped by the `orders` controller from backend call failures.

Once these boundaries are clear, you can use readiness to govern the traffic-receiving endpoint set while accurately assessing the remaining failure windows in a distributed system.
