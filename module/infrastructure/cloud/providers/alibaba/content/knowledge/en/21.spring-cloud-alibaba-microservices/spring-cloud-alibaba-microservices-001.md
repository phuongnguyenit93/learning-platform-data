# The Role of Spring Cloud Alibaba in the Alibaba Cloud Ecosystem

## 1. Context and Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore how to deploy applications on Alibaba Cloud, from VPC, ECS, ACK, OSS, and databases to messaging systems, security, observability, and cost control. When a Spring Boot application evolves from a monolith into multiple services such as **order-service**, **payment-service**, **inventory-service**, and **notification-service**, the development team needs to solve a series of distributed systems problems:

- Services change IP/port when instances scale up or down; how do they call each other?
- How can configuration across multiple environments be updated without hard-coding it in source code?
- How can cascading failures be avoided when payment-service is slow or goes down?
- How can events be published asynchronously instead of making synchronous HTTP calls for everything?
- How can consistency be coordinated when multiple databases/services participate in the same workflow?
- How can services be deployed to ECS/ACK/SAE, monitored, protected, and released with canary deployments?

**Spring Cloud Alibaba (SCA)** is an **open-source** integration suite built on the Spring Boot/Spring Cloud programming model to connect Java applications with distributed solutions such as **Nacos, Sentinel, RocketMQ, Seata**, and other components. In Alibaba Cloud, these components can run self-hosted or connect to **managed** products such as **Microservices Engine (MSE)** and **ApsaraMQ for RocketMQ**, depending on compatibility.

### 1.1. Expected Outcomes

After this lesson, learners can:
1. Explain that SCA is an **application library and integration**, not a standalone server or cloud service.
2. Distinguish **Spring Boot, Spring Cloud, Spring Cloud Alibaba, Nacos, MSE, SAE, ACK** by layer of responsibility.
3. Map **Nacos Discovery/Config, Sentinel, RocketMQ, Seata, SchedulerX** to microservices requirements.
4. Choose between self-hosted Nacos and **MSE managed Nacos**, understanding network, security, and cost constraints.
5. Build a Spring Boot provider/consumer model using Nacos Discovery and **Spring Cloud OpenFeign**.
6. Understand the principle of configuring Nacos via **spring.config.import** on newer branches instead of copying bootstrap.yml from old tutorials.
7. Explain service governance: rate limiting, circuit breaker, timeout, canary, graceful shutdown, and tracing.
8. Choose asynchronous messaging with RocketMQ and handle duplicate messages/idempotency.
9. Distinguish **Seata distributed transaction** from saga/outbox and understand operational costs.
10. Design SCA deployments on **ECS, ACK, SAE** and integrate RDS/PolarDB, Tair/Redis, OSS, ARMS/SLS.
11. Read the **version compatibility matrix** before adding a BOM/starter.
12. Analyze when SCA is appropriate and when plain Spring Boot or a Kubernetes-native stack is sufficient.

**Time Scope:** Guides and documentation links were cross-referenced as of **2026-11-29**. Features and starters/APIs may differ by Spring Cloud Alibaba branch, cloud region, instance edition, and SDK. Application examples in this lesson are **sandbox/architectural illustrations** and do not replace compatibility testing before deployment.

## 2. Proper Definition: What Spring Cloud Alibaba Is, and What It Is Not

### 2.1. Four Layers to Distinguish

| Layer | Role | Examples |
| --- | --- | --- |
| **Spring Boot** | Build Java applications, web APIs, dependency injection, config, Actuator | REST controller, JdbcTemplate, DataSource |
| **Spring Cloud** | Patterns/abstractions for distributed systems: discovery, config, load balancing, HTTP client, gateway | DiscoveryClient, Spring Cloud LoadBalancer, OpenFeign |
| **Spring Cloud Alibaba (SCA)** | Integrates Alibaba ecosystem components into the Spring Cloud model | Nacos Discovery/Config starters, Sentinel, RocketMQ binder, Seata |
| **Alibaba Cloud services** | Provide actual runtime resources and infrastructure management capabilities | MSE Nacos, MSE Governance, ApsaraMQ, ACK, SAE, RDS, ARMS |

**Incorrect:** "Installing spring-cloud-alibaba automatically gives you a Nacos cluster, database, broker, and API gateway." Maven dependencies only bring client/integration libraries into the application; servers/managed services must be deployed/provisioned and configured separately.

**Also incorrect:** "Spring Cloud Alibaba only runs on Alibaba Cloud." Nacos, Sentinel, RocketMQ, and Seata are projects that can operate outside Alibaba Cloud under appropriate conditions. Alibaba Cloud provides **managed/integrated environments** that help reduce operational effort within certain scopes.

### 2.2. Spring Cloud Alibaba Is Not a Full Replacement for Spring Cloud

SCA **supplements and provides implementations** for certain Spring Cloud capabilities; it does not replace:
- Spring Framework/Boot.
- Security, MVC/WebFlux, Spring Data.
- All HTTP clients, caches, or database drivers.
- Kubernetes, container runtime, and ingress.
- CI/CD pipelines, IAM, secrets, testing, or monitoring.

A system can use **OpenFeign + Nacos Discovery**; or Spring Cloud Gateway + Sentinel; or Spring Boot + RocketMQ without using all SCA features.

### 2.3. MSE Is Not Synonymous with SCA

**MSE (Microservices Engine)** is an Alibaba Cloud product providing:
- **Managed registry and configuration center:** Nacos, ZooKeeper, Eureka depending on engine.
- **Microservices Governance:** traffic routing, rate limiting, canary, lossless startup/shutdown within supported scopes.
- **Cloud-native Gateway:** Ingress/gateway/security gateway.
- **Distributed Task Scheduling:** SchedulerX and compatible mechanisms.

SCA consists of **starters/adapters inside the application**; MSE provides **managed operational and governance systems**. You can use the SCA client to connect to MSE Nacos, but installing a starter does not automatically enroll the app in all MSE Governance features. Some MSE governance features can be integrated via **zero-code modification** approaches and connection mechanisms specific to ACK/ACS/ECS/SAE.

## 3. Why Does Microservices Architecture Need an Integration Layer?

A monolithic application typically:
- Calls internal modules via method invocation.
- Uses a single configuration/deployment.
- Uses a single database transaction.
- Logs within a single process.
- Scales the entire application together.

When split into multiple services:
- Each service has a different deployment, replica count, and network address.
- Remote calls have timeouts, partial failures, and retries.
- A single request may traverse gateway, order, payment, inventory, and notification.
- Each service has its own schema/database and release cadence.
- Configuration, secrets, rate limits, and observability must be governed across multiple places.

### 3.1. A Synchronous Call Flow Has Multiple Points of Failure

~~~mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant O as Order Service
    participant P as Payment Service
    participant I as Inventory Service
    U->>G: POST /orders
    G->>O: create order
    O->>P: authorize payment
    P-->>O: authorized
    O->>I: reserve items
    I--xO: timeout
    O-->>G: failed or pending, needs recovery
    G-->>U: response
~~~

Even if each service runs on ACK with multiple Pods, improper retries can:
- Call payment twice.
- Increase connections/threads against an already overloaded downstream service.
- Cause inconsistency when inventory times out while payment succeeded.
- Cause users to wait for a long time.

SCA helps **connect the tools**, but **designing idempotency, business workflows, data ownership, timeouts, and security** remains the responsibility of the architect/developer.

### 3.2. Only Split Services When There Is a Reason

Microservices introduce overhead in networking, CI/CD, operations, tracing, and consistency. For smaller products, a **Spring Boot modular monolith** can carry less risk and cost. Split into services when you have:
- Clear bounded contexts and ownership.
- Actual requirements for independent scaling/deployment.
- Need for failure isolation.
- A team with monitoring/SRE capability and skills to handle data consistency.
- Operational benefits that outweigh complexity costs.

SCA solves **the tooling for microservices**, not proof that microservices are always the best architecture.

## 4. Map of SCA Capabilities and Corresponding Alibaba Cloud Services

| Problem | Component / Integration | Commonly Used Service / Deployment | What SCA Does | What SCA Does Not Do Automatically |
| --- | --- | --- | --- | --- |
| Service registration/discovery | **Nacos Discovery** | Self-hosted Nacos or **MSE Nacos** | Registers and looks up service instances | Does not create VPCs or manage Pods |
| Dynamic configuration | **Nacos Config** | Nacos/MSE Config | Loads Data ID/Group/Namespace, refreshes where supported | Does not replace secret manager and approvals |
| Rate limiting/circuit breaker | **Sentinel** | Open-source Sentinel; optionally **MSE Governance** | Protects resources on the application path | Does not guarantee downstream stays healthy |
| Async messaging | **RocketMQ / Spring Cloud Stream binder** | ApsaraMQ for RocketMQ or self-run RocketMQ; check protocol/SDK | Producer/consumer abstractions | Does not eliminate duplicates or manage DLQ for the app |
| Distributed transaction | **Seata integration** | Seata Server and transactional data sources | Connects global transaction semantics by mode | Does not make all PSP/OSS/message calls atomic automatically |
| Scheduling | **SchedulerX integration/guide** | Managed SchedulerX or scheduling library | Connects job orchestration | Does not guarantee job business exactly-once |
| HTTP service invocation | **Spring Cloud OpenFeign/LoadBalancer** + discovery | Internal service endpoints from Nacos/MSE | Resolves service name, calls API | Does not automatically add proper timeouts/retries/idempotency |
| Gateway/traffic control | **Spring Cloud Gateway/Sentinel** or MSE Gateway | MSE Cloud-native Gateway/ALB/ACK Ingress | Assembles traffic policies across layers | Does not replace all ingress/firewall/WAF layers |
| Distributed observability | Spring Boot Actuator/Micrometer/OpenTelemetry | ARMS, Managed OTel, SLS, CloudMonitor | Provides instrumentation/library hooks | Does not automatically enable and configure all tracing backends |
| Business data | Spring Data/JDBC/dedicated SDKs | RDS/PolarDB, Tair, OSS, MaxCompute | Not SCA's dedicated focus | Does not provision storage resources |

**Note:** **Apache Dubbo** is a **separate** RPC ecosystem that can use Nacos and MSE; do not equate Dubbo with a "mandatory SCA starter." **ARMS, ACK, RDS, OSS** are related products in a cloud architecture, not all of them are SCA modules.

## 5. Reference Architecture on Alibaba Cloud

~~~mermaid
flowchart TD
    USER["Client Web/Mobile"] --> ENTRY["ALB/WAF or MSE Cloud-native Gateway"]
    ENTRY --> ORDER["order-service / Spring Boot + SCA"]
    ENTRY --> CATALOG["catalog-service / Spring Boot + SCA"]
    ORDER --> PAYMENT["payment-service / Spring Boot + SCA"]
    ORDER --> INVENTORY["inventory-service / Spring Boot + SCA"]
    ORDER --> DB["RDS/PolarDB: order database"]
    PAYMENT --> PDB["RDS: payment database"]
    CATALOG --> CACHE["Tair/Redis cache"]
    ORDER --> MQ["ApsaraMQ for RocketMQ"]
    MQ --> NOTIFY["notification-service"]
    ORDER -. "Discovery & Config" .-> NACOS["MSE managed Nacos"]
    PAYMENT -. "Discovery & Config" .-> NACOS
    INVENTORY -. "Discovery & Config" .-> NACOS
    CATALOG -. "Discovery & Config" .-> NACOS
    GOVERN["MSE Governance / Sentinel"] -. "Traffic rules" .-> ORDER
    GOVERN -. "Traffic rules" .-> PAYMENT
    OBS["ARMS + SLS + CloudMonitor"] -. "Metrics / traces / logs" .-> ORDER
    OBS -. "Metrics / traces / logs" .-> PAYMENT
