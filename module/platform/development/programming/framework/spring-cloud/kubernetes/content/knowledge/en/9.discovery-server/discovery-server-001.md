# Purpose of Spring Cloud Kubernetes Discovery Server

> Chapter: Discovery Server  
> Module: SPRING_CLOUD_KUBERNETES

Spring Cloud Kubernetes Discovery Server provides an HTTP interface for applications to retrieve service information in Kubernetes. Spring applications can use the HTTP DiscoveryClient to receive data from this interface, instead of directly integrating a Kubernetes client into their service discovery path. The source data still resides in Kubernetes; Discovery Server is responsible for reading and representing that data for callers. See [Spring's Discovery Server documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

The architectural goal is to centralize access to the Kubernetes catalog in a component with appropriate permissions, while business code continues to use the `DiscoveryClient` abstraction. In return, the system must operate an additional HTTP service and control the access path to it.

This lesson uses the scenario where `orders` needs to discover `catalog` in the `shop` namespace. The addresses, responses, and configurations below are design examples; they are not the results of running on a specific cluster.

## 1. Learning Outcomes

After this lesson, you can:

- Explain why an application needs an instance list even though Kubernetes already has Services and DNS.
- Draw the path for retrieving discovery information and the path for calling business APIs.
- Identify which component holds the permission to read the Kubernetes API.
- Distinguish between Discovery Server, DiscoveryClient, and Spring Cloud LoadBalancer.
- Recognize the conditions for an out-of-cluster caller to use the returned addresses.
- Decide when adding Discovery Server is beneficial for real-world requirements.

Learners should be familiar with Service, Pod, namespace, and the meaning of a `ServiceInstance`: an object describing the location and metadata of a service instance.

## 2. Starting Problem: Need a Service Name or Need an Instance List?

Suppose `catalog` has three Pods. After a rollout, old Pods are replaced with new Pods, along with new IP addresses. Hardcoding the three IPs in the configuration of `orders` forces the operations team to update the caller according to the backend lifecycle.

A Kubernetes Service creates a stable access point in front of the selected Pods. The related endpoint resources are updated when the backend set changes. This is the basis for applications to avoid depending on the lifecycle of individual Pods. See [Service in Kubernetes](https://kubernetes.io/docs/concepts/services-networking/service/).

There are two different needs:

| Need of orders | Information required | Potentially suitable approach |
| --- | --- | --- |
| Call the catalog API via a stable address | Service name and exposed port | Kubernetes Service and DNS |
| Choose a catalog instance itself | List of host, port, and metadata | DiscoveryClient with an instance selection mechanism |
| Display the internal service catalog for a tool | Service names and visible instances | A scoped discovery API |
| Call catalog from a system outside the cluster | Addresses reachable from the external network | Design appropriate connectivity or ingress, then consider discovery |

With a regular Service, a name like `catalog.shop.svc.cluster.local` resolves to a ClusterIP. A headless Service has a different DNS response behavior and can return backend IPs. The `cluster.local` suffix in this lesson is a lab assumption; an actual cluster may use a different domain. See [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

If the requirement is simply sending HTTP requests to a stable Service name, evaluate first what benefit application-level discovery brings. Adding a server needs to be tied to a concrete need, such as providing an instance list for Spring Cloud or centralizing permissions to read the service catalog.

## 3. Where Does Discovery Server Sit in the Architecture?

The overall flow can be represented as follows:

```mermaid
flowchart LR
    O["orders: HTTP DiscoveryClient"] -->|"Look up instances"| D["Discovery Server"]
    D -->|"Read and watch authorized resources"| K["Kubernetes API"]
    D -->|"Return host, port, metadata"| O
    O -->|"Call business API"| C["catalog backend"]
```

Two types of exchanges need to be observed separately:

1. **Discovery exchange:** `orders` queries the service information provider to find out which instances are available to use.
2. **Business exchange:** `orders` sends a request to fetch products to a selected backend address.

Discovery Server provides data for the first step. In this model, the product request travels from the caller to the backend. When designing retries, timeouts, and monitoring, place them on the appropriate exchange path.

An example transaction may proceed in the following sequence:

```mermaid
sequenceDiagram
    participant O as orders
    participant D as Discovery Server
    participant K as Kubernetes API
    participant C as catalog instance

    D->>K: Synchronize information within allowed scope
    K-->>D: Service and endpoint data
    O->>D: GET /apps/catalog
    D-->>O: List of catalog instances
    Note over O: Caller or LoadBalancer selects an instance
    O->>C: GET /products/42
    C-->>O: Product data
```

The diagram describes logical relationships. It does not mean that every time `GET /apps/catalog` is received, the server must re-list all resources from the API server. How synchronization, caching, and change watching work depends on the version, configuration, and deployment.

### 3.1. Data Originates from Kubernetes

In the example, the deployment team creates the `catalog` workload, the Service, and related configurations. Kubernetes manages the endpoint information for that workload; Discovery Server reads data within its scope.

Therefore, an application starting up successfully is not enough to prove it will appear in discovery results. You need to check the Service, selector, namespace, endpoints, readiness, and discovery filters.

This also explains the difference from a self-registration registry model: registration configurations meant for Eureka cannot be used as-is to explain the behavior of Spring Cloud Kubernetes Discovery Server. When choosing a solution, start from the actual data source and discovery contract.

## 4. Three Components with Different Responsibilities

| Component | Primary responsibility in this lesson | Example input or result |
| --- | --- | --- |
| Discovery Server | Expose Kubernetes information over HTTP | API returning the list of catalog instances |
| HTTP DiscoveryClient | Provide the discovery abstraction in a Spring application | `getInstances("catalog")` |
| Spring Cloud LoadBalancer | Select an instance for a single call | Pick an address from the provided list |

Spring Cloud LoadBalancer can use a `DiscoveryClient` on the classpath as the data source for the instance list. Configuring an HTTP client integrated with LoadBalancer is a separate step. See [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

From this follow three practical consequences:

- Being able to read the instance list does not prove that a business call will succeed.
- Having a `DiscoveryClient` bean is not enough for an arbitrary HTTP client to understand every logical service name automatically.
- The instance selection algorithm, retry policy, and timeouts must be defined in the components making the call.

For example, code that simply picks the first element of `getInstances("catalog")` can be used for observation. If that same approach is put directly into the product call path, the application is imposing its own selection policy. Deploying Discovery Server does not replace this decision.

## 5. Value of Centralizing the Kubernetes Access Path

Spring Cloud Kubernetes offers client options that access Kubernetes directly and an HTTP option used with Discovery Server. The starter for the HTTP option is `spring-cloud-starter-kubernetes-discoveryclient`. See [supported DiscoveryClient types](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Comparing the two designs specifically for the discovery function:

| Design point | Direct Kubernetes-reading client | Client using Discovery Server |
| --- | --- | --- |
| Path to retrieve instance list | Caller to Kubernetes API | Caller to HTTP server; server to Kubernetes API |
| Where discovery resource read permissions live | Callers need corresponding permissions | Server needs permissions; caller needs access to the HTTP interface per design |
| Kubernetes integration on caller | A suitable Kubernetes client | HTTP DiscoveryClient |
| Additional component to operate | No separate intermediate discovery server | Has the Discovery Server service |
| Incidents to diagnose | Caller, API server, permissions, and data | Also network path and health of the HTTP server |

This is an analysis of two architectural flows, not performance benchmark results. For example, if 40 caller replicas all need to read the catalog, a dedicated group of server instances can help the operations team consolidate where Kubernetes permissions are granted and standardize access configuration.

However, the actual load reduction also depends on the number of server replicas, how resources are watched, the number of namespaces, how frequently callers query the catalog, and caching layers. You cannot deduce a request reduction ratio solely from the number of callers.

### 5.1. Permission Conditions Still Need to Be Separated Clearly

Kubernetes RBAC decides which resources the server is allowed to read. The HTTP API protection policy decides which callers are allowed to receive the information published by the server. These are two boundaries that must be designed independently.

For example, the server having permission to read the catalog in `shop` does not mean Kubernetes automatically applies each caller's RoleBinding to the `/apps` response. If data isolation between user groups is needed, define appropriate authentication, authorization mechanisms, or deploy servers with separate scopes.

You also need to consider other functions of `orders`. If the application also reads ConfigMaps directly via the Kubernetes API, it still needs permissions for that configuration function, even though the discovery path has moved to HTTP.

## 6. Which Side Do Namespace Scope and RBAC Belong On?

In the HTTP discovery model, search scope configuration such as namespace must be placed on the Discovery Server side. Callers use a URL to reach the server and receive data within the scope the server provides. Setting a namespace on the HTTP client does not automatically expand the set of resources the server sees. This behavior is stated in the [DiscoveryClient scope guide](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The useful dataset can be viewed as the intersection of:

```text
Scope the server is configured to search
    ∩ Resources Kubernetes allows the server to read
    ∩ Resources satisfying discovery conditions
```

This expression is an interpretive aid for design analysis. It does not dictate which implementation turns a resource read error into an empty list versus an exception; you need to observe the logs and behavior of the running version.

Discovery Server uses read permissions such as `get`, `list`, `watch` on the resources required for discovery. The exact list of resources must match the version and endpoint mode in use. An implementation reading `Endpoints` and an implementation reading `EndpointSlice` cannot be granted permissions by assuming the two resources are identical.

In RBAC, a Role limits permissions within a single namespace; a RoleBinding binds permissions to a subject such as a ServiceAccount. For requirements spanning multiple namespaces, bindings can be designed per namespace or with a broader scope when genuinely needed. See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Example authorization decisions for the lab:

| Question | Illustrative decision |
| --- | --- |
| Where does the server read the catalog? | The shop namespace |
| What identity reads the API? | A dedicated ServiceAccount for the server |
| Does the server need to modify Deployments? | The lab's discovery requirement is read-only |
| Does orders need to list Pods just for discovery? | The HTTP path does not require orders to list Pods itself |
| Is permission to read Secrets needed to know the catalog address? | The lab does not need that permission for the discovery function |

These decisions must be translated into appropriate manifests during deployment. This lesson focuses on the rationale and responsibility boundaries of the server; it does not assume a single RBAC manifest fits every version.

## 7. What Information Does the HTTP Interface Provide?

The discovery paths described in Spring's documentation include:

| Request | Data queried |
| --- | --- |
| `GET /apps` | Service catalog along with instance information |
| `GET /apps/{name}` | Instances of a single service |
| `GET /app/{name}/{instanceid}` | A specific instance |

Note that the third path uses singular `app`. See [Discovery Server endpoints](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html#_endpoints).

An illustrative response from `GET /apps/catalog`:

```json
[
  {
    "instanceId": "catalog-example-a",
    "serviceId": "catalog",
    "host": "10.42.2.31",
    "port": 8080,
    "uri": "http://10.42.2.31:8080",
    "secure": false,
    "metadata": {
      "app": "catalog"
    },
    "namespace": "shop",
    "scheme": "http"
  }
]
```

The value `catalog-example-a` is placeholder data for reading the example. Do not write business code assuming that real instance IDs always follow this format or always match Pod names.

From the response above, an operator can ask these questions:

- Is the address `10.42.2.31` routable from the caller's network?
- Is the backend process listening on 8080?
- Is the caller allowed to connect to that port?
- Does the described protocol match the backend?
- Is this instance still valid at the time the business request is sent?

These are connectivity and operational questions. Receiving a valid JSON response only completes the information-gathering step.

## 8. Example Integrating a Spring Caller

### 8.1. Example Assumptions

The example assumes the following conditions:

- Discovery Server is already deployed in the `shop` namespace.
- A Kubernetes Service named `kubernetes-discovery` exposes the server on port 80.
- The server has permissions and configuration to discover `catalog` in `shop`.
- `orders` runs inside the cluster and can reach the server's Service.
- The project manages Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions using compatible BOMs.

This lesson does not choose a default image tag for every project. When deploying, use compatible server and HTTP client versions; Spring's guide recommends aligning versions on both sides in the [HTTP discovery section](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 8.2. Dependency on the orders Side

Dependency for the HTTP discovery path:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
```

This snippet belongs in the dependencies section of a project with appropriate version management. To use the controller below, the project also needs corresponding Spring MVC support. The example only illustrates a single HTTP discovery path; when a project has multiple discovery mechanisms, clearly identify which bean and integration order are actually being used.

### 8.3. Server URL

Illustrative configuration in `application.yml` of `orders`:

```yaml
spring:
  application:
    name: orders
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: http://kubernetes-discovery.shop.svc.cluster.local:80
```

The property `spring.cloud.kubernetes.discovery.discovery-server-url` points to the base address of Discovery Server. The property list is documented in the [Spring Cloud Kubernetes configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

In the example, the URL uses the server's Service name and Service port 80. It is not the URL of `catalog`, nor does it point to the Kubernetes API server. A different Service name or port in a real environment must be reflected in this value.

To clearly enable discovery usage in the example code:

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

### 8.4. Observing Results via the DiscoveryClient Abstraction

The following controller uses Java 17 or higher and Spring MVC:

```java
package example.orders;

import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DiscoveryLabController {

    private final DiscoveryClient discoveryClient;

    public DiscoveryLabController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/lab/discovery/catalog")
    public List<InstanceView> catalogInstances() {
        return discoveryClient.getInstances("catalog").stream()
                .map(instance -> new InstanceView(
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.getUri().toString(),
                        instance.isSecure()))
                .toList();
    }

    public record InstanceView(
            String serviceId,
            String host,
            int port,
            String uri,
            boolean secure) {
    }
}
```

This path is for lab observation. If kept in a production-deployed application, restrict access because the returned data contains internal addresses.

The controller code only queries the list and maps the fields to inspect into a DTO. It does not call the product API, select an instance, or implement retries. Thanks to that boundary, learners can verify separately whether the discovery step returns the right information before adding the business call path.

## 9. Minimal Observation to Understand the Server's Role

The commands below are for PowerShell and assume the conditions in section 8 have been prepared. They are practice instructions, not confirmation that the current environment already has those resources.

### 9.1. Check That the Server Is Exposed

```powershell
kubectl -n shop get service kubernetes-discovery
kubectl -n shop get pods -l app=kubernetes-discovery
```

The selector in the second command is an assumed lab label. If the actual Deployment uses a different label, change the selector to observe the right Pods.

Next, open a terminal to forward the port:

```powershell
kubectl -n shop port-forward service/kubernetes-discovery 18761:80
```

Keep that terminal running, then use another terminal:

```powershell
curl.exe --fail http://127.0.0.1:18761/apps
curl.exe --fail http://127.0.0.1:18761/apps/catalog
```

Observe two things: whether the catalog contains the expected service, and whether the host/port set for `catalog` itself makes sense. If the request fails, record the HTTP error or connection error; do not immediately conclude that the backend does not exist.

Port-forward here creates an access path to Discovery Server to inspect the API. It does not create a route from your local machine to every Pod address in the response.

### 9.2. Cross-Check Against Kubernetes Resources

```powershell
kubectl -n shop get service catalog -o yaml
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -o yaml
```

An EndpointSlice contains endpoint addresses, ports, and conditions; Kubernetes controllers typically manage this data per Service. See [Kubernetes EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Inspecting EndpointSlice is useful for cross-checking the backend, but does not prove the running Discovery Server version uses that exact API as its read source. If the deployment uses the `Endpoints` resource, also inspect the corresponding resource:

```powershell
kubectl -n shop get endpoints catalog -o yaml
```

When cross-checking, avoid expecting the backend port to always equal the Service port. For example, a Service exposes 80 while targeting a process on 8080; a result pointing directly to the backend may need 8080. Verify the host/port pair together, rather than changing the port number alone by guesswork.

### 9.3. Cross-Check from Inside orders

After the discovery server API returns reasonable data, call the lab endpoint `/lab/discovery/catalog` on the `orders` application through the access path prepared for the lab.

There are three distinct observation layers to record:

| Observation layer | Question answered |
| --- | --- |
| Direct server API | Which instances is the server currently publishing? |
| orders lab endpoint | What data is DiscoveryClient inside the caller receiving? |
| Business call from orders | Are connectivity to the backend and the product API working? |

If the first layer is right and the second layer is wrong, focus on checking the URL, dependency, effective configuration, and client/server compatibility. If the first two layers are right but the business call fails, check the backend, network, protocol, and call policy.

## 10. Out-of-Cluster Callers: Distinguishing Knowing an Address from Reaching It

Consider a development machine that receives:

```text
host = 10.42.2.31
port = 8080
```

That machine may reach the discovery API through a VPN or a configured access point. Even so, its network may still lack a route to the Pod CIDR. A correct HTTP client configuration still does not solve this network gap.

From the architectural flow, two independent requirements follow:

1. The caller can reach the discovery endpoint to fetch the list.
2. The caller can reach the business address it will use.

Examples of design options to evaluate:

| Scenario | Consideration |
| --- | --- |
| Internal tool needs to call individual Pods directly | Network connectivity with routes to Pods plus appropriate access policies |
| External application only needs a stable API | Gateway, Ingress, or a suitable service exposure point |
| Development machine only needs to view the catalog | Port-forward or a restricted access path to the discovery API |
| Need to discover services across multiple clusters | Design data scope, identity, and inter-network connectivity |

The options in the table are architectural analysis for illustrative scenarios. Deploying Discovery Server does not automatically set up VPNs, cross-cluster DNS, routes, or business request forwarding mechanisms.

Information security also matters: the catalog can reveal service names, internal addresses, and metadata. When exposing the API to another network domain, decide who is allowed to view which data before opening broader access.

## 11. Data Updates and Health Status

An update chain may include:

```text
Pod status changes
    → endpoint resource is updated
    → server-side discovery data changes
    → caller observes new data
    → next instance selection uses updated data
```

This is a logical chain for locating update delays. Observation timing at each step can differ, especially when asynchronous watching or caching is involved.

Readiness indicates a container is ready to receive traffic according to configured checks. Liveness serves to detect states requiring a container restart; startup probes assist during startup. See [probe types in Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

For this lesson's architecture, distinguish between:

- Health of the `catalog` Pod.
- Discovery Server's ability to read and update Kubernetes data.
- `orders`'s ability to retrieve the list from the server.
- The caller's ability to successfully execute the product request.

For example, the server may still return HTTP success while the caller repeatedly fails to connect to a backend. Cross-check data age, endpoint status, and network errors, instead of inferring that HTTP success from the server proves the entire chain is healthy.

### 11.1. Design Test Scenario When the Server Is Disrupted

Suppose `orders` has received an instance list, then temporarily loses connection to Discovery Server. The deployment team needs to determine beforehand:

- Should the stale list be kept or an error returned at the discovery layer?
- If cached, how long is the data used?
- How is a backend whose IP changed during the outage handled?
- How will timed-out calls affect `orders` response time?
- Will the retry mechanism cause a synchronized load spike when the server recovers?

These are test questions for a specific system. This lesson does not assume a default fallback policy applying to every HTTP client version or every LoadBalancer configuration.

## 12. How Does Discovery Server Relate to Application Configuration?

Within the SPRING_CLOUD_KUBERNETES module, discovery and configuration both use platform information but answer different questions.

For example, the Discovery Server URL can be managed as a deployment configuration value. If that value is placed in a ConfigMap, determine whether the application receives it via environment variables, mounted files, or the active Spring configuration loading mechanism. Editing the configuration object alone is not enough to conclude the HTTP client bean has applied the new URL; check the reload or rollout mechanism as designed.

Secrets serve sensitive data when the system has authentication needs. Ordinary Service names and internal URLs should be classified per system policy; they do not by themselves create a need to grant read access to all Secrets for discovery.

Configuration Watcher belongs to the flow of watching and reacting to configuration changes. When building a system, define application configuration update requirements separately from instance list update requirements. Choosing Discovery Server should be evaluated based on the service discovery needs in this lesson.

## 13. When Should You Choose Discovery Server?

| Practical condition | Evaluation for the HTTP discovery approach |
| --- | --- |
| Spring caller already needs the DiscoveryClient abstraction and instance list | Solid basis to use it |
| Want to centralize Kubernetes catalog read permissions in one component group | Advantageous for permission organization if the HTTP API is properly protected |
| A tool needs to read discovery data over HTTP | May fit after reviewing the API contract and access scope |
| Only need to call a Service via DNS | Must prove additional benefit before adding a server |
| Caller cannot reach the published backends | Must solve connectivity or change the business access path |
| Team lacks capacity to operate another shared service | Operational cost must be factored into the decision |
| Multiple teams require catalog isolation | Need clear permission design and data publishing scope |

An implementation proposal can be framed with four questions:

1. What information does the caller need that the current approach does not conveniently provide?
2. Which component holds Kubernetes permissions and what discovery data is published?
3. How does the caller use the received list to call backends?
4. How does the system behave when data is stale or the server is disrupted?

If these questions cannot yet be answered, clarify the requirements before introducing Discovery Server into the application's dependency path.

## 14. Common Misconceptions When Identifying the Purpose

| Statement to verify | Understanding aligned with this lesson's architecture |
| --- | --- |
| With Kubernetes, every Spring app needs to add Discovery Server | The need for an instance list and permission organization determines whether a server is needed |
| The discovery server will forward all product APIs | Callers use discovery data to perform the business call path themselves |
| Knowing a Pod IP means the development machine can call it | Appropriate routing, network policies, and backend ports are required |
| Moving discovery to HTTP means callers have zero RBAC needs | Other Kubernetes-reading features still have their own permission requirements |
| Granting multi-namespace permissions makes the server auto-discover everything | Scope configuration and filters must also match |
| Changing namespace in the caller changes the server's scope | The Kubernetes data search scope in the HTTP model is configured at the server |
| Server returning a list means every instance serves every request well | Readiness, data freshness, networking, and business API behavior must be considered |

The value of Spring Cloud Kubernetes Discovery Server lies in delivering Kubernetes discovery data to callers through a centrally operable HTTP interface. To use it effectively, align three things properly: the data scope the server is allowed to read, how callers use the instance list, and the actual network path to the backends.
