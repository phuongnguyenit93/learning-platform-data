# @EnableFeignClients, @FeignClient, name, contextId, and Target URL

## 1. Why Must We Distinguish Client Name, Configuration Context, and Actual Address?

In the **Spring Cloud OpenFeign** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is to build a reliable HTTP client for integrating external services: declaring URIs, methods, and headers consistently; routing to the right target system; managing authentication, timeouts, retries, and connections; classifying errors; and observing and testing abnormal network conditions.

Spring Cloud OpenFeign allows declaring HTTP calls using a **Java interface**. Instead of writing request-sending code everywhere, the application defines an interface, annotates it with `@FeignClient`, and lets Spring create a proxy that executes the request when a method is called.

This concise declaration easily leads to several misconceptions:

1. Treating `name` as the actual hostname, even though it may only be a **service ID** for load balancing or a logical client name.
2. Treating `contextId` as the target URL, even though it primarily **identifies a dedicated configuration context** for the Feign client.
3. Assuming that setting `url` in both the annotation and YAML means YAML always wins; in reality, **the annotation URL takes precedence** in that case.
4. Assuming that adding `@FeignClient` is enough for Spring to scan the bean, while forgetting to enable `@EnableFeignClients` or scanning the wrong package.
5. Assuming that a client without a URL will automatically know the server IP; in reality, a load-balancing/service-discovery mechanism or configured instance list is required.
6. Creating two interfaces with the same `name` without distinct `contextId` values, causing configuration or bean conflicts.
7. Using a single shared authentication configuration across multiple upstreams, accidentally sending a token to the wrong destination.

A practical example: an application calls Catalog and Billing. Catalog has different staging/production environment URLs; Billing requires a dedicated token audience and a short timeout. Setting `name`, `contextId`, `url`, and bean scanning boundaries properly prevents requests from being routed to the wrong target while keeping connection and error policies isolated.

**Version scope:** the illustrative code follows Java 17+, Spring Boot 3.x with Spring Cloud OpenFeign 4.x, and the corresponding model in newer documented versions. Property names in the examples use the `spring.cloud.openfeign.*` namespace, **not** the `feign.client.*` namespace from older releases. Before adding dependencies, consult the project's own Spring Boot/Spring Cloud BOM compatibility table; do not mix arbitrary versions.

## 2. Execution Model: Annotations, Feign Proxy, and Transport

~~~mermaid
flowchart TD
    A["Spring Boot starts"] --> B["@EnableFeignClients scans interfaces"]
    B --> C["@FeignClient name / contextId / url"]
    C --> D["Feign client bean and named child context"]
    D --> E["Encoder, Decoder, Contract, Interceptor, Client"]
    E --> F["Application injects interface and invokes method"]
    F --> G["Build RequestTemplate: method, path, query, headers, body"]
    G --> H{"Direct target URL configured?"}
    H -- "Yes" --> I["Route directly to URL from annotation/config"]
    H -- "No" --> J["Use service ID name"]
    J --> K["LoadBalancer and instance list"]
    K --> L["Selected Host/IP:port"]
    I --> M["HTTP transport: DNS, TCP, TLS, pool"]
    L --> M
    M --> N["HTTP response or network error"]
    N --> O["Decode T/ResponseEntity or throw exception"]
~~~

Three layers need to be distinguished:

| Layer | Components | Responsibility |
| --- | --- | --- |
| Declaration | `@FeignClient`, `@GetMapping`, `@PostMapping`, `@PathVariable` | HTTP method, path, input data, and Java contract |
| Client organization | `@EnableFeignClients`, `name`, `contextId`, Feign configuration | Proxy registration, context/bean creation, and target resolution |
| Transport | Feign `Client`, Apache HttpClient 5 or other transport, LoadBalancer | Connections, TLS/proxy, sockets, requests, responses, and retries at appropriate layers |

A Feign interface is a **client-side contract**, not a Spring MVC controller receiving inbound requests. A `@GetMapping` on a Feign interface describes an outbound call.

### 2.1. Named Client and Child Context

For each Feign client, Spring Cloud provides a set of components (often called an *ensemble*), which may include:

- `Encoder` to turn the request body into bytes.
- `Decoder` to convert the response body into a Java object.
- `Contract` to interpret annotations such as `@GetMapping` and `@RequestParam`.
- `RequestInterceptor` to add permitted headers.
- The underlying `Client` to execute the HTTP request.
- Additional beans for retries, logging, observation, and circuit breakers when configured.

Many configurations are created based on `FeignClientsConfiguration`. `contextId` gives a distinct identifier to this configuration set, especially when **two interfaces share the same service ID** but require different encoders, timeouts, or interceptors.

## 3. Maven/Gradle Dependencies and Enabling Feign Clients

### 3.1. OpenFeign Starter

With a Spring Cloud BOM matching the Spring Boot version in use, the basic dependency is:

~~~xml
<!-- Specific version is managed by the project's Spring Cloud BOM. -->
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
</dependency>
~~~

Or with Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
}
~~~

**Do not pin an arbitrary dependency version in snippets.** This example assumes the project already uses Spring Cloud dependency management from the appropriate release train. When using service ID + load balancing, `spring-cloud-starter-loadbalancer` may need to be added explicitly because it is an optional dependency.

~~~groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
    implementation 'org.springframework.cloud:spring-cloud-starter-loadbalancer'
}
~~~

The LoadBalancer dependency **does not generate a server list on its own**. You also need a discovery client, static instance configuration, or a `ServiceInstanceListSupplier`/equivalent mechanism.

### 3.2. @EnableFeignClients Registers Proxies

Example of an application with a client interface `CatalogFeignClient`:

~~~java
package com.example.integration;

import com.example.integration.client.CatalogFeignClient;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = CatalogFeignClient.class)
public class IntegrationApplication {
    public static void main(String[] args) {
        SpringApplication.run(IntegrationApplication.class, args);
    }
}
~~~

`@EnableFeignClients` enables scanning and registering Feign interfaces. Specify `clients = ...` when you want to explicitly list interfaces, especially in multi-module projects or when packages are not under the application class's package tree.

An alternative approach:

~~~java
@SpringBootApplication
@EnableFeignClients(
        basePackages = "com.example.integration.client")
public class IntegrationApplication {
    // main(...) is the same as in the previous example.
}
~~~

