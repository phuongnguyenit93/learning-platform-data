# Load Balancing via Pod Addresses and via Kubernetes Service

> Chapter: Load Balancing — Module: SPRING_CLOUD_KUBERNETES.

The `order-service` application needs to call `inventory`, which has three serving Pods. There are two common ways to select a target: the client picks a specific endpoint address and calls it directly, or the client calls the Kubernetes Service address and lets the cluster's networking mechanism forward the connection to a backend.

Spring Cloud Kubernetes supports two corresponding modes: `POD` and `SERVICE`. This decision affects where backend selection happens, which port is used, which routing policies take effect, and how errors are observed when Pods change.

This lesson uses a standard `ClusterIP` Service with a selector targeting Pods in the `shop` namespace. Headless Services, ExternalName Services, gateways, and service meshes can alter the path; evaluate those cases separately when deploying them.

## 1. Looking at the right place where selection happens

### POD mode: the client selects an endpoint

```mermaid
flowchart LR
    D["Discovery source"] -->|"Endpoint list"| L["Spring Cloud LoadBalancer in order-service"]
    L -->|"Selects an endpoint"| P1["inventory Pod A:8080"]
    L -.-> P2["inventory Pod B:8080"]
    L -.-> P3["inventory Pod C:8080"]
```

The candidate list can contain the addresses of Pods standing behind the Service. Application-side LoadBalancer selects a `ServiceInstance`; the HTTP client uses its corresponding host and port.

“Calling directly” in this lesson means the target chosen by the client is an endpoint address rather than the ClusterIP virtual address. Traffic still traverses cluster networking and may be subject to NetworkPolicy, routing, or deployed mesh components.

The Service still serves to describe the backend group, ports, and discovery metadata. POD mode does not mean the application scans every Pod in the namespace on its own to load balance.

### SERVICE mode: the client selects a Service

```mermaid
flowchart LR
    L["Spring Cloud LoadBalancer in order-service"] -->|"DNS name and Service port"| S["inventory.shop.svc.cluster.local:80"]
    S -->|"Kubernetes networking mechanism"| P1["inventory Pod A:8080"]
    S -.-> P2["inventory Pod B:8080"]
    S -.-> P3["inventory Pod C:8080"]
```

Here, the target selected on the Spring side is a Kubernetes Service. With a standard ClusterIP Service, DNS resolves to the Service address; the networking layer forwards the connection to an eligible backend.

The diagram illustrates logical roles. A Kubernetes Service is not necessarily a separate proxy process that every packet passes through. How it is implemented depends on the cluster's dataplane, as described in [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/).

## 2. Three concepts with similar names

| Concept | Meaning |
| --- | --- |
| Spring Cloud LoadBalancer | Application-side component that selects one instance from a candidate set |
| Kubernetes Service | Network abstraction representing a group of endpoints per Service configuration |
| Kubernetes Service `type: LoadBalancer` | Service type integrated with provisioning a load balancer via cluster infrastructure |

You do not need to change a Service to `type: LoadBalancer` to use Spring Cloud Kubernetes SERVICE mode. An internal ClusterIP Service is sufficient for the examples in this lesson.

In addition, choosing Pod addresses versus a Service is a decision about **the target of business requests**. Whether discovery reads the Kubernetes API directly or through Discovery Server is a decision about **the discovery data source**. Define both clearly during design rather than treating them as the same option.

## 3. Example where the Service port differs from the backend port

Suppose three `inventory` Pods have label `app: inventory`, and the application inside the container listens on port 8080. The Service exposes port 80:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: inventory
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

The manifest creates the Service; it does not automatically create a Deployment or Pods. Backends must be deployed and meet the appropriate readiness conditions.

Illustrative network data example:

| Object | Address | Port |
| --- | --- | --- |
| Service `inventory` | Cluster-assigned ClusterIP, e.g., `10.96.20.30` | 80 |
| Pod A | `10.244.1.10` | 8080 |
| Pod B | `10.244.2.11` | 8080 |
| Pod C | `10.244.3.12` | 8080 |

The IPs are for explanation only, not values to copy into configuration.

