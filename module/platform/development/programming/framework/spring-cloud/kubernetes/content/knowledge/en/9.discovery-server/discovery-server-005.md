# Role of the HTTP Client in Retrieving Service Lists

## Purpose and Context

In the **Discovery Server** chapter of the **SPRING_CLOUD_KUBERNETES** module, the HTTP client is the component that enables an application to retrieve discovery information through an intermediate HTTP interface. The application uses that data to know which services exist and which instances each service has.

This lesson focuses on the catalog-retrieval flow, integration with Spring's `DiscoveryClient`, and what must be checked before using the results. The examples use:

- `order-service`: a Spring Boot application that needs to look up services.
- `kubernetes-discovery`: a Kubernetes Service routing requests to Discovery Server in the `platform` namespace.
- `catalog-api`: a business service in the `demo` namespace, with two HTTP instances on port `8080`.

The names, IPs, and outputs below are illustrative data. Assume these components are already deployed with appropriate network connectivity; the lesson does not require building an entire cluster.

## 1. Where Does the HTTP Client Sit in the Architecture?

There are three roles easily lumped together as "client":

| Component | Responsibility |
| --- | --- |
| Transport-level HTTP client | Sends requests, receives status/headers/body, manages connections and transport errors |
| HTTP DiscoveryClient in the application | Uses HTTP communication with Discovery Server and provides Spring's discovery interface |
| Kubernetes client on the Discovery Server side | Reads Kubernetes resources to form service and endpoint information |

Business applications can continue programming against the `DiscoveryClient` interface. The underlying retrieval mechanism is HTTP rather than each application directly holding a Kubernetes client to read the API.

~~~mermaid
sequenceDiagram
    participant App as order-service
    participant DC as HTTP DiscoveryClient
    participant Server as Discovery Server
    participant K8s as Kubernetes API
    App->>DC: getServices()
    DC->>Server: GET /apps
    Note over Server,K8s: Server reads/watches resources per configuration
    Server->>K8s: Access API using the server's identity
    K8s-->>Server: Service and endpoint data
    Server-->>DC: Service catalog JSON
    DC-->>App: List<String>
    App->>DC: getInstances("catalog-api")
    DC->>Server: GET /apps/catalog-api
    Server-->>DC: Instances JSON
    DC-->>App: List<ServiceInstance>
~~~

The diagram illustrates responsibilities and data flow; it does not promise that every HTTP request to the server triggers a fresh request to the Kubernetes API. The server can respond from already-synchronized data; the client or integration layers may also maintain caches.

Spring Cloud Kubernetes provides the `spring-cloud-starter-kubernetes-discoveryclient` starter for HTTP-based discovery with Discovery Server. The Fabric8 and Kubernetes Java Client options serve direct Kubernetes reading depending on the implementation. [Kubernetes DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html)

**The HTTP client retrieves information about targets; it does not itself execute the entire business call to those targets.**

## 2. Two Different Questions: Which Services Exist and Which Instances Exist?

Spring's interface should be read at the right data level:

~~~java
List<String> serviceIds = discoveryClient.getServices();

List<ServiceInstance> instances =
        discoveryClient.getInstances("catalog-api");
~~~

`getServices()` returns a list of service names, for example:

~~~json
["catalog-api", "payment-api"]
~~~

`getInstances("catalog-api")` returns objects describing concrete targets, for example:

~~~text
serviceId    host          port
catalog-api  10.42.1.21    8080
catalog-api  10.42.2.35    8080
~~~

A service name does not mean "there are definitely usable instances right now." A Service can exist in Kubernetes while the backend is not yet ready or is being replaced.

Nor should you use `getServices().size()` to infer the number of Pods. Two services can have very different replica counts; one service can have multiple instances.

With multi-namespace scope, Service names can collide. When targets must be distinguished, inspect the discovery scope and associated namespace data rather than assuming a short name is unique across the cluster.

## 3. What Data Does the HTTP API Carry?