~~~

This is an **illustrative architecture**; there is no single "button" to deploy everything. Dashed lines represent the **control plane** (discovery, config, governance, observability), not business HTTP requests passing through Nacos on every call.

### 5.1. Separating Data Plane and Control Plane

- **Data plane:** inter-service requests, SQL to RDS, messages to RocketMQ, objects to OSS.
- **Control plane:** Nacos service metadata/config, MSE governance rules, deployment/operations.
- **Observability plane:** traces, logs, metrics, alerts.

For example: when order-service calls payment-service, Nacos provides the list of instances/endpoints for Spring Cloud LoadBalancer/HTTP client to choose from; **Nacos does not proxy every HTTP request**. Only when Nacos has an incident might registration/discovery/refresh be affected, depending on client cache and failover config.

### 5.2. Sample Service Structure

~~~text
Alibaba Cloud Account + Region
  VPC / vSwitch / security groups
    ACK cluster or SAE applications
      gateway
      order-service (Spring Boot + Nacos + Feign + Sentinel)
      payment-service (Spring Boot + Nacos + RDS)
      inventory-service (Spring Boot + Nacos + RDS/Tair)
      notification-service (RocketMQ consumer)
    MSE managed Nacos (configuration + registry)
    ApsaraMQ for RocketMQ
    RDS/PolarDB and OSS
    ARMS / Managed OpenTelemetry / SLS
~~~

Environments (**dev/test/staging/prod**) should be separated by account/namespace/cluster/config, IAM, and network policies; **separating Nacos namespaces alone is not enough for security** if services still share production credentials or network paths.

## 6. Nacos Service Discovery: Avoiding Hard-Coded Instance IPs

### 6.1. The Changing Service Instance Problem

When payment-service has three replicas:
- payment-service Pod A: IP1
- payment-service Pod B: IP2
- payment-service Pod C: IP3

After a rolling deployment, IP1 is replaced; if order-service keeps Pod A's URL, requests fail. Nacos Registry stores **service name → list of instances + metadata/health** and updates registrations/removals via client/server mechanisms.

### 6.2. Discovery Flow

~~~mermaid
sequenceDiagram
    participant P as payment-service instance
    participant N as MSE Nacos registry
    participant O as order-service
    participant LB as Spring Cloud LoadBalancer
    P->>N: Register payment-service + instance metadata
    O->>N: Subscribe/lookup payment-service
    N-->>O: Available instances
    O->>LB: Invoke service name payment-service
    LB->>P: HTTP request to selected instance
    P-->>O: HTTP response
~~~

A registry **does not replace**:
- Access control between services.
- mTLS/JWT or internal authentication.
- HTTP timeouts, retries, connection pooling.
- Business idempotency.
- Cross-region routing, VPC peering/VPN/Transit Router when crossing networks.

### 6.3. Service Name, Namespace, Group, Cluster

| Concept | What Is It Used For? | Common Mistakes |
| --- | --- | --- |
| **Service name** | Logical name like payment-service | Using different names in producer/consumer |
| **Namespace ID** | Separates configs/services across environments/tenants in Nacos | Entering display label instead of actual namespace ID |
| **Group** | Logical grouping of services/configs | Assuming Group automatically creates network security |
| **Cluster name** | Groups instances by zone/cluster metadata | Thinking it equals a Kubernetes cluster |
| **Instance metadata** | Zone name, version, labels, weight | Using uncontrolled metadata to bypass auth |

A Nacos namespace is **logical isolation**, not a DB security boundary or an automatic Alibaba Cloud RAM policy. If environments share a Nacos instance, network/role and config permissions are still needed.

### 6.4. Health and Graceful Shutdown

- When a new instance starts up, only register as **ready** when required dependencies are ready.
- When a Pod is about to stop, remove it from receiving requests before closing connections if supported by runtime/gateway mechanisms.
- Spring Boot Actuator Kubernetes liveness/readiness probes must be configured based on **process** state and ability to **serve requests**, not tied directly to every transient registry/network issue.
- Nacos client includes health indicators; SCA 2025.x documentation warns **not to enable Nacos connectivity checks as a Kubernetes liveness probe** because a registry network glitch can trigger mass Pod restarts.

## 7. Nacos Config: Moving Configuration Out of Source Code

Instead of committing environment-specific values into the JAR:
- Feature flags.
- Thresholds for payment retries or inventory reservations.
- URLs of service dependencies.
- Pool sizes (when software supports refresh).
- Log levels and business switches.
- Batch job limits and SLAs.

Nacos enables management by **Data ID + Group + Namespace**. Example configuration:
- Namespace: **sandbox-namespace-id** (actual ID obtained from MSE Console).
- Group: **ORDER_SERVICE**.
- Data ID: **order-service.yaml**.
- Content: non-sensitive timeouts/feature flags.

### 7.1. Data ID and Group

~~~yaml
# Nacos server: Data ID=order-service.yaml, Group=ORDER_SERVICE.
# This is the CONTENT of the config entry, not application.yml inside the JAR.
app:
  checkout:
    allow-coupons: true
    max-items: 20
    payment-timeout-ms: 2500
~~~

If runtime behavior changes are needed, classes using the configuration must be designed for refresh; do not assume every bean and connection pool reloads automatically when Nacos publishes a new config.

### 7.2. Change Management Is Required

A single config change can impact 200 Pods simultaneously. Therefore:
1. Validate config schema/valid ranges.
2. Separate environments/namespaces.
3. Require change approval and record audits.
4. Roll out canary/gray where supported.
5. Monitor error rate/latency.
6. Have a way to roll back to the previous config version.
7. Do not place secrets in plaintext config when KMS/Secret Manager is more appropriate.

### 7.3. Key Point of the 2025.x Branch

According to official SCA documentation:
- Starting from the **2025.0.x** branch, Nacos should be configured using **spring.config.import**.
- The **2025.1.x** branch **no longer supports the legacy bootstrap.yml/bootstrap.properties mechanism** to connect to Nacos Config.
- When the Nacos Config starter is present without a nacos entry in spring.config.import, the application may report **The spring.config.import property is missing a nacos: entry**.
- Use **optional:nacos:** for non-mandatory configuration; use **nacos:** if startup should fail fast when critical config cannot be loaded.

**Do not copy Spring Cloud Greenwich/Hoxton + bootstrap.yml tutorials into Spring Boot 4/SCA 2025.1.0.0 and expect it to work properly.**

## 8. MSE Managed Nacos: Reducing Operational Burden

Alibaba Cloud **MSE Registry & Configuration Center** provides Nacos as a managed service. Spring Cloud Alibaba applications use the endpoint provided by MSE Console instead of operating a Nacos cluster themselves.

### 8.1. Self-Hosted vs. Managed

| Criterion | Self-hosted Nacos | MSE managed Nacos |
| --- | --- | --- |
| Server deployment | Team provisions ECS/ACK, Nacos, and storage | Alibaba Cloud manages the service |
| Upgrade/patch | Operated by the team | Managed operation by edition/maintenance |
| Monitoring/backup | Self-integrated | Managed tooling according to tier capabilities |
| Network/VPC | Self-built routing/SG/Ingress | Endpoint/VPC region provided by instance |
| HA | Self-designed cluster/failover | SLA/HA depends on edition/SKU |
| Client API | Nacos SDK / SCA starters | Nacos SDK / SCA, verify engine version |
| Cost | ECS/ACK + storage + operational effort | Instance/service bill + network and related fees |
| Change management | Self-built console/workflow | MSE console + RAM policies/feature flags |

**MSE is not free by default**, and "managed" does not mean the application can skip fallback/health/error handling.

### 8.2. Connection Workflow

1. Choose the region and VPC of the ECS/ACK/SAE apps.
2. Create an MSE Nacos instance matching capacity/HA requirements.
3. Create namespace/Group and service config.
4. Enable appropriate client authentication **before granting app permissions**.
5. Obtain the **VPC endpoint** from the Console; do not guess the hostname.
6. Grant least-privilege RAM policies/roles and supported secrets/STS mechanisms.
7. Configure SCA Nacos Discovery and Nacos Config in application.yml.
8. Deploy provider and verify registration in the MSE service list.
9. Deploy consumer and verify service discovery and traffic.
10. Test stop/restart, link jitter, expired credentials, failover, and audit.
11. Enable alerts for instance health, client errors, and config drift.
12. Record versions and behavior when upgrading Nacos 2.x→3.x.

### 8.3. Warning About Examples in Legacy Documentation

An **MSE Nacos service registry** guide updated in 2026 still uses **Spring Boot 2.1.4 + Spring Cloud Greenwich + SCA 2.1.1.RELEASE** in its example to illustrate connectivity. That example **is not the recommended stack for new projects in 2026**. Take the **endpoint/network flow** from MSE docs and take the **Maven compatibility matrix** from the SCA 2025.x release page.

### 8.4. Nacos Security per MSE 08/2026 Docs

MSE Nacos authentication has two paths:
- **Console authorization:** RAM users administering the MSE instance.
- **Client authentication:** Nacos SDK/SCA accessing registry/config via credentials/roles and switches such as **ConfigAuthEnabled/NamingAuthEnabled** depending on edition.

Documentation warns that on some Nacos engines **authentication is disabled by default**; **do not treat a private VPC alone as sufficient**. When enabling authentication, provision application identities beforehand to avoid outages. Support for RAM role/AKSK/credential URI and KMS-encrypted configuration is subject to engine version, edition, and client extension conditions; check the actual compatibility matrix.

## 9. Sentinel: Rate Limiting and Cascading Failure Prevention

**Sentinel** integrates into SCA to manage resources at the application layer:
- Flow control / rate limiting.
- Circuit breaking / fallback / degradation.
- System/adaptive protection based on supported signals.
- Access control mechanisms and resource rules depending on module.

### 9.1. Distinguishing Rate Limit, Timeout, and Circuit Breaker

| Mechanism | Goal | Example |
| --- | --- | --- |
| **Rate limit** | Limits requests/resources entering a service | Cap at 500 QPS for an endpoint |
| **Timeout** | Prevents caller from waiting indefinitely | Payment HTTP timeout of 2 seconds |
| **Circuit breaker** | Pauses/reduces calls to a failing dependency | Payment fails repeatedly, temporarily block calls |
| **Bulkhead** | Prevents one dependency from exhausting all threads/connections | Separate pools for payment vs catalog |
| **Retry** | Retries transient failures | Bounded retry on a safe GET |
| **Fallback** | Returns a controlled degraded response | Temporary catalog suggestions, never fake payment success |

Sentinel can participate in rate limiting/circuit breaking, while timeouts, connection pooling, HTTP retries, and retry idempotency also require **Spring Cloud/OpenFeign/client, Spring Boot, and business design**.

### 9.2. Short Example

~~~java
// Illustrates Sentinel annotation; no rule configured yet.
// Requires spring-cloud-starter-alibaba-sentinel and matching SDK/branch.
@RestController
public class CatalogController {
    @GetMapping("/catalog/featured")
    @com.alibaba.csp.sentinel.annotation.SentinelResource("featuredCatalog")
    public List<String> featured() {
        return List.of("BOOK-TEST", "COURSE-TEST");
    }
}
~~~