According to [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/), `port` is the port exposed by the Service, while `targetPort` specifies the backend port. On the example's endpoint path, the client calls endpoint port 8080. On the Service path, the client calls Service port 80 and then the Service mechanism forwards to backend port 8080.

```text
POD:
    http://10.244.2.11:8080/internal/whoami

SERVICE:
    http://inventory.shop.svc.cluster.local:80/internal/whoami
        → selected backend, e.g., 10.244.2.11:8080
```

Both addresses can reach the same Pod, but through two different selection paths. Calling `PodIP:80` is not automatically rewritten to 8080 just because the Service has `port: 80`. Conversely, using `ServiceIP:8080` will not match the port contract of the Service above.

Declaring `containerPort: 8080` also does not make the application listen on that port automatically. Application process configuration and Service configuration must match.

## 4. Configuring the two modes in Spring Cloud Kubernetes

The [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html) documentation defines two modes, `POD` and `SERVICE`, with `POD` as the default. In this lesson, always state the mode explicitly so the outcome does not depend on the reader remembering defaults.

The Spring Boot project needs dependencies managed with a compatible Spring Cloud BOM. Pick a starter matching the Kubernetes client in use, for example Fabric8:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-loadbalancer</artifactId>
</dependency>
```

If the project uses the Kubernetes Java Client, the corresponding starter is `spring-cloud-starter-kubernetes-client-loadbalancer`. Do not add both implementations simultaneously just to “have enough dependencies.”

### 4.1. POD

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - shop
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
      loadbalancer:
        mode: POD
```

In this mode, LoadBalancer uses DiscoveryClient to fetch instances for a service ID. Therefore, namespace scope, endpoint path, filters, and discovery rules affect the candidate set.

According to [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html), the primary port name can be configured to avoid picking the wrong port when a service has multiple ports. Always verify the actual `ServiceInstance.getHost()` and `getPort()`, especially when using another starter or version.

The example explicitly chooses EndpointSlice; the cluster, implementation, and RBAC must support that path. Do not just enable the property and assume all permissions are already present.

### 4.2. SERVICE

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - shop
      loadbalancer:
        mode: SERVICE
        port-name: http
        cluster-domain: cluster.local
```

With the `inventory` Service in this lesson, the candidate on the Spring side has a target of the form:

```text
inventory.shop.svc.cluster.local:80
```

`cluster-domain` must match the actual cluster. When a Service has multiple ports, set `port-name` explicitly; do not rely on port ordering in the manifest.

Two properties to distinguish:

| Property | Context to examine |
| --- | --- |
| `spring.cloud.kubernetes.discovery.primary-port-name` | Port selection when creating instances from discovery on the POD path |
| `spring.cloud.kubernetes.loadbalancer.port-name` | Service port selection on the SERVICE path |

The example uses only the `shop` namespace. If scope is broadened and multiple Services share the same name across namespaces, the candidate set can change. Decide explicitly whether the client is allowed to pick across multiple namespaces.

## 5. Calling by service ID through an integrated HTTP client

Add the WebFlux dependency for the WebClient example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

Place the main application in a parent package with `@SpringBootApplication` and `@EnableDiscoveryClient` according to the project's discovery configuration.

Declare a builder integrated with LoadBalancer:

```java
package example.balancing;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
public class InventoryHttpConfiguration {

    @Bean
    @LoadBalanced
    WebClient.Builder inventoryWebClientBuilder() {
        return WebClient.builder();
    }
}
```

The `order-service` controller uses that builder:

```java
package example.balancing;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@RestController
public class InventoryCallerController {

    private final WebClient inventoryClient;

    public InventoryCallerController(
            @LoadBalanced WebClient.Builder inventoryWebClientBuilder) {
        this.inventoryClient = inventoryWebClientBuilder
                .baseUrl("http://inventory")
                .build();
    }

