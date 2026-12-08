# Nacos for Service Discovery and Instance Registration on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Explain why **microservices** architecture needs **service registration** and **service discovery** instead of hard-coding IP/ports of Spring Boot applications.
2. Distinguish **Nacos server**, **Nacos client**, **registry**, **provider**, **consumer**, **Spring Cloud LoadBalancer**, and **API gateway** along a request's path.
3. Accurately describe the **namespace → group → service → cluster → instance** model, along with IP, port, ephemeral, healthy, enabled, weight, and metadata attributes.
4. Understand the instance lifecycle: **register → maintain connection/heartbeat → receive changes → deregister/expire**, and its implications for downtime or scaling on ECS/ACK.
5. Provision and use **Microservices Engine (MSE) Nacos** on Alibaba Cloud or self-managed Nacos in a lab, verifying **Region, VPC, vSwitch, endpoint 8848, and gRPC 9848** per version.
6. Configure a **Spring Boot provider/consumer** pair using **Spring Cloud Alibaba Nacos Discovery** and call services by **logical service name** with Spring Cloud LoadBalancer.
7. Distinguish **registry health** from application readiness, choose graceful shutdown strategies, timeouts/retries, metadata/cluster routing, and prevent stale endpoint usage.
8. Design **namespace/Group environment isolation**, RAM and Nacos authentication, secrets/TLS protection, and evaluate MSE cost/HA.
9. Diagnose **unregistered services, undiscovered instances, wrong IPs, 503 No instances available, gRPC failures, or Unhealthy services**.
10. Practice multi-instance rollouts, safe fault injection in a lab environment, measure propagation/deregistration, and observe via **MSE console, CloudMonitor, SLS/ARMS**.

## 1. Context: What Problem Does Nacos Solve?

Within the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Spring Boot applications on Alibaba Cloud infrastructure: ECS, Container Service for Kubernetes (**ACK**), VPC, RDS, OSS, caches, message queues, monitoring, security, and cost optimization. When an application is decomposed into multiple microservices, the number of instances is no longer fixed.

E-commerce system example:

- **order-service** receives orders and calls **inventory-service** to check stock.
- **inventory-service** may run as **3 pods on ACK** or **3 processes on ECS**.
- During upgrades or autoscaling, Pod IPs and ports can change.
- **payment-service** and **shipping-service** also have multiple instances, fail independently, or deploy separately.
- **Spring Cloud Gateway or MSE Cloud-native Gateway** can serve as a shared entry point, yet does not replace internal discovery mechanisms in all cases.

If order-service hardcodes **http://10.0.1.12:8081**, when that instance dies or the Pod is recreated with a different IP, calls fail even though healthy instances remain.

**Nacos** maintains a list of **service names → currently available instances** and pushes changes to subscribed clients. The consumer uses a load balancer/client library to pick an available instance address when making business calls.

~~~mermaid
flowchart LR
  U["Client HTTP"] --> G["ALB / API Gateway"]
  G --> O["order-service Pod A"]
  G --> O2["order-service Pod B"]
  subgraph MSE["MSE Nacos Registry"]
    R["inventory-service: 3 instances"]
  end
  subgraph ACK["ACK / ECS VPC"]
    I1["inventory Pod 1: 10.0.1.21:8081"]
    I2["inventory Pod 2: 10.0.2.22:8081"]
    I3["inventory Pod 3: 10.0.3.23:8081"]
  end
  I1 -. "Register / health" .-> R
  I2 -. "Register / health" .-> R
  I3 -. "Register / health" .-> R
  R -. "Discovery / updates" .-> O
  R -. "Discovery / updates" .-> O2
  O -->|"Selected IP:port, business HTTP"| I2
~~~

**Important:** In the Nacos client-side discovery model, **business traffic does not flow through the Nacos server**. The registry is a control plane for registering and fetching endpoints; actual HTTP/gRPC calls travel directly from consumer to provider (or through a gateway/proxy if chosen by the architecture). Thus, a healthy registry does not automatically mean the business network path is clear.

### 1.1. Core Definitions

| Term | Meaning | Example |
| --- | --- | --- |
| **Service** | Logical name of a capability | inventory-service |
| **Provider** | Instance exposing the service | Spring Boot inventory Pod |
| **Consumer** | Application calling a service by service name | order-service |
| **Registry** | Store managing service names and instances | MSE Nacos |
| **Service registration** | Provider sends identity/IP/port/metadata to registry | 10.0.1.21:8081 registers |
| **Service discovery** | Consumer fetches/updates provider list | Query inventory-service |
| **Load balancer** | Component picking an instance from the list | Spring Cloud LoadBalancer |
| **API gateway** | Authentication, routing, policies at entry point | Spring Cloud Gateway/MSE Gateway |
| **Health state** | Instance status eligible for discovery | healthy/unhealthy |
| **Instance cache** | Provider list stored at the client | Nacos client/service supplier |

### 1.2. Why Not Use DNS Alone?

DNS maps hostname → address; with auto-scaling microservices, DNS caching and TTLs may lack the flexibility needed for metadata, cluster/weight, health, and continuous updates. A registry supports **subscriptions/push updates** and service-level discovery.

However, on Kubernetes, **Kubernetes Service + CoreDNS** also provides discovery/load balancing built on cluster networking. Nacos is not mandatory for every ACK application. Choose Nacos when you need the **Spring Cloud Alibaba ecosystem, a shared registry across ECS/ACK/SAE, namespace/group governance, metadata, or MSE microservice governance**; do not run two registries just because you saw guides for both platforms.

### 1.3. Nacos Performs Two Distinct Functions

| Nacos Function | Used For | Separate Resources / Capabilities |
| --- | --- | --- |
| **Naming/Service Discovery** | Provider registration, service subscriptions, instances | Nacos Discovery starter / naming |
| **Configuration Center** | Application configuration management, dataId/group/namespace | Nacos Config starter / spring.config.import |

A single Nacos instance can serve both functions depending on edition/design, yet **registering a service does not automatically pull configuration from Nacos**. This lesson focuses on **service discovery and instance registration**; Config Center is mentioned only to prevent confusion.

## 2. Nacos in Spring Cloud Alibaba and Alibaba Cloud Architecture

### 2.1. Components in a Service Call Flow

~~~mermaid
sequenceDiagram
  participant P as Inventory Provider
  participant N as Nacos Server / MSE
  participant C as Order Consumer
  participant L as Spring Cloud LoadBalancer
  P->>N: Register inventory-service, IP:port, group, metadata
  C->>N: Subscribe / discover inventory-service
  N-->>C: Instances A, B, C and updates
  C->>L: Resolve http://inventory-service/api/stock
  L-->>C: Select healthy/reachable candidate B
  C->>P: HTTP to selected provider address
  P-->>C: Response
  Note over C,N: Nacos does not proxy business HTTP traffic
~~~

Registration/verification components:

1. **Spring Cloud Alibaba Nacos Discovery starter** enables Nacos discovery integration in Spring Boot.
2. **spring.application.name** identifies the service, e.g., inventory-service.
3. **spring.cloud.nacos.discovery.server-addr** points to the registry.
4. **Nacos client** uses network connections/heartbeats to maintain ephemeral registrations and subscribe to changes.
5. **DiscoveryClient/ServiceInstanceListSupplier** supplies instances to the application.
6. **Spring Cloud LoadBalancer** picks an instance when calling a logical host.
7. HTTP client, circuit breaker, retries, and timeouts handle transport and business responses.

**Service registration does not provide complete resilience.** If RDS is bottlenecked, inventory-service—even while healthy in Nacos—can still return HTTP 500. Separate Actuator readiness, timeouts, bulkheads, circuit breakers, and monitoring are required.

### 2.2. Three Options for Hosting Nacos

| Option | Pros | Operational Responsibilities |
| --- | --- | --- |
| **Managed MSE Nacos** | Alibaba Cloud manages registry nodes, upgrades, console, and monitoring per edition | Choose Region/VPC/edition, permissions/endpoints, quotas, billing, SDK rollouts |
| **Self-deployed Nacos on ECS/ACK** | Full config control, easy local/offline lab testing | Cluster upgrades, database persistence, multi-node HA, backups, and security |
| **No Nacos, Kubernetes Service/DNS** | Fewer components for pure ACK | Routes/service networking, endpoint health, K8s observability |

**MSE** is Alibaba Cloud's option for managed Nacos. Running open-source Nacos locally on a laptop does not mean your cloud account has an MSE instance or production SLA.

### 2.3. MSE Editions and HA

Per Microservices Engine 2026 documentation:

- **Developer Edition** is typically **single-node**, aimed at development/testing, **not for production**.
- **Professional Edition** uses **three or more nodes** to provide HA for production systems; choose specs and benchmarks by connection counts/QPS/TPS.
- Newer documentation also describes **Enterprise Edition**, covering capabilities suited to Nacos 3.x and dedicated support levels. **Available editions vary by Region/engine version and purchase console**.
- Never assume the SLA/HA of one edition applies to another instance; check the SKU and current terms.

**Registry capacity is not measured in business orders/sec.** MSE Nacos QPS measures discovery/config protocol queries; actual HTTP order throughput flows through ALB/Gateway/ECS/ACK/RDS.

### 2.4. Differences from MSE Cloud-Native Gateway

- **MSE Nacos registry** stores/pushes **service instances**.
- **MSE Cloud-native Gateway** can **import services from Nacos, ACK, or other sources** to perform external/inter-app routing per design.
- **Spring Cloud LoadBalancer** can perform client-side selection inside service-to-service calls.
- **ALB/SLB** handles load balancing from clients into gateways/services.

A request may flow **ALB → Gateway → order-service → LoadBalancer → inventory-service**. Nacos does not replace ALB, gateway, authentication, WAF, or public DNS.

### 2.5. Do Not Mix Service Discovery and Configuration Management Client Settings

Example belonging to **discovery**:

~~~yaml
spring:
  application:
    name: inventory-service
  cloud:
    nacos:
      discovery:
        server-addr: 10.10.0.15:8848
~~~

If you want **Nacos Config**, add the config starter and declare **spring.config.import** per your Spring Cloud Alibaba version; do not expect Nacos config files to load automatically just because the discovery starter is present.

Specifically, **Spring Cloud Alibaba 2025.1.x dropped Spring Cloud Bootstrap support for Nacos**, and starting from **2023.0.1.3** documentation recommends **spring.config.import** over legacy approaches. Never copy `bootstrap.yml` from a Spring Boot 2.x tutorial into a newer branch without checking compatibility.

## 3. The namespace → group → service → cluster → instance Model

### 3.1. Service Identity Is a Tuple, Not Just a Name

In Nacos, identification scopes are:

~~~text
Namespace = shop-prod (separate ID)
  └── Group = ORDER_PLATFORM
       └── Service = inventory-service
            ├── Cluster = az-a
            │   ├── Instance 10.0.1.21:8081
            │   └── Instance 10.0.1.22:8081
            └── Cluster = az-b
                └── Instance 10.0.2.31:8081
~~~

**Namespace, group, and service name** define the discovery unit; **cluster** groups instances within a service (e.g., AZ, datacenter, or topology). **Instance** is one concrete endpoint.

| Attribute | Purpose | Notes |
| --- | --- | --- |
| **namespaceId** | Logically isolates environments/tenants | Use the **ID**, do not confuse with display name |
| **groupName** | Subdivides services inside the same namespace | Default is **DEFAULT_GROUP** |
| **serviceName** | Logical name consumers look up | Usually taken from **spring.application.name** |
| **clusterName** | Groups providers by AZ/deployment unit | Default **DEFAULT** |
| **ip** | Published provider address | Must be reachable by consumers |
| **port** | Port business service listens on | Not Nacos port 8848 |
| **metadata** | Version/zone/protocol/owner labels | Never include tokens/PII |
| **weight** | Instance weight | Effective only if the load-balancing policy reads it |
| **enabled** | Whether instance can receive traffic/discovery | Check per SDK/console |
| **healthy** | Registry health state | Does not prove every HTTP endpoint succeeds |
| **ephemeral** | Temporary instance tied to client lifecycle | Common for runtime apps |

Per Nacos docs, the default namespace is **public**, default group **DEFAULT_GROUP**, and default cluster **DEFAULT**. With **Spring Cloud Alibaba 2025.0.x** using the `public` namespace or empty namespace ID, documentation requires checking Nacos Server **3.x**; do not rely on old 2.x habits.

### 3.2. Namespace ID Differs from Display Name

In the MSE console:

~~~text
Namespace Display Name: shop-production
Namespace ID:           9e7f...-lab-example
~~~

The client must configure the **actual namespace ID** (using placeholders only on paper). Never enter the namespace display name when the API expects the ID. If a provider registers into the production namespace while the consumer points to **public**, the consumer may see **0 instances** even though both connect cleanly to the same registry.

### 3.3. Groups Prevent Service Collisions, Not Replace IAM

Two teams might both name a service **inventory-service**:

