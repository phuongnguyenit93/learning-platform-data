# Integrating Spring Cloud LoadBalancer with Kubernetes DiscoveryClient

In the **Load Balancing** chapter of the **SPRING_CLOUD_KUBERNETES** module, the goal of integration is for the application to call a **stable service ID**, while instance addresses are discovered and selected when executing a request.

Running example throughout the lesson: orders-api needs to call inventory-api which has three Pods. Business code uses the logical address http://inventory-api/internal/identity instead of maintaining a list of Pod IPs. Kubernetes DiscoveryClient provides the instances; Spring Cloud LoadBalancer selects an instance; the HTTP client sends the request to the selected address.

This is one part of integrating a Spring application with Kubernetes alongside ConfigMap, Secret, and Configuration Watcher. Load balancing only needs the components that serve service discovery and service invocation. There is no need to enable configuration update mechanisms or grant Secret read permissions just to call a service ID.

After this lesson, you will be able to:

- Explain the distinct responsibilities of DiscoveryClient, LoadBalancer, and the HTTP client.
- Choose suitable dependencies for a Kubernetes-based discovery flow.
- Configure a LoadBalancer-enabled WebClient and invoke services using a service ID.
- Cross-check Service, namespace, endpoint, port, and RBAC permissions.
- Verify that requests actually reach multiple instances.
- Identify the effects of readiness, cache, timeout, and retry when Pods change.

## 1. From a service ID to a real HTTP request

Suppose inventory-api has the following ready endpoints:

| Instance | Address | Application port |
| --- | --- | --- |
| inventory-api-a | 10.42.1.11 | 8080 |
| inventory-api-b | 10.42.2.12 | 8080 |
| inventory-api-c | 10.42.3.13 | 8080 |

The addresses in the table are illustrative only. Do not copy them into application configuration.

~~~mermaid
sequenceDiagram
    participant A as Calling code in orders-api
    participant W as LoadBalancer-enabled WebClient
    participant L as Spring Cloud LoadBalancer
    participant D as Kubernetes DiscoveryClient
    participant P as An inventory-api instance
    A->>W: GET http://inventory-api/internal/identity
    W->>L: Select target for service ID inventory-api
    L->>D: Get instance list via supplier
    D-->>L: List of ServiceInstance
    L-->>W: Selected instance, e.g., 10.42.2.12:8080
    W->>P: GET /internal/identity
    P-->>A: Business result
~~~

The diagram illustrates responsibility relationships. It does not mean every request triggers a direct read from the Kubernetes API. The list may go through caches and resource watch mechanisms.

| Component | Responsibility | What it does not do on its own |
| --- | --- | --- |
| Kubernetes DiscoveryClient | Find services and provide ServiceInstance | Choose every load-balancing policy on behalf of the application |
| ServiceInstanceListSupplier | Provide the candidate list to LoadBalancer | Send business HTTP requests |
| Spring Cloud LoadBalancer | Select a candidate according to algorithm and configuration | Create Pods or scale replicas |
| Integrated WebClient | Map logical address to actual target and send HTTP | Grant Kubernetes API access permissions |
| Kubernetes | Manage Service, endpoint, Pod, and networking | Automatically attach LoadBalancer filters to every Java HTTP client |

