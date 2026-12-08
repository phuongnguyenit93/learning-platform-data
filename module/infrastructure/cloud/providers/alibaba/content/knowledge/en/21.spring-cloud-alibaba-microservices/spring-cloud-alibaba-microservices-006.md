# Client-Side Load Balancing and Instance List Updates with Spring Cloud Alibaba

> **Chapter:** Microservices with Spring Cloud Alibaba
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
> **Context:** Build and operate applications on Alibaba Cloud, from accounts/RAM, VPC, ECS, OSS, and databases to ACK, serverless, and event integration, while practicing safe scaling, monitoring, and cost control.

A learning platform runs `enrollment-service`, `course-service`, and `progress-service` on Spring Boot over Alibaba Cloud ACK/ECS. `enrollment-service` must call `course-service` to verify a course before writing to RDS. Three running instances of `course-service` may sit at different Pod IPs/ports:

```text
course-service
  10.20.1.11:8080  (instance A)
  10.20.2.12:8080  (instance B)
  10.20.3.13:8080  (instance C)
```

If you hardcode `http://10.20.1.11:8080`, replacing Pod A during a rolling deployment causes timeouts. If every request queries the registry and picks an address randomly, latency and registry load can climb. If the client caches the instance list too long, a stopped Pod may still get called even after Nacos knows it is gone. If you configure weights yet the load balancer only speaks round-robin, an instance set to weight 10 still receives no more traffic than an instance at weight 1.

**Core question:** How does a client pick a healthy instance on its own while accurately refreshing the list across scale-out, scale-in, rolling deployments, health changes, metadata/weight updates, or transient registry disconnects?

This lesson explains the full chain: **Nacos registration → subscription/push → Nacos SDK local view → Spring DiscoveryClient/ServiceInstanceListSupplier → Spring Cloud LoadBalancer → RestClient/RestTemplate/WebClient/OpenFeign → HTTP connection pool → downstream**. It also contrasts client-side load balancing with ALB/Ingress, weighted/cluster strategies, cache freshness, retries, and consistency limits in distributed environments.

**Reference date: 2026-11-29.** Spring Cloud Alibaba (SCA) 2025.x has two main lines: `2025.0.x` for Spring Boot 3.5/Spring Cloud 2025.0 and `2025.1.x` for Spring Boot 4/Spring Cloud 2025.1. Nacos 3.x, Microservices Engine (MSE) managed Nacos, and Spring Cloud LoadBalancer details depend on client/server/SDK versions. All IPs, thresholds, durations, and config values in labs are **examples**, not Alibaba Cloud SLAs.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **client-side load balancing**, **server-side load balancing**, service discovery, and gateway routing.
2. Describe the roles of `ServiceRegistry`, `DiscoveryClient`, `ServiceInstanceListSupplier`, `ReactorLoadBalancer`, and HTTP clients.
3. Identify Nacos service identity fields `namespace/group/service/cluster` and instance attributes `ip/port/healthy/enabled/weight/ephemeral/metadata`.
4. Explain the registration, health, deregistration, expiration, and **push + local cache + resync** subscription lifecycle.
5. Distinguish the Nacos SDK local view from **Spring Cloud LoadBalancer cache** and the implications of **double caching**.
6. Choose round-robin, random, weighted, zone-preference, and hint/rule strategies per business requirements.
7. Build Spring Boot provider/consumer services with Nacos Discovery and a `@LoadBalanced` client.
8. Use the logical service name `http://course-service` instead of hardcoding instance IP/ports.
9. Verify traffic redistribution when scaling replicas, changing weights/metadata, or disabling instances.
10. Design readiness, graceful shutdown, and draining before Pod termination to avoid calling unavailable instances.
11. Handle zero healthy instances, stale registry views, retries, 503s, timeouts, non-idempotent POSTs, and registry outages.
12. Design multi-AZ/cluster placement, VPC connectivity, and discovery isolation via namespaces/groups.
13. Design telemetry for instance-count divergence, load distribution, 5xx, p95, retries, and cache age.
14. Evaluate when to use ACK Service/ALB instead of registering every Pod in Nacos.
15. Complete labs covering instance list updates, weights, scale-in/scale-out, caching, and failover with a test matrix and cleanup.

## 2. Client-Side Load Balancing vs. Server-Side Load Balancing

### 2.1. Two Models

| Criterion | Client-side | Server-side |
|---|---|---|
| Who picks the backend? | Each service consumer picks an instance itself | ALB/Ingress/Proxy picks the backend |
| What does the client call? | `http://course-service` resolved to `ip:port` via Discovery + LoadBalancer | Calls a stable VIP/DNS/proxy endpoint |
| Where does the endpoint list live? | Inside the consumer's SDK/DiscoveryClient/cache | Inside the load balancer/controller/proxy |
| Membership updates | Nacos subscription/push/poll/cache | EndpointSlice/target group/proxy health checks |
| Data-path hops | Consumer → provider directly when network allows | Consumer → proxy → provider |
| Strengths | Fewer proxy hops, metadata/zone selection, topology-aware | Centralized control, no specialized SDK in callers |
| Risks | Stale caches per client, SDK divergence, retry storms | Proxy hop/cost and an operational choke point |
| Alibaba Cloud example | SCA Nacos Discovery + Spring Cloud LoadBalancer | ALB, ACK Ingress/Service, Cloud-native API Gateway |

```mermaid
flowchart TB
    subgraph ClientLB["Client-side load balancing"]
      C["Enrollment client"] --> REG["Discovery view / Spring Cloud LoadBalancer"]
      REG --> P1["course-service A"]
      REG --> P2["course-service B"]
      REG --> P3["course-service C"]
    end
    subgraph ServerLB["Server-side load balancing"]
      C2["Enrollment client"] --> VIP["ALB / Ingress / K8s Service VIP"]
      VIP --> S1["course-service A"]
      VIP --> S2["course-service B"]
      VIP --> S3["course-service C"]
    end
```

**Both can coexist**, yet you must track how many layers are selecting instances. For example, if a caller uses Spring Cloud LoadBalancer to pick a Nacos service **registering an ALB IP**, and the ALB then selects a Pod, you add an extra hop/latency and lose direct Pod selection. Never design "double load balancing" without an explicit purpose.

### 2.2. Why Is Service Discovery Needed?

In autoscaling systems, Pod/ECS addresses change constantly. The registry provides the mapping:

```text
logicalServiceId = course-service
namespace = prod-ns
group = LMS_GROUP
cluster = az-a
instances = [
  {ip: 10.20.1.11, port: 8080, healthy: true, enabled: true, weight: 1},
  {ip: 10.20.2.12, port: 8080, healthy: true, enabled: true, weight: 2}
]
```

The consumer only needs the service ID. Nacos does not act as an HTTP proxy between the two apps: the consumer picks an instance through the framework, then the **HTTP client opens a connection directly** to the chosen address. Therefore VPC/SGs/network policies must still permit **consumer Pod/ECS → provider IP:port**; reaching the registry alone is not enough.

### 2.3. When to Choose Which Model?

- **Spring Cloud Alibaba microservices on ECS/ACK needing zone/metadata/instance-weight routing:** consider Nacos + client LB.
- **Polyglot apps without Nacos SDK integration needing a stable endpoint:** use ALB/Ingress or Kubernetes Service.
- **Public Internet ingress:** prefer ALB/Cloud-native API Gateway + WAF/TLS/Auth; never publish Nacos runtime instance IPs publicly to external clients.
- **Service-to-service inside ACK already using Kubernetes Service DNS and EndpointSlices:** `http://course-service.namespace.svc.cluster.local` and K8s Service LB may suffice without Nacos.
- **Mixed ECS and ACK environments:** Nacos serves well as a shared registry if all advertised IPs/ports are routable and properly secured.
- **Cross-region:** never assume a Nacos namespace or weight solves cross-region routing/DR; explicit networking, latency, traffic steering, data consistency, and failover policies are required.

## 3. Keeping Each Component's Responsibility Clear

| Component | Role | What It Does Not Do Automatically |
|---|---|---|
| **Nacos Server / MSE Nacos** | Stores registry view, handles registrations/heartbeats, pushes updates | Does not proxy individual HTTP requests to providers |
| **Nacos client SDK** | Subscribes/queries services, maintains local service view/cache, reconnects | Does not make HTTP requests idempotent automatically |
| **SCA Nacos Discovery** | Bridges Nacos with Spring `ServiceRegistry/DiscoveryClient` | Does not replace all LoadBalancer algorithms |
| **Spring Cloud LoadBalancer** | Fetches instance list, filters/selects instances per supplier/strategy | Does not replace business retries/transactions |
| **RestTemplate/RestClient/WebClient** | Executes HTTP calls to the selected URI | Does not perform service discovery without `@LoadBalanced` integration |
| **OpenFeign** | Declarative HTTP client by service ID; can use Spring Cloud LoadBalancer | Does not automatically include LB if starter/dependency is missing |
| **CloudMonitor/SLS/Actuator** | Observes lists/latency/errors | Does not replace readiness or health policies |
| **Sentinel/circuit breaker** | Limits, isolates, and degrades when upstream fails | Does not guarantee accurate instance registration/deregistration |

### 3.1. Instance Selection Chain

```mermaid
sequenceDiagram
    participant P as course-service instance
    participant N as MSE Nacos
    participant NC as Nacos client SDK
    participant DC as DiscoveryClient
    participant LB as Spring LoadBalancer
    participant E as enrollment-service
    P->>N: Register(service, ip, port, metadata)
    N-->>NC: Push updated ServiceInfo to subscriber
    NC->>NC: Refresh local view/listeners
    E->>LB: GET http://course-service/v1/courses/42
    LB->>DC: Get instances (via supplier/cache)
    DC->>NC: Query SDK local discovery view
    NC-->>DC: [A, B, C] eligible instance data
    DC-->>LB: ServiceInstances
    LB->>LB: Filter/choose one instance
    LB-->>E: Resolved host:port
    E->>P: HTTP request to selected instance
    P-->>E: Response
```

**Intentional simplification:** while the Spring LB cache is valid, `ServiceInstanceListSupplier` can serve the cached list instead of querying `DiscoveryClient` on every request. Once the Nacos client cache updates from a push, the LB cache **may still hold the old snapshot**; update lag seen by the app exceeds Nacos push latency alone.

## 4. SCA/Spring Boot/Spring Cloud Versions and Baseline Selection

### 4.1. Published Compatibility Matrix

| SCA Line | Spring Boot | Spring Cloud | Nacos Client per Release Notes |
|---|---|---|---|
| `2025.0.x` | `3.5.x` | `2025.0.x` | Nacos 3.0.x per BOM/release |
| `2025.1.x` | `4.0.x` | `2025.1.x` | Nacos 3.1.x per BOM/release |
| `2023.0.x` (older) | `3.2–3.3` per patch | `2023.0.x` | Check specific patch release notes |

Per [SCA release notes 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/), `2025.0.0.0` pairs with Spring Cloud `2025.0.0`/Boot `3.5.0`; `2025.1.0.0` pairs with Cloud `2025.1.0`/Boot `4.0.0`. **Never mix Spring Boot 3.5 with SCA 2025.1 just because both say "2025."** In production, select **BOMs by release train** and check support matrices, CVEs, and Jakarta/Jackson/client APIs.

### 4.2. Breaking Changes That Can Break Service Discovery

- Starting in **SCA 2025.1.x**, the Nacos module dropped **Spring Cloud Bootstrap** support: do not use `bootstrap.yml`/`bootstrap.properties` to configure Nacos; use `application.yml` and `spring.config.import` for Nacos Config if needed.
- Starting in **SCA 2025.0.x**, when using the `public` namespace or an empty namespace ID, run **Nacos Server 3.x** per SCA docs compatibility requirements.
- Starting in **SCA 2025.0.x**, Nacos Config/Discovery **HealthIndicators are disabled by default**; if enabling them, understand their impact on Kubernetes liveness.
- `spring.cloud.loadbalancer.ribbon.enabled=false` still appears in some legacy examples, yet **never build new apps on Netflix Ribbon**; use Spring Cloud LoadBalancer.
- MSE Nacos doc pages showing Spring Boot `2.1.4.RELEASE`/Spring Cloud Greenwich reflect **legacy instructions**; never copy those Maven dependencies into a new 2026 system.

