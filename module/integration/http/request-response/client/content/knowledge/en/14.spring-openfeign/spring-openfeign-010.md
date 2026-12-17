# LoadBalancer, Service Discovery, and Endpoint Selection

## 1. Purpose and Context

In module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, a reliable HTTP client does more than construct URIs, headers, and HTTP methods and read responses. It must also decide **which address receives the request**, apply authentication, enforce timeouts and conditional retries, manage connections, emit observability, and pass abnormal network testing.

This lesson belongs to the **Spring Cloud OpenFeign** chapter and focuses on three easily confused layers:

1. **OpenFeign** describes HTTP APIs as a Java interface and executes calls when methods are invoked.
2. **Service discovery** supplies the list of registered instances for a logical service name.
3. **Spring Cloud LoadBalancer** picks an instance from that list, turning the logical service name into a physical request endpoint.

For example, an ordering application calls `inventory-service`, which has three active instances across different hosts and ports. Java code should never hardcode each instance address. Instead, the Feign client calls the logical name `inventory-service`, while discovery and load balancing handle routing.

After this lesson, you will be able to:

- Distinguish **service name** (`serviceId`), **instance**, **base URL**, and **endpoint path**.
- Configure `@FeignClient(name = "...")` with Spring Cloud LoadBalancer and discovery.
- Recognize when a fixed `url` **bypasses instance selection in Spring Cloud LoadBalancer**.
- Explain request routing flow, discovery caching, selection algorithms, and failover limits.
- Configure timeouts, connection pooling, retries, security, and observability at the Feign/LoadBalancer boundary.
- Test routing across multiple instances, empty instance lists, failing instances, membership changes, and side-effecting requests.

**Reference versions:** Java 17+, Spring Boot 3.x, and a Spring Cloud OpenFeign/LoadBalancer line **compatible with your project's Boot version**. Property/class names and underlying client integration can differ across release trains; use the matching Spring Cloud BOM and check Javadoc/docs for your locked version. Code below illustrates principles and does not replace project integration tests.

## 2. Distinguishing OpenFeign, Discovery, and LoadBalancer

```mermaid
flowchart LR
    A[OrderService] --> B[InventoryFeignClient]
    B --> C[Feign HTTP request]
    C --> D[Spring Cloud LoadBalancer]
    D --> E[ServiceInstanceListSupplier]
    E --> F[DiscoveryClient / Registry]
    F --> G[Instance A]
    F --> H[Instance B]
    F --> I[Instance C]
    D --> J[Select one instance]
    J --> K[HTTP transport]
    K --> L[Instance Host:port]
```

**Feign is not a service registry.** OpenFeign constructs requests, encodes parameters/bodies, transmits via the configured HTTP client, decodes responses, and maps errors. It does not inherently know where instances of `inventory-service` are running.

**Service discovery does not send HTTP requests.** It returns metadata for `ServiceInstance` entries—such as service ID, host, port, scheme/secure flag, URI, and optionally zone or metadata. Discovery sources include Eureka, Consul, Kubernetes, or `SimpleDiscoveryClient` for dev/testing.

**LoadBalancer is not a central HTTP proxy.** Spring Cloud LoadBalancer performs **client-side** instance selection. Typically the application receives an instance list, picks one instance, and opens an HTTP transport connection directly to that chosen address. External network/ingress load balancers may also exist, operating at a separate layer.

| Concept | Example | Meaning |
|---|---|---|
| Logical Service ID | `inventory-service` | Lookup key for instances; not necessarily a real DNS hostname. |
| Service instance | `10.4.2.15:8080` | A concrete target discovered at lookup time. |
| Endpoint path | `/api/v1/stock/SKU-42` | Resource/operation path on the selected instance. |
| Logical URL | `http://inventory-service/api/v1/stock/SKU-42` | Pre-resolution URL using service ID; does not imply matching DNS exists. |
| Physical URL | `http://10.4.2.15:8080/api/v1/stock/SKU-42` | Actual HTTP address after instance selection. |
| HTTP transport | JDK, Apache HttpClient 5, OkHttp if integrated | Handles DNS/TCP/TLS, request transmission, and socket/pool management. |

**Key design question:** "Which name does Feign call?" differs from "Which host/port will OpenFeign actually connect to?" The second question can only be answered after inspecting **`url`, discovery, LoadBalancer, underlying request factory/client, and environment configuration**.

## 3. Creating a Service-Name Feign Client

### 3.1. Required Dependencies