Placing the annotation does not automatically create a rate limit rule; rules must be defined and the rule source verified (dashboard/Nacos datasource or MSE policy depending on product). If blockHandler/fallback is used, check the method signature and corresponding exception mapping.

### 9.3. Designing Business-Safe Fallbacks

- Catalog temporarily lacks recommendations → can return a cached/default list, marked as degraded.
- Read-only order status → can return the latest status with a timestamp.
- Payment/settlement → should **not** return "paid" when a dependency fails, without authoritative confirmation.
- Inventory reservation → do not fake success; return pending/retry/circuit open per contract.

A fallback that misleads the user into thinking payment succeeded can be more dangerous than returning a controlled error.

## 10. MSE Microservices Governance and Canary Release

**MSE Microservices Governance** enhances traffic governance for Spring Cloud/Dubbo apps; 2026 docs describe connecting applications from **ACK/ACS** in the same region via the governance center, along with traffic protection/canary/graceful startup-shutdown types. These are **managed service features**, not automatically enabled by every SCA starter.

### 10.1. A Canary Rollout

~~~mermaid
flowchart LR
    CLIENT["User requests"] --> GW["Gateway"]
    GW --> ROUTE["MSE governance routing / tags"]
    ROUTE --> STABLE["order-service v1 stable"]
    ROUTE --> CANARY["order-service v2 canary"]
    STABLE --> OBS["ARMS traces and error rate"]
    CANARY --> OBS
    OBS --> DEC{"SLO met?"}
    DEC -->|Yes| RAMP["Gradually increase v2 traffic"]
    DEC -->|No| ROLLBACK["Rollback rules / deployment"]
~~~

Canary routing can split traffic by headers, labels, callers, or supported feature configurations. However:
- A request may traverse multiple services; **end-to-end route consistency** is needed when testing canary across a call chain.
- Do not use client-supplied arbitrary HTTP headers to bypass access control.
- Database schemas must be compatible while v1/v2 run concurrently.
- Have circuit breakers/rollbacks if error rate, p99, or business invariants degrade.
- MSE traffic rules do not automatically run or roll back database migrations.

### 10.2. Connecting ACK to MSE Governance

Per Alibaba Cloud 06/2026 docs:
1. Have an ACK/ACS cluster in a supported region with MSE governance enabled.
2. Connect application workloads using the method described in MSE Console.
3. Verify agent/sidecar/injection/instrumentation or connection mechanism by version.
4. Ensure policies do not conflict with OSS Sentinel.
5. Verify service list, traces, routing, and traffic protection.
6. Run canary tests in a sandbox first.

**Specific warning:** MSE ACK/ACS integration docs note cases where using OSS Sentinel together with **SentinelFeignAutoConfiguration** can cause governance center connection errors. Do not stack two governance mechanisms and assume compatibility; verify against the supported feature/version matrix.

### 10.3. When to Self-Manage Sentinel vs. Use MSE Governance?

- Choose **code-integrated Sentinel** when you want open-source rules, self-hosting, and application-level behavior control.
- Choose **MSE Governance** when you need a managed control plane, end-to-end canary, traffic routing/dashboards, and less administrative overhead per edition.
- Combining them is possible, but requires verification to avoid double rate limiting, instrumentation conflicts, and hard-to-debug routing.

## 11. RocketMQ: Asynchronous Communication Between Microservices

A common design mistake is making every service call synchronous:
- Order calls Payment, Inventory, Loyalty, Email, and Analytics.
- If Notification merely goes down, the order placement request times out even though the order was already created.
- Chained services create high latency and tight coupling.

**RocketMQ** enables event publishing via publish/subscribe:
1. Order business transaction commits.
2. Outbox/producer publishes **OrderCreated** with a stable business event ID.
3. Inventory, Notification, and Analytics receive the event under separate consumer groups.
4. Consumers process and ACK/retry/DLQ within broker limits.

### 11.1. What Is SCA RocketMQ Integration?

SCA 2025.x docs provide the **spring-cloud-starter-stream-rocketmq** module, binding **Spring Cloud Stream Binder** with RocketMQ. Spring Cloud Stream uses:
- **Binder:** adapter for middleware.
- **Binding:** connects an app function/channel to a destination/topic.
- **Consumer group:** scope for work-sharing/message consumption per broker semantics.
- **Destination:** configured topic/channel name.

Architecture example:

~~~mermaid
flowchart LR
    O["Order service"] --> OUT["Order outbox / producer"]
    OUT --> R["ApsaraMQ for RocketMQ"]
    R --> I["Inventory group"]
    R --> N["Notification group"]
    R --> A["Analytics group"]
    I --> RDS["Inventory database"]
    N --> M["Email/SMS provider adapter"]
    A --> W["Analytics sink"]
~~~

### 11.2. SCA Binder vs. Direct RocketMQ Broker/SDK

| Option | Pros | Things to Check |
| --- | --- | --- |
| **Spring Cloud Stream RocketMQ binder** | Function/binding abstraction in Spring ecosystem | Support for ApsaraMQ RocketMQ version/mode, headers, retries, ordered messages |
| **RocketMQ Java SDK** | Full control over broker semantics/APIs | More boilerplate; must handle ACK/retry directly |
| **RocketMQ Spring Boot starter** | Closer to Spring programming than low-level SDK | Separate release train/version; do not confuse with SCA starter |
| **EventBridge** | Routing across multiple sources/targets, SaaS/cloud events | Does not have the exact same delivery semantics as RocketMQ by default |

**ApsaraMQ for RocketMQ 4.x/5.x** differs in endpoints, access credentials, push/simple consumer SDKs, and message types. Do not assume an open-source starter connects to all instance/message types with the same config; read the matrix from **ApsaraMQ** and the chosen SCA release.

### 11.3. Idempotent Consumers Remain Mandatory

RocketMQ redelivers messages upon ACK loss, retries, and process crashes. An OrderCreated event delivered twice must not:
- Deduct inventory twice.
- Generate two discount coupons.
- Send two charge requests.
- Write duplicate ledger entries.

A typical design:
- Messages carry a stable **eventId + aggregateId**.
- Consumer maintains processed_events/inbox with a unique constraint in the **same RDS transaction** as the business effect.
- **ACK only after COMMIT**.
- When retries exhaust, DLQ has an owner and controlled redrive.
- Producer uses transactional outbox or producer transaction mechanisms depending on version.

**Spring Cloud Stream does not automatically enlist an RDS transaction into broker ACK**, nor does it make external HTTP calls idempotent automatically.

### 11.4. When to Choose Synchronous vs. Asynchronous?

| Use Case | Recommendation |
| --- | --- |
| User needs immediate response with current price | Synchronous HTTP/gRPC to catalog/pricing, with timeout/cache |
| Order confirmation email | Async event, notification worker |
| Calculating loyalty points after payment | Async event with business unique key |
| Authorize payment before returning result | Usually requires synchronous orchestration or clear pending state |
| Updating search index | Async event + version/idempotency |
| Sending reports/analytics | Async pipeline with backpressure and DLQ |

Choose based on **consistency, latency, and business contract**, not just because RocketMQ is available.

## 12. Seata: The Distributed Transaction Problem

In a monolith using one RDS transaction, multiple SQL statements can roll back together. With microservices owning separate databases, Order, Inventory, and Account do not belong to **one JDBC transaction**.

**Seata** is a system supporting distributed transactions. Spring Cloud Alibaba provides a starter integrating Seata according to compatible branches.

### 12.1. Concepts

- **TM (Transaction Manager):** defines/coordinates the global transaction.
- **TC (Transaction Coordinator):** tracks global/branch transactions, typically Seata Server.
- **RM (Resource Manager):** resource/database participating in a branch.
- **XID:** global transaction identifier propagated via request context.

### 12.2. Modes to Distinguish

| Mode | High-Level Mechanism | Considerations |
| --- | --- | --- |
| **AT** | Seata manages branch transactions/undo logs, typically based on compatible SQL DBs | Locking, undo_log, supported datasource/SQL forms |
| **TCC** | Business Try/Confirm/Cancel | More code, idempotency, and timeout compensation |
| **Saga** | Long-running steps + compensating actions | No instant database rollback across all steps |
| **XA** | Based on resource-supported two-phase commit | Engine limits, locking, availability, and latency |

Do not assume "having @GlobalTransactional automatically rolls back payment providers, OSS files, RocketMQ messages, and arbitrary SQL." Transaction boundaries lie in **datasource/connector/branch integration** and the actual mode.

### 12.3. Architectural Example

~~~mermaid
flowchart LR
    API["Checkout"] --> ORDER["Order service"]
    ORDER --> SEATA["Seata TC"]
    ORDER --> ODB["RDS orders"]
    ORDER --> INV["Inventory service"]
    INV --> IDB["RDS inventory"]
    SEATA -. "Global TX / branch coordination" .-> ODB
    SEATA -. "Global TX / branch coordination" .-> IDB
~~~

If using AT:
- Requires operated Seata Server/control plane.
- Requires database/schema/undo_log and supported SQL/transaction patterns.
- Can introduce lock contention and recovery complexity.
- Carries risk when network partitions or branch rollbacks fail.
- Needs metrics for global transaction duration and pending branches.

### 12.4. Seata, Saga, and Outbox Are Not One-Size-Fits-All

- **Seata** fits supported data sources/operations where transactions need coordination.
- **Saga** fits long-running workflows like booking/payment/shipping with business compensation steps.
- **Outbox + event consumers** fit eventual consistency and async operations.
- **A single DB/shared transaction** is sometimes simpler and safer than prematurely splitting services.

Mode selection must be based on latency SLO, domain invariants, compensation mechanisms, operation count, and operational capability.

## 13. SchedulerX and Scheduled Jobs in Distributed Systems

A Spring Boot app can use **@Scheduled** to run jobs. If deployed across three Pods on ACK and each Pod runs @Scheduled independently, a job can execute **three times** unless coordinated.

### 13.1. Role of SchedulerX

MSE/Alibaba Cloud provides **SchedulerX** to manage schedules, failover, monitoring, and job distribution. SCA 2025.x docs include a scheduling chapter with managed SchedulerX and an alternative example using **ShedLock** on a database.

| Option | Benefits | Limitations |
| --- | --- | --- |
| Plain @Scheduled | Easy to write, no external coordinator needed | Runs on every instance, prone to double execution |
| @Scheduled + ShedLock | Coordination via DB lock in certain scenarios | Lock expiry, DB outage, still needs business idempotency protection |
| Managed SchedulerX | Distributed job management, monitoring/retry per edition | Fees/quotas, SDK/runtime support, permission setup needed |
| Kubernetes CronJob | Good for batch/job containers | Does not replace all distributed task orchestration patterns |

### 13.2. Job Running Once Does Not Mean Effect Happens Only Once

When the scheduler grants a lease to worker A, A writes to RDS and crashes before updating job status; worker B may run again. When creating invoices/payments, **business idempotency keys and atomic state are still required**.

### 13.3. When to Use?

- Distributed batch computations requiring monitoring.
- Jobs with retry/backoff and clear ownership.
- Regional schedules and holiday calendars.
- Need to decouple jobs from the HTTP service lifecycle.
- Wanting to prevent @Scheduled from running on every Pod simultaneously without a coordinator.