Do not copy both `IntegrationApplication` classes into the same project; these are two **alternative options**.

### 3.3. When to Use clients, basePackages, or basePackageClasses?

| Specification Method | Strengths | Risks When Misused |
| --- | --- | --- |
| `@EnableFeignClients` without arguments | Concise, scans from the package related to the configuration class | May miss Feign interfaces in other packages/modules |
| `basePackages = "..."` | Scans one or more explicit packages | Typo in package name results in no client beans |
| `basePackageClasses = ...` | Uses a class/interface as a package marker, refactor-friendly | Scans the entire package containing the marker class, not just one client |
| `clients = ...` | Exact list of interfaces, easy to control | Must add new interfaces to the list |

In multi-module structures, scanner configuration is a common cause of *No qualifying bean of type ...* errors. Do not fix this by placing `@Component` on the Feign interface; fix the client registration instead.

### 3.4. Do Not Initialize Feign Clients Too Early

Avoid invoking a Feign client while the Spring context is still in early configuration processing, especially from a `FactoryBean` or bean-creation logic with circular dependencies. Creating a Feign client can trigger child context initialization. If lazy bean lookup is needed, Spring recommends considering `ObjectProvider<T>` or restructuring the lifecycle rather than calling an external API in a configuration constructor.

## 4. @FeignClient: Routing-Related Attributes

A minimal interface:

~~~java
package com.example.integration.client;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

record ItemDto(String sku, String name) {}

@FeignClient(name = "catalog-provider")
public interface CatalogFeignClient {

    @GetMapping("/v1/items/{sku}")
    ItemDto findBySku(@PathVariable("sku") String sku);
}
~~~

The snippet above has only `name`, without `url`. It **does not specify a static host**; when invoked, the system must resolve the service ID according to the configured load-balancing/instance-selection mechanism.

### 4.1. Table of Key Attributes

| Attribute | Function | Question to Ask |
| --- | --- | --- |
| `name` | Logical/named client name; may act as service ID for LoadBalancer | Is this a discovered service or simply a direct-URL client name? |
| `value` | Alias for `name` | Is it used consistently? |
| `contextId` | Distinguishes configuration context/bean alias per client | Are there multiple interfaces sharing `name` with different configurations? |
| `url` | Explicitly specified target URL | Is this intentionally bypassing service discovery/load balancing? |
| `path` | Additional path prefix for method requests | Do the prefix and path duplicate `/v1`? |
| `configuration` | Dedicated configuration for the Feign client | Is this bean accidentally component-scanned as a global default? |
| `qualifiers` | Aliases supporting qualified injection of the client bean | Do beans need to be disambiguated by name? |
| `dismiss404` | Enables special handling of HTTP 404 by the decoder | Do we genuinely want 404 to bypass the default error path? |
| `fallback`/`fallbackFactory` | Defines fallback when integrated with an appropriate circuit breaker | Is this masking outages or returning invalid data? |

In modern Spring Cloud OpenFeign, **do not rely on `url` alone**: `name` still needs to be set. `contextId` does not replace `url`, and `name` does not guarantee that a DNS hostname with the same name exists.

### 4.2. Complete Example with Direct URL

~~~java
package com.example.integration.client;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient",
        url = "${partners.catalog.base-url}")
public interface CatalogReadClient {

    @GetMapping(
            value = "/v1/items/{sku}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ItemDto> findItem(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Correlation-ID") String correlationId);
}
~~~

Application properties:

~~~yaml
partners:
  catalog:
    base-url: https://catalog.partner.example
~~~

When the caller invokes:

~~~java
ResponseEntity<ItemDto> response =
        catalogReadClient.findItem("SKU-17", "corr-7f8a");

int httpStatus = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
ItemDto item = response.getBody();
~~~

`catalogReadClient` in the last snippet is the bean injected into the service. When Spring creates the client, the placeholder `${partners.catalog.base-url}` is resolved from the `Environment`.

**Important:** with `url` in the annotation, the Feign target is the provided URL. LoadBalancer is not used to select an instance by `name` for this request. `name` still serves to identify the client and its associated configuration, but it **does not force routing through discovery**.

## 5. Distinguishing name, contextId, URL, and Java Interface Name

One interface can contain four different names:

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient",
        url = "${partners.catalog.base-url}")
public interface CatalogReadClient {
    // HTTP methods...
}
~~~

| Component | Illustrative Value | Meaning |
| --- | --- | --- |
| Java interface | `CatalogReadClient` | Type that the service injects |
| `name` | `catalog-provider` | Logical name or service ID when using discovery |
| `contextId` | `catalogReadClient` | Identifier for the Feign client's configuration set in context |
| `url` | `https://catalog.partner.example` after resolution | Concrete HTTP destination to connect to |

### 5.1. name Is Neither a URL Nor Simply a Bean Name

Spring documentation describes `name` as the name of the **named client**. When there is no direct URL, it typically corresponds to the **service ID** that LoadBalancer uses to look up the server list.

The Feign bean injected by the application is usually identified by the **fully qualified name of the Java interface**; `qualifiers` can provide aliases. Therefore, changing `name` from `catalog-provider` to `catalog-read` is not equivalent to changing the Java type `CatalogReadClient`, and changing `contextId` does not automatically change the target server.

### 5.2. Is contextId Really Needed for Every Client?

If the application has only a single client for the `catalog-provider` service, setting `contextId` may not be necessary. However, if multiple interfaces share the same `name` and each needs its own policy, explicitly setting `contextId` prevents conflicts between configuration bean names and configuration contexts.

Conventional recommendations:

- `name`: use a stable dependency/service ID name, e.g. `inventory-provider`.
- `contextId`: use a name for the specific **client role/instance**, e.g. `inventoryReadClient` and `inventoryWriteClient`.
- `url`: select the configuration source per environment; do not hardcode secrets or staging URLs into production code.
- `qualifiers`: only use when injection requires specific aliases.

Do not put different URLs into `contextId` expecting Spring to route traffic; `contextId` is not a routing parameter.

## 6. Four Cases for Determining the Target URL

This is the most important table when diagnosing "why did the request go to the wrong server."

