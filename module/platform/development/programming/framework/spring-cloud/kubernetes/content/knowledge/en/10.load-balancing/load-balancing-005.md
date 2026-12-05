# Calling Service Names with a LoadBalancer-Integrated HTTP Client

## Goal and context

In the **Load Balancing** chapter of the **SPRING_CLOUD_KUBERNETES** module, an application can call a service by a logical name instead of hardcoding individual Pod IPs:

~~~text
http://catalog-api/products/42
~~~

An HTTP client integrated with Spring Cloud LoadBalancer uses the name `catalog-api` to find candidates, pick a target, and send the request. This lesson walks through configuring the client, using the proper bean, and verifying the live call path.

The examples use the `order-service` application calling the `catalog-api` Kubernetes Service in the `demo` namespace. Target Pods serve HTTP on port `8080`. IPs and returned responses in the lesson are illustrative only.

The primary example uses Java 17 and `RestClient`. The project needs a compatible Spring Boot/Spring Cloud version set, with Spring Framework 6.1 or newer and a Spring Cloud version supporting LoadBalancer integration with `RestClient.Builder`. The `WebClient` section covers the reactive option.

## 1. One URL, two very different ways of handling the name

Consider the same URL:

~~~text
http://catalog-api/products/42
~~~

| Client making the call | How the host part is interpreted |
| --- | --- |
| Regular HTTP client | Hostname to be handled by resolver/DNS |
| Spring Cloud LoadBalancer-integrated HTTP client | Service name for LoadBalancer to look up and select a target |

In Kubernetes, a regular HTTP client may resolve `catalog-api` to a ClusterIP if namespace and DNS match. The request still succeeds, yet that is not proof that Spring Cloud LoadBalancer selected an instance.

With an integrated client, the logical name is resolved before the transport connects to the chosen target:

~~~mermaid
sequenceDiagram
    participant App as Business code
    participant Client as LoadBalancer-integrated HTTP client
    participant LB as Spring Cloud LoadBalancer
    participant Source as Instance list source
    participant Target as Selected target
    App->>Client: GET http://catalog-api/products/42
    Client->>LB: Pick target for catalog-api
    LB->>Source: Get candidate list
    Source-->>LB: host, port, and metadata
    LB-->>Client: One selected instance
    Client->>Target: GET /products/42
    Target-->>Client: HTTP response
    Client-->>App: Product data
~~~

In this model, all three parts are required: **an integrated HTTP client, LoadBalancer present, and a working candidate source**. Having just one of the three is not enough.

Spring Cloud Commons supports integrated clients via `@LoadBalanced` for the respective client types; URLs use logical service names to build the actual target address. [Spring Cloud Commons HTTP client integration docs](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html)

## 2. POD and SERVICE decide the target selected by the client

Spring Cloud Kubernetes LoadBalancer has two modes:

| Mode | Meaning in the call path |
| --- | --- |
| `POD` | Uses DiscoveryClient to find instances for the service name and picks a target from that list |
| `SERVICE` | Finds the matching Kubernetes Service and constructs the target from its DNS name and Service port |

In the POD example:

~~~text
Logical URL:
http://catalog-api/products/42

Candidates:
10.42.1.21:8080
10.42.2.35:8080

One target after selection:
http://10.42.2.35:8080/products/42
~~~

In the SERVICE model, the target can look like:

~~~text
http://catalog-api.demo.svc.cluster.local:8080/products/42
~~~

Kubernetes Service networking then participates in forwarding to a backend. The `cluster.local` domain here is assumed; a cluster may use another domain. [Kubernetes LoadBalancer documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html)

The two modes do not mean Spring always selects individual Pods directly. To explain request distribution, you must know the active mode and the actual generated target.

Also distinguish Kubernetes Service `type: LoadBalancer` from Spring Cloud LoadBalancer. One is how Kubernetes exposes a Service via cluster infrastructure; the other is the target-selection component inside a Spring application. The examples in this lesson use a ClusterIP Service.

## 3. Preparing the service and discovery source

