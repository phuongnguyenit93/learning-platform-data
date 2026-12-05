# Comparing Direct Kubernetes API Access vs. via Discovery Server

> Chapter: Discovery Server — Module: SPRING_CLOUD_KUBERNETES.

When a Spring application needs to retrieve the instance list of the `inventory` service, there are two ways to organize reading Kubernetes data: the application uses a Kubernetes client to access the API server, or the application calls Spring Cloud Kubernetes Discovery Server over HTTP and receives the discovery data provided by the server.

This decision affects where credentials are placed, RBAC scope, the number of components to operate, and how incidents are handled. It does not by itself determine the path of business requests. After learning an instance's host and port, the application still needs to be able to connect to that address.

This lesson uses the scenario where `order-service` needs to discover `inventory` in the `shop` namespace. The goal is to select the right Spring Cloud Kubernetes feature for deployment, while understanding the boundaries with Kubernetes DNS, Spring Cloud LoadBalancer, and configuration features.

## 1. Distinguishing API Server, Discovery Server, and Service

These similar-sounding components perform different jobs:

| Component | Role in this lesson |
| --- | --- |
| Kubernetes API server | Provides APIs to read objects such as Service, Pod, and EndpointSlice; checks Kubernetes identity and permissions |
| Spring Cloud Kubernetes Discovery Server | Reads discovery information from Kubernetes and exposes it to applications over HTTP |
| Kubernetes Service `inventory` | Stable network representation for the backend group matching the selector and Service rules |
| Spring `DiscoveryClient` | Application abstraction used to query service names and lists of `ServiceInstance` |
| Spring Cloud LoadBalancer | Can use the instance list for target selection once integrated into an HTTP client |

Discovery Server in this lesson is a Spring Cloud Kubernetes product. The fact that it is often illustrated with port 8761 does not mean it uses Eureka's registration protocol. Kubernetes remains the source of discovery data; do not add a Eureka-style self-registration step.

According to the [Discovery Server documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html), the server provides an HTTP API for clients to retrieve service information. For example, `GET /apps/inventory` returns the list of `inventory` instances; this is a discovery API, not the warehouse's business API.

### A Simpler Option to Consider First

If the need is simply to call a Service within the cluster, the application can call:

```text
http://inventory.shop.svc.cluster.local:8080
```

The example assumes the cluster domain is `cluster.local` and the Service exposes port 8080. The Service's DNS name helps the application find the Service address without listing Pods itself. Resolution behavior differs between a regular Service and a headless Service, as described in [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

Only add DiscoveryClient when the application needs the instance list, metadata, or client-side instance selection. Only add Discovery Server when separating Kubernetes API access from applications brings clear operational value.

## 2. Option A: Each Application Accesses the Kubernetes API

The application includes a DiscoveryClient implementation based on Fabric8 or the Kubernetes Java Client. The Kubernetes client resides inside the application process and is configured to connect to the API server.

```mermaid
flowchart LR
    A["order-service + Kubernetes DiscoveryClient"] -->|"Read or watch discovery data"| K["Kubernetes API server"]
    A -->|"Business request after target selection"| I["inventory backend"]
```

High-level process:

1. The application determines the cluster, namespace, and access identity.
2. The Kubernetes client fetches or watches the resources needed for discovery, depending on implementation and configuration.
3. `DiscoveryClient` converts the data into `List<ServiceInstance>`.
4. Application code or an integrated component such as LoadBalancer selects a target and executes the request.

Do not assume that every business request always generates a request to the Kubernetes API. How caching, informers, watches, and reads are organized depends on the implementation and version. When evaluating load, measure the actual activity of the clients.

### Benefits

Applications do not depend on an additional Discovery Server service. The development team directly controls the application's discovery scope and can diagnose Kubernetes client errors directly in that process's logs.

With a small number of workloads and narrow read scope, this can be a straightforward deployment model: each application has its own ServiceAccount, clear permissions, and a single path to the API server.

### Costs

Each workload requiring discovery must have its credentials, permissions, and connection to the Kubernetes API managed. When scaling replica counts, the number of active Kubernetes clients also grows.

Changing discovery configuration or upgrading libraries may require coordination across many applications. If each team independently expands permissions or namespace scopes, management overhead increases even when business logic does not change.

## 3. Option B: Applications Access via Discovery Server

Applications use an HTTP-based DiscoveryClient. Discovery Server is the component that accesses the Kubernetes API; applications query the server to retrieve discovery data.

