# Microservices Engine and Choosing Managed Microservices on Alibaba Cloud

> **Chapter:** Microservices with Spring Cloud Alibaba  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Learn how to build and operate Java/Spring Boot applications on Alibaba Cloud: accounts, RAM, VPC, ECS/ACK/SAE, RDS, Redis/Tair, OSS, messaging, and observability. This lesson focuses on **Alibaba Cloud Microservices Engine (MSE)**, its **service registration/discovery, centralized configuration, traffic governance, and API gateway** capabilities, and how to **choose managed microservices services** based on architecture, team maturity, availability, security, and cost.

## 1. Scenario: Microservices Are Running, Yet Still Hard to Manage

A development team operates four Spring Boot applications:

- `order-service`: receives orders and writes data to ApsaraDB RDS.
- `inventory-service`: checks, reserves, and releases inventory.
- `payment-service`: handles payment status and reconciliation.
- `notification-service`: sends notifications after business events.

The applications run on ECS or ACK. Previously, `order-service` called `inventory-service` via a hard-coded URL:

```java
// Anti-pattern: manual endpoint, unaware of scaling or failover.
String url = "http://10.0.1.25:8080/api/inventory/reserve";
```

When `inventory-service` scales out to multiple replicas, changes IPs, upgrades versions, or deploys to another Zone, callers start failing. The team deploys a Nacos instance on ECS for service registration, only to end up managing backups, upgrades, authentication, cluster quorum, TLS, monitoring, and capacity themselves. When traffic spikes, they need rate limiting and canary releases; adding multiple libraries manually increases operational burden.

**The problem is not simply "where to install Nacos."** You must decide which parts are managed by the cloud platform, which remain in the application, and when to use MSE, SAE, EDAS, ACK, API Gateway, or a service mesh.

### 1.1. Architectural Questions

1. Where do service instances register and get discovered?
2. How are environment configurations and rollout flags managed?
3. Does inter-service communication include timeouts, retries, rate limits, and circuit breakers?
4. How do you run canary deployments by header/tenant/version without forking every application?
5. Who manages ingress, authentication, and API routing from the Internet?
6. When the Nacos/MSE control plane fails, can the data plane still process traffic?
7. Do Spring Cloud Alibaba, Spring Cloud, Dubbo, and Kubernetes Service overlap in responsibility?
8. Should you choose MSE with ECS, ACK, SAE, or EDAS?
9. If the system uses Kafka/RocketMQ, RDS, and OSS, where does MSE sit in the processing path?
10. Do you have adequate observability, least privilege, DR, and budget for production?

## 2. Learning Objectives

After this lesson, learners can:

1. Distinguish **Alibaba Cloud Microservices Engine (MSE)** from the **Spring Cloud Alibaba (SCA)** framework.
2. Identify the three key MSE capability groups: **registry/configuration**, **microservices governance**, and **cloud-native gateway**, verifying exact products/editions/Regions.
3. Explain Nacos registry/config center, namespace, group, service, instance, Data ID, health, and dynamic configuration.
4. Design service-to-service discovery from Spring Boot and compare it with Kubernetes-native DNS/Service.
5. Evaluate how to apply traffic governance: canary, gray routing, rate limiting, retries, timeouts, fallbacks, circuit breaking, and outlier handling.
6. Analyze boundaries across gateway, load balancer, WAF, authentication, and internal service governance.
7. Compare MSE, SAE, EDAS, ACK, self-managed ECS, API Gateway, and service mesh without conflating them.
8. Build selection criteria for deployment models by team maturity, workload, SLA, flexibility, cost, and lock-in.
9. Propose an architecture for Spring Boot + RDS/OSS/Message Queue with RAM/VPC security and observability.
10. Execute a safe migration from self-managed Nacos or legacy service discovery to managed MSE.
11. Define SLOs, runbooks, and failure tests, avoiding treating a managed service as requiring zero operations.
12. Complete labs on discovery, config, gateway, governance, failure, and FinOps.

**Version Scope:** MSE, SAE, EDAS, and Spring Cloud Alibaba evolve across Regions, editions, engine versions, and product lifecycles. Feature names, Console UIs, SDK compatibility, and pricing must be verified against official documentation at deployment time. YAML snippets, Nacos configs, and matrices in this lesson are **illustrative templates or examples requiring adaptation to your version**; never copy them straight into production without verification.

## 3. MSE and Spring Cloud Alibaba Are Two Different Things

**Spring Cloud Alibaba** is a collection of libraries/integrations enabling Java applications to work with components of the Alibaba ecosystem and related middleware (such as Nacos, Sentinel, RocketMQ, and specific release-train integrations).

**Alibaba Cloud MSE** is Alibaba Cloud's **managed microservices service**, delivering managed capabilities for registry/configuration, gateway, and service governance in supported versions/editions.

| Question | Spring Cloud Alibaba | Alibaba Cloud MSE |
| --- | --- | --- |
| Nature | Application library/framework | Managed cloud service |
| Placement | Dependency inside Spring Boot | Cloud resource/control plane |
| Service discovery | Nacos client/integration capability | Managed registry if provisioned |
| Dynamic config | Nacos Config client/integration | Managed config data/endpoint |
| Rate limiting | Sentinel/library or alternative | Managed governance/gateway per edition |
| Gateway | Can use Spring Cloud Gateway | MSE cloud-native gateway is a separate service |
| App scaling | Does not deploy pods/ECS itself | MSE does not replace the compute platform |
| Billing | Compute/framework operational costs | MSE resource/service usage per applicable pricing |
| Ownership | Developer/platform engineering | Shared responsibility: cloud provider + team |

**Do not infer "installing `spring-cloud-starter-alibaba-nacos-discovery` means I am using MSE."** That client can point to a self-hosted Nacos or a managed MSE endpoint depending on configuration.

### 3.1. Why Does This Distinction Matter?

If the service discovery client in Spring Boot connects to a self-hosted Nacos running on ECS, the team still operates the Nacos cluster. Switching the endpoint to managed MSE Nacos shifts server/availability management to the cloud service, yet the application still must handle client retries, stale caches, auth, config rollbacks, and SLOs.

## 4. Three Commonly Cited MSE Capability Groups

```mermaid
flowchart TD
    Application["Spring Boot / Dubbo services\nECS, ACK, SAE, EDAS"]
    Application --> Registry["MSE Registry & Configuration\nNacos; middleware engines when supported"]
    Application --> Governance["MSE Microservices Governance\ntraffic protection / canary / observability"]
    Clients["Internet / private API clients"] --> Gateway["MSE Cloud-native Gateway\nrouting + auth + traffic controls"]
    Gateway --> Application
    Registry -. "Resolve service instances\nand shared configuration" .-> Application
    Governance -. "Policies and governance agent/client" .-> Application
    Ops["RAM + VPC + CloudMonitor + ARMS + SLS"] -. "Security and telemetry" .-> Gateway
    Ops -. "Security and telemetry" .-> Registry
    Ops -. "Security and telemetry" .-> Governance
```

An account does not have to use all three product groups. **MSE registry**, **MSE gateway**, and **MSE governance** can have separate billing, quotas, and integration methods.

### 4.1. Registry and Configuration

Managed Nacos registry/configuration capabilities can help:

- Register instances by logical service name.
- Look up endpoints/instances with health status.
- Separate namespaces/environments.
- Store configuration by Data ID and group.
- Watch/push configuration updates to clients per Nacos semantics.
- Reduce self-management of Nacos servers on ECS/ACK.

When choosing, verify Nacos major/minor version, protocol, namespace, quota, client SDK, permissions, and VPC connectivity.

### 4.2. Microservices Governance

Capabilities may include:

- Traffic protection/rate limiting.
- Service-to-service visibility and topology by version.
- Canary/gray release and traffic tagging.
- Circuit breaking/fault isolation/retry/timeout governance.
- Testing or policy configuration via console/agent where supported.

**Do not assume every feature applies uniformly to every framework.** Spring Cloud, Dubbo, Spring Cloud Gateway, and servlet-stack vs. reactive-stack applications can have different instrumentation support.

### 4.3. Cloud-Native Gateway

Role at the request boundary:

- HTTP/API routing and rewrites where supported.
- Service discovery integration.
- Authentication/authorization plugins or upstream auth, depending on edition.
- Traffic management, observability, TLS/cert management.
- Public/private ingress architecture by endpoint/product.

Do not assume MSE gateway replaces all of **API Gateway**, **WAF**, **ALB/SLB**, or in-app authorization logic. Choose based on responsibility layers and concrete features.

## 5. Where Does MSE Sit in a Deployment Architecture?

```mermaid
flowchart LR
    User["Users / clients"] --> Edge["DNS / WAF / ALB\nas required"]
    Edge --> GW["MSE cloud-native gateway\nif selected"]
    GW --> Order["order-service\nSpring Boot on ACK/SAE/ECS"]
    Order --> Inv["inventory-service"]
    Order --> Pay["payment-service"]
    Order --> DB[("RDS MySQL")]
    Order --> MQ["RocketMQ / EventBridge\nasync events"]
    Inv --> Cache["Tair / Redis"]
    Order -. "service discovery\nconfiguration" .-> Nacos["MSE managed Nacos"]
    Inv -. "service discovery\nconfiguration" .-> Nacos
    Pay -. "service discovery\nconfiguration" .-> Nacos
    Govern["MSE governance\nif enabled"] -. "traffic policies" .-> Order
    Govern -. "traffic policies" .-> Inv
    Obs["ARMS / CloudMonitor / SLS"] -. "metrics + traces" .-> Order
    Obs -. "metrics + traces" .-> GW
```

Dashed lines represent **control/configuration interactions**; do not assume every `order → inventory` request passes through MSE registry. Typically the client uses service discovery to obtain/update endpoints and **sends requests directly** over appropriate networking and load balancing.

### 5.1. Separating Control Plane and Data Plane

- **Control plane:** instance registration, config management, governance policies, gateway routes.
- **Data plane:** actual HTTP/gRPC/Dubbo calls, RDS reads/writes, and broker messages.

If Nacos becomes temporarily unavailable, a client with cached instances may still complete some calls; however, **there is no guarantee that newly starting apps, new configs, or discovery updates will work**. Cache behavior and failure policies must be verified per client/version.

### 5.2. Which Changes Must Be Synchronized?

Not all MSE resources must release alongside applications. Nevertheless, shared-impact changes require coordination:

1. Renaming a service name: caller discovery references must match.
2. Changing a Nacos namespace: service registrations, client ACLs, and configs must align.
3. Canary routing: gateway rules, service tags, and target versions must be consistent.
4. Changing authentication: clients, RAM roles, secrets/certificates, and policies.
5. Moving Region/VPC: reachability and data residency.
6. Upgrading Nacos major version/client: compatibility, config semantics, and rollback.

## 6. Nacos: Registry and Configuration Are Distinct

**Service registry** knows **which service instances exist and are healthy**. **Configuration center** provides **application parameters** by scope and version.

| Component | Example | Characteristics |
| --- | --- | --- |
| Service name | `inventory-service` | Logical address for callers |
| Instance | `10.0.2.14:8080` | Endpoint of a single replica |
| Metadata | `version=green`, `zone=zone-a` | Supports policy/routing if understood by client |
| Health/heartbeat | Healthy/unhealthy per Nacos mechanism | Not synonymous with end-to-end business readiness |
| Namespace | `staging`, `production` logical scope | Does not replace RAM/VPC isolation |
| Group | `DEFAULT_GROUP`, `COMMERCE_GROUP` | Logical grouping of services/configs |
| Config Data ID | `order-service.yaml` | Configuration identifier |
| Config content | Connection pool, feature flags | Needs schema/validation/secret policy |
| Config history | Versioning/diff/rollback per product capability | Not a complete business audit on its own |

**Namespaces used for registry vs. config** can have separate semantics, and groups/Data IDs must match Nacos/MSE version docs. Never treat a group label as a security boundary.

### 6.1. Registry Lifecycle

```mermaid
sequenceDiagram
    participant S as Spring Boot service
    participant N as MSE Nacos
    participant C as Spring Boot caller
    S->>N: Register instance + metadata
    S->>N: Health/heartbeat update
    C->>N: Discover service inventory-service
    N-->>C: Current instance list
    C->>S: HTTP request to selected instance
    Note over C,S: Call path may not pass through Nacos
    S->>N: Deregister on graceful shutdown
```

Heartbeats, ephemeral/persistent instance semantics, server push/poll, and endpoint selection differ across Nacos versions/SDKs. Do not assume registered service = **application readiness** achieved.

### 6.2. What Must a Spring Boot Instance Declare?

- Stable `spring.application.name`.
- Registry endpoint/namespace/group matching the environment.
- Client auth/credentials supported by the MSE engine.
- IP/port/metadata consistent with networking.
- Health readiness and graceful shutdown.
- Service discovery cache/TTL and retry policy.
- Do not register internal admin endpoints into public discovery.
- ACLs preventing ordinary apps from editing organization-wide configs.