### 4.3. Illustrative Maven Dependencies: Boot 3.5/SCA 2025.0 Line

Abbreviated Maven `pom.xml` example — uses BOMs without pinning individual versions on the Nacos starter:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.lms</groupId>
  <artifactId>enrollment-consumer</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <properties>
    <java.version>21</java.version>
    <spring-cloud.version>2025.0.0</spring-cloud.version>
    <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-dependencies</artifactId>
        <version>${spring-cloud.version}</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
      <dependency>
        <groupId>com.alibaba.cloud</groupId>
        <artifactId>spring-cloud-alibaba-dependencies</artifactId>
        <version>${spring-cloud-alibaba.version}</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
  </dependencies>
</project>
```

**Purpose:** illustrates version alignment and the two required dependencies. When running for real, check artifact/BOM availability in your repository, approved security patches, provider/consumer dependencies, and Nacos environment. This example does not require creating extra projects outside assigned files.

## 5. Nacos Naming Model: Namespace, Group, Service, Cluster, Instance

### 5.1. Service Identity Is Not Just a Name String

A Nacos service is typically identified by:

```text
namespaceId + groupName + serviceName
  -> instance list
      clusterName + IP + port + healthy + enabled + weight + metadata + ephemeral
```

| Field | Meaning | Lab Example |
|---|---|---|
| `namespace` | Isolates environments/tenants in the registry | `prod-namespace-id` |
| `group` | Groups services within the same namespace | `LMS_GROUP` |
| `serviceName` | Logical name consumers invoke | `course-service` |
| `clusterName` | Groups instances by zone/AZ/deployment unit | `az-a` |
| `ip/port` | Actual reachable endpoint | `10.20.1.11:8080` |
| `healthy` | Registry considers instance healthy per health logic | `true` |
| `enabled` | Eligible to be discovered/selected | `true` |
| `weight` | Relative load distribution hint | `3.0` |
| `metadata` | Version, zone, environment, capabilities | `version=v2` |
| `ephemeral` | Temporary instance tied to client/heartbeat | `true` |

**Namespace/group do not automatically create VPN/network isolation or security permissions:** if apps hold wrong network paths or credentials, the registry can still be cross-accessed. Enforce Nacos authentication/authorization, MSE VPC access, and RAM/secret controls.

### 5.2. Nacos Cluster Is Not Automatically an Alibaba Cloud Availability Zone

`clusterName=az-a` is a **logical label**. Nacos does not verify that the instance physically runs in Alibaba Cloud AZ-A. If misconfigured or if Pods are rescheduled to another AZ, locality decisions become inaccurate. Keep metadata, ACK node labels, VPCs, and instance placement consistent and test with real traffic.

### 5.3. Ephemeral vs. Persistent

Per [Nacos service registry overview](https://nacos.io/en/docs/latest/manual/user/naming/overview/):

- **Ephemeral:** suited for dynamic app instances (ECS processes, Pods). State depends on runtime client/gRPC connections or heartbeats; disconnects/timeouts remove the instance, and reconnecting re-registers it.
- **Persistent:** suited for administrative/health-checked CP/persistent registration, distinct from ephemeral Pod lifecycles.
- **Never mix ephemeral and persistent under the same service identity** on Nacos 3.x per service-type constraints; design the registry/service up front.
- On restarts/scaling, apps must publish valid IPs/ports; "fixing" missing instances by registering permanent entries manually only masks network/SDK bugs.

### 5.4. Healthy, Enabled, and Weight Are Not Synonymous

- `healthy=false`: Nacos flags the instance unhealthy; most runtime discovery/selection skips it, **except under special protection modes**.
- `enabled=false`: excluded from consumer-eligible lists per Nacos semantics; useful for draining.
- `weight=0`: in client selectors that honor weights, typically receives zero traffic; **verify the client algorithm**.
- `weight=10` vs. `weight=1`: Nacos **stores/pushes metadata**, yet does not force a 10:1 HTTP traffic split if the client runs round-robin.
- `metadata.version=v2`: a hint only; without a filter/hint/gray policy, a v1 consumer's request can still hit a v2 provider.

**Protection Threshold Warning:** when the healthy ratio drops below the protection threshold, Nacos may return a broader list marking unhealthy instances as healthy inside the protected view to avoid empty lists. This availability-first safeguard **does not make broken instances healthy again**. Monitor the true origin of health states during cascading failures.

Source: [Nacos Health, Weight, and Metadata](https://nacos.io/en/docs/latest/manual/user/naming/health-and-metadata/).

## 6. Registration/Deregistration Lifecycle and Address Updates

### 6.1. When a Provider Starts

1. Spring Boot web server binds its port and completes startup lifecycle phases.
2. Nacos SCA auto-registration uses `ServiceRegistry/Registration`; SCA docs describe using `WebServerInitializedEvent` to trigger registration.
3. The SDK sends service identity/IP/port/cluster/weight/metadata/ephemeral to Nacos.
4. Nacos stores the runtime instance state and emits a service-changed event to subscribers.
5. Consumers receive the push, update local views, and Spring LoadBalancer sees the new list depending on cache state.
6. Subsequent requests pick an instance per rules and open TCP/HTTP connections to the provider.

**Registration does not guarantee readiness:** if the web port opens before DB connections/migrations/cache warm-up finish, the provider can serve errors. Align registration/readiness/lifecycle hooks properly rather than relying solely on "process started."

### 6.2. When a Provider Stops

1. Stop accepting **new requests** and transition to draining/disabled/`weight=0` (per policy and SCA integration).
2. Allow time for Nacos pushes and client caches to shift away to live instances; never assume all subscribers switch instantaneously.
3. Wait for in-flight requests to finish within a bounded deadline; stop accepting new work indefinitely.
4. Deregister from Nacos/close SDK and stop the container gracefully.
5. On a process crash, Nacos ephemeral cleanup relies on connection/heartbeat timeouts; stale callers may fail during that window.
6. Ensure rolling deployments never drop healthy endpoints to zero.

### 6.3. Timeline of an Update

```mermaid
sequenceDiagram
    participant P as Provider B
    participant N as Nacos server
    participant SDK as Consumer SDK cache
    participant LB as Spring LB cache
    participant C as Consumer HTTP client
    P->>N: register B / change enabled=false
    N-->>SDK: service change PUSH
    SDK->>SDK: replace local ServiceInfo view
    Note over SDK,LB: LB cache may hold old snapshot until TTL
    C->>LB: next service call
    LB-->>C: select from current LB view
    C->>P: call selected host:port (may be stale)
    Note over C,P: Timeouts/retry/graceful drain still needed
```

**A Nacos push does not abort in-flight connections**, close idle HTTP keep-alive sockets, or undo side effects already sent to the old provider. Instance-list freshness only governs **endpoint selection for future requests** within client framework limits.

## 7. Subscription Push, Local Cache, and Recovering Missed Updates

### 7.1. Query vs. Subscribe

- **Query:** fetches a point-in-time registry snapshot; receives no future updates.
- **Subscribe:** expresses interest in a service; Nacos returns the current service view and **pushes** updates whenever instances go online/offline or change health/weight/metadata.
- The SDK maintains the view in memory/cache and notifies listeners on diffs.
- Push is **best-effort over the connection lifecycle**; on disconnects, reconnecting must redo subscriptions and re-query to restore state.
- An HTTP OpenAPI query is not equivalent to a long-lived SDK subscription; use the supported SDK for reactive updates.

Sources: [Nacos Subscription, Push, and Operations](https://nacos.io/en/docs/latest/manual/user/naming/subscription-and-ops/) and [Nacos SDK Runtime Guide](https://www.nacos.io/en/docs/next/manual/user/sdk/runtime-guide/).

### 7.2. Local Cache Is Not the Source of Truth

When Nacos is temporarily unavailable:
- The SDK can fall back to the **last known view** or failover cache to preserve availability depending on config/version.
- If the view is stale, dead Pods may still get selected; enforce timeouts, bounded retries, and circuit breakers.
- If the list is genuinely empty, **fail fast** cleanly; keeping an old snapshot forever can hide real downtime and hammer dead endpoints endlessly.
- Nacos **push-empty protection** prevents overwriting a useful list with an anomalous empty update, yet you must distinguish a registry outage from an intentional scale-to-zero.
- Upon reconnecting, the Nacos SDK restores registrations and subscriptions; monitor resubscribe/re-query recovery rather than immediately restarting every service.

### 7.3. Nacos Watch Property Differs from Native Nacos Push

SCA docs list `spring.cloud.nacos.discovery.watch.enabled=false` as default for **Spring-side watching**; the Nacos SDK manages its own native subscription/reconnect mechanism. Never claim "enabling watch is required for push" or "disabling watch freezes the instance list" without checking the implementation/version. In labs, observe **SDK `ServiceInfo` changes**, `DiscoveryClient.getInstances()`, and LB behavior—never infer from property names alone.

### 7.4. Failure-Tolerance Configuration

SCA 2025.x documents `spring.cloud.nacos.discovery.failure-tolerance-enabled` in the advanced configuration guide. When enabled, discovery failures may return the **last available list**, reducing outages during Nacos jitters. This is a **consistency vs. availability trade-off**, not something to turn on blindly for every production workload. Check exact patch/version docs, stale-endpoint rates, circuit breakers, and maximum acceptable staleness.

## 8. Spring Cloud LoadBalancer: Data Layers and Selection Policies

### 8.1. Path Inside Spring Cloud Commons

```mermaid
flowchart TD
    R["RestTemplate / RestClient / WebClient / Feign\nserviceId=course-service"] --> CL["LoadBalancerClient /\nReactorLoadBalancer"]
    CL --> S["ServiceInstanceListSupplier chain"]
    S --> E["Optional request context filters:\nzone / hint / sticky / same-instance"]
    S --> CACHE["Optional Caffeine or Default LB Cache"]
    CACHE --> DISC["DiscoveryClientServiceInstanceListSupplier"]
    DISC --> NACOS["NacosDiscoveryClient → SDK local ServiceInfo"]
    NACOS --> SERVER["MSE Nacos service registry\nsubscription, push, resync"]
    E --> SEL["RoundRobin / Random / Weighted selection"]
    SEL --> HOST["HTTP client to selected ip:port"]
```

**Supplier wrapper order matters.** Spring Cloud docs advise placing `CachingServiceInstanceListSupplier` or `HealthCheckServiceInstanceListSupplier` **immediately after the discovery supplier**, before request-specific filters; wrapping in reverse order can cache a list filtered for Request A and wrongly serve it to Request B.

### 8.2. Default Round-Robin

Spring Cloud LoadBalancer uses `RoundRobinLoadBalancer` as its default algorithm in standard integrations:

```text
List = [A, B, C]
Calls 1..9: A, B, C, A, B, C, A, B, C
```

This assumes **a static list and a single client**. In production:
- Multiple consumer Pods maintain **independent** round-robin counters, not a global round robin.
- If A is slower than B, each instance may get equal request counts yet unequal CPU load.
- Request lifetimes, cache updates, and retries skew distributions over short windows.
- Nacos cluster labels/zone filters can narrow candidate pools.

### 8.3. Random and Weighted

- **Random:** picks uniformly from eligible instances; simple, effective for many workloads, and converges smoothly at high request volumes.
- **Weighted:** relative selection probability for instance `i` approaches `weight_i / Σweights` when supported by the algorithm on a steady view.
- **Zone preference:** favors local AZ/cluster metadata with explicit failover when local instances are absent.
- **Hint/metadata:** selects by version/capability/tenant partition; must define fallback or rejection when no eligible instance matches.

For example, with instance A weight 3 and B weight 1, across 10,000 independent requests you expect roughly 75% A / 25% B—**not strictly 3:1 in every 4 requests**. If the client still uses default round-robin, you may see 50:50 even while Nacos displays weights 3 and 1.

## 9. Weighted Nacos Load Balancing: Why Weight Edits Take No Effect

### 9.1. Two Places to Check

Alibaba Cloud MSE published guidance (**2026-03-11**) on why editing Nacos weights leaves traffic split evenly:

1. **Nacos stores/pushes weight** as registry metadata.
2. **The client-side framework decides whether to read and honor weight.**
3. In the default SCA setup, nonzero weights may still receive equal traffic; weight `0` usually excludes the instance.
4. To activate the Nacos-aware weighted load balancer, enable `spring.cloud.loadbalancer.nacos.enabled=true` per MSE guidance.
5. If using pure Spring Cloud LoadBalancer, `spring.cloud.loadbalancer.configurations=weighted` or `withWeighted()` supplier reads weights, provided weight sits under the **expected metadata key**.
6. Check whether any custom `@LoadBalancerClient` bean/rule overrides it.

Sources: [MSE — Instance weight changes not taking effect (2026)](https://www.alibabacloud.com/help/en/mse/support/what-do-i-do-if-the-modified-weight-of-an-application-instance-does-not-take-effect-on-an-mse-nacos-instance), [Spring Cloud LoadBalancer — Weighted selection](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

### 9.2. Nacos-Aware Configuration (Lab)

```yaml
spring:
  cloud:
    loadbalancer:
      nacos:
        enabled: true
