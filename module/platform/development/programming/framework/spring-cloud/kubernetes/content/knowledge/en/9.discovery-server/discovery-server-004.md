# Configuring HTTP DiscoveryClient to Connect to the Server

## Goal in the Discovery Server Chapter

In the **SPRING_CLOUD_KUBERNETES** module, DiscoveryClient enables a Spring application to retrieve service lists and instance addresses on Kubernetes. When choosing HTTP DiscoveryClient, the application sends requests to **Spring Cloud Kubernetes Discovery Server**; the server handles reading discovery data from the Kubernetes API.

This lesson guides client-side configuration, choosing the right URL for where the client runs, configuring the server side properly, and verifying each hop of the connection. After this lesson, you can:

- Choose the right starter and declare the Discovery Server URL.
- Distinguish client-side connection configuration from server-side namespace scope and RBAC.
- Read `getServices()` and `getInstances()` results from a Spring application.
- Practice inside the cluster or via port-forward when running locally.
- Distinguish errors retrieving the service list from errors calling a discovered service.

The examples use the calling application `checkout`, the target service `catalog`, the business namespace `learning`, and the infrastructure namespace `platform`. Discovery Server is assumed to be deployed with a Service named `discovery-server`, exposing port `80` and forwarding to server port `8761`. Those are example conventions; replace them with actual names, namespaces, and ports when applying.

## 1. Understanding the Role of HTTP DiscoveryClient Properly

```mermaid
flowchart LR
    A[checkout application] -->|HTTP fetch catalog| S[Discovery Server]
    S -->|Kubernetes API with ServiceAccount| K[Kubernetes API server]
    A -->|Business request after selecting instance| B[catalog service]
```

There are two connection paths to configure and observe separately:

1. **Discovery path:** `checkout → Discovery Server`. The goal is to retrieve service information.
2. **Business path:** `checkout → catalog`. The goal is to send requests to the selected address.

Discovery Server does not by default forward business requests. Obtaining the address `10.42.2.17:8080` does not mean the server will proxy requests to that address on the client's behalf.

The application consuming HTTP discovery does not need Kubernetes API read permissions **for this function alone**. Resource read permissions reside on Discovery Server's ServiceAccount. If the application also uses other features to read ConfigMaps or Secrets via the API, the permission needs of those features must still be evaluated separately.

When you only need to call the DNS name of a stable Kubernetes Service, you can use DNS directly. HTTP discovery is appropriate when the application needs the `DiscoveryClient` abstraction, instance details, or integration with Spring Cloud components that consume an instance list. The decision to use it should follow from this need.

## 2. Preparing Dependencies and Versions