| URL on `@FeignClient` | URL at `spring.cloud.openfeign.client.config.<clientId>.url` | Chosen Target | Load Balancing by name? |
| --- | --- | --- | --- |
| Present | Absent | Annotation URL | No |
| Present | Present | **Annotation URL wins**; the URL property is not used for this target | No |
| Absent | Present | URL from configuration property | No |
| Absent | Absent | Uses `name` to resolve service instances | Yes, when LoadBalancer and an appropriate instance source are integrated |

### 6.1. Case A: URL in Annotation

~~~java
@FeignClient(
        name = "catalog-provider",
        url = "https://catalog.partner.example")
public interface CatalogClient {
    @GetMapping("/health")
    String health();
}
~~~

This approach is simple for a static host, but awkward when each environment uses a different address. Usually, a **placeholder** should be chosen:

~~~java
@FeignClient(
        name = "catalog-provider",
        url = "${partners.catalog.base-url}")
public interface CatalogClient {
    @GetMapping("/health")
    String health();
}
~~~

When both the annotation and the Feign URL configuration property are set, **the annotation takes precedence**. Do not try to change the endpoint via `spring.cloud.openfeign.client.config.catalog-provider.url` if the annotation still declares another URL.

### 6.2. Case B: URL Only in Configuration

This is a convenient option when you want to change the URL per environment without modifying the annotation:

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient")
public interface CatalogReadClient {
    @GetMapping("/v1/items/{sku}")
    ItemDto findItem(@PathVariable("sku") String sku);
}
~~~

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            url: https://catalog.partner.example
            connectTimeout: 3000
            readTimeout: 8000
            loggerLevel: basic
~~~

In this example, the property key uses `catalogReadClient`, which is the client identifier chosen via `contextId`. For clients without a separate `contextId`, the client name is typically used for the key. **Verify the actual key**, especially when multiple interfaces share the same `name`: placing all URLs under the shared service name may fail to configure each proxy as intended.

The `connectTimeout` and `readTimeout` numbers in the example are in **milliseconds** per Feign properties; they are not the total deadline for the entire business operation, retries, or body parsing.

### 6.3. Case C: No URL Declared, Using Service Discovery

~~~java
@FeignClient(name = "inventory-service")
public interface InventoryClient {
    @GetMapping("/v1/stock/{sku}")
    StockDto stock(@PathVariable("sku") String sku);
}
~~~

When there is no direct URL, Spring Cloud LoadBalancer uses `inventory-service` as the service ID to select an instance from the configured source.

Example of a fixed instance list for a lab environment:

~~~yaml
spring:
  cloud:
    discovery:
      client:
        simple:
          instances:
            inventory-service:
              - uri: http://inventory-a.internal:8080
              - uri: http://inventory-b.internal:8080
~~~

The example above also assumes the application has `spring-cloud-starter-loadbalancer` and that the hostnames are reachable from the runtime environment. When using a service registry (Eureka, Consul, etc.) or another supplier, configure the instance source according to that system, not with the same lab YAML.

**Having neither discovery nor static instances does not mean "Spring automatically resolves the DNS hostname `inventory-service` successfully."** Without LoadBalancer or available instances for the service ID, calls may fail instead of inventing a suitable host.

### 6.4. Case D: URL Present in Both Annotation and Property

~~~java
@FeignClient(
        name = "inventory-service",
        url = "https://fixed.example.net")
public interface InventoryClient {
    @GetMapping("/health")
    String health();
}
~~~

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            url: https://other.example.net
~~~

The target is selected by the **annotation** in this case. The URL property configuration is not a default override for `url` on the annotation. When you need a single source of truth that varies by profile, choose either the URL property **or** an annotation placeholder pointing to a property, and avoid configuring both places with conflicting meanings.

## 7. path, URI Variables, and Avoiding Incorrect Addresses

`@FeignClient(path = "/v1")` adds a path prefix to the mappings inside the interface.

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogV1Client",
        url = "${partners.catalog.base-url}",
        path = "/v1")
public interface CatalogV1Client {

    @GetMapping("/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);

    @GetMapping("/items")
    java.util.List<ItemDto> search(
            @RequestParam("q") String keyword);
}
~~~

With origin URL `https://catalog.partner.example`, calling `find("SKU-17")` targets the path `/v1/items/SKU-17`. Do not duplicate `/v1` across a base URL that already includes a path prefix, the `path` attribute, and `@GetMapping` unless intentional.

### 7.1. A URI Variable Is Not a Raw Path

A SKU like `A/B` is an error-prone example:

~~~java
catalog.find("A/B");
~~~

In an HTTP URL, `/` is the path segment separator. Spring Cloud OpenFeign has configuration related to slash encoding, such as `spring.cloud.openfeign.client.decode-slash` with specific semantics; do not assume Feign uses the exact same encoding mode as Spring `RestClient`/`WebClient`.

For identifiers with reserved characters:

1. Check whether the upstream contract allows `/`, `%`, or `?` in IDs.
2. Write tests against an HTTP test server to inspect the **actual request target** before and after decoding.
3. Avoid double-encoding, such as `%2F` being sent as `%252F`.
4. Do not construct URLs by concatenating raw input into unbounded host/path/query strings.

For query strings, use `@RequestParam` and the Spring MVC contract instead of manually concatenating `?q=...&page=...`:

~~~java
@GetMapping("/items")
java.util.List<ItemDto> search(
        @RequestParam("q") String keyword,
        @RequestParam("page") int page);
~~~

When an endpoint accepts multiple values with the same key, verify the representation expected by the server (e.g., repeated `tag` parameters vs. `tag=a,b`) and configure the appropriate encoder.

## 8. Two Feign Clients with the Same name but Different contextId

A server-side `inventory-service` may be shared while serving two distinct responsibilities:

- A read client with a short timeout and GET-only operations.
- A write client for stock adjustments, with special authentication, an idempotency key, and a longer timeout.

If both interfaces only declare:

~~~java
@FeignClient(name = "inventory-service")
public interface InventoryReadClient { /* ... */ }

@FeignClient(name = "inventory-service")
public interface InventoryWriteClient { /* ... */ }
~~~

there is a risk of named configuration context/bean conflicts. The standard way to distinguish them is by adding `contextId`:

~~~java
@FeignClient(
        name = "inventory-service",
        contextId = "inventoryReadClient",
        configuration = InventoryReadFeignConfig.class)
public interface InventoryReadClient {