```mermaid
flowchart LR
    A["order-service + HTTP DiscoveryClient"] -->|"HTTP discovery"| D["Discovery Server"]
    D -->|"Read or watch resources"| K["Kubernetes API server"]
    A -->|"Business request after target selection"| I["inventory backend"]
```

This model separates two access relationships:

- `Discovery Server → Kubernetes API` relationship: requires an appropriate Kubernetes identity and permissions.
- `Application → Discovery Server` relationship: requires an address, connectivity, and access control mechanisms designed for that HTTP endpoint.

The server can serve many applications. However, a discovery response does not mean the server just performed a fresh read of the entire Kubernetes API. Data freshness must be evaluated along the actual update chain.

### Benefits

The platform team can manage permissions and Kubernetes read configuration in a dedicated component. Applications only need the discovery interface rather than carrying a Kubernetes client for this purpose.

Narrowing discovery scope or updating the component that communicates with the API server has a more centralized place to manage. This benefit is clearer when multiple applications share the same discovery scope and operational requirements.

### Costs

The system adds a Deployment, Service, compute resources, and an HTTP path to monitor. Discovery Server becomes a shared dependency: a server outage can affect multiple applications simultaneously.

The server and HTTP clients must be managed for version compatibility. Applications also need clear timeout policies and error handling when they cannot retrieve the instance list.

### Where Configuration Matters

The [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html) documentation distinguishes the direct client from the HTTP client and explicitly states that the namespace scope for HTTP discovery is configured on the server.

For example, setting `namespaces: [shop]` only in the HTTP client application does not guarantee that the server reads only the `shop` namespace. You must configure the server itself and grant corresponding permissions. Do not assume all discovery properties are forwarded over HTTP for the server to apply per request.

## 4. Comparison by Deployment Criteria

The table below is an architectural analysis for the scenario in this lesson, not a performance guarantee of a specific library version.

| Criterion | Direct API access | Via Discovery Server |
| --- | --- | --- |
| Where the Kubernetes client lives | Inside each application using discovery | Inside Discovery Server |
| Identity reading resources | ServiceAccount or credentials of each application | ServiceAccount or credentials of the server |
| Added dependency for discovery | Connection to Kubernetes API | Connection to server; server connects to Kubernetes API |
| Discovery scope management | Distributed across application configurations | Centralized at the server or server groups |
| Number of places needing discovery RBAC | Grows with the number of application identities | Can be consolidated onto the server identity |
| Operational cost of new component | No Discovery Server added | Must deploy, monitor, upgrade, and ensure availability for the server |
| Additional point of failure | No Discovery Server layer | HTTP endpoint, DNS, and server replicas |
| Blast radius of client errors | Usually tied to the failing workload | Failure of a shared server can impact many workloads |
| Metadata visibility | According to application permissions and configuration | According to data the server reads and allows callers to receive |
| Business backend access | Still must be able to connect to backends | Still must be able to connect to backends |

Reducing the number of places holding Kubernetes permissions does not automatically create per-tenant metadata authorization. A server allowed to read multiple namespaces can become an aggregation point for data from many teams. If isolation is needed, design appropriate server, namespace, network, and access control boundaries.

## 5. Placing RBAC on the Right Component

In the direct option, `order-service` needs permission to read the resources used by the discovery implementation. In the HTTP option, those permissions belong to Discovery Server if `order-service` has no other component calling the Kubernetes API.

Example discovery read permissions in the `shop` namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-reader
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "pods", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: discovery-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-reader
```

This example covers both the Endpoints and EndpointSlice paths, including reading Pods. It does not claim every discovery configuration requires all of the above permissions. When deploying, cross-check the resource paths and features actually used to narrow permissions.

According to [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/), the Role and RoleBinding above scope permissions to a namespace. When reading multiple namespaces, arrange corresponding bindings or use an appropriate authorization mechanism; do not switch to cluster-wide permissions just to make errors go away.

Attach the ServiceAccount according to the chosen option:

| Practice option | Pod assigned `serviceAccountName: discovery-reader` |
| --- | --- |
| A — direct | Pod of `order-service` |
| B — HTTP | Pod of Discovery Server |

These two rows are two alternative choices for the hands-on exercise. In a real system, use names and identities that clearly reflect each workload; avoid sharing one ServiceAccount across applications that do not need shared permissions.

Permissions to read ConfigMaps or Secrets are not part of the discovery needs in this example. If the application still uses them via the Kubernetes API, that is a separate requirement and permission set to evaluate before removing credentials from the application.

### Checking Permissions Using the Intended Identity

An operator with appropriate impersonation permissions can run the following illustrative commands:

```bash
kubectl auth can-i list services   --namespace shop   --as system:serviceaccount:shop:discovery-reader