~~~text
shop-prod / ORDER_PLATFORM / inventory-service
shop-prod / LEGACY_PLATFORM / inventory-service
~~~

The consumer must specify the right group, otherwise it will look up the wrong service or return 503. Still, **logical separation via namespace/group does not automatically guarantee network isolation or access control**. You need MSE auth/RAM, VPCs, database grants, and app security.

### 3.4. Cluster Is a Topology Label, Not an MSE Registry Node

Instances of the same service can be assigned clusters **az-a** and **az-b**:

- Preferring local AZ helps reduce cross-zone traffic/latency when routing policies support it.
- Failover to another cluster is possible if local providers become unavailable per business tolerance.
- Nacos does not automatically force all consumer HTTP calls in AZ A to cluster `az-a`; supporting discovery/load-balancer/traffic governance policies are required.
- A **service cluster** is not the **Nacos server node cluster**. They are completely distinct concepts.

### 3.5. Weight, Metadata, and Actual Routing

In the MSE console, instance weight is an attribute stored with the provider to help design canary/traffic steering. However:

**Do not assume editing weight in the Nacos console makes default Spring Cloud LoadBalancer immediately split HTTP requests in that exact ratio.** Depending on the Spring Cloud Alibaba version and load-balancing implementation, the default may be round-robin or another strategy **that ignores weight**. To get weighted routing, confirm a **Nacos-aware rule/weighted supplier/MSE governance** is active and measure traffic.

Useful metadata:

~~~yaml
version: "v2"
zone: "az-a"
protocol: "http"
owner: "inventory-team"
environment: "prod"
~~~

Never store DB credentials, API tokens, customer details, or large dynamic payloads in metadata; MSE enforces a quota on total metadata size.

## 4. Lifecycle: Registration, Health, and Deregistration

### 4.1. Ephemeral Instance: The Common Case for Spring Boot

When a Spring Boot provider starts:

1. Initializes the Spring application context and web server per the framework version lifecycle.
2. Nacos discovery client connects to the registry and registers **service identity + IP + port + metadata**.
3. Nacos places the instance into the provider list when registration rules and current state are met.
4. Subscribed consumers receive the list or updates via client/server mechanisms.
5. When the provider scales down/stops, the SDK actively **deregisters** on clean shutdown; on connection drop or process crash, Nacos removes presence via client/timeout rules.

~~~mermaid
stateDiagram-v2
  [*] --> Starting
  Starting --> Registered: Client registers
  Registered --> Discoverable: Active / healthy per registry rules
  Discoverable --> Draining: Graceful shutdown begins
  Draining --> Deregistered: Unregister and drain
  Deregistered --> [*]
  Discoverable --> Disconnected: Pod crash / network loss
  Disconnected --> Discoverable: Reconnect + re-register
  Disconnected --> Expired: Lifecycle expiration / cleanup
  Expired --> [*]
~~~

**There is no single fixed timeout across all Nacos deployments** for removing dead instances. Nacos 1.x/2.x/3.x, ephemeral/persistent, gRPC connections, server-side settings, and MSE managed behavior all differ.

### 4.2. Important Differences Between Nacos 1.x and Nacos 2.x/3.x

| Client/Instance Type | How Presence Is Maintained | Consequence |
| --- | --- | --- |
| **Nacos client 1.x/legacy HTTP** | Periodic heartbeat/renewal to registry for ephemeral instances | Expires after multiple missed heartbeats per server policy |
| **Nacos client 2.x/3.x with gRPC** | Long-lived connection to server; ephemeral instances tied to connection lifecycle | Disconnect triggers reconnect and re-register/redo per SDK |
| **Persistent instance** | State persisted via server/management API | Does not vanish simply because an app process dies |

Per **Nacos Instance Lifecycle**, a reconnecting gRPC client restores service subscriptions/registrations from SDK redo data. For persistent instances, the server uses persistence paths/snapshots; do not treat persistent instances as "ephemeral with health checks disabled."

**Do not mix ephemeral and persistent instances under the same service identity** when the engine version sets service type at the service level. To change types, design a migration or separate identity rather than tweaking `ephemeral` on a few Pods.

### 4.3. Healthy, Enabled, and Readiness Are Three Different Concepts

| State | Decided Where | What Does It Mean? |
| --- | --- | --- |
| **healthy** | Registry health/connection/heartbeat or configured check | Nacos considers the provider present/eligible |
| **enabled/online** | Nacos console/management | Whether the instance is permitted to serve per policy |
| **readiness** | Spring Boot Actuator/Kubernetes probe/MSE governance | Application is ready to process business requests |
| **liveness** | App/Kubernetes process health | Whether the process needs to be restarted |
| **business correctness** | API/RDS/business reconciliation | Whether requests are processed accurately |

A Pod can be **Nacos healthy** because its gRPC connection is alive, while `readiness=false` during cache warming or RDS migration. Conversely, a Pod that lost network access to Nacos might still handle direct HTTP requests, yet new consumers will no longer see it.

**Never use Nacos healthy as a replacement for all Spring Boot and ACK health checks.**

### 4.4. MSE Nacos Timeouts Are Server-Managed

In **MSE Manage services (2026)** documentation, **service heartbeat timeouts and offline criteria** are determined by fixed server-side parameters in MSE Nacos; users cannot customize all timeout thresholds from the console as in self-managed Nacos.

To reduce traffic loss from stale providers:

- Proactively **take instances Offline or lower weight** via management controls where supported by version, ensuring load balancers pick up the change.
- Implement **graceful shutdown**: remove from routing before closing sockets and drain in-flight requests.
- Use **Spring Boot readiness** and MSE Microservices Governance if integrated and compatible.
- Ensure request timeouts/circuit breakers do not keep calling dead endpoints indefinitely.
- Check **Push track** to verify whether updates reached consumers.

MSE offers advanced **Graceful Start/Shutdown** when enabling Microservices Governance for eligible apps (e.g., Spring MVC/WebFlux on ACK); this feature is **not enabled automatically merely by using MSE Nacos registry**.

### 4.5. Graceful Shutdown Prevents Stale Routing

An ideal workflow during scale-in or new version deployment:

~~~mermaid
sequenceDiagram
  participant K as ACK/Operator
  participant P as Provider
  participant N as Nacos
  participant C as Consumer
  K->>P: SIGTERM / preStop
  P->>P: Stop accepting new requests
  P->>N: Deregister / mark offline via supported integration
  N-->>C: Instance list update
  P->>P: Drain in-flight transactions
  P-->>K: Exit after grace period
~~~

On Kubernetes, `preStop` and `terminationGracePeriodSeconds` structure draining, yet do not guarantee every Nacos client updates instantly. Account for **registry push propagation + client cache + in-flight network requests**. Never add a 1-second `preStop` sleep and claim zero 503s.

With Spring Boot:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**These are Spring Boot lifecycle/probe settings**, not an automatic Nacos deregistration command across all SDKs. Verify starter integration and actual shutdown behavior; MSE Microservices Governance provides dedicated graceful features when enabled.

### 4.6. Empty Push Protection: Increases Availability With Trade-offs

When the registry temporarily pushes an **empty** provider list, consumers could fail to reach any instance. MSE Nacos offers **empty-list protection**:

- Supported Nacos client versions can enable **namingPushEmptyProtection**.
- MSE Nacos servers support **forcePushEmptyProtectionForAllService** on corresponding versions.
- When the list suddenly drops to empty, the system can **retain the previous list** to prevent widespread outages.

However, **cached old lists may contain dead endpoints**. Empty push protection is a trade-off between **availability and membership accuracy**, not a cure-all for 503 errors. Monitor stale targets, timeout/retry budgets, and push tracks. Do not enable it blindly if security policy requires evicting a compromised instance from routing immediately.

Example **optional configuration—verify Nacos client compatibility**:

~~~properties
# Enable only after understanding impact and checking client/MSE version:
spring.cloud.nacos.discovery.namingPushEmptyProtection=true
~~~

### 4.7. Key Question: If the Registry Dies, Do Business Calls Fail Immediately?

Not necessarily. Many consumers hold a **local cached list** and keep calling known providers during brief registry disconnects. However:

- **New instances** not yet known will not be discovered.
- **Dead instances** may linger in cache.
- Restarting a consumer while the registry is unreachable may leave it without instance metadata.
- **Fail-fast, caching, and empty protection** behavior depends on version/config.

Design **MSE production HA, client caching, bounded retries/timeouts**, and a registry outage runbook; never treat local caches as a DR replacement for the registry.

## 5. Spring Boot, Spring Cloud Alibaba, and Nacos Versions Must Match

### 5.1. Why Should Old Maven Examples Not Be Used As-Is?

Some MSE docs show service registry connection examples using **Spring Boot 2.1.4.RELEASE + Spring Cloud Greenwich.SR1 + Spring Cloud Alibaba 2.1.1.RELEASE**. Those are **historical examples**, not recommendations for new 2026 production stacks.

Spring Cloud Alibaba publishes **release trains/BOMs** matching Spring Boot and Spring Cloud. Picking the wrong ones causes:

- `ClassNotFoundException`/`NoSuchMethodError` on startup.
- Spring Context failing to initialize Nacos discovery.
- Incompatible beans/auto-configuration.
- Nacos client/server gRPC protocol/authentication mismatches.
- Spring Cloud LoadBalancer failing due to missing starters.

### 5.2. Published Reference Matrix

According to **Spring Cloud Alibaba Release Notes – 2025.x branch**:

| Spring Cloud Alibaba | Spring Cloud | Spring Boot | Nacos component version in BOM |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0/3.5.x** | **3.0.3** |
| **2025.1.0.0** | **2025.1.0** | **4.0.0/4.0.x** | **3.1.1** |

**Table values come from release notes, not a guarantee that every MSE server engine is 100% compatible.** Check the Nacos **server engine version** in MSE, client protocols, Java runtime, and drivers; confirm current stable/patched versions before deployment.

In the labs below, we pin **Spring Boot 3.5.0 / Spring Cloud 2025.0.0 / Spring Cloud Alibaba 2025.0.0.0** to keep examples aligned rather than mixing Boot 4 code with Nacos 2.x.

### 5.3. Breaking Changes to Remember

- Spring Cloud Alibaba **2025.1.x** officially **dropped Spring Cloud Bootstrap support** in the Nacos module: do not configure via `bootstrap.yml` as in old docs.
- **2023.0.1.3 and above** use **spring.config.import** for Nacos Config instead of legacy `shared-configs`/`extension-configs`.
- With **2025.0.x**, when using the **public** namespace or empty ID, docs recommend/require **Nacos server 3.x**.
- Starting in **2025.0.x**, **Nacos Config/Discovery HealthIndicators** are **disabled by default**. To check registry connectivity in Actuator, intentionally set `spring.cloud.nacos.discovery.health-indicator.enabled=true`.
- **Never wire Nacos connection status into Kubernetes liveness probes**: if the registry/network flickers, overall `/actuator/health` could flip to DOWN and cause ACK to mass-restart Pods even while business logic is healthy. Use separate liveness/readiness endpoints and consider exposing registry health as metrics/alerts.
- Nacos Discovery client and Nacos Config client may use **two separate connection paths**: if using both, size MSE capacity accordingly.

### 5.4. Maven BOM for a Spring Boot 3.5 Service

~~~xml
<!-- pom.xml: LAB Maven module structure with release-train-aligned versions.
     Substitute approved java/versions from your compatibility matrix for production. -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.shop</groupId>
  <artifactId>inventory-service</artifactId>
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
  </dependencies>
</project>
~~~

For the **order-service consumer**, keep the same BOM and add:

~~~xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-loadbalancer</artifactId>
</dependency>
~~~

**Do not pin a custom version on the Nacos starter** once the BOM is imported, unless dependency management and compatibility are verified. With Java 21, confirm matching build/runtime images. A JAR compiled for Java 21 will not run on JVM 17.

### 5.5. Checking Dependency Resolution

When running in the lab, execute:

~~~bash
# Inside the application's Maven project (not during this authoring step)
mvn -q dependency:tree
mvn -q -DskipTests package
java -version
~~~

Verify there is **one** aligned `nacos-client` version, one Spring Cloud release train, and a consistent Spring Boot runtime. If the BOM changes, never bump `nacos-client` independently without testing server protocol/auth, gRPC, and startup.

## 6. MSE Nacos: Provisioning Instances, Networking, and Security

### 6.1. Workflow to Create an MSE Nacos Registry

In the **Alibaba Cloud MSE console** (operate only within authorized accounts/labs):

1. Identify the **Region** where ECS/ACK/SAE apps run and DR requirements.
2. Prepare **VPC and vSwitch**, ensuring IP capacity and network reachability.
3. Open **Microservices Engine → Microservices Registry → Instances → Create Instance**.
4. Select **Nacos engine** at a version supported by your chosen SCA client.
5. Choose **Developer Edition** for labs, **Professional/Enterprise** for production needs and available SKUs.
6. Choose node count/spec based on expected Nacos connections, QPS, TPS, and provider count.
7. Prefer **VPC private access**. Public endpoints only when genuinely required with whitelist/auth/TLS.
8. Attach **owner, environment, project, cost center** tags, and set budgets and access policies.
9. Once ready, copy the **Nacos private endpoint** and verify the namespace.
10. In **Service Management → Services**, services/instances appear only after apps run and register.