```

Never enable multiple custom strategies together without verifying **auto-configuration precedence**. If an app already defines a custom `@LoadBalancerClient`, the property above might not take effect as expected.

### 9.3. Weighted `ServiceInstanceListSupplier` (Pure Spring Cloud)

```java
// Spring Cloud LoadBalancer docs sample; DO NOT place config class under
// @SpringBootApplication component-scan unless child contexts are understood.
public class WeightedInstanceSupplierConfig {
    @Bean
    ServiceInstanceListSupplier supplier(ConfigurableApplicationContext context) {
        return ServiceInstanceListSupplier.builder()
            .withDiscoveryClient()
            .withCaching()
            .withWeighted()
            .build(context);
    }
}

// Apply specifically to the course-service client:
// @LoadBalancerClient(name = "course-service",
//                     configuration = WeightedInstanceSupplierConfig.class)
```

Because LB creates child contexts per service ID, keep custom config classes out of global component scans or omit `@Configuration` depending on registration style. If combining SCA Nacos-aware rules and custom weighted suppliers, test to confirm only **one** strategy governs the client.

### 9.4. Weight-Based Canary

Try:
1. A=9, B=1 to approximate 90/10 when weighted LB is enabled.
2. Observe enough requests alongside latency/health/zones, distinguishing HTTP requests from keep-alive connections.
3. If B's error rate/p95 climbs, drop B weight to 0 or disable per runbook while tracking list propagation.
4. Avoid 100% production canary traffic before verifying Nacos watch/cache behavior and fault responses.
5. Weights do not isolate traffic by user/version; if a 10% sticky user cohort is needed, use consistent hashing/hints/routing policies with cohort IDs and audits—not random weights alone.

## 10. Instance Filters and Locality-Aware Routing

### 10.1. Zone Preference

A deployment spanning two Availability Zones:

```text
Nacos course-service:
  A1, A2 -> az-a
  B1, B2 -> az-b

Consumer enrollment-service in az-a:
  prefer A1/A2 to lower cross-AZ latency
  fail over to B1/B2 if az-a has no healthy instances
```

Local preference is safe only when:
- Local AZ capacity is sufficient.
- Cross-AZ failover is enabled where service policy permits.
- Nacos cluster/metadata comes reliably from infra/schedulers rather than error-prone hand-typed labels.
- Cross-AZ costs, p95, error rates, and inter-zone RPO/RTO are measured.
- You do not assume traffic shifts **instantly** when an entire AZ drops: registry/SDK/cache/network timeouts all take time.

### 10.2. Hints and Version-Aware Routing

```text
Request: x-release-cohort=pilot-v2 (trusted/app-assigned)
Eligible:
  metadata.version=v2 AND healthy=true AND enabled=true
Fallback:
  route to v1 only if API/schema compatibility is approved,
  otherwise controlled failure (do not silently mix incompatible versions).
```

Spring Cloud LoadBalancer offers `HintBasedServiceInstanceListSupplier` and custom metadata filters; extracting hints from headers requires a trust boundary. Never trust an Internet-client-supplied `X-Release=production-admin` header to bypass tenant isolation.

### 10.3. Limitations of Same-Instance (Sticky) Selection

Spring Cloud offers a request-based sticky session supplier for certain clients using an `instanceId` cookie. However:
- Once a Pod is deleted, the old sticky ID is invalid and a new instance must be chosen.
- Session state belongs in Redis/Tair/RDS or stateless JWTs, not inside a single Pod.
- Stickiness cannot keep a removed instance reachable during rolling updates.
- If WebSocket/gRPC streams require stickiness, design connection draining and reconnection rather than copying HTTP GET policies mechanically.

## 11. Two Caching Layers: Nacos SDK and Spring Cloud LoadBalancer

### 11.1. Non-Atomic Update Timeline

The Nacos SDK receives pushes and swaps its local `ServiceInfo`. Spring LoadBalancer may separately cache `ServiceInstanceListSupplier` via Caffeine or the default cache. Therefore, "SDK received the push" **does not mean** LB picks from the new list immediately.

```mermaid
flowchart LR
    N["Nacos changed at t0"] --> PUSH["Push/requery at t1"]
    PUSH --> SDK["Nacos SDK local ServiceInfo"]
    SDK --> DC["DiscoveryClient"]
    DC --> LBC["Optional Spring LB cache until t2"]
    LBC --> SEL["Instance selection at t3"]
    SEL --> HTTP["Request to ip:port"]
```

Suppose A leaves the registry at `t=0`, the SDK learns at `t=0.1s`, yet LB caches `[A, B, C]` until `t=30s`. A **can still** be picked inside that stale cache window. This is an illustration of stale lists, **not a Nacos SLA**.

Per [Spring Cloud Commons LoadBalancer docs](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html), the default cache uses a **35-second TTL** and initial capacity of **256** in the referenced release; `spring.cloud.loadbalancer.cache.enabled=false` disables the LB cache layer.

```yaml
spring:
  cloud:
    loadbalancer:
      cache:
        enabled: true
        ttl: 10s
        capacity: 256
```

### 11.2. Disabling LB Cache Does Not Query Nacos Server Every Request

The Nacos SDK already maintains a local subscribed view. In a POC, test `cache.enabled=false` to eliminate double caching, while measuring CPU, memory, call counts, list update latency, and effects on the supplier chain. Never shrink TTL excessively in production without benchmarking.

### 11.3. Supplier Ordering Matters

When filtering by zone/hint/tenant, avoid caching a **list already filtered for Request A** and returning it to B. Spring advises placing `CachingServiceInstanceListSupplier` or `HealthCheckServiceInstanceListSupplier` directly after the discovery supplier and before request-based filters.

```java
// Custom supplier applied only to a specific client.
@Bean
ServiceInstanceListSupplier supplier(ConfigurableApplicationContext context) {
    return ServiceInstanceListSupplier.builder()
        .withDiscoveryClient()
        .withCaching()
        .withZonePreference()
        .build(context);
}
```

`HealthCheckServiceInstanceListSupplier` maintains its own replay cache; do not stack multiple cache/health wrappers arbitrarily.

| Option | Advantage | Risk |
|---|---|---|
| LB cache TTL 35s | Low churn, low CPU cost | Stale endpoints can linger longer |
| TTL 5–10s | Faster convergence | Slightly higher overhead |
| LB cache off, use SDK view | Observes Nacos pushes faster | Must verify performance/filter semantics |
| HealthCheck supplier | Proactively drops failing endpoints | Extra probes/caching and false positives |
| Last-known-view fallback | Calls continue during registry outages | Hits dead IPs and hides scale-to-zero |

## 12. Nacos Discovery Configuration for Provider/Consumer

### 12.1. Provider `course-service`

```yaml
server:
  port: ${SERVER_PORT:18081}

spring:
  application:
    name: course-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
        namespace: ${NACOS_NAMESPACE:}
        group: ${NACOS_GROUP:LMS_GROUP}
        cluster-name: ${NACOS_CLUSTER:az-a}
        weight: 1
        ephemeral: true
        register-enabled: true

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

- `spring.application.name` is the logical name, `namespace` is the **namespace ID**, and `group` must match the consumer.
- `cluster-name=az-a` is only a label, **not automatically verified** as real AZ-A.
- Public/empty namespace in SCA 2025.0.x requires Nacos Server 3.x per compatibility guidance.
- Localhost `127.0.0.1:8848` is for labs only; production uses private MSE endpoints and secure credentials.
- `register-enabled=false` is only for apps that do not expose provider endpoints; never set it on `course-service`.

### 12.2. Consumer `enrollment-service`

```yaml
server:
  port: ${SERVER_PORT:18090}

spring:
  application:
    name: enrollment-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
        namespace: ${NACOS_NAMESPACE:}
        group: ${NACOS_GROUP:LMS_GROUP}
        cluster-name: ${NACOS_CLUSTER:az-a}
    loadbalancer:
      nacos:
        enabled: true
      cache:
        ttl: 10s
      stats:
        micrometer:
          enabled: true
```

`spring.cloud.loadbalancer.nacos.enabled=true` activates Nacos-aware load balancing per Alibaba MSE docs, useful for weights. If a custom `@LoadBalancerClient` exists, verify auto-configuration precedence; never assume every property applies silently. With SCA 2025.1.x, `bootstrap.yml` is no longer supported for Nacos; use `application.yml`/`spring.config.import`. **Service discovery** and **Nacos Config data import** are separate capabilities.

## 13. Provider Spring Boot: Endpoint Exposing `instanceId`

```java
// Boot 3.x demo; package/imports omitted.
@SpringBootApplication
public class CourseServiceApplication {
    public static void main(String[] args) {
        SpringApplication.run(CourseServiceApplication.class, args);
    }
}

@RestController
@RequestMapping("/v1/courses")
class CourseController {
    @Value("${INSTANCE_ID:course-unknown}")
    private String instanceId;

    @GetMapping("/{id}")
    Map<String, Object> get(@PathVariable long id) {
        return Map.of(
            "courseId", id,
            "title", "Nacos Discovery Lab",
            "servedBy", instanceId);
    }
}
```

Run three instances with the same `spring.application.name=course-service`, differing in `SERVER_PORT` and `INSTANCE_ID` (e.g., A:18081, B:18082, C:18083). `servedBy` is purely for **lab observation**; never expose internal topology to public production Internet clients. This is a structural class snippet requiring proper imports and build wrappers.

## 14. Consumer `@LoadBalanced` `RestTemplate`

### 14.1. Bean with Load-Balancing Interceptor

```java
@Configuration
class ClientConfig {
    @Bean
    @LoadBalanced
    RestTemplate loadBalancedRestTemplate(RestTemplateBuilder builder) {
        return builder
            .setConnectTimeout(Duration.ofSeconds(1))
            .setReadTimeout(Duration.ofSeconds(2))
            .build();
    }
}
```

### 14.2. Calling by Service Name

```java
@RestController
@RequestMapping("/lab")
class EnrollmentLabController {
    private final RestTemplate http;

    EnrollmentLabController(
            @Qualifier("loadBalancedRestTemplate") RestTemplate http) {
        this.http = http;
    }

    @GetMapping("/course/{id}")
    ResponseEntity<String> course(@PathVariable long id) {
        return http.getForEntity(
            "http://course-service/v1/courses/{id}",
            String.class, id);
    }
}
```

`course-service` in the URL is resolved by LoadBalancer to an instance IP/port before the HTTP call leaves. `new RestTemplate()` without `@LoadBalanced` treats that host as regular DNS and skips Nacos. When multiple `RestTemplate` beans exist, use `@Qualifier` to avoid ambiguity. This example illustrates **idempotent GET** only—never make payment POSTs blindly retryable.

**When the eligible list is empty:** depending on the HTTP integration, a 503 or exception is thrown; map it to a controlled response logging the service ID and reason. Before retrying, verify service name, namespace/group, enabled/healthy flags, Nacos SDK, and networking.

## 15. `RestClient`, `WebClient`, and `OpenFeign`

### 15.1. Spring `RestClient` (Blocking)