For a Spring Boot app using a compatible Spring Cloud BOM, typical starters are:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-openfeign</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
</dependencies>
```

If the project uses an external registry, add that platform's **discovery client starter** (e.g., Eureka or Consul). On Kubernetes, discovery may use Kubernetes `DiscoveryClient` or Kubernetes Service DNS depending on architecture; **never assume Eureka is mandatory**.

The Maven snippet assumes a Spring Cloud BOM declares versions. Without BOM/version management, Maven cannot resolve the artifacts. Never mix incompatible Spring Boot/Spring Cloud lines merely because starters resolve.

**Why add LoadBalancer?** Spring Cloud OpenFeign integrates with Spring Cloud LoadBalancer when the library is present. A Feign client declaring only `name` without an instance-discovery/LoadBalancer mechanism may fail to route as expected. Never treat `name` as an automatically resolvable DNS URL in every environment.

### 3.2. Enabling Feign and Declaring the Interface

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(basePackages = "com.example.integration.inventory")
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

Inside the scanned package, define the Feign client:

```java
package com.example.integration.inventory;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(name = "inventory-service", path = "/api/v1")
public interface InventoryFeignClient {

    @GetMapping("/stock/{sku}")
    StockDto getStock(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Correlation-ID") String correlationId
    );

    record StockDto(String sku, long available) {}
}
```

Calling from a service:

```java
import org.springframework.stereotype.Service;

@Service
public class OrderInventoryService {
    private final InventoryFeignClient inventory;

    public OrderInventoryService(InventoryFeignClient inventory) {
        this.inventory = inventory;
    }

    public boolean hasStock(String sku, String correlationId) {
        var result = inventory.getStock(sku, correlationId);
        return result != null && result.available() > 0;
    }
}
```

Calling `inventory.getStock(...)` executes a **synchronous** HTTP request in standard OpenFeign; the calling thread blocks until transport completes, times out, or fails. `path = "/api/v1"` is the shared prefix; `@GetMapping("/stock/{sku}")` is the endpoint path. The name `inventory-service` resolves instances when no fixed URL is set.

### 3.3. A Feign Interface Does Not Define DNS or Selection Algorithms

One API call can follow this sequence:

```mermaid
sequenceDiagram
    participant A as OrderService
    participant F as InventoryFeignClient
    participant L as Spring Cloud LoadBalancer
    participant D as DiscoveryClient
    participant H as HTTP transport
    participant S as inventory instance
    A->>F: getStock("SKU-42")
    F->>L: Pick instance for inventory-service
    L->>D: Fetch available instances
    D-->>L: A, B, C (possibly cached)
    L-->>F: Pick B: 10.4.2.16:8080
    F->>H: GET /api/v1/stock/SKU-42
    H->>S: HTTP request to B
    S-->>H: HTTP response
    H-->>F: Status, headers, body
    F-->>A: StockDto or exception
```

In practice, Spring Cloud uses `ServiceInstanceListSupplier` to feed instances to LoadBalancer, often through caching or filtering layers. Therefore, do not interpret the diagram as **every request hitting the registry directly**. Discovery data may be cached, so a recently stopped instance can linger briefly.

## 4. Using SimpleDiscoveryClient to Demonstrate Two Instances

Locally or in integration tests, running full Eureka/Consul infrastructure is unnecessary. Spring Cloud provides a simple configuration-driven discovery mechanism.

Example `application.yml`:

```yaml
spring:
  cloud:
    discovery:
      client:
        simple:
          instances:
            inventory-service:
              - uri: http://127.0.0.1:18081
              - uri: http://127.0.0.1:18082
```

Suppose the environment runs two local HTTP servers:

- Server A at `http://127.0.0.1:18081`.
- Server B at `http://127.0.0.1:18082`.
- Both expose `GET /api/v1/stock/{sku}`.

When `@FeignClient(name = "inventory-service")` uses LoadBalancer, requests are routed to one of the two instances. **Never hardcode assumptions that request 1 always hits A and request 2 always hits B** across every setup: actual selection depends on the configured algorithm, caching, zone filters, concurrency, connections, and retry policy.

`SimpleDiscoveryClient` is well suited for demos and tests without external registries, but lacks dynamic health/membership updates found in real discovery systems. Passing tests with it do not prove production Eureka/Kubernetes behaves identically during node churn.

### 4.1. Service ID Is a Lookup Key, Not a DNS Record

The configuration above **does not require a DNS record for `inventory-service`**. Spring Cloud LoadBalancer resolves the logical name to an instance URI when integrated properly. However, switching to a direct-URL Feign client or omitting the LoadBalancer adapter changes routing behavior. Always verify the actual HTTP transport and target via network tests.

## 5. Most Important Rule: `name` Differs from `url`

In OpenFeign, how a client is declared determines **whether Spring Cloud LoadBalancer performs instance selection**.

### 5.1. Only `name`: Discovery/LoadBalancer Selection