**Do not place apps and MSE in different Regions/VPCs assuming they connect automatically.** If using VPC peering/CEN/PrivateLink or cross-network paths, verify routing, CIDR overlap, and product limits.

### 6.2. Private Endpoint vs. Public Endpoint

| Component | Recommendation | Why |
| --- | --- | --- |
| ECS/ACK apps in same VPC | **MSE Nacos private endpoint** | Network isolation, low latency, appropriate cost |
| Local laptop development | Local lab Nacos or protected public endpoint | Avoid exposing production registry to the Internet |
| Internet access | Enable public bandwidth + whitelist only if needed | Increases attack surface and cost |
| Registry console | MSE enterprise console + RAM policies | Never expose unauthenticated open-source console |
| Credentials | Approved credential providers/secrets | Never embed AccessKeys in source code |

Per MSE docs, a public endpoint may only be created when **public bandwidth > 0** is configured; when using a public endpoint, add app IPs to the **whitelist**. With private endpoints, never publish a Pod's public IP as the business service address.

### 6.3. 8848 and gRPC 9848 Are Two Distinct Connection Paths

Nacos 2.x/3.x clients typically establish gRPC connections to the server. Per MSE upgrade/troubleshooting docs:

- **8848**: Nacos endpoint used to configure **server-addr** and HTTP-style APIs.
- **9848**: gRPC client communication port usually derived from port 8848 per Nacos client protocol.
- **9849**: typically related to internal/server-side communication; not exposed to app clients by default.

**Do not change `spring.cloud.nacos.discovery.server-addr` to `:9848` to fix errors.** Keep the configured server port at **8848**; the SDK calculates the gRPC port automatically when using the corresponding protocol. Verify exact endpoints/ports for your MSE instance version/edition and network design; if port 9848 is blocked by SG/firewall/Docker CIDR, apps may log "Client not connected, current status STARTING" even when 8848 works.

### 6.4. Network Testing from an ECS/ACK Pod

Lab check example (never pass credentials in public URLs):

~~~bash
# Placeholder—replace with your authorized actual MSE endpoint
getent hosts mse-nacos-private.example.invalid

# Test TCP from the consumer/provider Pod or ECS host itself
nc -vz mse-nacos-private.example.invalid 8848
nc -vz mse-nacos-private.example.invalid 9848
~~~

`nc` may not be installed in minimal containers; use approved debugging tools instead of installing arbitrary tools into production Pods. One successful TCP connect does not prove auth/namespace or service publishing works.

### 6.5. Docker Bridge/CIDR Overlap

MSE Nacos troubleshooting docs cite cases where the Docker bridge subnet **172.17.0.0/16** overlaps with a VPC subnet. Routes can then send gRPC traffic out the wrong interface:

- Compare the routing table inside Pods/nodes against the MSE endpoint's private IP ranges.
- Verify Kubernetes CNI/Pod CIDR/service CIDR and VPC/vSwitch do not overlap.
- Verify SGs/NACLs and DNS resolvers.
- For ECS Docker bridge networks, changing the **Docker bridge subnet** requires change approval as it can disrupt other containers.

Do not blindly edit `daemon.json` and restart Docker on production nodes from a troubleshooting snippet; assess all workloads first.

### 6.6. Sizing MSE Registry by Connections, Not Orders/Second

Per **MSE Estimate the capabilities of common instances (06/2026)**, example **Professional 3-node**:

| Instance specification | Security threshold connections (reference) | Security threshold QPS (reference) | Security threshold TPS (reference) |
| --- | --- | --- | --- |
| **1 vCPU / 2 GiB** | 600 | 600 | 300 |
| **2 vCPU / 4 GiB** | 1,200 | 1,200 | 600 |
| **4 vCPU / 8 GiB** | 2,400 | 2,400 | 1,200 |

**These are reference figures for a specific MSE version/edition; do not multiply by 3 when benchmarks already represent 3 nodes.** Docs note a Pod typically opens **one registry connection**, and if also using Config Center it may need **two connections**. When sharing one MSE instance for both registry and config, check capacity reduction rules or separate registry/config instances.

Example of 400 Pods using both Naming and Config:

~~~text
Expected connections ≈ 400 Pods × 2 = 800 connections
Add headroom for rolling updates, probes, failover
Choose MSE specification by connection/QPS/TPS thresholds,
not by the application's HTTP orders per second.
~~~

Test churn during ACK autoscaling; peak connections during rolling deployments can exceed steady-state Pod counts.

## 7. Lab A: Provider Registering into Nacos

### 7.1. Prerequisites

Need one of two environments:

- **MSE Nacos lab on Alibaba Cloud:** provisioned Region, VPC, namespace ID, endpoint, and network access from the app host.
- **Self-managed Nacos server in a private environment:** compatible with Nacos 3.x, authentication protected. Never use random public/demo servers on the Internet for real data.

Create a **lab namespace** with a recorded ID and group **ORDER_PLATFORM**. If using Spring Cloud Alibaba **2025.0.0.0**, prefer compatible Nacos 3.x per release notes. Do not provision paid cloud resources without budget and approval.

Example operator-provided environment variables:

~~~text
NACOS_SERVER_ADDR=mse-nacos-private.example.invalid:8848
NACOS_NAMESPACE_ID=namespace-id-created-in-console
~~~

**These are placeholders**, not real MSE endpoints. For local Nacos, the address is usually `127.0.0.1:8848`; ensure consumer and provider can actually reach that address **from where they run**. Inside a Pod, `127.0.0.1` is that Pod itself, not your laptop or the MSE server.

### 7.2. Provider inventory-service

Create a Maven project with the `pom.xml` from Section 5.4, using Java 21 and Spring Boot 3.5.0/BOM 2025.0.0. Add source code:

~~~java
package com.example.shop.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
~~~

A test REST endpoint requiring no RDS connection:

~~~java
package com.example.shop.inventory;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryController {
    @Value("${server.port}")
    private int port;

    @GetMapping("/api/stock/{sku}")
    public Map<String, Object> getStock(@PathVariable String sku) {
        // Mock data to observe load distribution, not real stock.
        return Map.of(
            "sku", sku,
            "available", true,
            "quantity", 15,
            "providerPort", port
        );
    }
}
~~~

### 7.3. application.yml for the Provider

~~~yaml
server:
  port: 18081
spring:
  application:
    name: inventory-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: ORDER_PLATFORM
        cluster-name: az-a
        metadata:
          owner: inventory-team
          environment: lab
          version: v1
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
~~~

`server-addr`, `namespace`, `group`, and `cluster-name` belong to Spring Cloud Alibaba Nacos Discovery. `NACOS_SERVER_ADDR` and `NACOS_NAMESPACE_ID` must hold valid values at startup; never commit secrets to files.

**IP/port registration:** By default Nacos Discovery picks a network interface address and web server port from the environment. On ECS with multiple NICs, container NAT, ACK Pods, or reverse proxies, the default address is sometimes **unreachable from consumers**. Only set `spring.cloud.nacos.discovery.ip/port` to a **genuinely routable** address after verifying networking—never hardcode `127.0.0.1` or a node IP as a quick hack.

### 7.4. Starting Two Instances with the Same Service Name

From the Maven project on Linux/macOS or an equivalent shell, after setting env vars:

~~~bash
mvn -DskipTests package

# Terminal A
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18081

# Terminal B
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18082
~~~

On one dev machine with two instances on different ports, Nacos registers two endpoints. If **two instances** share the same hostname/IP and port, the second server cannot bind and will not create a distinct instance properly.

**Do not run two processes in the same directory with shared file locks/sessions without checking**, and do not assume ports 18081/18082 are automatically open through Security Groups. On ECS/ACK, configure inbound networking properly so consumers can connect.

### 7.5. Viewing Provider Details in the MSE Console

Under **MSE → Microservices Registry → Instances → Instance Details → Service Management → Services**:

1. Select the configured **exact namespace ID**.
2. Find service name **inventory-service** under group **ORDER_PLATFORM**.
3. Open Service Details → **Provider**.
4. Verify **2 endpoints**, IPs and ports 18081/18082 (on the same dev host), cluster **az-a**, weight, enabled/healthy flags, and metadata.
5. If the console shows **1 instance** or an unexpected **127.0.0.1** address, check Nacos client logs and network interfaces.
6. If the service exists with **0 providers**, check **Hide Empty Services** in the console as well as application startup logs.

**Nacos Console does not open TCP listeners on behalf of applications.** A displayed instance still requires Spring Boot to listen on the published IP:port, firewalls to allow traffic, and endpoints to respond.

### 7.6. Testing Providers Directly

~~~bash
curl -sS http://localhost:18081/api/stock/SKU-001
curl -sS http://localhost:18082/api/stock/SKU-001
~~~

Illustrative response:

~~~json
{
  "sku": "SKU-001",
  "available": true,
  "quantity": 15,
  "providerPort": 18081
}
~~~

**Direct HTTP pass** only proves the provider is up on the local host. To test discovery end-to-end, invoke through the consumer in the next section.

## 8. Lab B: Consumer Finding Provider by Service Name

### 8.1. Creating order-service with an Aligned BOM

Create a new Maven project **order-service** with the same parent/BOM:

- Spring Boot **3.5.0**, Java **21**.
- Spring Cloud **2025.0.0**.
- Spring Cloud Alibaba **2025.0.0.0**.
- Dependencies: **spring-boot-starter-web**, **spring-boot-starter-actuator**, **spring-cloud-starter-alibaba-nacos-discovery**, **spring-cloud-starter-loadbalancer**.

Do not mix a Spring Boot 4 + Cloud 2025.1 consumer with a Boot 3.5 provider without checking APIs/schemas; Nacos discovery might still work, yet they represent two different compatibility surfaces.

### 8.2. application.yml for order-service

~~~yaml
server:
  port: 18090
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: ORDER_PLATFORM
        cluster-name: az-a
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

**Both provider and consumer must share the same MSE instance endpoint, namespace ID, and group** for the consumer to find `inventory-service` within the default scope. Nacos `cluster-name` may differ between caller and provider depending on traffic rules, while a **wrong namespace or group** typically yields an empty service list.

### 8.3. Spring Boot Main Class

~~~java
package com.example.shop.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

Normally, the Nacos Discovery starter auto-registers when the application context starts via auto-configuration. Older MSE docs sometimes explicitly add **@EnableDiscoveryClient**; in modern Spring Cloud this annotation is usually unnecessary for auto-configuration to activate. If the service does not appear, do not assume a missing annotation is the cause: check dependencies, config, namespace, and connectivity first.

### 8.4. Declaring a LoadBalanced RestClient.Builder

~~~java
package com.example.shop.order;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class ClientConfiguration {
    @Bean
    @LoadBalanced
    RestClient.Builder loadBalancedRestClientBuilder() {
        return RestClient.builder();
    }
}
~~~

Per **Spring Cloud Commons – RestClient as a LoadBalancer Client**, the **@LoadBalanced RestClient.Builder** bean uses Spring Cloud LoadBalancer to replace the logical host with an actual instance endpoint. Without the LoadBalancer starter, the client tries to resolve `inventory-service` via normal DNS and throws **UnknownHostException**, even when Nacos holds services.

### 8.5. Consumer HTTP Endpoint Calling inventory-service

~~~java
package com.example.shop.order;

import java.util.Map;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@RestController
public class OrderController {
    private final RestClient client;

    public OrderController(@LoadBalanced RestClient.Builder builder) {
        this.client = builder.build();
    }

    @GetMapping("/api/order-check/{sku}")
    public Map<?, ?> check(@PathVariable String sku) {
        return client.get()
            .uri("http://inventory-service/api/stock/{sku}", sku)
            .retrieve()
            .body(Map.class);
    }
}
~~~

**Note:** If the app defines both a **load-balanced RestClient.Builder** and a **default builder**, use the **@LoadBalanced qualifier** on injection to avoid picking the non-load-balanced builder by mistake.

The endpoint `http://inventory-service/...` is a **logical service URI**, not a public DNS domain. LoadBalancer selects an instance and rewrites the host/port. **No HTTP request is proxied through the Nacos registry**, even though Nacos supplied the list.

### 8.6. Sending Multiple Test Calls

~~~bash
mvn -DskipTests package
java -jar target/order-service-0.0.1-SNAPSHOT.jar

# In another terminal while inventory providers are running:
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/api/order-check/SKU-001
~~~

Observe **providerPort** alternating between **18081** and **18082** when both providers are discovered and load-balanced properly. **Do not expect strict 1-2-1 alternation**: strategy, caching, and request distribution must be measured empirically.

### 8.7. Using DiscoveryClient for Debugging