    @GetMapping("/v1/stock/{sku}")
    StockDto stock(@PathVariable("sku") String sku);
}

@FeignClient(
        name = "inventory-service",
        contextId = "inventoryWriteClient",
        configuration = InventoryWriteFeignConfig.class)
public interface InventoryWriteClient {

    @PostMapping("/v1/adjustments")
    AdjustmentDto adjust(
            @RequestBody AdjustmentCommand command,
            @RequestHeader("Idempotency-Key") String key);
}
~~~

`InventoryReadFeignConfig` and `InventoryWriteFeignConfig` are dedicated configuration classes defined by the application. If they are scanned as global `@Configuration` classes in the parent context, their encoder/interceptor/decoder beans can become defaults for other Feign clients. Place client configuration classes in a package outside the default component scan scope, or manage them with appropriate exclusions.

### 8.1. Two Separate URL Properties Despite the Same Service Name

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryReadClient:
            url: https://inventory.partner.example
            connectTimeout: 2000
            readTimeout: 4000
          inventoryWriteClient:
            url: https://inventory.partner.example
            connectTimeout: 3000
            readTimeout: 12000
~~~

Both hit the same origin, but **each `contextId` has its own configuration**. This example uses direct URLs from properties, so **it does not go through service-instance load balancing** even though `name` is identical.

If you want to use LoadBalancer with service ID `inventory-service`, omit `url` from both the annotations and properties of both clients, and configure an instance source for `inventory-service`. Distinguishing `contextId` **does not** change the service ID.

### 8.2. contextId Does Not Provide Absolute Security Isolation

Different `contextId` values separate Feign configurations, but beans from the parent Spring context may still be inherited. If the application declares a global `RequestInterceptor` that attaches a bearer token, different Feign clients may still share it.

To isolate authentication per target:

- Configure interceptors per Feign client.
- Scope tokens to the appropriate audience/host and permissions.
- Do not place client-specific interceptors inside the global component scan area unintentionally.
- Test that client A **does not** send client B's `Authorization` header.
- Review parent context bean inheritance if deeper configuration isolation is needed.

## 9. @FeignClient.configuration and defaultConfiguration: Where Do Policies Live?

There are three common configuration sources:

| Source | Scope | Example |
| --- | --- | --- |
| `@FeignClient(configuration = ...)` | One client or one named context | Dedicated Encoder, ErrorDecoder, Retryer |
| `@EnableFeignClients(defaultConfiguration = ...)` | Default policy for all clients created by that mechanism | Controlled default interceptor/tracing |
| `spring.cloud.openfeign.client.config.<id>.*` | Per-client configuration from `Environment` | URL, timeouts, logger level, appropriately declared encoder/decoder |

If both properties and a Feign configuration class set the same value, **properties generally take precedence** by default. You can reverse this precedence via `spring.cloud.openfeign.client.default-to-properties=false` in supported versions; do not adjust it without understanding the impact across all clients.

### 9.1. Example of a Client-Specific Configuration Class

~~~java
package com.example.integration.feignconfig;

// Place this package outside global component scan when client-specific config is desired.
import feign.Logger;
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class InventoryReadFeignConfig {

    @Bean
    public Retryer readRetryer() {
        return Retryer.NEVER_RETRY;
    }

    @Bean
    public Logger.Level readLogLevel() {
        return Logger.Level.BASIC;
    }
}
~~~

This class is passed to `@FeignClient(configuration = InventoryReadFeignConfig.class)`. `@Configuration` is not strictly required in all cases; the goal is to avoid creating application-wide configuration beans through accidental scanning. Verify interactions with beans of the same type in the parent context.

**Logging policy:** Feign's `Logger.Level.BASIC` may log the method, URL, status, and elapsed time. Even the URL can contain query tokens or sensitive data; do not enable `HEADERS` or `FULL` in production arbitrarily, and do not assume `BASIC` is safe by default if URIs contain PII. Spring Cloud OpenFeign's logger typically emits output only when the interface's logger is set to `DEBUG`.

### 9.2. Default Headers Can Be Wrong for Multi-Tenant Flows

Spring Cloud OpenFeign supports configuring default headers and default query parameters per client. That works well for values **constant across the whole client**, such as an API version or application name, but is inappropriate for:

- Bearer tokens with their own lifecycle.
- User/tenant IDs that vary per request.
- Idempotency keys for a logical operation.
- New request/correlation IDs per call.

Dynamic values should be passed via `@RequestHeader` or a `RequestInterceptor` with an explicit scope and token provider.

## 10. Protecting Authorization and Headers When Selecting Target URLs

Example of a Billing Feign interface:

~~~java
@FeignClient(
        name = "billing-provider",
        contextId = "billingClient",
        url = "${partners.billing.base-url}")
public interface BillingClient {