## 14. Gateway and System Entry Points

Spring Cloud Alibaba **does not mandate a single gateway**. Choice depends on where it is deployed:

| Layer | Examples | Role |
| --- | --- | --- |
| Internet/Edge | CDN/WAF/DNS/ALB | TLS termination, WAF/edge routing |
| Managed API ingress | **MSE Cloud-native Gateway** | Ingress/API routing, authentication/traffic policies by feature |
| Spring application gateway | **Spring Cloud Gateway** | Custom routing/filters in Java/Spring |
| Kubernetes ingress | ACK Ingress/Gateway API by controller | Routes from cluster into services |
| Service-to-service | Nacos Discovery + LoadBalancer/Feign or service mesh | Internal resolution/routing |

### 14.1. A Gateway Does Not Replace All Security Layers

- Gateway user/tenant authentication does not make backend databases secure if services accept requests bypassing the gateway.
- Internal calls need authorization, network controls, and input validation.
- MSE Gateway/Spring Gateway handle version routing/canary, while rate limiting and mTLS have different scopes.
- Combining **ALB/MSE Gateway** can overlap costs/routes; design clear entry points and avoid unnecessary extra proxies.
- Do not expose direct public ports of individual microservices just because a gateway exists.

### 14.2. Gateway Allows Swapping Implementations

SCA fits the Spring Cloud model, yet you can:
- Use Spring Cloud Gateway in code.
- Use MSE Gateway to reduce operations.
- Use ACK Ingress for simple endpoints.
- Use a service mesh for polyglot traffic, though it adds control/data plane overhead.

"Spring Cloud Alibaba" does not force adopting every Alibaba Cloud middleware product.

## 15. Where Microservices Run: ECS, ACK, SAE—Not SCA's Responsibility

| Platform | Execution Model | When Suitable | Cost / Management Effort |
| --- | --- | --- | --- |
| **ECS** | VMs, self-operated JAR/service or containers | Small/legacy environments needing host control | Manage OS, capacity, scaling, and deployment |
| **ACK** | Managed Kubernetes control plane and workloads | Many services, GitOps/Helm, autoscaling, ingress | Manage cluster/nodes/workloads, storage/network |
| **ACK Serverless/ACS** | Kubernetes semantics and serverless compute per product | Reduce worker node management for suitable workloads | Feature limits and billing model by SKU |
| **SAE (Serverless App Engine)** | Managed deployment of JAR/WAR/images | Want to run Spring Cloud with less infrastructure | Need to understand registry/integration/elasticity and limits |
| **Function Compute** | Event-driven functions | Short tasks, async triggers | Cold starts/timeouts/state/connection constraints |

**SCA does not deploy Pods or create ECS VMs for you.** It provides integrations at **application runtime**; deployment is handled by ACK/ECS/SAE and CI/CD.

### 15.1. ACK and the Existence of Kubernetes Service Discovery

Kubernetes already has **Service + DNS**. Is adding Nacos strictly necessary?

Not always. Considerations:
- If you only have a few services inside a single Kubernetes cluster, Kubernetes DNS/Service may suffice for discovery.
- If using **Nacos Config** and multiple apps outside Kubernetes (ECS/SAE), Nacos Registry can provide a shared naming layer.
- If you need dynamic Nacos metadata/group/routing, it brings distinct value.
- If already using a service mesh, determine which discovery and routing path is authoritative; avoid two inconsistent routing sources.
- In some architectures, Kubernetes DNS serves in-cluster traffic while Nacos handles migration/legacy cross-platform needs, though boundaries must be documented clearly.

### 15.2. SAE Support for Spring Cloud

**SAE 2026** documentation describes hosting Spring Cloud/Dubbo applications, integrating service registries with Nacos Discovery capabilities and application management. SAE guides may require changing registry configs or using the registry provided by SAE.

**Do not assume SAE automatically connects to every MSE Nacos instance** or requires building a new Nacos; choose a supported mode and check responsibility boundaries between the SAE registry and MSE.

### 15.3. ECS and Networking

When running JARs on ECS:
- Select VPC/vSwitch/SG on the same network as MSE Nacos/ApsaraMQ/RDS or with permitted connectivity.
- Supply app credentials via RAM roles/secrets, not inside the JAR.
- Use systemd/container supervisor, graceful shutdown, and readiness probes.
- Verify DNS, outbound firewall, routes, and correct ports.
- Separate public ingress from internal service endpoints.

## 16. Data Services and Cloud Services Outside SCA

SCA does not replace Spring Data JDBC/JPA or Alibaba Cloud SDKs. Examples:

| Need | Alibaba Cloud Service | Java Integration Approach |
| --- | --- | --- |
| OLTP | ApsaraDB RDS/PolarDB | JDBC, Spring Data, transaction manager |
| Cache/session | Tair/Redis | Spring Data Redis/Redis client |
| Object storage | OSS | Alibaba Cloud OSS SDK, signed URLs, RAM roles |
| Search/analytics | OpenSearch, Elasticsearch, MaxCompute, Hologres | Dedicated SDK/JDBC/query connector |
| Async events | RocketMQ/EventBridge/SMQ | SCA binder or service-specific SDK |
| Secret storage | KMS/Secrets Manager | SDK/agent/env secret injection by support |
| Identity | RAM/STS | Roles and temporary credentials |
| Container hosting | ACK | Kubernetes manifests/Helm |
| Microservice runtime | SAE | Managed deployment/service management |
| Observability | ARMS/SLS/CloudMonitor | OpenTelemetry/Micrometer/agent/SDK |

### 16.1. Why You Should Not Look for an "SCA Starter for Every Product"

- There may be no official starter for a cloud service.
- There may be legacy starters incompatible with Spring Boot 4.
- Using a well-maintained cloud SDK can be simpler than an adapter.
- The Spring Cloud Alibaba BOM only manages **a subset of dependencies** within the project scope; it does not pin all Alibaba Cloud SDKs.

### 16.2. Data Consistency Across Services

A checkout flow might write:
- Order to RDS.
- Inventory reservation to another RDS.
- Payment to an external provider.
- Invoice to OSS.
- OrderCreated to RocketMQ.

There is **no** SCA switch that turns all five effects into one ACID transaction. Design using saga/outbox, idempotent operations, compensating actions, reconciliation, and proper retention.

## 17. Security When Connecting SCA to Alibaba Cloud

### 17.1. Security Layers

| Layer | Goal | Tools / Configuration |
| --- | --- | --- |
| VPC/SG/NetworkPolicy | Allow only required workloads to connect | Private endpoints, vSwitch, deny-by-default |
| RAM/STS | Permissions for cloud APIs and managed services | Per-service role, short-lived credentials |
| Nacos access control | Who can read/write configs and register services | MSE Nacos client auth, namespace/group/dataID grants |
| Config encryption | Protect secrets/credentials | MSE KMS-integrated encryption or Secrets Manager |
| App authentication | Authenticate caller/tenant | OAuth2/JWT, mTLS per boundary |
| App authorization | Who can call APIs/read business data | Spring Security, policies, RBAC/ABAC |
| Broker ACL | Who can publish/subscribe topics | ApsaraMQ policy/credentials |
| Database privileges | Limit tables/schemas/actions | RDS users/grants and audit |
| Telemetry privacy | Avoid leaking secrets/PII into logs/traces | Redaction, sampling, retention |

### 17.2. Nacos Default Warning

**MSE Nacos authentication 08/2026** documentation states that on the described engines/editions, client authentication may be **disabled by default** and must be enabled via **ConfigAuthEnabled/NamingAuthEnabled**. Therefore:
1. Check auth status on the actual instance.
2. Prepare app credentials/RAM roles before enabling.
3. Enable and test in a sandbox.
4. Grant least privilege to namespaces/groups/services/dataIDs.
5. Migrate apps sequentially to avoid simultaneous registration loss.
6. Revoke long-lived test AccessKeys.

### 17.3. Do Not Put Secrets in Plaintext Nacos Config

MSE supports encrypting Nacos config via **KMS** depending on edition/version: 09/2026 docs mention Developer/Professional/Serverless editions and properly configured KMS instances. However:
- Encryption at rest does not mean users/apps with read access to the config cannot see plaintext.
- KMS modes have client extension and key permission requirements.
- Prefer **RAM role + Secret Manager** when credential rotation/short lifetimes matter.
- Do not log full config responses or imported values containing secrets.
- Do not put AccessKeys directly into Git/application.yml.

### 17.4. Managing Trust Boundaries

- Gateway auth does not replace service-level authorization.
- Nacos registry is not a security policy engine for business requests.
- Kubernetes namespaces do not automatically block all network traffic.
- Sharing a Nacos namespace does not mean tenant data is isolated.
- Broker messageId/eventId does not replace event signatures/authentication.
- A service account allowed to read OSS is not automatically granted SELECT on RDS.

## 18. Observability: ARMS, SLS, CloudMonitor, and OpenTelemetry

When a request traverses 4 services, you need **end-to-end tracing** and metrics for each dependency.

### 18.1. Three Foundational Signals

- **Metrics:** request rate, error rate, p50/p95/p99 latency, CPU/memory, DB pool, broker lag.
- **Traces:** spans across gateway → order → payment → inventory, with traceId/correlationId.
- **Logs:** JSON/structured, service, environment, deployment version, event id (without secrets).

### 18.2. Alibaba Cloud Services

- **ARMS Application Monitoring:** APM and diagnostics for Java, with agent/integration.
- **Managed Service for OpenTelemetry:** trace ingestion/analysis by product and billing.
- **Simple Log Service (SLS):** log collection/query/alerts.
- **CloudMonitor:** cloud service metrics/alarms.
- **MSE Governance/MSE Gateway monitoring:** traffic policies and service visibility per edition.

**A Spring Cloud Alibaba dependency does not automatically enable ARMS monitoring for an application.** You need the agent/SDK, sampling/exporter configuration, and cloud resource permissions.

### 18.3. Example SLOs

A project sets illustrative targets:
- Checkout p95 **under 400 ms** under normal test payment provider conditions.
- API 5xx rate **under 0.1%** over the SLO window.
- Message backlog age p95 **under 30 seconds**.
- Zero duplicate payment effects per business key.
- Config change rollback in **under 10 minutes** during an incident.

These thresholds are **hypothetical targets**, not SLAs promised by Alibaba Cloud.

### 18.4. Nacos Health Checks and Kubernetes Probes

SCA 2025.x docs note that Nacos discovery/config health indicators are **disabled by default** and warn when enabling them:
- If a Pod **liveness probe** uses the entire `/actuator/health`, a Nacos disruption can cause multiple Pods to restart, creating a cascading failure.
- Liveness should reflect whether the process is alive; readiness should reflect ability to serve according to business requirements.
- Only include registry connectivity in readiness after evaluating failover/cache semantics; do not default dependent health DOWN = kill process.

### 18.5. Observability Must Include Client-Side SLOs

A service measuring 50 ms internally while the caller sees 2 seconds can be caused by DNS, connection pool, gateway, retries, or client deserialization. Add **end-to-end tracing** and run multi-hop tests under concurrent load.

## 19. Version Compatibility: What to Check Before Coding

Spring Cloud Alibaba uses version trains tied to **Spring Boot and Spring Cloud**. Do not pick an SCA starter by simply taking the latest version without checking the BOM.

