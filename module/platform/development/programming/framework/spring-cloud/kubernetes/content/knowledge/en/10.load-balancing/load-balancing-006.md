# Separating HTTP Client Configuration from Kubernetes Discovery Configuration

> Chapter: Load Balancing  
> Module: SPRING_CLOUD_KUBERNETES

In a Spring application running on Kubernetes, discovering service addresses and sending HTTP requests to those addresses are two distinct responsibilities. Discovery identifies usable instances; LoadBalancer chooses a target; the HTTP client manages connections and exchanges requests/responses with the chosen target.

When these configurations are mixed together, a change such as increasing the Kubernetes API read timeout can easily be mistaken for increasing the business API wait time. Sharing overly broad builders or credentials can also cause calls with different purposes to inherit the same configuration unintentionally.

This lesson demonstrates how to separate these responsibilities through an `orders` example calling `catalog` in the `shop` namespace. Illustrative Java code uses Java 17+, Spring Boot 3.x, WebFlux, Reactor Netty, and compatible BOM-managed Spring Cloud Kubernetes versions. Configurations and expected outcomes are not reports of an actual deployment or test run.

## 1. Goal and scope of this lesson

After this lesson, you will be able to:

- Classify a property by the component that actually consumes it.
- Separate HTTP beans calling backends from Kubernetes discovery configuration.
- Explicitly create both a LoadBalancer-enabled WebClient and a direct-address WebClient.
- Distinguish connection timeout, pool acquisition wait, response timeout, and the overall operation budget.
- Diagnose missing-instance errors separately from HTTP errors to a selected instance.
- Evaluate which components are affected by ConfigMap/Secret updates or discovery changes.

The main example uses direct discovery via Fabric8 and `POD` mode of Spring Cloud Kubernetes LoadBalancer. Sections on Discovery Server and `SERVICE` mode help define where the same principle applies.

## 2. Three responsibilities in a single call

```mermaid
flowchart LR
    K["Kubernetes API"] -->|"Service and endpoint info"| D["DiscoveryClient"]
    D -->|"List of ServiceInstance"| L["LoadBalancer"]
    A["orders business code"] -->|"http://catalog/products/42"| L
    L -->|"Selected target address"| H["Business HTTP client"]
    H -->|"Request / response"| C["catalog backend"]
```

The process can be divided into three questions:

| Component | Question to answer | Configuration examples |
| --- | --- | --- |
| Discovery | Which instances exist in the search scope? | Namespace, label filter, primary port, readiness conditions |
| LoadBalancer | Which target should this call select from supplied data? | Supplier, algorithm, cache, retry policy |
| Business HTTP client | How to connect and exchange data with that target? | Connect timeout, pool, response timeout, TLS, headers, codecs |