```java
@Configuration
class ModernClientConfig {
    @Bean
    @LoadBalanced
    RestClient.Builder lbRestClientBuilder() {
        return RestClient.builder();
    }
}

@Service
class CourseRestClient {
    private final RestClient rest;

    CourseRestClient(
            @Qualifier("lbRestClientBuilder") RestClient.Builder builder) {
        this.rest = builder.build();
    }

    String get(long id) {
        return rest.get()
            .uri("http://course-service/v1/courses/{id}", id)
            .retrieve()
            .body(String.class);
    }
}
```

Requires a Spring Cloud version with `RestClient` integration; ensure the LoadBalancer interceptor applies to the bean/builder and configure timeouts/TLS/connection pools per release.

### 15.2. `WebClient` (Reactive)

```java
@Configuration
class ReactiveConfig {
    @Bean
    @LoadBalanced
    WebClient.Builder lbWebClientBuilder() {
        return WebClient.builder();
    }
}

@Service
class ReactiveCourseClient {
    private final WebClient client;

    ReactiveCourseClient(
            @Qualifier("lbWebClientBuilder") WebClient.Builder builder) {
        this.client = builder.build();
    }

    Mono<String> get(long id) {
        return client.get()
            .uri("http://course-service/v1/courses/{id}", id)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

Requires Spring WebFlux and Reactor; never call `block()` on the event loop. Reactive retries/circuits/backpressure must enforce deadlines and verify idempotency.

### 15.3. `OpenFeign`

```java
@FeignClient(name = "course-service")
interface CourseFeignClient {
    @GetMapping("/v1/courses/{id}")
    String byId(@PathVariable("id") long id);
}
```

Requires `spring-cloud-starter-openfeign` and `@EnableFeignClients`; **the Spring Cloud LoadBalancer dependency is optional**, so add `spring-cloud-starter-loadbalancer` if missing. OpenFeign uses `FeignBlockingLoadBalancerClient` when integrated. Specifying `url=https://static-host` bypasses discovery. Feign's `Retryer` is separate from Spring Cloud LoadBalancer/resilience retry policies; avoid stacking retries across layers.

Sources: [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html), [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html).

## 16. Health: Nacos Health Differs from Readiness, Liveness, and Client Health Checks

| Type | Who Measures It | Limitation |
|---|---|---|
| Nacos `healthy` | Heartbeat/gRPC/registry checker | Does not verify business SQL succeeds |
| Nacos `enabled` | Operator/management policy | Does not automatically flip K8s readiness |
| ACK/K8s readiness | kubelet / EndpointSlice | Does not guarantee Nacos has removed the Pod |
| ACK/K8s liveness | kubelet | A registry outage is **not necessarily** a reason to restart |
| LB HealthCheck supplier | Consumer HTTP probes | Adds probe traffic, separate cache, and false positives |
| Business p95/5xx | App tracing/SLOs | Can degrade even while health endpoint returns 200 |

### 16.1. SCA Nacos `HealthIndicator`

Since 2025.0.x, SCA **disables Nacos Config/Discovery HealthIndicators by default**. You can enable them for separate observation:

```yaml
spring:
  cloud:
    nacos:
      discovery:
        health-indicator:
          enabled: true
```

**Official warning:** never wire `/actuator/health` including Nacos health into a **Kubernetes liveness probe**. Network jitter to Nacos can mass-restart Pods even while the app continues serving from cache, triggering a cascading failure. Liveness should point to `/actuator/health/liveness`, readiness to `/actuator/health/readiness`; monitor Nacos connectivity separately.

### 16.2. `HealthCheckServiceInstanceListSupplier`

Spring LoadBalancer includes a health-check supplier that probes `/actuator/health` by default if no path is configured. Useful for static discovery; with Nacos already providing health states, it is usually **unnecessary** and adds network/probe load. `spring.cloud.loadbalancer.health-check.refetch-instances` can trigger delegate refetching if the list does not auto-refresh; check version behavior and probe volume. The health supplier uses its own replay cache—avoid misordering extra caching layers.

### 16.3. Why Might Registry Show Healthy Yet HTTP Returns 5xx?

- Provider registered before DB migrations/readiness completed.
- Pod is terminating/in a GC pause before heartbeat expires.
- Nacos protection threshold returned actually broken instances.
- LB cache/HTTP keep-alive kept picking a stale endpoint.
- RDS connection pool exhausted during business calls while the health URL still returns 200.

**Prevention:** readiness + drain/deregistration + tuned cache + timeouts/circuit breakers + business telemetry. Never assume `healthy=true` means zero 5xx.

## 17. Rolling Deployment on ACK: Stop Accepting Traffic Before the Pod Vanishes

### 17.1. Proper Sequence

```mermaid
sequenceDiagram
    participant K as ACK / Kubernetes
    participant P as Old course-service Pod
    participant N as MSE Nacos
    participant C as Enrollment consumers
    K->>P: SIGTERM / termination starts
    P->>P: Transition to draining / readiness false
    P->>N: Disable or deregister when supported
    N-->>C: Change push / resubscription
    Note over C: SDK updates; Spring LB cache may lag
    C->>P: One stale request can still arrive
    P->>P: Finish bounded in-flight requests
    P-->>C: Complete response or controlled reject
    K->>P: Terminate within grace period
```

This is a **target model**, not an atomic order guaranteed by Kubernetes/Nacos. `preStop`, SIGTERM, EndpointSlice updates, SDK deregistration, and cache convergence can interleave. **Do not kill the process before clients have a chance to drop the endpoint** if you want fewer connection resets; neither should Pods hang forever.

### 17.2. Spring Boot Graceful Shutdown

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Upon receiving SIGTERM, Boot stops accepting new requests and allows in-flight HTTP requests to finish within the embedded server's limits. Ensure `terminationGracePeriodSeconds` exceeds `preStop`/drain, response deadlines, cleanup, and shutdown time. Even graceful shutdown **does not guarantee every consumer SDK has refetched**, nor does it resolve side effects when a request commits just as the response drops.

### 17.3. Draft Lab ACK Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: course-service-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: course-service-lab
  template:
    metadata:
      labels:
        app: course-service-lab
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: course-service
          image: registry.example.invalid/lms/course-service:lab-v1
          ports:
            - containerPort: 8080
          env:
            - name: SERVER_PORT
              value: "8080"
            - name: NACOS_SERVER_ADDR
              valueFrom:
                configMapKeyRef:
                  name: nacos-lab-settings
                  key: serverAddr
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 3
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 10
```

**Illustrative manifest only:** image, ConfigMap, RAM, Secrets, SG, namespace, and ports are not provisioned. If the app serves health on a dedicated management port or uses mTLS/sidecars, adjust probes accordingly. A Deployment with a readiness probe **does not automatically set Nacos `enabled=false`**; check SCA lifecycle, graceful deregistration, and cache latency.

### 17.4. Evidence-Based Draining

Before stopping old Pods, measure:
- Timestamp when K8s readiness turns false.
- Timestamp when Nacos service list drops the old Pod.
- Timestamp when each consumer SDK receives the service change.
- Timestamp when Spring LB's final view drops the old Pod.
- Count of calls hitting the old Pod after cutoff.
- P99 request duration and drain time.
- Retries/duplicate side effects during the rolling update.

A `preStop: sleep 15` can help **within a measured configuration**, yet is not a guarantee. For strict draining, combine endpoint/drain state, LB cache TTL tuning, and connection-level graceful handling instead of hiding logic bugs behind sleeps.

### 17.5. Scale-to-Zero

When a service scales to 0, Nacos can become empty; consumers need explicit policies (HTTP 503, fallback/circuit) instead of holding a stale list forever. Nacos push-empty protection or discovery fail-tolerance can keep last-known endpoints around: **test scale-to-zero explicitly** rather than assuming it behaves like a K8s Service with zero endpoints.

## 18. Registry Outages, Stale Caches, and the Availability–Consistency Trade-off

### 18.1. Failure Matrix

| Incident | What the Consumer Sees | Action Required |
|---|---|---|
| Nacos unavailable, providers still running | Last known view may still work | Serve while monitoring staleness, bounded timeouts |
| Nacos unavailable then Pod A dies | Cache holds A even though A is unreachable | Circuit breaker, safe retries, fail fast |
| New consumer boots while registry is down | No valid list available | Init/retry budget; never hardcode prod IPs |
| Nacos push missed | SDK list becomes stale | Reconnect/requery/resubscribe/SDK logs |
| Nacos split or partial sync | Clients see differing lists | Eventual consistency, divergence monitoring |
| Registry returns anomalous empty list | Some clients keep last view | Distinguish protection/fallback from true zero-service |
| Registry returns empty due to scale-to-zero | Zero eligible instances is accurate | 503/circuit, do not keep calling dead IPs |
| Wrong namespace/group | Service visible in console, invisible to consumer | Verify full identity and auth |
| Weight edited, traffic stays even | Client rule ignores weight or cache unrefreshed | Enable Nacos-aware rule, verify requests |
| Health protection threshold active | View includes unhealthy endpoints | Alert on health ratio; do not assume truly healthy |

### 18.2. Is Last-Known-View Fallback Appropriate?

For **GET course catalogue** (read-only, cacheable), continuing to call cached endpoints during a registry outage boosts availability. For **payment state transitions** demanding strict ordering/correctness, hitting a Pod mid-schema-change or dead can be worse than returning 503.

Decide based on:
1. Maximum tolerated stale age and how to measure it.
2. Backward-compatible deployment contracts.
3. Client timeouts/circuit breakers/retry budgets.
4. Operation idempotency and transaction invariants.
5. Nacos SDK reconnect/resubscribe policies.
6. Per-route RPO/RTO/business SLOs.
7. Distinguishing a registry outage from intentional service removal.

### 18.3. Avoid Cascading Restarts

When the registry goes down while apps continue serving from cached lists, **Kubernetes liveness must not fail just because Nacos connectivity dropped**. If all ACK Pods restart together because a health indicator turned DOWN, the system loses local caches and in-flight work while hammering the struggling Nacos cluster on boot. That is why SCA 2025.x docs explicitly warn against wiring Nacos HealthIndicator into liveness.

## 19. Retries, Timeouts, Circuit Breakers, and Idempotency

### 19.1. Retrying a GET Differs from Retrying a POST

```text
GET /v1/courses/42 via A
A drops connection before responding
Retrying on B can be safe if GET has no side effects

POST /v1/enrollments via A
A COMMITs enrollment then response times out
Retrying on B can create a duplicate enrollment without an idempotency key
```

Load balancing only picks an endpoint; it **does not prove the previous attempt was never processed**. When the outcome is unknown, use a business request ID/idempotency table or query the source of truth.

### 19.2. Intentional Spring LB Retry Configuration

```yaml
spring:
  cloud:
    loadbalancer:
      retry:
        enabled: false
        # Only after proving operations are safe and bounded:
        # max-retries-on-next-service-instance: 1
        # max-retries-on-same-service-instance: 0
        # retry-on-all-operations: false
        # backoff:
        #   enabled: true
```

Here retry is **intentionally disabled** in the lab to expose root failures; do not assume every Spring Cloud version defaults to false. When enabling, verify HTTP/Feign/WebClient integration, retryable exceptions/status codes, discovery TTLs, and app policies.

### 19.3. End-to-End Deadlines

```text
HTTP request budget = 1,500 ms (example)
connect timeout     =   200 ms
read timeout        =   700 ms
backoff/jitter      = bounded
retry on next       = at most 1 for verified idempotent operations
total attempt time  <= original request budget
```

If gateway, Feign, LB, and resilience layers each retry twice, one request multiplies downstream attempts and wrecks p95/costs. Enforce one total retry budget, circuit breakers, bulkheads, and connection pool caps.

### 19.4. Circuit Breakers Do Not Remove Instances from the Registry

Sentinel/Resilience4j can open a circuit when a dependency fails while Nacos still shows `healthy=true`. Similarly, a fresh Nacos list does not automatically close an open circuit immediately. Monitor separately:
- Registry eligibility.
- LB selected instance.
- HTTP connection/circuit outcome.
- Business response/transaction status.
- Retry counts and retry-to-next-instance rates.

### 19.5. Idempotency During Failover

A consumer sending a POST may fail over to a new instance after a timeout; the provider needs a unique business key + `requestId` enforced transactionally—not an in-memory per-instance dedupe cache. Instances A and B must share an RDS ledger or other authoritative backend to recognize duplicates consistently.

## 20. Nacos 3.x gRPC and Networking on Alibaba Cloud

### 20.1. Nacos Clients Require More Than One TCP Port

```mermaid
flowchart LR
    C["enrollment-service ECS/ACK"] -->|"HTTP API/login: typically 8848"| H["Nacos HTTP"]
    C -->|"Client gRPC: typically 9848"| G["Nacos gRPC"]
    C -->|"Provider HTTP: e.g., 8080"| P["course-service Pod/ECS"]
    H --- G