The consumer can inject the Spring Cloud **DiscoveryClient** interface to inspect the endpoints visible to the client:

~~~java
package com.example.shop.order;

import java.util.List;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DiscoveryDebugController {
    private final DiscoveryClient discoveryClient;

    public DiscoveryDebugController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/debug/inventory-instances")
    public List<String> instances() {
        List<ServiceInstance> instances =
            discoveryClient.getInstances("inventory-service");
        return instances.stream()
            .map(instance ->
                instance.getHost() + ":" + instance.getPort())
            .toList();
    }
}
~~~

**Enable debug endpoints only in lab environments or protect strictly with Spring Security/network ACLs.** Lists of IPs/ports/metadata are sensitive infrastructure details; never expose them directly to the Internet.

If the debug endpoint shows **two instances** yet calling through LoadBalancer still returns 503:

- Does the instance have an unreachable IP?
- Is the provider listening on the right port?
- Is a cluster/service selection policy filtering out all providers?
- Are the Spring Cloud LoadBalancer bean/starter properly wired?
- Are client-side caches stale or health filters dropping instances?

### 8.8. Common Mistake: Treating Service Name as a Public Hostname

`http://inventory-service` only works inside clients configured with **service discovery + LoadBalancer** or matching Kubernetes DNS. Typing that URL on a laptop without a Nacos client or DNS entry fails to resolve the host. Nacos **does not automatically install DNS records** for every app or user workstation.

## 9. ECS/ACK Deployment: Registered IPs Must Be Reachable from Consumers

### 9.1. ECS: Multiple NICs, Private IPs, and Firewalls

Suppose `inventory-service` runs on ECS inside a VPC:

~~~text
ECS private IP: 10.0.1.21
App HTTP port: 8081
Nacos MSE endpoint: mse-nacos.private.example.invalid:8848
~~~

Verify:

1. Spring Boot `server.address` listens on the appropriate interface (usually all interfaces depending on app config).
2. Nacos published IP is **10.0.1.21** or a VPC address reachable by consumers.
3. ECS Security Group allows ingress on port **8081** from the required consumer security groups/CIDRs.
4. ECS app has outbound access to **MSE Nacos 8848/9848** and working DNS resolution.
5. MSE auth/namespace/group match.

If the provider registers `127.0.0.1:8081`, a consumer on another ECS instance tries calling **its own** localhost and fails. If the provider registers a public IP even though intra-VPC private IPs are reachable, inspect NAT/egress/security settings.

### 9.2. ACK: Pod IPs, Kubernetes Services, and Nacos

On ACK, each Pod has a **Pod IP**, which is reachable only when **CNI/VPC networking** allows it. Questions before using Nacos:

- Does the provider register its **Pod IP or Node IP**?
- Is the consumer running in **the same ACK cluster, a different VPC, ECS, or SAE**?
- Do Network Policies and SGs allow consumers to call `Pod IP:containerPort`?
- Does Pod IP change on scaling/restarts, and does the old instance deregister cleanly?
- Does K8s readiness align with when Nacos registers the service?
- Are you using **MSE Microservices Governance** or only the Nacos Discovery client?

**Never register `Node IP + containerPort` by default for all Pods**: Node IPs do not forward to a Pod's containerPort without NodePort/hostNetwork/proxies configured. If multiple Pods register the same `NodeIP:8080` without node-level routing, consumers call the wrong target.

### 9.3. Illustrative ACK Deployment Manifest

~~~yaml
# Lab fragment: add actual image, namespaces, serviceAccount,
# imagePullSecrets, secretProvider, and network policies before deploying.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-service
  namespace: shop-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inventory-service
  template:
    metadata:
      labels:
        app: inventory-service
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: inventory-service
          image: registry.example.invalid/shop/inventory-service:lab-v1
          ports:
            - containerPort: 8081
          env:
            - name: NACOS_SERVER_ADDR
              value: mse-nacos-private.example.invalid:8848
            - name: NACOS_NAMESPACE_ID
              value: replace-with-namespace-id
            - name: SERVER_PORT
              value: "8081"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8081
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8081
            initialDelaySeconds: 15
            periodSeconds: 10
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

**This is an incomplete illustrative deployment—do not apply as-is**: registry endpoints and namespaces are placeholders; verify security, TLS/credentials, and ensure container port matches `server.port`. **Kubernetes `readinessProbe` does not automatically update Nacos `healthy`** without explicit integration/gating.

### 9.4. Pod Scaling Can Overload the Registry

When the autoscaler jumps from 50 → 500 Pods:

- Nacos receives more providers, connections, and subscription updates.
- MSE instances have QPS/TPS/connection limits.
- Simultaneous restarts cause a **registration storm**; stagger rollouts/scaling.
- Consumer service lists receive rapid bursts of updates, increasing client CPU/GC.
- Never use Nacos registry to publish per-request telemetry or user sessions.

**ACK autoscaling does not check MSE registry quotas.** Capacity planning must include client counts and rolling overlap, not just RDS/CPU.

### 9.5. When to Choose Kubernetes Service Over Nacos?

| Condition | Typically Suitable Approach |
| --- | --- |
| All apps inside one ACK cluster, standard HTTP only | Kubernetes Service/DNS may suffice |
| Mixed Spring Cloud Alibaba services across ECS + ACK + SAE | MSE Nacos unifies the registry |
| Need metadata/gray routing governance | Nacos + MSE governance where appropriate |
| Need Internet API exposure with TLS/WAF | ALB/API Gateway; do not expose Nacos |
| Need K8s-native routing/mesh | Kubernetes Service/mesh/Ingress; Nacos may be unnecessary |

Do not create **two competing sources of truth** (Kubernetes Endpoints and Nacos IPs) for the same traffic path without clear rules on which discovery source consumers use.

## 10. Nacos Authentication, RAM, TLS, and Secure Configuration

### 10.1. Four Permission Layers Not to Confuse

| Scope | Management System | Question to Answer |
| --- | --- | --- |
| **Cloud resource management** | Alibaba Cloud RAM/ActionTrail | Who can create, release, or modify MSE instances or namespaces? |
| **Nacos naming access** | MSE Nacos access authentication/permissions | Which clients can register, discover, or manage services? |
| **Network reachability** | VPC, vSwitch, SG, ACL, whitelist, TLS | Which ECS/ACK Pods can reach the registry and providers? |
| **Business authorization** | Spring Security/API gateway/RDS grants | Who can call inventory endpoints and modify stock? |

**An app registering into Nacos successfully does not mean callers have business authorization.** Service names and metadata do not authenticate or authorize REST endpoints. Protect APIs with Spring Security, service-to-service identity/mTLS, or equivalent security controls per your threat model.

### 10.2. Enabling MSE Nacos Naming Authentication Properly

**Enable Nacos access authentication** and **Secure Nacos with Console & Client Authentication (2026)** docs explain:

- Authentication for **registry/naming** and **configuration center** can be toggled/configured **separately**.
- Server parameters like **NamingAuthEnabled** and **ConfigAuthEnabled** govern feature scope by version.
- **New MSE Nacos engines may have access authentication disabled by default.** Never treat VPC restriction as sufficient authentication.
- MSE supports **Alibaba Cloud credential providers**, Secrets Manager, and dynamic credential retrieval.
- Spring Cloud Alibaba requires the matching version and may require **nacos-client-mse-extension** for certain authentication/credential retrieval methods.
- Enabling authentication on an instance serving live legacy clients must be **planned in phased batches** to prevent simultaneous registration loss across all clients.

**Never share one Nacos admin account across all production microservices.** A consumer needing only discovery can hold narrower permissions than a provider publishing instances, where supported by engine/version/policy.

### 10.3. Conceptual Example for Non-Hardcoded Credentials

Credential access methods vary across **Nacos 2.x/3.x**, MSE engines, and `nacos-client-mse-extension`. MSE docs cite properties/env vars such as:

~~~properties
# Property name example from MSE authentication guides;
# effective only if supported by extension/version/credential provider.
spring.cloud.nacos.discovery.alibabaCloudCredentialsUri=__APPROVED_CREDENTIAL_PROVIDER_URI__
~~~

Some deployments use **ALIBABA_CLOUD_CREDENTIALS_URI**, **ALIBABA_CLOUD_SECRET_NAME**, or STS/RAM roles per specific documentation. We omit static AccessKey/SecretKey examples to avoid encouraging long-lived hardcoded keys.

If the project lacks the extension or uses a different MSE authentication mode, the property above may **not be recognized**; verify exact docs and test credential rotation in a lab. Never assume adding a property name enables authentication on the Nacos server.

### 10.4. Open-Source Nacos Console May Not Be Protected as You Expect

Per **MSE Nacos open source console (07/2026)**:

- On specified MSE Nacos **1.x/2.x** versions, the open-source console may **lack authentication**, even when enabled; newer versions disable the console by default and require manual activation.
- On Nacos **3.x**, options exist to enable the console and set a password.
- Alibaba Cloud recommends managing via the **MSE enterprise console**; if the open-source console is required, restrict IPs/whitelists and audit access.

**Never expose Nacos port 8848/console to the Internet without whitelists/auth.** Never put the MSE VPC endpoint into public DNS merely for debugging convenience.

### 10.5. TLS for Registry vs. Business Transport

Evaluate two separate connections:

~~~text
Spring Nacos client   -- TLS/auth --> MSE Nacos endpoint
Spring order-service  -- TLS/mTLS? --> inventory-service business endpoint
~~~

MSE Nacos supports TLS per edition/engine version, though client certificate/trust store setup may differ. **Enabling registry TLS does not encrypt REST calls between microservices.** When handling sensitive data, consider mTLS/mesh or service-boundary TLS; a private VPC alone never replaces authentication.

### 10.6. Nacos Metadata Has Size Limits

MSE enforces metadata size quotas. **Manage services (08/2026)** docs note a default limit of **4,096 bytes** and bounded quota increase paths. Sending excessive metadata can trigger **publish nacos metadata failed**.

Keep metadata concise and stable:

~~~yaml
version: "1.2"
zone: "az-b"
owner: "inventory-team"
protocol: "http"
~~~

**Never store dynamic request headers, JWTs, secrets, customer IDs, or thousands of routes in service metadata.** Those values expose to subscribers and drive up QPS/update churn.

## 11. Observability: Seeing the Full Registration and Discovery Path

### 11.1. Four Signals to Inspect Together

A successful service call requires:

1. **Registration:** Provider appears in the registry under the right namespace/group/service and IP:port.
2. **Discovery:** Consumer actually holds the expected instance list.
3. **Reachability:** Consumer can reach the selected `IP:port` over the network.
4. **Business readiness:** Provider returns valid results within timeout and error budgets.

~~~mermaid
flowchart TD
    A["HTTP call to inventory-service fails"] --> B{"Provider in MSE Nacos?"}
    B -- "No" --> C["Check starter, startup log, endpoint 8848/9848, auth"]
    B -- "Yes" --> D{"Consumer sees instances?"}
    D -- "No" --> E["Check namespace/group, subscriber push, cache, LB"]
    D -- "Yes" --> F{"Direct IP:port reachable?"}
    F -- "No" --> G["Pod/ECS IP, SG, VPC, CNI, port, TLS"]
    F -- "Yes" --> H{"Business endpoint healthy?"}
    H -- "No" --> I["Actuator readiness, RDS, timeout, circuit breaker"]
    H -- "Yes" --> J["Check client LB selection/filter/retries"]
~~~

### 11.2. MSE Console for Instance Details and Push Track

**MSE Manage services (2026)** docs describe:

| Console Section | Observed Data | When to Use |
| --- | --- | --- |
| **Services list** | Service name, group, provider/cluster counts | Does the registry hold the service? |
| **Service Details → Provider** | IP, port, cluster, weight, healthy/enabled, metadata | Did providers register the right addresses? |
| **Service Details → Subscriber** | Client IP, SDK version, app name | Are consumers subscribed? |
| **Push track** | Timestamps, push targets, service/group, instance counts | Did service list changes reach consumers? |
| **Instance Basic Information** | Node/engine status, version, endpoints | Is the MSE cluster healthy? |
| **Metrics/CloudMonitor** | Connections/QPS/TPS/CPU/alerts per edition | Is the registry within capacity and HA? |

**Push track verifies the server pushed updates**, yet does not prove the client sent HTTP requests to the right endpoint; monitor both application and network layers.

### 11.3. Metrics at the Nacos Layer and Application Layer

| Layer | Metric | Purpose |
| --- | --- | --- |
| MSE Nacos | Node availability/health | Is the registry cluster available? |
| MSE Nacos | Connected clients/connections | Is there a connection storm during rollouts? |
| MSE Nacos | QPS/TPS, protocol errors | Is registration/discovery load spiking? |
| MSE Nacos | Registered services/provider count | Did providers drop suddenly? |
| MSE Nacos | Registry event push delay/errors | Are membership updates lagging? |
| Spring app | Nacos client connected/reconnect errors | Is the app connected to the registry? |
| Consumer | ServiceInstance count per service | Is it seeing 0 instances or a stale list? |
| Business HTTP | 2xx/4xx/5xx, p95/p99, request timeouts | Are actual business calls succeeding? |
| ACK/ECS | Pod restarts/readiness/CPU/network | Is the provider process having issues? |
| RDS/OSS | Database/API errors and timeouts | Is a provider healthy in Nacos yet failing downstream? |