```java
@FeignClient(name = "inventory-service", path = "/api/v1")
public interface InventoryFeignClient {
    @GetMapping("/stock/{sku}")
    InventoryFeignClient.StockDto getStock(
            @PathVariable("sku") String sku
    );

    record StockDto(String sku, long available) {}
}
```

With LoadBalancer and discovery properly configured, `inventory-service` resolves the instance list and selects an endpoint. This is the standard setup for client-side load balancing.

### 5.2. With `url` on Annotation: Direct Target Address

```java
@FeignClient(
        name = "inventory-service",
        url = "https://inventory.partner.example.com",
        path = "/api/v1"
)
public interface ExternalInventoryClient {
    @GetMapping("/stock/{sku}")
    String getStock(@PathVariable("sku") String sku);
}
```

Here Feign targets the **explicitly provided URL**, bypassing Spring Cloud LoadBalancer instance lookup for `inventory-service`. This **does not mean load balancing is absent entirely**: `inventory.partner.example.com` may sit behind DNS round-robin, an ingress, or an external load balancer. It simply means **Spring Cloud's `ServiceInstance` selection is not used** by this Feign client.

### 5.3. Configuring URL via Properties Also Routes Directly

When the annotation omits `url`, a URL can be supplied in Feign client properties:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            url: https://inventory.partner.example.com
            connectTimeout: 2000
            readTimeout: 5000
```

In Spring Cloud OpenFeign versions supporting this property, setting `url` routes the client directly rather than querying LoadBalancer for `inventory-service`. `connectTimeout` and `readTimeout` here are in **milliseconds** per Feign config, and do not form an overall deadline covering retries and backoff.

**Never add `url` casually in config if dynamic instance discovery is intended.** A stray URL property in production configuration can silently bypass discovery even though the annotation specifies only `name`. Check **both annotations and external properties** when debugging routing issues.

### 5.4. Behavior Matrix to Remember

| Feign Configuration | Does Spring Cloud LoadBalancer Select Instances? | When to Use |
|---|---|---|
| `@FeignClient(name="inventory-service")`, no fixed URL | **Yes**, when LB integration and an instance source are active | Calling internal services by service ID. |
| `@FeignClient(name="inventory-service", url="https://...")` | **No** for this routing | Calling a fixed base URL, e.g., partner with its own DNS/LB. |
| No annotation URL, but `spring.cloud.openfeign.client.config.inventory-service.url` set | **No** for this routing | Varying target URL per environment without editing Java code. |
| Neither URL nor valid instance/discovery source | No valid target to route to | Fix registry/discovery/LB config; never fall back to localhost blindly. |

**Principle:** `name` still names the client, its configuration context, and metrics; **the presence of a fixed URL is what switches endpoint selection**.

### 5.5. What Is `contextId` For?

When two Feign interfaces call the same service ID with different configurations, use `contextId` to prevent Feign configuration/bean name collisions:

```java
@FeignClient(
        name = "inventory-service",
        contextId = "inventoryReadClient",
        path = "/api/v1")
public interface InventoryReadClient {
    @GetMapping("/stock/{sku}")
    String getStock(@PathVariable("sku") String sku);
}
```

`contextId` separates the **Feign client's configuration context**; it **does not become a host or a new service ID**. Instance resolution still relies on `name` and the configured URL/LoadBalancer.

## 6. From Discovery to Selection: What Happens When a Node Dies?

Discovery supplies `ServiceInstance` entries for a service ID, and LoadBalancer picks one target. How accurately "healthy" instances are used and how fast lists update depend on the active **registry, health checks, heartbeats, caches, and suppliers/filters**.

Typical lifecycle:

```mermaid
flowchart TD
    A[Instance registers with registry] --> B[Discovery returns list]
    B --> C[Cache / filters / Supplier]
    C --> D[LoadBalancer selects instance]
    D --> E[HTTP client sends request]
    E --> F{Outcome}
    F -->|2xx| G[Return data]
    F -->|4xx/5xx| H[Map HTTP error]
    F -->|I/O error| I[Map transport error]
    I --> J{Conditional retry?}
    J -->|Yes, policy allows| B
    J -->|No| K[Return error]