```

Per [Nacos 3.x deployment docs](https://nacos.io/en/docs/latest/manual/admin/deployment/deployment-overview/) using default main port 8848:

| Port | Role | Who Should Have Access |
|---|---|---|
| `8848` | Nacos HTTP OpenAPI/admin/selected auth flows | Internal clients/tools |
| `9848` | **Client gRPC** (+1000 from main port) | Nacos SDK clients |
| `9849` | Server-to-server gRPC | Registry servers only |
| `7848` | JRaft/server consensus | Registry servers only |
| `8080` | Nacos 3.x Console | Management network only |

**MSE managed endpoints may differ from default ports/topologies**; verify console/SG requirements. When placing Nginx/VIP in front of Nacos, the client gRPC port needs **TCP forwarding**, not standard HTTP reverse proxying. Never open Nacos ports to the public Internet just because a localhost snippet worked.

### 20.2. "`curl 8848` Returns 200" Is Still Insufficient

The HTTP API can respond while the gRPC port is blocked, preventing the SDK from subscribing/receiving pushes/reconnecting. Test both registry HTTP and **client gRPC** connectivity, auth/ACLs, VPC/SG/network policies, and **consumer→provider IP/port**. Seeing `10.20.1.11:8080` in Nacos helps nothing if the source ECS lacks a route to that Pod IP.

### 20.3. Managed MSE Nacos vs. Self-Hosted

| Criterion | Managed MSE | Self-operated Nacos |
|---|---|---|
| Provision/upgrade/quorum | Per Alibaba Cloud edition/SLA | SRE team manages everything |
| Nacos SDK semantics | Still Nacos client/registry | Same if identical version/config |
| IAM/networking | RAM for cloud resources + registry auth/VPC | Self-implemented auth/TLS/SG/console |
| Cost | MSE SKU/instance/traffic/ops | ECS/ACK/storage/registry DB/operations |
| Failure handling | Caller still needs cache/timeouts/CB | Caller still needs them |
| Best fit | Production aiming to reduce Nacos ops | Labs or specialized self-managed needs |

Older MSE Spring Cloud example pages still occasionally show Spring Boot 2.x/Greenwich; **never use those versions for new 2026 apps**. Take the SCA BOM aligned with your current Boot line.

## 21. ACK Kubernetes Service, MSE Nacos, and Hybrid ECS/ACK

### 21.1. Two Service Discovery Sources

| Scenario | Suitable Discovery |
|---|---|
| ACK only, all callers in same cluster | Kubernetes Service DNS/EndpointSlices may suffice |
| Spring Cloud Alibaba microservices across ECS + ACK | Nacos acts as a convenient cross-runtime registry |
| Public clients from the Internet | Cloud-native API Gateway/ALB, not Nacos SDK |
| Polyglot services with diverse K8s SDKs | Service DNS/proxy or mesh rather than forcing Nacos everywhere |
| Apps needing client-side version/weight/metadata routing | Nacos + Spring LB with explicit policies |
| Service mesh sidecar already performs LB | Avoid two uncoordinated LB algorithms |

### 21.2. IP Registration in ACK

Nacos typically registers `Pod IP:port`; verify:
- Consumer ECS/ACK has network routes to this IP (some CNI/VPC overlays are not externally routable).
- Never register `127.0.0.1` or a wrong NodeIP from inside a container.
- If Pods have dual-stack IPv4/IPv6, verify IP selection logic. SCA 2025 Nacos docs provide `spring.cloud.nacos.discovery.ip-type` for IPv4-only/IPv6-only.
- If using a Kubernetes Service VIP as the Nacos instance address, client LB loses per-Pod selection; question whether two LB layers are truly wanted.
- NetworkPolicy/SG permits the actual HTTP port, separate from the Nacos registration port.

### 21.3. Avoid Double Discovery and Double Health Checks

Example request:

```text
Spring LB picks Nacos instance B
  ↓
B is a Kubernetes Service ClusterIP
  ↓
kube-proxy/Service picks Pod C
```

In this setup, the weight of "Nacos instance B" does not translate to weight on Pod C; `servedBy` dashboards must inspect the actual Pod. To distribute directly by Nacos Pod metadata, register real Pod endpoints and ensure network routability.

### 21.4. Multi-AZ and Network Costs

Same-zone preference lowers latency and cross-AZ traffic, yet **does not isolate availability by itself**. Ensure:
- Anti-affinity/topology spread distributes replicas across actual AZs.
- Set Nacos `clusterName`/metadata to match real placement.
- Cross-zone fallback has an explicit policy and budget.
- Load-test while taking one zone offline.
- Account for cross-zone network traffic, extra replicas, MSE/ACK/ALB/OSS/RDS traffic, and SLOs.

## 22. Designing Safe Metadata, Weights, and Gray Releases

### 22.1. Metadata Contract

An instance may register:

```json
{
  "serviceName": "course-service",
  "clusterName": "az-a",
  "healthy": true,
  "enabled": true,
  "weight": 3,
  "metadata": {
    "version": "v2",
    "releaseTrack": "canary",
    "protocol": "http",
    "zone": "cn-zone-a"
  }
}
```

**Sample record only**, not the complete Nacos API response. When editing weight or metadata via Console/Admin API, Nacos operational metadata may **take precedence** over SDK-registered metadata and persist per policy; never assume restarting a Pod automatically wipes prior manual overrides.

### 22.2. Version-Aware Routing Is Not Just Weights

If v2 changes response schemas incompatibly from v1, routing 10% of random requests to v2 will break callers. Instead:
- Pin trusted cohorts/headers per version compatibility.
- Split `serviceName` or route by contract if needed.
- Verify backward/forward schema compatibility.
- Define fallback behavior when zero v2 instances remain.
- Specify whether newer consumers are allowed to call older providers.
- Never trust client-supplied `X-Version: admin` headers as routing hints.

### 22.3. Weight Edited Yet Traffic Does Not Shift

Checklist:
1. Verify exact namespace/group/service/cluster in the Nacos console.
2. Verify updated weight appears in the consumer SDK discovery view.
3. Verify Nacos-aware LB `spring.cloud.loadbalancer.nacos.enabled=true` and check for custom LB overrides.
4. Check Spring LB cache TTL or confirm the supplier reads metadata properly.
5. Confirm all eligible instances have `enabled=true` and `healthy=true`.
6. Check whether zone preference/sticky/hint filters narrow candidates.
7. Count **served requests** per instance over seconds/minutes, not tiny samples.
8. Watch p95/errors/CPU: `weight=10` will not yield 10x throughput if downstream is bottlenecked.

Source: [Alibaba MSE — Instance weight changes not taking effect](https://www.alibabacloud.com/help/en/mse/support/what-do-i-do-if-the-modified-weight-of-an-application-instance-does-not-take-effect-on-an-mse-nacos-instance).

## 23. Observability: Watching Both the Registry View and Real Traffic

### 23.1. Core Metrics

| Metric (illustrative name) | Meaning | Alert |
|---|---|---|
| `nacos_connected_clients` | Connected SDK client count | Abnormal drop |
| `nacos_service_instance_count` | Total registered instances | Sudden zero |
| `nacos_service_healthy_count` | Registry-healthy instances | Low healthy ratio |
| `nacos_push_latency_ms` | Delay from change to SDK receipt | High P95 |
| `sdk_instance_count` | Consumer-local view size | Divergence from Nacos |
| `lb_instance_count` | Eligible instances in LB supplier | Stale cache |
| `lb_selected_total` | Requests selected per instance/AZ | Skew/weight mismatch |
| `lb_no_server_available_total` | No eligible endpoint found | Discovery outage |
| `downstream_http_p95` | Latency to provider | Tail latency rising |
| `downstream_5xx/reset_timeout` | Provider/network errors | Crash/stale/list errors |
| `retry_attempts_total` | Retry multiplier | Retry storm |
| `circuit_breaker_open` | Dependency health | Availability issues |
| `registry_reconnect_total` | Nacos SDK reconnect events | Connection instability |
| `http_pool_pending` | Connection pool saturation | Too many concurrent calls |
| `termination_stale_calls_total` | Calls hitting terminating instances | Drain/cache issue |
| `mse_registry_cost` | MSE running costs | Budget trends |

**These are suggested metric names**, not all built-in CloudMonitor counters. Some come from Spring Micrometer/OTel SDKs, custom app exports, or Nacos/MSE. Map them explicitly to your stack.

### 23.2. Spring LoadBalancer Micrometer

Spring Cloud LoadBalancer offers `spring.cloud.loadbalancer.stats.micrometer.enabled`; using it requires Micrometer dependencies and a metrics registry—verify version/auto-config. Avoid tagging with raw URLs holding user IDs (high cardinality, PII); use route templates/service IDs/zones.

```yaml
spring:
  cloud:
    loadbalancer:
      stats:
        micrometer:
          enabled: true
```

### 23.3. Measuring Instance-List Freshness

```text
RegistryChangeAt = time when Nacos observes new list
SdkObservedAt    = time when consumer SDK listener sees it
LbObservedAt     = first time LB supplier no longer returns old list
LastOldCallAt    = last request to removed instance

SDK propagation lag = SdkObservedAt - RegistryChangeAt
LB cache convergence = LbObservedAt - SdkObservedAt
Stale-call window = LastOldCallAt - RegistryChangeAt
```

Use synchronized clocks/log correlation; never mistake negative latencies caused by Pod clock skew for real speedups. Measure Nacos SDK push/cache/status transitions directly where instrumentable, not just HTTP 200 counts.

### 23.4. Safe Logging and Tracing

- Propagate trace IDs connecting the enrollment consumer to the chosen `course-service` instance.
- Log service ID, authorized instance ID/zone, duration/error reason, and retry attempt.
- Never log Nacos usernames/passwords/AccessKeys/SecretKeys/JWTs/RDS credentials.
- Avoid Prometheus labels for every request ID or raw Pod IP in multi-million-request systems.
- SLS/Managed Service for OpenTelemetry bills by usage/retention; block logging full payloads containing learner PII.

## 24. Service Discovery SLOs and Failure Budgets

Example for `course-service` (all **hypothetical lab assumptions**):

```text
Success rate of GET /v1/courses/{id}:          >= 99.9%
Downstream GET p95:                            < 200 ms
Registry view convergence p95 after register: < 5 s
LB view convergence p95 after removal:         < 15 s
Stale calls to removed Pod after 30s:          < 0.1%
Service no-instance error ratio:               < 0.01%
Circuit-breaker open duration:                 observable
Provider rolling update:                      no prolonged 5xx spike
```

**None of these numbers are Nacos/MSE SLAs.** Measure every layer, factoring in cache TTLs, client networking, traffic volumes, sample sizes, autoscaling, and backpressure. Workloads requiring strict zero-stale-call (0 ms) guarantees may not fit **eventual service discovery**; use proxies, drain contracts, or stronger orchestration instead of expecting Nacos push to provide atomicity.

## 25. Capacity and Cost of Client-Side Load Balancing

### 25.1. TCO Model

```text
Monthly total cost =
    MSE Nacos instance edition / capacity / backup / network
  + ACK worker nodes / ECS instances
  + cross-zone/cross-region network traffic
  + RDS/OSS downstream throughput cost
  + retries and duplicate requests
  + logging, metrics, tracing, SLS retention
  + ops/incident/debugging of stale registry views
  + extra capacity for rolling updates and failover