**Metric names and dashboards vary by MSE edition/engine version and ARMS/CloudMonitor/SLS integration**; do not expect every metric to appear on a single screen automatically.

### 11.4. Logging the Registration Lifecycle

In providers/consumers, log or emit metrics for:

- Application name, namespace/group/service/cluster (without printing secrets).
- Registry endpoint (mask sensitive parts if any).
- Published instance IP/port.
- Nacos client version and connection/reconnect status.
- Registration/deregistration timestamps and selected instance counts/hosts.
- Spring Boot readiness/health and HTTP error codes.
- Request trace/correlation IDs for business calls.

However, do not leave Nacos SDK `DEBUG` logging running indefinitely in production if logs capture endpoint metadata/credentials; use sampling and enforce retention policies.

### 11.5. End-User SLOs

Example for `order-service` calling `inventory-service`:

~~~text
Service-level SLO (lab):
  99.9% inventory calls succeed within 500 ms over 7 days
  No request routed to a deregistered instance beyond approved grace window
  Registry connection errors alert within 5 minutes
  Unexpected zero providers for critical service triggers incident
  Single-AZ provider failure should not result in sustained outage
~~~

These figures are **illustrative targets**, not Nacos/MSE SLAs. MSE managed HA and local caches mitigate registry outages, yet real business call testing remains necessary.

### 11.6. Actionable Alerts

| Trigger | Reference Severity | Recipient | First Step |
| --- | --- | --- | --- |
| Service provider count drops 3 → 0 | P1 | App owner + MSE operator | Check Pod restarts, registry connection/namespace |
| Nacos connected clients drop en masse | P1 | Platform | Check registry nodes, VPC/DNS/gRPC |
| Consumer discovery list empty while Providers = 3 | P1 | App | Check group/namespace/subscriptions/cache |
| Registry gRPC connect errors rising | P1/P2 | Network/platform | Port 9848/CIDR/TLS/SDK |
| HTTP 503 while service list still shows 3 | P1 | App + networking | LB/selected IP:port/readiness |
| Rollout spikes 5xx | P1 | SRE/app | Halt rollout, graceful drain |
| Provider metadata publish errors | P2 | App/platform | Metadata size/version quota |
| MSE QPS/TPS/connections near security threshold | P2 | Platform/cost | Capacity plan/scale MSE |

Do not page on `provider count = 0` for intentionally stopped lab services; use environment labels, expected replicas, maintenance windows, and calendars to reduce alert noise.

## 12. Troubleshooting Nacos and Spring Cloud Alibaba

### 12.1. Symptom-Based Error Table

| Symptom | Common Cause | Check / Fix |
| --- | --- | --- |
| Provider runs yet service not visible | Missing starter, registration disabled, wrong server-addr | Dependency tree, app logs, effective config |
| Service appears in Public namespace instead of lab | Wrong **namespace ID** | Compare console namespace ID and property |
| Service name differs from expected | Wrong `spring.application.name` or profile override | Read effective property, app startup |
| Only one instance appears | Two apps on same IP:port or one failed to start | Provider list IP:port, server bind logs |
| Nacos connected yet 0 providers | Different group/namespace or service unregistered | Verify full service identity |
| 503 No instances available | Empty/filtered consumer list, client cache, or LB | DiscoveryClient debug, subscription/push |
| `UnknownHostException inventory-service` | Non-load-balanced HTTP client | LoadBalancer starter, `@LoadBalanced` bean |
| Connect timeout to provider IP | Wrong Pod/Node IP, SG/CNI/routing | Direct `curl`/`nc` from consumer |
| Connection refused | Provider port not listening or app crashed | Process/listen port/readiness |
| Nacos gRPC connection STARTING | Port 9848 blocked, incompatible version | Private DNS/SG, gRPC connectivity |
| Heartbeat unhealthy | Client disconnect, app GC/network, or server health rules | MSE health, SDK errors, CPU/GC |
| Nacos healthy yet API returns 500 | RDS/OSS dependency or business bug | Actuator readiness, traces |
| Instance disappears after tens of seconds | Ephemeral renewal/connection interrupted | Client SDK/gRPC/heartbeat logs |
| Instance persists after app dies | Persistent service/instance or cache | Service type, metadata, consumer cache |
| Weight edited yet traffic split unchanged | Default Spring Cloud LB ignores Nacos weight | LB strategy/MSE governance |
| Canaries routed to wrong version | Metadata/cluster filters not applied | Routing rules, consumer cache, traffic sampling |
| Registry API unauthorized | MSE Nacos naming auth not granted properly | Credential provider/RAM/auth logs |
| Enabling auth breaks all app registration | Old client SDK or missing credentials | Compatibility matrix, phased rollout |
| Stale service list after scale-in | Nacos push delay/cache, non-graceful shutdown | Push track, Spring lifecycle, drain policy |
| High MSE metrics after ACK scale | Connection churn/registry QPS | MSE sizing, staggered rollout |
| Metadata publish failed | Metadata size exceeds quota | Trim fields, request quota if justified |
| 2025.x client fails to load Config Center | Legacy bootstrap/shared-configs | `spring.config.import` and right starter |
| Public namespace fails on SCA 2025.0.x | Nacos server incompatible with public namespace behavior | Nacos 3.x and version review |

### 12.2. Scenario 1 — Port 8848 Connects, Yet 9848 Fails

Observation:

~~~text
Spring Boot startup:
  Nacos client not connected, current status STARTING
TCP 8848: OK
TCP 9848: FAIL
~~~

Resolution:

1. Confirm **MSE Nacos engine/client versions**.
2. From the provider Pod/ECS itself, resolve registry DNS to the private endpoint.
3. Test TCP to **both 8848 and 9848** from inside the workload, not from a laptop in another VPC.
4. Inspect Security Groups/NACLs/routes; check Docker bridge/CNI subnet overlap.
5. Check credentials/TLS separately if TCP succeeds yet authentication fails.
6. **Keep `server-addr` at `:8848`** so the Nacos client derives the gRPC port automatically.
7. Restart the lab app after fixing network/auth and inspect the registry list.

**Never change 8848 to 9848** or open firewalls to `0.0.0.0/0` to mask the error.

### 12.3. Scenario 2 — Consumer Returns 503 Even Though Nacos Has Providers

Investigate in order:

1. Same **MSE instance, namespace ID, and group**?
2. Does `DiscoveryClient` in the consumer see `inventory-service` instances?
3. Are those instances healthy/enabled and in the expected cluster?
4. Are **Spring Cloud LoadBalancer starter** and `@LoadBalanced RestClient.Builder` wired properly?
5. Is the selected `IP:port` reachable from the consumer's VPC?
6. Did Spring Boot's web server bind the right port and pass readiness?
7. Is caching/empty-list protection retaining stale endpoints?
8. Are an API gateway/ALB or Spring Retry/circuit breakers returning 503 before reaching the provider?

If **`DiscoveryClient` sees 0** while MSE console shows providers, check discovery config and subscriptions first. If **`DiscoveryClient` sees 3** yet TCP connections fail, fix provider IP/port/networking instead of scaling up the MSE instance spec.

### 12.4. Scenario 3 — One AZ Fails, Consumer Keeps Sending Traffic to Dead Pods

This is a membership propagation and graceful routing challenge:

- Pods lose power/network without a chance to deregister proactively.
- Nacos must detect client disconnect/health failure per server rules.
- MSE pushes membership updates and consumers refresh their caches.
- In-flight HTTP requests can still fail even once the new list converges.

Mitigation:

1. Deploy multi-AZ providers and MSE production HA.
2. Configure short connect timeouts, bounded retries for **idempotent operations**, and circuit breakers.
3. Ensure consumers still have instances in healthy AZs.
4. Use MSE Microservices Governance **graceful start/shutdown** during planned stops/rollouts when enabled.
5. Monitor errors/latency and inspect Push track.

**Never blindly retry payment/inventory-mutation POSTs** across another provider on timeout if the transaction may have already committed. Attach idempotency keys and verify outcomes.

### 12.5. Scenario 4 — Changing Nacos Weight Does Not Produce Expected Canary Split

Suppose:

~~~text
inventory-service v1: weight 90
inventory-service v2: weight 10
Expected by operator: 90% / 10%
Actual with default round-robin LB: may be close to 50% / 50%
~~~

**Weight is Nacos metadata/configuration**, not an automatic contract enforced by every load balancer. Check the Spring Cloud LoadBalancer implementation, Nacos-specific rule, or MSE traffic-governance policy in use, and ensure sufficient sample size. For version-aware canarying, use service metadata/version routing with a unified policy rather than editing weights alone.

### 12.6. Scenario 5 — Nacos Server Temporarily Unavailable

When an MSE instance/route fails:

- **Provider registration/renewal** may fail.
- **Consumer subscriptions** miss instance updates.
- Some clients may keep using cached lists temporarily, though freshness is not guaranteed.
- Apps starting fresh during the outage may lack initial instances and fail requests.
- If both Nacos and RDS are down, scaling MSE specs will not fix business DB failures.

Runbook:

1. Check MSE node status, CloudMonitor connections/QPS, and recent upgrades.
2. Check private endpoint DNS, networking, TLS/auth, and ports 8848/9848.
3. Never release/recreate a production MSE instance as a "quick restart."
4. Verify consumers hold usable cached endpoints and providers pass business health.
5. Engage MSE support/incident workflows if the registry cluster is unhealthy.
6. After recovery, verify re-registrations, subscriber counts, push tracks, and end-to-end calls.

### 12.7. Scenario 6 — Service Registers Wrong IP on ACK

Nacos displays:

~~~text
inventory-service 127.0.0.1:8081
Consumer Pod order-service: 10.0.3.11
~~~

Calls to `127.0.0.1` from the **consumer** cannot reach a provider in another Pod. Actions:

1. Inspect actual `podIP`, `hostIP`, `containerPort`, and CNI networking.
2. Verify reachability from the consumer Pod to **`provider Pod IP:port`**.
3. Review Spring Cloud Alibaba published host selection and multi-NIC/NAT behavior.
4. If using a proxy/ServiceIP, prove the proxy listener exists and routes properly.
5. Never hardcode `podIP` in a ConfigMap since restarted Pods get new IPs.

**Registered IP correctness is part of data plane correctness.** Never rely on Nacos server connection success alone as verification.

### 12.8. Short Runbook Template for a 503 Incident

~~~text
Incident: order-service → inventory-service 503

0) Record UTC time, request ID, caller/callee, Nacos namespace/group
1) Provider count in MSE console?
2) Provider healthy/online and IP:port?
3) Subscriber/Push track includes consumer?
4) Consumer DiscoveryClient sees instances?
5) LoadBalancer bean/starter properly active?
6) Direct TCP/HTTP from consumer to selected IP:port?
7) Provider readiness, dependencies, traces?
8) Recent rollout/scaling/network/auth changes?
9) Mitigate: halt rollout/restore config/healthy providers
10) Verify end-to-end p95/error budget, not just registry state
~~~

When **authorization/network changes** occur, inspect ActionTrail/MSE audits and Security Group rules. Never reset an entire Nacos namespace or delete production services just to "retry."

## 13. High-Availability Architecture, Nacos Upgrades, and Registry Migration

### 13.1. HA Requires at Least Two Layers

A highly available system needs:

1. **Nacos registry HA:** MSE edition/nodes, multi-zone networking, and connection capacity aligned with current SLAs.
2. **Business provider HA:** `inventory-service` running multiple instances across AZs with sufficient compute and ready RDS/OSS/Tair/queue dependencies.
3. **Consumers:** bounded retries, circuit breakers, graceful shutdown, and stale cache policies.
4. **Network:** VPC endpoints/DNS, Security Groups, and routes with no single-instance bottleneck.
5. **Data:** RDS HA/backups and transaction-loss safeguards.

**Registry HA does not turn a single-instance service into HA.** Likewise, 10 `inventory` Pods will all fail simultaneously if they share one unavailable database.

### 13.2. Running MSE Nacos Across Region and AZs

A production layout:

~~~mermaid
flowchart TB
    subgraph VPC["Alibaba Cloud VPC / Region A"]
      subgraph AZA["AZ A"]
        INV1["inventory Pod A"]
        ORD1["order Pod A"]
      end
      subgraph AZB["AZ B"]
        INV2["inventory Pod B"]
        ORD2["order Pod B"]
      end
      MSE["MSE Nacos Professional / HA nodes"]
    end
    INV1 -. "register" .-> MSE
    INV2 -. "register" .-> MSE
    ORD1 -. "discover" .-> MSE
    ORD2 -. "discover" .-> MSE
    ORD1 --> INV1
    ORD1 --> INV2
    ORD2 --> INV1
    ORD2 --> INV2