kubectl auth can-i watch endpointslices.discovery.k8s.io   --namespace shop   --as system:serviceaccount:shop:discovery-reader
```

A `yes` result only confirms the corresponding permission check. It does not prove the application is using the right ServiceAccount, that network connectivity is open, or that discovery data is ready.

## 6. Sample Configurations for Both Options

The snippets below are for a Spring Boot project already managed with a compatible Spring Cloud BOM. Choose versions according to your project's dependency set and consult documentation for the same version branch; do not copy an old image tag just because it appears in an example.

### 6.1. Direct API Access Client

Choose a Kubernetes client implementation. For example, Fabric8:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
</dependency>
```

Configuration of `order-service`:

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
        primary-port-name: http
```

The application Pod in the cluster needs an identity granted permissions as in section 5. Do not embed Kubernetes tokens in source code or sample configurations.

The example explicitly chooses EndpointSlice. A Service's endpoint data is split into EndpointSlice objects; inspect all relevant slices rather than treating a single slice as the entire backend. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/). The discovery implementation handles converting this data into instances.

### 6.2. HTTP Access Client

Replace the direct starter with the HTTP discovery starter:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
```

Configuration of `order-service`:

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: http://discovery-server.shop.svc.cluster.local:8761
```

`discovery-server-url` is a property documented in [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). The URL must point to the actual Discovery Server Service or endpoint, matching the deployed scheme and port.

Do not keep both starters expecting the framework to automatically pick the right option. Control dependencies and configuration so you know which implementation is providing `DiscoveryClient`.

### 6.3. Discovery Server Side

Assume a compatible Discovery Server image and server Deployment already exist. The snippet below is **part of a Pod template**, not a standalone manifest; merge it into the existing container named `discovery-server`:

```yaml
spec:
  template:
    spec:
      serviceAccountName: discovery-reader
      containers:
        - name: discovery-server
          env:
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: shop
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALLNAMESPACES
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_USEENDPOINTSLICES
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_PRIMARYPORTNAME
              value: http
```

This Deployment runs in the `shop` namespace to use the ServiceAccount in the same namespace. Image, selector, labels, resources, and probes must still be defined in the full Deployment.

The following Service illustrates the network contract matching the client's URL:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: discovery-server
  namespace: shop
spec:
  selector:
    app: discovery-server
  ports:
    - name: http
      port: 8761
      targetPort: 8761
  type: ClusterIP
```

The example assumes the server Pod has the label `app: discovery-server` and the container listens on port 8761. If the server uses another port, update `targetPort`; if the Service port changes, update the client URL accordingly.

If the HTTP client Pod completely lacks any need for Kubernetes credentials, you can evaluate setting `automountServiceAccountToken: false` on that Pod. This requires checking all other components in the same Pod, rather than inferring it solely from the discovery starter.

## 7. Application Code Keeps the Same Abstraction

In a project with Spring Web, discovery observation code can stay the same when swapping implementations. The main application uses `@SpringBootApplication` and `@EnableDiscoveryClient`, and the controller resides in a component-scanned package.

```java
package example.discovery;

import java.util.List;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryDiscoveryController {

    private final DiscoveryClient discoveryClient;

    public InventoryDiscoveryController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/discovery/inventory")
    public List<InstanceView> inventory() {
        return discoveryClient.getInstances("inventory").stream()
                .map(InventoryDiscoveryController::toView)
                .toList();
    }

    private static InstanceView toView(ServiceInstance instance) {
        String namespace = instance.getMetadata().get("k8s_namespace");
        return new InstanceView(
                instance.getServiceId(),
                instance.getHost(),
                instance.getPort(),
                namespace);
    }

    public record InstanceView(
            String serviceId,
            String host,
            int port,
            String namespace) {
    }
}
```

The example uses a Java version supporting records and `Stream.toList()`, such as Java 17 or higher if compatible with the selected Spring Boot version. The controller only returns fields needed for observation, without exposing all metadata.

The internal endpoint should be placed within an appropriate access scope. It helps verify which instances the application sees, but does not call the `inventory` API and does not prove the backend is serving successfully.

There are three outcomes to distinguish:

- Instance list present: the discovery layer returned information.
- Empty list: no matching instances in the current view; check the name, scope, readiness, and filter configuration.
- Exception or timeout: an error occurred while performing discovery; do not silently turn it into an empty list and hide the root cause.