## 7. Managed Nacos vs. Self-Hosted Nacos

| Criterion | MSE managed Nacos | Self-hosted Nacos on ECS/ACK |
| --- | --- | --- |
| Control plane management | Managed by cloud provider per service tier | Fully managed by platform team |
| Provisioning | Create managed instance/engine | Self-deploy compute, database backend, persistence |
| HA and upgrades | Per SLA/edition/provider maintenance | Team designs cluster/quorum/rolling upgrades |
| Patching | Managed by service | Team tracks CVEs and upgrades |
| Backup/restore | Capabilities and retention per product | Self-built snapshots/runbooks |
| Network integration | VPC/endpoint per product | Self-designed ingress/SG/DNS/TLS |
| Compatibility | Must follow supported engine/SDK | Can choose versions within self-management limits |
| Observability | Provider metrics + application metrics | Self-implemented monitoring |
| Cost | Managed instance/usage + network/observability | ECS/ACK/RDS/disk/ops/on-call |
| Customization | Bounded by product | More flexible, yet higher risk |
| Lock-in | Cloud endpoints/controls | Higher workload portability if standardized |

**Managed does not mean "cannot fail."** Outages can still stem from endpoints, expired credentials, tenant quotas, bad configs, network partitions, or incompatible client versions.

### 7.1. When Does Managed Make Sense?

- The team prefers not to operate Nacos quorum/backups themselves.
- Dozens/hundreds of services need config/discovery with clear SLOs.
- Multiple environments/owners require governance.
- Strong need for managed HA, monitoring, and operational support.
- Engineering/on-call costs outweigh the service fee difference.

### 7.2. When Does Self-Hosted Make Sense?

- Specific version/plugin requirements not yet supported by the managed edition.
- On-prem/hybrid constraints requiring custom connectivity architecture.
- Team has proven Nacos/Kubernetes operational and backup expertise.
- Specific data/control plane requirements unsuitable for cloud-managed offerings.
- Willingness to absorb maintenance burden and SLO risk.

**Do not choose self-hosted merely because "we already have ECS so it's free."** Factor in ops, storage, database, upgrades, standby, observability, and incident response.

## 8. Kubernetes-Native Discovery vs. Nacos Discovery

On ACK/Kubernetes, a service can be called via DNS:

```text
http://inventory-service.commerce.svc.cluster.local:8080
```

This does not strictly require Nacos. Kubernetes Service + EndpointSlices/CoreDNS provide discovery and virtual IP/endpoint routing within the cluster.

Nacos remains useful when:

- Mixed ECS, ACK, and SAE/hybrid workloads need a shared logical registry.
- Spring Cloud/Dubbo consumers require registry-based metadata/routing semantics.
- A dedicated config center or governance integration is desired.
- Multiple clusters/network spaces are interconnected with appropriate trust policies.

### 8.1. Comparison

| Criterion | Kubernetes Service/DNS | Nacos service registry |
| --- | --- | --- |
| Scope | Cluster/namespace; cross-cluster needs extra solutions | By Nacos namespace/endpoint/network |
| Discovery client | Basic DNS/HTTP client | Nacos/SCA client or framework integration |
| Health endpoint | Pod/endpoint readiness | Instance health per Nacos mechanism |
| Metadata | Labels/annotations/selectors | Instance metadata/groups/tags |
| Client updates | DNS cache/Service routing | Registry client cache/subscriptions |
| Multi-runtime | Great for K8s-resident workloads | Useful for Spring services outside K8s |
| Config | ConfigMap/Secret, GitOps | Nacos Config with Data ID/group model |
| Operations | ACK cluster/CoreDNS ownership | MSE Nacos or self-hosted Nacos ownership |

**Do not enable two discovery mechanisms simultaneously for the same service assuming consistent routing.** Define an authoritative service identity and resolution path; avoid double-registered targets or callers picking different endpoints unintentionally.

### 8.2. Choose by Network Boundary

An ECS instance in another VPC cannot reach `*.svc.cluster.local` simply by knowing the DNS name. Likewise, a Nacos instance does not solve network reachability: the caller still needs routes, firewall/security group rules, endpoints, and TLS to reach the returned IP/port.

## 9. Configuration Center: Organizing Data ID, Group, and Namespace

Example governance layout:

```text
Namespace: production-commerce
  Group: COMMERCE_GROUP
    Data ID: order-service.yaml
    Data ID: inventory-service.yaml
    Data ID: payment-service.yaml

Namespace: staging-commerce
  Group: COMMERCE_GROUP
    Data ID: order-service.yaml
    Data ID: inventory-service.yaml
```

This is an internal naming convention. Nacos namespaces typically require an actual **namespace ID** in client config; the display name is not necessarily the `namespace` parameter value. Do not paste the display name into client config if MSE requires the ID.

### 9.1. Separation Principles

1. Separate production/staging/dev by namespace, and ideally add identity/network/account isolation when needed.
2. Group Data IDs by application; do not put all secrets in one shared file.
3. Define owners, review, audit, and rollback policies.
4. Always validate configs before publishing; bad configs can break services en masse.
5. Do not put database passwords, AccessKeys, or signing keys into plaintext Nacos files without proper secrets mechanisms.
6. Never modify legacy config keys without checking older running clients.
7. Use management controls to prevent dev engineers from editing production values directly.

### 9.2. Dynamic Refresh Is Not Automatically Safe

Some properties can refresh at runtime via supported SCA/Spring Cloud mechanisms and annotations/binders; others take effect only at startup or restart. **Connection pool settings, datasource URLs, credentials, thread pool sizes, and business flags** should not be assumed "safe to change live" without testing lifecycle/atomicity.

Design flags following this flow:

```text
Config change requested
  → Review diff and compatibility
  → Validate ranges/schema
  → Publish to staging
  → Canary limited instances / tenants
  → Observe business metrics
  → Roll out production
  → Keep rollback value + audit
```

## 10. Spring Cloud Alibaba Nacos Configuration Example

**Constraint:** exact property syntax, `spring.config.import`, `bootstrap.yml` or bootstrap mechanisms, authentication method, and optional imports depend on Spring Boot/Spring Cloud/SCA/Nacos versions. Only use after pinning a **compatible release train** and checking official docs.

### 10.1. Conceptual Configuration Template

```yaml
# REFERENCE TEMPLATE: verify property keys against your actual SCA release train.
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: "${NACOS_ENDPOINT}"
        namespace: "${NACOS_NAMESPACE_ID}"
        group: "COMMERCE_GROUP"
      config:
        server-addr: "${NACOS_ENDPOINT}"
        namespace: "${NACOS_NAMESPACE_ID}"
        group: "COMMERCE_GROUP"
        file-extension: yaml

# Modern Nacos Config import mechanism may require spring.config.import
# with nacos:... syntax or bootstrap, depending on SCA/Spring Boot version.
```

`NACOS_ENDPOINT` and `NACOS_NAMESPACE_ID` are runtime environment variables. Do not hardcode dev endpoints into production artifacts. For credentials, use credential/security mechanisms supported by the product and client; never invent fixed `username/password` pairs to bypass permissions.

### 10.2. Sensitive Datasource Configuration

Do not store in Nacos plaintext:

```yaml
# ILLUSTRATION ONLY: contains no real credentials.
database:
  jdbc-url: "jdbc:mysql://<private-rds-endpoint>:3306/commerce"
  pool-size: 20
security:
  secret-reference: "<secret-manager-reference>"
```

`secret-reference` is a conceptual secrets retrieval reference; do not assume Spring Boot/Nacos automatically resolves that string. The application needs tested integration with Secret Manager/KMS/RAM role or a secrets-managed runtime environment.

### 10.3. When Nacos Client Fails to Connect at Startup

Decide based on service type:

- Services needing config/registry to run correctly: fail fast conditionally and retry with backoff.
- Services with a last-known-safe config cache: may start in degraded mode if the contract permits.
- Services unable to fetch fresh secrets: never bypass security with insecure default configs.
- Already running instances: define behavior on control plane disconnect, stale cache, and slow refresh.

Never mark production config imports `optional` solely to mask errors without an explicit policy. Always test failover/bootstrap outages.

## 11. Spring Cloud Alibaba Dependencies and Release Trains

A common mistake is mixing versions arbitrarily:

```text
Spring Boot version A
Spring Cloud version B
Spring Cloud Alibaba version C
Nacos Client version D
MSE Nacos Server version E
Java runtime version F
```

If they fall outside the compatibility matrix, you may hit classloading errors, API mismatches, broken config imports, changed HTTP client behavior, or startup failures.

### 11.1. Organizing Maven BOMs

```xml
<!-- POM MODEL: replace placeholders with compatible versions
     verified from the official compatibility matrix. -->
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
```

In a Maven POM, `${spring-cloud.version}` is a property reference when the project actually defines that property. The example above intentionally avoids guessing version numbers because support for Spring Boot 2.x/3.x, JDK, Nacos 2.x/3.x, and integration options changes across releases.

### 11.2. Common Starters

```xml
<!-- Common artifact names; check BOM/compatibility for your SCA version. -->
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
</dependency>

<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
</dependency>
```

Starters bring in transitive client dependencies; **do not force-bump a Nacos client or Netty/HTTP stack library** to "fix a CVE" while bypassing the compatibility matrix and tests.

### 11.3. Spring Cloud Alibaba Is Not a Fork of Spring Boot

Avoid turning a Spring Boot app into something non-portable across clouds. Keep domain/business logic independent; isolate discovery, config, traffic SDKs, and cloud credentials in adapter/infrastructure layers where practical.

## 12. Service-to-Service Calls by Logical Name

Spring Cloud OpenFeign example **when supported by the release train**:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(name = "inventory-service")
public interface InventoryClient {
    @GetMapping("/internal/inventory/{sku}")
    InventorySnapshot getInventory(@PathVariable("sku") String sku);
}
```

This snippet assumes an `InventorySnapshot` DTO and `@EnableFeignClients` or auto-configuration appropriate for the Spring Cloud version. The caller needs Spring Cloud LoadBalancer/registry integration; **a Feign client alone cannot resolve a service name** if Nacos discovery is misconfigured.

### 12.1. Request Flow

```mermaid
sequenceDiagram
    participant O as order-service
    participant N as MSE Nacos registry
    participant LB as Discovery + client load balancer
    participant I as inventory-service
    O->>LB: Resolve inventory-service
    LB->>N: Get subscribed/current instances
    N-->>LB: Instance list + metadata
    LB-->>O: Select an instance
    O->>I: GET /internal/inventory/{sku}
    I-->>O: InventorySnapshot
```

HTTP requests **usually travel directly from order to inventory** after resolution; do not assume Nacos registry proxies data traffic.

### 12.2. Timeout, Retry, Circuit Breaker

Even when registry/health look green:

- The network can time out after reaching an instance.
- An instance may be draining or just failed.
- Inventory's DB may be overloaded.
- A consumer might retry a non-idempotent `POST ReserveInventory`.

Design HTTP client timeouts and resilience. **Do not retry non-idempotent operations** after timeouts without a business idempotency key.

## 13. Service Identity, Labels, and Version Routing

A stable service name can host multiple versions:

```text
inventory-service
  instance A: version=stable, zone=zone-a
  instance B: version=stable, zone=zone-b
  instance C: version=canary, zone=zone-a