According to **Spring Cloud Alibaba Release Notes 2025.x**, published lines include:

| Spring Cloud Alibaba release | Spring Cloud train | Spring Boot base | Java |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0** | 17+ per repo |
| **2025.1.0.0** | **2025.1.0** | **4.0.0** | 17+ per repo |
| **2023.x** | **2023.x** | **3.2.x** | 17+ per repo |
| **2022.x** | **2022.x** | **3.0.x** | 17+ per repo |
| **2021.x** | **2021.x** | **2.6.x** | 8+ per repo |

This table lists **baseline release trains** to understand the mapping; it does **not** guarantee that every Boot patch/minor version is automatically compatible.

### 19.1. Component Versions in SCA 2025.x

| Component | SCA 2025.0.0.0 | SCA 2025.1.0.0 |
| --- | --- | --- |
| Nacos client | 3.0.3 | 3.1.1 |
| Sentinel | 1.8.9 | 1.8.9 |
| RocketMQ | 5.3.1 | 5.3.1 |
| Seata | 2.5.0 | 2.5.0 |
| SchedulerX worker | 1.13.1 | 1.13.3 |

**Important:** The Nacos **client version** in the SCA BOM is not synonymous with every **MSE Nacos server engine version**; check the Nacos/MSE compatibility matrix. Managed ApsaraMQ for RocketMQ 4.x/5.x have different SDKs/protocols, so the RocketMQ library version in the BOM does not replace verifying broker compatibility.

### 19.2. Why You Should Not Mix Dependency Versions Manually

If you combine:
- Spring Boot 4/Jackson 3.
- Spring Cloud 2023.
- SCA 2025.0.
- Manually added Nacos client 1.x.

The system is prone to AutoConfiguration failures, NoSuchMethodError, Jakarta/Javax namespace mismatches, property binding errors, or startup failures. Use the BOM, inspect the dependency tree in an approved build environment, and run integration tests per train.

### 19.3. Migrating from bootstrap.yml

On SCA **2025.1.x**:
- Use **application.yml** and **spring.config.import: nacos:...**.
- Do not rely on the legacy bootstrap.yml.
- Check Nacos Server 3.x when using the default public namespace per quick start docs.
- Separate discovery/config properties clearly.
- Check refreshEnabled and optional/required config.
- Test startup when Nacos is unavailable.

### 19.4. Branch 2025.x Does Not Mean Every Cloud Feature Supports Boot 4

SCA core has Boot 4 integration in release train 2025.1, but **MSE Governance agents, SAE integration, ApsaraMQ SDK, and security/monitoring agents** have their own matrices. Only upgrade Boot after the entire chain is verified compatible, especially Jakarta/Servlet, Actuator, Feign, Gateway, and observability.

## 20. Maven BOM: Spring Boot 3.5 + SCA 2025.0 Sample

The following example illustrates **a compatible set of versions per release notes** and does not mean the project has been built/tested. Use it in a sandbox repo and update versions per security advisories/patches if applicable.

~~~xml
<!-- pom.xml (abbreviated): assumes Spring Boot 3.5.0, JDK 17+ -->
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.sandbox</groupId>
  <artifactId>order-service</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-dependencies</artifactId>
        <version>2025.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
      <dependency>
        <groupId>com.alibaba.cloud</groupId>
        <artifactId>spring-cloud-alibaba-dependencies</artifactId>
        <version>2025.0.0.0</version>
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
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-openfeign</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
  </dependencies>
</project>
~~~

### 20.1. Things to Verify

- This is a **BOM/dependency sample**, without Maven compiler/test/plugins/dependency resolution validation.
- Only add starters actually needed; do not put every starter in every service.
- For Boot 4, move synchronously to Spring Cloud/SCA **2025.1** and also check client SDKs/agents.
- Seata/RocketMQ/Sentinel starters can be added only to services that need them, not everywhere.
- In CI, pin versions with BOMs, run dependency convergence/security scans; do not copy exclusions you do not understand.
- If your organization's dependency manager manages a different Spring Cloud BOM, coordinate import order and scope to avoid unintended overrides.

## 21. application.yml with MSE Nacos Discovery and Config

Assume:
- MSE Nacos exists in the appropriate VPC/region.
- Namespace ID and Data ID have been created.
- The app has client authentication permissions.
- Remote file **order-service.yaml**, Group **ORDER_SERVICE** exists and is managed in MSE.
- Spring Cloud Alibaba **2025.0.0.0** is used for illustration.

~~~yaml
# application.yml: values are PLACEHOLDERS, DO NOT run as-is.
spring:
  application:
    name: order-service
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_SERVICE"
  cloud:
    nacos:
      discovery:
        server-addr: "REPLACE_WITH_MSE_NACOS_VPC_ENDPOINT:8848"
        namespace: "REPLACE_WITH_REAL_NAMESPACE_ID"
        group: "ORDER_SERVICE"
      config:
        server-addr: "REPLACE_WITH_MSE_NACOS_VPC_ENDPOINT:8848"
        namespace: "REPLACE_WITH_REAL_NAMESPACE_ID"
        group: "ORDER_SERVICE"
server:
  port: 8080
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**Replace placeholders using approved environment/secret injection; do not commit credentials.** Port **8848** is a common Nacos example; obtain the **exact endpoint and port** from MSE Console. Whether Nacos client uses other proxy/gRPC/ports depends on version/network; check Security Groups and connectivity.

### 21.1. Required vs. Optional Config

- **nacos:order-service.yaml**: if it fails to load and the config is required, the application fails startup.
- **optional:nacos:order-service.yaml**: allows starting when remote config is unavailable per import semantics; safe defaults must exist.
- Do not use optional for payment thresholds/security policies where local fallback could cause incorrect or overly permissive behavior.
- For secrets, use Secret Manager/KMS and supported credential providers.

### 21.2. Registry-Only App

A provider needing only discovery may not need **spring-cloud-starter-alibaba-nacos-config** and Nacos import. Do not attach the Config starter to every service and then disable import-check just to ignore missing config errors.

### 21.3. Config Refresh Is Not a Database Migration

Changing timeouts/rate limits can usually refresh via supported mechanisms; changing DB schemas, namespaces/credentials, or critical features requires a rollout and validation plan. Do not treat refresh events as all-or-nothing transactions across all Pods.

## 22. Example Communication Between Two Services Using OpenFeign

A provider:
~~~java
// catalog-service: Spring Boot 3.x, annotation imports abbreviated.
@RestController
@RequestMapping("/api/catalog")
public class CatalogController {
    @GetMapping("/{sku}")
    public Map<String, Object> get(@PathVariable String sku) {
        return Map.of("sku", sku, "available", true);
    }
}
~~~

A consumer:

~~~java
// order-service: creates an HTTP proxy from the service name in Nacos Registry.
@FeignClient(name = "catalog-service", path = "/api/catalog")
public interface CatalogClient {
    @GetMapping("/{sku}")
    Map<String, Object> get(@PathVariable("sku") String sku);
}

@SpringBootApplication
@EnableFeignClients
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

The service name **catalog-service** must match the provider's registered name, and both apps must be permitted to discover each other in the corresponding namespace/group.

### 22.1. Runtime Flow

1. catalog-service starts up and registers into Nacos.
2. order-service starts up, configuring DiscoveryClient.
3. Feign proxy invokes the name catalog-service.
4. Spring Cloud LoadBalancer selects an eligible instance.
5. The HTTP request goes directly to the instance (or through a proxy path defined by the architecture).
6. Response/exception returns to the caller; the client applies timeout, retry, or fallback if configured.

### 22.2. Do Not Call Default Setup Production-Ready

The sample lacks:
- Authentication/authorization between services.
- HTTP client timeouts, connection pool, retries, and circuit breaker.
- DTO validation, service version/API contracts.
- Graceful load handling.
- Error mapping/observability.
- Tenant context propagation and trace headers.

**Do not use automatic retries on order-creation/payment POST requests without an Idempotency-Key.** For GETs, only retry transient errors within a retry budget.

## 23. Nacos Config Refresh: Controlled Configuration Changes

Nacos Config separates parameters from the JAR and, in supported setups, updates values while the application is running. For example, a Nacos Data ID **order-service.yaml** contains:

~~~yaml
app:
  checkout:
    max-items: 20
    feature-promo-enabled: false
    api-timeout-ms: 2500
~~~

The application can read a value from Spring Environment:

~~~java
// Illustrative code: imports abbreviated, refresh behavior depends on
// Nacos Config property-source and runtime configuration.
@RestController
@RequestMapping("/internal/demo")
public class CheckoutConfigController {
    private final Environment environment;

    public CheckoutConfigController(Environment environment) {
        this.environment = environment;
    }

    @GetMapping("/max-items")
    public int maxItems() {
        return environment.getProperty(
            "app.checkout.max-items", Integer.class, 10);
    }
}
~~~

For stateful beans or beans copying config into fields, **@RefreshScope** and supported refresh mechanisms may be needed. However, refresh does not mean all Pods switch at the exact same instant.

### 23.1. Required and Optional Config

- **nacos:order-service.yaml**: startup requires loading this config; failure can fail fast.
- **optional:nacos:order-service.yaml**: can start when remote config is unavailable per import semantics; must have safe defaults.
- Do not use optional merely to hide permission errors or wrong namespaces in production.
- Do not refresh database schemas or tenant authorization as if they were harmless variables.

### 23.2. Refresh Consideration Table

| Configuration | Dynamically Applicable? | Notes |
| --- | --- | --- |
| Non-sensitive feature flag | Usually suitable | Canary, rollback, metrics |
| Rate/timeout threshold | Depends on client bean and dynamic rule support | Guard against retry storms, verify all Pods |
| Log level | Depends on instrumentation | Do not enable DEBUG with PII in production |
| Connection pool | Do not assume automatically | Client lifecycle/active connections |
| DB credentials | Use dedicated secret rotation | Do not log secrets; avoid connection failures |
| Nacos namespace/server address | Usually requires migration/restart | Discovery/config client lifecycle |
| Security policy | Requires approval/audit | Config skew across Pods creates bypasses |

### 23.3. Production Config Change Workflow

1. Review rule, schema, default, and rollback.
2. Ensure least-privilege permissions on Nacos Data ID/Group/Namespace.
3. Deploy and test in staging on the same version.
4. Canary on a small subset of service instances using a supported method.
5. Check p95/errors/business counters after update.
6. Expand rollout and record change record.
7. If errors occur, revert config version and reconcile actual state across all instances.

## 24. Sentinel: Resource Marking and Traffic Limiting Sample

~~~xml
<!-- Add only to services needing Sentinel; version managed by SCA BOM. -->
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
</dependency>
~~~

~~~java
@RestController
@RequestMapping("/api/catalog")
public class RecommendationController {
    @GetMapping("/recommendations")
    @com.alibaba.csp.sentinel.annotation.SentinelResource(
        value = "catalogRecommendations")
    public List<String> recommendations() {
        return List.of("TEST-SKU-A", "TEST-SKU-B");
    }
}
~~~

**Annotation alone is not enough to enforce rate limits.** You need rules/datasources or a dashboard per product/version, and you must measure p95 and error rates. If using blockHandler/fallback, verify method signatures and HTTP status mapping; do not silently return 200 for a payment error.

### 24.1. A Sizing Calculation

If one Pod safely handles 80 requests/s and there are 5 Pods:

\[
Capacity_{\text{ideal}}=80\times5=400\ \text{requests/s}
\]

This is an **assumed limit if workload is evenly distributed and downstream has enough capacity**. If all 5 Pods write to one hot RDS row, actual throughput may be much lower. Local per-instance rate limits differ from global cluster limits; check rule scope.

### 24.2. Business-Correct Fallbacks

- Catalog: cached recommendations labeled as stale data.
- Order status: stale data with timestamp if permitted.
- Payment: never report success without authoritative confirmation.
- Inventory: return pending/retry or a valid rejection; do not fake stock availability.

## 25. Spring Cloud Stream RocketMQ: Function Consumer Example

SCA provides **spring-cloud-starter-stream-rocketmq** for Spring Cloud Stream Binder, mapping functions → topics/consumer groups. This does not mean the binder supports every mode of managed RocketMQ 4.x/5.x.

~~~xml
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-stream-rocketmq</artifactId>
</dependency>
~~~

~~~yaml
# PSEUDO CONFIG illustrating Spring Cloud Stream function bindings.
# Do not run as-is with managed ApsaraMQ 5.x without verifying SDK/protocol.
spring:
  cloud:
    function:
      definition: orderCreatedConsumer
    stream:
      bindings:
        orderCreatedConsumer-in-0:
          destination: "orders-created-test"
          group: "inventory-consumers-test"
      rocketmq:
        binder:
          name-server: "REPLACE_WITH_COMPATIBLE_ROCKETMQ_NAMESERVER"
~~~

~~~java
// Function-style pseudocode, incomplete imports and beans.
@Configuration
public class OrderEventsConfiguration {
    @Bean
    public Consumer<OrderCreatedEvent> orderCreatedConsumer(
            InventoryReservationService service) {
        return event -> service.reserveIdempotently(event);
    }
}
~~~

The consumer must still:
- Validate event schema/source/tenant.
- Use a **stable eventId and unique inbox** in the same DB transaction as the business effect.
- ACK/report success only after commit.
- Route transient errors to retry and permanent poison events to DLQ.
- Prevent applying the same payment/stock reservation effect twice.
- Monitor consumer lag and DLQ depth.

### 25.1. Choosing Binder vs. Direct SDK

Use the binder when generic function/binding semantics suffice. Use the direct SDK when you need message types, ordering, idempotent producers, transactions, ACK control, or auth/protocols not supported by the binder/version. Always cross-check **SCA RocketMQ binder vs. managed ApsaraMQ endpoint/SDK**.

## 26. Seata: Annotation Example and Transaction Limits

A codebase might call three services during checkout:

~~~java
// PSEUDOCODE: only depicts the entry point of a global transaction,
// without Seata Server, XID propagation, datasource, and undo_log.
@Service
public class CheckoutOrchestrator {
    @GlobalTransactional(name = "checkout-demo",
                         rollbackFor = Exception.class)
    public void checkout(String orderId) {
        orderService.createPending(orderId);
        inventoryService.reserve(orderId);
        accountService.debit(orderId);
    }
}
~~~

This snippet does **not** automatically turn those calls into an atomic transaction:
- Each branch/datasource must participate in the corresponding Seata mode.
- TC server and mappings must run properly.
- AT mode requires undo_log/locks and supported SQL/data sources.
- Long-running global transactions increase coupling and lock contention.
- External PSP, email, and OSS object writes do not automatically roll back with RDS.

### 26.1. When to Choose Saga/Outbox Over Seata?

For long-running booking/shipping/approval workflows or external APIs not supporting branch transactions, **saga + compensating actions + transactional outbox** are usually easier to reason about than holding a global transaction. For local RDS operations within one service, `@Transactional` alone may suffice without Seata.

## 27. CI/CD and Deployment to ACK/SAE

~~~mermaid
flowchart TD
    COMMIT["Pull request"] --> TEST["Unit + contract + integration tests"]
    TEST --> SEC["BOM/dependency/security scans"]
    SEC --> BUILD["Build reproducible signed image/JAR"]
    BUILD --> DEPLOY["Deploy sandbox ACK/SAE"]
    DEPLOY --> REGISTER["Nacos registration + config check"]
    REGISTER --> LOAD["Smoke/load/fault tests"]
    LOAD --> CANARY["Production canary rollout"]
    CANARY --> OBS["ARMS/SLS p95, errors, business metrics"]
    OBS --> PASS{"SLO pass?"}
    PASS -->|Yes| COMPLETE["Progressive rollout"]
    PASS -->|No| ROLLBACK["Rollback deployment/config"]
~~~

### 27.1. Rollout Rules

- Build one immutable artifact; deploy to environments using separate configs/secrets.
- Do not manually modify JARs in production.
- Attach version/env/region labels to logs and metrics.
- Readiness/graceful shutdown must help gateway/Nacos avoid routing to terminating Pods.
- Separate app canary versions from DB migrations.
- When remote config changes, audit who changed it and how to roll back.
- Verify Nacos, DB, and MQ connectivity in sandbox before opening traffic.
- Do not make liveness probes transiently dependent on Nacos connectivity.

### 27.2. Schema Migration While v1/v2 Coexist

1. **Expand:** add backward-compatible schema changes.
2. Deploy the new version still understanding the old schema.
3. Backfill in checkpointed batches.
4. Shift traffic and verify business invariants.
5. **Contract:** clean up old schema after no old clients remain.
6. Have a data recovery plan; **MSE canary does not automatically roll back database schemas**.

## 28. Roadmap from Spring Boot Monolith to Microservices

"Using Spring Cloud Alibaba" should not be taken to mean immediately splitting an entire well-running application.

### 28.1. Phase 1: Domain Analysis

1. Map bounded contexts: order, inventory, payment, catalog, customer.
2. Identify who owns each table/transaction.
3. Measure current traffic, CPU, memory, p95/p99, and failure rates.
4. Identify parts that genuinely need independent deployment/scaling.
5. Agree on API/event contracts between teams.
6. Write tests for business invariants before splitting data.

### 28.2. Phase 2: Modular Monolith

If a small team lacks automated tests, CI/CD, or distributed tracing, prefer a **modular monolith**:
- Separate modules/packages/ports with clear responsibilities.
- Prohibit direct access to another module's tables bypassing contracts.
- Standardize error handling and logging.
- Create integration tests using synthetic datasets.
- Split into services only when concrete benefits are clear.

### 28.3. Phase 3: Extract Low-Risk Services

Start with catalog/notification/search projection:
1. Create an independent Spring Boot service.
2. Use Nacos Discovery or Kubernetes Service—do not mix both randomly.
3. Add OpenFeign/HTTP client with timeouts and metrics.
4. Use RabbitMQ/Kafka/RocketMQ or chosen event abstraction when async is needed.
5. If using RocketMQ, implement outbox/inbox/DLQ and idempotency.
6. Shift traffic gradually with MSE/Gateway/Ingress as supported.
7. Measure SLOs and roll back on failure.

### 28.4. Phase 4: Add Managed Governance When Needed

As service/team count grows:
- Use MSE Nacos instead of self-hosting if operational burden is high.
- Add MSE Governance if end-to-end canary and traffic protection are needed.
- Consider SchedulerX for distributed scheduled jobs.
- Evaluate different gateway services and avoid stacked proxies.
- Standardize observability, SLOs, and automated dependency/version scans.

### 28.5. Phase 5: Split Payment/Database Carefully

Payment, settlement, and inventory reservation have strict consistency needs:
- Maintain business idempotency keys and authoritative records.
- Do not try to wrap PSP/OSS calls in one distributed transaction using Seata.
- Use saga/outbox for long workflows with clear compensation.
- Run reconciliation before deleting legacy monolith code paths.
- Test race conditions, retries, and partial failures.

## 29. Trade-offs: Portability and Vendor Coupling

Spring Cloud Alibaba provides Spring Cloud abstractions for part of the stack, but does not erase semantic differences across products.

| Technology Change | Where Is It Relatively Easy? | Where Is Redesign Needed? |
| --- | --- | --- |
| Nacos Discovery → Kubernetes Service | Name-level service resolution/HTTP client | Namespace/group/metadata/health routing |
| Nacos Config → ConfigMap/Config Server | App properties, feature flags | Refresh semantics, access control, source precedence |
| RocketMQ → Kafka | Consumer/producer interfaces via abstraction | Partition order, retries, DLQ, transactions, headers |
| Sentinel → Resilience4j | Circuit breaker/rate limiting at boundaries | Rule model, metrics, dashboards, and fallback signatures |
| Self-hosted Nacos → MSE managed Nacos | Nacos client API when compatible | VPC, DNS, auth, billing, config migration |
| ECS → ACK/SAE | JAR/container business code | Probes, rollout, resource limits, identity, discovery |
| Spring Gateway → MSE Gateway | Standard path/route patterns | Filters/plugins/auth/WAF/canary semantics |

**Do not promise "change config only, zero code changes" for every migration.** Portability drops when apps rely heavily on vendor-specific features: RocketMQ MessageGroup, Nacos routing metadata, MSE gray-release rules, or Seata XID propagation.

### 29.1. Choose Abstractions Deliberately

- Use Spring Cloud interfaces where functionality suffices.
- Keep broker-specific code inside adapters.
- Do not let domain services call MSE management APIs directly.
- Do not embed Nacos Namespace/Group inside business entities.
- Standardize event schemas/IDs independently of the broker.
- Use provider-specific SDKs when specialized features are needed, isolating coupling.

### 29.2. "Fewer Dependencies" Is a Strategy

A REST-only service typically does not need Nacos Config, Sentinel, Seata, SchedulerX, RocketMQ, OSS SDK, DB drivers, and MSE agents altogether. Unnecessary dependencies increase memory, startup time, attack surface, CVEs, and auto-configuration troubleshooting difficulty.

## 30. Layered Troubleshooting Table

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Nacos shows no service registration | Wrong namespace/Group/endpoint or client auth | MSE service list, app name, VPC/DNS |
| App fails to start due to Nacos Config | Missing Data ID or spring.config.import | Required/optional, Group/Namespace, permissions |
| Config updated but app does not reflect it | Bean does not refresh or rule not published | Config history, refreshEnabled, @RefreshScope |
| Dev sees prod config | Shared namespace/roles | RAM/Namespace/Data ID grants, environment isolation |
| Kubernetes Pods mass-restart when Nacos flickers | Registry health wired into liveness | Separate liveness/readiness/health indicators |
| OpenFeign returns 503 | No instance found or wrong route | LoadBalancer, discovery metadata, health |
| OpenFeign hangs on long timeouts | Unsuitable default HTTP client timeout/retry | p95 traces, connection pool, retry budget |
| Sentinel annotation does not limit traffic | Missing rule or wrong resource name | Rule datasource/dashboard, resource metrics |
| Sentinel and MSE Governance conflict | Overlapping agents/auto-config/rules | Supported matrix, remove conflicting integration |
| Canary v2 causes 502 | Readiness/draining/endpoint out of sync | Gateway, Nacos deregistration, graceful shutdown |
| RocketMQ consumer receives duplicates | At-least-once, ACK loss | Unique inbox and ACK after COMMIT |
| RocketMQ delay/backlog | Slow downstream DB, retry storm | Consumer lag, DLQ, backpressure |
| Seata fails to roll back branch | XID/TC/undo_log/SQL mode | Seata logs, branch registrations, datasource support |
| Scheduler job runs three times | @Scheduled across three Pods | SchedulerX/ShedLock, business idempotency |
| ARMS shows no traces | Agent/exporter not integrated | Agent status, sampling, exporter endpoints |
| Spring Boot upgrade hits linkage errors | Incompatible BOM | Dependency versions and release notes |
| MSE/ApsaraMQ costs spike | Excess instances/SKUs, retries, or retention | Billing breakdown, alarms, retention |