    @PostMapping(
            value = "/v1/invoices",
            consumes = "application/json")
    InvoiceDto createInvoice(
            @RequestBody CreateInvoice command,
            @RequestHeader("Authorization") String bearer,
            @RequestHeader("Idempotency-Key") String key);
}
~~~

In this example, `InvoiceDto` and `CreateInvoice` are DTOs defined by the application according to the upstream contract. The adapter layer must ensure `bearer` is obtained from a valid token provider for **Billing**, never passing a Catalog token.

A safe policy:

1. Bind each client to an allowed origin/audience.
2. Production URLs must come only from controlled configuration, never arbitrary user input.
3. Redirect handling must be restricted so tokens are not forwarded to untrusted hosts/schemes.
4. Do not write a `RequestInterceptor` that automatically attaches a secret to every Feign client application-wide.
5. Do not log raw `Authorization`/`Cookie`/API keys, query tokens, or sensitive response bodies.
6. With mTLS, truststore, hostname verification, and proxy settings must be configured on the actual HTTP transport; do not disable TLS verification to "fix" connection errors.

**Critical security note:** a `@FeignClient(name = "billing-provider")` can still call a **different URL** if the URL property is misconfigured. A logical name is not a security boundary and does not validate hostnames. Validate scheme/host/port for environment URLs and enforce network egress policies as well.

## 11. Configuring Environment URLs Without Changing Java Code

One way to organize development, staging, and production environments is to place the URL in **Spring configuration properties** rather than hardcoding addresses in annotations.

Interface:

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient")
public interface CatalogReadClient {
    @GetMapping("/v1/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
~~~

Common and production configurations:

~~~yaml
# application.yml (values can be overridden by profile/environment)
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            connectTimeout: 3000
            readTimeout: 8000
            loggerLevel: basic
~~~

~~~yaml
# application-prod.yml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            url: https://catalog.partner.example
~~~

For staging, the same key can point to `https://catalog-staging.partner.example`. This keeps the Java contract unchanged while varying the target per environment.

**Do not guess which profile is active:** write tests verifying that the `Environment` actually selects the final URL. If neither the annotation **nor** the config provides a URL, the client may fall back to the service ID + LoadBalancer branch. For an internet partner without discovery, that is usually a serious misconfiguration rather than a helpful fallback.

### 11.1. Placeholders and Resolution Lifecycle

Placeholders can be used directly in the annotation:

~~~java
@FeignClient(
        name = "catalog-provider",
        url = "${partners.catalog.base-url}")
public interface CatalogClient {
    // ...
}
~~~

Starting with Spring Cloud OpenFeign **4.x**, `@FeignClient` attribute values are typically resolved **eagerly** during bean creation to support AOT. If a placeholder is missing or the URL is invalid, the application may fail fast at startup — which is better than discovering it when handling production requests.

The property `spring.cloud.openfeign.lazy-attributes-resolution=true` can alter resolution mode for special cases, such as Spring Cloud Contract tests. Do not enable lazy resolution merely to hide configuration errors. For AOT/native image applications, check version-specific constraints around eager/lazy/refresh resolution.

### 11.2. Are Runtime URL Changes Automatic?

Do not assume that updating a property source immediately changes the URL for all Feign clients.

Spring Cloud OpenFeign provides a mechanism to refresh URLs **from configuration properties** when `spring.cloud.openfeign.client.refresh-enabled=true` is configured with appropriate refresh integration, but this feature is **disabled by default**. Refresh has constraints with AOT/native builds and is not equivalent to changing the URL in an annotation.

If the target must change per request, that is a different design requirement carrying risks of SSRF, credential leakage, and misdirected connections. Do not use `contextId` as a runtime host-selection parameter.

## 12. Using name with Service Discovery and Spring Cloud LoadBalancer

### 12.1. When name Is a Service ID

~~~java
@FeignClient(name = "shipping-service")
public interface ShippingClient {
    @GetMapping("/v1/shipments/{id}")
    ShipmentDto find(@PathVariable("id") String id);
}
~~~

At runtime, the name `shipping-service` acts as the key for LoadBalancer to pick an instance, for example:

~~~text
shipping-service
  ├── http://shipping-a.internal:8080
  ├── http://shipping-b.internal:8080
  └── http://shipping-c.internal:8080
~~~

When load balancing and an instance source are present, requests can be distributed according to the configured policy. If LoadBalancer is missing or the instance list is empty, calls may fail; there is **no guarantee** that the hostname `shipping-service` resolves via DNS in every environment.

### 12.2. Comparing Direct URL and Service ID

| Criterion | Direct URL | name/service ID + LoadBalancer |
| --- | --- | --- |
| Where host is chosen | Annotation/property URL | Instance list and LB policy |
| Easy for internet partners | Yes, when endpoint is fixed | Usually does not need discovery |
| Suitable for multiple internal replicas | Can go through a partner's gateway | Yes, if discovery/instance source manages replicas |
| Load balancing in Feign client | Not by `name` | Yes, when integration is set up |
| Changing hostname | Update URL config/deploy or conditional refresh | Discovery/LB can update instances |
| Primary failure modes | Wrong URL, DNS/TLS/proxy, disallowed host | No instances, discovery failure, poor LB route choice |
| Security | Host allowlist and TLS per target | Trust boundary and TLS per service instance |

This distinction directly affects timeouts and retries: a `GET` may pick a new host on a subsequent attempt, whereas a non-idempotent `POST` must not duplicate transactions merely because LB has multiple replicas.

## 13. Transport, Timeouts, Retries, and Connection Pooling

Feign is a declarative layer. Timeouts, TLS, proxies, connection pools, and HTTP versions depend on the underlying **Feign Client implementation**.

In documented Spring Cloud OpenFeign 4.x/5.x versions:

- If `Spring Cloud LoadBalancer` is present, Feign can use `FeignBlockingLoadBalancerClient` to choose an instance.
- Apache **HttpClient 5** can be used as the transport when the corresponding dependency is on the classpath and the feature is not disabled.
- Apache HttpClient **4** is no longer supported in Spring Cloud OpenFeign 4's corresponding integration.
- Properties exist for timeouts and pools; exact names and defaults must be verified against the specific release train.

### 13.1. Timeouts in YAML

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            connectTimeout: 3000
            readTimeout: 8000
            loggerLevel: basic
~~~

Interpretation:

| Property | Purpose | What It Is Not |
| --- | --- | --- |
| `connectTimeout` | Limits connection establishment time per transport | Deadline for the entire request + retries |
| `readTimeout` | Limits waiting for response data per transport | Limit for the entire business workflow |
| `loggerLevel` | Controls Feign logging detail when an appropriate logger is enabled | Replacement for tracing/metrics |
| HC5 pool properties | Limits total/per-route connections, TTL, etc. per backend | Guarantee against stale sockets |

Set timeouts based on **upstream SLOs and caller deadlines**. If a request fails after sending a `POST`, the server may have received the data and committed; a timeout does not mean the server definitely did not process it.

### 13.2. Spring Cloud OpenFeign Does Not Retry by Default Like Feign Core

In Spring Cloud OpenFeign, a `Retryer.NEVER_RETRY` bean is provided by default. This **differs from Feign core**, which has default retry behavior for certain I/O errors. Therefore, do not infer from the library name that "Feign automatically retries every network failure."

If retries are desired, an explicit policy is required:

1. Classify HTTP statuses and network errors.
2. Specify maximum attempts, backoff, jitter, and total deadline.
3. Verify that the request body can be replayed safely.
4. For operations with side effects, use idempotency keys or reconciliation.
5. Recognize that retries inside the transport or load balancer can make actual attempts exceed the method invocation count.
6. Do not automatically retry `401/403/404/422` unless the contract specifies a special rule.

### 13.3. Response Body and Resources

For Feign methods returning `ItemDto` or `ResponseEntity<ItemDto>`, the decoder normally consumes the response body via the library's lifecycle. If code uses low-level `feign.Response`, raw streams, or a custom decoder, it must manage closing the body and bounding data sizes. Never read an unbounded HTML error body just to log it.

A shared HTTP client should use an appropriately sized connection pool and close with the application lifecycle. Do not create a new Feign builder/transport/client per request to work around transient network issues.

## 14. Error Handling: HTTP Status, Transport, and Business Outcomes

A Feign method may:

- Return a DTO after receiving a 2xx status and decoding successfully.
- Return `ResponseEntity<T>` when status, headers, and body are needed on success.
- Throw `FeignException` or an exception mapped by `ErrorDecoder` if the upstream returns an error status according to policy.
- Throw a transport/retryable exception on DNS, TCP, TLS, timeout, or socket errors.
- Return an HTTP-successful DTO whose business payload is `REJECTED`, `PENDING`, or missing required fields.

### 14.1. Classification Table

| Situation | Category | Example Handling |
| --- | --- | --- |
| HTTP 404 not found | HTTP_STATUS | Map to not found if domain permits |
| HTTP 429 with Retry-After | HTTP_STATUS / RATE_LIMIT | Bounded retry if safe and within deadline |
| HTTP 503 | HTTP_STATUS | Observe upstream, apply circuit breaker/retry per policy |
| DNS failure or connection refused | TRANSPORT | Do not fabricate HTTP 500; record controlled cause |
| Invalid TLS certificate | TLS | Fix truststore/host config; do not disable verification |
| HTTP 200 but invalid JSON schema | DECODE / CONTRACT | Do not treat as business success |
| HTTP 202 with operation ID | PENDING | Track operation; do not mark completed |
| Timeout after POST creating payment | UNKNOWN REMOTE OUTCOME | Reconcile or ensure idempotency before retrying |

### 14.2. Retaining Bounded Metadata

Example of an application adapter wrapping Feign exceptions:

~~~java
import feign.FeignException;

public final class CatalogGateway {
    private final CatalogReadClient client;

    public CatalogGateway(CatalogReadClient client) {
        this.client = client;
    }

    public ItemDto find(String sku) {
        try {
            return client.find(sku);
        } catch (FeignException.NotFound e) {
            throw new ItemNotFoundException();
        } catch (FeignException e) {
            int status = e.status(); // May not have an HTTP status for transport errors.
            throw new UpstreamCatalogException(status, e);
        }
    }
}
~~~

`ItemNotFoundException` and `UpstreamCatalogException` are **application-defined** domain exceptions with safe messages that retain the internal cause. Do not log `e.contentUTF8()`, raw URLs, or full headers by default, as they may contain tokens and personal data. For errors without an HTTP response, `status` may be a sentinel value depending on Feign/version; do not convert it into a fake HTTP 500.

### 14.3. ErrorDecoder for a Single Upstream

An `ErrorDecoder` can turn status 422 into a business exception, while keeping error body handling controlled:

~~~java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class CatalogErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder defaultDecoder =
            new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 422) {
            return new CatalogRejectedException(
                    "Catalog rejected request");
        }
        return defaultDecoder.decode(methodKey, response);
    }
}
~~~