```

### 25.2. Cache TTL Indirectly Affects Cost

Too low a cache TTL increases client CPU/filter/supplier churn; too long a TTL increases stale calls, timeouts, and retries. If the Nacos SDK local cache suffices, disabling LB cache can speed up convergence, provided you benchmark resource consumption. **Never optimize solely for Nacos server requests/s**, because user-facing 5xx/p99 and drain failures carry major business costs.

### 25.3. Hypothetical Sizing Example

Suppose 20 consumer Pods each send 100 requests/s to `course-service` (2,000 rps total), distributed evenly across 5 provider Pods:

```text
Average per provider = 2,000 / 5 = 400 rps.

If 2 providers in one AZ are lost:
Remaining providers = 3
Average per remaining provider = 2,000 / 3 ≈ 667 rps.

If each provider is capped near 500 rps:
Failover causes overload, even though LoadBalancer picked the right eligible list.
```

**Illustrative figures, not a benchmark.** Surviving an AZ failure requires overprovisioning/elastic scaling, circuit breaking/backpressure, and possibly load shedding. An accurate instance list alone does not guarantee capacity.

### 25.4. Decision Table: MSE vs. K8s-Only vs. ALB

| Option | Pros | Cons |
|---|---|---|
| Native Kubernetes Service | Simple for ACK-only, managed DNS/EndpointSlice | Lacks Spring Nacos metadata/weighted routing |
| MSE Nacos + Spring client LB | Dynamic discovery across ECS/ACK, weight/metadata/SDK | Client cache/SDK ops, MSE billing and network setup |
| ALB/Cloud-native Gateway | Centralized L7 proxy, access policies/metrics | Proxy hop, target management/cost |
| Service mesh | Centralized policies/routing/observability | Sidecar/control-plane complexity; avoid double LB |
| Self-hosted Nacos | Full version/config control, easy local labs | SRE patching/quorum/HA/security/TCO |

Choose by runtime diversity, routing needs, SLAs, operational maturity, and TCO. An ACK-only project with a handful of services can stick to Kubernetes Service instead of adding MSE Nacos if Spring-specific discovery isn't required.

## 26. Lab A — Service Discovery and Round-Robin with Three Providers

**Objective:** confirm a logical hostname resolves via Nacos and one consumer invokes multiple provider instances without knowing each instance's IP/port.

### 26.1. Prerequisites

- Approved Nacos 3.x lab or managed MSE Nacos instance; proper Region/VPC/permissions, budget, and cleanup plan.
- Java 21, Maven, and provider/consumer demo code from Sections 13–15 placed in a **separate lab project** (do not generate extra files inside this lesson module).
- Three provider processes sharing `spring.application.name=course-service` on distinct ports; one consumer `enrollment-service`.
- On Windows PowerShell, run each startup command **in its own terminal**; on Linux/macOS, use standard shell env syntax.
- Valid namespace/group/credentials; never expose Nacos console/SDK to the Internet.
- VPC/SG allows consumer access to Nacos HTTP+gRPC and provider HTTP endpoints.

### 26.2. Procedure

1. Launch/log into the Nacos 3.x lab; note the namespace ID, group `LMS_GROUP`, and client endpoints.
2. Prepare dependencies per Section 4 `pom.xml`: Nacos Discovery + Spring Cloud LoadBalancer + Web/Actuator.
3. Start provider A: `SERVER_PORT=18081`, `INSTANCE_ID=course-A`.
4. Start provider B: `SERVER_PORT=18082`, `INSTANCE_ID=course-B`.
5. Start provider C: `SERVER_PORT=18083`, `INSTANCE_ID=course-C`.
6. Confirm in the Nacos UI that all three instances show `enabled=true`, `healthy=true`, and the expected group/cluster and IP/port.
7. Start consumer `SERVER_PORT=18090` named `enrollment-service`.
8. Call `GET http://localhost:18090/lab/course/42` repeatedly and record the `servedBy` field.
9. If using the Nacos-aware weighted selector with all three weights equal to 1, traffic should be **roughly even** over enough samples; do not demand the first 3 calls hit A/B/C strictly in order, since each process maintains its own state/caches.
10. Record instance IDs, request counts, errors, p95, Nacos SDK connection state, and LB cache config as a baseline.

**PowerShell example** (run in separate terminals once both lab apps exist):

```powershell
# Terminal A: provider
$env:NACOS_SERVER_ADDR = "127.0.0.1:8848"
$env:NACOS_GROUP = "LMS_GROUP"
$env:INSTANCE_ID = "course-A"
$env:SERVER_PORT = "18081"
mvn spring-boot:run

# Terminal B: set INSTANCE_ID=course-B, SERVER_PORT=18082 and run.
# Terminal C: set INSTANCE_ID=course-C, SERVER_PORT=18083 and run.
# Terminal D: consumer, set SERVER_PORT=18090 and run in consumer project.
```

```powershell
# Call only the verified lab consumer.
1..30 | ForEach-Object {
  curl.exe -s http://127.0.0.1:18090/lab/course/42
}
```

Note: when using an MSE private endpoint, a personal laptop cannot **reach the VPC directly**. Use an ECS/ACK lab with proper networking rather than opening public Nacos for convenience.

### 26.3. Expected Results

- Providers appear in Nacos with the exact service identity.
- Consumer does not hardcode ports 18081/18082/18083 in URLs.
- Responses contain `servedBy` from `{course-A, course-B, course-C}`, distributed across multiple instances.
- After removing one provider from the lab, once converged, responses stop returning the removed instance.
- If the Spring Cloud LoadBalancer dependency is omitted, logical URLs fail with DNS/no-loadbalancer errors; restore the dependency and re-test.

## 27. Lab B — Scale-Out, Scale-In, and Instance List Update Timing

**Objective:** prove that registry list, SDK local view, and LB candidate selection update **asynchronously**, and measure the stale-traffic window.

### 27.1. Setup

Start with A/B running and C stopped. Maintain 10–20 requests/s **against localhost/lab only** to record `servedBy`, timestamps, and HTTP statuses. Never stress shared MSE instances or production APIs.

### 27.2. Scale-Out

1. Record `t0` and instance count before starting C: expect 2.
2. Start C and wait for Nacos registration and healthy status.
3. Record `t1` when **Nacos UI** displays instance C.
4. Record `t2` when SDK subscription/listener sees C (if instrumented).
5. Record `t3` when LB first selects C in sample requests.
6. Compute `t2-t1` and `t3-t1` on synchronized clocks; if SDK is uninstrumented, mark "not measured"—never invent latencies.
7. Check C's VPC/port connectivity if Nacos shows C yet HTTP calls to C time out.
8. Check `weight`, `enabled`, and zones/hints if C receives zero traffic.
9. Document results and repeat a few trials in the lab.

### 27.3. Scale-In

1. Set C to `enabled=false` in the Nacos console (if permitted by role/edition), or stop C gracefully.
2. Record `t4` when the registry removes C from the eligible view.
3. Track requests still routed to C after `t4`.
4. Record `t5` when stale calls to C stop (given adequate sample rate); note the LB cache TTL.
5. Re-run with `spring.cloud.loadbalancer.cache.enabled=false` or TTL 5–10s (changing one variable at a time).
6. Compare stale-call windows, HTTP p95, and CPU/discovery call overhead; never assume shorter TTLs are always better.
7. If a Pod crashes without deregistering cleanly, measure Nacos ephemeral cleanup delay and service view updates separately.
8. Restore baseline A/B/C and verify no leftover operational overrides remain.

**Distinction:** Nacos UI still displays an instance with `enabled=false` even though it is excluded from eligible runtime views; UI instance count does not equal **LB-selectable endpoints**.

## 28. Lab C — Weight, Cluster, and Instance Selection Strategies

**Objective:** verify weight edits take effect when the client uses Nacos-aware weighted routing, while avoiding confusing weights with CPU/availability.

### 28.1. A/B Weight 3:1

1. Two `course-service` instances A/B in the same cluster, both healthy/enabled, weights A=3, B=1.
2. Enable `spring.cloud.loadbalancer.nacos.enabled=true` on the consumer; temporarily disable sticky/special zone filters.
3. Send a large enough batch of synthetic GET requests (e.g., 2,000+ requests within lab/owner limits).
4. Compute ratios from `servedBy`; confirm a **75/25 trend**, not necessarily exact 75.00%.
5. Disable the Nacos-aware rule/revert to default round-robin and repeat; distribution may return near 50/50 despite Nacos weights.
6. Restore A=B=1 weights and confirm zero leftover overrides after the lab.

### 28.2. Weight 0

1. Set B `weight=0` in the lab; confirm callers skip B when the selector excludes zero weights.
2. Inspect the Nacos SDK list to see if B remains listed with `weight=0`.
3. Monitor LB selected counts and errors, not just UI state.
4. If B still gets traffic, inspect custom LoadBalancer strategies, Caffeine cache TTL, other consumers/clients, direct URLs, and Kubernetes Service layers.
5. Use console/Admin APIs only on lab services; never tweak production weights outside change windows.

### 28.3. Cluster Locality

1. Register A1/A2 with `clusterName=az-a` and B1/B2 with `clusterName=az-b`.
2. Set consumer cluster `az-a` with Nacos-aware LB and measure local-cluster selection ratio.
3. Stop A1/A2 via lab controls and verify whether B1/B2 take traffic per fallback policy.
4. If a strict zone-only filter leaves an empty list, return an intentional 503; never assume every algorithm fails over automatically.
5. Verify actual AZ networking; wrong/manually entered `clusterName` values can route traffic cross-AZ unintentionally.

**Canary release v2:** if v2 breaks backward compatibility, random weights are insufficient; design version/gray routing by contract and trusted cohorts.

## 29. Lab D — Nacos Outage, Blocked gRPC, and Stale-Cache Behavior

**Objective:** understand how SDK local caches and Spring LB caches behave when registry connectivity drops **while providers stay healthy**, and when stale endpoints arise.

### 29.1. Safety Conditions

Execute only on an **isolated lab Nacos** or an owner-approved chaos test instance; never stop a shared production MSE registry. Without permissions, write the test plan/simulation without altering cloud resources.

### 29.2. Steps

1. With the registry up, consumer and three providers run and subscribe to the service.
2. Confirm GETs succeed and the SDK list holds all three instances.
3. Simulate registry connection loss **on the lab client** (network policy/isolated proxy) while keeping providers running.
4. Observe how long the client keeps calling A/B/C, the source of the cached view, and error rates.
5. Restart one provider while the registry is unreachable; measure whether the client keeps picking the **stale IP**.
6. Verify bounded timeouts/circuit breakers prevent infinite retries.
7. Restore registry connectivity and measure resubscribe/re-registration and list convergence.
8. Test blocking client gRPC 9848 while HTTP 8848 stays open in the network lab; record SDK behavior (not just `curl`).
9. Compare `failure-tolerance-enabled` on vs. off **only if the property exists in your patch version** and policy permits.
10. Verify logs contain zero Nacos credentials and app liveness is decoupled from registry DOWN.
11. Restore connectivity, clean up network rules, and confirm all clients see the exact list again.
12. Archive timeline/causes/evidence for the lab report.

### 29.3. Lessons

- **Nacos SDK local view** enables graceful degraded operation during registry hiccups.
- **Spring LB cache** can extend the stale window even after the SDK reconnects.
- **Heartbeat/connection cleanup** in Nacos has eventual delay, not strong consensus for business transactions.
- Registry availability is insufficient: consumers still need network routes to provider IPs.
- Registry outages should never trigger mass Pod restarts via K8s liveness probes.

## 30. Lab E — ACK Rolling Deployment and Graceful Draining

**Objective:** go beyond "3 Pods Ready" by counting requests hitting a terminating Pod.

### 30.1. Preparation

- Dedicated **lab ACK namespace**, Section 17 Deployment manifest updated with real image/ConfigMap/credentials, and MSE Nacos sandbox.
- Service Pods log `instanceId`, request ID, `startedAt`, and response status.
- Consumer workload sends continuous benign GET requests at an approved low rate.
- `terminationGracePeriodSeconds` and Spring graceful shutdown configured.
- Monitoring separates liveness, readiness, and Nacos connectivity.

### 30.2. Exercise