DiscoveryClient provides an abstraction to find services and instances. Spring Cloud Kubernetes offers Fabric8, Kubernetes Java Client, and HTTP DiscoveryClient options; see [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

This division is a model for design and diagnosis. It does not require every HTTP call to query the Kubernetes API directly: discovery data and instance lists can be stored in their respective cache layers.

### 2.1. Two connection paths in the direct model

The first path serves discovery data:

```text
orders → Kubernetes API
```

The second path serves the product API:

```text
orders → catalog instance
```

These two paths can use different HTTP libraries, different CAs, different credentials, and different timeouts. Separating configuration makes the owner of each decision explicit.

For instance, a 403 error from the Kubernetes API must be checked against the ServiceAccount and resource read permissions. A 403 error from the `catalog` API must be checked against business identity and backend authorization policy.

## 3. Classifying configuration by where it is consumed

| Configuration group | Component to examine | What cannot be inferred solely from changing that group |
| --- | --- | --- |
| `spring.cloud.kubernetes.discovery.*` | Discovery data source | Backend HTTP changed pool or response timeout |
| Active implementation's Kubernetes client config | Connection to Kubernetes API | All business WebClients changed timeout |
| `spring.cloud.kubernetes.loadbalancer.*` | Kubernetes LoadBalancer integration | Backend enabled TLS or opened a socket by port name |
| `spring.cloud.loadbalancer.*` | Corresponding Spring Cloud LoadBalancer feature | Transport configuration of all HTTP clients changed |
| `app.http.business.*` in this lesson | Application-created business HTTP beans | Kubernetes client automatically uses these values |
| Servlet/server config of orders | Inbound port and request behavior for orders | Outbound HTTP request wait time to catalog |

Names under `app.http.business` are custom properties. They only take effect after being bound and used to build beans in the example.

With Kubernetes clients, identify whether Fabric8, Kubernetes Java Client, or HTTP DiscoveryClient is active before choosing properties. A property existing in an appendix does not prove every implementation consumes it the same way. Consult the [Spring Cloud Kubernetes configuration list](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html) for your exact project version.

### 3.1. Examples of right-scoped and wrong-scoped changes

Suppose `catalog` has two valid instances, yet every product call takes two seconds:

- Changing the discovery namespace will not solve backend response speed.
- Changing the primary port helps only if the list is picking the wrong port.
- Setting a response timeout on the HTTP client bounds wait time per transport mechanics.
- Setting a budget on the business operation bounds the reactive chain where it is applied.
- Slow backend execution still needs analysis on that API itself.

Conversely, if discovery has no data because the caller lacks endpoint read permissions, increasing the business WebClient's response timeout will not fix Kubernetes permissions.

## 4. Choose the routing path before configuring transport

### 4.1. POD mode of Spring Cloud Kubernetes LoadBalancer

In `POD` mode, LoadBalancer integration uses DiscoveryClient to look up instances by service name. In `SERVICE` mode, integration builds targets based on the Kubernetes Service and corresponding configuration. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

The lesson's example selects `POD`, so the illustrative chain is:

```text
Name catalog
    → ServiceInstance list
    → one backend address
    → HTTP client connects to that address
```

Client configuration below remains the configuration of business transport regardless of how the target set is supplied.

### 4.2. Calling by logical name through LoadBalancer

A Spring Cloud LoadBalancer-integrated WebClient can use:

```text
http://catalog/products/42
```

Here, `catalog` is the logical service name for LoadBalancer to resolve a target. Actual LoadBalancer integration on the client is required; a short name in a URL does not prove it passes through that mechanism.

### 4.3. Calling directly via Kubernetes Service DNS

A regular WebClient can call:

```text
http://catalog.shop.svc.cluster.local/products/42
```

This is the Service's direct DNS address under the lab's assumed domain. This path uses Kubernetes DNS resolution and Service mechanics; see [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

Do not attach a LoadBalancer filter to every HTTP client by default. When a client receives a logical name, discovery should resolve that logical name; when a client receives a full DNS host, transport should follow a direct-call design.

Both paths still need connect timeouts, pool policies, and appropriate HTTP settings. Differences in target lookup do not replace transport configuration.

## 5. Input configuration for the example

Main project dependencies with compatible managed versions:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-loadbalancer</artifactId>
</dependency>
```

The example chooses the Fabric8 integration branch for discovery and load balancing. When working in an existing project, identify existing starters and beans to avoid pulling in multiple discovery implementations unintentionally.

Illustrative configuration:

```yaml
spring:
  application:
    name: orders
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - shop
        primary-port-name: http
      loadbalancer:
        mode: POD
    loadbalancer:
      retry:
        enabled: false

app:
  http:
    business:
      connect-timeout: 300ms
      response-timeout: 800ms
      pending-acquire-timeout: 200ms
      request-budget: 1500ms
      max-connections: 20
      max-pending-acquires: 40
```

The Kubernetes section governs discovery scope and target resolution. The `app.http.business` section is dedicated to transport and operation budgets in the code below.

Numbers are for lab illustration only. Re-tune them according to backend characteristics, network latency, concurrency, and application response requirements. Disabling LoadBalancer retry keeps the example easy to observe; it does not mean every layer in the system has retries disabled.

To run the example in a cluster, the orders ServiceAccount must have read permissions on discovery resources matching the active version and endpoint mode. The catalog backend needs an appropriate Service, endpoints, ports, and readiness. This lesson does not assume HTTP config can substitute for those prerequisites.

## 6. Binding business properties into a dedicated object

```java
package example.orders.http;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.http.business")
public record BusinessHttpProperties(
        Duration connectTimeout,
        Duration responseTimeout,
        Duration pendingAcquireTimeout,
        Duration requestBudget,
        int maxConnections,
        int maxPendingAcquires) {

    public BusinessHttpProperties {
        requirePositive(connectTimeout, "connect-timeout");
        requirePositive(responseTimeout, "response-timeout");
        requirePositive(pendingAcquireTimeout, "pending-acquire-timeout");
        requirePositive(requestBudget, "request-budget");

        long connectMillis = connectTimeout.toMillis();
        if (connectMillis < 1 || connectMillis > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "connect-timeout must fit a positive millisecond int");
        }
        if (maxConnections < 1 || maxPendingAcquires < 1) {
            throw new IllegalArgumentException(
                    "connection limits must be positive");
        }
    }

    private static void requirePositive(Duration value, String name) {
        if (value == null || value.isZero() || value.isNegative()) {
            throw new IllegalArgumentException(name + " must be positive");
        }
    }
}
```

Values are validated as soon as the configuration object is created. In the example, connection limits use positive integers; connection timeout is also checked before converting to the transport's millisecond unit.

`@ConfigurationProperties` is Spring Boot's structured configuration binding mechanism. See [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Declaring a dedicated property group establishes a clear contract:

- This property group describes business HTTP settings.
- Business client factory code is responsible for consuming it.
- Value changes must be evaluated against the lifecycle of clients built from it.

## 7. Creating the pool and business clients

```java
package example.orders.http;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(BusinessHttpProperties.class)
public class BusinessHttpConfiguration {

    @Bean(name = "businessConnectionProvider", destroyMethod = "dispose")
    ConnectionProvider businessConnectionProvider(BusinessHttpProperties p) {
        return ConnectionProvider.builder("business-http")
                .maxConnections(p.maxConnections())
                .pendingAcquireMaxCount(p.maxPendingAcquires())
                .pendingAcquireTimeout(p.pendingAcquireTimeout())
                .build();
    }

    @Bean("balancedBusinessWebClientBuilder")
    @LoadBalanced
    WebClient.Builder balancedBusinessWebClientBuilder(
            @Qualifier("businessConnectionProvider")
            ConnectionProvider provider,
            BusinessHttpProperties p) {

        return businessBuilder(provider, p);
    }

    @Bean("catalogWebClient")
    WebClient catalogWebClient(
            @Qualifier("balancedBusinessWebClientBuilder")
            WebClient.Builder builder) {

        return builder.clone()
                .baseUrl("http://catalog")
                .build();
    }

    @Bean("directBusinessWebClient")
    WebClient directBusinessWebClient(
            @Qualifier("businessConnectionProvider")
            ConnectionProvider provider,
            BusinessHttpProperties p) {

        return businessBuilder(provider, p).build();
    }

    private WebClient.Builder businessBuilder(
            ConnectionProvider provider,
            BusinessHttpProperties p) {

        HttpClient transport = HttpClient.create(provider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS,
                        Math.toIntExact(p.connectTimeout().toMillis()))
                .responseTimeout(p.responseTimeout());

        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(transport));
    }
}
```

Place these classes within the application's component scan scope. The configuration class does not need to inject a Kubernetes client or `DiscoveryClient` to configure business transport timeouts.

Spring Cloud supports LoadBalancer integration via a `WebClient.Builder` bean annotated with `@LoadBalanced`; logical hostnames are translated to concrete addresses when calls are made. See [WebClient with Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html#webclinet-loadbalancer-client).

### 7.1. Intentionally shared components

Both business clients in the example share `businessConnectionProvider` and timeout settings. They differ in whether they integrate LoadBalancer or use direct addresses.

`maxConnections` is a per-destination pool limit managed by Reactor Netty and should not be interpreted as a single concurrency ceiling across all hosts in the entire application. When multiple target Pods appear, account for the aggregate impact of multiple pools.

The pool is created once and Spring invokes its dispose method when the bean is destroyed. Do not create a new ConnectionProvider per request. Pool options are documented in [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html#_connection_pool).

A dedicated pool also does not mean all execution resources are isolated: clients may still share the default event loop. If further isolation is needed, design execution resources and their lifecycles explicitly.

### 7.2. Builders, bean names, and configuration scope

Notable points in the pattern:

- `catalogWebClient` uses the LoadBalancer-enabled builder and a logical-name base URL.
- `directBusinessWebClient` is built from a builder intended for direct transport.
- Each injection site uses `@Qualifier` to state its choice explicitly.
- `clone()` builds a specific client config without mutating the template builder directly.
- The connector is attached directly when creating business builders, eliminating the need to expose a generic connector bean for arbitrary components to discover.

Once built, WebClient is immutable with respect to its configuration; builder and connector options are documented in [WebClient configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html).

Because the pattern constructs builders using `WebClient.builder()`, Spring Boot customizations such as observability are not automatically applied as they would be on a Boot-prepared builder. When adding metrics, tracing, or WebClientCustomizers, apply them explicitly to the appropriate client group and review existing global customizers.

A customizer that injects an Authorization header into every builder can widen credential scope beyond intent. Similarly, a LoadBalancer filter added to a builder meant for external hosts can alter how those hosts are interpreted.

## 8. Business code only receives the client it needs

```java
package example.orders.catalog;