`CatalogRejectedException` is a custom exception. The example uses only the status without reading the body. If JSON error codes from the body are needed, parse with a byte/schema budget, clarify stream ownership, and do not treat raw server messages as trusted data.

Place this decoder in Catalog's dedicated configuration; do not apply it globally to every `422` in Billing or Shipping if business contracts differ.

## 15. Securing Target URLs and Avoiding Environment Misconfiguration

### 15.1. URLs Must Come from Trusted Configuration

Example:

~~~yaml
partners:
  billing:
    base-url: https://billing.partner.example
~~~

Required safeguards:

- Production should use HTTPS with certificate and hostname verification.
- Validate scheme/host/port; do not allow arbitrary user input to construct absolute URLs outside an allowlist.
- Control proxies, redirects, DNS, and egress policies to mitigate SSRF/DNS rebinding.
- Separate credentials/token audiences per client; never send Billing tokens to Catalog.
- Never store secrets directly in YAML committed to the repository.
- When testing, use a localhost mock server and dummy credentials.
- When switching staging/prod profiles, assert the final target URL rather than inspecting only the `name` annotation.

### 15.2. name and contextId Are Not Security Boundaries

`name = "billing-provider"` is only a logical name; it does not prevent a URL from being configured to `http://untrusted.example`. `contextId = "billingClient"` does not validate the host either. If credentials are attached by a `RequestInterceptor` for that client, a misconfigured target URL can still receive the credential.

Therefore, choosing the right URL must be paired with **validation and network policies**, not just naming conventions.

## 16. Observing and Diagnosing Where Clients Actually Call

When "Feign calls the wrong service," check both **configuration** and **network exchange**.

### 16.1. Useful Observability Fields

| Field | Example | Purpose |
| --- | --- | --- |
| `dependency` | `catalog-provider` | Stable dependency name |
| `clientContextId` | `catalogReadClient` | Identifies the Feign configuration set |
| `operation` | `findItem` | Business operation or interface method name |
| `routeTemplate` | `/v1/items/{sku}` | Avoids raw paths containing identifiers |
| `targetMode` | `DIRECT_URL` or `LOAD_BALANCED` | Distinguishes endpoint selection mode |
| `targetHost` | Validated allowed host | Do not log userinfo/secrets/query |
| `httpStatus` | `200`, `404`, `429` | Present only when a real HTTP response arrived |
| `failureKind` | `HTTP_STATUS`, `CONNECT`, `TLS`, `TIMEOUT` | Accurate layer classification |
| `attempt` | 1, 2... | Separates application and network retries |
| `elapsedMillis` | Monotonic duration | Measures SLOs and timeouts |

Do not use request IDs, raw URLs, tokens, or user/customer IDs as high-cardinality metric labels. With Spring Cloud OpenFeign, Micrometer observation can be enabled when dependencies and an `ObservationRegistry` are available; however, verify the actual configuration and tags before assuming the system captures all DNS/connect/TLS steps.

### 16.2. Feign Logging Is Not for Dumping Every Body

Feign provides log levels `NONE`, `BASIC`, `HEADERS`, and `FULL`. `HEADERS` and `FULL` risk logging `Authorization`, cookies, files, and PII. Even `BASIC` can print raw URLs/queries if endpoints contain sensitive data.