### 30.1. Runbook When Nacos Loses Connectivity

1. Check MSE Nacos instance status and recent changes.
2. Inspect endpoint, DNS, VPC routes, auth policy, and namespace.
3. Check client cached-instance behavior for the SDK in use.
4. Do not restart all Pods just because registry health is DOWN.
5. Freeze config releases and scaling changes while control plane is unhealthy.
6. Restore connectivity and inspect stale service registrations.
7. Verify request success rate and latency after recovery.
8. Conduct an incident review and add failover tests.

### 30.2. Runbook When payment-service Is Slow

1. Trace gateway→order→payment to pinpoint latency in client/network/service/DB.
2. Limit retries and concurrency; apply timeouts/breakers.
3. Never return fake "payment success" as a fallback.
4. Transition order to pending state if permitted by business logic.
5. Use outbox and reconciliation after the provider recovers.
6. Verify duplicate charge/refund idempotency keys.
7. Monitor downstream recovery and customer-facing status.

## 31. Costs and Choosing Managed Services

**Open-source Spring Cloud Alibaba** does not mean the entire microservices platform on Alibaba Cloud is free.

### 31.1. Cost Categories

| Cost Source | Examples |
| --- | --- |
| Compute hosting | ECS, ACK worker nodes, SAE instances/CPU/memory |
| Registry/config | MSE Nacos instance by edition/SKU/billing |
| Governance/gateway | MSE Governance, MSE Cloud-native Gateway, ALB/WAF |
| Messaging | RocketMQ instance, storage, message requests/throughput, network |
| Transactions/scheduling | Self-operated Seata Server or managed SchedulerX |
| Data | RDS/PolarDB, Tair, OSS, snapshots/backups |
| Observability | ARMS, Managed OpenTelemetry, SLS, CloudMonitor |
| Networking | NAT, cross-region, public transfer, private link |
| O&M | On-call, incidents, deployment automation, disaster recovery |

A rough planning formula:

\[
C_{\text{monthly}}\approx
C_{\text{compute}}+
C_{\text{registry}}+
C_{\text{gateway}}+
C_{\text{messaging}}+
C_{\text{data}}+
C_{\text{observability}}+
C_{\text{network}}+
C_{\text{operations}}
\]

This formula is an **estimation structure**, not an official billing formula. Actual costs depend on region, billing unit, edition, discounts, retention, traffic, and workload.

### 31.2. Self-Hosted Nacos Is Not Necessarily Cheaper

Self-hosted may have zero MSE fee, yet requires:
- ECS/ACK capacity.
- Storage and backup.
- HA cluster and failover.
- Upgrades/security patches.
- Monitoring and troubleshooting.
- On-call engineering.

MSE managed has a service fee but reduces operational burden. Compare **total cost of ownership**, not just one monthly SKU.

### 31.3. Ways to Reduce Costs

- Do not run two registries if Kubernetes Service suffices.
- Do not stack gateway layers when a single layer meets requirements.
- Set deliberate log sampling/retention; avoid tracing 100% of peak traffic without estimating fees.
- Separate dev/prod resource policies and clean up test namespaces/instances on schedule.
- Use autoscaling/rightsizing based on CPU, memory, SLOs, and traffic.
- Optimize retries to prevent message storms and repeated downstream calls.
- Choose shared managed services when multi-team governance and isolation allow.
- Attach tags/owners/billing alarms to managed resources.

## 32. Lab A: Nacos Discovery with Provider and Consumer

**Prerequisites:** Running local Nacos 3.x lab or MSE Nacos sandbox, JDK 17+, appropriate Maven, selected Spring Boot/SCA BOM. If using MSE, approved VPC/endpoint, client auth, and namespace are required.

### 32.1. Objectives

- Register catalog-service.
- Register order-service.
- order-service calls catalog-service by service name, not IP.
- Scale to two catalog-service instances and observe routing.
- Simulate stopping one instance and verify readiness/routing.
- Record latency/error metrics.

### 32.2. Steps

1. Select a compatible release train from the matrix, e.g., SCA 2025.0.0.0 + Spring Boot 3.5.0.
2. Create two Spring Boot Maven applications, adding only needed starters.
3. For provider, use Nacos Discovery starter and create `GET /api/catalog/{sku}`.
4. For consumer, use Nacos Discovery + OpenFeign + LoadBalancer.
5. Use the exact server-addr/namespace and service name.
6. Start provider and verify it appears in Nacos/MSE Services.
7. Start consumer, call Feign, and inspect the response.
8. Run a second provider replica on a different port in the lab (or Pods).
9. Send multiple requests and observe which instances get selected.
10. Stop one replica and verify removal/graceful shutdown and error rate.
11. Verify startup failure/timeout when Nacos is unavailable according to config.
12. Stop/clean up sandbox resources after testing.

### 32.3. Results to Record

| Criterion | Actual Measurement / Observation | Pass? |
| --- | --- | --- |
| Provider appears in registry | ... | ... |
| Consumer resolves correct service name | ... | ... |
| Two providers active | ... | ... |
| Request succeeds via Feign | ... | ... |
| Stopping one replica causes no prolonged errors | ... | ... |
| Security groups/auth correct | ... | ... |
| No credentials committed/logged | ... | ... |

**Do not fabricate results** if you only read the documentation and did not provision an actual instance.

## 33. Lab B: Nacos Config + Sentinel and Error Handling

### 33.1. Objectives

- Create remote configuration in Nacos.
- Modify a value and observe refresh.
- Apply a Sentinel flow-control rule on a test endpoint.
- Prove rate limiting does not cause business-incorrect fallbacks.

### 33.2. Procedure

1. Create a sandbox Nacos Namespace and Group ORDER_SERVICE.
2. Create Data ID `order-service.yaml` containing `max-items=20`.
3. Configure `application.yml` with **spring.config.import** and the right endpoint.
4. Run the app and read `max-items` via the test endpoint.
5. Release new config `max-items=25`.
6. Check update propagation time according to the service's actual refresh mechanism.
7. If unchanged, inspect bean/config source/refreshEnabled.
8. Add Sentinel starter to catalog-demo app and mark the resource.
9. Configure rule using a supported datasource and resource name.
10. Send synthetic sandbox traffic exceeding the threshold.
11. Observe block counts/errors and fallback responses.
12. Test Nacos connection loss without causing a liveness restart loop.
13. Roll back config and record change history/audit.

### 33.3. Questions to Answer

- How does `spring.config.import` differ from `bootstrap.yml` in SCA 2025.1?
- Why can `optional:nacos` be dangerous for security configurations?
- Why is `@SentinelResource` alone not enough for rate limiting?
- Why should liveness not depend on Nacos availability?
- How do per-Pod local rate limits differ from global rate limits?

## 34. Lab C: RocketMQ, Outbox, and Canary

### 34.1. Objectives

Build a small workflow:
- order-service writes order.
- outbox relay publishes OrderCreated to sandbox RocketMQ.
- inventory-consumer updates reservation idempotently.
- Canary version 2 of consumer processes a different read model yet **does not deduct inventory twice**.

### 34.2. Steps

1. Create an RDS test schema with orders, outbox, processed_events, and inventory_reservation.
2. Execute a local DB transaction inserting order+outbox.
3. Create a broker test topic compatible with your chosen SDK/binder.
4. Relay publishes a stable eventId.
5. Consumer receives event and writes inbox+reservation in the same transaction.
6. Simulate crash **after COMMIT before ACK**.
7. Broker redelivers; consumer detects duplicate and skips a second reservation.
8. Test producer retry with a different broker message ID but same business eventId.
9. Test a new eventId with the same orderId, checking business unique key.
10. Configure DLQ for permanent errors and redrive a sample after code fix.
11. Canary v2 traffic per MSE/Gateway support and measure business effects.
12. Inspect logs, tracing, consumer lag, and sandbox costs.

### 34.3. Assertions

| Condition | Expected Outcome |
| --- | --- |
| Event processed once | One reservation |
| Event delivered twice | Still one reservation |
| Producer retry with same business intent | No duplicate effect |
| Crash before COMMIT | Retry creates exactly one effect |
| Crash after COMMIT, before ACK | Retry ACKed as duplicate |
| Canary v1/v2 | Do not both create two reservations |
| DLQ redrive | Does not violate business invariants |
| Cleanup | No unneeded test instances/resources left behind |

## 35. Case Study: E-Commerce Platform on Alibaba Cloud

### 35.1. Hypothetical Context

A system:
- 15 Spring Boot microservices.
- Deployed on ACK with multiple replicas.
- RDS/PolarDB stores order, inventory, and payment data.
- Catalog/cache uses Tair.
- Application requires p95 under 500 ms for catalog reads.
- Flash sales create 8x normal traffic spikes.
- Needs zero-downtime canary releases and async email/analytics.
- Team prefers not to self-manage 3-node Nacos/monitoring backups.

These numbers are **hypothetical problem inputs**, not Alibaba Cloud benchmarks.

### 35.2. Solution

~~~mermaid
flowchart TD
    USERS["Web/Mobile clients"] --> EDGE["WAF/ALB/MSE Gateway"]
    EDGE --> O["order-service on ACK"]
    EDGE --> C["catalog-service on ACK"]
    O --> P["payment-service on ACK"]
    O --> I["inventory-service on ACK"]
    O --> DB["RDS/PolarDB"]
    C --> TAIR["Tair cache"]
    O --> MQ["ApsaraMQ RocketMQ"]
    MQ --> NOTIF["notification-service"]
    MQ --> ANALYTICS["analytics consumer"]
    O -. "Nacos Discovery/Config" .-> MSE["MSE Nacos managed"]
    P -. "Nacos Discovery/Config" .-> MSE
    I -. "Nacos Discovery/Config" .-> MSE
    GOV["MSE Governance/Sentinel"] -. "Canary/limits" .-> O
    GOV -. "Traffic policies" .-> P
    ARMS["ARMS/SLS/CloudMonitor"] -. "Traces/metrics/logs" .-> O
    ARMS -. "Traces/metrics/logs" .-> P
~~~

### 35.3. Technical Decisions

1. Choose compatible SCA/Boot/Cloud release train, pin BOM.
2. MSE Nacos for service discovery/config, namespaces separating environments.
3. OpenFeign/LoadBalancer for synchronous catalog and inventory reads with timeouts.
4. Sentinel/MSE Governance shedding over-capacity traffic with proper fallbacks.
5. RocketMQ for email/analytics, RDS outbox/inbox preventing duplicates.
6. Do not require Seata for all flows; external payment uses saga/state machine/reconciliation.
7. SchedulerX for scheduled jobs needing single logical execution with monitoring.
8. ARMS/SLS/CloudMonitor for per-hop and per-dependency visibility.
9. Run v1/v2 concurrently only when DB schemas are compatible.
10. MSE Canary reduces release risk, paired with business correctness metrics.
11. Test flash sales, pod failures, Nacos outages, duplicate messages, and rollbacks.
12. Perform managed vs. self-hosted cost comparison based on real measurements.