    @GetMapping("/demo/whoami")
    public Mono<String> whoami() {
        return inventoryClient.get()
                .uri("/internal/whoami")
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

In `http://inventory`, `inventory` is the service ID handled by LoadBalancer. The client selects the target host/port according to the active mode. Do not hardcode `:8080` into the logical URL to force it to work across two different port paths.

The [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html) documentation describes integrations with WebClient, RestClient, and RestTemplate. You must use an integrated HTTP client; merely adding the dependency does not automatically turn every HTTP call into a load-balanced call.

If you use a regular WebClient with `http://inventory`, that name is treated as an HTTP request hostname. Inside the cluster, it may still work due to namespace DNS, leading learners to mistakenly think Spring is choosing the Pod. Observe the actual client and target to tell them apart.

The example keeps the request reactive without calling `.block()` inside the controller. Timeouts, retries, and error-handling policies should be added per application requirements in actual deployment.

## 6. If you only call Service DNS, do you need Spring Cloud LoadBalancer?

An application can use a regular HTTP client to call directly:

```text
http://inventory.shop.svc.cluster.local:80/internal/whoami
```

According to [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/), a regular ClusterIP Service has a DNS name representing the Service address. If the application only needs this network contract, client-side discovery or LoadBalancer libraries may not be necessary.

There are three choices to distinguish:

| Choice | What does the application use as target? | Is there Spring-side selection? |
| --- | --- | --- |
| Regular HTTP client calling Service DNS | Service DNS name and Service port configured by the app | No |
| Spring Cloud Kubernetes SERVICE mode | Service discovered by supplier and given to LoadBalancer | Yes, at the Service level |
| Spring Cloud Kubernetes POD mode | Endpoint instance provided by DiscoveryClient | Yes, at the endpoint level |

The library's SERVICE mode still requires a Service lookup mechanism based on implementation and configuration. Do not assume switching to `mode: SERVICE` automatically removes all Kubernetes API access or all RBAC requirements.

Conversely, simply calling Service DNS with a regular client does not require the application to list Services via the Kubernetes API for that operation. This is an important distinction when the goal is to reduce components and permissions to manage.

## 7. Who decides request distribution?

### POD: the application has an endpoint-level view

The application can observe the candidate set and pick one instance. If you want to use metadata to prefer a zone, version, or backend group, there must be a supplier policy or algorithm that actually reads those fields.

A label like `track: canary` does not create a canary percentage by itself. Enabling POD mode also does not automatically guarantee lower latency for every request or equal load across every Pod.

Each replica of `order-service` keeps its own selection state. Even if every replica uses round-robin, the whole system has no shared counter enforcing exact A–B–C ordering.

### SERVICE: the cluster selects the backend for the Service path

If there is only one `inventory` Service within discovery scope, the Spring side may see only one Service target even though that Service has three Pods. Pod selection sits in the networking layer behind the Service.

With TCP, connection mapping and connection reuse play a major role. Multiple HTTP/1.1 keep-alive requests or multiple HTTP/2 streams on the same connection can keep going to the same backend. Do not expect a regular Service to switch Pods on every HTTP request.

Factors such as session affinity, traffic policy, topology, and the specific dataplane also affect the Service path. Do not assume all clusters use the same algorithm or yield identical distribution.

### Two selection layers when multiple Services exist

Suppose the same service ID has candidate `inventory` Services in two allowed namespaces. SERVICE mode may have a client-side Service selection step, and then each Service has its own backend set.

This is a two-layer problem. Even distribution across two Services does not necessarily mean even distribution across total Pods if one Service has two Pods and the other has eight. Nor should it be treated as a complete zone-shifting or failover mechanism without a corresponding design.

## 8. Comparing by operational criteria

| Criterion | Via Pod addresses | Via ClusterIP Service |
| --- | --- | --- |
| Client-selected target | Specific endpoint host/port | DNS name and Service port |
| Application visibility | Can see individual backend instances | Typically sees Service target at that selection layer |
| Where Pod selection occurs | Client side over the instance list | Service networking mechanism |
| Sensitivity to Pod change data | Client must receive updated endpoint set promptly enough | Service address stays stable; backends update at cluster layer |
| Per-instance metadata policies | Can be designed on the client side | Cannot directly decide Pods behind a single Service target |
| Port in the example | Endpoint port 8080 | Service port 80 |
| Service session affinity | Does not automatically apply just because endpoints belong to Service | Can take effect when traversing the Service path |
| Network requirement | Client can reach endpoint addresses | Client can resolve and reach the Service path |
| Incident observation | By selected instance and discovery cache | By Service target, DNS, dataplane, and final backend |

The table describes where responsibilities sit within the scope of this lesson, and does not claim either mode is always faster or safer. Meshes, policies, and platform configuration can add processing layers to either one.

## 9. Readiness, backend updates, and caching

### POD mode requires updating the client's view

When a Pod is replaced, the old address can remain in one of the application's data layers for a period of time. Identify which layers are actually in use: Kubernetes client data, DiscoveryClient cache, LoadBalancer cache, or a custom supplier.

Calling `getInstances()` does not mean a fresh synchronous read from the API server occurs every time. Nor should you assume every implementation shares the same TTL or watch mechanism.

An analysis chain might look like:

```text
Pod changes readiness or is replaced
    → endpoint data is updated
    → discovery receives the change
    → active supplier/cache receives the new candidate set
    → next selection uses the new set
```

Count only the layers present in the actual configuration. Disabling a cache or arbitrarily shrinking an interval can increase load without fixing whichever layer is still holding stale data.

### SERVICE mode keeps the logical target stable

A Service can keep the same name and ClusterIP while the backend set changes. The application does not have to update its URL for each new Pod.

However, that does not mean backend switching is always instantaneous. The dataplane has synchronization latency; already-open connections have their own lifecycle; terminating backends must handle in-flight requests.

If the Service still exists without any usable backends, the client side may still select the Service and then hit connection errors or timeouts. Having a Service target does not prove there is a healthy backend.

### Readiness does not replace fault tolerance

Keep `include-not-ready-addresses: false` for business call examples. Do not enable including unready addresses just to keep the list non-empty.

Both paths still need timeouts, error observability, and retry policies aligned with operation idempotency. Do not blindly retry a business write operation just because the backend is load balanced.

## 10. Permissions, networking, and TLS

### Kubernetes read permissions

With the Fabric8 starter in the example, the relevant component must have permission to read the resources it uses in `shop`. POD mode needs endpoint data sources; SERVICE mode needs Service data sources. Exact permissions depend on which informers and features are initialized.

Do not strip all RBAC just because SERVICE mode uses DNS for the business target. Conversely, do not grant Secret read permissions just for load balancing.

Reading ConfigMaps, Secrets, or using Configuration Watcher are separate concerns. Switching load-balancing modes does not automatically alter the permissions needed by those features.

### NetworkPolicy

With POD mode, check the path to endpoint port 8080. With SERVICE mode, requests target Service port 80, but the post-translation destination may be Pod port 8080.

How NetworkPolicy applies when Service and NAT are involved depends on the actual networking implementation. Verify against the cluster's network plugin rather than just looking at the port in the URL. RBAC permissions do not automatically open business traffic paths.

### TLS

When switching from a Service hostname to a Pod IP, server name verification can be affected. A certificate containing only the Service DNS name is not automatically valid when the client connects by IP address.

If TLS or mTLS is used, check how the HTTP client, hostname verification, SNI, and deployed infrastructure interact with the chosen target. Do not disable certificate verification to hide an unsuitable identity model.

## 11. Practice observing both modes properly

The goal is to confirm **the target selected by the client** and **the Pod that actually answered**, rather than merely counting responses.

### 11.1. Preparing backend identification signals

The `inventory` backend can provide an internal endpoint:

```java
package example.inventory;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class WhoAmIController {

    private final String podName;
    private final String podIp;

    public WhoAmIController(
            @Value("${POD_NAME:unknown}") String podName,
            @Value("${POD_IP:unknown}") String podIp) {
        this.podName = podName;
        this.podIp = podIp;
    }

    @GetMapping("/internal/whoami")
    public Map<String, String> whoami() {
        return Map.of("podName", podName, "podIp", podIp);
    }
}
```

In the existing backend container, add environment variables via the Downward API:

```yaml
ports:
  - name: http
    containerPort: 8080
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_IP
    valueFrom:
      fieldRef:
        fieldPath: status.podIP
```

This is a container configuration snippet, not a standalone manifest. The backend must actually listen on 8080, and the endpoint should only be exposed within an appropriate observation scope.

### 11.2. Checking baseline data

An operator with appropriate permissions runs in the test environment:

```bash
kubectl get service inventory --namespace shop -o yaml

kubectl get pods --namespace shop --selector app=inventory -o wide

kubectl get endpointslices --namespace shop   --selector kubernetes.io/service-name=inventory -o yaml
```

Cross-check Service port 80, endpoint port 8080, selector, addresses, and readiness conditions. A Service may have multiple EndpointSlices; do not inspect a single slice and assume it represents all backends.

### 11.3. Running POD mode and recording two kinds of info

Run `order-service` with the POD configuration. Call `/demo/whoami` multiple times from an authorized location and record:

- The `ServiceInstance` target chosen by LoadBalancer on each observed call.
- `podName` and `podIp` returned by the backend.
- Timing, errors, and concurrent in-flight requests.

Use lifecycle/logging observation mechanisms appropriate for your LoadBalancer version. Do not only log the URL before LoadBalancer processes it, as that URL may still be `http://inventory`.

The expected target type is an endpoint address on port 8080. The response order of Pods is not a mandatory A–B–C contract.

### 11.4. Switching to SERVICE mode while keeping the calling code unchanged

Change the configuration to SERVICE while keeping the Service, backend, and WebClient code unchanged. When the configuration does not support dynamic reload, restart or roll out the application to apply the new mode.

The Spring-side target to verify is the Service name on port 80. The final backend still returns its Pod identity.

Do not use `DiscoveryClient.getInstances("inventory")` as the sole proof of SERVICE mode: the discovery API may still describe endpoints while LoadBalancer's supplier is using the Service target. Observe the actual component performing selection.

### 11.5. Testing backend changes

In the test environment, vary replica counts or readiness and measure:

```text
T0: backend state changes
T1: source endpoint reflects the change
T2: application observes or uses the new target set
T3: last time a request still reaches an old backend, if any
```

Distinguish new requests from requests already in flight or connections opened before the change. Keep load and connection pool conditions consistent when comparing both modes.

### 11.6. Evaluating distribution

A test with few requests over a single connection is not enough to prove a Service algorithm is broken. Record the protocol, connection count, concurrency level, affinity, client replica count, and test duration.

Do not disable keep-alive in production just to make distribution charts look flatter. If the goal is per-request distribution, choose a mechanism that satisfies that goal and evaluate its associated cost.

## 12. Diagnosing misleading results

| Symptom | Point to check |
| --- | --- |
| `http://inventory` works even though builder lacks LoadBalancer | May be calling Service DNS via a regular HTTP client |
| POD picks `PodIP:80` while example backend listens on 8080 | Cross-check created instance, port name, endpoint port, and implementation |
| SERVICE picks management port | Check multi-port Service and `loadbalancer.port-name` |
| SERVICE has a target but requests time out | Check Service endpoints, DNS, dataplane, policy, and backend |
| POD fails after rollout while Service still succeeds | Check stale endpoint data, cache, and network path to new Pods |
| Multiple SERVICE requests all hit one Pod | Check connection reuse, HTTP/2, affinity, and test conditions |
| Mode changed but behavior unchanged | Check active profile/config, context initialization, and builder actually used |
| Client outside cluster cannot call | Check route to Pod or Service and internal DNS resolution |
| Only works via Service when TLS is enabled | Check hostname, SAN, and TLS config for endpoint targets |

A successful backend response only proves that call path worked. It does not confirm the load-balancing mode unless you know which component chose the target.

## 13. Choosing a mode based on application needs

POD makes sense when the application genuinely needs to select or observe individual backends and can manage discovery freshness, endpoint reachability, and error policies. Per-instance rules must be explicitly implemented; metadata is merely input data.

SERVICE makes sense when you want to rely on the Service's stable network contract and let Kubernetes networking decide the backend. Understand the effects of connections, traffic policies, and readiness rather than expecting per-HTTP-request balancing.

If you only need to call a Service by DNS name and do not require Spring-side selection features, evaluate a regular HTTP client first. Adding DiscoveryClient, LoadBalancer, or Discovery Server should solve a concrete need.

When documenting deployment decisions, state the service ID, namespace, selected target, corresponding port, discovery data source, active cache layers, and how the final backend is observed. This information keeps call paths consistent across Pod scaling, rollouts, and configuration changes.