In production, prefer structured application logs using allowlists rather than enabling `FULL` for troubleshooting. For targeted incident debugging, use controlled, time-bounded logging with anonymized test data.

## 17. Testing @EnableFeignClients and URL Routing

Mocking a Java interface alone (e.g., with Mockito) does not prove `@FeignClient` was scanned, URL properties work, or real requests go to the right host. Add tests running through a Spring context and an HTTP test server capable of recording requests.

### 17.1. Testing Layers

| Layer | What It Verifies | Potential Tools |
| --- | --- | --- |
| Unit | Adapter domain handling of DTOs/exceptions | JUnit 5, Mockito |
| Spring context | `@EnableFeignClients` registers the right Feign beans | `@SpringBootTest` or context tests |
| HTTP integration | URI, method, query, headers, body, and target URL | MockWebServer, WireMock, HTTP test server |
| Load balancing | `name` picks valid instances when URL is omitted | Static instances/Test LoadBalancer supplier |
| Security | No Authorization leakage across wrong hosts/redirects | Two fake servers and interceptor tests |
| Reliability | Timeouts, slow responses, connection errors, retries | HTTP server controlling sockets/delays/responses |
| Configuration | Profiles, `contextId`, property precedence | Test cases booted with different configurations |

### 17.2. Illustrative URL Test with a Mock Server

A test can start an HTTP server on a random port and use `@DynamicPropertySource` to inject the URL:

~~~java
// Illustrative test structure; requires a MockWebServer fixture matching
// the project's dependency version.
@SpringBootTest
class CatalogClientIntegrationTest {

    static final MockWebServer upstream = startTestServer();

    @DynamicPropertySource
    static void feignUrl(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.cloud.openfeign.client.config.catalogReadClient.url",
                () -> upstream.url("/").toString());
    }

    @Autowired
    CatalogReadClient catalogClient;

    @Test
    void callsConfiguredTarget() throws Exception {
        upstream.enqueue(
                new MockResponse()
                        .setResponseCode(200)
                        .addHeader("Content-Type", "application/json")
                        .setBody("{\"sku\":\"SKU-17\",\"name\":\"Demo\"}"));

        ItemDto item = catalogClient.find("SKU-17");

        assertEquals("SKU-17", item.sku());
        RecordedRequest sent = upstream.takeRequest();
        assertEquals("/v1/items/SKU-17", sent.getPath());
    }
}
~~~

This is an **illustrative test sketch**: add JUnit/Spring/MockWebServer imports, implement `startTestServer()` with shutdown at the end of the suite, and use the interface from the example with `contextId = "catalogReadClient"` **without a URL on the annotation**. MockWebServer package names differ between releases, so pick imports matching your dependency version.

If the interface still has `url = "${partners.catalog.base-url}"`, the test property `spring.cloud.openfeign.client.config.catalogReadClient.url` **will not override the annotation**; the test will call the annotation's target instead. This is a valuable check to catch URL precedence mistakes.

### 17.3. Recommended Test Matrix

| Scenario | Assertion Needed |
| --- | --- |
| `@EnableFeignClients` disabled | Feign proxy is not registered via that annotation scan |
| Correct package scanned | Interface injects cleanly; proxy calls mock server |
| Wrong package in `basePackages` | Context fails or clearly misses the bean |
| Explicit `clients = ...` | Only listed interfaces are registered within that scope |
| URL in annotation only | Request goes to annotation URL |
| URL in config property only | Request goes to the URL of the matching client ID |
| URL in both annotation and property | Annotation URL takes precedence |
| Neither URL provided | Resolves by service ID when LoadBalancer + instances exist |
| No instances for service ID | Request fails cleanly without hitting a random host |
| Two interfaces with same `name`, different `contextId` | Both beans exist with isolated configs/timeouts/headers |
| Two clients targeting same upstream | Configurations do not overwrite each other |
| URL has path prefix and `@FeignClient(path)` | No duplicated or missing slashes in path |
| SKU contains `/` or `%` | Correctly encoded path matching upstream contract |
| Token for Billing | Does not appear on requests to Catalog |
| Slow response exceeding read timeout | Exception classified properly, not faked as HTTP 500 |
| HTTP 404/422/429/503 | Proper ErrorDecoder/status mapping |
| POST with lost response | No blind retry; preserves idempotency key across valid attempts |
| prod/staging profiles | Actual host/URL matches environment |
| Feign logging | Does not leak secrets/PII in logs |

**When testing retries**, count actual requests received by the server; a single Java call to the proxy does not guarantee a single network exchange if HTTP transport, LoadBalancer, or retry strategies operate at multiple layers.

## 18. Common Configuration Errors and Diagnostics

| Symptom | Common Cause | Diagnostic Step |
| --- | --- | --- |
| `No qualifying bean of type CatalogClient` | Forgot `@EnableFeignClients` or scanned wrong package | Check `clients/basePackages` and interface location |
| Two clients with same service ID conflict | Missing distinct `contextId` when configurations differ | Assign unique `contextId` and separate configs |
| Edited YAML URL but still calls old host | `url` is set in the annotation | Check URL precedence table; pick one source of truth |
| URL property has no effect for two clients | Used shared `name` key instead of distinct `contextId` | Match client ID and property key per context |
| Client cannot find instance | No URL and missing LB/discovery | Check loadbalancer starter and instance source |
| Changed `name` expecting fixed hostname change | Direct URL is still active | Distinguish `name` and `url` |
| Duplicated path `/v1/v1` | Prefix in URL, `path`, and mapping combined | Test final request target |
| Raw identifier/query encoding wrong | String concatenation or unexpected slash config | Test URI with reserved characters |
| Billing sends Catalog token | Interceptor scanned globally or inherited bean | Isolate client config; test headers per host |
| Timeouts still exceed business deadline | Connect/read timeouts are not total deadline | Add orchestration budget and inspect retries |
| Feign logging not appearing | Interface logger not at `DEBUG` or level is `NONE` | Check logger and Feign log level |
| HTTP 404 behaves unexpectedly | Decoder/`dismiss404` or custom ErrorDecoder | Inspect status policy on that exact client |
| 503 yet application returns "success" | Fallback swallows error or wrong response mapping | Test domain outcomes and alerts |
| Runtime config changes not reflected | Refresh not enabled/configured; eager attributes | Check profile, refresh policy, and lifecycle |