### 35.4. What Happens When Nacos Loses Connectivity?

Services with cached instance lists **may** continue calling each other for a period depending on SDK/config, though new instances/config updates may encounter issues. Do not rely on this as a comprehensive HA guarantee. Runbooks should protect app liveness, inspect local readiness, and restore the control plane.

### 35.5. What Happens When payment-service Times Out?

- Order transitions to PENDING_PAYMENT or a domain-defined state.
- Sentinel/circuit breaker bounds retry storms.
- Never fall back to PAID.
- Event outbox ensures recovery actions are not lost.
- Provider payment ID/idempotency key prevents duplicate charges.
- ARMS traces pinpoint bottlenecks; reconciliation restores state.

### 35.6. Success Evaluation

The system must demonstrate:
- Only one business charge/award per intent.
- Canary rolls back when p95/errors exceed thresholds.
- Nacos failure does not cause restart storms.
- Config changes have audit trails and rollbacks.
- No raw credentials/PII in logs.
- No neglected DLQ events.
- Costs per request and environment are tracked.

## 36. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "SCA is a managed service on Alibaba Cloud" | SCA is an open-source library; MSE/SAE/ApsaraMQ are separate managed services |
| "Adding the starter gives you a Nacos Server" | The starter needs a deployed/provisioned Nacos endpoint |
| "Nacos proxies every HTTP request" | The registry returns service instances; callers communicate via network/client |
| "Nacos namespace creates a security boundary automatically" | It is only logical isolation; RAM/auth/VPC are still needed |
| "Enabling Nacos authentication has no impact on apps" | Clients must be provisioned with credentials/roles before enabling |
| "bootstrap.yml is still standard across all SCA versions" | 2025.1.x requires spring.config.import and drops the old bootstrap integration |
| "Latest BOM works with any Boot version" | Must match the Spring Boot + Spring Cloud + SCA release train |
| "@SentinelResource creates rules automatically" | Rules and datasource/dashboard must be configured |
| "MSE Governance + Sentinel OSS never conflict" | Compatibility caveats exist; check docs/agent configs |
| "Service discovery is service authorization" | Discovery does not replace identity and business permissions |
| "RocketMQ guarantees exactly-once business effects" | At-least-once has retries/duplicates; inbox/outbox/idempotency are required |
| "Seata rolls back every HTTP call/payment automatically" | Limited to supported resources/branches/modes; external effects need saga |
| "@Scheduled runs once across multiple Pods" | Each Pod can run it; needs a coordinator and business idempotency |
| "Kubernetes has DNS so Nacos is always useless" | Kubernetes DNS may suffice; Nacos adds config/metadata/cross-runtime as needed |
| "MSE managed means no monitoring needed" | ARMS/SLS/app SLIs and incident response are still required |
| "Canary rollback always rolls back the database" | Database migration/recovery requires a separate plan |
| "SCA makes apps 100% portable" | Vendor-specific APIs/messages/configs increase coupling |
| "Using every starter improves system capability" | Increases complexity, memory, CVEs, and startup conflicts |
| "Self-hosted Nacos is always cheaper than MSE" | Must compare total cost of ownership |
| "More microservices are always better than a monolith" | Benefits depend on bounded contexts and operational maturity |

## 37. Production Readiness Checklist for SCA

- [ ] Proven that microservices offer benefits over a modular monolith.
- [ ] Defined bounded contexts, service ownership, and data ownership.
- [ ] Selected compatible Spring Boot/Cloud/SCA BOM per release notes.
- [ ] Have dependency locking/security scanning and tests on real JDK/SDK/agents.
- [ ] Only include SCA starters actually needed per service.
- [ ] Chosen a single authority for discovery: Nacos/MSE or K8s Service as appropriate.
- [ ] Nacos endpoint/port, region/VPC, and namespace/group configured accurately.
- [ ] MSE Nacos client authentication and least-privilege RAM enabled/verified.
- [ ] Remote config has Data ID, Group, Namespace, owner, audit, and rollback version.
- [ ] For SCA 2025.1, use `spring.config.import` instead of `bootstrap.yml`.
- [ ] Required vs. optional Nacos configs have safe startup policies.
- [ ] Spring Cloud OpenFeign/LoadBalancer have appropriate timeouts, retry budgets, and auth.
- [ ] Sentinel flow rules/circuit breakers load-tested with business-correct fallbacks.
- [ ] MSE Governance canary/agent verified compatible with OSS Sentinel and runtime version.
- [ ] API Gateway/Ingress, WAF, VPC, and internal auth have clear boundaries.
- [ ] RocketMQ consumers handle duplicates, retries, DLQ, and outbox/inbox.
- [ ] External PSP/email calls are not expected to roll back via `@Transactional`.
- [ ] Seata is used only with supported modes, data sources, and global transaction setups.
- [ ] Scheduled jobs have coordination, replay/idempotency, and observability.
- [ ] ACK/ECS/SAE readiness, graceful shutdown, and resource limits tested.
- [ ] Nacos transient failures are not wired directly into Kubernetes liveness.
- [ ] ARMS/OpenTelemetry/SLS/CloudMonitor configured with p95/p99, error rate, lag metrics.
- [ ] Load tests, fault injection, and DR/cutover runbooks in place.
- [ ] Canary v1/v2 are DB schema compatible; rollback preserves business correctness.
- [ ] Secrets supplied via KMS/Secrets Manager/STS as supported, never hard-coded.
- [ ] Security review completed for tenants, PII, logs, and broker payloads.
- [ ] Billing budgets/alarms/tags configured for MSE, ACK/SAE, RocketMQ, ARMS, data/network.
- [ ] Owner, on-call, SLO, runbook, and sandbox cleanup checklist established.

## 38. References and Summary

### 38.1. Official Sources Cross-Referenced

The links below help learners verify the latest versions before deployment. MSE example docs may use older Spring Boot versions to illustrate connectivity, so **always check SCA Release Notes before copying Maven versions**.

1. [Spring Cloud Alibaba — What is SCA?](https://sca.aliyun.com/en/docs/2025.x/overview/what-is-sca/) — open-source positioning and integration scope.
2. [Spring Cloud Alibaba — Release Notes 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — Boot/Cloud/SCA compatibility and component versions.
3. [Spring Cloud Alibaba — GitHub project](https://github.com/alibaba/spring-cloud-alibaba) — BOM/release trains and source code.
4. [Nacos — Quick Start 2025.x](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — starters/config/discovery.
5. [Nacos — Advanced Guide 2025.x](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — spring.config.import, namespace, refresh, health checks.
6. [Sentinel — Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/) — starter/@SentinelResource.
7. [Sentinel — Overview](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/overview/) — flow control/circuit breaker.
8. [RocketMQ — SCA Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/rocketmq/quick-start/) — Spring Cloud Stream binder.
9. [RocketMQ — SCA Overview](https://sca.aliyun.com/en/docs/2025.x/user-guide/rocketmq/overview/) — messaging abstractions.
10. [Seata — SCA Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/seata/quick-start/) — distributed transaction integration.
11. [SchedulerX — SCA Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/schedulerx/quick-start/) — managed jobs/ShedLock.
12. [MSE — What is Microservices Engine?](https://www.alibabacloud.com/help/en/mse/product-overview/what-is-mse) — registry, gateway, governance, and scheduling modules.
13. [MSE — Register Spring Cloud apps with Nacos](https://www.alibabacloud.com/help/en/mse/getting-started/create-a-service-registry-on-mse-for-spring-cloud-applications) — endpoint, provider/consumer discovery.
14. [MSE — Nacos Config Management](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations/) — config management by namespace.
15. [MSE — Nacos client authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) — ConfigAuthEnabled/NamingAuthEnabled, RAM roles.
16. [MSE — Fine-grained Nacos Config authorization](https://www.alibabacloud.com/help/en/mse/user-guide/fine-grained-authorization-in-configuration-centers) — permissions by namespace/group/dataID.
17. [MSE — KMS config encryption](https://www.alibabacloud.com/help/en/mse/user-guide/create-and-use-encrypted-configurations) — version/edition and KMS.
18. [MSE — Microservices Governance](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/) — canary/traffic governance.
19. [MSE — Enable governance for ACK/ACS](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster) — connection and OSS Sentinel caveat.
20. [MSE — Framework support](https://www.alibabacloud.com/help/en/mse/product-overview/frameworks-supported-by-microservices-governance) — version/capability matrix.
21. [SAE — Spring Cloud development](https://www.alibabacloud.com/help/en/sae/spring-cloud-development-overview) — hosting and registry integration.
22. [SAE — Application hosting overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — JAR/image deployment.
23. [ARMS — Provided Services and tracing](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/provision-of-services) — service metrics and traces.
24. [ARMS — Monitor MSE Gateway with OpenTelemetry](https://www.alibabacloud.com/help/en/arms/tracing-analysis/monitor-mse-cloud-native-gateways/) — gateway/trace observability.

**Note:** This list provides links to verify topics and configurations in context; it does not assert that every page contains code immediately compatible with your application. Verify release train, engine version, region/edition, security features, and SDK before copying examples. This lesson was authored for **STEP 4**; runtime testing/deep Content QA is a separate stage.

### 38.2. Knowledge Self-Check

1. Why is SCA not a managed Alibaba Cloud service?
2. When should Nacos be used instead of Kubernetes Service?
3. How does the Spring Boot/Spring Cloud/SCA version matrix affect startup?
4. Why might a 2026 MSE tutorial still use Boot 2.1, yet new projects should not copy its BOM?
5. What scope do Nacos Config Data ID/Group/Namespace have?
6. What is the difference between required `nacos:` import and `optional:nacos:`?
7. Why can Nacos liveness health cause cascade restarts on ACK?
8. Does Sentinel automatically enforce rate limits when only adding the annotation?
9. How does MSE Governance differ from open-source Sentinel?
10. Why can a RocketMQ message whose publish was ACKed still be delivered to a consumer twice?
11. When is Seata AT unsuitable compared to saga/outbox?
12. Why can `@Scheduled` run multiple times when scaling Pods?
13. At which layers do MSE Gateway, Spring Cloud Gateway, and ACK Ingress differ?
14. Which signals help determine whether p99 latency increased due to Nacos, Feign, RDS, or gateway?
15. What costs beyond Maven dependencies must be accounted for in an SCA platform?

### 38.3. Conclusion

**Spring Cloud Alibaba serves as a bridge between the Spring Cloud programming model and distributed solutions in the Alibaba ecosystem**, rather than replacing Spring Boot, Kubernetes, or cloud services. **Nacos** provides discovery and externalized config; **Sentinel/MSE Governance** strengthens traffic protection and orchestration; **RocketMQ** reduces coupling via events; **Seata** supports certain transaction flows; **SchedulerX** addresses distributed job scheduling. On Alibaba Cloud, these components fit into an architecture alongside **MSE, ACK/SAE/ECS, RDS/PolarDB, Tair/OSS, ARMS/SLS, and RAM/VPC/KMS layers**.

The value of SCA comes from **choosing the right component for the right problem**, using a **compatible BOM**, separating **application integration** from **managed operations**, and never overlooking **timeouts, idempotency, data consistency, security, observability, and cost**. For small applications, a modular monolith may be better; for microservices genuinely needing independent scaling/ownership, SCA combined with suitable Alibaba Cloud services can reduce boilerplate and operational burden when deployed, tested, and monitored properly.