```

In Nacos, instance metadata or governance tags can be used by supported frameworks/plugins. **Do not assume attaching `version=canary` metadata automatically routes callers correctly**; compatible MSE governance, client load balancer, or gateway policies are required to act on that metadata.

### 13.1. Canary Must Not Break Data Contracts

- Stable and canary must share event/DB schema compatibility during the overlap window.
- Never alter RDS columns in a way that breaks stable code.
- Canary traffic split by user/header must be authorized, preventing clients from forging headers to bypass rate limits.
- Session affinity/correlation IDs should prevent a single workflow from unexpectedly jumping versions when business state is incompatible.
- Metrics should separate stable/canary using low-cardinality tags.

## 14. MSE Microservices Governance: Choose by Requirement, Not by Label

Commonly discussed capabilities:

| Need | Governance Mechanism | What to Verify |
| --- | --- | --- |
| Reduce overload | Rate limiting/traffic protection | Scope: which app/version/entrypoint |
| Prevent cascades | Circuit breaking/degradation | Spring Cloud/Dubbo client integration |
| Canary | Tag-based routing/gray traffic | Consumer/client compatibility |
| Fault isolation | Bulkhead/concurrency limits | Is instrumentation active at the entrypoint? |
| Timeout/retry | RPC governance | Preserve idempotency and request deadlines |
| Observability | Topology, QPS, latency, errors | Appropriate agent, metrics, and dashboards |
| Fault testing | Fault injection/traffic testing if supported | Never run in production outside an approved change plan |
| Multi-app/runtime | Governance across supported workloads | Java runtime/framework instrumentation matrix |

**Boundary:** MSE governance differs from the **Sentinel library** added directly to an app; even when capabilities look similar, deployment, rule ownership, semantics, limits, and billing can differ.

### 14.1. Agent-Based Governance

Some MSE integrations use an agent or similar mechanism to inject traffic governance into applications. Requirements:

1. Verify supported Java/JDK, Spring Boot/Spring Cloud/Dubbo versions.
2. Determine if the injector/agent modifies startup flags/container images.
3. Measure CPU/memory, startup time, and bytecode instrumentation overhead.
4. Never install two agents intercepting the same HTTP/RPC path without testing.
5. Roll out the agent in staging, a small instance subset, then production.
6. Be able to roll back the agent without rolling back the entire app if issues arise.
7. Separate policy operator permissions from runtime identity.

**Do not assume checking one MSE checkbox governs every ECS/ACK/SAE service automatically.**

## 15. Rate Limiting and Circuit Breaking

A system receives 2,000 requests/s while RDS only sustains 800 writes/s. Scaling out pods will not solve a DB bottleneck.

### 15.1. Rate Limiting

```text
Incoming QPS ──> Rate limit check
                   | allowed
                   v
                 Service ──> RDS
                   |
                   + rejected → 429 / controlled fallback
```

Distinguish between:

- Per-IP/per-client limits at the gateway.
- Per-service/per-method concurrency/QPS limits.
- Per-tenant fairness/business quotas.
- Backend protection tied to DB capacity.
- Burst vs. steady-state rates, token-bucket/window semantics.

An `800 QPS` rule means something different from `800 concurrent requests`. Do not copy rules from MSE governance to MSE gateway if metrics/semantics differ.

### 15.2. Circuit Breaker

When a dependency shows high errors/latency:

- **Closed:** permits requests.
- **Open:** fails fast during the window.
- **Half-open:** probes a fraction of requests to check recovery.

```mermaid
flowchart LR
    Closed["CLOSED\nnormal calls"] -->|failure threshold| Open["OPEN\nfail fast"]
    Open -->|cooldown| Half["HALF-OPEN\nlimited probes"]
    Half -->|healthy| Closed
    Half -->|unhealthy| Open
```

These states are a conceptual model; each library/managed feature may calculate thresholds differently.

### 15.3. Retry Storms

If 3 callers each retry 3 times across multiple layers, a single request can multiply backend load substantially. Only retry transient and idempotent errors; enforce per-call timeouts, total deadlines, exponential backoff/jitter, concurrency limits, and bounded budgets. Controlled rejection is often better than "retrying until the entire cluster collapses."

## 16. Canary/Gray Release and Traffic Tagging

Example inventory v2 rollout:

```mermaid
flowchart TD
    Gateway["MSE Gateway / caller traffic"] --> Tag{"Authorized gray routing policy"}
    Tag -->|90% stable| V1["inventory-service v1"]
    Tag -->|10% canary| V2["inventory-service v2"]
    V1 --> DB[("RDS")]
    V2 --> DB
    Metrics["ARMS / Service Metrics"] -. "Compare p95, 5xx and business KPIs" .-> V1
    Metrics -. "Compare p95, 5xx and business KPIs" .-> V2
```

**This is a conceptual diagram.** Support for canary percentages, header/tag rules, tracing, and client-service bindings depends on MSE gateway/governance editions and integrations. Never assume a routing policy propagates down an entire call chain if tracing/tag propagation is not configured.

### 16.1. Safe Canary Workflow

1. Deploy v2 and pass health/readiness checks.
2. Verify database/event compatibility during the overlap window.
3. Choose cohorts/tags that clients cannot spoof for privilege escalation.
4. Open small traffic percentages and monitor p95, 5xx, timeouts, CPU/heap, DB errors, and business outcomes.
5. Compare against v1 using proper metrics, not QPS alone.
6. Ramp traffic when SLOs and rollback gates pass.
7. On errors, route traffic back to v1, keeping v2 for diagnostics if safe.
8. Retire v1 once all consumers/clients are compatible.

### 16.2. Traffic Chains Can Skew Versions

If a request enters `order v2` yet caller metadata routes to `inventory v1`, the workflow may span two incompatible assumptions. When full-link gray routing is needed, verify tag propagation over HTTP/RPC, async events, and target instances. **Do not assume HTTP headers survive Kafka/RocketMQ events automatically.**

## 17. MSE Cloud-Native Gateway: Role at the Edge

A managed API gateway can be suitable when:

- Multiple Spring/Dubbo services need centralized entry routing.
- Ingress traffic governance, canary, rate limits, authentication, or observability are required per actual features.
- You want to reduce self-operating Spring Cloud Gateway/Ingress controllers.
- Service discovery integration with Nacos/K8s backends is needed.

Still, a gateway requires **high availability, TLS cert lifecycle, endpoint routing, security, logging, quotas, and a DR plan**.

### 17.1. Traffic from the Internet

```mermaid
flowchart LR
    Internet["Internet client"] --> DNS["DNS"]
    DNS --> WAF["WAF when required"]
    WAF --> GW["MSE cloud-native gateway"]
    GW --> Order["Spring Boot order-service"]
    Order --> RDS[("RDS private")]
    Order -. "Discovery" .-> Nacos["MSE Nacos"]
```

Verify the network path: WAF/ALB/SLB may sit in front of the gateway depending on endpoint design and product capabilities. Do not assume every `WAF → MSE Gateway` diagram is a directly supported integration out of the box.

### 17.2. Gateway Policy ≠ Application Authorization

- The gateway may validate JWTs/API keys/signatures per feature.
- Services must still enforce **tenant/user authorization** for orders, inventory, and payments.
- BOLA/IDOR vulnerabilities are not solved by signed tokens alone.
- Internal RPCs should have their own authentication/authorization per security model; do not leave endpoints wide open simply because they are "inside the VPC."
- Rate limiting at the gateway does not replace DB protection or queue worker concurrency limits.

### 17.3. Gateways Can Become Bottlenecks

Monitor TLS termination CPU, connection counts, p95 latency, upstream timeouts, HTTP 429/5xx, cert expiry, and autoscaling limits. A managed gateway does not mean zero latency, nor does it replace multi-Zone DR.

## 18. MSE Gateway, API Gateway, ALB, and Ingress

| Solution | Relative Strengths | What Not to Assume |
| --- | --- | --- |
| MSE Cloud-native Gateway | Microservices-integrated routing, governance where supported | All API management product features match API Gateway |
| Alibaba Cloud API Gateway | Publish/manage APIs, authentication/quotas per product | Automatically understands all Nacos registry metadata |
| ALB/SLB | L4/L7 load balancing, network ingress | Serves as the management plane for business API contracts |
| ACK Ingress/Gateway API | K8s-native routes and controllers | Requires zero controller/cluster operations |
| Self-hosted Spring Cloud Gateway | Code/plugin flexibility inside the Spring stack | Needs no capacity planning/patching/HA |
| WAF | Protection against web-layer threats | Replaces app authorization/zero-trust |
| Service mesh/ASM | Traffic policies/mTLS/telemetry inside a mesh | Always cheap, lightweight, or replaces every gateway |

**Do not choose based on the generic word "gateway."** Build a concrete feature matrix: auth, rate limits, API management, canary traffic, service discovery, mTLS, north–south vs. east–west, operational ownership, and billing.

### 18.1. Appropriate Layering Example

```text
Public DNS + WAF
    |
API Gateway / MSE Gateway / ALB (select supported design)
    |
Spring Boot application in ACK/SAE
    |
MSE Nacos discovery + MSE governance
    |
RDS / Tair / Message Queue
```

Often a single gateway layer is sufficient; stacking three gateways without clear need increases latency, misconfiguration risk, and cost.

## 19. SAE, EDAS, ACK, and ECS: The Compute/Platform Question

**MSE is not where Spring Boot containers/pods execute.** Choose your app runtime platform separately.

| Option | Role | Best Fit For | What the Team Still Manages |
| --- | --- | --- | --- |
| **ECS** | Virtual machines | Special workloads, lift-and-shift | OS, patches, processes, deployments, scaling |
| **ACK** | Managed Kubernetes | Container platforms, GitOps, heterogeneous workloads | Cluster policies, pods, services, node pools or serverless profiles |
| **SAE** | Serverless Application Engine | Spring Boot/microservices wanting PaaS with less infra ops | App releases, configs, quotas, integrations, SLOs |
| **EDAS** | Enterprise Distributed Application Service | App management/microservices deployment with supported workflows/features | App configs, governance/observability, dependency integrations |
| **MSE** | Managed registry/config, gateway, service governance | Middleware/traffic plane | Application compute and business logic live elsewhere |

Never claim "using SAE means no MSE needed" or "using EDAS requires MSE" without checking integration features, editions, and requirements. **SAE/EDAS/MSE can complement or overlap each other**; define a single owner for registry/config/governance.

### 19.1. Applications on ECS

When deploying JARs on ECS via systemd:

- Managed MSE Nacos can eliminate self-hosting the registry.
- Applications must still handle health checks, graceful shutdown, logging, and HA/autoscaling.
- Registered service endpoints must be private IPs/ports reachable by callers.
- Security groups, RAM roles, and config injection are managed by the platform.
- If a gateway is needed, pick MSE gateway/ALB/API Gateway per ingress policy.

### 19.2. Applications on ACK

ACK supports Kubernetes DNS/Service and cluster-native tooling. Add Nacos only when cross-runtime discovery, Spring/Dubbo metadata, or centralized config is required. Evaluate agent injection against pod lifecycles, Java startup, and memory budgets. If using a service mesh, avoid overlapping traffic retries/mTLS/telemetry configs.

### 19.3. Applications on SAE

SAE reduces deployment/autoscaling effort for Spring Boot/Java workloads. When pairing with MSE, verify which integrations your SAE edition allows (registration, config, governance, gateway). Do not assume every SAE version registers to Nacos automatically or supports identical agent configurations.

### 19.4. Applications on EDAS

EDAS is a distributed application management and deployment solution offering features that interact with Spring Cloud/Dubbo. Before combining EDAS with MSE, clarify:

- Which control plane owns registry/config?
- Are there duplicate governance rules or agents?
- Is billing duplicated?
- During app rollouts, do version/routing policies live in EDAS, MSE, or the gateway?
- Which tracing/metrics agent is primary?

Never use two consoles simultaneously to configure the same policy without clear ownership rules.

## 20. Service Mesh/ASM vs. MSE Governance

**Alibaba Cloud Service Mesh (ASM)**, when chosen by an organization, generally follows an Envoy/Istio-based service mesh model with corresponding deployment options. MSE governance can offer traffic protection/routing tailored to Java applications and the cloud managed ecosystem.

| Question | MSE governance | Service mesh / ASM |
| --- | --- | --- |
| Integration | Framework/application/agent per support matrix | Sidecar/ambient/data-plane model per mesh |
| Traffic policies | Per MSE features/versions | Mesh routing, retries, timeouts, policies |
| mTLS | Check MSE/security integration mechanisms | Mesh mTLS supported when configured properly |
| Language diversity | Check runtime/framework support | Suitable for polyglot workloads |
| Runtime overhead | Agent/instrumentation + managed plane | Proxy/data-plane overhead + control plane |
| Operations | MSE rules, client/agent lifecycle | Mesh policies, certificates, proxy versions |
| Lock-in | Alibaba-specific governance plane | Standards/frameworks carry different portability |

**Do not configure overlapping retry policies** across MSE agent, mesh sidecar, API Gateway, and HTTP client without calculating a retry budget; this can amplify load or trigger retry loops.

### 20.1. When to Consider a Mesh?

- Multiple languages/frameworks requiring consistent mTLS/policies.
- Platform team experienced in Kubernetes/mesh/Envoy.
- East–west policies needed without modifying client code in every language.
- Willingness to accept and monitor proxy/control plane overhead.

With just 5 Spring Boot apps using Nacos and a gateway, a service mesh may be unnecessary complexity.

## 21. Criteria for Choosing Managed Microservices Services

Use a weighted decision matrix rather than "all-in-one" marketing claims.

| Criterion | Questions and How to Measure |
| --- | --- |
| Functionality | Do you need discovery, config, ingress, canary, traffic shaping, or tracing? |
| Compatibility | Which Spring Boot/Cloud/SCA/Nacos/Dubbo/JDK versions are supported? |
| Deployment | How are ECS, ACK, SAE, EDAS, or hybrid/on-prem used? |
| Availability | SLO/RTO/RPO, Zone/Region, managed service SLA, and failure behavior? |
| Security | VPC, private endpoints, RAM, client auth, TLS/mTLS, secret handling? |
| Scalability | Max service instances, QPS, config size, gateway RPS/concurrency? |
| Operability | Metrics, logs, change audit, canary config, rollback, on-call? |
| Portability | Can MSE-specific APIs and policies be swapped for standards? |
| Cost | Managed charges + compute + traffic + logs + on-call hours? |
| Team skills | Does the team know K8s/Nacos/Spring/Envoy or prefer PaaS? |
| Blast radius | How many services are affected if a rule/namespace fails? |
| Data residency | Region/tenant/legal restrictions and cross-region traffic? |

### 21.1. Choose by Minimum Required Capability

- Only 2 Spring Boot apps in one ACK namespace: K8s Service and ConfigMap/Secret may suffice.
- 30 Spring/Dubbo services spanning ECS and ACK needing shared registry/config: managed Nacos is worth considering.
- Need external API routing/canary without a custom microservices platform: evaluate MSE gateway alongside existing compute.
- Spring apps needing PaaS deploy/scale plus governance: compare SAE/EDAS and MSE integrations.
- Polyglot project requiring east–west mTLS: evaluate ASM/service mesh.
- Only need asynchronous event distribution: RocketMQ/EventBridge fits that purpose, not Nacos.

## 22. Decision Workflow with Reference Architectures

```mermaid
flowchart TD
    Start["Need Alibaba Cloud microservices management"] --> K{"Running in ACK, need DNS only?"}
    K -->|Yes| Native["Consider K8s Service/CoreDNS\n+ ConfigMap/Secret"]
    K -->|No/hybrid| Reg["Evaluate MSE Nacos Registry/Config"]
    Native --> G{"Need gateway / advanced traffic governance?"}
    Reg --> G
    G -->|No| App["Choose compute: ACK/SAE/EDAS/ECS\ncomplete observability"]
    G -->|Yes| Edge{"Ingress or east-west?"}
    Edge -->|North-south API| GW["Evaluate MSE Gateway\nvs API Gateway/ALB/Ingress"]
    Edge -->|East-west / canary| Gov["Evaluate MSE governance\nvs mesh/client libraries"]
    GW --> App
    Gov --> App
    App --> Verify["Verify compatibility, security,\nSLO, quotas, TCO, migration"]