import example.orders.http.BusinessHttpProperties;
import reactor.core.publisher.Mono;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

@Service
public class CatalogClient {

    private final WebClient client;
    private final BusinessHttpProperties properties;

    public CatalogClient(
            @Qualifier("catalogWebClient") WebClient client,
            BusinessHttpProperties properties) {
        this.client = client;
        this.properties = properties;
    }

    public Mono<ProductView> findProduct(String id) {
        return client.get()
                .uri("/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductView.class)
                .timeout(properties.requestBudget());
    }

    public record ProductView(String id, String name) {
    }
}
```

`CatalogClient` does not need to know the namespace or how to call the Kubernetes API. It depends on the configured client and the product call's operation budget.

In the pattern, the budget is read when constructing the reactive pipeline. The properties object and WebClient are created following bean lifecycles; later sections clarify why changing configuration does not guarantee existing clients change automatically.

If a direct DNS URL must be called, inject `directBusinessWebClient` and use a full URI controlled by that feature's contract. Never accept an arbitrary user-supplied host and pass it straight into an internal call path.

## 9. Understanding different kinds of timeouts

| Setting in the example | What is bounded | What to distinguish |
| --- | --- | --- |
| connect-timeout | Connection establishment phase per transport mechanics | Not the catalog API processing time |
| pending-acquire-timeout | Waiting to acquire a connection from the pool | Can expire before the request is ever sent |
| response-timeout | Time waiting to read response per Reactor Netty mechanics | Not an absolute deadline across all phases |
| request-budget | Total wait time of the Mono chain at the placement point | Depends on operator placement and upstream stages |
| Kubernetes client timeouts | Operations against the Kubernetes API per implementation | Does not directly control business sockets |

Reactor Netty's response timeout ties to response read activity; when reading multi-part payloads, do not treat that value as a hard upper bound on the entire body in every scenario. A backend that keeps trickling data can avoid read timeouts while still stretching out total operation duration.

The `timeout` operator placed after `bodyToMono` in the example bounds the subscribed chain result: target selection, pool acquisition, HTTP exchange, and body read/decoding when those steps occur inside the async chain. It adds an overall budget to the call. It does not replace dedicated DNS, TLS, TCP, or pool timeouts and cannot guarantee instant interruption of blocking code.

The [Reactor Netty timeout docs](https://projectreactor.io/docs/netty/release/reference/http-client.html#_timeout_configuration) distinguish transport timeouts from whole-operation timeouts.

### 9.1. Budgeting by stage

One way to break down timing is:

```text
T operation
    = T fetch/select target
    + T wait for pool
    + T resolve/connect if needed
    + T HTTP exchange
    + T read and decode response
    + T extra retry attempts if any
```

This is an analytical model, not a rigid sum of all timeouts. Reused connections can skip new connection setup; discovery caches can make target-selection latency differ between the first call and subsequent calls.

With the example's 1500 ms budget, measure latency both with warm pooled connections and when establishing fresh connections. Compliance cannot be assured merely by seeing each individual timeout set below 1500 ms.

### 9.2. Retries can appear at multiple layers

Places to inspect include:

- LoadBalancer retry policy.
- Retry operators in Reactor code.
- Transport-level retries for certain connection errors.
- Retries in an upstream caller or intermediate proxy.

The example adds no retry in `CatalogClient` and disables LoadBalancer retry. When proving total outbound request attempts, still check the remaining layers.

If retries are added to the chain, budget placement determines whether it covers all attempts combined or resets per attempt. For order-creation or payment operations, evaluate idempotency before allowing retries.

## 10. TLS, credentials, and proxies must match the target being called

An application can maintain multiple trust relationships simultaneously:

| Connection path | Target | Credentials or trust to examine |
| --- | --- | --- |
| Direct discovery | Kubernetes API | ServiceAccount or active Kubernetes client auth, API server CA |
| HTTP discovery | Discovery Server | Authentication mechanism and TLS of the discovery endpoint |
| Internal business HTTP | catalog | Credentials and CA per catalog API contract |
| Outbound partner HTTP | External system | Credentials, CA, and proxy per partner contract |

Credentials used to read the Kubernetes API must not be placed into default headers of backend-calling clients. Setting an Authorization header on a multi-purpose builder can leak credentials to unintended targets.

Similarly, configuring trust for the Kubernetes API CA does not prove the business HTTP client trusts `catalog`'s CA. For HTTPS, account for the post-selection host, certificate chain, and transport peer verification.

Especially in direct Pod-address mode, a certificate issued for a Service DNS name may not match the actual selected Pod address. Design proper TLS identity for the active routing method rather than disabling hostname verification to make errors vanish.

### 10.1. Rules for shared configuration

Separating property groups does not create absolute isolation if broader-scoped configs exist:

- A global customizer can modify multiple builders.
- A JVM-level trust or proxy setting can be consumed by multiple libraries.
- A proxy environment variable may be honored by some clients with differing interpretations.
- A service mesh configuration can act outside HTTP bean scope.

Thus, when actual behavior diverges from local properties, check both config sources and the transport mechanisms consuming them. Do not assume all Java libraries read the exact same set of proxy environment variables.

In the direct Fabric8 example, the business WebClient and the Kubernetes client are built by separate configuration flows. If a project customizes factories or shares transports between them, document that new coupling explicitly.

## 11. The HTTP DiscoveryClient case

When switching discovery to HTTP DiscoveryClient, the system gains an extra HTTP path:

```mermaid
flowchart LR
    O["orders"] -->|"HTTP fetch list"| S["Discovery Server"]
    S -->|"Read data"| K["Kubernetes API"]
    O -->|"Business HTTP via separate client"| C["catalog"]
```

This model has three connection groups to manage:

1. HTTP from caller to Discovery Server.
2. Connection from server to Kubernetes API.
3. HTTP from caller to business backend.

Even though the first and third both use HTTP, they may need different tokens, timeouts, pools, and error policies. Increasing product API wait time is not a valid reason to automatically increase discovery endpoint wait time.

For HTTP discovery, namespace scope is configured on the Discovery Server. Caller-side server address and caller-side transport policies must be configured via mechanisms supported by that version. [DiscoveryClient implementations docs](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html) describe the configuration scope of the HTTP model.

Changing a business builder does not prove HTTP DiscoveryClient received the same connector. Conversely, customizing the client used for Discovery Server should be scoped so it does not unexpectedly alter business clients.

## 12. Caches and readiness affect the target list

Different data layers or states may exist concurrently:

| State | Meaning | What to observe |
| --- | --- | --- |
| Discovery data cache | Services and endpoints currently known to discovery | Sync with Kubernetes and filters |
| LoadBalancer list cache if enabled | Candidate set provided for selection | TTL and supplier chain |
| HTTP connection pool | Reusable connections to targets | Connection count, pool wait, idle/lifetime |
| Readiness state | Traffic eligibility per Kubernetes probes | Probes and related endpoint data |

Spring Cloud LoadBalancer includes an instance-list caching mechanism; check whether discovery already caches before adding another cache layer. See [Spring Cloud LoadBalancer caching](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html#_spring_cloud_loadbalancer_caching).

Shortening list TTL does not make the HTTP pool receive a faster response. Increasing HTTP connection count does not let discovery see an unauthorized namespace.

Readiness governs eligibility to receive traffic according to configured probes. Liveness and startup probes serve different purposes; see [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

When a Pod leaves the ready set, inspect endpoint data, sync latency, caches, and already-issued requests. Do not assume a readiness event immediately aborts every in-flight request or existing connection.

## 13. Observing and testing configuration separation

The steps below outline a lab test plan for a prepared environment. No commands in this lesson are claimed to have already been executed on a cluster.

### 13.1. Record discovery data first

Verify the Service and backends in the example namespace:

```powershell
kubectl -n shop get service catalog -o yaml
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -o yaml
```

If the discovery implementation reads the `Endpoints` resource, inspect that resource as well:

```powershell
kubectl -n shop get endpoints catalog -o yaml
```

Next, observe `DiscoveryClient.getInstances("catalog")` on the caller via a diagnostic tool prepared for the lab. Record the service ID, host, port, and scheme the caller receives alongside the effective discovery configuration.

Do not look solely at Pod counts. An existing Pod does not prove the Service selector matches it, that its port resolved properly, or that discovery includes it in the list.

### 13.2. Change one configuration group at a time

| Controlled experiment | Kept constant | Outcome to observe |
| --- | --- | --- |
| Lab backend responds slower than response timeout | Namespace and instance list | Error on HTTP path even though target list remains valid |
| Narrow namespace so catalog is excluded | Business HTTP config | Error or missing data in discovery, depending on startup/handling |
| Saturate pool with concurrent load | Discovery and known backend speed | Pool wait count and connection acquisition errors |
| Change primary port to match multi-port Service | HTTP timeout group | Selected host/port pair changes per contract |
| Misconfigure backend TLS trust | Discovery data | TLS error on business path |
| Change Kubernetes client config in lab | Business HTTP beans | Affects only Kubernetes API path as expected if no config is shared |

For example, use a test backend returning after 500 ms and set business response timeout to 100 ms. Hold other conditions constant and record the root error: a shorter overall budget can still terminate the chain before the transport timeout fires.

Tests simulating lost permissions or lost Kubernetes connectivity must check both cold startup and warmed-cache states. A caller with cached data may behave differently from a newly started caller; do not generalize one result to all scenarios.

### 13.3. Distinguishing similar symptoms

| Symptom | Diagnostic question |
| --- | --- |
| Receiving 503 | Caused by zero instances, backend returning 503, or a proxy returning 503? |
| Timeout calling product API | Expired during target selection, pool wait, connect, response read, or overall budget? |
| Slow first call | LoadBalancer initialization, data sync, DNS, TLS, or opening a new connection? |
| Product API returns 403 | Which backend responded and under which identity? |
| Kubernetes API returns 403 | Are ServiceAccount and discovery resource permissions right? |
| Timeout change has no effect | Was the property bound, client recreated, and request routed through the right bean? |
| External DNS host reports no instances | Was LoadBalancer unintentionally attached to the client used for that host? |

For clear observability, tag components by purpose such as `business-http` and `kubernetes-discovery` in metrics or log design. These are illustrative application labels, not metric names guaranteed by the library.

Track discovery latency, selected target, pool wait time, connection errors, and HTTP status separately. Never log tokens; in metrics, avoid unbounded cardinality labels per URL, instance ID, or user data.

## 14. Updating configuration from ConfigMap and Secret

The same configuration source may contain different property groups, yet sitting side by side does not give them the same update mechanism.

Example:

```text
ConfigMap
  ├─ discovery namespace
  ├─ business HTTP timeouts
  └─ operation budget
```

When data changes, verify step by step:

1. Has the new value reached the configuration source read by the application?
2. Has the property changed in the Spring Environment?
3. Are the properties bean or consuming components recreated?
4. Do existing clients, connectors, or pools apply the new value?
5. Do new requests actually use the new bean?

In the Java example, HttpClient is constructed with timeouts at bean creation time. Changing a value in a ConfigMap does not prove an already-built object changes its timeout. If applying refresh or Configuration Watcher, verify whether the specific mechanism recreates the right components and cleans up old pools.

A rollout may be the right choice for transport configs needing an explicit lifecycle. If reconfiguring dynamically, design both graceful disposal of old resources and handling of in-flight requests.

Secrets hold credentials or sensitive material as needed. Secret read permissions, discovery resource read permissions, and backend invocation permissions are separate requirements; do not grant broad Kubernetes permissions just to configure a business WebClient.

## 15. Reusable principles for organizing configuration

A clear organization looks like:

```text
Kubernetes discovery configuration
    → selects data scope and how instances are provided

LoadBalancer configuration
    → selects or processes target lists per policy

BusinessHttpProperties + BusinessHttpConfiguration
    → constructs transport, pools, and business HTTP clients

CatalogClient
    → expresses API calls and operation budgets
```

When adding a new property, identify which bean reads it, which connection path is affected, and which observation proves the change took effect. If a change must affect multiple connection paths, document that sharing explicitly in the design.

Separating HTTP client configuration from Kubernetes discovery keeps the blast radius of each change easy to evaluate: discovery supplies instance data, LoadBalancer selects the target, and the business client manages the HTTP exchange.