1. Deploy 3 replicas of `course-service` v1; verify Nacos registration and readiness UP.
2. Record baseline Nacos list, consumer LB view, latency, and retries.
3. Deploy v2 using rolling strategy `maxUnavailable:0` and `maxSurge:1` (lab).
4. Record timestamps when v2 Pods turn Ready, register in Nacos, and receive traffic.
5. Record timestamps when v1 Pods receive SIGTERM, flip readiness false, and deregister.
6. Count every request hitting a terminating v1 Pod or receiving connection resets.
7. If stale calls appear, inspect SDK push, LB TTL, HTTP pool keepalive, and drain grace periods.
8. Repeat with `spring.cloud.loadbalancer.cache.enabled=false` in the lab (changing one variable).
9. Test a v2 failing readiness and confirm rollout preserves healthy v1 instances.
10. Restore v1 or proceed once p95/5xx and business correctness pass; clean up lab workloads/namespaces per owner.

### 30.3. Passing Criteria

- Zero requests leak data or cause duplicate side effects from retries.
- List propagation timings are documented with clear timestamps.
- HTTP 5xx/timeouts are explained and bounded within approved policy.
- Probes never trigger Pod restart cascades during registry jitter.
- Rollback path and v1/v2 overlap headroom exist.

## 31. Lab F — Spring Client Timeout/Retry and Zero-Instance Handling

**Objective:** handle caller failures cleanly without uncontrolled retry amplification.

1. Start A/B healthy with consumer retries **disabled**.
2. Abruptly kill A (lab only) and inspect requests still routed to A from cache.
3. Enable retries **for idempotent GETs only**, capped at one retry on the next instance; compare error rate vs. total downstream attempts.
4. If the Spring HTTP client retries in another layer, disable one layer to avoid multiplying attempts.
5. Create a demo `POST /lab/idempotent-operation` with a request ID/simulated durable dedupe that intentionally times out after commit.
6. Confirm retrying the POST creates zero duplicate business side effects; without dedupe, **never enable retries**.
7. Stop/deregister both A and B → zero eligible instances, returning a controlled `503` or mapped client exception.
8. Never fall back to a deleted Pod IP hardcoded in a config file.
9. Restart A and measure discovery/health/first-successful-call latency.
10. Verify metrics/alerts and reset client-side retry config to lab baseline.

## 32. Troubleshooting: Pinpointing the Failing Layer

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| `No instances available` yet Nacos UI shows service | Wrong namespace/group/serviceName | Compare exact service identity |
| Provider never registers | `register-enabled=false`, wrong endpoint, auth | Startup registration logs, connectivity |
| Provider registers wrong port | `server.port`/`discovery.port` override | Nacos instance `ip/port` vs. app bind |
| Provider registers `127.0.0.1` | Wrong container NIC/IP detection | CNI PodIP vs. NodeIP, `discovery.ip` |
| Provider visible yet consumer HTTP times out | Unroutable Pod IP/SG/NetworkPolicy | Test `consumer→provider address:port` |
| Consumer can `curl 8848`, Nacos SDK never updates | gRPC 9848 blocked/misproxied | Test gRPC connection and Nacos client logs |
| Nacos push arrives yet LB picks old Pod | Stale LB cache TTL | Compare SDK view vs. LB supplier |
| Nacos registry returns new list yet consumer misses it | Missing SDK reconnect/subscription | Trace subscribe/requery/redo |
| `watch.enabled=false` misread as Nacos push off | Confusing Spring watch with Nacos SDK subscription | Test actual SDK listener/List |
| `healthy=true` yet requests return 5xx | Readiness/DB outage/protection threshold | App business health, K8s probes |
| `enabled=false` yet traffic still hits instance | LB cache/keep-alive/in-flight work | `LastOldCallAt`, cache TTL, drain |
| Weight 9:1 yet traffic stays 50:50 | Nacos-aware weighted rule not enabled | `nacos.enabled`, custom LB |
| `weight=0` yet still gets requests | Stale LB cache/other routes/ALB layer | Per-client instance selection traces |
| Nacos `cluster=az-a` yet calls hit `az-b` | Wrong label, fallback, or mixed zones | Cluster metadata and AZ placement |
| Nacos `protectThreshold` active | Protected view includes unhealthy instances | Health ratio and configured policy |
| All LB consumers hit only instance A | Hot key/sticky/list order/custom strategy | Selected instance distribution |
| Feign throws `UnknownHost course-service` | Missing Spring Cloud LoadBalancer or static URL | Dependencies and client type |
| `new RestTemplate()` skips discovery | Not a `@LoadBalanced` bean | Inject registered bean/qualifier |
| Spring Boot 4 + SCA 2025.0 | Mismatched version train | BOM version matrix |
| SCA 2025.1 ignores `bootstrap.yml` | Bootstrap removed | Use `application.yml`/`config.import` |
| SCA 2025.0 public namespace, Nacos 2.x | Compatibility requirement | Nacos Server 3.x |
| Nacos HealthIndicator DOWN restarts Pods | Composite health wired to liveness | Split probes and dependency metrics |
| Too many health probes | Extra LB `HealthCheckSupplier`/short interval | Disable duplicate health checks |
| Disabling LB caching spikes CPU | Supplier/filter overhead | Profile query count, memory, CPU |
| Zero 5xx yet p95 rises | Cross-AZ hops/slow Pod/retries | Per-instance p95 and network paths |
| Duplicate POST enrollment created | Retry after commit without dedupe | Idempotency DB ledger |
| Registry outage breaks all calls | Missing local view/failover policy | Startup cache and SDK state |
| Scale-to-zero yet client hits stale IP | Last-known-view/protection/caches | Explicit empty-list and cache policy |
| ACK rollout causes connection resets | No drain/unconverged cache | SIGTERM readiness, TTL, grace |
| MSE Nacos console shows wrong metadata after restart | Operational metadata override | Admin/SDK metadata precedence |
| Nacos auth `AccessDenied` | RAM vs. Nacos registry credentials | Correct identities/ACLs |
| Cross-account VPC fails to connect | Missing CEN/peering/SG routes | Network design before SDK config |
| Missing metrics or PII in logs | Actuator/SLS config | Monitoring auth + redaction |

### 32.1. 12-Step Investigation Runbook

1. Record request ID, caller, downstream service ID, error/p95, and timestamp.
2. Confirm runtime SCA/Spring Cloud/Boot/Nacos client/server/SDK versions.
3. Verify Nacos namespace ID/group/serviceName/clusterName match on both sides.
4. Compare Nacos UI **eligible instance view** with consumer's `DiscoveryClient.getInstances()`.
5. Compare SDK view with Spring LB supplier output (cached or uncached).
6. Check `enabled/healthy/weight/metadata`, protection threshold, and operational overrides.
7. Verify client→Nacos HTTP/gRPC and client→provider IP/port reachability.
8. Inspect active selection algorithm: round-robin, weighted, zone filter, hints, sticky.
9. Check cache TTL/double caching and subscription push/reconnect/last-known settings.
10. Check Pod readiness/liveness/SIGTERM/graceful termination timeline.
11. Check retries/timeouts/circuit breakers and business side effects.
12. Test fixes in lab/canary changing one variable at a time, recording before/after metrics and rollback.

**Never hotfix by hardcoding a dead IP, disabling auth, or restarting all Pods** before knowing whether the fault sits in the registry, SDK, LB cache, network, or backend.

## 33. 56-Case Test Matrix

| Test | Scenario | Expected Result |
|---|---|---|
| T1 | One provider and one consumer | Consumer calls via logical service ID |
| T2 | Two providers with same service name | Consumer distributes across multiple instances |
| T3 | Plain `new RestTemplate()` without `@LoadBalanced` | Does not resolve Nacos service name |
| T4 | `@LoadBalanced RestTemplate` | Instance chosen via LB |
| T5 | Properly annotated `RestClient.Builder` | Calls service ID via LB |
| T6 | Properly annotated `WebClient.Builder` | Reactive client selects instance |
| T7 | OpenFeign missing LB starter | Do not assume discovery/LB works automatically |
| T8 | Feign with static `url` | May bypass discovery |
| T9 | Wrong `spring.application.name` | Consumer fails to find right service |
| T10 | Wrong Nacos namespace ID | Missing eligible instances |
| T11 | Wrong `groupName` | Different/empty service list |
| T12 | Wrong cluster label | Broken locality routing/fallback |
| T13 | Nacos `enabled=false` | Instance excluded after convergence |
| T14 | Nacos `healthy=false` | Excluded from eligible view unless protection triggers |
| T15 | Nacos `protectThreshold` active | May return broader unhealthy view |
| T16 | Weight A=3 B=1, default round-robin | Nearly equal traffic, not 75/25 automatically |
| T17 | Weight A=3 B=1, Nacos-aware weighted | Converges toward 75/25 with enough samples |
| T18 | Weight B=0 | B excluded once selector honors weight and cache converges |
| T19 | Weight edited via MSE console | Metadata pushed; LB split depends on strategy |
| T20 | Operational metadata override exists | Runtime registration metadata may be overridden |
| T21 | Scale from 2 to 3 providers | Nacos, SDK, and LB views update sequentially |
| T22 | Scale from 3 to 2 providers | Removed instance stops receiving calls after bounded convergence |
| T23 | Provider crashes without clean deregistration | Eventual cleanup with a stale window |
| T24 | Nacos gRPC port 9848 blocked | SDK push/reconnect fails despite HTTP 8848 reachable |
| T25 | Nacos HTTP API port blocked | Auth/selected OpenAPI requests fail |
| T26 | Consumer → PodIP blocked | Registry list accurate yet business HTTP times out |
| T27 | Nacos SDK reconnect | Re-registers/resubscribes per SDK redo behavior |
| T28 | Lost Nacos push | Re-query/resync/failure-tolerance must be tested |
| T29 | LB cache TTL 35s | Stale endpoints persist until cache convergence |
| T30 | LB cache TTL 5–10s | Compare freshness vs. overhead before/after |
| T31 | LB cache disabled, Nacos local cache on | Updates faster without querying registry every call |
| T32 | Cache placed after request-specific filter | Design failure: wrong cross-request candidates |
| T33 | HealthCheck supplier + cache wrappers misordered | Duplicate health checks/cache confusion |
| T34 | Nacos `watch.enabled=false` | Does not imply native SDK push is disabled |
| T35 | Discovery HealthIndicator off by default in SCA 2025 | Liveness does not flip DOWN on Nacos jitter |
| T36 | Nacos health indicator on + composite liveness | Can trigger restart cascade; design failure |
| T37 | K8s readiness false while Nacos still enabled | Discovery layer requires separate draining |
| T38 | SIGTERM + graceful shutdown | In-flight requests bounded, fewer resets |
| T39 | PodIP changes after rollout | Registry/SDK/LB converge to new IP |
| T40 | Scale-to-zero | Controlled no-server response, not stale forever |
| T41 | Nacos down while providers healthy | Local cache can keep serving |
| T42 | Nacos down then provider crashes | Timeouts/circuit trips, no infinite retries |
| T43 | New consumer starts while registry down | Startup/fail-fast policy applies |
| T44 | Two regions/AZ groups | Local preference + cross-zone fallback |
| T45 | Bad cluster metadata | Must reconcile against real placement |
| T46 | Untrusted client-supplied request hint | Never use hints to escalate privileges |
| T47 | Sticky session to deleted Pod | Picks replacement/fails cleanly without holding dead IP |
| T48 | Idempotent GET retried on next instance | Bounded retries with observability |
| T49 | POST commits then times out/retries | Business request ID deduplication |
| T50 | Gateway/Feign/LB all retrying | Prevent retry multiplication |
| T51 | High-QPS traffic hitting hot instance | Per-instance p95/skew/CPU alerts |
| T52 | Multi-AZ provider failure | Remaining instances have headroom/circuit protection |
| T53 | MSE registry credentials leaked in logs | Security failure; rotate and redact |
| T54 | Wrong Nacos group despite valid auth | Discovery still sees zero instances |
| T55 | ACK-only app uses K8s Service instead of Nacos | Suitable simplification eliminating duplicate layers |
| T56 | Eventual discovery needing zero-stale guarantee | Cannot satisfy by default; use alternate drain/proxy design |