### 3.1. Target Service

Assume `catalog-api` Pods already exist with label `app: catalog-api`, listening on `8080` and serving the product API. The Service can be declared as:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

This manifest creates only the Service object; it does not create the target application by itself.

The logical name in the URL is the `metadata.name` of the Service discovered. Do not assume the Deployment name or the target application's `spring.application.name` is used if those values differ from the Service name.

### 3.2. Caller-side dependencies

The example chooses the Fabric8 Kubernetes LoadBalancer implementation and Spring MVC for the caller application:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-loadbalancer</artifactId>
</dependency>
~~~

Versions must be managed by the project's compatible dependency set. If using Kubernetes Java Client, select the corresponding starter:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-loadbalancer</artifactId>
</dependency>
~~~

These two Kubernetes starters are two implementation options; do not add both out of habit. Inspect actual dependencies to verify LoadBalancer and required discovery are present while avoiding multiple implementations activating unintentionally.

If the architecture uses HTTP DiscoveryClient via Discovery Server, the discovery source and dependencies will differ from this direct Fabric8 example. Ensure LoadBalancer pulls the list from the intended source; do not add a direct Kubernetes client just to patch over every issue on the HTTP discovery path.

### 3.3. Illustrative configuration

~~~yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - demo
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
      loadbalancer:
        mode: POD
~~~

The configuration selects namespace `demo`, EndpointSlice on supported versions, and primary port name `http`. The ServiceAccount of an application reading the Kubernetes API directly must have permissions covering Services, EndpointSlices, and any other resources required by enabled features.

If switching to Endpoints, permissions and config must match that source. If using Discovery Server, Kubernetes read scope and read permissions live on the server. [Kubernetes DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html)

The example assumes the application runs in an environment activating the proper Kubernetes configuration. A laptop being able to read PodIPs through the API does not mean the laptop's network can call those IPs.

## 4. Primary example: LoadBalancer-integrated RestClient

`RestClient` is a synchronous HTTP client. `WebClient` serves reactive flows; `RestTemplate` appears in many legacy systems. Choose according to the application's framework version and processing model. [Spring Framework REST clients documentation](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)

### 4.1. Declaring Spring-managed builders

Create a configuration class inside a package covered by component scan:

~~~java
package example.catalog;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.web.client.RestClient;

@Configuration
public class HttpClientsConfiguration {

    @Bean("internalRestClientBuilder")
    @LoadBalanced
    public RestClient.Builder internalRestClientBuilder() {
        return RestClient.builder();
    }

    @Bean("externalRestClientBuilder")
    @Primary
    public RestClient.Builder externalRestClientBuilder() {
        return RestClient.builder();
    }
}
~~~

`@LoadBalanced` marks the builder for Spring's LoadBalancer infrastructure integration. The other builder is for URLs resolved through standard DNS/resolvers. `@Primary` selects the regular builder when injection omits a qualifier; internal calling code must explicitly specify the bean to use.

The example keeps configuration minimal to highlight the call path. In real applications, integrate Spring Boot's builder customization mechanisms for your version to retain timeouts, observability, and necessary customizers.

Do not instantiate a new builder outside the container and expect an annotation elsewhere to apply to it automatically.

### 4.2. Building the business client from the right builder

~~~java
package example.catalog;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CatalogClient {

    private final RestClient restClient;

    public CatalogClient(
            @Qualifier("internalRestClientBuilder")
            RestClient.Builder builder) {

        this.restClient = builder.clone()
                .baseUrl("http://catalog-api")
                .build();
    }

    public Product getProduct(long id) {
        return restClient.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(Product.class);
    }
}
~~~

Data record:

~~~java
package example.catalog;

public record Product(long id, String name) {
}
~~~

Assume the target API has the contract:

~~~http
GET /products/42
~~~

~~~json
{
  "id": 42,
  "name": "Keyboard"
}
~~~

Key points:

- The constructor receives a Spring-managed, integrated builder.
- `@Qualifier` explicitly selects the internal builder.
- `clone()` creates a builder for this specific client configuration, avoiding mutating the base URL on the shared builder.
- `baseUrl("http://catalog-api")` keeps the Service's logical name.
- `/products/{id}` is the business API path, not a discovery path.

Do not instantiate a new `RestClient` per request. The example creates a single reusable client inside the component.

### 4.3. Calling from the order-service controller

~~~java
package example.catalog;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductLookupController {

    private final CatalogClient catalogClient;

    public ProductLookupController(CatalogClient catalogClient) {
        this.catalogClient = catalogClient;
    }

    @GetMapping("/demo/products/{id}")
    public Product product(@PathVariable("id") long id) {
        return catalogClient.getProduct(id);
    }
}
~~~

The application needs a standard Spring Boot entry class that scans package `example.catalog` along with the corresponding discovery configuration.

When a user sends `GET /demo/products/42` to `order-service`:

~~~text
ProductLookupController
    -> CatalogClient
    -> integrated RestClient
    -> LoadBalancer chooses target for catalog-api
    -> GET /products/42 to target
    -> deserializes JSON into Product
~~~

The snippet does not yet add specific business error policies. Its purpose is to demonstrate a successful call path and where target selection occurs.

## 5. WebClient option for reactive flows

If using `WebClient`, the project needs WebFlux client support and compatible Spring Cloud LoadBalancer integration. You can include the webflux starter per project architecture; using `WebClient` does not automatically force the entire server to switch to the reactive model.

Builder declaration:

~~~java
package example.catalog;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class ReactiveHttpClientsConfiguration {

    @Bean("internalWebClientBuilder")
    @LoadBalanced
    public WebClient.Builder internalWebClientBuilder() {
        return WebClient.builder();
    }
}
~~~

Business client:

~~~java
package example.catalog;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Component
public class ReactiveCatalogClient {

    private final WebClient webClient;

    public ReactiveCatalogClient(
            @Qualifier("internalWebClientBuilder")
            WebClient.Builder builder) {

        this.webClient = builder.clone()
                .baseUrl("http://catalog-api")
                .build();
    }

    public Mono<Product> getProduct(long id) {
        return webClient.get()
                .uri("/products/{id}", id)
                .retrieve()
                .bodyToMono(Product.class);
    }
}
~~~

If used in a reactive controller, return `Mono<Product>` so the framework manages subscription along the execution flow. Merely creating a `Mono` and discarding it does not send the HTTP request.

Do not call `block()` on the event loop to turn the example synchronous. If you need a synchronous model, use a synchronous client in the appropriate place.

This is an alternative to the primary `CatalogClient` when building a reactive call flow. There is no need to implement both just to call the same API.

### Recognizing RestTemplate in existing code

For projects currently using `RestTemplate`, the same principle applies: define a bean annotated with `@LoadBalanced` and inject the right bean:

~~~java
@Bean("internalRestTemplate")
@LoadBalanced
public RestTemplate internalRestTemplate() {
    return new RestTemplate();
}
~~~

The snippet sits inside a `@Configuration` class, using `RestTemplate` from `org.springframework.web.client` with the annotations shown. A call looks like:

~~~java
restTemplate.getForObject(
        "http://catalog-api/products/{id}",
        Product.class,
        id);
~~~

Choose newer clients and upgrade paths based on the project's framework version. Avoid duplicating multiple client mechanisms when a single mechanism meets requirements.

## 6. Service name, namespace, port, and path must be right

### 6.1. A logical name is not an FQDN by default

For the discovery example, use:

~~~text
http://catalog-api/products/42
~~~

Do not blindly change it to:

~~~text
http://catalog-api.demo.svc.cluster.local/products/42
~~~

and expect LoadBalancer to still look up `catalog-api`. With an integrated client, the entire host portion can be taken verbatim as the service ID; that FQDN string is not automatically split into Service and namespace like a Kubernetes resolver.

To select a namespace, configure the discovery source with the proper scope. If you want to call an FQDN via standard DNS, use a client suited to that call path.