The starter for this connection approach is:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
```

The snippet above assumes the project manages versions via a Spring Cloud BOM compatible with Spring Boot. Do not pick an arbitrary starter version and mix it into a different release train. Align Spring Boot, Spring Cloud, Spring Cloud Kubernetes, and the Discovery Server image version within the same upgrade plan. See [Spring Cloud Release documentation](https://docs.spring.io/spring-cloud-release/reference/index.html).

For a servlet application used in the hands-on exercise, the web layer may already be declared by the project's own starter. The discovery dependency above adds service lookup capability; it does not replace business HTTP client configuration or any load-balancing components you need.

Distinguish the options so you do not accidentally put multiple implementations serving the same purpose on the classpath:

| Option | How discovery data is retrieved |
|---|---|
| HTTP DiscoveryClient in this lesson | Calls Spring Cloud Kubernetes Discovery Server |
| Fabric8-based DiscoveryClient | Uses a Kubernetes client to read the API |
| Kubernetes Java Client-based DiscoveryClient | Uses a Kubernetes client to read the API |

If multiple discovery starters appear together, inspect the dependency tree and the actual discovery beans. A `CompositeDiscoveryClient` can combine multiple sources; therefore, simply seeing a bean of type `DiscoveryClient` does not prove the application is using the expected HTTP path.

The HTTP starter is designed for Spring Cloud Kubernetes Discovery Server, as described in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html). Do not point it at Eureka merely because that system is also a discovery server or happens to use the same port number.

## 3. Declaring the Connection URL on the Client Side

### 3.1. Minimal In-Cluster Configuration

Example in the `checkout` application configuration:

```yaml
spring:
  application:
    name: checkout
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: http://discovery-server.platform.svc.cluster.local:80
```

The exact property to set is:

```text
spring.cloud.kubernetes.discovery.discovery-server-url
```

This is the URL of Discovery Server; see [Spring Cloud Kubernetes property appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). Note the `discovery` segment before `discovery-server-url`.

In the example above:

| URL component | Meaning |
|---|---|
| `http` | Protocol used for the client-to-Discovery-Server hop |
| `discovery-server` | Service name of the server |
| `platform` | Namespace of that Service |
| `svc.cluster.local` | Assumed cluster DNS suffix in the example |
| `80` | Service port accessed by the client |

A cluster may use a domain other than `cluster.local`. Check the actual DNS instead of copying this suffix into every environment.

Configure the server's base URL; do not append `/apps`, `/apps/catalog`, or `/eureka` to the value above. Discovery API endpoints are called by the client according to the implementation's protocol. If placed behind a reverse proxy with a path prefix, verify prefix handling with the exact version and the proxy's rewrite configuration.

### 3.2. Separating the URL from Packaged Configuration

You can reference a project-defined environment variable:

```yaml
spring:
  application:
    name: checkout
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: ${DISCOVERY_SERVER_URL}
```

`DISCOVERY_SERVER_URL` in the example is a variable referenced by the placeholder above. It does not automatically become a Spring Cloud Kubernetes property if you omit the mapping declaration in YAML.

Example container configuration snippet:

```yaml
env:
  - name: DISCOVERY_SERVER_URL
    value: http://discovery-server.platform.svc.cluster.local:80
```

This example intentionally avoids setting a default value of `localhost`. That way, missing configuration in a deployment environment surfaces during configuration loading instead of silently connecting to the container itself by mistake.

Spring Boot supports configuration from files, environment variables, and command-line arguments in a defined precedence order. When a value appears not to take effect, check profiles and override sources before renaming the property. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

### 3.3. Choosing the Right Port for the Call Path

Assume the Discovery Server Service is as follows:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: discovery-server
  namespace: platform
spec:
  selector:
    app: discovery-server
  ports:
    - name: http
      port: 80
      targetPort: 8761
  type: ClusterIP
```

Clients calling through the Service use `:80`; process port `8761` is the target port after forwarding. Combining the Service DNS name with `:8761` will fail if the Service does not expose that port.

The YAML snippet only illustrates the Service; it does not create the Deployment, server process, or ServiceAccount. The selector must match the Pod labels of the actual Deployment. Do not treat an existing Service as proof that the server already has ready endpoints.

## 4. Placing Configuration Correctly on Client and Server

| Item | Component to configure in the HTTP discovery model |
|---|---|
| URL for client to call server | Application running HTTP DiscoveryClient |
| DNS, network path to Discovery Server | Client runtime environment and network infrastructure |
| Namespaces queried, service filtering at source | Discovery Server |
| Kubernetes resource read permissions for discovery | Discovery Server's ServiceAccount |
| Published instance address, port, and HTTPS info | Service resources and server-side discovery configuration |
| Trust material or authentication for the server hop if protected | Client's actual HTTP transport and server protection layer |
| Timeouts, TLS, authentication of business requests | HTTP client calling the target service |

In the HTTP model, namespace scope must be configured on Discovery Server. Example server container configuration snippet looking up only the `learning` namespace:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALLNAMESPACES
    value: "false"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
    value: learning