```

This is a **directional** decision tree; it does not replace benchmarks/SLAs, security reviews, and product support matrices. For very small systems, avoid adopting MSE gateway, API Gateway, service mesh, and a custom gateway all at once.

## 23. Three Typical Reference Architectures

### 23.1. Architecture A — Pure Kubernetes Microservices

```text
WAF/ALB (if needed)
     |
ACK Ingress / Gateway API
     |
ACK Services + Pods
     |
Kubernetes DNS, ConfigMap/Secret, HPA
     |
RDS/Tair/OSS/RocketMQ
```

**Use when:** most services live inside a single ACK cluster without needing specialized Nacos metadata/managed gateways; the platform team manages K8s well.

**Trade-offs:** still responsible for cluster policies, ingress controllers, HPA, secret integration, logging/tracing, GitOps, and upgrades.

### 23.2. Architecture B — Spring Cloud Alibaba + Managed MSE

```text
DNS/WAF/ALB (as needed)
        |
MSE Cloud-native Gateway (optional)
        |
Spring Boot on SAE or ACK/ECS
        |
MSE Nacos Registry/Configuration
        |
MSE Governance (if enabled and compatible)
        |
RDS / Tair / RocketMQ / OSS
```

**Use when:** Spring Boot/SCA is the organizational standard, requiring shared service discovery/config, canary/traffic protection policies, and reduced Nacos operational overhead.

**Trade-offs:** must manage SDK/JDK/agent versions, managed resource billing, IAM/region/networking, and config blast radius.

### 23.3. Architecture C — Polyglot, Mesh, and Gateway

```text
External API Gateway / ALB
           |
ACK namespaces
           |
Service Mesh / ASM policy
           |
Java + Go + Node services
           |
Managed databases, queues, OSS
```

**Use when:** consistent mTLS/traffic controls across multiple runtimes are mandatory and the team has mesh expertise.

**Trade-offs:** proxy overhead, policy lifecycle, and complex debugging. Do not layer MSE governance on top without a clear requirement.

## 24. MSE Registry: Sizing and Capacity Planning

Factors to investigate before selecting an edition/instance:

- Number of namespaces/groups/Data IDs.
- Number of logical services and registered instances.
- Pod/instance churn frequency during autoscaling.
- Number of client subscriptions and configuration watchers.
- Update operations/second and heartbeat/health traffic.
- Config payload sizes and change frequency.
- Number of VPCs/Regions/connection patterns.
- Availability Zone/HA options and provider SLAs.
- Nacos protocol/SDK version and required network ports.
- Auth/TLS/API limits per managed edition.

### 24.1. Simple Estimation

A hypothetical platform has 60 services, averaging 8 instances and peaking at 20 instances/service:

```text
Average registered instances ≈ 60 × 8  = 480
Peak registered instances    ≈ 60 × 20 = 1,200
```

This is only a raw instance count; 1,200 instances does not dictate a single specific MSE SKU. Heartbeat/subscription churn, config watchers, expected QPS/operations, and product quotas can matter more than instance count.

### 24.2. Scaling Can Trigger Registration Storms

When ACK scales up 200 pods in one minute, many clients reconnect/subscribe simultaneously. Plan for pod startup jitter, retries/backoff, autoscaling pacing, connection pooling, and Nacos/server capacity. Never configure every client to retry every 50 ms immediately during a control-plane outage.

## 25. SLOs and Failure Modes of Discovery/Config

SLIs worth measuring:

- Service bootstrap time from process start to READY.
- Registry registration success rate.
- Instance discovery update propagation delay to clients.
- Service resolution errors/empty instance lists.
- Cache staleness/age when the registry is unreachable.
- Config fetch/refresh failures and config version drift.
- Inter-service HTTP/RPC p95/5xx.
- Count of unhealthy instances still receiving caller requests.
- Count of canary routings hitting the wrong cohort or version.

**A healthy Nacos endpoint does not prove all microservice calls are healthy.** Likewise, HTTP 200 on an app's actuator health does not prove RDS or a payment gateway is functioning correctly for business workflows.

### 25.1. Failure Cases

| Incident | Risk | Mitigation |
| --- | --- | --- |
| MSE Nacos endpoint unavailable | New instances fail to register/fetch config | Bounded retries, cache policy, traffic drain, HA |
| Wrong namespace/group | App discovers 0 instances or reads wrong config | IaC validation, startup sanity checks |
| Erroneous config push | Mass pool/feature flag changes cause outage | Approvals, canary, version rollback |
| Stale registry cache | Caller sends traffic to terminated instances | Readiness, drain, timeouts, idempotent retries |
| Client version mismatch | Startup/serialization/protocol errors | Version matrix + integration tests |
| Network partition/VPC route | Registration succeeds from one subnet, callers cannot connect | Cross-zone connectivity tests |
| Expired credential/token | Discovery/config gets AccessDenied | Rotation + alerts + fail-safe behavior |
| Oversized configs/updates | Delays/reconnect churn | Data ID modularization, limits |

### 25.2. Missing Config Must Not Silently Fail-Open

If `payment.fraud.enabled` fails to load, defaulting to `false` could disable risk controls. Choose fail-closed/fail-fast or last-known-good per policy; never "default security checks to off just so the app starts."

## 26. Reliability When Rolling Out Spring Boot with Nacos

During a release:

1. Publish compatible configuration in the test namespace.
2. Start canary instances using the verified SCA/Nacos client version.
3. Wait for readiness, health checks, and registry visibility.
4. Send synthetic requests through actual callers/gateway/network.
5. Verify service identity, metadata, and backend correctness.
6. Ramp traffic when error/latency/business SLIs meet targets.
7. Graceful drain: remove from LB/registry per lifecycle and await in-flight requests.
8. Stop old instances once sufficient new capacity is up.
9. Keep code/config rollback ready during the compatibility window.

### 26.1. Container Startup/Readiness

If a pod opens its port before Spring config finishes loading, the readiness probe must not PASS. If the registry is not yet usable, the app may report readiness false or degraded per contract. Never configure a liveness probe to kill the process endlessly during transient Nacos outages, triggering restart storms and registration churn.

### 26.2. Kubernetes Scaling and Registry Data

Each pod gets a dynamic IP/port; after scale-in, the registry client must deregister/expire per policy. Because caches can retain stale endpoints briefly, callers still need timeouts and idempotent retries; do not increase DNS TTL or client refresh intervals excessively just to save minor traffic and break failover.

## 27. Dynamic Configuration: A Small Change Can Cause a Large Outage

For example, changing:

```yaml
# Business config template, not exclusive MSE syntax.
inventory:
  reservation:
    timeout-ms: 1500
    max-concurrent-requests: 200
    retry-limit: 1
```

If `timeout-ms` drops from 1500 to 100 simultaneously everywhere, thousands of valid requests can time out; automatic retries then spike RDS load. Even a change requiring no app deployment must be treated as a **production change**.

### 27.1. Safe Configuration Publishing

- Typed config validation and range checks.
- Keep the previous known-good version.
- Test whether the app picks up live refreshes or needs a restart.
- Canary by namespace/group/instances where tooling supports it safely.
- Alert on refresh failures or config digest drift.
- Do not change rules at the same time as upgrading clients/DB schemas.
- Record audit owner, reason, before/after diff, and rollback command/path.

### 27.2. Do Not Mix Secrets and Feature Flags

Feature flags belong in the config center; secrets belong in dedicated secrets management with encrypted storage/rotation/access audits. Inspect Nacos encrypted config capabilities if supported by the product, but do not assume encryption at rest protects plaintext once read by clients.

## 28. Networking: VPC, Endpoints, and East–West Traffic

MSE managed registry and gateway do not bypass Alibaba Cloud networking rules. Workloads on ECS, ACK, SAE, or EDAS must have actual network connectivity to the corresponding endpoints.

### 28.1. Illustrative Network Diagram

```mermaid
flowchart TD
    Client["Internet clients"] --> WAF["WAF / ALB or approved edge"]
    WAF --> PublicGW["Gateway public/private endpoint\nselected product"]
    subgraph VPC["Alibaba Cloud VPC"]
        PublicGW --> ServiceA["order-service\nprivate subnet / VSwitch"]
        ServiceA --> ServiceB["inventory-service\nprivate subnet / VSwitch"]
        ServiceA --> DB[("RDS private endpoint")]
        ServiceA -. "registry/config" .-> MSE["MSE Nacos private endpoint"]
        ServiceB -. "registry/config" .-> MSE
    end
    Audit["CloudMonitor / SLS / ARMS"] -. "Telemetry" .-> ServiceA
    Audit -. "Telemetry" .-> PublicGW