### 6.2. Do not hardcode a PodIP

The following URL bypasses the intended Service lookup:

~~~text
http://10.42.1.21:8080/products/42
~~~

With a regular client, it pins calls to a specific Pod and will not follow Pod replacements. With a LoadBalancer client, the IP host may even be treated as a service ID to look up.

Use a concrete address only when intentionally diagnosing or by design, with the matching client type.

### 6.3. Where does the port come from?

In POD mode, inspect `host:port` of the instance supplied by discovery. In SERVICE mode, the Service port is chosen by its corresponding config.

A Service with `port: 80` and `targetPort: 8080` does not mean you must append `:80` to every logical URL or every PodIP URL. The actual connection endpoint determines the valid port.

In this lesson, both Service and backend use `8080` to avoid mixing port-selection issues into the client integration example. When multiple ports exist, configure explicit port names and selection rules.

### 6.4. Path and query remain part of the business contract

LoadBalancer handles target selection; it does not know whether the API path is `/products/42` or `/api/v1/products/42`. A wrong path still produces 404 after successfully choosing an instance.

Use URI templates and the client's URI-building mechanism to pass values instead of uncontrolled string concatenation:

~~~java
restClient.get()
        .uri("/products/{id}?currency={currency}", id, "VND")
        .retrieve()
        .body(Product.class);
~~~

This is a call variant when the target API supports a `currency` query parameter.

## 7. Ways integration is accidentally bypassed or misused

### Creating a new client inside a business method

~~~java
RestClient client = RestClient.create();
return client.get()
        .uri("http://catalog-api/products/42")
        .retrieve()
        .body(Product.class);
~~~

This is an anti-example compared to the earlier configuration: this new client is not built from the integrated internal builder. Requests may succeed via DNS, hiding the integration mistake.

### Placing the annotation on an arbitrary method

`@LoadBalanced` is not a global directive for every URL in the application. Annotating a business method or putting the annotation on a different client does not convert a manually constructed client into a LoadBalancer client.

### Injecting the wrong builder

When both an internal builder and a regular builder exist, unqualified injection may select the `@Primary` builder. With this lesson's config, that is the external builder, so internal callers require a qualifier.

### Calling an external URL with the internal client

~~~text
https://api.partner.example/payments
~~~

If this URL passes through a LoadBalancer client, the host may be treated as service ID `api.partner.example`. Discovery will not necessarily have that ID, even when host DNS resolves normally.

Use a regular client for external URLs unless the architecture intentionally registers and routes that name through discovery.

### Dropping interceptors or filters during customization

Replacing the interceptor/filter list with a new list can strip existing integration. When adding authentication, logging, timeouts, or tracing, preserve the LoadBalancer components and re-verify the target-selection path after changes.

## 8. Target selection does not replace readiness, timeouts, and error handling

A call routed through LoadBalancer can still fail at various steps:

| Symptom | Layer to inspect first |
| --- | --- |
| No instances for service name | Logical name, namespace, filters, RBAC, and discovery data |
| UnknownHostException on logical name | Client bypassed integration, or selected target uses DNS and DNS failed |
| Connection refused to PodIP | Port, application process, and Pod lifecycle |
| Connect/read timeout | Network path, resources, and target response time |
| HTTP 404 | Target received request, but path contract may be wrong |
| HTTP 401/403 from target application | Business API authentication/authorization |
| JSON deserialization error | Data contract or returned payload differs from expectations |

The exception type or HTTP status when no instance is found can vary across clients and versions. Preserve the root cause for diagnostics; do not turn every error into `null` or an empty list.

Readiness lets the discovery source exclude unready backends per policy, yet data updates carry latency. A recently stopped Pod may still appear in a stale list. Combine discovery updates, timeouts, and proper shutdown behavior.

Configure timeouts on the actual transport used by the client. `@LoadBalanced` does not automatically create a business-appropriate timeout budget.

Retry is also a separate configuration. Do not assume a failed request will always shift to another Pod. When enabling retries, bound attempt count, total duration, and eligible error types; for order-creation or payment operations, account for idempotency to prevent duplicate business side effects.