If using Spring Cloud LoadBalancer, integrate it into the HTTP client separately. Simply adding the discovery starter does not make all calls using a service name automatically load-balanced across Pods.

## 8. Caching, Update Latency, and System Load

Performance comparison needs to separate three kinds of activity:

1. The Kubernetes client synchronizes resource data from the API server.
2. The application calls the discovery API or reads data from a configured cache.
3. The application sends business requests to the backend.

An architecture with fewer Kubernetes clients can still generate many HTTP requests to Discovery Server. A direct architecture can still serve many discovery queries from already-synchronized data. Therefore, do not use the business request count as a default proxy for the number of Kubernetes API reads.

### Example Client Count Estimation

Suppose there are 20 applications, each with 5 replicas:

```text
Total application Pods = 20 × 5 = 100

Direct option:
    there may be Kubernetes discovery clients in 100 Pods

HTTP option, server has 3 replicas:
    there may be Kubernetes discovery clients in 3 server Pods
    100 application Pods call HTTP discovery
```

This is an estimate of the number of processes holding a client under the example's assumptions. It does not prove API load decreases by an exact factor of 100/3: namespace count, resource types, selectors, watches, relists, startup sequences, and caching mechanisms all affect the outcome.

### Freshness Is a Property of the Entire Chain

With the HTTP model, you can picture:

```text
Backend state changes
    → Kubernetes data is updated
    → Discovery Server observes the change
    → HTTP client receives the new view
    → Application-side or LoadBalancer cache updates if present
    → Next instance selection uses new data
```

This is an analytical model; it does not assert that every deployment enables all cache layers. When measuring, count only the layers that actually exist.

For example, an old Pod is removed from endpoints, yet the application still selects it for a short interval. Determine whether stale data remains in Kubernetes, the server, the HTTP client, or the LoadBalancer supplier. Reducing a duration at a layer that is not holding stale data will not fix the cause.

## 9. Availability and Error Handling

Successful discovery and successful business requests are two different conditions. Observe them separately to avoid fixing the wrong layer.

| Scenario | Analysis with direct client | Analysis with HTTP client |
| --- | --- | --- |
| Cannot read Kubernetes API | Check credentials, RBAC, TLS, and network of application Pod | Check those factors on the server Pod |
| Cannot reach Discovery Server | Not part of this option's discovery path | Check URL, DNS, Service, replicas, and timeouts |
| Instances exist but backend call fails | Check network path, port, and backend | Also check network path, port, and backend |
| Service name exists but instance list is empty | Check selector, readiness, and discovery scope | Also check the server-side data view |
| Data stays stale after rollout | Check synchronization and active caches | Also inspect the server layer and HTTP path |
| Newly started application fails discovery | Check client initialization and data sync errors | Check whether server is ready and has data |

Do not assume caching will allow the system to keep working when the dependency loses connectivity. Whether stale data can be used, retention duration, and startup behavior must be verified against the implementation, configuration, and application requirements.

### Designing Timeouts and Retries

Discovery timeouts must fit within the time budget of the operation waiting for the result. If multiple layers retry at the same time, attempt counts can multiply and delay requests beyond expectations.

A policy can be to fail explicitly when data is unavailable, or temporarily use stale results within an accepted window. This is a design choice that must be implemented and observed; it is not an automatic fallback behavior of every DiscoveryClient.

### Multiple Server Replicas

Multiple replicas behind a Kubernetes Service avoid depending on a single server Pod, but still require monitoring:

- Are replicas properly distributed and provisioned with resources?
- Is the server ready to return useful discovery data rather than just opening its HTTP port?
- Do replicas have consistent discovery scope configuration?
- After a rollout or API disconnect, how does each replica's data converge?

Do not assume replicas share a cache or hold the exact same snapshot at every moment. When encountering inconsistent results across calls, compare data per replica.

## 10. Out-of-Cluster Applications and Security Boundaries

Discovery Server can help applications avoid directly carrying Kubernetes credentials to query discovery. However, the ability to reach the server and the ability to reach backends are two separate network problems.

For example, a laptop can reach an externally exposed Discovery Server. The server returns `10.244.2.15:8080`. If the laptop has no route to that Pod network, business requests still fail even though discovery returned a valid response.

Connectivity options such as VPNs, gateways, or an endpoint exposed for out-of-cluster clients must be designed separately. Discovery Server does not act as a proxy or translate Pod addresses into public addresses.

Regarding permissions, distinguish between:

- Kubernetes RBAC protects the server reading resource APIs.
- HTTP access control protects applications viewing data provided by the server.
- Network policies govern connectivity paths between the involved components.

Do not infer that callers only see their own namespace's data just because the server has a RoleBinding. The server typically accesses the API using its own identity; if per-caller authorization is desired, there must be an explicit supporting design.

In addition to instance addresses, labels and annotations can carry operational information. Select metadata for discovery according to actual needs, and avoid putting secrets into fields distributed to many clients.

## 11. Fair Comparison Practice Workflow

This section is a hands-on scenario for learners. Commands and deployment changes are executed in a test environment with appropriate permissions.

### Step 1: Fix the Input Data

Prepare the `inventory` Service in the `shop` namespace, with two ready Pods and the business port named `http`. Keep the selector, replica count, and port selection rules unchanged when switching options.

Inspect baseline resources:

```bash
kubectl get service inventory --namespace shop

kubectl get endpointslices --namespace shop   --selector kubernetes.io/service-name=inventory
```

EndpointSlices may have multiple objects. Cross-check addresses and readiness conditions, not just the line count of objects.

### Step 2: Observe the Direct Option

Run `order-service` with the direct starter, configured namespace, and authorized ServiceAccount. Call the internal endpoint in section 7 from a permitted location.

Record the host/port set, response times, and discovery-related logs. Do not use instance ordering as an equality criterion.

### Step 3: Switch to the HTTP Option

Deploy a server with equivalent permissions and scope; switch the application to the HTTP starter with the right URL. If the application has no other need to read the Kubernetes API, remove discovery read permissions from its identity.

Compare the visible backend set with the previous option. If they differ, check namespace, readiness, endpoint resources, primary port, and versions before concluding the implementation is buggy.

### Step 4: Observe Changes and Failures

In the test environment, sequentially vary the backend count or readiness, then simulate disconnects on each identified path. Record the timestamp of the source change and the timestamp when the application sees the updated list.

Do not sever both the discovery path and the business path simultaneously, as that makes isolating the cause difficult. With the HTTP option, monitor the application–server and server–API connections separately.

### Step 5: Decide Based on Metrics

| Metric | Question to answer |
| --- | --- |
| Discovery initialization time | Is the application ready within the deployment window? |
| Backend change propagation latency | Does it meet rollout and stale-endpoint removal requirements? |
| Discovery errors and wait times | How are users or business jobs impacted? |
| Kubernetes API load by identity | Is there a measurable benefit from consolidating clients? |
| Server CPU, memory, and traffic | Is the cost of the shared component justified? |
| Errors when calling backends | Are there connectivity issues outside discovery's scope? |

Metrics must be collected under comparable conditions. A single faster call on a laptop is not enough to decide production architecture.

## 12. Choosing an Option and Maintaining Feature Scope

Direct access may be preferred when few workloads need discovery, read permissions are narrow, and application teams already have the capability to operate Kubernetes clients. The decision makes sense if the benefit of avoiding an extra dependent service outweighs the cost of managing permissions on those workloads.

Discovery Server may be preferred when many applications share discovery needs, the platform team wants to manage API access separately, and there is sufficient capacity to operate a shared dependency. In that case, include the server in availability, monitoring, and upgrade plans alongside HTTP clients.

If teams have vastly different data scopes, evaluate multiple servers aligned to trust boundaries or keep direct clients with separate permissions. Do not open cluster-wide discovery just to use a single shared URL.

Within the scope of the Spring Cloud Kubernetes module, the following features address distinct needs:

| Feature | When it makes sense |
| --- | --- |
| Direct DiscoveryClient | Application needs to discover instances using a Kubernetes client |
| HTTP DiscoveryClient and Discovery Server | Need to offload Kubernetes API reading for discovery to a server |
| Spring Cloud LoadBalancer | Need client-side instance selection integrated into the call path |
| ConfigMap, Secret | Need to manage configuration or sensitive data via appropriate mechanisms |
| Configuration Watcher | Need a mechanism to watch configuration changes per deployment design |

Choosing Discovery Server does not automatically move ConfigMap or Secret reads to this server, nor does it replace Configuration Watcher. An application using HTTP discovery may still have other Kubernetes API needs; permission and token decisions must be based on that total set of needs.

A sufficiently concrete architectural decision should specify: which component reads the Kubernetes API, which namespaces are read, which instances clients receive, the network path to backends, the acceptable stale-data window, and behavior when the discovery dependency is unavailable.