~~~

In this diagram, MSE is a **managed registry cluster**, not a single business instance. Pick node counts/editions per product specs—do not draw three nodes and assume single-node MSE Developer shares the same resilience.

### 13.3. Rolling Upgrades and Graceful Start

Per **MSE Graceful start (08/2026)**, capabilities include:

- **Delayed registration:** waits for application initialization to finish before entering traffic lists.
- **Low-traffic warm-up:** throttles initial traffic on fresh startups.
- **Service readiness probe:** verifies the provider is genuinely ready.

To use these features with ACK/ECS apps, verify **MSE Microservices Governance is enabled** for the workload with compatible rules. Standalone Nacos registry **does not provide all of those features automatically** via the starter alone.

Rollout procedure:

1. Record baseline Nacos provider counts, consumer error/p95, and resource usage.
2. Choose `maxUnavailable` and replica counts sufficient to absorb the rollout.
3. Start v2 Pods without opening full traffic before readiness passes.
4. Once MSE/Nacos holds v2 endpoints and consumers receive updates, open traffic per compatible rules.
5. Gradually ramp traffic while watching HTTP errors, p95, and RDS/SLS.
6. Take v1 Pods offline/deregister, drain in-flight work, then stop.
7. If rolling back, restore v1 in the same namespace/group and verify metadata/traffic policies.

**Do not equate rolling back the application with rolling back the Nacos engine version.** Engine upgrades carry constraints and may not support downgrades; keep a dedicated client compatibility plan.

### 13.4. Nacos Engine Upgrades Require Client Compatibility Checks

Per **MSE Upgrade Nacos engine version (10/2026)**:

- Verify source/target engine versions and Nacos client SDKs.
- Nacos **2.x** clients require gRPC connectivity and can log `Connection is unregistered / STARTING` if port 9848 is blocked.
- When switching versions/editions, MSE may run internal synchronization steps; clients must not spin/retry aggressively.
- Docs note **Developer ↔ Professional** switches are not always arbitrary across SKUs; check limits and quotes before changing editions.
- Run **staging compatibility tests** with your Spring Cloud Alibaba BOM covering both Naming and Config if used.

Never upgrade Nacos SDK 1.x → 3.x simultaneously with Spring Boot 2.x → 4.x, VPC changes, and enabling auth in **one** production deployment; you will not know which layer broke.

### 13.5. Migrating Self-Managed Registry to MSE Nacos

MSE provides **Registry migration (2026)** guides, including **MSE Sync** for supported registry sources (self-managed Nacos, Eureka/Consul/SAE/EDAS depending on scenario).

Conceptual workflow:

~~~mermaid
flowchart LR
    OLD["Self-managed Nacos"] -->|"MSE Sync (supported cases)"| NEW["MSE Nacos"]
    OLD -. "Old client registrations" .-> APPS["Spring Cloud Apps"]
    NEW -. "New client registrations" .-> APPS
    APPS --> BIZ["HTTP service-to-service calls"]
~~~

Steps:

1. Inventory **namespaces, groups, services, provider/consumer counts**, metadata, health, weights, and config center dependencies.
2. Confirm engine compatibility between source registry and MSE target; MSE Sync has scopes/limitations.
3. Set up connectivity/credentials and synchronize services per docs.
4. Reconcile provider lists/instance identities/metadata on the target, avoiding invalid duplicate registrations.
5. Shift **consumer discovery endpoints** in small batches while watching lookup/HTTP errors.
6. Move providers to the new registry using an approved dual-registration/sync policy to prevent conflicting identity sources.
7. Monitor Push track, client caches, expired instances, and business SLOs.
8. Retain a rollback window and path back to the old endpoint while supported; afterward terminate Sync and retire the old registry per ownership.

**Never simply change `server-addr` on hundreds of Pods and immediately delete self-managed Nacos.** MSE Sync does not automatically migrate every config, secret, service policy, or app client state; plan Naming and Config Center migrations separately.

### 13.6. Cross-Region Disaster Recovery

If Region A loses its entire VPC/MSE:

- MSE Nacos in Region A cannot act as DR despite multi-node HA within that Region.
- Region B applications need a **Region B registry** or architectural discovery alternative plus recoverable service data.
- Databases, OSS, queues, certificates, RAM/KMS, and DNS/traffic cutover also need DR; Nacos does not replicate them for operators.
- Service IPs/ports from Region A do not work in Region B; consumer discovery lists must be rebuilt/synced to Region B networking.
- Drill **failover/failback** including stale endpoints and RDS writer ownership, not just pinging the registry.

**Never stretch a self-managed Nacos cluster across two Regions** without understanding CP/AP consistency paths, latency, and network partitions. Separate DR architectures, testing, and cutover runbooks are normally required.

## 14. MSE Cost Control and Capacity Planning

### 14.1. How Are Managed MSE Instances Billed?

Per **MSE Common instance billing (2026)**, factors include:

| Cost Component | Meaning |
| --- | --- |
| **Engine specification** | CPU/memory of the MSE Nacos instance |
| **Node count** | Developer single node / Professional multi-node |
| **Billing model** | Pay-as-you-go or subscription per SKU |
| **Public bandwidth/network** | Charged when public access or transfer applies |
| **Microservices Governance** | May carry separate pricing/quotas depending on features |
| **ARMS/CloudMonitor/SLS** | Monitoring/logging, retention/queries |
| **ACK/ECS/RDS/OSS** | Compute and app dependencies outside registry charges |

**Never assume a fixed USD price** since pricing varies by Region, SKU, edition, time, and discounts. Use the MSE purchase page/pricing calculator for real estimates.

### 14.2. Connection Calculation Example

Assumptions:

~~~text
inventory-service:       100 Pods
order-service:           200 Pods
payment-service:          50 Pods
shipping-service:         50 Pods
Total:                   400 Pods

Only naming:
  ≈ 400 registry connections

Naming + config:
  ≈ 800 connections, subject to SDK/version behavior

During 25% rolling overlap:
  potential connections may increase further
~~~

When sizing MSE, account for **connection limits, QPS, TPS, provider counts, update churn, and headroom**—never pick specs from average Pod count alone. MSE docs note that when one instance serves both Naming and Config, capacity allocation adjustments or separate instances may be required; do not apply Naming-only benchmarks unaltered to combined workloads.

### 14.3. A Small Registry With Excessive Metadata Can Still Overload

Pod count alone does not determine load. QPS/TPS climb when:

- ACK autoscaler continuously creates/deletes Pods.
- Consumer code manually polls service lists too often instead of using SDK subscribe/cache.
- Network instability causes widespread re-registrations.
- Configuration Center continuously refreshes files.
- Metadata is republished excessively.
- Most clients boot simultaneously after maintenance.

Actions:

- Optimize app registration/subscription lifecycles.
- Avoid startup storms and stagger rollouts.
- Enable per-node/connection/churn monitoring.
- Use appropriate MSE HA/specs.
- Minimize unnecessary metadata and polling.

### 14.4. Cost Guardrails

1. Separate **lab/staging/prod MSE** or at least namespaces and permissions per policy; **namespaces do not lower the cost of a running instance**.
2. Apply tags/owners/budgets to MSE and ACK/ECS apps.
3. Cap maxPods/HPA churn, accounting for registry connections when scaling.
4. Keep public bandwidth/Nacos open-source console off unless required.
5. Never stream continuous full SDK `DEBUG` logs into SLS.
6. Use Developer Edition **for labs only**, releasing when finished with owner approval; use proper HA editions for production.
7. During cleanup, never release an MSE instance shared with other services.
8. Check billing after stopping lab apps: **an MSE instance continues billing even with zero registered providers**.

### 14.5. Choose Minimal Governance Where Appropriate

With just 2 services in one internal ACK cluster, Kubernetes Service avoids needing a managed registry. With dozens of services across ECS/ACK/SAE needing unified client discovery/governance, MSE Nacos can reduce the operational cost of self-hosting registries.

**Compare full TCO:** managed instance fees + VPC + clients + ops + outage risk, not just Nacos server CPU/RAM.

## 15. Comprehensive Lab: Service Discovery for order-service and inventory-service

### 15.1. Scope, Resources, and Safety Rules

Goal: **register two inventory instances, discover via order-service, scale in/out, and perform controlled fault diagnosis**.

Difficulty tiers:

| Level | Environment | What to Prove |
| --- | --- | --- |
| **A – Local Nacos 3.x** | Authorized local machine/Docker lab | Registration, discovery, and load balancing |
| **B – MSE Developer Edition lab** | MSE + ECS/ACK in VPC | MSE private endpoint, namespace, auth, quotas |
| **C – MSE Professional + ACK** | Enterprise HA lab within budget | Graceful rollout, scaling, multi-AZ, metrics/push track |

**Purchasing cloud resources is not mandatory** for theoretical completion. Without cloud permissions, submit a **clearly labeled design/mock screenshot** or local lab logs; never provision paid MSE/RDS/ACK resources without approval.

Parameters used in this lab:

~~~text
MSE Region:                  chosen by team
VPC:                         Lab VPC
Nacos private endpoint:      copied from MSE console, no placeholders
Namespace:                   shop-lab (copy actual ID)
Group:                       ORDER_PLATFORM
Service provider:            inventory-service
Service consumer:            order-service
Provider ports:              18081, 18082
Consumer port:               18090
Client version:              SCA 2025.0.0.0 / Boot 3.5.0
Registry server:             Compatible Nacos 3.x
~~~

### 15.2. Task A — Diagram and Ownership Definition

Draw:

~~~mermaid
flowchart LR
    U["curl / order client"] --> O["order-service:18090"]
    O -. "Find inventory-service" .-> N["MSE Nacos VPC endpoint"]
    I1["inventory-service:18081"] -. "Register" .-> N
    I2["inventory-service:18082"] -. "Register" .-> N
    O -->|"HTTP selected instance"| I1
    O -->|"HTTP selected instance"| I2
~~~

Document explicitly:

- Source of service membership: **Nacos**.
- Data plane HTTP: **order-service → selected inventory-service IP:port**.
- Network security: provider ports open only to the lab consumer.
- Namespace/group: both apps must match.
- Instance weight/metadata: metadata aids discovery; routing depends on the load balancer.
- Recovery: at least one remaining provider when one provider stops.

### 15.3. Task B — Create Lab MSE Nacos Instance/Namespace

If an account is provided:

1. Create an MSE **Nacos** registry instance using Developer Edition for lab only.
2. Select the right Region/VPC/vSwitch; disable public endpoint unless needed.
3. Create Namespace **shop-lab** and record its **Namespace ID**.
4. Record engine version, private endpoint, and instance specification.
5. Verify VPC/ECS/ACK connectivity to 8848/9848.
6. Configure auth/credential provider per policy; never commit AccessKeys.
7. Record budget, owner, and planned cleanup date.

**Stop if client/version compatibility fails or Pods cannot route to the endpoint.** Never bypass by opening `0.0.0.0/0`.

### 15.4. Task C — Run Two Instances of inventory-service

Use the Maven provider from Section 7, verifying Java and app config.

~~~bash
# Run in a lab environment with Maven/Java; never against production.
mvn -DskipTests package
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18081
# Second terminal:
java -jar target/inventory-service-0.0.1-SNAPSHOT.jar --server.port=18082
~~~

Verify in the MSE console:

| Outcome | Expected |
| --- | --- |
| Service name | inventory-service |
| Namespace ID | `shop-lab` ID |
| Group | ORDER_PLATFORM |
| Provider count | 2 |
| IP/port | Two endpoints with distinct ports |
| Cluster | az-a |
| Healthy/enabled | Matches provider state |
| Metadata | owner, version, environment |

If provider count = 0, diagnose connection/auth/starter issues before proceeding to Task D.

### 15.5. Task D — Run order-service and Call by Logical Service Name

Use the consumer from Section 8:

~~~bash
mvn -DskipTests package
java -jar target/order-service-0.0.1-SNAPSHOT.jar
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/api/order-check/SKU-001
curl -sS http://localhost:18090/internal/debug/inventory-instances
~~~

Expected output includes responses with **providerPort 18081 or 18082**; the debug endpoint lists two instances.

**Acceptance:** No hardcoded provider address in `OrderController`; logical URI `http://inventory-service` is resolved by Spring Cloud LoadBalancer. If direct curls to providers pass while consumer calls fail, end-to-end discovery is not yet passing.

### 15.6. Task E — Scale-Out and Scale-In Providers

1. Start a third instance on **port 18083** in the lab.
2. Watch MSE **Provider count** increase 2→3 and client discovery debug reflect the change.
3. Send 20–50 requests and record response counts by **providerPort**; do not treat small samples as exact distributions.
4. Gracefully stop the instance on port **18082**.
5. Measure time from stop until registry provider count drops and the consumer stops selecting the old endpoint.
6. Inspect Subscriber/Push track if supported by your MSE edition.
7. Check for HTTP 5xx/connection refused errors during the transition.