### 18.1. Seven-Step Debugging Workflow

1. Identify the **Java interface** and method being called.
2. Read `@FeignClient(name, contextId, url, path)` on that specific interface.
3. Verify that `@EnableFeignClients` scans that interface.
4. Check properties under the actual **client ID** and active profile.
5. Apply the precedence table to determine whether routing is **DIRECT_URL** or **LOAD_BALANCED**.
6. Verify the actual host/path/headers using an HTTP test server or safe instrumentation.
7. Separate timeouts, TLS, HTTP statuses, and contract errors before adjusting retry settings.

Do not fix every error by adding `url="http://localhost:..."` to the annotation: that can mask missing discovery and cause production to target the wrong host.

## 19. Applied Exercise: Catalog, Billing, and Inventory

An integration application needs to connect to:

- **Catalog**: internet API with separate staging/production URLs; GET item by SKU.
- **Billing**: HTTPS API with a dedicated token audience; POST invoice creation with idempotency key.
- **Inventory**: internal service with multiple replicas; read/write via two interfaces sharing the same service ID but needing different timeouts and decoders.

Implementation tasks:

1. Enable `@EnableFeignClients` scanning only the required interfaces, even when located in a different module/package from the application class.
2. Use `@FeignClient(name="catalog-provider", contextId="catalogReadClient")` and configure the URL via profile-specific YAML.
3. Use `@FeignClient(name="billing-provider", url="${partners.billing.base-url}")` with an allowlisted HTTPS host.
4. Define `InventoryReadClient` and `InventoryWriteClient` with the **same `name="inventory-service"` but different `contextId`**. Omit `url` so LoadBalancer uses the configured instance source.
5. Verify `@PathVariable`, `@RequestParam`, `@RequestHeader`, response mapping, and idempotency headers.
6. Set connect/read timeouts per each upstream's SLO, with a total budget covering retries.
7. Configure a Billing token interceptor that Catalog and Inventory do not receive.
8. Test all four URL precedence cases, proxy bean registration, and load-balanced instance selection.
9. Simulate 503, 429, DNS failure, TLS error, slow response, and lost response after POST.
10. Collect metrics by `dependency`/`contextId`/`method`/`routeTemplate`/`status`/`failureKind` without logging `Authorization` or sensitive bodies.

**Completion criteria:** service ID is never confused with URL, each interface has its proper bean/context, actual URL matches the environment, tokens never mix across upstreams, and retries do not cause duplicate side effects.

## 20. Pre-Production Checklist

1. Are Spring Boot and Spring Cloud OpenFeign on a compatible release train?
2. Has `spring-cloud-starter-openfeign` been added and is the BOM managing versions properly?
3. Does `@EnableFeignClients` scan the exact interfaces, especially in multi-module builds?
4. Does every `@FeignClient` have a clear, stable `name`?
5. If multiple clients share a `name`, do they have distinct `contextId` values to avoid conflicts?
6. Is the URL source unified across annotations, properties, and service discovery?
7. If using direct URLs, is bypassing Feign client load balancing intentional?
8. If using name-based LB, are the starter and service instance source working?
9. Have URLs/paths/queries been tested with slashes, Unicode, and reserved characters?
10. Are auth, encoder, decoder, and timeout configurations isolated from unintended global scanning/inheritance?
11. Are TLS/proxy/connection pools configured and managed on the real transport?
12. Is there a retry policy with clear max attempts, backoff, deadline, and idempotency?
13. Are HTTP 404/429/503, transport/TLS, and contract errors classified separately?
14. Do Feign logging and observability scrub credentials and sensitive data?
15. For staging/prod, do tests verify the **actual destination** rather than merely asserting configuration?
16. Is it understood that Spring Cloud OpenFeign is a **synchronous** client choice and not a reactive `WebClient`?

## 21. References and Ecosystem Context

- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): `@EnableFeignClients`, `@FeignClient`, named contexts, client properties, URL resolution, LoadBalancer, and logging.
- [Spring Cloud OpenFeign 4.x — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/4.3/spring-cloud-openfeign.html): verify 4.x behavior when running Boot 3 and the corresponding Spring Cloud train.
- [Spring Cloud Commons — Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html): selecting instances by service ID.
- [Spring Framework — HTTP Interface Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface): alternative when declarative HTTP interfaces over `RestClient`/`WebClient` are desired.
- [OpenFeign — Project](https://github.com/OpenFeign/feign): Feign core library and transport/integration modules.

**Direction note:** Spring documentation describes Spring Cloud OpenFeign as **feature-complete** and recommends HTTP Service Clients for new projects needing blocking/reactive options. This lesson remains essential for understanding, operating, and properly configuring systems using Spring Cloud OpenFeign. Do not assume Spring Cloud OpenFeign supports Reactor `Mono/Flux` simply because other Spring APIs do.

## 22. Key Takeaways

1. **`@EnableFeignClients` registers proxies:** it must scan the package/interfaces, especially in multi-module projects.
2. **`@FeignClient` declares a named client:** method mappings describe requests, while the HTTP transport/adapter handles networking.
3. **`name` is a logical name / service ID when using LoadBalancer**, not necessarily a hostname.
4. **`contextId` separates Feign client configuration/bean sets**, especially for two interfaces sharing `name`. It is not a target URL.
5. **`url` sets a direct target and bypasses load balancing by `name`.** An annotation URL takes precedence if YAML also defines a URL.
6. **When neither annotation nor property specifies a URL**, name-based service resolution is used, requiring LoadBalancer and an appropriate instance source.
7. **Per-client-ID properties** must match `contextId` when you separate clients; wrong keys silently fail to take effect.
8. **Each upstream needs explicit policies** for authentication, headers, timeouts, retries, encoder/decoder, error mapping, and pooling.
9. **Timeouts and network errors do not prove the server did not process a POST**; use idempotency or status lookup to prevent duplicate transactions.
10. **Testing real destinations and safe observability** catch URL, scanning, context, proxy/LB, and token-leakage errors before production.

Distinguishing `@EnableFeignClients`, `@FeignClient`, `name`, `contextId`, and `url` accurately enables integration applications to route HTTP requests to the right service, isolate per-partner configurations, and maintain diagnosability, resilience, and security under abnormal network conditions.