```

This belongs in the **server** container, not the `checkout` container. The [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html) documentation specifically notes configuring namespace scope on the server when using the HTTP client.

Declaring scope does not grant RBAC automatically. If the server runs with ServiceAccount `discovery-server` in the `platform` namespace and needs to read `learning`, the binding in the target namespace must reference that exact ServiceAccount. If using EndpointSlice, read permission on `endpointslices` in API group `discovery.k8s.io` must match the enabled discovery mode.

Do not open `all-namespaces` just to make an empty list disappear. First identify the namespace to read, the resource the implementation uses, and the corresponding permissions. Expanding scope also increases the data the server must watch and can expose services to applications beyond their needs.

Two clients pointing at the same Discovery Server do not automatically receive two isolated namespace scopes merely because each client sets a different namespace configuration. If scope isolation is required, design appropriate servers and access policies. A discovery data filter also does not replace a tenant authorization mechanism.

## 5. Verifying Discovery Server Before Checking the Java Client

From an environment sharing the same network path as the client, test the server endpoints:

```bash
curl --fail-with-body --connect-timeout 3 --max-time 10 \
  http://discovery-server.platform.svc.cluster.local:80/apps

curl --fail-with-body --connect-timeout 3 --max-time 10 \
  http://discovery-server.platform.svc.cluster.local:80/apps/catalog
```

Use a `curl` version that supports the options above. If the server is protected, test commands must also use authentication and CA settings appropriate for that environment.

Two endpoints to distinguish:

- `/apps`: retrieves the catalog with service names and instance information.
- `/apps/{name}`: retrieves the instances of a specific service.

These endpoints are described in [Spring Cloud Kubernetes Discovery Server documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

Abbreviated, hypothetical example response for `/apps/catalog`:

```json
[
  {
    "instanceId": "catalog-pod-a",
    "serviceId": "catalog",
    "host": "10.42.2.17",
    "port": 8080,
    "secure": false,
    "uri": "http://10.42.2.17:8080",
    "namespace": "learning"
  }
]
```

The JSON only illustrates the fields to inspect; detailed metadata and structure must be checked against the actual server version. Do not use illustrative data as cluster test results.

If HTTP succeeds yet no `catalog` instances appear, check namespace scope, filters, Service, selector, endpoints, and readiness. Successfully retrieving the catalog only confirms the hop to the server is serving the API; it does not confirm the business service has usable backends.

Avoid printing full metadata in production logs unnecessarily. Discovery data may include internal addresses, labels, and operational annotations.

## 6. Using DiscoveryClient in a Spring Application

The following example runs a simple check after the application starts. Enable the check bean only when the `discovery-check` profile is active.

```java
package example.checkout;

import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;

@SpringBootApplication
@EnableDiscoveryClient
public class CheckoutApplication {

    private static final Logger log =
            LoggerFactory.getLogger(CheckoutApplication.class);

    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }

    @Bean
    @Profile("discovery-check")
    ApplicationRunner inspectDiscovery(DiscoveryClient discoveryClient) {
        return args -> {
            log.info("Discovery client: {}", discoveryClient.description());
            log.info("Services: {}", discoveryClient.getServices());

            List<ServiceInstance> instances =
                    discoveryClient.getInstances("catalog");

            if (instances.isEmpty()) {
                log.warn("No catalog instances found in discovery results");
            }

            for (ServiceInstance instance : instances) {
                log.info("service={} host={} port={} secure={} uri={}",
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.isSecure(),
                        instance.getUri());
            }
        };
    }
}
```

`@EnableDiscoveryClient` makes the example's intent clear; creating the implementation still depends on dependencies, auto-configuration, environment, and enable/disable properties. The annotation cannot fix a missing URL or broken network path.

The name passed to `getInstances("catalog")` must be the service identifier published by the server. `spring.application.name: checkout` names the calling application; it does not rename the target Kubernetes Service to `checkout` and does not automatically register an additional Kubernetes Service.

`getServices()` is used for observation in the hands-on exercise. Do not add listing the entire catalog to every business request or every probe if the application does not need it.

The code above uses a blocking API. For reactive applications, use an appropriate reactive implementation and flow; do not place blocking calls directly on the event loop just to reuse the example.

## 7. Running the Client Locally with Port-Forward

### 7.1. Opening a Path to Discovery Server

In a terminal for practice, assume the user has permission to access the resource and run port-forward:

```bash
kubectl port-forward -n platform service/discovery-server 18761:80
```

Keep the port-forward process running during the test. With the assumed Service in this lesson, `80` is the Service port, and `18761` is the port on the local machine.

Verify the connection:

```bash
curl --fail-with-body --connect-timeout 3 --max-time 10 \
  http://localhost:18761/apps/catalog