Record timestamps using a **synchronized UTC clock**. Never guarantee a fixed number of seconds; propagation depends on SDK/cache/network/graceful features.

### 15.7. Task F — Namespace/Group Mismatch

**Lab only:**

1. Change the **consumer's group** to **WRONG_GROUP** and restart.
2. Keep providers registered under **ORDER_PLATFORM**.
3. Call `/api/order-check/SKU-001` and observe the error/`DiscoveryClient` list.
4. In MSE console, confirm `inventory-service` still has two providers under `ORDER_PLATFORM`.
5. Restore the consumer's group, restart, and verify discovery works again.
6. Repeat with a different namespace ID in the lab if a second test namespace exists.

**Lesson:** "Service exists" is not enough; namespace/group and client subscription identity must align.

### 15.8. Task G — Wrong IP/Port and Network Reachability

**Configure fault in lab only:**

1. Make a provider intentionally publish an IP unreachable from the consumer (or an unused test port).
2. MSE console may still display the instance temporarily.
3. Consumer discovery debug sees the endpoint, yet HTTP calls time out or get refused.
4. From the consumer host itself, test TCP to the published `IP:port`.
5. Restore the valid published `IP:port` and verify client cache updates.

**Never inject a bad IP into a shared or production Nacos namespace**, as real users could fail.

### 15.9. Task H — MSE gRPC Port

1. Note configured registry endpoint **:8848**.
2. Use approved network tools to test ports **8848** and **9848**.
3. When both are open, apps register per compatible versions.
4. Document a simulated matrix for 8848 open while 9848 is blocked, noting errors and corrective actions.
5. **Never intentionally block shared MSE traffic** to reproduce errors. Test only in an isolated lab VPC/SG.

**Conclusion to state:** Keep Nacos client `server-addr` on **:8848** and open the documented gRPC path; never switch `server-addr` to `:9848`.

### 15.10. Task I — Testing Weight and Routing

1. Set metadata/weights for v1/v2 providers in the MSE lab.
2. Send a sufficient sample of requests and record distribution.
3. Identify the active **Spring Cloud LoadBalancer strategy**.
4. Test supported weighted routing policies if integrated in the lab.
5. Compare both results and explain why editing weight alone does not necessarily shift HTTP ratios.
6. Reset default weights and metadata before cleanup.

**Do not use 10 requests to judge a 90/10 ratio**; use large enough samples and check caches, concurrency, and runtime policies.

### 15.11. Task J — ACK Rollout and Graceful Shutdown

If an ACK lab is available:

1. Deploy **3 provider Pods** and one consumer.
2. Verify Pod IP/port published to the registry—never `127.0.0.1`.
3. Verify `readinessProbe` at `/actuator/health/readiness`.
4. Run a small rolling update and watch provider counts, Push track, and 5xx errors.
5. Verify `terminationGracePeriodSeconds` and application graceful shutdown alignment.
6. If MSE Microservices Governance is enabled, test supported graceful start/shutdown.
7. Record latency and failed request counts before/after configuration.

With only 1 Pod replica, never call an update **zero-downtime** rolling update. HA requires enough healthy instances while one Pod is offline.

### 15.12. Task K — Simulating Nacos Unavailability

**Simulate only or use an isolated Nacos lab**—never disrupt shared MSE instances:

- Assume the consumer has already cached two providers.
- Block/simulate a registry connection failure from one test client.
- Check whether cached providers remain callable and why new instances cannot be discovered.
- Compare behavior by SDK version and empty-list protection settings if applicable.
- Restore connectivity and watch reconnect/re-registration and push updates.

Results must separate **observed client behavior** from **assumptions**—never claim all HTTP stops or all calls succeed unconditionally during an MSE outage.

### 15.13. Task L — Security and Cost Review

Verify:

| Item | Criterion |
| --- | --- |
| Endpoint | Private VPC; public access disabled unless required |
| Authentication | MSE NamingAuth/credential policy if required |
| Secrets | Zero AccessKeys/DB passwords in source or logs |
| Namespace/group | Separated environments and valid IDs |
| MSE edition | Developer for lab only, production HA specs |
| Connection count | Counts providers+consumers plus rolling overlap |
| Registry QPS/TPS | Baselined, well below safety thresholds |
| LoadBalancer | Strategy verified, not inferred from weight |
| Network | Routable ECS/ACK Pod IPs and valid SGs |
| Audit | Clear owner and MSE view/edit permissions |
| Billing | Estimated MSE/ECS/ACK/monitoring costs |
| Cleanup | Never delete shared registries or other teams' namespaces |

### 15.14. Task M — Cleanup

After the lab, touching only **resources you own**:

1. Stop lab `order-service` and `inventory-service` and verify clients deregister.
2. Ensure consumer debug endpoints are not public or exposed in prod.
3. Remove temporary lab Security Group rules if no longer needed.
4. If the lab MSE Nacos instance is dedicated, confirm ownership and release per policy.
5. Delete temporary secrets/credential roles and unused lab namespaces.
6. Check billing after cleanup: **stopping apps does not stop MSE instance billing**.
7. Archive diagrams, version matrices, test outputs, redacted logs, and cost reports.

### 15.15. Deliverables

| Deliverable | Passing Standard |
| --- | --- |
| **Architecture** | MSE/Nacos, provider, consumer, direct HTTP path |
| **Version matrix** | Compatible Boot 3.5/Spring Cloud 2025.0/SCA 2025.0/Nacos |
| **Provider registration** | 2+ instances, right namespace/group, IP/port/metadata |
| **Consumer discovery** | Logical URI via `@LoadBalanced` RestClient |
| **Scale experiment** | Add/remove provider, measure propagation and 5xx |
| **Negative test** | Namespace/group mismatch and IP/port fault |
| **Security** | Private endpoint, auth/RAM, credentials, and least privilege |
| **Ops** | MSE Provider/Subscriber/Push track, client logs, and app p95 |
| **HA** | Graceful drain/readiness and at least two providers for lab HA |
| **Cost/cleanup** | MSE billing, ownership, retention, and release plan |

**Never declare the lab successful merely because providers show up in the Nacos console.** Prove that the consumer calls the service by logical name and that instance changes stay within acceptable business error limits.

## 16. Common Pitfalls When Using Nacos

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Hardcoding provider IP/port in consumer | Scale-in/restarts break HTTP calls | Call logical service name via LB |
| Treating Nacos as an HTTP reverse proxy | Misdiagnosing data-plane failures | Separate registry/control plane from business calls |
| Using **namespace display name** instead of ID | Providers and consumers never see each other | Copy namespace ID from console |
| Provider group `ORDER_PLATFORM`, consumer `DEFAULT_GROUP` | Empty service list / 503 | Align groups consistently |
| Confusing service cluster with Nacos node cluster | Wrong HA/routing design | Separate logical cluster labels from registry nodes |
| Expecting Nacos weight to force HTTP split ratios | Canary misses 90/10 split | Verify load-balancing policy |
| Treating Nacos healthy as Actuator readiness | Traffic hits unready apps | Readiness + graceful start/governance |
| Registering `127.0.0.1` in an ACK Pod | Consumer calls its own localhost | Use routable Pod IPs/proper Service proxies |
| Registering `Node IP:containerPort` without proxy | Requests never reach Pod | Understand K8s Service/NodePort/CNI |
| Testing 8848 ok and ignoring 9848 | Nacos 2.x/3.x gRPC fails to connect | Test client gRPC path |
| Changing `server-addr` to 9848 | Invalid Nacos client protocol config | Keep server port configured at 8848 |
| Treating Nacos 1.x heartbeat like gRPC 3.x | Misinterpreting offline delays | Read instance lifecycle per client version |
| Switching ephemeral→persistent arbitrarily in one service | Service type conflicts/stale entries | Design separate migration |
| Toggling auth without testing clients | All apps fail registration | Phased rollout, credential providers |
| Storing long-lived AccessKeys in `application.yml` | Secret exposure risk | RAM roles/STS/Secrets Manager |
| Exposing Nacos 2.x open-source console publicly | Admin exposure | MSE console, whitelists, network restrictions |
| Copying Spring Boot 2.1 tutorials to Boot 3.5 | Dependency/ClassNotFound failures | Use compatible release trains/BOMs |
| Using `bootstrap.yml` with SCA 2025.1.x | Config loading fails | Use `application.yml`/config import |
| Omitting `spring-cloud-starter-loadbalancer` | `UnknownHostException` on logical host | Configure `@LoadBalanced` client |
| Using a plain `RestClient.Builder` | Treats `inventory-service` as DNS host | Inject `@LoadBalanced` bean |
| Putting JWTs/PII in metadata | Data leaked via discovery | Limit metadata and redact |
| Abusing Nacos as a per-request KV store | High QPS/latency/quota exhaustion | Use cache/DB/config properly |
| Assuming empty push protection cures all 503s | Routes to stale/dead providers | Test trade-offs/timeouts/circuit breakers |
| Scaling 500 Pods without sizing MSE connections | Registry resource exhaustion | Capacity + rolling headroom |
| Using single-node MSE Developer in production | Single point of failure | Choose production HA edition |
| Changing Nacos engine, SCA version, and auth at once | Hard to isolate root cause | Staged compatibility rollouts |
| Killing Pods ungracefully during rollouts | Stale consumer caches, 5xx | Deregister/drain/readiness gates |
| Skipping business HTTP SLOs | Registry green yet API failing | CloudMonitor + ARMS + traces |
| Relying on cached instances for Region DR | Misses new endpoints, stale Region | Full registry/network/app/data DR |
| Stopping lab apps assuming MSE billing stops | Instance keeps running and billing | Billing/owner cleanup |

## 17. Self-Check Questions

**1. What problem does Nacos solve in microservices?**

It stores and pushes lists of **service instances** so providers register and consumers dynamically discover endpoints by logical service name, avoiding fixed IPs/ports during scaling and deployments.

**2. Does HTTP traffic `order-service → inventory-service` pass through the Nacos server?**

Not in standard client-side discovery. Consumers receive endpoint lists from Nacos and call providers directly (or via an architected proxy/gateway).

**3. How does service registration differ from service discovery?**

Registration is **providers publishing IP/port/metadata**; discovery is **consumers reading/subscribing to service instances**.

**4. How do namespace, group, service, cluster, and instance differ?**

Namespace logically isolates environments; group organizes services; service is the business name; cluster groups instances by topology; instance is the concrete `IP:port` endpoint.

**5. If two services share the same `serviceName` in different namespaces, do they find each other automatically?**

No. Consumers must match the exact namespace ID, group, and service name—not just the name.

**6. Why must clients use namespace ID instead of display name?**

Nacos/MSE discovery properties require the **actual namespace ID**; display names are UI labels and may not be recognized as IDs by the server.

**7. What is `spring.application.name` used for?**

It identifies the Spring Cloud application/service, typically serving as the **service name** registered in Nacos Discovery.

**8. Does `spring.cloud.nacos.discovery.server-addr` hold the business provider's address?**

No. It holds the **Nacos registry endpoint**; the provider's business `IP:port` is what the client registers into the registry.

**9. Why is Nacos client `server-addr` set to 8848 while port 9848 is still needed?**

Nacos 2.x/3.x SDKs use gRPC on a port derived from the server port. Apps configure **8848**, and the SDK connects via gRPC to **9848** per protocol.

**10. If pinging 8848 succeeds, does that prove Nacos registration works?**

Not yet. Check gRPC, authentication, namespace/group, client logs, and provider lists.

**11. How do ephemeral instances differ from persistent instances?**

Ephemeral instances tie to runtime client connections/heartbeats and are removed automatically when presence drops. Persistent instances belong to server/management persistence and do not auto-delete when a runtime process stops.

**12. Can ephemeral and persistent instances be mixed in the same Nacos Service?**

Under newer Nacos lifecycles/versions, service types constrain instance types; never mix them arbitrarily—plan a migration to switch types.

**13. Does registry healthy mean the provider handles business APIs properly?**

No. Nacos healthy mainly reflects registry presence/liveness; Spring Boot readiness, RDS, and business logic can still fail.

**14. Can MSE Nacos heartbeat timeouts be freely customized in the console?**

No. Per MSE Nacos management docs, timeout/offline criteria are enforced via fixed server-side service parameters.

**15. Why is graceful shutdown important when a Pod stops?**

Consumers may hold cached endpoints and send requests to a closing provider. Graceful deregistration/draining reduces traffic loss during rollouts.

**16. What are the benefits and risks of empty-list protection?**

It preserves the previous provider list when the registry briefly returns empty, reducing outages; however, cached lists can contain dead or revoked instances, risking stale routing.

**17. When the registry is unavailable, do clients necessarily fail all service calls?**

Not necessarily. Clients may use cached endpoints, yet cannot see new providers or timely removals of dead ones; exact behavior depends on SDK and cache settings.

**18. Which Spring Boot and Spring Cloud versions pair with Spring Cloud Alibaba 2025.0.0.0?**