```

This diagram illustrates **logical boundaries**; it does not guarantee the MSE endpoint shares the same subnet/VSwitch or that every WAF/ALB/gateway path connects identically. Verify VPC attachments, resource topology, Region, SLB types, and reachability from actual service deployments.

### 28.2. Typical Network Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| App cannot connect to Nacos | Wrong VPC/endpoint/port/security group | DNS, TCP connectivity, routes, ACLs |
| App registers yet callers time out | Registered instance IP unreachable | Source/destination SGs, pod networking |
| Only one Zone fails | VSwitch, routes, AZ-specific dependency | Cross-zone reachability |
| Canary fails only on public traffic | Gateway/WAF/header forwarding | Edge routing policy |
| TLS handshake fails | Certificate/SNI/trust store/version | Chain, expiry, hostname |
| Gateway returns 502/503 | Upstream endpoints/health/timeouts | Backend readiness and routing |
| Nacos config fetch times out | Network or auth/quota | Client logs, server metrics, IAM/Nacos ACLs |

**Do not open public ingress wide just to test Nacos connectivity.** Use VPC/private routes, approved bastions/VPNs, least-privilege security groups, and verify endpoint versions/ports.

### 28.3. Dual Stack and Actual Instance Addresses

In ACK, pod IPs, Service ClusterIPs, and node IPs are distinct address types. If the Nacos client registers an address unreachable by an ECS caller, discovery shows "healthy" while requests fail. Understand CNI/network design, NAT/proxies, sidecars, and the exact address the Nacos client registers.

## 29. RAM, Nacos Authentication, and Secrets

Do not equate **RAM resource permissions** with **Nacos client-level access**. They can be two separate layers.

| Layer | Protects | Question |
| --- | --- | --- |
| Alibaba Cloud RAM | Who manages/reads MSE resources via OpenAPI/Console | Which role creates/deletes engines/gateways/rules? |
| Nacos authorization/authentication | Which clients read/write configs and registry | Which client accounts/tokens/ACLs are supported per edition? |
| Network/VPC/SG | Which endpoints are reachable | IP/port and network segmentation? |
| Gateway auth | Who calls APIs through ingress | JWT, keys, signatures, OIDC per feature? |
| Application authorization | Who is permitted to act on order/inventory/payment | User/tenant/domain policies? |
| Secret management | How credentials are issued and rotated | KMS/Secrets Manager/runtime identity? |
| Audit | Who changed configs/rules and when | Provider control-plane events, data-plane logs? |

### 29.1. What Limits Should a Policy Enforce?

- Platform team can create/manage MSE resources per account and environment.
- Staging developers cannot modify production registry/config.
- Production config publishers can only edit approved Data IDs/scopes via real ACL enforcement.
- App runtime only gets read/register/subscribe permissions it actually needs; avoid cluster-wide config admin permissions.
- Gateway operators edit only rules/targets for their assigned gateway.
- Secrets are supplied via roles or secure credential channels, never committed to Git.
- Audit logs have sufficient retention for incidents and are protected against unauthorized tampering.

**Do not assume a Nacos namespace automatically prevents unauthorized reads.** Namespaces provide security only when ACLs and identities are actively enforced.

### 29.2. Credential Rotation

A live system may need to rotate credentials or certificates:

1. Issue a new credential/identity with equivalent permissions and a defined TTL.
2. Test Nacos/gateway endpoint access in staging.
3. Update runtime secrets securely without logging plaintext.
4. Canary a subset of app instances.
5. Verify registry reconnects, config watches, and active requests.
6. Roll over all clients, then revoke the old credential.
7. Confirm audit trails and zero auth failures.

If clients do not support hot credential reload, perform a rolling restart while guarding against registration storms.

## 30. Security at the Gateway: Authentication Does Not Replace Authorization

Example HTTP request:

```text
GET /api/orders/9001001
Authorization: Bearer <redacted-token>
X-Tenant-Id: tenant-a
```

The gateway can validate tokens and enforce rate limits, yet **`order-service` must verify whether the user is allowed to read order 9001001**. A client-supplied `X-Tenant-Id` header is untrustworthy unless bound to an authenticated identity.

### 30.1. API Protection Checklist

1. Terminate TLS where designed and validate certificate chains.
2. Validate authentication tokens: issuer/audience/expiry/signature per gateway/app capabilities.
3. Enforce per-resource/per-tenant authorization inside the service.
4. Separate public vs. private routes; never expose internal/admin endpoints.
5. Define clear rate-limit semantics with brute-force protection where needed.
6. Validate request sizes/paths and apply WAF per threat model.
7. Avoid logging JWTs/PII; log request IDs and error classes.
8. Never forward upstream credentials indiscriminately to every service.
9. Retry POST/PATCH only when idempotency keys/business contracts permit.
10. Roll out gateway configuration through review/staging/rollback gates.

## 31. Observability: MSE, ARMS, CloudMonitor, and SLS

No single dashboard automatically understands the entire user experience. Combine multiple sources:

- **MSE metrics/console:** registry/gateway/governance usage and request metrics supported by the product.
- **ARMS (Application Real-Time Monitoring Service):** tracing, application metrics, and performance diagnostics when instrumented.
- **CloudMonitor:** cloud resource metrics/alerts per capability.
- **Simple Log Service (SLS):** structured logs, analysis, and retention.
- **RDS/Tair/RocketMQ metrics:** dependencies that can become bottlenecks.
- **Business dashboards:** order success, inventory correctness, payments, revenue, and SLOs.

### 31.1. Call Path to Trace

```mermaid
sequenceDiagram
    participant Client as Client
    participant GW as MSE gateway
    participant O as order-service
    participant N as MSE Nacos
    participant I as inventory-service
    participant DB as RDS
    Client->>GW: POST /orders with trace ID
    GW->>O: Route to service
    O->>N: Resolve inventory instances (cache/subscription)
    O->>I: Reserve inventory
    I->>DB: Transaction
    DB-->>I: COMMIT
    I-->>O: Reservation result
    O-->>GW: Order result
    GW-->>Client: HTTP response
```

A request path does not necessarily query Nacos **on every request**; discovery caching/lifecycle is managed by the client. Trace instrumentation may not record registry lookups as RPC spans unless specifically instrumented.

### 31.2. Essential Data Plane Metrics

| Metric | Why |
| --- | --- |
| Gateway request rate and target errors | Distinguish edge errors from service errors |
| HTTP p50/p95/p99 by route/service | Caller-perceived latency |
| App 5xx/timeouts/connection pool pending | Application or dependency failures |
| Nacos resolution errors/cache age | Service discovery issues |
| Config revision/refresh outcomes | Detect config drift |
| Canary cohort vs. stable SLIs | Verify rollout safety |
| JVM heap/GC/thread pools | Agent overhead or traffic spikes |
| RDS connections/CPU/IOPS/lock waits | Dependency bottlenecks |
| MQ backlog and event age | Async processing falling behind |
| Successful business transactions | True SLOs not masked by technical metrics |

### 31.3. Avoid High Cardinality

Metrics should use labels like `service`, `environment`, `route_template`, `version`, and `result_class`. Never attach `order_id`, emails, full URLs with IDs, or unbounded tenants to time-series labels, as they explode series counts and costs. Store detailed IDs in access-controlled logs/traces.

## 32. Service Governance and Resilience: Concrete Example

Suppose `order-service` calls `inventory-service` via Feign. If inventory is failing over its DB, a request could hang for seconds and time out.

A reference policy:

```yaml
# HYPOTHETICAL POLICY, NOT AN MSE GOVERNANCE API PAYLOAD.
service: order-service
dependency: inventory-service
request_timeout_ms: 800
total_deadline_ms: 1600
max_retries: 1
retry_only:
  - transient_network_errors
  - safe_idempotent_reads
concurrent_calls_limit: 200
circuit_breaker:
  minimum_samples: 50
  failure_rate_threshold: 0.5
  open_state_seconds: 15
fallback: business_approved_unavailable_response
```

**This is design logic**, not a claim that MSE supports these exact field names. Tune thresholds from load tests, SLOs, and dependency timeouts rather than copying straight to production.

### 32.1. Retry Budgets Must Be Calculated End-to-End

```text
Gateway retries: 1 extra attempt
Service client retries: 2 extra attempts
Database driver retries: 1 extra attempt
```

If every layer retries independently, load and latency amplify rapidly. Pick **one or a few authoritative retry layers** by operation type. Operations like `ReserveInventory` need idempotency/business operation keys before retrying on timeouts.

### 32.2. A Misconfigured Circuit Breaker Can Turn a Small Outage Into a Long One

If a breaker trips because 5xx spikes due to one failing Zone, all traffic might be blocked even though healthy instances exist elsewhere. Health-aware routing and outlier ejection may fit better. Breakers need half-open probes/timeouts and dashboards, not blind "auto failover."

### 32.3. Fallbacks Must Not Break Business Semantics

Unknown inventory should not default to "in stock." Return `PENDING_INVENTORY` and process asynchronously, or reject with an explanation. In payments, falling back to "PAID" when a provider times out is a severe defect.

## 33. Migrating from Self-Hosted Nacos to MSE Managed Nacos

Moving registry/config involves more than changing `server-addr`. Audit all dependencies, identities, and runtime behaviors.

### 33.1. Pre-Migration Inventory

- Number of namespaces, groups, Data IDs, and configs.
- Services/instances/client JDK/SCA/Nacos versions.
- Client accounts/ACLs and token rotation.
- Spring Cloud Gateway, Dubbo, Feign integrations, and service metadata.
- Quotas, heartbeat churn, and subscription patterns.
- Config secret sources and audit policies.
- Self-hosted cluster topology, persistence/backups.
- ECS, ACK, SAE, EDAS workload locations and VPC reachability.
- Change freezes, consumer versions, and rollback capacity.

### 33.2. Six-Step Migration Plan

```mermaid
flowchart LR
    A["Inventory + compatibility matrix"] --> B["Provision MSE Nacos staging"]
    B --> C["Copy approved configs\nvalidate IDs and hashes"]
    C --> D["Migrate canary clients\nverify registry/discovery"]
    D --> E["Progressive client migration\nobserve SLO"]
    E --> F["Retire old registry\nonly after rollback window"]
```

1. **Provision & security:** create the managed MSE instance in the right Region/VPC/edition with least-privilege permissions.
2. **Config migration:** export/copy Data IDs, groups, and namespaces with checksum verification and secret review.
3. **Client test:** point canary Spring Boot clients to MSE staging; test auth, startup, config refresh, and discovery.
4. **Dual environment transition:** if needed, design a bridge/migration orchestration spanning old and new registries; never assume two clusters auto-sync.
5. **Gradual cutover:** migrate service groups sequentially; ensure callers and callees can discover each other during the overlap window.
6. **Retirement:** lock writes on the old registry after metrics and config diffs pass, keep rollback runbooks and backups, then shut down.

### 33.3. Registry Split-Brain During Partial Cutover

If `order-service` already points to the new MSE Nacos while `inventory-service` still registers with the old Nacos, callers may see **0 healthy instances**. Per-service migration is safe only with a planned registry sync/dual-register/bridge or dependency-grouped cutover with proper capacity.

**Dual registration** increases complexity and failure modes; verify Nacos client support, metadata conflicts, and discovery semantics. Never copy/paste properties to register with two Nacos servers concurrently without testing.

### 33.4. Config Namespace IDs Must Not Be Guessed from Names

MSE may generate namespace IDs differently from self-hosted setups. Copying the name `prod-commerce` as an ID can cause apps to fail loading config or load the wrong one. Maintain an ID mapping inventory and inject namespace IDs per environment.

## 34. Migrating from Eureka/Consul/Kubernetes DNS to Nacos

Applications coming from Eureka/Consul may require:

1. Mapping logical service names/instances/metadata.
2. Swapping discovery client libraries compatible with the Spring Cloud version.
3. Updating config properties and enabling discovery accordingly.
4. Aligning health/readiness and heartbeat/instance registration semantics.
5. Checking client-side load balancing/Ribbon-to-LoadBalancer migration if using legacy libraries.
6. Verifying API Gateway/Feign routing and certificates.
7. Testing callers/callees during the overlap window.
8. Enabling rollback via startup profiles/feature flags **without creating split-brain**.
9. Planning old registry decommission after collecting evidence.

**Do not treat Nacos as a drop-in replacement** if the previous registry had different semantics (service IDs, zones, metadata, TTL, routing, auth).

## 35. Canary Migration to MSE Governance

Services can be instrumented/managed progressively:

```text
Phase 0: Baseline p95/5xx/business SLI
Phase 1: Agent/policy on staging
Phase 2: Enable visibility on canary instances
Phase 3: Apply one low-risk traffic rule
Phase 4: Monitor and validate canary vs stable
Phase 5: Expand coverage
Phase 6: Disable overlapping legacy retry/limits
```

### 35.1. Why Not Turn On All Rules Immediately?

If you simultaneously run:

- Resilience4j/Sentinel client-side limiters.
- Spring Cloud Gateway rate limiters.
- ALB/WAF edge limiting.
- MSE gateway limiting.
- MSE governance service limiting.

then a single request may be checked or retried multiple times across layers. That is not inherently wrong if each layer serves a distinct purpose, yet it demands **a single traffic policy map** and clear failure policies. Enabling everything at once makes it hard to tell which layer returned 429/503.

### 35.2. Separate Visibility Rollout from Enforcement

First enable tracing/metrics (where supported) to capture baselines; next deploy non-disruptive policies; finally apply rate limits/circuit breakers in canary. On issues, disable the policy or agent cleanly rather than rolling back the entire application release.

## 36. Migrating from Self-Hosted Spring Cloud Gateway

A team has a custom Spring Cloud Gateway with Java filters:

```text
AuthenticationFilter
TenantContextFilter
RateLimitFilter
RequestSignatureFilter
BodyTransformFilter
CustomAuditFilter
```

Moving to MSE Cloud-native Gateway involves more than copying routes:

- Check whether each filter has an equivalent product feature/plugin.
- Decide whether custom code must live in Function Compute/adapters/sidecars or apps.
- Test path rewrites, prefix stripping, HTTP header propagation, cookies, CORS, and WebSocket/gRPC if used.
- Test authentication/authorization, JWT issuers, key rotation, and bypass paths.
- Test upstream discovery integration (Nacos vs. K8s services).
- Benchmark p95/p99, payload sizes, request body handling, and long-lived connections.
- Run shadow/canary traffic safely without duplicating non-idempotent POSTs.
- Prepare DNS/edge rollback and certificate management strategies.
- Audit firewall/security group boundaries so they do not widen unintentionally.

### 36.1. Shadow Traffic Must Not Cause Side Effects

If `POST /payment/charge` is shadowed to the new gateway in parallel, the backend could charge twice. Only shadow **read-only/idempotent** requests or use test stubs; never mirror all production writes. If the gateway offers traffic mirroring, verify its exact semantics before enabling.

## 37. CI/CD and Infrastructure as Code for MSE

Components manageable via Terraform/ROS/API/CLI **where supported by product/provider versions**:

- Managed registry/config instances.
- Namespace and group conventions.
- Gateway routes/targets/certificates.
- Governance policies/rules.
- RAM grants, VPC/security group rules.
- Monitoring alarms/dashboards.
- App environment variables holding endpoint/namespace IDs.

### 37.1. Internal Manifest Template

```yaml
# INTERNAL DESIGN MODEL, NOT TERRAFORM/ROS CODE.
environment: production
region: <approved-region>
platform:
  compute: SAE-or-ACK
  registry:
    provider: MSE-managed-Nacos
    engine_version: <tested-engine-version>
    endpoint: <private-managed-endpoint>
    namespace_id: <managed-namespace-id>
  gateway:
    enabled: true
    product: MSE-cloud-native-gateway
    exposure: private-or-approved-public
  governance:
    enabled: true
    coverage: selected-spring-boot-services
    policies:
      - canary
      - rate-protection
