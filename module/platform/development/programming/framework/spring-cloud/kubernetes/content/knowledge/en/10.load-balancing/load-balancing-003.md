# Distinguishing POD and SERVICE Modes When Supported by the Release

## 1. What to distinguish: does Spring select a Pod or select a Service?

In the **Load Balancing** chapter of the **SPRING_CLOUD_KUBERNETES** module, the two modes `POD` and `SERVICE` describe the type of target that Spring Cloud Kubernetes LoadBalancer integration provides for instance selection. They are not two values of `Service.spec.type` in Kubernetes.

With a standard Service named `orders` in the `shop` namespace, Service port 80 maps to the application on 8080:

```text
POD
http://orders/demo/identity
  -> Spring LoadBalancer selects an endpoint
  -> http://<Pod-IP>:8080/demo/identity

SERVICE
http://orders/demo/identity
  -> Spring LoadBalancer selects a Service target
  -> http://orders.shop.svc.cluster.local:80/demo/identity
  -> Kubernetes Service networking forwards to backend:8080
```

The SERVICE example above assumes the Service has a ClusterIP and the cluster domain is `cluster.local`. With a headless Service or service mesh, examine the actual networking mechanism as well.

The key point to remember is **the unit selected by Spring**. When using POD, the candidate list normally represents backends. When using SERVICE, candidates represent Services by DNS name and Service port; selecting the backend behind a normal Service is handled by the Kubernetes networking layer.

This lesson moves from release support conditions to configuration, port selection, and a hands-on exercise distinguishing the two call paths. Manifests, Java code, and outputs are examples for learners to deploy; they are not outputs already run on a specific cluster.

## 2. Check the release before applying configuration

### 2.1. Do not infer support solely from a property name

Spring Cloud Kubernetes documentation for branch 3.3 and branch 5.1 describes both modes under the same property:

```properties
spring.cloud.kubernetes.loadbalancer.mode=POD
```

or:

```properties
spring.cloud.kubernetes.loadbalancer.mode=SERVICE
```