```

**Common misconceptions:**

- A crashing instance **does not automatically turn in-flight socket calls into successes on another node**. Switching to another instance happens only if an explicit retry/failover policy permits it.
- `ServiceInstanceListSupplier` can serve cached entries briefly; deregistering an instance does not notify every client instantaneously.
- HTTP 503 is a **response from a server or HTTP intermediary**; "no instances available" or `Connection refused` are different conditions, even though some implementations map empty-instance errors to a 503-style status.
- LoadBalancer endpoint selection does not validate business logic, enforce idempotency, or guarantee uniform request counts.
- Client-side load balancing is not automatic failover to healthy nodes unless a retry policy is explicitly configured.

### 6.1. What Happens When No Instances Exist?

If discovery returns an empty list, LoadBalancer has no valid destination. Depending on the adapter and version, the application may see a no-instance error, a `503 Service Unavailable`-equivalent response, or a wrapped Feign/Spring exception. Never couple logic to **a single narrow exception type** without checking your dependency version.

Operationally, emit explicit `no_instance` or `service_discovery_empty` tags in safe metrics/logs when distinguishable. Never retry endlessly against an empty registry; enforce bounded waits, total deadlines, and infrastructure alerts.

### 6.2. Ensure Service Names Match Everywhere

If Feign declares `name="inventory-service"` while the registry registers `inventory` or `INVENTORY_API`, discovery can fail depending on platform normalization. Verify:

1. Name in `@FeignClient`.
2. `spring.application.name` or actual registration ID of the upstream service.
3. Instance list returned by `DiscoveryClient`/supplier for that exact service ID.
4. Actual URI/port/scheme the HTTP transport connects to.

Never guess service IDs from Java class names or Kubernetes namespaces without checking deployment config.

## 7. LoadBalancer Algorithms and Endpoint Selection Policies

Spring Cloud LoadBalancer can apply **Round Robin**, **Random**, or custom policies/`ServiceInstanceListSupplier`s depending on version and config. In common configurations, Round Robin cycles across listed instances, yet **never treat that as an immutable guarantee for every Spring Cloud app**.

| Policy / Factor | Impact | What to Check |
|---|---|---|
| Round Robin | Alternates through instance list | Is the input list stable or changing? |
| Random | Picks randomly from available list | Averages out long-term, not balanced over short bursts. |
| Zone preference | Prefers same-zone instances when configured | Are zone tags accurate, and how does fallback behave when empty? |
| Health filtering | Excludes or downweights unhealthy instances via health-check supplier | Is health checking enabled, and how stale is health state? |
| Instance list caching | Cuts discovery lookups and improves latency | TTL, membership sync, and stale instance handling. |
| Sticky/session affinity | Pins requests to instances via custom policy | Is stateful affinity genuinely needed, and what happens on node loss? |
| Retry-aware selection | Can pick a different instance on retry if supported | Never assume it works automatically or always avoids the prior node. |

**Load balancing is not flow control.** With 50 instances behind a service that tolerates only 200 concurrent requests total, one client can still overload the cluster without concurrency limits, rate limits, and timeouts. Conversely, Round Robin assumes uniform capacity; if instances differ in CPU/memory, consider capacity/health-aware policies.

### 7.1. When New Instances Scale Up

Newly registered instances may not receive traffic immediately due to caches, health probes, and registration lag. Measure:

- When the registry updates.
- When the supplier emits the new instance.
- When LoadBalancer first picks it.
- How the HTTP client opens or reuses connections.
- Error rates during rollouts and scale-ups.

During scale-down or instance removal, enforce graceful shutdown/draining and readiness probes to minimize traffic hitting stopping nodes. Deleting a registry entry alone rarely stops in-flight requests cleanly.

### 7.2. Custom Policies Must Be Tested with Real Configuration

Spring Cloud LoadBalancer offers supplier/filter layers and configuration hooks; **never assume "adding the dependency enables zone preference, health checks, or cross-instance retries automatically."** When customizing a supplier for a service ID, follow your release train's docs and test the actual instance list returned.

Specifically, testing zone preference requires verifying both same-zone routing when local instances exist and fallback behavior when the zone is empty—not merely that one request returned 200.

## 8. Timeouts, Connection Pooling, and Retries Interact with Routing

A request spends time across multiple stages: fetching instance lists, choosing an instance, leasing a connection, TCP/TLS setup, sending body, awaiting response, and (if enabled) retrying.

```mermaid
sequenceDiagram
    participant C as Caller
    participant L as LoadBalancer
    participant P as Connection pool
    participant S as Upstream instance
    C->>L: resolve inventory-service
    L-->>C: Selected host and port
    C->>P: Request connection
    Note over C,P: May wait on pool lease
    P->>S: TCP/TLS (if new connection)
    C->>S: HTTP request
    S-->>C: Headers and body
    Note over C,S: Retries/deadlines must cover entire path
```

Spring Cloud OpenFeign supports per-client timeouts, for example:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 2000
            readTimeout: 5000
```

Here values are in **milliseconds**. `connectTimeout` bounds the connection phase of the matching Feign/transport engine; `readTimeout` bounds waiting for response data per transport semantics. Neither enforces a **total business deadline**, nor replaces pool connection-acquisition timeouts if the transport has them.