security:
  ram_roles: least-privilege
  secrets: approved-secret-manager
  tls: required-where-supported
  audit: enabled
observability:
  owner: commerce-sre
  slo_reference: commerce-api-slo
  logs_retention: approved-policy
```

Use officially documented provider code and resource schemas; do not treat the manifest above as an API payload. Some route/policy types may not yet be supported by Terraform providers, requiring change-managed audited API calls or reviewed console operations.

### 37.2. Preventing Configuration Drift

If engineers edit a gateway rule in the Console while GitOps holds the old version, the next apply may overwrite production canary settings. Establish desired-state authority, readbacks, approval workflows, and drift reconciliation. Commit emergency post-incident changes back into IaC.

## 38. Cost: TCO of Managed Microservices

**Total cost of ownership (TCO)** extends well beyond one MSE instance fee.

| Category | Components |
| --- | --- |
| MSE managed registry/config | Instance/edition/capacity/usage per billing model |
| MSE governance | Service coverage/agents/traffic metrics/quotas per model |
| MSE gateway | Instance/spec/QPS/traffic/certs/invocations per model |
| Compute | ECS, ACK nodes/pods, SAE app resources, EDAS fees |
| Network | ALB/SLB, WAF, cross-AZ/Region transfer, egress |
| Data | RDS/Tair/OSS and transaction/read/write operations |
| Messaging | RocketMQ/SMQ/EventBridge usage |
| Observability | ARMS/SLS/CloudMonitor/log retention/traces |
| Reliability | Backups, test clusters, DR Region, standby capacity |
| People | Upgrades/patching/on-call/incident support |
| Opportunity | Developer time spent building custom discovery/config |

Prices, billing units, free tiers, and quotas depend on Region/edition/time. **Never quote a fixed Alibaba Cloud unit price** without checking current pricing tables.

### 38.1. Myth: "Managed Is Always More Expensive"

Self-hosting Nacos on 3 ECS instances may show a small compute bill, yet must factor in:

- Distributed configuration database backend.
- Backup/restore testing.
- Upgrades/CVEs and compatibility testing.
- 24/7 on-call and recovery time.
- Networking/SLB/TLS/cert rotation.
- Headroom capacity to survive a Zone outage.
- Outage risk and downtime cost.

With a small team and high SLOs, managed can reduce total cost. With specialized workloads and a deep platform team, self-hosted can be more efficient; build a quantitative model.

### 38.2. Myth: "Enabling Every Managed Feature Saves Operational Effort"

A system running:

```text
ALB + API Gateway + MSE Gateway
MSE Governance + Resilience4j + Service Mesh
ACK + SAE parallel deployments
ARMS + SLS + self-host observability
```

suffers from **overlapping features, double billing, and blurred ownership**. Keep only layers with distinct responsibilities and avoid multiple consoles controlling retries/canary/rate limits.

## 39. Illustrative TCO Example

Consider two options for a group of 20 Spring Boot services. Figures below are **hypothetical practice units**, not Alibaba Cloud pricing:

| Item | Self-hosted Nacos | Managed MSE |
| --- | ---: | ---: |
| Compute + registry storage / managed registry | 100 units/month | 180 units/month |
| Related networking/backups/logs | 40 | 25 |
| Estimated engineering/on-call | 160 | 70 |
| Total allocated | 300 | 275 |

Under these assumptions, managed comes out **25 units/month** lower despite higher registry resource fees. Still, these numbers exclude outage risk, lock-in, and optional gateway/governance features priced separately. With strong team automation and steady workloads, the model could invert.

### 39.1. Proper Cost Allocation

- Do not bill the full cost of a shared MSE instance separately to every service and double-count it.
- Allocate shared gateway costs transparently by requests/throughput/owner or policy.
- High-cardinality logging/tracing from one team can inflate costs substantially.
- Cost per successful request should include retries/failed traffic when analyzing efficiency.
- Control-plane outages affect availability; factor incident cost into evaluations.

## 40. Production Sizing Exercise

A hypothetical environment:

```text
Services:                     40
Instances per service:        6 average, 20 peak
Average RPS per service:      120
Peak external gateway RPS:   5,000
Nacos configuration Data IDs: 180
Concurrent config watchers:  500+
Target availability:         business-approved SLO
```

Calculate:

```text
Average registered instances = 40 × 6  = 240
Peak registered instances    = 40 × 20 = 800
Aggregate service RPS        = 40 × 120 = 4,800
```

**4,800 aggregate service RPS** does not equal 4,800 gateway RPS because one external request can fan out into multiple internal calls. Likewise, peak external gateway RPS of 5,000 is a separate dimension; never use average aggregate RPS to pick a gateway SKU.

### 40.1. Sizing Checklist

1. Nacos engine capacity/instance counts, watchers, and update rates.
2. API ingress p95, RPS, request bytes, concurrent connections.
3. Service-to-service call fan-out and retry amplification.
4. Gateway/TLS overhead and WAF/ALB layers.
5. JVM heap/GC/agent instrumentation overhead.
6. Autoscale startup registration storms.
7. MSE edition quotas and VPC/networking limits.
8. Cross-AZ/Region target reachability.
9. Cost headroom, campaign/holiday peak loads, and DR.
10. Benchmark on the real architecture against SLOs, not just `/health`.

## 41. Pre-Migration Checklist for Managed MSE

- [ ] Inventory Nacos/Eureka/K8s discovery clients/versions.
- [ ] Confirm product/edition/Region/engine compatibility.
- [ ] Record service names, groups, namespaces, and Data IDs.
- [ ] Export and checksum configs, flagging secrets so they are not copied carelessly.
- [ ] Map namespace display names to new namespace IDs.
- [ ] Verify VPC routing/private endpoint reachability.
- [ ] Set up least-privilege RAM/Nacos auth/ACLs.
- [ ] Test staging service registration/unregistration and discovery.
- [ ] Test canary app startup/config refresh behavior.
- [ ] Test old/new discovery overlap and split-brain prevention.
- [ ] Test cross-service calls over Feign/Dubbo/Gateway.
- [ ] Test gateway routes/headers/auth and non-idempotent POST safety.
- [ ] Test governance agent/JDK compatibility if applicable.
- [ ] Measure p95, 5xx, registration latency, and cache staleness.
- [ ] Configure CloudMonitor/ARMS/SLS ownership and alerting.
- [ ] Verify backup/restore or provider recovery plans and RPO/RTO assumptions.
- [ ] Canary production rollout, keeping known-good configs and client switchback ready.
- [ ] Retire old registry only after stabilization, audits, and freeze windows.
- [ ] Clean up without deleting configs/service resources still in use.

## 42. Runbook: Service Fails to Register in Nacos

**Symptom:** `order-service` returns `No instances available for inventory-service`.

### 42.1. Initial Checks

1. Verify `spring.application.name` and the service name requested by the caller.
2. Compare registry namespace ID, group, service name, and cluster metadata.
3. Check Nacos endpoint/Region/VPC/port/TLS/auth.
4. Inspect app startup logs and registration exceptions without logging credentials.
5. Check instance readiness, heartbeat, and healthy status.
6. Verify the caller has permission to subscribe/discover.
7. Check whether traffic policies filter out all instances (canary tag mismatch).
8. Check instance counts per Zone and rollout timing.

### 42.2. Root-Cause Remediation

- If namespace/group is wrong: fix approved config and restart/refresh as needed.
- If the app fails to register: check client version, auth, network, and startup.
- If registry shows healthy yet instances are unreachable: check IP/port/security groups/readiness.
- If MSE control plane has an outage: rely on client cached endpoints per policy and pause autoscaling/rollouts until recovered.
- If a canary rule is too strict: disable the policy per change runbook instead of exposing all traffic unintentionally.

### 42.3. Confirming Recovery

Do not just wait for the MSE Console to show the instance. Send synthetic requests through **an actual caller**, verifying HTTP responses, business results, latency, and errors. Record the incident timeline and add regression tests.

## 43. Runbook: Centralized Config Causes Widespread Failures

For example, `payment.timeout-ms=50` is accidentally published to production, spiking p95/5xx.

1. Identify Data ID/group/namespace/version and the change actor.
2. Diff the new revision against last-known-good and capture audit/hash.
3. Identify which services/instances received the update.
4. Where supported, roll back the config revision via Nacos/MSE mechanisms.
5. If the config only takes effect at startup, run a controlled rolling restart; do not assume config rollback alone suffices.
6. Inspect downstream systems (RDS, payment providers) and retry storms.
7. Pause automation that might re-publish the bad config.
8. Check old/new code compatibility across canary and prod.
9. Confirm p95, 5xx, and business success rates return to baseline.
10. Write a postmortem and add schema validation/min/max constraints.

**Lesson:** A config center speeds up releases while widening the blast radius of bad configs. A managed service cannot know what `payment.timeout-ms` value is valid for your business.

## 44. Runbook: Canary Routing or Gateway Policy Causes Incident

### 44.1. Triage

- Gateway returns 404: route/path rewrite mismatch.
- Gateway returns 401/403: auth policy/credential/token audience mismatch.
- Gateway returns 429: unexpected rate limiting.
- Gateway returns 502/503: backend instance unreachable/unhealthy.
- Only canary fails: version/metadata/DB compatibility issue.
- Request flow leaks out of canary: tag/context propagation lost.
- Redirect/rewrite loop: conflicting routes.

### 44.2. Recovery

1. Record route/rule/policy version, change ID, affected cohort, and timestamp.
2. Compare stable vs. canary p95/5xx and customer impact.
3. On SLO breach, disable/roll back the offending rule via approved controls.
4. Check gateway config convergence and upstream health.
5. Never open a public bypass path while troubleshooting.
6. Verify tenant authorization remains enforced after rollback.
7. Confirm non-idempotent requests were not retried/mirrored multiple times.
8. Document root cause and add regression tests for routes/headers/policies.

## 45. Runbook: MSE Endpoint or Zone Outage

### 45.1. Symptoms

- Nacos clients reconnect repeatedly; registrations vanish or fail to update.
- Config fetch/watch timeouts.
- Gateway upstream service resolution errors.
- Multiple services return 5xx while RDS remains healthy.
- Auth/token or DNS failures can mimic an endpoint outage.

### 45.2. Analysis

1. Check service status/incident metrics by Region/endpoint if available.
2. Verify network/DNS/VPC routing/SGs and credentials before blaming the provider.
3. Check client cached instance/config behavior per SDK.
4. Determine whether running apps retain a usable last-known-good state.
5. Pause rollouts/scaling operations that worsen registration storms where sensible.
6. Ensure traffic is not shifted entirely into a degraded Zone.
7. Escalate via cloud provider support and internal on-call.
8. Monitor business SLOs, not just console health indicators.

### 45.3. Recovery and Review

After service restoration, check:

- Registry instance counts/health and groups/namespaces.
- Config revision convergence.
- Application bootstrap failures and pods needing restarts.
- Gateway routes and upstream target health.
- Canary policies remain intact.
- Traces/metrics, retries, and business data consistency.

**Do not assume "failing over to another Region" is one click.** You need MSE resources/configs/credentials/namespaces in the DR Region, app/DB connectivity, and tested failover/reconciliation procedures.

## 46. DR and Multi-Region for the Microservices Control Plane

Components requiring independent recovery:

| Component | Required in DR Plan |
| --- | --- |
| Managed Nacos | Namespace/group/Data ID backups, service registration lifecycle, endpoints |
| Gateway | Routes/targets/auth/certs, private/public addresses |
| Governance | Canary/rate/circuit policies, agent compatibility |
| Applications | Images/JARs, Helm/manifests, runtime configs |
| Database | RDS backup/PITR, replication, data consistency |
| Cache | Tair/Redis failover, cache warming |
| Messaging | RocketMQ/EventBridge retention, replay/reconciliation |
| Secrets/IAM | Roles, trust policies, KMS keys, rotation |
| Network | VPC/VSwitch, SG, DNS/ALB, cross-Region routes |
| Observability | Logs/metrics, alerting/on-call, audit retention |

### 46.1. RPO/RTO Apply Beyond the Registry Alone

Microservices may start within 5 minutes, yet if RDS is not restored, payment states are unreconciled, or MQ missed events, the business still misses its RTO. Set RPO/RTO around **end-to-end business workflows** and drill with realistic data states in test environments.

### 46.2. Two-Region Split-Brain

If both Region A and Region B accept writes without designed distributed data consistency, the two systems can process the same order/transaction differently. MSE Nacos in Region A and Region B do not automatically synchronize RDS business data. Control write ownership, idempotency, and logical cutover checkpoints.

### 46.3. DR Drills Without Exposing Data

Use synthetic/masked data, accurate IAM, encrypted backups, and never export secret-bearing configs across Regions in violation of policy. Clean up resources after drills and include DR costs in TCO.

## 47. Managed Microservices SLOs

Sample SLOs by business context:

```yaml
# ILLUSTRATIVE INTERNAL SLO, NOT AN MSE API.
service: commerce-order-api
business_slo:
  order_create_success_ratio: 0.999
  p95_latency_ms: 350