**Cases involving crashing Nacos, disabling instances, network chaos, scale-to-zero, or heavy load must run only in authorized lab environments with rollbacks.** Never tamper with production registries/ACK solely for demonstrations.

## 34. Case Study: Multi-AZ Online Learning System on Alibaba Cloud

**Hypothetical context:** `enrollment-service` runs 12 Pods on ACK; `course-service` runs 9 Pods across 3 AZs; `progress-service` runs 6 Pods. Managed MSE Nacos serves as the shared registry for ACK and some ECS hosts. Normal traffic is 1,500 course queries/s, peaking at 7,000/s with a <200 ms p95 requirement. An entire AZ can drop abruptly; rolling deploys happen daily; v2 rolls out to 5% of users.

### 34.1. Architectural Option

```mermaid
flowchart TB
    WEB["Web/Mobile"] --> INGRESS["ALB / Cloud-native API Gateway"]
    INGRESS --> EN["Enrollment services on ACK"]
    EN --> LB["Spring Cloud LoadBalancer"]
    LB --> NC["MSE Nacos SDK client view"]
    NC --> N[("MSE Nacos managed\nregistration + push")]
    LB --> A["course-service AZ-A"]
    LB --> B["course-service AZ-B"]
    LB --> C["course-service AZ-C"]
    A --> RDS[("RDS/OSS dependencies")]
    B --> RDS
    C --> RDS
    EN --> OBS["SLS/CloudMonitor/OTel"]
```

### 34.2. Three Options

| Option | Strengths | What Must Be Tested |
|---|---|---|
| Nacos + Spring LB round-robin | Simple, few custom strategies | AZ locality, hot instances, stale caches |
| Nacos + zone preference/weights | Optimizes locality and canarying | Metadata accuracy, weight strategy, fallback |
| ACK Kubernetes Service + mesh/ALB | Centralized routing, no per-app SDK | Extra proxy hop, ECS integration, TCO |

**No single option wins unconditionally.** For ACK-only, K8s Service may suffice; for ECS+ACK needing Nacos metadata/weighted routing, client LB adds value. If a service mesh already selects endpoints, prevent client LB from "pre-selecting" a virtual endpoint and breaking weight/zone policies.

### 34.3. Submission Requirements

1. Diagram the request path distinguishing ALB ingress from Spring client-side LB.
2. Select a compatible SCA/Boot/Cloud version train.
3. Define Nacos namespace/group/service/cluster and instance metadata contracts.
4. Design registration/readiness/draining across ACK rolling updates.
5. Choose TTL/caching policies and define instance-list convergence SLOs.
6. Describe subscription push/reconnect behavior during registry outages.
7. Test weight 3:1 and compare expected distribution vs. measured metrics.
8. Design three-AZ locality/failover and verify capacity when one AZ drops.
9. Define separate idempotency/retry policies for GET and POST.
10. Design VPC network port paths to MSE Nacos + Pod IPs.
11. Compare costs across MSE Nacos, ACK Service/ALB, mesh, and cross-AZ traffic.
12. Build a test suite covering T1–T56 across at least three failure modes.
13. Define dashboards/alerts: registry list, SDK list, LB selection, HTTP p95, 5xx, retries.
14. Plan rollback when v2 introduces incompatibilities.
15. Explain why registry health indicators must not drive Pod liveness.

### 34.4. Architecture Decision Record Template

```text
Decision ID / Review date:
Spring Boot/Cloud/SCA versions:
Nacos server/MSE edition/Region:
Registry identity (namespace/group/service):
Instance metadata/weight/cluster contract:
Discovery model (Nacos SDK / K8s Service / mesh):
LoadBalancer selection algorithm per downstream:
Spring LB cache enabled/TTL:
Nacos SDK watch/failover/reconnect behavior:
Staleness tolerance and evidence:
Readiness/liveness/graceful SIGTERM:
Rolling deploy drain budget:
Retry/idempotency/deadline:
Same-AZ preference and failover:
Observability: Nacos, SDK, LB, HTTP client:
Security: VPC, ports, IAM and app auth:
Capacity for one AZ outage:
TCO: MSE/ACK/ECS/RDS/OSS/logging:
POC metrics and negative tests:
Runbook/rollback/owner/next review:
```

## 35. Self-Check Questions

1. **What is client-side LB?** Consumer picks a provider instance itself from a discovered list.
2. **What is server-side LB?** A proxy/ALB/Ingress selects the target.
3. **Does Nacos proxy HTTP requests between microservices?** No.
4. **What does Spring Cloud Alibaba Discovery do?** Integrates Nacos with Spring `DiscoveryClient`/`ServiceRegistry`.
5. **What does Spring LB use to fetch candidates?** `ServiceInstanceListSupplier`.
6. **What does Spring LB pick by default?** `RoundRobinLoadBalancer`.
7. **Are Nacos namespaces and groups the same as Pod namespaces?** Not necessarily; map and configure explicitly.
8. **Is `clusterName` in Nacos automatically an Alibaba AZ?** No, it is a logical label.
9. **Are ephemeral instances suited for dynamic Pods?** Usually yes.
10. **Do ephemeral instances linger forever after a gRPC client disconnects?** No, they are cleaned up/re-registered per lifecycle.
11. **Does `healthy=true` guarantee HTTP business requests return 200?** No.
12. **Does `enabled=false` flip readiness to false?** Not automatically.
13. **Do `weight=3` and `weight=1` guarantee 75/25 across 4 requests?** No; it depends on statistical probability and the algorithm.
14. **Does changing weight in Nacos automatically shift traffic across all clients?** No.
15. **How do you configure Nacos-aware weighted LB?** `spring.cloud.loadbalancer.nacos.enabled=true` per the MSE guide.
16. **Can Nacos SDK pushes be missed during disconnects?** Yes, requiring resubscription/resync.
17. **Is a one-time OpenAPI query equivalent to a long-lived subscription?** No.
18. **What is the default LB cache TTL in Spring docs?** 35 seconds per referenced docs.
19. **Once Nacos SDK updates, does LB cache switch instantly?** No.
20. **Does disabling LB cache query the Nacos server on every call?** No, the SDK keeps a local view.
21. **Does disabling Nacos Watch mean the SDK stops receiving pushes?** You cannot conclude that.
22. **Does the protection threshold guarantee all returned instances are healthy?** No.
23. **Does SCA 2025.1 support `bootstrap.yml` for Nacos?** No.
24. **Which Boot version pairs with SCA 2025.0.x?** 3.5.x.
25. **Which Boot version pairs with SCA 2025.1.x?** 4.0.x.
26. **When Nacos 3.x main port is 8848, what is the client gRPC port?** 9848 by default.
27. **Does `curl 8848` succeeding guarantee gRPC subscriptions work?** No.
28. **Does managed MSE registry replace client timeouts/retries?** No.
29. **Does ACK readiness automatically deregister Nacos instantaneously?** Not by default.
30. **Why avoid wiring Nacos connectivity into liveness?** Registry jitter triggers Pod restart cascades.
31. **Does graceful shutdown guarantee zero stale calls?** No, cache/connection windows still exist.
32. **Is a POST that committed before timing out safe to retry?** Only when protected by idempotency.
33. **Does Spring OpenFeign always bundle the LoadBalancer dependency?** No, it is normally optional.
34. **Nacos shows PodIP yet consumers cannot route to it—where is the fault?** VPC/CNI/SG/network policies.
35. **Does setting `version=v2` metadata automatically route v2 consumers to v2?** No, filters/strategies are needed.
36. **What should happen when eligible instances = 0?** Controlled 503/fallback; never call dead IPs endlessly.
37. **Can one client's local cache produce different distribution from another client's?** Yes, eventual consistency.
38. **If a service mesh already load-balances, is Nacos client LB needed?** Depends on design; avoid uncontrolled double selection.
39. **What should service discovery SLOs measure?** Registry change → SDK → LB → last stale call.
40. **Can you assert Nacos push is always under 1 ms from an example?** No, it must be measured.

## 36. Official Documentation and Reference Sources (2026-11-29)

The following sources were used to verify **version alignment, registration lifecycles, local service views, LoadBalancer caching/selection, Alibaba MSE, and network requirements**. When deploying, match docs to your exact **Spring Cloud train / SCA patch / Nacos client+server / MSE Edition / Region**.

1. [Spring Cloud Alibaba 2025.x Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/): Boot 3.5/Cloud 2025.0 vs. Boot 4/Cloud 2025.1.
2. [SCA 2025.x Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/): Nacos Discovery starter, client-side LB dependency, configuration.
3. [SCA 2025.x Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/): registration, cluster, weight, namespace, watch, health indicator.
4. [SCA GitHub Releases](https://github.com/alibaba/spring-cloud-alibaba/releases): release train/compatibility changes, Nacos SDK updates.
5. [Nacos Service Discovery Overview](https://nacos.io/en/docs/latest/manual/user/naming/overview/): naming model and ephemeral vs. persistent service types.
6. [Nacos Instance Lifecycle](https://www.nacos.io/en/docs/next/manual/user/naming/instance-lifecycle/): registration, deregistration, heartbeat/gRPC cleanup.
7. [Nacos Health, Weight, Metadata](https://nacos.io/en/docs/latest/manual/user/naming/health-and-metadata/): enabled/healthy/weight/protection threshold, operational override.
8. [Nacos Subscription, Push, and Operations](https://nacos.io/en/docs/latest/manual/user/naming/subscription-and-ops/): query vs. subscribe, push/best-effort/retry.
9. [Nacos SDK Runtime Guide](https://www.nacos.io/en/docs/next/manual/user/sdk/runtime-guide/): local `ServiceInfo` view, reconnect/resubscribe, failover.
10. [Nacos Deployment Overview](https://nacos.io/en/docs/latest/manual/admin/deployment/deployment-overview/): default ports 8848/9848/9849, gRPC TCP forwarding.
11. [Nacos Deployment Best Practices](https://nacos.io/en/docs/v3.2/manual/admin/deployment/deployment-best-practices/): private network and safe registry administration.
12. [Spring Cloud Commons LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html): supplier chain, caching TTL, round-robin/random/weighted, health checks, metrics.
13. [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): `FeignBlockingLoadBalancerClient`, optional LB dependency, retry behavior.
14. [Spring Cloud OpenFeign Config Properties](https://docs.spring.io/spring-cloud-openfeign/reference/configprops.html): retry properties, hints, Micrometer.
15. [MSE Nacos registry managed](https://www.alibabacloud.com/help/en/mse/user-guide/create-an-instance): Nacos vs. ZooKeeper, editions, region setup.
16. [MSE connect Spring Cloud applications to Nacos (06/2026)](https://www.alibabacloud.com/help/en/mse/use-cases/create-a-service-registry-on-mse-for-spring-cloud-applications): network and sample service registration.
17. [MSE Instance Weight Not Taking Effect (03/2026)](https://www.alibabacloud.com/help/en/mse/support/what-do-i-do-if-the-modified-weight-of-an-application-instance-does-not-take-effect-on-an-mse-nacos-instance): Nacos-aware weighted selector property.
18. [MSE Manage Nacos Service Instances](https://www.alibabacloud.com/help/en/mse/user-guide/manage-a-service): instance weights, online/offline, UI management.
19. [Kubernetes Probes — Liveness, Readiness and Startup](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): readiness/liveness semantics.
20. [Kubernetes Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod termination/graceful shutdown.
21. [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): embedded web server shutdown and phase timeout.
22. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): MSE/ACK/ECS/SLS/traffic costs by Region and SKU.

**Conclusion:** Client-side load balancing only works reliably when **service registration is accurate**, **Nacos pushes/SDK resync**, **`ServiceInstanceListSupplier`/LB cache**, and the **instance selection algorithm** align with requirements. Spring Cloud Alibaba + MSE Nacos provide dynamic discovery for microservices on ECS/ACK, yet **Nacos weights do not steer traffic on their own**, **healthy does not mean readiness**, **SDK pushes do not cancel in-flight HTTP requests**, and **stale caches can still cause errors during rolling deploys**. Production designs must combine **graceful draining, bounded retries/idempotency, private networking, layered telemetry, and capacity/TCO planning**—not merely adding `@LoadBalanced`.