With request queues, slow registries, slow TLS handshakes, or multiple retries, total elapsed time can exceed either setting. The business layer should enforce an overall deadline, cap attempts, and stop retrying once callers cancel or budgets expire.

### 8.1. Which Transport Does Feign Actually Use?

OpenFeign normally uses the HTTP client configured via Feign/Spring Cloud, **not Spring's `RestTemplate`, `RestClient.Builder`, or `ClientHttpRequestFactory`** simply because those beans exist in the context.

Transport choices include Feign's default JDK client, Apache HttpClient 5, or OkHttp when corresponding dependencies and settings are present. Transport choice governs:

- Connection reuse, keep-alive, pooling, and per-route limits.
- TLS, proxies, hostname verification, and mTLS.
- Connect, read, and pool timeouts.
- Response body consumption and socket return to the pool.
- Network error observability, connection resets, and shutdown behavior.

**Never conclude Feign uses Apache merely because `httpclient5` is on the classpath**, especially when custom beans or multiple dependencies exist. Verify the actual `feign.Client` delegate and test connection reuse/pooling under network load. Never build a fresh HTTP transport/pool per Feign call.

### 8.2. Feign Retries Differ from LoadBalancer Retries

Retries can exist at multiple layers:

1. **Feign Retryer:** retries when Feign catches `RetryableException`.
2. **Spring Cloud LoadBalancer retry:** may operate at the instance-selection layer depending on adapter, classpath, and config.
3. **Spring Retry / Resilience4j / custom gateway:** retries at service or circuit-breaker layers.

In standard Spring Cloud OpenFeign lines, the framework defaults Feign to `Retryer.NEVER_RETRY`, differing from Feign Core defaults. **Never assume the whole application lacks retries just because of that**: LoadBalancer, Resilience4j, or custom configs can still retry.

**Assign a clear single owner for retries.** If two layers each permit three attempts, actual upstream HTTP traffic can multiply past expectations and trigger retry storms. Count real requests received at upstream, not just gateway method calls.

### 8.3. Retrying on Another Instance Does Not Guarantee Safety

An idempotent GET hitting a connection reset may retry on another instance **if** retry and instance-selection policies permit. However:

- Discovery caches may still hold dead instances.
- Retries might pick the same instance without an exclusion/avoidance policy.
- Backoff and retries can breach the overall deadline.
- A server that already received the request may have committed side effects before the response dropped.
- Order-creation POSTs **must never be retried blindly**; require server-enforced idempotency keys and reconciliation.

**Business idempotency** matters more than switching instances. Routing a retry of a POST to server B is unsafe if server A already committed the transaction.

## 9. HTTP Statuses, Discovery Errors, and Transport Errors

At the Feign layer, failed HTTP responses pass through `ErrorDecoder` into `FeignException` or application-specific exceptions. I/O failures may wrap into `RetryableException`/`FeignException` depending on the path and underlying client. Avoid coupling to one subclass without checking your active `ErrorDecoder`/`Retryer` policies.

| Situation | Signal | Handling Approach |
|---|---|---|
| HTTP 200 JSON | Feign decoder returns DTO | Validate body/contract; watch for nullable/empty bodies. |
| HTTP 204 | No body | Do not assume a DTO is present. |
| HTTP 400/404 | HTTP response with status | Follow business contract; typically do not retry. |
| HTTP 401/403 | HTTP response | Verify token/scope; never leak credentials across hosts. |
| HTTP 429/503 | HTTP response, possibly `Retry-After` | Bounded retry if safe and deadline permits. |
| No instances in discovery | No target resolved | Classify as `no-instance`; inspect registry, service name, and cache. |
| Connection refused/reset, DNS/TLS error | Transport failure | Preserve cause, track connection errors; retry conditionally. |
| Instance returns 200 with bad body | Decoder/validation error | Do not blame load balancing; inspect failing instance/contract. |
| Slow socket and read timeout | Transport/Feign error | Measure timeouts per instance; never assume request went unprocessed. |

Gateway example separating HTTP status handling:

```java
import feign.FeignException;
import org.springframework.stereotype.Service;

@Service
public class SafeInventoryGateway {
    private final InventoryFeignClient inventory;

    public SafeInventoryGateway(InventoryFeignClient inventory) {
        this.inventory = inventory;
    }

    public long available(String sku, String correlationId) {
        try {
            return inventory.getStock(sku, correlationId).available();
        } catch (FeignException.NotFound e) {
            return 0L; // Valid only if contract defines 404 = SKU absent.
        } catch (FeignException e) {
            throw new InventoryDependencyException(
                    "Inventory HTTP call failed", e);
        }
    }

    static final class InventoryDependencyException
            extends RuntimeException {
        InventoryDependencyException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

`FeignException.NotFound` should map to `0` only if the **upstream contract defines that**; if 404 means a wrong endpoint, returning `0` hides deployment bugs. This code never logs raw tokens, URLs with secrets, or sensitive response bodies.

### 9.1. Distinguishing Endpoint Selection Errors from Server Responses

An HTTP 503 from instance A does not mean instance A is absent from the registry. Conversely, an empty discovery list does not mean upstream received and returned HTTP 503. Record the failure origin (**registry/LB**, **transport**, **HTTP status**) for accurate incident response.

In production, separately measure failures caused by empty instance lists, connection refused, and upstream 503 responses. Each demands a different remediation.

## 10. Security in Service Discovery and Routing

Client-side LoadBalancers widen the set of target addresses an HTTP request may reach. Registry instance lists and metadata must therefore be treated as **security-sensitive inputs**, not mere convenience data.

### 10.1. Protecting Credentials

- Never let arbitrary user input control `@FeignClient.url` or hostnames carrying bearer tokens. That introduces SSRF and credential-leakage risks.
- Transmit `Authorization`/`Api-Key` headers only to allowlisted service IDs/hosts matching token scopes.
- When attaching tokens via Feign `RequestInterceptor`, verify configuration scope: globally registered interceptors can accidentally apply to other Feign clients.
- Never log raw `Authorization` headers, cookies, PII-bearing bodies, or URLs with secrets in logs or metrics.
- Restrict redirects on the HTTP transport; forwarding to untrusted hosts requires explicit policy.
- Control who can register instances into the registry and which metadata attributes build target URLs.

### 10.2. TLS and mTLS with Discovered Instances

Calling `inventory-service` does not automatically enforce HTTPS/mTLS across instances. Verify `scheme`/`secure` metadata and transport TLS settings. Certificate identities must match the actual hostnames or identities verified during TLS handshakes, including when load balancers resolve IPs or internal names.

If hostname verification fails, **never disable certificate checks or install trust-all stores** to "make it work." Fix internal service DNS, certificate SANs, truststores, and mTLS policies to match the routing identity.

### 10.3. A Logical Name Is Not a Security Boundary

Merely getting an instance from the registry for `billing-service` does not authorize that instance for every tenant's access token. Enforce registry ACLs, service-to-service authentication, network policies, certificate identity, quotas, and audits. Zone/weight/health metadata guides routing, not authentication or authorization.

## 11. Observability: Measuring Both Logical Services and Physical Instances

Recording only "inventory-service failed" cannot separate a cluster-wide failure from one bad node. Yet tagging every raw URI on metrics explodes cardinality and leaks data. Combine signals safely:

| Field | Why Helpful | Safe Storage |
|---|---|---|
| Logical Service ID | Aggregate health of `inventory-service` | Bounded tag value. |
| HTTP method and route template | Identify failing API | Use `/stock/{sku}`; never put raw SKUs into metrics. |
| HTTP status or exception kind | Separate 404/503/timeout/no-instance | Fixed error categories. |
| Selected instance address/ID | Spot single-node failures | Bounded trace/log fields; avoid unbounded metric tags. |
| Discovery/LB/HTTP latency | Separate registry, pool, and upstream delays | Measure per phase rather than guessing from total latency. |
| Pool leased/available/pending | Spot connection pool saturation | Transport metrics. |
| Attempt count and per-attempt instance | Spot retry loops or repeated bad-node selection | Bounded trace attributes. |
| Correlation ID / trace ID | Correlate requests across services | Exclude tokens/PII. |

Micrometer Observation/Tracing integrates with Spring Cloud OpenFeign when matching libraries, capabilities, and config are enabled. **Never assume adding `spring-cloud-starter-openfeign` automatically gives complete tracing.** Verify outbound trace headers, spans/metrics, and actual instrumentation on the specific client without logging raw headers or bodies.

### 11.1. Verifying Which Instance Actually Received Requests

When debugging misrouting, have two test servers emit distinct response headers or payloads, such as `X-Test-Node: A` and `X-Test-Node: B`. Issue multiple Feign calls and compare server logs, traces, and timestamps. Reading `@FeignClient(name=...)` alone never proves traffic distributed properly.

In production, rely on valid trace/correlation headers and server-side logs to pinpoint instances; avoid having upstreams expose internal IPs or sensitive metadata in public responses.

## 12. Testing: From HTTP Mocks to Real Service Discovery

**Separate testing scopes clearly:**

1. **Gateway unit tests:** mock the Feign interface to test business mapping and contract errors. Covers zero networking, discovery, or LoadBalancer behavior.
2. **Feign/HTTP integration tests:** run WireMock/MockWebServer as a single server to verify URI, HTTP method, headers, body decoding, and timeouts.
3. **LoadBalancer integration tests:** run two or more local servers with `SimpleDiscoveryClient`/test discovery to verify routing to registered instances.
4. **Environment tests:** real registry (Eureka/Consul/Kubernetes), health checks, caches, autoscaling, TLS/mTLS, node restarts, and network policies.

### 12.1. Testing Selection Across Two Instances with SimpleDiscoveryClient

Start two HTTP servers on known ports returning distinguishable payloads:

- A: `{"sku":"SKU-42","available":10}`.
- B: `{"sku":"SKU-42","available":20}`.

Register both URIs under `spring.cloud.discovery.client.simple.instances.inventory-service` as in Section 4. Invoke `InventoryFeignClient.getStock` repeatedly and confirm both values appear when the test algorithm/supplier is configured to exercise both instances.

**Never build flaky assertions assuming "requests strictly alternate"** unless the test locks down Round Robin, caching, list order, and zero retries. Startup list order can vary; tests must assert the **configured behavior**, not incidental ordering.

Try **removing fixed URL properties** and re-running: if a URL property remains present, every request routes directly and discovery tests no longer verify discovery.

### 12.2. Testing Fixed Routing Bypassing LoadBalancer

Define a separate Feign client:

```java
@FeignClient(
        name = "external-inventory",
        url = "http://127.0.0.1:18081",
        path = "/api/v1")