Discovery Server exposes HTTP endpoints to query the catalog and instances. The wire format does not identically match the return types of `DiscoveryClient` in the application. [Discovery Server API](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html#_endpoints)

### 3.1. GET /apps: Catalog and Instance Data per Service

Example response abbreviated to one service:

~~~json
[
  {
    "name": "catalog-api",
    "serviceInstances": [
      {
        "instanceId": "catalog-instance-a",
        "serviceId": "catalog-api",
        "host": "10.42.1.21",
        "port": 8080,
        "uri": "http://10.42.1.21:8080",
        "secure": false,
        "metadata": {
          "app": "catalog-api"
        },
        "namespace": "demo",
        "scheme": "http"
      },
      {
        "instanceId": "catalog-instance-b",
        "serviceId": "catalog-api",
        "host": "10.42.2.35",
        "port": 8080,
        "uri": "http://10.42.2.35:8080",
        "secure": false,
        "metadata": {
          "app": "catalog-api"
        },
        "namespace": "demo",
        "scheme": "http"
      }
    ]
  }
]
~~~

This is an array of objects, each having `name` and `serviceInstances`. Do not decode this body directly into `List<String>` just because the `getServices()` method returns `List<String>`.

The discovery adapter layer is responsible for exposing the data through Spring's interface. If writing your own HTTP tool, understand the response schema and extract names yourself when needed.

### 3.2. GET /apps/{name}: Instances of a Single Service

~~~http
GET /apps/catalog-api HTTP/1.1
Host: kubernetes-discovery.platform.svc.cluster.local
Accept: application/json
~~~

The body is an array of instance descriptors, without the outer `name` and `serviceInstances` wrapper of the full catalog:

~~~json
[
  {
    "instanceId": "catalog-instance-a",
    "serviceId": "catalog-api",
    "host": "10.42.1.21",
    "port": 8080,
    "uri": "http://10.42.1.21:8080",
    "secure": false,
    "metadata": {},
    "namespace": "demo",
    "scheme": "http"
  }
]
~~~

This single-element array only illustrates the schema. The actual element count depends on the data the server sees and discovery policy.

### 3.3. GET /app/{name}/{instanceid}: A Specific Instance

The endpoint looking up a single instance uses the singular `/app` path:

~~~text
/app/catalog-api/catalog-instance-a
~~~

Do not guess paths by adding or removing the letter `s`. For normal Spring applications, use the discovery interface provided by the starter; the single-instance lookup endpoint is useful when exploring the API or troubleshooting.

`instanceId` in the example is an illustrative identifier. Do not infer its value from Pod names or IPs without knowing how the deployment generates identifiers.

## 4. What Tasks Must the HTTP Client Perform?

To turn a URL into a usable list, the client layer goes through multiple steps:

1. **Resolve the server URL:** with appropriate scheme, host, port, and path.
2. **Establish transport:** resolve DNS, open a connection, and perform TLS if using HTTPS.
3. **Send the HTTP request:** choose method, path, and required headers.
4. **Inspect the HTTP response:** distinguish success from authentication errors, path errors, or server-side errors.
5. **Decode the body:** parse JSON according to the schema the server actually returns.
6. **Map to discovery data:** provide service names or `ServiceInstance` objects to the application.
7. **Surface errors and observability data:** so the application knows when a request failed or data could not be decoded.

The starter performs the integration according to the corresponding library and version. The list above describes the required responsibilities, not that users must rewrite every step themselves.

An HTTP 200 response alone does not prove the list is valid. For example, a reverse proxy might return an HTML login page with status 200; the client must detect when the body does not match the expected JSON schema.

Conversely, receiving valid JSON does not prove every instance is currently accepting requests successfully. Discovery describes targets based on current data; ability to call a target still depends on network, port, TLS, and application health.

## 5. Integrating HTTP DiscoveryClient in a Spring Application

### 5.1. Dependencies

In a project already managing compatible Spring Boot/Spring Cloud versions, add the HTTP discovery starter:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
~~~

The controller example below uses Spring MVC, so the application also needs the web starter if not already present:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
~~~

Dependency versions should come from the project's version management; do not randomly combine a server tag with a client version from a different release line. When upgrading, check compatibility on both HTTP sides and across active features.

Do not add multiple discovery starters simultaneously just to "make sure a client exists." If the classpath has multiple implementations, verify which bean or composite layer actually handles the calls.

### 5.2. Discovery Server Bootstrap URL

~~~yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: http://kubernetes-discovery.platform.svc.cluster.local:80
~~~

`spring.cloud.kubernetes.discovery.discovery-server-url` is the Discovery Server URL property. [Spring Cloud Kubernetes property reference](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html)

In the example:

- `kubernetes-discovery` is the Kubernetes Service name leading to Discovery Server.
- `platform` is the server's namespace.
- `80` is the Service port the client calls.
- `demo` is the business data namespace the server will discover; it does not appear in this bootstrap URL.

The Service port can be `80` while the server container listens on `8761`. The HTTP client must use the port on the access endpoint it connects to, rather than substituting the container port into the URL.

The DNS name above is for in-cluster networking and assumes the `cluster.local` domain. If running the application outside the cluster, an appropriate reachable address is required. Furthermore, being able to reach Discovery Server does not mean being able to reach the PodIPs the server returns.

The bootstrap URL must be discoverable via an already available mechanism such as DNS or configuration. Do not design obtaining Discovery Server's address so that it depends on the very catalog not yet fetched from the server.

### 5.3. Startup Class

~~~java
package example.discovery;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

The example assumes the application runs in an environment activating Kubernetes configuration appropriate for the versions in use. If the discovery bean is not created, check dependencies, auto-configuration conditions, and environment instead of adding a URL under every property group containing the word "client".

### 5.4. Observing Data via the Spring Interface

~~~java
package example.discovery;

import java.util.List;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DiscoveryInspectionController {

    private final DiscoveryClient discoveryClient;

    public DiscoveryInspectionController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/discovery/services")
    public List<String> services() {
        return discoveryClient.getServices();
    }

    @GetMapping("/internal/discovery/instances/{serviceId}")
    public List<InstanceView> instances(
            @PathVariable("serviceId") String serviceId) {

        return discoveryClient.getInstances(serviceId).stream()
                .map(this::toView)
                .toList();
    }

    private InstanceView toView(ServiceInstance instance) {
        return new InstanceView(
                instance.getInstanceId(),
                instance.getServiceId(),
                instance.getHost(),
                instance.getPort(),
                instance.getUri().toString());
    }

    public record InstanceView(
            String instanceId,
            String serviceId,
            String host,
            int port,
            String uri) {
    }
}
~~~

The snippet uses Java 17. It calls `DiscoveryClient` and does not parse `/apps` JSON directly. Only allow access to these inspection endpoints within a practice environment or where appropriate access control is already in place.

This is a synchronous example for Spring MVC. If building a reactive application, choose an appropriate reactive interface and execution model; do not block the event loop with synchronous discovery calls.

## 6. Which Configuration Belongs to the Server, and Which Belongs to the Client?

A correct URL does not determine what data the server is allowed to see.

| Concern | Primary place handled |
| --- | --- |
| Where the application calls Discovery Server | URL configuration on the HTTP client application |
| Which namespaces the server reads | Discovery configuration on Discovery Server |
| Which resources the server may read | ServiceAccount and RBAC of Discovery Server |
| Whether unready endpoints are included in the list | Discovery policy at the component reading Kubernetes data |
| Whether the client can reach the server | DNS, network, port, TLS, and HTTP access mechanisms |
| Whether the application can call an instance | Network path and protocol from the application to the target |

Example environment variable snippet placed in the **Discovery Server** container to restrict namespaces:

~~~yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALL_NAMESPACES
    value: "false"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
    value: "demo"
~~~

This is a container configuration snippet, not a complete deployment manifest. Namespace scope for HTTP discovery must be set on the server, where the Kubernetes API is read. [Kubernetes DiscoveryClient scope configuration](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html)

The server also needs appropriate RBAC in the target namespace being read. If the server runs in `platform` but reads `demo` data, granting permissions only in `platform` does not automatically grant permission to read `demo`.

An application using only HTTP discovery does not need Kubernetes API permissions for this operation alone. That does not exempt other features if the application also directly reads ConfigMaps or Secrets.

The server's Kubernetes API permissions and HTTP call permissions to the server are two distinct layers. RBAC does not automatically become an authentication mechanism for the `/apps` endpoint. Restrict catalog access according to the deployment model, especially when responses contain internal IPs and metadata.

## 7. After Getting the List, Who Selects an Instance and Who Sends Business Requests?

Suppose HTTP DiscoveryClient has returned:

~~~text
catalog-api -> [
    http://10.42.1.21:8080,
    http://10.42.2.35:8080
]
~~~

At this point, retrieving discovery information has supplied the candidates. Calling an API still requires:

~~~text
candidate list
    -> select an instance
    -> build or adapt the business URI
    -> send request via the business HTTP client
    -> handle business response
~~~

Spring Cloud LoadBalancer can participate in instance selection when integrated and configured accordingly. Injecting `DiscoveryClient` and reading the list does not automatically create an HTTP client with load balancing enabled.

Also distinguish two independent connections:

~~~text
Discovery connection:
order-service -> kubernetes-discovery:80 -> GET /apps/catalog-api

Business connection:
order-service -> 10.42.1.21:8080 -> GET /products/42
~~~

Discovery Server does not automatically sit in the middle and forward `GET /products/42`. Therefore, proxy settings for the discovery path do not solve PodIP reachability on the business path.

Similarly, the server returning an `http://...` URI does not mean every call path should drop TLS. Scheme and port must match the instance's actual protocol.

## 8. Timeouts, Errors, and Stale Data Must Be Handled Explicitly

### 8.1. Waiting Time Limits

HTTP discovery is a network dependency. Without waiting time limits, server or network issues can make application requests hang for a long time.

When configuring the transport actually used by your starter version, consider:

| Limit | Purpose |
| --- | --- |
| Connection establishment time | Avoid waiting too long when the server is unreachable |
| Response wait time | Limit how long the server or network holds the request |
| Overall operation budget | Bound multiple attempts and delays between attempts |
| Connection and queue limits | Prevent many discovery requests from exhausting client resources |

Property names and customization points depend on the HTTP transport, starter, and version. Do not assume server-side Kubernetes client timeouts govern client-side HTTP connections from the application: those are two different network hops.

### 8.2. Do Not Turn Every Error into "No Services Available"

Distinguish between:

~~~text
A. Server responds successfully and the list is genuinely empty
B. Request fails to reach the server
C. Server returns an HTTP error
D. Body cannot be decoded according to schema
E. Application is using stale data per cache policy
~~~

Writing a wrapper like the following hides operational errors:

~~~java
try {
    return loadCatalog();
} catch (Exception error) {
    return List.of();
}
~~~

The snippet above is an anti-pattern for error handling, not code to add to an application. When every case turns into `[]`, operators cannot tell whether the cluster is truly empty or discovery has lost connectivity.

The starter's exact error behavior must be confirmed for the version in use. Observability design should preserve error causes and distinguish freshly fetched data from fallback data.

### 8.3. Bounded Retries

Catalog read requests are better suited to controlled retries on transient failures, but retries should not run indefinitely or apply identically to every error.

For example, brief connection errors may recover; a wrong URL causing 404 requires fixing configuration. If the server uses HTTP authentication and returns 401/403, increasing attempt counts is no substitute for fixing identity or access permissions.

Total retry duration must stay within the operation's time budget. If many applications retry simultaneously whenever the server slows down, the added load can make recovery harder for the server.

### 8.4. Caching and Freshness

Data passes through multiple update steps:

~~~text
Kubernetes state
    -> data synchronized by the server
    -> HTTP response
    -> client-side or consumer cache, if present
    -> list used for target selection
~~~

Do not assume every `getServices()` call guarantees the freshest cluster-wide snapshot. Nor assume the HTTP client automatically includes a cache with a fixed TTL.

If choosing to use stale data when discovery fails, establish a data age limit and observability. A deleted Pod can still linger in an old cache; a non-empty list does not mean the addresses are still usable.

## 9. Observing and Verifying Hop by Hop

The steps below are for a practice environment where the example components are already deployed.

### Step 1: Call the Server's HTTP Endpoints Directly

From a location with appropriate DNS and network path:

~~~sh
curl -i --connect-timeout 2 --max-time 5 \
  http://kubernetes-discovery.platform.svc.cluster.local:80/apps

curl -i --connect-timeout 2 --max-time 5 \
  http://kubernetes-discovery.platform.svc.cluster.local:80/apps/catalog-api
~~~

The timeout values are illustrative choices for the test command, not starter defaults. In PowerShell, you can use `curl.exe` and put each command on a single line; the `\` line-continuation syntax above is for POSIX-style shells.

Check HTTP status, content type, and body structure. The `/apps` body must be read as a catalog containing `name` and `serviceInstances`, whereas `/apps/catalog-api` returns an instance list.

### Step 2: Call the Application's Inspection Endpoints

~~~text
GET /internal/discovery/services
GET /internal/discovery/instances/catalog-api
~~~

If calling the server directly succeeds while the application fails, focus on the actually bound URL, active discovery bean, application-side TLS/proxy, decoding errors, and caching.

If the application returns a different list from the server, record timestamps for both reads and inspect intermediate layers. Do not conclude data is wrong solely from two reads taken apart while Pods are changing.

### Step 3: Check the Server's Input Data

An authorized operator checks the server's namespaces, selectors, endpoints, and logs. If `Forbidden` errors from the Kubernetes API appear in server logs, fix the server ServiceAccount's permissions for that resource.

An HTTP client receiving an error does not mean the application's ServiceAccount lacks Kubernetes read permissions. Determine whether the request failed on **application → server** or **server → Kubernetes API** before changing RBAC.

### Step 4: Verify Ability to Call Instances

From `order-service`'s own environment, test the target and port returned by discovery using a known business endpoint. If retrieving the catalog succeeds while connecting to instances fails, continue investigating the business path.

Typical scenario: a laptop can call Discovery Server via an exposed address and receives `10.42.1.21:8080`, yet the laptop's network has no route to that PodIP. HTTP discovery may still be working properly; resolve target reachability in a manner suited to the architecture.

### Step 5: Observe Controlled Changes and Outages

In a test environment, observe what happens when an instance ceases to meet discovery conditions or when Discovery Server becomes temporarily unreachable.

Record request outcomes, latency, instance counts, and timestamps when data changes. Confirm the application distinguishes a catalog retrieval error from a valid catalog with zero instances.

Useful metrics include discovery request count by outcome, latency, retry count, decoding errors, instance count, and age of the last successful update if tracked by the application.

## 10. Misconceptions That Commonly Cause Design Errors

| Misconception | Accurate understanding |
| --- | --- |
| HTTP DiscoveryClient is Kubernetes Java Client inside the application | It communicates with Discovery Server; the server handles reading Kubernetes in this model |
| GET /apps returns an array of names | The API returns catalog objects; Spring's interface exposes the list of names |
| Having a Service name means Pods are receiving traffic | Check the instance list and backend conditions |
| Getting the list guarantees business calls succeed | Check network path, port, protocol, and target health |
| Granting a Role to the application fixes every discovery error | Permissions must be granted to the right identity on the failing hop |
| Changing namespace in the client always changes server read scope | HTTP discovery data scope is configured on the server |
| Discovery Server registers applications like any other registry | Data here comes from Kubernetes; do not assume applications register or send leases |
| Discovery Server automatically proxies all business requests | The function under discussion is providing discovery data |
| Every error should be converted into an empty list | Keep the distinction between valid data and data-retrieval errors |

Port `8761` appearing in a Discovery Server deployment example is not enough to conclude the system uses Eureka or needs Eureka client configuration. Choose protocols and starters based on the component actually deployed.

## 11. Selecting Only the Features Truly Needed for Deployment

HTTP discovery is useful when you want to centralize Kubernetes API reads on a server and let applications fetch information over an HTTP interface. In exchange, the server becomes an operated dependency: requiring stable reachability, up-to-date data, appropriate permissions, and capacity for query load.

Centralizing Kubernetes access does not eliminate all discovery load. Many clients polling `/apps` frequently still generate substantial HTTP traffic and may transfer large payloads. If only one service is needed, avoid periodically fetching the entire catalog and calling services only to maintain a duplicate copy of what was just downloaded.

If an application only needs to call one Kubernetes Service over DNS and does not need to enumerate instances or read metadata, evaluate whether Discovery Server and its client are genuinely needed.

ConfigMap and Secret can supply URL configuration or credentials when the architecture requires them, but whether updated config takes effect depends on the application's reload mechanism. Configuration Watcher does not mean the HTTP client is watching changes in the service catalog.

Discovery catalog watch is a different mechanism from configuration watching. When using that feature with HTTP discovery, check support and configuration on both server and client for your version; a plain `GET /apps` request does not automatically become a Kubernetes watch stream.

When evaluating the HTTP client's role, verify all three outcomes: **obtaining a valid HTTP response, converting that response into properly structured discovery data, and delivering that data to the right consuming component**. Instance selection and business invocation must be verified in the next step of the processing pipeline.