service_discovery_slo:
  resolution_success_ratio: 0.999
  instance_change_propagation_seconds: 30
gateway_slo:
  successful_routed_requests_ratio: 0.999
  target_timeout_budget_ms: 900
configuration_slo:
  unauthorized_change_count: 0
  rollback_recovery_minutes: 10
incident:
  rto_minutes: approved-by-business
  rpo_minutes: approved-by-business
```

These numbers are **hypothetical lesson targets**. Only adopt an SLO when measurement methods, sample windows, business calendars, exclusion policies, and owners are defined.

### 47.1. User-Experience-Driven SLOs

If the registry is 100% healthy while the gateway throws 3% 5xx, users still see errors. Conversely, if the registry drops for 1 minute while clients use cached endpoints and business requests succeed, user-facing availability does not necessarily drop at the same rate. Measure **both component health and business SLIs**—never substitute one for the other.

### 47.2. Error Budgets and Change Management

When the business SLO is 99.9% and recent config releases caused incidents, prioritize reducing change risk, adding rollout gates, testing backup/restore, and resolving duplicate policies before shipping new features. Managed MSE is a tool; it does not replace SRE discipline.

## 48. Common Anti-Patterns

| Anti-pattern | Why It Fails | Better Alternative |
| --- | --- | --- |
| Hardcoding service IPs | Breaks on autoscaling/failover | Logical discovery + proper networking |
| Using Nacos namespace as an auth boundary | Does not enforce access control alone | RAM/Nacos ACLs/VPC |
| Storing plaintext secrets in Nacos config | Leaks via logs/console | Secret Manager/KMS + rotation |
| Querying Nacos on every request | Adds latency/control-plane load | SDK client subscriptions/caching |
| Enabling every governance agent | Overhead/retry conflicts | Clear layer ownership and compatibility |
| Putting all authorization in the gateway | BOLA/IDOR vulnerabilities remain | In-app domain authorization |
| Dual discovery without a migration plan | Split-brain/0 instances | Dependency-aware cutover |
| Assuming config refresh is always safe | Pools/configs have distinct lifecycles | Typed config + canary/rollback |
| Canary by client-editable headers | Policy/cohort bypass | Trusted headers/identities |
| Unlimited retries on POST ReserveInventory | Duplicate side effects | Idempotency + retry budgets |
| Scaling pods when RDS is the bottleneck | Increases connection/IO overload | Protect backend + proper sizing |
| Treating MSE healthy = business healthy | Registry does not verify DB/payment truth | End-to-end SLOs |
| Assuming managed means no DR | Provider/network/auth outages still occur | DR plans + drills |
| Picking the cheapest SKU blindly | Ignores ops/availability/on-call | TCO + SLA + compatibility |
| Using MSE as an event broker | Registry/config is not a queue | RocketMQ/EventBridge/SMQ |

## 49. Lab 1 — Managed Nacos Registry for Two Spring Boot Services

**Environment:** authorized Alibaba Cloud account/Region, lab/test MSE Nacos instance on a supported edition, ECS/ACK/SAE or lab VM with network reachability to the endpoint; **never use production instances or real credentials in this lab**.

### 49.1. Preparation

1. Choose a compatible Spring Boot/Spring Cloud/SCA release train and JDK from the official matrix.
2. Create an MSE registry/config instance in the test environment.
3. Create a test namespace, client identity/ACL, and VPC connectivity.
4. Create `inventory-service` with a read-only `/internal/inventory/ping` endpoint.
5. Create `order-service` with Feign/DiscoveryClient calling `inventory-service`.
6. Add the BOM-aligned Nacos Discovery starter and configure endpoint/namespace via env variables.
7. Deploy two `inventory` replicas with distinct metadata.
8. Verify Nacos Console/service list and caller resolution.
9. Scale `inventory` down to one replica and confirm traffic drain/discovery updates.
10. Test client retry/backoff and startup when the registry is temporarily unreachable in a test adapter.

### 49.2. Illustrative Java Controller

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/internal/inventory")
public class InventoryPingController {
    @GetMapping("/ping")
    public Map<String, String> ping() {
        return Map.of("status", "ok", "service", "inventory-service");
    }
}
```

`/ping` only proves the web endpoint responds; measuring business readiness requires checking domain/DB dependencies per policy. Never expose internal endpoints to the Internet without authentication.

### 49.3. Result Verification

- `order-service` calls inventory by logical name without hardcoding IPs.
- Both inventory replicas appear in the right registry namespace/group.
- After scale-in, the caller stops hitting the removed instance within a reasonable convergence window.
- When Nacos is unavailable, startup/cached discovery behavior is documented and does not bypass security.
- RAM/Nacos identities have scoped permissions only.
- Paid/lab resources are cleaned up after testing.

## 50. Lab 2 — Nacos Configuration and Controlled Rollback

**Objective:** understand Data ID/group/namespace and dynamic config risks.

### 50.1. Sample Configuration

```yaml
# TEST APPLICATION CONFIG DATA, NOT A SECRET.
inventory:
  check:
    enabled: true
    timeout-ms: 800
  reservation:
    max-concurrent: 20
```

1. Create `inventory-service.yaml` in an authorized staging namespace/group.
2. Have the app load the config using the verified SCA/version mechanism.
3. Start the app and log **config revision/hash**, never printing secrets.
4. Change `timeout-ms` from 800 to 500 and verify whether refresh actually takes effect.
5. Test an invalid value (negative) in staging; validation must reject it or the app must fail safely.
6. Test rolling back to the approved version.
7. Check running/canary instances and config drift.
8. Never edit the production Data ID.
9. Record before/after change logs and ownership.
10. Clean up.

### 50.2. Java Typed Validation (Example)

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Max;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "inventory.check")
public record InventoryCheckProperties(
        @Min(100) @Max(10_000) int timeoutMs,
        boolean enabled) { }
```

This example assumes a Spring Boot generation supporting constructor binding on `record` and a Bean Validation provider/`@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. **Whether Nacos refresh rebinds an immutable record depends on the config refresh mechanism**—never assume live updates blindly. Test runtime behavior for your version before deploying.

## 51. Lab 3 — Comparing Kubernetes Service and Nacos Discovery

**Prerequisites:** authorized ACK lab or Kubernetes cluster, plus MSE Nacos lab if needed.

1. Deploy `inventory-service` in ACK namespace `commerce-lab`.
2. Test routing via Kubernetes DNS/Service.
3. Deploy a caller using Nacos service discovery (per client/version).
4. Compare service names, endpoint lists, readiness, and load balancing.
5. Terminate one replica and measure convergence and client errors.
6. Test whether a caller running **outside the cluster** can reach endpoints returned by Nacos.
7. Simulate brief Nacos unreachability and observe cache behavior.
8. Do not judge Nacos faster/slower from a single request; measure p95 across multiple trials.
9. Tabulate cost/operational trade-offs of both options.
10. Select the architecture fitting hybrid vs. Kubernetes-only contexts.

### 51.1. Expected Outcomes

Learners can explain that Kubernetes Service may suffice for K8s-only service discovery, whereas managed Nacos adds value when shared discovery/config and Spring Cloud/Dubbo integration are required. Decisions rest on **architecture + support + SLO**, not "more middleware is better."

## 52. Lab 4 — Gateway Routing and Two-Version Canary

**Prerequisites:** MSE gateway lab/supported edition selected; otherwise describe the architecture and run the exercise transparently on another gateway lab.

1. Deploy `order-service` v1 and v2 into the test environment.
2. Create gateway routes to backends using a supported registry source.
3. Test path/header rewrites and target resolution.
4. Enable canary only for a test cohort carrying a trusted identity or properly signed header.
5. Send synthetic GET requests and track v1/v2 distribution ratios.
6. Send POST requests only with business idempotency/test stubs.
7. Inject a controlled canary fault and verify route rollback.
8. Test 401/403/429/5xx responses and pinpoint which policy layer triggered each.
9. Ensure v2 and v1 remain RDS schema-compatible throughout the overlap window.
10. Clean up unused gateway rules, test endpoints, and certs.

### 52.1. Test Matrix

| Request | Expected Behavior |
| --- | --- |
| GET `/api/orders/test-id` stable cohort | Routed to v1 per policy |
| GET `/api/orders/test-id` canary cohort | Routed to v2 per policy |
| Missing/invalid token | Rejected if route requires auth |
| Untrusted canary header | Cannot bypass policy |
| v2 unhealthy | Fallback/rollback per approved route |
| Incompatible new app schema | Caught before traffic ramp |
| API timeout | Proper error code and no blind write retries |

## 53. Lab 5 — MSE Governance: Rate Limit, Circuit Breaker, and Effectiveness

**Prerequisites:** governance feature/agent matching Spring Cloud version and lab environment, with approved permissions to create rules.

1. Measure baseline inventory API p95/5xx at low traffic.
2. Enable agent/instrumentation per product docs if available.
3. Inspect Java startup/heap/tracing overhead.
4. Apply a single low-threshold rate limit rule in the lab.
5. Send synthetic bursts and verify allowed/rejected counts.
6. Confirm rejected requests carry clear HTTP/business semantics.
7. Simulate dependency timeouts and test circuit breaking if supported.
8. Ensure non-idempotent reservations are never retried without keys.
9. Disable the rule and prove the service returns to baseline.
10. Document overhead and differences between edge limiting vs. service-level limiting.

### 53.1. Outcomes

Do not declare success merely because the Console shows a policy. Evidence includes request metrics, RDS/inventory effects, latency, error rates, and rollback behavior.

## 54. Lab 6 — Migrating Self-Hosted Nacos to Managed MSE

**Never run directly against production.** Create two Nacos endpoints in an authorized lab environment or simulate a legacy endpoint if access is restricted.

### 54.1. Tasks

1. Create sample namespaces/groups/Data IDs on the source.
2. Export configs, compute hashes, and inventory service names.
3. Create the target MSE managed Nacos with its own namespace ID.
4. Import configs via supported paths and verify values/hashes.
5. Test version compatibility and network/TLS/auth.
6. Migrate `inventory-service` alongside its callers in dependency-aware order.
7. Simulate a wrong namespace ID; observe missing instances/config not found.
8. If using dual registries, verify both register/discover paths during overlap; never assume auto-sync.
9. Cut over to the target and measure p95/5xx/registration and config convergence.
10. Roll back to source when failure thresholds trigger, preserving config/data consistency.
11. Confirm no stale instances, orphan registrations, or leftover auth credentials remain.
12. Write a decommission checklist, daily cost record, and cleanup log.

### 54.2. Key Question

If `order-service` has already migrated to MSE while `inventory-service` still lives only on source Nacos, how do you keep service discovery uninterrupted? Learners must design a topology/bridge or tested grouped cutover plan—**not** merely write "change `server-addr`."

## 55. Lab 7 — FinOps and Service Model Selection

Given three hypothetical options:

| Option | Registry/config | Compute | Gateway/governance | Operations |
| --- | --- | --- | --- | --- |
| A | Self-hosted Nacos | ACK | Ingress + self-managed resilience | Platform team owns everything |
| B | MSE managed Nacos | SAE | Selective MSE gateway/governance | Less middleware administration |
| C | K8s Service/ConfigMap | ACK | ALB/Ingress | Less managed middleware if K8s-only |