public interface FixedInventoryClient {
    @GetMapping("/stock/{sku}")
    String getStock(@PathVariable("sku") String sku);
}
```

Even if instances for `external-inventory` are registered in `SimpleDiscoveryClient`, this client calls the configured URL directly. The test demonstrates the **difference between client-side load balancing and a fixed URL**, not merely that a server returned 200.

Never put `http://127.0.0.1` into production. It is strictly for local integration tests; production uses trusted HTTPS URLs or protected service discovery.

### 12.3. Network and Membership Failure Matrix

| Scenario | Assertion to Verify |
|---|---|
| Two healthy instances | Requests route to registered instances per configured policy. |
| Empty discovery list | Produces no-instance/unreachable error; never falls back to localhost. |
| One instance port closed | Connect error classified; does not assume automatic failover unless retry enabled. |
| One instance returns HTTP 503 | Preserves HTTP status; retry policy decides whether to resend. |
| One instance returns bad JSON schema | Decoder/validation failure attributed clearly. |
| Instance disappears while cache is stale | Stale window observed; convergence time and retry/deadline measured. |
| New instance registers | Selected after refresh/TTL; time to first request measured. |
| Primary zone has no instances | Zone-fallback policy verified rather than assumed. |
| 200 concurrent calls with bounded pool | Pool pending/timeouts, concurrency limits, and p95/p99 observed. |
| Lost response after committed POST | No duplicate-creating retry; idempotency/reconciliation handles it. |
| Invalid server certificate | TLS fails securely without disabling hostname verification. |
| Fixed URL property enabled | Traffic bypasses Spring Cloud LoadBalancer for that service. |
| Discovery/LoadBalancer disabled | Logical routing stops; caught by startup/call tests. |

### 12.4. Separating Policy-Driven Retries from Actual Failover

To test retrying on a different instance:

1. Configure retries **explicitly** in the chosen layer.
2. Run two HTTP servers where A returns a transient error and B succeeds.
3. Record **actual received request counts** on each server.
4. Verify total attempts, backoff, deadline, and outcome, including clean termination when no healthy instances remain.
5. Repeat with a side-effecting POST: verify no retry happens unless server-enforced idempotency exists.

Asserting only that the client eventually got 200 fails to prove failover occurred; B might have served 200 on attempt 1.

## 13. When to Use OpenFeign + Discovery vs. Fixed URL?

| Context | Approach | Rationale |
|---|---|---|
| Internal microservices with managed registry | `@FeignClient(name=...)` + LoadBalancer + discovery | Instances scale/relocate without hardcoding addresses. |
| Public partner with stable HTTPS hostname | `@FeignClient(url=...)` or URL property | Partner manages DNS/external LB; app needs no internal registry. |
| Kubernetes Service with stable DNS/ClusterIP | Service DNS URL or discovery/LB per architecture | Avoid redundant load-balancing layers; verify TLS and traffic policy. |
| Multi-region/zone with data residency rules | Customized discovery/LB, metadata, and failover tests | Requires explicit zone, health, and data-residency policies. |
| API accepting host from user input | Never let Feign call arbitrary hosts directly | Prevent SSRF and token leaks; enforce allowlists and strict routing. |
| Service needing reactive HTTP client | Evaluate `WebClient` / reactive HTTP Service Client | Synchronous OpenFeign lacks end-to-end reactive backpressure and cancellation. |