HTTPS requires matching scheme, port, target secure status, and certificates. Calling a PodIP directly can impose different certificate verification requirements than calling a Service name; changing the load-balancing algorithm will not fix a TLS error.

## 9. Verifying the client actually uses LoadBalancer

The steps below are for a lab environment with the caller app, target service, and appropriate access already in place.

### Step 1: Confirm Kubernetes data

~~~sh
kubectl -n demo get service catalog-api -o yaml
kubectl -n demo get pods -l app=catalog-api -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog-api -o yaml
~~~

Cross-check selector, port names, addresses, readiness conditions, and namespace. If the client reads Endpoints, inspect that resource rather than only checking EndpointSlices.

### Step 2: Inspect the list supplied by discovery

In diagnostic code, you can read:

~~~java
List<ServiceInstance> candidates =
        discoveryClient.getInstances("catalog-api");
~~~

These types belong to `java.util.List` and `org.springframework.cloud.client`; `discoveryClient` is an injected `DiscoveryClient` bean. Log only necessary fields such as service ID, host, and port.

In POD mode, this list helps cross-check the target source for LoadBalancer. If caches, filters, or custom suppliers sit downstream of discovery, the final candidate list may differ; inspect those configs as well.

### Step 3: Check which client bean is being used

Verify `CatalogClient` receives `internalRestClientBuilder` and no new client creation appears in the call path. Check dependencies and auto-configuration conditions if integration is not active.

You can temporarily enable appropriate logging for the package:

~~~yaml
logging:
  level:
    org.springframework.cloud.loadbalancer: DEBUG
~~~

Log contents depend on version; do not assume this logger always prints the final URL. When needed, use instrumentation or client/LoadBalancer observation points to record the selected instance.

### Step 4: Observe which Pod receives requests

The target application can provide an observation endpoint in a test environment:

~~~java
package example.catalog;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ReplicaInspectionController {

    @GetMapping("/internal/whoami")
    public ReplicaView whoAmI() {
        String hostname = System.getenv("HOSTNAME");
        return new ReplicaView(hostname == null ? "unknown" : hostname);
    }

    public record ReplicaView(String pod) {
    }
}
~~~

This snippet lives in `catalog-api`. It assumes `HOSTNAME` reflects the host/Pod name in the lab environment; if the environment does not supply it that way, pass the Pod name via a suitable mechanism or inspect backend logs.

Send requests to `/internal/whoami` through the integrated HTTP client itself and compare results against target-selection logs. Do not replace the client with a direct curl command and treat it as verifying the same call path.

### Step 5: Observe multiple calls and list changes

Send multiple requests through `CatalogClient` or an equivalent observation path. Inspect the selected target, receiving Pod, and errors on each call.

Do not expect two consecutive requests to always hit two different Pods. Algorithms, multiple caller processes, caches, retries, SERVICE mode, and connections can make observed behavior differ from simple strict alternation.

In the test environment, also observe when a backend becomes ineligible to receive traffic. Wait for data to converge via the actual mechanism and confirm the client updates its target. A single successful call does not prove list-change tracking works.

## 10. Applying Spring Cloud Kubernetes features within the right scope

Calling a service name through a LoadBalancer-integrated HTTP client requires a reason for the application to choose targets, such as using the instance list or metadata-driven policies.

If you only need to send requests through a stable Kubernetes Service, a regular HTTP client with DNS may meet the requirement. In that case, do not use DNS success to conclude Spring Cloud LoadBalancer infrastructure is integrated.

ConfigMap or Secret can provide base URLs, client settings, or credentials when required by the architecture. However, config updates do not create an integrated bean by themselves, and changing a config file does not guarantee an already-built client picks up a new base URL automatically. Configuration Watcher must be evaluated against the application's actual configuration reload mechanism.

Before considering the call path complete, verify four points: **the URL uses the right service ID, business code injects the right client, the candidate source provides valid targets, and requests actually reach the selected target with the proper port and path**.