```

Do not put `http://localhost:18761` into `checkout`'s Deployment: inside a Pod, `localhost` is that Pod's own network namespace, not the development machine running port-forward.

### 7.2. Using a Separate Configuration Profile for Local Practice

Example configuration content for the `local-discovery` profile:

```yaml
spring:
  main:
    cloud-platform: KUBERNETES
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: http://localhost:18761
```

You can activate both profiles `local-discovery,discovery-check` when running the built application. `spring.main.cloud-platform: KUBERNETES` enables Kubernetes platform detection for an out-of-cluster practice session when auto-configuration requires it. This override mechanism is described in the [Kubernetes Ecosystem Awareness section of Spring Cloud documentation](https://docs.spring.io/spring-cloud/docs/current/reference/htmlsingle/spring-cloud.html#_kubernetes_ecosystem_awareness).

Enable this configuration only for its intended purpose. If the classpath contains other Kubernetes features, forcing Kubernetes detection may cause them to be considered for initialization as well. Therefore, check which starters exist in the application instead of assuming every connection goes through Discovery Server.

If the project uses legacy bootstrap context, where environment initialization properties are placed may differ; check the startup configuration of the version in use. The main example in this lesson uses standard application configuration and does not require enabling bootstrap to declare the URL.

### 7.3. Understanding the Limits of the Test

Suppose `getInstances("catalog")` returns `10.42.2.17:8080`. The local machine may not have a route to that Pod CIDR. The port-forward just opened only serves the path to Discovery Server, not a path to every instance the server returns.

In this situation:

```text
localhost:18761/apps/catalog  -> succeeds
10.42.2.17:8080/api/products  -> may not be reachable from the local machine
```

These are two different connectivity conditions. To verify business requests, run the client inside the cluster or provide appropriate network connectivity to the returned addresses. If you create a separate access path to the backend, note clearly that it is a test path distinct from calling the Pod IP provided by discovery.

## 8. Managing the URL with a ConfigMap and Relation to Configuration Updates

The internal Discovery Server URL is typically non-sensitive configuration. It can be stored separately in a ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-discovery
  namespace: learning
data:
  DISCOVERY_SERVER_URL: http://discovery-server.platform.svc.cluster.local:80
```

Container snippet for `checkout` receiving that variable:

```yaml
env:
  - name: DISCOVERY_SERVER_URL
    valueFrom:
      configMapKeyRef:
        name: checkout-discovery
        key: DISCOVERY_SERVER_URL
```

Pair this with the `${DISCOVERY_SERVER_URL}` placeholder in the client configuration. When injecting values via container environment variables, updating the ConfigMap does not change environment variables of a running process. Recreate Pods through the chosen rollout mechanism to pick up the new value.

Configuration Watcher is not a prerequisite for HTTP DiscoveryClient to connect to the server. If the system uses a watcher or refresh mechanism, identify specifically which client object is recreated when the URL changes. A refresh notification does not by itself guarantee every HTTP transport and connection pool has switched to the new URL.

If the server is protected with credentials, store sensitive material in an appropriate Secret mechanism and configure the HTTP transport properly. Do not place passwords into URLs inside ConfigMaps or logs. The server reading Secrets from Kubernetes and clients being authorized to access the discovery endpoint are two functions that must be designed separately.

## 9. HTTPS, Networking, and Availability

The name HTTP DiscoveryClient refers to the access model for Discovery Server's API. When deploying an HTTPS path, check TLS support and configuration of the HTTP transport in the running version, along with trust material, hostname, and actual authentication mechanisms. Do not merely change `http://` to `https://` and conclude the connection is properly secured.

Two different TLS requirements may exist simultaneously:

```text
checkout -- HTTPS --> Discovery Server
checkout -- HTTPS or HTTP --> catalog
```

HTTPS on the discovery hop does not determine whether `catalog` uses HTTPS. Conversely, a `catalog` instance marked as secure does not configure the truststore for the hop to Discovery Server.

A stable Service address saves the client from holding a URL based on a Discovery Server Pod IP. If deploying multiple server replicas, monitor readiness, data synchronization capability, and lookup results when requests hit different replicas. Do not assume a catalog read successfully from one replica proves all replicas are ready.

When setting timeouts or retries, configure the exact HTTP transport used by the starter. Timeout properties for the server-side Kubernetes API client do not automatically govern HTTP requests from `checkout` to Discovery Server. Avoid guessing property names from another library.

Deciding whether to fail at startup, return an error, or use stale data when the server loses connectivity depends on application requirements and configured mechanisms. Do not assume there is fallback or durable caching merely because the starter is installed. If the instance list is cached by another component, account for the delay in evicting old addresses when Pods change.

## 10. Layer-by-Layer Diagnostics

| Symptom | Check first | Remediation |
|---|---|---|
| Missing or invalid URL when initializing client | Exact key `spring.cloud.kubernetes.discovery.discovery-server-url`, placeholder, and profile | Fix client-side configuration source |
| Cannot resolve `discovery-server...` | DNS, namespace, cluster domain, and where client runs | Use an address suited to the environment |
| Connection refused | Service port, server endpoints, and actual listener | Cross-check `port` against `targetPort` |
| Timeout reaching server | Network path, NetworkPolicy, proxy, and server status | Isolate connectivity before modifying RBAC |
| `404` when calling discovery API | Base URL, proxy path, or pointing to wrong server type | Test `/apps` directly on the right server |
| `401`/`403` on HTTP path to server | Authentication/authorization layer in front of Discovery Server | Configure appropriate HTTP access permissions |
| Server logs report `Forbidden` from Kubernetes API | ServiceAccount, Role/Binding, namespace, and API group | Fix server-side RBAC |
| API succeeds but list is empty | Server scope, filters, Service, endpoints, and readiness | Cross-check resources in the right namespace |
| Java does not use expected HTTP source | Starter present, profile, auto-configuration, and discovery bean | Check actual implementation or composite |
| Instances retrieved but business request fails | Route to returned host, port, scheme, TLS, and business auth | Inspect the `checkout → catalog` hop |
| Still calls old URL after changing ConfigMap | How config is passed into process and client lifecycle | Rollout or identified client recreation mechanism |

Read-only commands for learners to inspect the Kubernetes side:

```bash
kubectl get service discovery-server -n platform -o yaml
kubectl get endpointslices -n platform -l kubernetes.io/service-name=discovery-server -o yaml
kubectl get pods -n platform -l app=discovery-server -o wide
kubectl get service catalog -n learning -o yaml
kubectl get endpointslices -n learning -l kubernetes.io/service-name=catalog -o yaml
```

Pod label names and endpoint resources must match the actual deployment. Also check server logs to see whether it can read the Kubernetes API and complete data initialization.

When diagnosing `403`, always identify the response source. A `403` from a reverse proxy blocking a client accessing Discovery Server differs from a `403` the server receives from the Kubernetes API, and differs again from a `403` when calling `catalog`'s business API.

## 11. Practice Configuration Completion Criteria

A configuration can be confirmed through the following chain of evidence:

1. The classpath has the right HTTP discovery starter and compatible versions.
2. The client loads the right base URL, profile, and Service access port.
3. From the client's environment, the `/apps` and `/apps/catalog` APIs return expected data.
4. Java code retrieves `catalog` and instances with valid host, port, and scheme.
5. The server reads only the necessary Kubernetes scope using a ServiceAccount granted matching permissions.
6. If the practice includes business calls, the client itself reaches the instance address and passes required TLS/authentication checks.
7. When the URL or backends change, the system has a defined way to update the client and observe new data.

This verification chain pinpoints exactly which part is working: configuration loading, Discovery Server connectivity, catalog reading, or calling the business service. Record each result separately so operations and troubleshooting rest on solid evidence.