Those docs note POD as the default. This is evidence for the referenced branches, not a claim that every historical release shares the exact same API or activation conditions. [LoadBalancer in branch 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html), [LoadBalancer in branch 5.1](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Before using it in a project, verify:

1. The actual resolved versions of Spring Boot, Spring Cloud BOM, and Spring Cloud Kubernetes.
2. Whether the Kubernetes starter in use belongs to the Fabric8 or Kubernetes Java Client family.
3. Whether the documentation or source code for the exact tag supports `mode` and the SERVICE value.
4. Whether the relevant auto-configuration is activated in the runtime environment.
5. Whether the HTTP client actually integrates Spring Cloud LoadBalancer or simply uses plain DNS.

A key appearing in a config file or in the Environment does not prove it was bound to an active bean. If the corresponding dependency or auto-configuration is absent, the key may not produce the expected behavior.

### 2.2. Scope of the examples in this lesson

The example chooses the **Fabric8 loadbalancer starter**, a single `shop` namespace, a Service with a selector, an HTTP backend, and no custom supplier. When switching to the Kubernetes Java Client, use the corresponding starter and check that implementation's permission requirements.

The two starters listed in the documentation are:

```text
org.springframework.cloud:spring-cloud-starter-kubernetes-fabric8-loadbalancer
org.springframework.cloud:spring-cloud-starter-kubernetes-client-loadbalancer
```

Pick one client family based on the application architecture and manage versions with a compatible BOM. Do not add both just to test which config “takes effect.” Besides the load-balancer starter, the WebClient example below requires Spring WebFlux and discovery dependencies compatible with the release's configuration.

A baseline configuration verified against tag v3.3.3 source code has `mode=POD`, `clusterDomain=cluster.local`, and `portName=http`. Check the exact tag when you need to know a project's defaults. [KubernetesLoadBalancerProperties v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/loadbalancer/KubernetesLoadBalancerProperties.java).

## 3. POD mode: the candidate list consists of endpoints

In POD mode, Spring uses DiscoveryClient to fetch instances matching the logical service name. Namespace configuration, filters, and discovery port selection affect this list. [Relationship between POD and DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

A hypothetical list:

| serviceId | host | port |
| --- | --- | --- |
| orders | 10.42.1.15 | 8080 |
| orders | 10.42.2.21 | 8080 |
| orders | 10.42.3.18 | 8080 |

Processing flow:

```text
Logical name orders
  -> DiscoveryClient
  -> instance list reflecting discovery source state
  -> Spring algorithm selects one instance
  -> HTTP client calls the selected instance address
```

POD gives the application the opportunity to work at the instance level. However, choosing POD does not automatically enable zone-based, weighted, canary, retry, or active health-check policies. Those behaviors require separate components and configuration.

Nor is there a guarantee that every consecutive request goes to a different Pod. Algorithms, caches, concurrency, retries, and the candidate list can all influence outcomes. Each caller replica also maintains its own load-balancing state; there is no cluster-wide counter just because callers use Spring.

In a cluster with standard Pod networking, calls to an endpoint can go straight to the Pod IP without using the Service VIP for backend selection. Even so, the Service usually remains the resource that defines the endpoint set; POD does not mean the application is completely independent of Services and the Kubernetes API.

## 4. SERVICE mode: Spring builds the target as a Service

With SERVICE, the Kubernetes implementation constructs candidates from Service resources and DNS names by namespace and cluster domain. For a single `orders` Service in `shop`, the candidate can be:

| serviceId | host | port |
| --- | --- | --- |
| orders | orders.shop.svc.cluster.local | 80 |

If there is only one Service candidate, Spring does not have three Pods in this list to choose among on its own. Requests to a normal Service are forwarded by the Service networking layer to an eligible backend endpoint.

If the search scope includes multiple Services with the same name across namespaces, there may be multiple Service candidates. Therefore, you should also avoid saying SERVICE always has only one instance. Restrict namespace scope to avoid accidentally mixing environments.

### 4.1. SERVICE still involves resource discovery

Do not equate SERVICE with a pure DNS HTTP client. For example, the Fabric8 supplier at tag v3.3.3 reads Services through the Kubernetes client, per configured namespace, and maps them into instances. It still requires permissions and connectivity to the corresponding API. [Fabric8ServicesListSupplier v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-loadbalancer/src/main/java/org/springframework/cloud/kubernetes/fabric8/loadbalancer/Fabric8ServicesListSupplier.java).

A pure DNS client can directly call:

```text
http://orders.shop.svc.cluster.local:80/demo/identity
```

without using Spring's Service discovery mechanism. That is a different architectural choice. Merely changing `mode: SERVICE` in an application using the Kubernetes loadbalancer starter does not automatically eliminate all API read requirements.

### 4.2. Service type still determines the network path

| Kubernetes resource | What to understand when using a Service target |
| --- | --- |
| Standard ClusterIP | DNS normally resolves to the Service IP; Service networking forwards to backends |
| NodePort | The `.svc` name and Service port remain the in-cluster path; it does not auto-switch to Node IP and nodePort |
| LoadBalancer | The `.svc` target does not automatically become the external load balancer address |
| Headless, `clusterIP: None` | No Service VIP exists to perform forwarding like standard ClusterIP |
| ExternalName or selectorless Service | Check the specific support contract of the implementation/release |

Kubernetes distinguishes between Service types and headless mechanics. Thus you cannot infer solely from SERVICE in Spring config that a VIP proxy layer exists in every case. [Kubernetes Service types](https://kubernetes.io/docs/concepts/services-networking/service/).

## 5. Responsibility comparison table

| Aspect | POD | SERVICE |
| --- | --- | --- |
| Spring candidate unit in baseline case | Backend endpoint | Service by DNS and Service port |
| Target selected by Spring in example | `10.42.1.15:8080` | `orders.shop.svc.cluster.local:80` |
| Party deciding backend in baseline case | Spring selects an instance | Service networking layer selects downstream backend |
| Port to cross-check | Endpoint/backend port | Selected `Service.spec.ports[].port` |
| Metadata for per-Pod selection | Usable if provided by discovery/supplier and policy exists | Service instance does not inherently carry per-Pod metadata |
| Dependency on Pod list at caller | Via discovery source and cache layers | Caller may hold only Service candidates |
| Service DNS in data path | Not the primary target in direct endpoint calls | Part of the Service call path |
| Kubernetes API permissions | Per active discovery setup | Per active Service supplier; not zero by default |

The table describes the baseline case with a ClusterIP Service, no supplier customization, and no network component altering the path. With a service mesh, proxy, or custom client, observe the actual target before applying these conclusions.

## 6. Port configuration must match the active mode

### 6.1. One shared Service for both tests

Suppose the `shop` namespace already has the `orders` backend with two Ready replicas, the process listens on 8080, and the Pod port is named `app-http`. The Service for the lab:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
  labels:
    primary-port-name: http
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: app-http
```

The corresponding port declaration in the Pod is:

```yaml
ports:
  - name: app-http
    containerPort: 8080
```

Setting `containerPort: 8080` does not open a socket automatically; the application must actually listen on that port. In this example, `http` is the Service port name while `app-http` is the Pod port name. The two names serve different roles.

### 6.2. POD configuration

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - shop
        primary-port-name: http
        include-not-ready-addresses: false
      loadbalancer:
        mode: POD
```

The target to observe in the baseline case is the backend address on port 8080. When discovery reads endpoints, `targetPort` has already resolved to the appropriate backend port. Understand the `primary-port-name` label and discovery port selection property according to your exact release. [DiscoveryClient rules](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 6.3. SERVICE configuration

```yaml
spring:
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

The target to observe is `orders.shop.svc.cluster.local:80`. The `cluster-domain` property must match the cluster's actual domain. A wrong domain can cause DNS errors even when the Service exists and backends are healthy.

Kebab-case names in YAML correspond to properties bound under `spring.cloud.kubernetes.loadbalancer`; avoid confusing them with `spring.cloud.loadbalancer` from the generic load-balancing mechanism. [Kubernetes loadbalancer property reference](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

### 6.4. Multi-port Services

Example adding a management port:

```yaml
ports:
  - name: management
    port: 90
    targetPort: 9090
  - name: http
    port: 80
    targetPort: app-http
```

For SERVICE, the v3.3.3 documentation and mapper describe:

- One port: uses that port.
- Multiple ports: looks up the port name via `loadbalancer.port-name`.
- Name not found: falls back to the first port; do not rely on ordering as a contract.
- No ports: the Service is not a valid load-balancing target under this mechanism.

The mapper reads the number from `ServicePort.port`, not `targetPort`, when building the Service DNS target. [Fabric8ServiceInstanceMapper v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-loadbalancer/src/main/java/org/springframework/cloud/kubernetes/fabric8/loadbalancer/Fabric8ServiceInstanceMapper.java).

For POD, the final port comes from the discovery instance. Therefore, do not assume `discovery.primary-port-name` and `loadbalancer.port-name` are interchangeable aliases for the same setting. When both appear in one configuration set, document which one serves which path.

## 7. The HTTP client must actually use Spring Cloud LoadBalancer

Setting mode alone is not enough. Requests must travel through a load-balancer-integrated client.

For example, a caller application with Spring WebFlux, the Fabric8 loadbalancer starter, and compatible discovery dependencies. The following Java class illustrates a WebClient annotated with `@LoadBalanced`:

```java
package lab.caller;

import java.time.Duration;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@SpringBootApplication
@EnableDiscoveryClient
public class CallerApplication {
    public static void main(String[] args) {
        SpringApplication.run(CallerApplication.class, args);
    }

    @Bean
    @LoadBalanced
    WebClient.Builder ordersClientBuilder() {
        return WebClient.builder();
    }

    @RestController
    static class OrdersCaller {
        private final WebClient client;

        OrdersCaller(@LoadBalanced WebClient.Builder builder) {
            this.client = builder.build();
        }

        @GetMapping("/demo/call-orders")
        Mono<String> callOrders() {
            return client.get()
                .uri("http://orders/demo/identity")
                .retrieve()
                .bodyToMono(String.class)
                .timeout(Duration.ofSeconds(5));
        }
    }
}
```

The backend needs `GET /demo/identity` returning identity info, for example:

```json
{"app":"orders","pod":"orders-7f9b7c8d6b-k2x4p","port":8080}
```

Caller code stays identical between the two modes. Only the mode config and related port settings change. The host `orders` in the URI is the serviceId handled by Spring in this example.

If `WebClient.create()` is used at the call site instead of the integrated builder, requests may follow standard DNS. They can still succeed inside the cluster, without proving Spring's POD or SERVICE mode is active.

Similarly, `curl http://orders` executed inside a Pod tests the DNS/Service path; curl does not read the caller application's Spring configuration. Do not treat that result as sole proof of the mode.

## 8. Observing the target selected by Spring

### 8.1. Why backend identity alone is not enough

Both POD and SERVICE can return response bodies from the same two backends. If you only tally the `pod` field in the response body, you know which backend handled it, but not whether Spring selected a Pod address or a Service address.

Two kinds of evidence are needed:

1. The target instance selected by Spring LoadBalancer.
2. The final business response from the backend.

Appropriate tracing or a Spring Cloud LoadBalancer lifecycle hook can be used. The example below targets WebClient integration using the corresponding context/response types; verify the Spring Cloud Commons API bundled with your release.

```java
package lab.caller;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.loadbalancer.CompletionContext;
import org.springframework.cloud.client.loadbalancer.LoadBalancerLifecycle;
import org.springframework.cloud.client.loadbalancer.Request;
import org.springframework.cloud.client.loadbalancer.RequestDataContext;
import org.springframework.cloud.client.loadbalancer.Response;
import org.springframework.cloud.client.loadbalancer.ResponseData;
import org.springframework.stereotype.Component;

@Component
public class SelectedTargetLogger implements
        LoadBalancerLifecycle<RequestDataContext, ResponseData, ServiceInstance> {
    private static final System.Logger LOG =
        System.getLogger(SelectedTargetLogger.class.getName());

    @Override
    public void onStart(Request<RequestDataContext> request) {
    }

    @Override
    public void onStartRequest(Request<RequestDataContext> request,
                               Response<ServiceInstance> response) {
        ServiceInstance selected = response.getServer();
        if (selected != null) {
            LOG.log(System.Logger.Level.INFO,
                "Selected service={0}, host={1}, port={2}",
                selected.getServiceId(), selected.getHost(), selected.getPort());
        }
    }

    @Override
    public void onComplete(
        CompletionContext<ResponseData, ServiceInstance, RequestDataContext> context) {
    }
}
```

`onStartRequest` is invoked after instance selection and before the load-balanced request. The example logs only serviceId, host, and port, without logging tokens or bodies. This is selection data at the Spring layer, not a packet capture after DNS, NAT, or sidecars. [LoadBalancerLifecycle in Spring Cloud Commons](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.3/spring-cloud-commons/src/main/java/org/springframework/cloud/client/loadbalancer/LoadBalancerLifecycle.java).

If no logs appear, inspect bean lifecycle, active client, release API support, and instance selection; do not assume a request chose a particular mode by default.

### 8.2. Signals to observe

```text
POD, illustrative example:
Selected service=orders, host=10.42.1.15, port=8080
Selected service=orders, host=10.42.2.21, port=8080

SERVICE, illustrative example:
Selected service=orders, host=orders.shop.svc.cluster.local, port=80
Selected service=orders, host=orders.shop.svc.cluster.local, port=80
```

Actual IPs and ordering are dynamically assigned. Do not write assertions demanding those exact two lines in that exact order. If connector-side tracing only shows the ClusterIP under SERVICE, cross-check the selected target name and the DNS step; those two observation layers mean different things.

## 9. RBAC, DNS, and the data network are separate conditions

A successful request requires multiple stages to work:

```text
Read resources or receive discovery data
  -> build candidate list
  -> select instance
  -> DNS if target is a name
  -> TCP/TLS connection
  -> business HTTP handling
```

### 9.1. API permissions per actually running component

With POD using direct Kubernetes discovery, the caller typically needs read access to Services and endpoint sources, and possibly Pods depending on implementation and metadata features. When using EndpointSlice, permissions for that resource live in API group `discovery.k8s.io`.

With Fabric8 SERVICE as verified above, the supplier reads Services via the Kubernetes client. Moreover, if discovery auto-configuration still runs in the same application, those beans may still read other resources even when the request path selects Services. Do not strip permissions on the assumption that “SERVICE only needs DNS” while ignoring discovery startup logs.

The v3.3.3 SERVICE configuration code also wraps the Service supplier with a cache. Switching modes does not mean every request re-reads the API server or that data becomes instantaneously consistent. [SERVICE supplier configuration v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-loadbalancer/src/main/java/org/springframework/cloud/kubernetes/fabric8/loadbalancer/Fabric8LoadBalancerClientConfiguration.java).

Only grant `get`, `list`, `watch` on actually needed resources within verified namespaces. You do not need Secret read or ConfigMap write permissions just to pick a load-balancing target.

If using HTTP Discovery Server as POD's discovery source, Kubernetes API reading may reside on the server side. That does not prove the SERVICE starter was switched to read Services from an HTTP server; inspect the initialized implementation separately.

### 9.2. Network paths must be allowed independently of RBAC

RBAC does not open TCP paths between caller and backend. In POD mode, check connectivity from caller to endpoint address and application port. In SERVICE mode, also check DNS, the Service target, and forwarding to backends.

How NetworkPolicy applies when address translation, CNI, proxies, or meshes are present must be verified on the live system. Do not write a network rule based solely on the host string appearing in Spring logs.

When using HTTPS, the target called by the client must match the certificate and trust setup. Switching from Service DNS to Pod IP can alter hostname verification conditions; choosing POD or SERVICE does not automatically issue certificates or enable TLS on the backend.

## 10. Practice comparing two callers

### 10.1. Setup prerequisites

Prepare in the test namespace `shop`:

- Backend `orders` with at least two Ready replicas, returning `app`, `pod`, `port` at `/demo/identity`.
- ClusterIP Service `orders` as in section 6: `port=80`, `targetPort=app-http`, backend 8080.
- Two caller Deployments using the same application code and dependencies, named `caller-pod` and `caller-service`.
- Identical namespace config, timeouts, network policies, and connectivity; differing only in the mode setting under comparison.
- ServiceAccount and permissions configured per the release's actual bean/API graph.

Both Deployments can share an image and override mode with a container environment variable:

```yaml
# Container for caller-pod
 env:
   - name: SPRING_CLOUD_KUBERNETES_LOADBALANCER_MODE
     value: POD
```

```yaml
# Container for caller-service
 env:
   - name: SPRING_CLOUD_KUBERNETES_LOADBALANCER_MODE
     value: SERVICE
```

These two snippets are `env` excerpts, not complete Deployments; place them at the right level under container in the manifest. The shared config in section 6 must still provide namespace and port selection for each caller.

### 10.2. Checking baseline state

The following commands are for a prepared lab environment:

```powershell
kubectl rollout status deployment/orders -n shop --timeout=120s
kubectl rollout status deployment/caller-pod -n shop --timeout=120s
kubectl rollout status deployment/caller-service -n shop --timeout=120s
kubectl get pods -n shop -o wide
kubectl get service orders -n shop -o yaml
kubectl get endpointslices.discovery.k8s.io -n shop -l kubernetes.io/service-name=orders -o yaml
```

If the caller uses Endpoints instead of EndpointSlice, inspect that source as well. A Running Pod does not replace the Ready condition; the backend must open the business port used by the test.

Open two terminals to access the callers from your local machine:

```powershell
kubectl port-forward deployment/caller-pod -n shop 18081:8080
```

```powershell
kubectl port-forward deployment/caller-service -n shop 18082:8080
```

Port-forward only forwards requests into the caller. Outbound calls to `orders` are still executed by WebClient inside the caller. Accessing via port-forward does not alter Spring's mode.

### 10.3. Collecting results and checking selection logs

Sequential invocation example to collect a small sample:

```powershell
$podResults = @(1..20 | ForEach-Object {
    $response = Invoke-WebRequest `
        -Uri 'http://127.0.0.1:18081/demo/call-orders' `
        -TimeoutSec 10 -UseBasicParsing
    $response.Content | ConvertFrom-Json -ErrorAction Stop
})
$serviceResults = @(1..20 | ForEach-Object {
    $response = Invoke-WebRequest `
        -Uri 'http://127.0.0.1:18082/demo/call-orders' `
        -TimeoutSec 10 -UseBasicParsing
    $response.Content | ConvertFrom-Json -ErrorAction Stop
})
$podResults | Group-Object pod | Select-Object Name, Count
$serviceResults | Group-Object pod | Select-Object Name, Count
```

Inspect logs on both Deployments:

```powershell
kubectl logs deployment/caller-pod -n shop --since=5m
kubectl logs deployment/caller-service -n shop --since=5m
```

Pass criteria for the baseline case:

| Evidence | Caller POD | Caller SERVICE |
| --- | --- | --- |
| Target selected by Spring | Endpoint IP/port 8080 from valid discovery set | `orders.shop.svc.<domain>` and Service port 80 |
| Business response | `app=orders`, Pod belonging to expected backend | `app=orders`, Pod belonging to expected backend |
| HTTP status | Success per endpoint contract | Success per endpoint contract |
| Port mismatch | Never pairs Pod IP with 80 | Never pairs Service DNS with backend 8080 |

Do not require 20 requests to split evenly 10–10 or force both modes to hit the exact same Pod sequence. Furthermore, the two batches are sent at different times; this is a call-path identification check, not a fair performance benchmark.

### 10.4. Testing changes over time

In the test namespace, run the following additional rounds, changing only one variable per round:

1. Add a backend replica: after convergence, POD can observe the new endpoint candidate; SERVICE may still have only one Service candidate.
2. Mark one backend unready: cross-check endpoint source updates and requests after a bounded convergence window.
3. Swap Service port order while keeping the `http` name: business results must remain correct when port name is explicitly configured.
4. Set a non-existent `port-name` in a multi-port SERVICE test: the test should detect mis-selection or fallback rather than passing green just because a health endpoint returns 200.
5. Set a wrong cluster domain on the SERVICE caller: verify the error occurs at name construction/DNS, then restore config.

All convergence windows must account for discovery cache, loadbalancer cache, and open connections. Do not treat a single read immediately after a change as final proof, nor retry indefinitely.

## 11. Why might request distribution differ from expectations?

### 11.1. Mode does not equal algorithm

Spring Cloud LoadBalancer takes a list from `ServiceInstanceListSupplier` and an instance selection algorithm; the framework includes implementations such as round-robin and random. Customizing the algorithm is a separate decision from the Kubernetes mode. [Spring Cloud LoadBalancer mechanics](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

Selecting SERVICE does not automatically turn on a random algorithm in Spring. Selecting POD also does not automatically create a label-based canary policy. To use metadata for routing, you need accurate data and a supplier/algorithm implementing that policy.

### 11.2. Long-lived connections affect the Service path

With a Service using network-layer forwarding, backends are often bound to connections per dataplane behavior. Multiple HTTP requests reusing the same connection can keep hitting the same backend. HTTP/2 can even multiplex many streams over one connection.

Therefore, seeing SERVICE send consecutive requests to one Pod does not prove the Service is broken or Spring is running in POD mode. Examine connection pools, protocols, session affinity, and actual Service policy. [Kubernetes Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/).

When measuring distribution, record connection count, test duration, concurrency, retries, and affinity configuration. If keep-alive is intentionally disabled for investigation, document it as a test variant; do not treat that result as typical for all workloads.

### 11.3. Direct paths can differ from Service policies

A request sent to a Pod IP does not inherently pass through policies applied only on the Service VIP path. Conversely, a mesh or proxy may intercept both Pod and Service paths. Inspect the actual architecture before concluding POD bypasses a network layer.

Do not mechanically add “one Spring load-balancing pass” and “one Kubernetes load-balancing pass” and infer a more even distribution. In SERVICE mode with a single candidate, Spring has no Pod set to balance across at that layer.

## 12. Limits that easily cause misunderstandings

### 12.1. Headless does not become ClusterIP because of mode

With a headless Service, DNS can return endpoint addresses instead of a VIP. If the Service name ultimately resolves to a Pod IP while SERVICE mode still builds Service port 80, yet the Pod only listens on 8080, the call path may fail unlike the ClusterIP example.

Ensure a port contract suitable for that Service type and test on the release in use. Do not assume headless is a transparent drop-in replacement for ClusterIP across all SERVICE configurations.

### 12.2. Multiple namespaces can blur environment boundaries

If all-namespaces discovery is enabled, Services sharing the same name across environments can enter the candidate set together. POD risks merging endpoints; SERVICE risks generating DNS targets across multiple namespaces.

Prefer an explicit namespace scope per caller. Do not assume the caller's own namespace is always the only one searched if config specifies a broader scope.

### 12.3. Changing mode via ConfigMap does not guarantee instant bean swaps

Mode can participate in conditional creation of suppliers and beans at startup. Updating a ConfigMap or receiving a Configuration Watcher notification does not prove the bean graph switched from POD to SERVICE.

When a release does not promise dynamic mode switching, update configuration and roll out the caller; then re-observe the selected target. A new value shown on a config inspection endpoint does not prove requests already flow through a new supplier.

Secrets for credentials and ConfigMaps for config do not need to be pulled into mode selection if the task does not require it. Separate verifying config ingestion from verifying call paths and discovery read permissions.

### 12.4. Does not automatically turn into safe retries

Both modes can hit timeouts or disappearing backends after selection. Retries are a separate policy requiring time bounds and consideration of operation idempotency. In particular, never repeat a data-creating request simply because the previous call timed out without knowing whether the backend processed it.

## 13. Choosing a mode based on needs and evidence

| Need | Evaluation direction |
| --- | --- |
| Need per-instance selection via discovery data or app-side policy | Consider POD and configure a supplier/algorithm that genuinely meets the requirement |
| Want client targets at the Service level, leaving backend routing to the Service path | Consider SERVICE if the release and Service type support it appropriately |
| Only need to call a stable Service name without discovery abstraction | Evaluate a pure DNS HTTP client before adding Kubernetes loadbalancer |
| TLS, mesh, or Service-level network policies are present | Cross-check connection path and target identity before deciding |
| Uncertain whether the release supports SERVICE | Verify dependencies, properties, and auto-configuration; do not guess configuration |

When diagnosing, follow the evidence chain in order: release and dependencies, active beans/clients, candidate list, selected host/port, DNS/network/TLS, and finally the business response. A 200 status or a standalone `mode` value is insufficient to prove the entire chain.

A deployment decision should record the mode, namespace scope, port selection method, Service type, discovery source, cache layers, and how the final backend is observed. That lets operators explain the request path and use only the Spring Cloud Kubernetes features truly needed.