Spring Cloud LoadBalancer has a DiscoveryClient-based supplier and provides a round-robin algorithm by default. Custom policies can alter this behavior. [Spring Cloud LoadBalancer documentation](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

An accurate instance list is still not enough: the caller must have network reachability to the returned address, the service must listen on the right port, and the request must use the appropriate protocol.

## 2. Distinguishing three mechanisms often grouped under “load balancing”

### 2.1. Calling a Kubernetes Service via DNS

A regular HTTP client can call:

~~~text
http://inventory-api.shop-demo.svc.cluster.local/internal/identity
~~~

With a standard ClusterIP Service, the DNS name resolves to the Service address, and then the Kubernetes networking layer routes traffic to the backends. Actual distribution also depends on the dataplane, active connections, and Service configuration. You should not assume every HTTP request over a keep-alive connection switches Pods.

If the requirement is simply to call an internal Service, this approach may already be sufficient. You do not need to add DiscoveryClient just because the system has multiple replicas.

### 2.2. Application-side load balancing using an instance list

In the main flow of this lesson, Kubernetes DiscoveryClient provides candidate endpoints and Spring Cloud LoadBalancer selects the target on the caller side. WebClient receives a URI containing a service ID:

~~~text
http://inventory-api/internal/identity
~~~

The final address can be a Pod IP and endpoint port. This mechanism is useful when the application genuinely needs to integrate with the DiscoveryClient interface, control instance selection, or use Spring Cloud LoadBalancer capabilities.

Not every http://inventory-api string proves this mechanism is in use: a regular HTTP client can also resolve a short name via DNS if running in the appropriate namespace.

### 2.3. Kubernetes Service of type LoadBalancer

spec.type: LoadBalancer is a Kubernetes Service type used to integrate with an environment-supported external network entry point provisioning mechanism. This is a different concept from Spring Cloud LoadBalancer running inside the application. The lab uses a ClusterIP Service and does not need to switch the Service to type LoadBalancer. [Kubernetes Service types](https://kubernetes.io/docs/concepts/services-networking/service/).

## 3. Choosing a clear integration path

There are two dependency organization approaches to distinguish:

| Approach | Meaning |
| --- | --- |
| Kubernetes discovery starter and generic Spring Cloud LoadBalancer starter | Uses the DiscoveryClient-based supplier; this is the main path of the lesson |
| Dedicated Kubernetes LoadBalancer starter | Has Kubernetes-specific configuration, including POD and SERVICE modes |

Spring Cloud Kubernetes provides dedicated LoadBalancer starters for Fabric8 and the Kubernetes Java Client. In POD mode of the dedicated integration, instance lookup relies on DiscoveryClient. SERVICE mode uses a Service-level target and has its own port and namespace selection rules. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Example of a dedicated dependency name:

~~~xml
<!-- Dedicated integration option using Fabric8 -->
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-loadbalancer</artifactId>
</dependency>
~~~

Do not add every starter into the same application “just to be safe.” Inspect the transitive dependencies and auto-configuration of the version in use, and keep one clearly explainable way of supplying the instance list.

The spring.cloud.kubernetes.loadbalancer.mode property belongs to the dedicated Kubernetes LoadBalancer integration. Do not add it to the configuration of the generic starter path and assume it controls any arbitrary supplier.

The examples below choose:

- A Spring Boot application with WebFlux and WebClient.
- Kubernetes DiscoveryClient using Fabric8, accessing the in-cluster API.
- The generic Spring Cloud LoadBalancer starter.
- The lab namespace shop-demo.
- EndpointSlice as the endpoint source; the library and cluster versions must support this mode.
- One caller orders-api and three inventory-api replicas.

## 4. Declaring dependencies on the caller

Add the following dependencies to an orders-api project that already has compatible Spring Boot and Spring Cloud BOMs:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
</dependencies>
~~~

This is only the dependencies section, not a complete pom.xml. Versions are managed by the project's BOM configuration; do not arbitrarily mix separate versions for Spring Boot, Spring Cloud Commons, and Spring Cloud Kubernetes.

Fabric8 is the implementation chosen in this lesson. If using Kubernetes Java Client, select the corresponding discovery starter from the version's documentation instead of Fabric8. There is no need to load both implementations simultaneously to run the same example. [Kubernetes DiscoveryClient implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

If the classpath contains multiple discovery sources, such as Kubernetes and another registry, determine which supplier and DiscoveryClient are providing the data. Do not assume every discovered instance belongs to Kubernetes just because the project includes a Kubernetes starter.

## 5. Creating the Service and endpoints on the inventory-api side

Target Service in the shop-demo namespace:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
  namespace: shop-demo
spec:
  type: ClusterIP
  selector:
    app: inventory-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Illustrative backend Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: shop-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      containers:
        - name: inventory-api
          image: registry.example.invalid/learning/inventory-api:REPLACE_WITH_BUILT_TAG
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /internal/identity
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
~~~

The shop-demo namespace must exist beforehand. The address registry.example.invalid and tag REPLACE_WITH_BUILT_TAG are placeholders; replace them with a real application image before applying the manifest. The example does not claim these images have already been built or are running.

The backend can be a simple Spring Boot WebFlux application on port 8080 with the following controller. This controller belongs to the separate inventory-api project:

~~~java
package com.example.inventory;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class IdentityController {

    @GetMapping("/internal/identity")
    public String identity() {
        return System.getenv().getOrDefault("HOSTNAME", "local");
    }
}
~~~

In the lab, the HOSTNAME value helps observe which Pod handles the request. The illustrative endpoint returns only an identifier, without exposing all environment variables or Pod metadata.

Three links must be correct:

1. The Service named inventory-api is the service ID used by the caller in the example.
2. The Service's selector must match the app label on the Pod.
3. targetPort: http must resolve to the port named http on the Pod, corresponding to 8080.

The caller's spring.application.name may be orders-api. It does not rename the inventory-api Service and does not cause a Kubernetes Service to be created automatically.

### Where do port 80 and port 8080 apply?

| Call path | Expected address in the example |
| --- | --- |
| Calling ClusterIP Service via DNS | inventory-api.shop-demo.svc.cluster.local:80 |
| Calling instance provided by discovery | An endpoint, e.g., 10.42.2.12:8080 |

For the instance call path, verify the port in the actual ServiceInstance and EndpointSlice. Do not take Service port 80 and mechanically combine it with a Pod IP listening on 8080.

If the Service has multiple ports, explicitly configure the primary port name and verify the result. Management or metrics ports should not become the default target for business requests.

## 6. Granting discovery permissions to the caller

Because the example uses Fabric8 DiscoveryClient to access the Kubernetes API directly, the orders-api ServiceAccount needs read permissions on discovery sources.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-discovery-reader
  namespace: shop-demo
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-reader
  namespace: shop-demo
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
  namespace: shop-demo
subjects:
  - kind: ServiceAccount
    name: orders-discovery-reader
    namespace: shop-demo
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-reader
~~~

Role defines the permission set within shop-demo; RoleBinding attaches that permission set to the ServiceAccount. A ClusterRoleBinding is not needed to read a single namespace. If the account receives permissions from multiple bindings, permissions are additive and are not narrowed by a new Role. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Cross-check resources and API groups with the actual implementation. If your version or configuration uses Endpoints instead of EndpointSlice, grant permissions on endpoints in the corresponding core API group. Do not grant all APIs and all verbs just to avoid determining which mode is active.

The example does not grant permission to read ConfigMap, Secret, or write workloads. If the application has other features needing those permissions, analyze those requirements separately.

In an architecture using HTTP DiscoveryClient and Discovery Server, reading the Kubernetes API moves to the server. The caller still needs permissions and network reachability to call the server, but does not by default need Kubernetes API read permissions for this HTTP discovery flow alone.

## 7. Configuring discovery scope on orders-api

The following configuration is packaged in the caller application or supplied through the environment's configuration mechanism:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: orders-api
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - shop-demo
        use-endpoint-slices: true
        primary-port-name: http
        include-not-ready-addresses: false
    loadbalancer:
      cache:
        enabled: false
~~~

Meaning of the options:

| Option | Purpose |
| --- | --- |
| namespaces: [shop-demo] | Explicitly sets the discovery scope |
| all-namespaces: false | Keeps scope restricted to the selected list |
| use-endpoint-slices: true | Selects the mode matching the lesson's RBAC |
| primary-port-name: http | Specifies the port to use when a port must be chosen |
| include-not-ready-addresses: false | Excludes unready addresses from the normal list |
| loadbalancer.cache.enabled: false | Disables LoadBalancer's extra cache layer in the observation example |

Discovery properties should be verified against documentation for the exact version. In particular, primary-port-name belongs to discovery configuration in this integration path, not the portName property meant for SERVICE mode of the dedicated Kubernetes LoadBalancer. [Spring Cloud Kubernetes properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

The lab disables the extra cache to remove one layer holding the list while observing changes. That does not disable caches or synchronization mechanisms inside DiscoveryClient, and does not make every HTTP request read the entire Kubernetes API itself. In production, base cache decisions on the discovery implementation, update latency, and actual load; avoid stacking multiple layers holding the same data without understanding their TTLs. [Spring Cloud LoadBalancer cache](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

Do not use include-not-ready-addresses: true just to make the list “non-empty” when the backend is not ready. Fix the readiness root cause before allowing business traffic to reach those addresses.

## 8. Creating a LoadBalancer-handled WebClient

### 8.1. Registering the builder

The following classes belong to the orders-api project and lie within the Spring Boot application's component scan scope.

~~~java
package com.example.orders;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class HttpClientConfiguration {

    @Bean
    @LoadBalanced
    public WebClient.Builder serviceWebClientBuilder() {
        return WebClient.builder();
    }
}
~~~

@LoadBalanced marks the builder for integration so instances are selected when calling by service name. A LoadBalancer implementation must be on the classpath. This annotation does not mean “create another Kubernetes Service.” [WebClient with Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html#webclinet-loadbalancer-client).

This is the minimal configuration for the lesson. In applications requiring observability or Spring Boot WebClient customizations, apply the appropriate customizers for your version; do not assume every customization of Boot's auto-configured builder automatically appears on a builder created via the static method.

### 8.2. Calling a service ID

~~~java
package com.example.orders;

import java.time.Duration;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Component
public class InventoryGateway {

    private final WebClient webClient;

    public InventoryGateway(@LoadBalanced WebClient.Builder builder) {
        this.webClient = builder.clone().build();
    }

    public Mono<String> findHandlingInstance() {
        return webClient.get()
                .uri("http://inventory-api/internal/identity")
                .retrieve()
                .bodyToMono(String.class)
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

The logical host is inventory-api. LoadBalancer uses that service ID to obtain the candidate list and substitute the selected target. Business code does not manually pick the first element from DiscoveryClient.

The gateway holds a built WebClient instead of constructing a new HTTP client per request. The builder is cloned before use to avoid mutating shared configuration if the gateway later needs additional options.

The three-second timeout is an illustrative limit for the reactive chain placed above it. It does not replace configuring connect timeout, response timeout, and the overall system time budget. [WebClient and HTTP connector](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html), [Mono API](https://docs.spring.io/projectreactor/reactor-core/docs/current/api/reactor/core/publisher/Mono.html).

Do not call block() inside a WebFlux controller to wait for the result. Keep the Mono return type so the framework manages subscription and asynchronous chain execution.

### 8.3. Test endpoint on the caller

~~~java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@RestController
public class InventoryDemoController {

    private final InventoryGateway inventoryGateway;

    public InventoryDemoController(InventoryGateway inventoryGateway) {
        this.inventoryGateway = inventoryGateway;
    }

    @GetMapping("/demo/inventory-instance")
    public Mono<String> inventoryInstance() {
        return inventoryGateway.findHandlingInstance();
    }
}
~~~

This endpoint gives the lab an end-to-end call path:

~~~text
Tester
  -> orders-api /demo/inventory-instance
  -> LoadBalancer-enabled WebClient
  -> inventory-api /internal/identity
  -> handling Pod name
~~~

In a real application, the gateway calls business APIs and returns appropriate DTOs. The illustrative endpoint is not a default feature of Spring Cloud Kubernetes.

### 8.4. Avoiding confusion between a regular HTTP client and a LoadBalancer-enabled client

The following statement creates a regular client:

~~~java
WebClient directClient = WebClient.create();
~~~

If this client is used to call the short name inventory-api inside the cluster, the request may still succeed via Kubernetes DNS. That result does not verify that @LoadBalanced is working.

Conversely, using a LoadBalancer-enabled client to call an external hostname such as api.partner.example may cause that name to be interpreted as a service ID to discover. When an application makes both internal service calls and external URL calls, create and inject clients with explicit purposes.

## 9. Attaching the right ServiceAccount when deploying the caller

A minimal Deployment for orders-api:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-discovery-reader
      automountServiceAccountToken: true
      containers:
        - name: orders-api
          image: registry.example.invalid/learning/orders-api:REPLACE_WITH_BUILT_TAG
          ports:
            - name: http
              containerPort: 8080
~~~

Replace the placeholder image with an image containing the caller's code and configuration. This Deployment focuses on identity and ports; probes, resources, and other operational requirements should be added according to the deployed application.

If you only create the RoleBinding while the Pod still uses the default ServiceAccount, orders-discovery-reader's permissions are not transferred to the Pod automatically.

Network paths must exist simultaneously:

- From the caller to the Kubernetes API so discovery can synchronize data.
- From the caller to inventory-api endpoint addresses to send business requests.

Being able to read the Kubernetes API does not mean NetworkPolicy allows calling every Pod. A Forbidden error and a connection timeout must be diagnosed at two different layers.

## 10. Verifying from source data to live requests

The commands below are for learners to run in an authorized lab cluster. They are not pre-executed outputs.

### 10.1. Checking the backend and Service

~~~powershell
kubectl -n shop-demo rollout status deployment/inventory-api
kubectl -n shop-demo get pods -l app=inventory-api -o wide
kubectl -n shop-demo get service inventory-api
kubectl -n shop-demo get endpointslices -l kubernetes.io/service-name=inventory-api -o yaml
~~~

Cross-check endpoint addresses, port 8080, and ready status. Do not just count desired replicas in the Deployment: desired Pod count does not guarantee an equal number of ready endpoints.

If there are no endpoints, check the Service selector and Pod labels before changing the LoadBalancer algorithm.

### 10.2. Checking permissions under the caller's identity

~~~powershell
$callerIdentity = "system:serviceaccount:shop-demo:orders-discovery-reader"

kubectl auth can-i list services -n shop-demo --as=$callerIdentity
kubectl auth can-i watch pods -n shop-demo --as=$callerIdentity
kubectl auth can-i list endpointslices.discovery.k8s.io -n shop-demo --as=$callerIdentity
kubectl auth can-i watch endpointslices.discovery.k8s.io -n shop-demo --as=$callerIdentity
kubectl auth can-i list secrets -n shop-demo --as=$callerIdentity
~~~

The granted read permissions should be allowed; reading Secrets is expected to be denied unless the identity receives additional permissions elsewhere. The person running --as must have appropriate impersonation rights. Checking with an admin account without specifying the caller identity does not prove the Pod has sufficient permissions.

### 10.3. Observing ServiceInstance from inside the application

When diagnosing, an internal check like the following can be used in a context permitted to call DiscoveryClient:

~~~java
List<ServiceInstance> instances =
        discoveryClient.getInstances("inventory-api");

for (ServiceInstance instance : instances) {
    System.out.printf("service=%s host=%s port=%d secure=%s%n",
            instance.getServiceId(),
            instance.getHost(),
            instance.getPort(),
            instance.isSecure());
}
~~~

The snippet requires org.springframework.cloud.client.ServiceInstance, org.springframework.cloud.client.discovery.DiscoveryClient, and java.util.List, with DiscoveryClient injected into the diagnostic component.

This is a blocking diagnostic check; do not insert it into every request on the WebFlux event loop. Only use it within an appropriate operational scope, and do not expose a public API returning all discovery metadata.

The expectation for the example is to see the instance addresses of inventory-api and the matching endpoint port. If the list is empty or the port is wrong, fix the discovery source before blaming round-robin selection.

### 10.4. Sending multiple requests through the caller

Open a temporary port forward to the caller Deployment:

~~~powershell
kubectl -n shop-demo port-forward deployment/orders-api 18080:8080
~~~

In another terminal:

~~~powershell
$observedPods = 1..12 | ForEach-Object {
    Invoke-RestMethod -Uri "http://localhost:18080/demo/inventory-instance"
}
$observedPods
$observedPods | Group-Object | Select-Object Name, Count
~~~

When all three backends are healthy and present in the candidate list, the output can show the names of all three Pods. Do not use a handful of requests to claim the ratio is always strictly one-third.

Results should be analyzed alongside these factors:

- How many eligible instances existed at the time of the call?
- Did the requests pass through the same caller?
- Were there retries, filters, algorithm customizations, or list changes?
- Does the backend return the actual identifier of the handling Pod?
- Is the HTTP client in the gateway truly the integrated client?

In this lesson, port-forward pins testing to one caller Pod. It helps observe a single client-side selection flow; do not use its results to extrapolate the full behavior of multiple caller replicas in production.

## 11. Pod changes, readiness, and cache

Suppose an inventory-api Pod stops being ready. The update chain may pass through:

~~~text
Application state / readiness
  -> Pod and endpoint state in Kubernetes
  -> DiscoveryClient receives or syncs the change
  -> active supplier / cache
  -> candidate list for the next selection
~~~

Do not treat this update as instantaneous. During the transition window, the caller may still hold an old address or an in-flight request may fail.

In a lab environment, you can adjust the replica count in a controlled manner while simultaneously observing EndpointSlice, discovery data, and HTTP results. Record the timestamp when each layer changes instead of looking only at the last successful call.

Readiness helps determine suitable endpoints for traffic, but does not guarantee every business operation will succeed. A ready Pod can still return errors due to data, dependencies, or load. Handling those scenarios requires proper timeouts, load limits, and recovery policies, not just an instance selector.

If using a health-check supplier or custom cache layers, understand the order of application and list-retention behavior of each layer before adding them. When the basic integration already works properly, there is no need to add active health-check mechanisms just to complicate the example.

## 12. LoadBalancer does not solve timeouts and retries by itself

LoadBalancer answers the question “which candidate should receive this call.” It does not know on its own when repeating a business operation is safe.

Examples:

- A GET retrieving inventory info can have a bounded retry policy on transient errors.
- A POST deducting stock may already have been executed by the backend even if the caller did not receive a response.
- Resending the POST to another Pod can execute the operation a second time without an idempotency mechanism.

Do not add unbounded retries to mask an incorrect instance list. When enabling retries at one or more layers, define the retry count, retry conditions, retry target, and total time budget. Do not assume every retry automatically picks a different Pod.

In reactive chains, the placement of timeout and retry in the pipeline affects total wait time. Per-attempt timeout and overall operation limit are two distinct decisions. Check actual library behavior and configuration.

Similarly, circuit breakers, concurrency limits, and error handling are separate capabilities. The presence of Spring Cloud LoadBalancer does not mean they are enabled for every request.

## 13. Layer-by-layer diagnosis

| Symptom | Layer to inspect first | Data to cross-check |
| --- | --- | --- |
| No candidates for inventory-api | Discovery | Service existence, namespace, permissions, ready endpoints |
| Forbidden from Kubernetes API | Identity and RBAC | Actual ServiceAccount, verb, resource, API group |
| List has instances but connection refused | Port or target app | Endpoint port, listening port, process status |
| Connection timeout to Pod IP | Network | Routing, NetworkPolicy, addresses reachable by caller |
| TLS error after selecting instance | Protocol and TLS verification | secure, scheme, certificate, and verified hostname |
| Short name works but app-side balancing unproven | HTTP client integration | Injected bean, LoadBalancer filter, selected instance |
| Only one Pod handles requests | List and selection policy | Number of ready endpoints, algorithm, multiple routing layers |
| Still calling old endpoint after rollout | Sync and cache | Source change timing, discovery and LoadBalancer caches |
| Same Service name across namespaces | Discovery scope | Namespace list and service ID conventions |
| ConfigMap changed but behavior unchanged | Effective configuration | How app reloads config and bean lifecycle |

For name resolution errors, observe the actual hostname being resolved and the selected instance. Missing the LoadBalancer filter is one possibility, though not the sole cause of every DNS error.

Do not enable all-namespaces to fix a wrong service name. A broader scope can pull identically named Services or out-of-scope Services into the lookup list.

Do not dump all metadata into logs to diagnose a wrong port. Minimal useful info typically includes service ID, host, port, request status, and a correlation ID within permitted operational boundaries.

## 14. When is this integration complete?

Integration meets its goal when you can trace a request from start to finish:

1. Business code calls inventory-api using a service ID.
2. WebClient actually has Spring Cloud LoadBalancer support.
3. Supplier retrieves data from the chosen Kubernetes DiscoveryClient.
4. Discovery reads only authorized namespaces and resources.
5. ServiceInstance points to the correct endpoint and business port.
6. The caller can connect to that endpoint.
7. Verification results show eligible instances can receive requests.
8. Pod changes are reflected through the observed synchronization process.
9. Timeouts and error handling match the type of operation being called.

ConfigMap and Secret can supply part of the application configuration, and Configuration Watcher can participate in a separately designed configuration update flow. They do not replace discovery, instance selection, or safe retry policies.

The value of the integration lies in an explainable, verifiable flow: a service ID enters the HTTP client, an instance list enters LoadBalancer, and a valid address is chosen for the call. Keep additional features only when they serve a specific requirement of the deployed application.