**OpenFeign is not mandatory for every HTTP call.** For synchronous declarative HTTP interfaces, it reduces boilerplate. For large streams, non-blocking I/O, or end-to-end Reactive Streams cancellation, evaluate Spring `WebClient` or fitting tools instead of expecting Feign interfaces to solve everything.

## 14. Lab Exercise: Inventory Gateway with Service Discovery and Failover

**Context:** Orders calls `inventory-service` via Feign across three dynamic instances with varying hosts/ports. Requirements: p95 under 800 ms, max 40 concurrent outbound calls, correlation IDs, and internal-scoped Bearer tokens.

**Tasks:**

1. Add Spring Cloud OpenFeign and LoadBalancer dependencies under a compatible BOM; enable `@EnableFeignClients` on the right package.
2. Define `@FeignClient(name = "inventory-service", path = "/api/v1")` for `GET /stock/{sku}`. Omit fixed `url` to enable discovery.
3. Configure two local instances via `SimpleDiscoveryClient`; run two mock HTTP servers to observe which receives requests.
4. Set Feign connect/read timeouts and an 800 ms business deadline; track connections/pool, queued requests, and attempts.
5. Make instance A return 503 and B return 200; prove **no automatic failover occurs** without a retry policy, then enable a safe retry policy and count real requests.
6. Attach `X-Correlation-ID` per request, restrict header logging, and keep tokens away from unauthorized hosts.
7. Temporarily set `spring.cloud.openfeign.client.config.inventory-service.url`; confirm routing switches from discovery to direct URL. Remove it afterwards and verify discovery resumes.
8. Test empty discovery lists, stale instances, port changes/scale-up, oversized error bodies, connect timeouts, and invalid TLS certificates.
9. For `POST /reservations`, explain why retries require server-enforced idempotency keys; switching instances does not eliminate duplicate-order risk.
10. Design metrics for service ID, status, `no-instance`, transport errors, retry attempts, deadlines, and p95; ensure traces identify the receiving instance without exploding metric cardinality.

**Completion criteria:** Feign uses the proper logical name; LoadBalancer/discovery is verified across two real servers; fixed URLs are never confused with discovery; no-instance/HTTP/I/O failures are distinguished; retries respect budgets and idempotency; tokens and connection lifecycles stay controlled.

## 15. Common Mistakes and Summary

- **Confusing `name` with DNS hostname:** Service ID is a discovery/LB lookup key; DNS is a separate mechanism.
- **Thinking `@FeignClient(name=...)` alone provides discovery:** LoadBalancer and an environment-appropriate instance source are required.
- **Setting `url` in properties while expecting LB instance selection:** Fixed URLs normally bypass Spring Cloud LoadBalancer for that client.
- **Assuming Round Robin balances perfectly:** Concurrency, filters, caches, and policies affect actual distribution.
- **Assuming LoadBalancer fails over automatically on any error:** Failover requires an explicit retry policy.
- **Enabling retries at multiple layers:** Feign, LoadBalancer, and Resilience4j can multiply attempts and breach deadlines.
- **Retrying POST merely because another instance is chosen:** Side effects may already have committed; require idempotency/reconciliation.
- **Ignoring pool/discovery time in latency budgets:** Connect/read timeouts do not replace total task deadlines.
- **Tuning an Apache pool for `RestTemplate` thinking Feign uses it:** Feign uses its own HTTP client/transport; inspect actual beans.
- **Ignoring certificate SANs/hostnames across discovered instances:** Causes TLS failures or tempts unsafe validation workarounds.
- **Tagging every metric with raw instance IPs, URLs, or SKUs:** Causes high cardinality and leaks sensitive data.
- **Mocking the Feign interface to claim routing works:** Test with real HTTP servers and test discovery lists.
- **Confusing "no instances" with "server returned 503":** Distinct failure sources need distinct metrics and policies.

**Key takeaway:** Spring Cloud OpenFeign defines **how HTTP calls are expressed via interfaces**; service discovery supplies **the instances** for a service name; Spring Cloud LoadBalancer **picks an instance** before transport transmits the request. `@FeignClient(name=...)` with discovery/LB enables dynamic routing; a fixed `url` routes directly. Timeouts, retries, idempotency, TLS, connection management, and network tests ultimately decide whether calls are reliable.

**Self-Check:** If Feign sets `name="inventory-service"` while YAML sets `url`, does the request use Spring Cloud LoadBalancer? When an instance dies, what enables trying another instance? Why is an empty registry different from an upstream HTTP 503? If a POST loses its response after server commit, is switching to a new instance safe? How do you verify load balancing across two local servers without assuming strict Round Robin ordering?