**Problem assumptions:** 20 Spring Boot services, 100 average instances, 400 peak, 1,500 external RPS, 10,000+ east–west RPS, 99.9% SLO, multiple teams, and some ECS workloads. Numbers are synthetic and do not reflect actual product pricing tiers.

Requirements:

1. Evaluate discovery capabilities for ECS apps under Option C.
2. Compare Spring Boot/SCA compatibility for Option B.
3. Estimate compute, registry, gateway, logging, data services, and on-call/ops costs.
4. Review quotas/HA/DR and data residency.
5. Identify which layer handles auth and tenant authorization.
6. Account for retry amplification and p95 impact when adding gateway/governance.
7. Weight TCO, complexity, security, SLOs, and portability.
8. Pick one option, documenting assumptions and trade-offs.
9. Call out overlapping features to eliminate.
10. Write a migration/canary rollback plan using lab experimental costs.

## 56. Comprehensive Production Checklist

- [ ] Defined workload architecture: ECS, ACK, SAE, EDAS, or hybrid.
- [ ] Distinguished MSE registry/config, microservices governance, and gateway.
- [ ] Avoided confusing SCA libraries with MSE managed services.
- [ ] Verified edition, Region, SKU/quotas, and actual supported features.
- [ ] Locked version compatibility across Boot/Cloud/SCA/Nacos/JDK and clients.
- [ ] Established service inventory, owners, and namespace/group/Data ID conventions.
- [ ] Used actual managed resource Namespace ID, not display name.
- [ ] Enabled Nacos instance/client auth and least-privilege RAM grants.
- [ ] Verified VPC connectivity, endpoints/ports/TLS, and reachable registered IPs.
- [ ] Stored zero plaintext AccessKeys/DB passwords in Nacos config.
- [ ] Added typed validation, review, and rollback to config changes.
- [ ] Tested dynamic refresh semantics per property/framework.
- [ ] Verified readiness/health/graceful drain and startup failure policies.
- [ ] Tested registry cache/staleness and control-plane outage behavior.
- [ ] Avoided running dual registries without bridges/ownership during migration.
- [ ] Preferred K8s Service discovery where sufficient, avoiding pointless Nacos overhead.
- [ ] Verified agent/runtime/framework support if using MSE governance.
- [ ] Defined one clear cross-layer policy map for retries/rate limits/circuit breakers.
- [ ] Added business idempotency keys to non-idempotent operations.
- [ ] Prevented clients from spoofing canary routing tags to bypass auth.
- [ ] Kept stable and canary schemas/data contracts compatible during rollouts.
- [ ] Selected MSE gateway/API Gateway/ALB/Ingress by role without redundant layers.
- [ ] Enforced app tenant/resource authorization beyond gateway auth.
- [ ] Separated public/internal routes and admin endpoints.
- [ ] Assigned owners/runbooks for TLS certificates, secrets, and credential rotation.
- [ ] Avoided stacking service mesh/ASM agents/rules without testing.
- [ ] Covered registry, gateway, app, dependency, and business SLIs in traces/metrics.
- [ ] Measured user-facing request/transaction success in SLOs, not just MSE health.
- [ ] Distinguished gateway vs. backend sources for 429/502/503 errors.
- [ ] Prevented PII/secret leaks in logs and high-cardinality labels in metrics.
- [ ] Configured alerts for Nacos errors, endpoint loss, config drift, and canary regressions.
- [ ] Monitored RDS/cache/queue dependencies alongside service-to-service calls.
- [ ] Maintained incident runbooks for registry failures, bad gateway routes, and bad config pushes.
- [ ] Established DR topology, backup/config exports, and cross-Region reconciliation plans.
- [ ] Tracked MSE resources and policies with IaC/change audits and drift detection.
- [ ] Modeled total costs including MSE, compute, network, observability, DB, and on-call.
- [ ] Load-tested quotas, peak capacity, and retry storms with synthetic traffic.
- [ ] Ran staging tests before upgrading Nacos clients/agents/JDKs.
- [ ] Prepared decommission plans for self-hosted registries/gateways if migrating.
- [ ] Cleaned up all orphan test resources after labs/releases.

## 57. Review Questions

1. How does Alibaba Cloud MSE differ from Spring Cloud Alibaba?
2. What are the three MSE capability groups? Do they share billing/capabilities?
3. How does MSE Nacos Registry differ from MSE Gateway?
4. Can MSE Governance replace Spring Boot application deployment?
5. How do the registry control plane and HTTP data plane differ?
6. What do Nacos service name, instance, and metadata represent?
7. How do Nacos namespace, group, and Data ID differ?
8. Why is a namespace not an automatic security boundary?
9. What happens if a caller receives an endpoint from the registry whose IP is unreachable?
10. When is Kubernetes Service/DNS sufficient instead of Nacos?
11. When should you choose managed Nacos over self-hosted?
12. Can SCA starters connect to self-hosted Nacos, or only MSE?
13. Why must you pin the Boot/Cloud/SCA/Nacos/JDK compatibility matrix?
14. Does dynamic config refresh guarantee every property updates live?
15. Are MSE Governance and the Sentinel library always equivalent?
16. How can header-based canary routing be abused by clients?
17. What conditions are required for full-link gray routing?
18. How does per-QPS rate limiting differ from concurrency limiting?
19. What does a circuit breaker help with, and what failures can misconfiguration cause?
20. Why can retries across gateway, service client, and DB driver trigger a storm?
21. Why is business idempotency needed for `ReserveInventory`?
22. At which layers do MSE Gateway, API Gateway, ALB, and ACK Ingress differ?
23. Can Service Mesh/ASM overlap functionally with MSE Governance?
24. How do SAE, EDAS, ACK, and ECS differ in deployment responsibilities?
25. Why does combining EDAS and MSE require identifying policy owners?
26. Does managed MSE mean no DR or IAM reviews are needed?
27. Why should Registry SKUs not be sized by service count alone?
28. When does a Nacos registration storm occur?
29. How can a wrong config namespace cause a cascading failure?
30. How do you verify real callers after a registry recovers?
31. When migrating Nacos service-by-service, what causes split-brain?
32. When can an old registry be decommissioned?
33. Why is shadow traffic dangerous for `POST /payment`?
34. Can MSE resource metrics be green while business SLOs fail?
35. Which SLOs matter for gateway, service discovery, and business APIs?
36. How do you design config rollbacks after dynamic refresh?
37. Why avoid wildcard RAM policies as a temporary fix?
38. Which items should be included when comparing MSE cost vs. self-hosted TCO?
39. With 40 services and 800 peak instances, what else must be checked beyond instance count?
40. What evidence is sufficient to declare production readiness?

## 58. Capstone Project: Spring Cloud Alibaba Platform with MSE

**Context:** an e-commerce system has 20 Spring Boot apps: 3 legacy apps running on ECS and the rest on ACK. RDS MySQL stores orders; Tair/Redis handles caching; RocketMQ/EventBridge processes events; OSS stores invoices. The team wants to retire self-hosted Nacos and reduce Spring Cloud Gateway operations while maintaining a 99.9% SLO.

### 58.1. Requirements

1. List all services, namespaces, groups, Data IDs, and current SDK/framework versions.
2. Compare two architectures: ACK/K8s-native vs. managed MSE Nacos.
3. Decide how ECS services discover/register Spring services in ACK.
4. Draw the VPC/network path across gateway, services, Nacos, RDS, OSS, and MQ.
5. Design registry namespace/group/identity and config ownership.
6. Produce a Boot/Cloud/SCA/Nacos/JDK release-train compatibility matrix.
7. Describe Spring Boot discovery clients and Feign routing.
8. Propose a config strategy without plaintext DB passwords.
9. Design gateway north–south auth/routing and in-app tenant authorization.
10. Compare MSE Gateway with self-managed Spring Cloud Gateway/ALB.
11. Choose the traffic governance layer for canary/rate limiting/circuit breaking.
12. Explain the retry/idempotency design for `ReserveInventory`.
13. Design v1/v2 canary with DB/schema compatibility.
14. Plan the self-hosted → managed Nacos migration using a dual-discovery bridge or dependency grouping.
15. Build a plan to prevent split-brain when moving callers/callees.
16. Write failure tests for Nacos unavailability and wrong config namespaces.
17. Design dashboards for business SLOs, registry errors, gateway p95/5xx, and RDS.
18. Write an IAM/credential rotation/TLS and audit checklist.
19. Create a DR plan covering MSE, apps, RDS, RocketMQ/EventBridge, and OSS (pick only the messaging service actually used; do not add unnecessary brokers).
20. Estimate managed costs, gateway traffic, compute, logs, and ops TCO.
21. Choose a final architecture and explain why alternatives were rejected.
22. Propose rollout/review/rollback steps and decommission of self-hosted components.

### 58.2. Deliverables

- Architecture diagrams and network/security boundaries.
- Weighted decision matrix covering functionality/compatibility/SLO/cost.
- Sample repository configurations and version matrix.
- Rule ownership and config change approval workflow.
- Service discovery + canary + failure test logs.
- Business/user-facing SLIs, alerts, and runbooks.
- Migration/checkpoint/rollback and DR test results.
- TCO estimate with explicit assumptions, without quoting unverified product prices.

### 58.3. Passing Criteria

A proposal passes when:

- Services can scale/rotate instances without hardcoded IPs.
- Registry/config access and app tenants have proper authorization.
- Spring Cloud Alibaba clients work with the chosen managed Nacos engine.
- Gateway and governance have zero policy conflicts causing retry storms.
- Canary does not break API/DB compatibility and can roll back cleanly.
- Migration phases preserve caller/callee discovery throughout.
- End-to-end SLOs, alerts, and control-plane failure runbooks exist.
- Cost estimates cover managed MSE, compute, networking, observability, and DR.
- Staging/failure test evidence is thorough enough for production review.

## 59. Official Documentation to Cross-Reference

Before real deployment, verify against your **Alibaba Cloud Region, MSE product/edition/engine version, Spring Cloud Alibaba release train, SDK/JDK, and pricing model**:

- **Alibaba Cloud Microservices Engine (MSE) — Overview/Products:** distinguish registry/configuration, governance, and cloud-native gateway.
- **Alibaba Cloud MSE Nacos/Registry & Configuration:** engine versions, namespaces/groups/Data IDs, service discovery, client protocols, authentication, endpoints/ports, and capacity quotas.
- **Alibaba Cloud MSE Microservices Governance:** supported Java/Dubbo/Spring Cloud frameworks, agent delivery, traffic protection, canary/gray releases, metrics, and changes/rollbacks.
- **Alibaba Cloud MSE Cloud-native Gateway:** supported services/protocols, route patterns, auth, TLS, canary, rate limiting, HA, quotas, and billing.
- **Alibaba Cloud Serverless Application Engine (SAE):** Spring Boot deployments, autoscaling, managed service integrations, monitoring, and pricing.
- **Alibaba Cloud Enterprise Distributed Application Service (EDAS):** application management, Spring/Dubbo integrations, governance, and pricing.
- **Alibaba Cloud Container Service for Kubernetes (ACK):** cluster networking, Kubernetes Service/Ingress/Gateway API, readiness, pod lifecycles, HPA, and RAM integration.
- **Alibaba Cloud Application Real-Time Monitoring Service (ARMS), CloudMonitor, Simple Log Service (SLS):** application traces, metrics, dashboards, alerts, and cost/retention.
- **Alibaba Cloud RAM, VPC, KMS/Secrets Manager, WAF/ALB/API Gateway:** least privilege, private networking, TLS, secure secrets, edge access, and routing.
- **Spring Cloud Alibaba official compatibility matrix:** Spring Boot/Spring Cloud/SCA/JDK/Nacos versions, Nacos Config import/bootstrap semantics, and starter artifacts.
- **Nacos official documentation:** registration, client subscriptions, namespaces/groups, configuration refresh, ACL/auth/cluster internals.
- **Spring Framework/Spring Cloud:** OpenFeign, Spring Cloud LoadBalancer, Spring Cloud Gateway, configuration lifecycles, and Resilience4j/Sentinel integrations.
- **Kubernetes official documentation:** Service/DNS, EndpointSlices, readiness/liveness, rollouts/drains, ConfigMaps/Secrets, and network policies.
- **SRE practices:** SLO/error budgets, resilience testing, versioned config management, incident response, and DR exercises.

**Final Principle:** **MSE is a suite of microservices management capabilities, not a synonym for Spring Cloud Alibaba or the compute platform where apps run.** Choose managed Nacos when discovery/config needs and operational burden justify it; adopt governance/gateway when explicit traffic control requirements exist; choose SAE/EDAS/ACK/ECS for compute and operations. Even with managed services, engineering teams remain responsible for **application compatibility, proper IAM/VPC setup, safe config changes, circuit/retry logic that preserves business correctness, measured business SLOs, and verified recovery plans**.