Per release notes: **Boot 3.5.x, Spring Cloud 2025.0.x**, with Nacos component **3.0.3** in the BOM.

**19. Which Spring Boot version pairs with Spring Cloud Alibaba 2025.1.0.0?**

**Spring Boot 4.0.x, Spring Cloud 2025.1.x**, with Nacos component **3.1.1** in the published BOM.

**20. Why not copy Nacos Discovery code from a Spring Boot 2.1.4 guide into Boot 3.5?**

Starters, auto-configuration, Spring Cloud release trains, and Nacos client APIs differ across versions, causing build/startup/runtime errors.

**21. Is `@EnableDiscoveryClient` required in every modern Spring Cloud app?**

Not always. The Nacos Discovery starter generally activates via auto-configuration. If instances are missing, check dependencies/config/network first rather than assuming a missing annotation.

**22. Why is `spring-cloud-starter-loadbalancer` needed?**

So `@LoadBalanced` HTTP clients resolve **logical service URIs** to real endpoints from discovery; without it, logical hosts fall back to DNS.

**23. Can a regular `RestClient.Builder` call `http://inventory-service`?**

Not via Nacos discovery by default. You need **`@LoadBalanced RestClient.Builder`** or another discovery-aware client; a plain `RestClient` resolves hostnames via standard DNS.

**24. Two providers exist on 18081 and 18082. If 20 calls hit only one port, is Nacos definitely broken?**

Not necessarily. Check LB strategy, cached lists, selected instances, reachability, and sample size. Having 2 providers does not guarantee an exact 50/50 split.

**25. Does changing Nacos weights to 90/10 automatically split HTTP traffic 90/10?**

No. A weight-aware load-balancer/routing policy is required; default Spring Cloud LoadBalancer uses round-robin.

**26. Why might a provider register `127.0.0.1` and become unreachable by consumers?**

`localhost` on a consumer refers to the consumer's own host/Pod, not the provider. Published `IP:port` must be routable between workloads.

**27. Does Nacos replace Kubernetes Service in every ACK app?**

No. K8s Service/DNS suffices when all services reside in one cluster. Nacos fits mixed Spring Cloud Alibaba/ECS/ACK/SAE environments or specific governance needs.

**28. Is MSE Developer Edition suitable for production?**

No. MSE sizing docs position Developer Edition as single-node for trials/testing; production requires HA editions/specs.

**29. If 400 Pods use both Naming and Config Center, what connection count should be planned?**

Potentially around **800 connections** if each Pod opens two client paths per MSE docs, plus headroom for rolling deployments and version specifics.

**30. Is MSE registry QPS equal to HTTP orders/sec through ALB?**

No. Registry QPS measures discovery/config protocol calls; HTTP business requests normally bypass the Nacos registry.

**31. What is Push track in MSE used for?**

Observing when and to which clients service registration/instance-list updates were pushed; it does not replace testing the HTTP data plane.

**32. Can Nacos auth be enabled without reconfiguring active clients?**

Not safely. Clients need compatible credentials/extensions/versions; use staged rollouts and verify naming access.

**33. Does a Nacos user with register rights automatically have `DELETE` permissions in RDS?**

No. Nacos Naming access is separate from Spring Security/API authorization and database grants.

**34. Why should the Nacos 2.x open-source console not be exposed publicly?**

Some MSE Nacos 2.x open-source consoles lack authentication; use the MSE enterprise console, whitelists, and network restrictions.

**35. Why might `order-service` return 503 even when the registry is healthy?**

Consumer may lack load balancing, hold an empty discovery cache, use a wrong group, hit an unreachable published `IP:port`, hit an unready provider, or trip timeouts/circuit breakers.

**36. If `metadata publish failed` occurs, should you raise Nacos QPS first?**

No. Check total metadata length/quotas first, trim sensitive/unneeded metadata, and request a quota increase if valid.

**37. Does MSE Graceful Start/Shutdown activate automatically with just the Nacos starter?**

No. Advanced governance features require MSE Microservices Governance and eligible app configurations.

**38. When migrating self-managed Nacos to MSE, is changing `server-addr` and deleting the old registry enough?**

No. Plan MSE Sync/registry migration, reconcile namespaces/groups/instances, migrate clients with observation phases, and keep a rollback window.

**39. Why must an MSE Nacos instance serving both Naming and Config be re-sized?**

Config Center adds connections/QPS/load; Naming-only benchmarks cannot be applied unmodified to combined usage.

**40. When is a Nacos lab considered successful?**

Providers register under the right namespace/group/IP:port; consumers invoke via logical service names and LoadBalancer; scaling/stopping instances updates discovery within acceptable HTTP error thresholds; and security/cleanup are complete.

## 18. Glossary

| Term | Explanation |
| --- | --- |
| **Microservice** | Independently deployable service in a distributed architecture |
| **Service Registry** | Store holding service names and instance lists |
| **Service Registration** | Provider publishing its instance to the registry |
| **Service Discovery** | Consumer looking up instances by logical name |
| **Provider / Consumer** | Service offering / consuming functionality |
| **Nacos** | Registry and configuration center in the Alibaba ecosystem |
| **MSE** | Alibaba Cloud Microservices Engine |
| **Naming Service** | Nacos subsystem managing service registration/discovery |
| **Config Center** | Nacos subsystem storing/distributing configurations |
| **Namespace ID** | Identifier for logical isolation boundaries |
| **Group** | Service grouping scope inside a namespace |
| **Service Name** | Logical name, typically `spring.application.name` |
| **Cluster Name** | Groups providers by topology/region/AZ |
| **Service Instance** | Registered `IP:port` endpoint |
| **Ephemeral Instance** | Temporary instance tied to client lifecycle/heartbeat |
| **Persistent Instance** | Instance backed by server/management persistence |
| **Healthy / Enabled** | Registry health status and routing eligibility |
| **Heartbeat** | Legacy/HTTP client keep-alive signal |
| **gRPC Connection** | Long-lived connection used in Nacos 2.x/3.x clients |
| **Client Subscription** | Consumer registering for service updates |
| **Push Track** | Audit trail of registry pushes to clients |
| **Local Instance Cache** | Endpoint list retained at the consumer |
| **Empty Push Protection** | Prevents pushing empty lists under certain failures |
| **Protection Threshold** | Membership/routing safeguard per registry version |
| **Spring Cloud Alibaba** | Integration starters for Nacos and Alibaba components |
| **Spring Cloud LoadBalancer** | Client-side selection of service instances |
| **RestClient / RestTemplate** | HTTP clients in Spring Framework |
| **@LoadBalanced** | Marks client builders/beans to use service load balancing |
| **DiscoveryClient** | Spring abstraction for reading services/instances |
| **BOM / Release Train** | Compatible version sets managed via `dependencyManagement` |
| **MSE Nacos Developer Edition** | Managed registry edition suited for labs/trials |
| **MSE Nacos Professional Edition** | Production HA managed registry cluster per SKU |
| **VPC / vSwitch** | Virtual private cloud and subnet in Alibaba Cloud |
| **Security Group** | Firewall rules for ECS/ACK networking |
| **ACK** | Container Service for Kubernetes |
| **ECS** | Elastic Compute Service |
| **SAE** | Serverless App Engine |
| **ALB** | Application Load Balancer |
| **MSE Cloud-native Gateway** | Gateway integrating multiple service sources |
| **Readiness / Liveness** | Ready to serve / process needs restart |
| **Graceful Start** | Delayed registration/warm-up/readiness before taking traffic |
| **Graceful Shutdown** | Deregistering/draining requests before stopping |
| **Stale Instance** | Cached endpoint no longer serving |
| **Canary / Gray Release** | Limited traffic rollout to a new version |
| **MSE Sync** | Tool synchronizing registry data during migration |
| **RAM** | Resource Access Management |
| **TLS / mTLS** | Transport encryption and certificate-based authentication |
| **STS** | Temporary security tokens for role-based access |
| **ARMS / SLS** | Tracing/monitoring and logging services |
| **CloudMonitor** | Metrics/alerting on Alibaba Cloud |
| **ActionTrail** | Cloud control-plane action auditing |
| **QPS / TPS** | Nacos protocol query/update throughput |
| **SLO / p95 / p99** | Quality objectives and latency percentiles |
| **DR / RTO / RPO** | Disaster recovery, recovery time/point objectives |

## Official References

Sources used to build this lesson prioritize documentation updated in **2026**. Features of Nacos 1.x/2.x/3.x, **Spring Cloud Alibaba 2025.0.x/2025.1.x**, MSE Developer/Professional/Enterprise, and SDK/server availability vary by Region, version, and edition. Java/YAML examples in this lesson are **lab templates**; verify specific releases/SDKs, security policies, and pricing before production deployment.

### A. Spring Cloud Alibaba and Spring Cloud

1. [Spring Cloud Alibaba – 2025.x release notes and BOM compatibility](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).
2. [Spring Cloud Alibaba – Nacos Quick Start, Nacos Config and Discovery](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/). See also [Nacos Advanced Guide: HealthIndicator and Actuator](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/).
3. [Spring Cloud Commons – @LoadBalanced RestClient, RestTemplate and WebClient](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html).
4. [Spring Cloud LoadBalancer – ServiceInstanceListSupplier and policies](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

### B. Alibaba Cloud MSE Nacos

5. [MSE – Connect Spring Cloud applications to MSE Nacos](https://www.alibabacloud.com/help/en/mse/use-cases/create-a-service-registry-on-mse-for-spring-cloud-applications).
6. [MSE – Create a managed Nacos/ZooKeeper registry instance](https://www.alibabacloud.com/help/en/mse/user-guide/create-an-instance).
7. [MSE – Manage Nacos services and provider/subscriber instances](https://www.alibabacloud.com/help/en/mse/user-guide/manage-a-service).
8. [MSE – Nacos service management and Push Track](https://www.alibabacloud.com/help/en/mse/user-guide/nacos-service-management/).
9. [MSE – Nacos engine management and security](https://www.alibabacloud.com/help/en/mse/user-guide/nacos/).
10. [MSE – Upgrade Nacos engine and client compatibility](https://www.alibabacloud.com/help/en/mse/user-guide/update-a-nacos-version).
11. [MSE – Manage registry instance lifecycle](https://www.alibabacloud.com/help/en/mse/user-guide/manage-instances).
12. [MSE – Empty list protection and stale-cache trade-off](https://www.alibabacloud.com/help/en/mse/user-guide/empty-list-protection).
13. [MSE – Graceful start, delayed registration and warm-up](https://www.alibabacloud.com/help/en/mse/user-guide/graceful-start).
14. [MSE – Graceful shutdown](https://www.alibabacloud.com/help/en/mse/user-guide/graceful-shutdown).
15. [MSE – Configure graceful start/shutdown in YAML](https://www.alibabacloud.com/help/en/mse/user-guide/use-yaml-to-configure-graceful-start-and-shutdown).
16. [MSE – Nacos client access authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos).
17. [MSE – Nacos authentication controls](https://www.alibabacloud.com/help/en/mse/user-guide/mse-nacos-authentication-authentication).
18. [MSE – Nacos open source console security](https://www.alibabacloud.com/help/en/mse/user-guide/nacos-open-source-console).
19. [MSE – Troubleshoot apps failing to connect to Nacos](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-an-application-fails-to-connect-to-an-mse-nacos-instance).
20. [MSE – Select an instance edition](https://www.alibabacloud.com/help/en/mse/product-overview/select-an-edition).
21. [MSE – Estimate registry connections, QPS/TPS and capacity](https://www.alibabacloud.com/help/en/mse/product-overview/estimate-instance-capabilities).
22. [MSE – Managed Nacos common instance billing overview](https://www.alibabacloud.com/help/en/mse/product-overview/billing-overview-1/).
23. [MSE – Registry migration](https://www.alibabacloud.com/help/en/mse/use-cases/registry-migration/).
24. [MSE – Application migration and MSE Sync](https://www.alibabacloud.com/help/en/mse/use-cases/application-migration/).

### C. Nacos Open-Source Documentation

25. [Nacos – Service discovery naming model](https://nacos.io/en/docs/latest/manual/user/naming/overview/).
26. [Nacos – Instance registration and lifecycle (ephemeral/persistent)](https://www.nacos.io/en/docs/next/manual/user/naming/instance-lifecycle/).

**Remember:** Proper service discovery has **two separate requirements**: **Nacos registers/pushes accurate instance lists**, and **the consumer reaches the chosen provider and executes business logic properly**. Clearly manage **namespace/group/service/cluster**, pick compatible **Spring Cloud Alibaba + Spring Cloud + Spring Boot + Nacos** versions, use **MSE private endpoints and appropriate authentication**, verify **8848/9848**, configure **@LoadBalanced clients**, monitor **Push track/health/HTTP SLOs**, and apply **graceful start/shutdown** during rollouts. MSE HA and caches reduce risk, yet never replace **business health, network security, idempotency, and DR plans**.
