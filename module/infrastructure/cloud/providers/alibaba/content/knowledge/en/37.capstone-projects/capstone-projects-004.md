# Deploying Microservices on ACK with Nacos and Sentinel

## 1. Project Overview and Expected Outcomes

This is a **capstone** project in the **Capstone Projects** chapter of the `CLOUD_PROVIDERS_ALIBABA` module. Learners apply knowledge of Alibaba Cloud RAM, VPC, ECS, OSS, ApsaraDB RDS, containers, CI/CD, observability, and cost control to deploy a **Java/Spring Boot microservices system on Container Service for Kubernetes (ACK)**. The system uses **Nacos** for service registration/discovery and configuration management, and **Sentinel** to protect traffic via QPS limits, isolation, and circuit breaking based on configured rules.

Success is not merely "pods Running." The project must prove that **service-to-service discovery works, configuration is managed safely, overload is handled gracefully, rollback is viable, and the application is observable against SLOs**. Network paths, permissions, data, and costs all require evidence.

### 1.1. Learning Objectives

Upon completion, learners will be able to:

1. Design microservices with clear API boundaries, dependencies, systems of record, and failure domains.
2. Prepare an ACK cluster, node pools, VPC/vSwitches, Container Registry (ACR), ALB, and MSE Nacos appropriately.
3. Use Spring Cloud Alibaba to register two services with Nacos and invoke services by name without hardcoding pod IPs.
4. Separate Nacos configurations from Kubernetes ConfigMaps, Secrets, and cloud credentials; manage versions, namespaces, groups, and Data IDs.
5. Protect endpoints with Sentinel flow rules and fallback/block handlers returning proper HTTP behavior; persist rules across restarts.
6. Deploy images, Services, Deployments, Ingress, readiness/liveness/startup probes, HPA, and resource requests on ACK.
7. Distinguish **Sentinel OSS/library** from **MSE Microservices Governance** to avoid deploying two conflicting governance mechanisms.
8. Integrate RDS/OSS, IAM, ARMS/SLS/CloudMonitor observability, and CI/CD or GitOps according to project scope.
9. Rehearse failures such as Nacos unavailability, slow inventory, faulty canary releases, pod replacement, and overload; evaluate acceptance criteria.
10. Produce a cost breakdown, risk register, operations documentation, and a post-lab resource cleanup plan.

### 1.2. Business Scenario

The `commerce-lab` system includes:

| Service | Responsibility | Example Endpoints | State Storage |
| --- | --- | --- | --- |
| `order-api` | Receives quote/order requests, calls inventory | `GET /api/quotes/{sku}`, `POST /api/orders` | RDS MySQL in extension phase |
| `inventory-service` | Provides stock counts and purchasability | `GET /internal/inventory/{sku}` | Mock data in minimal phase; RDS in extension phase |
| `gateway/ALB` | Accepts client HTTPS, handles routing, TLS, and basic protection | `https://api.example.invalid` | Stores no business data |
| **MSE Nacos** | Service registry and configuration center | Private endpoint inside VPC | Managed configuration/service metadata |
| **Sentinel client** | Rate limiting, block handlers, and protection rules | Runs inside each JVM | In-memory rules or dynamic Nacos datasource |

**The minimal phase** uses two Spring Boot services with Nacos + Sentinel, mock inventory data, and a read-only quote endpoint. **The advanced phase** adds RDS, OSS, orders with idempotency keys, HPA, monitoring, GitOps, and resilience testing. Do not pretend a demo quote endpoint implements complete payment or real inventory management logic.

### 1.3. Initial Success Criteria

- Both services have **at least 2 Ready pods** on ACK under baseline load.
- Nacos shows `order-api` and `inventory-service` in the **correct namespace/group** with healthy instances.
- `order-api` calls `inventory-service` by service name via Nacos / Spring Cloud LoadBalancer / Feign; replacing inventory pods requires no address edits.
- `order-api.properties` is loaded from Nacos, and a non-sensitive property is updated in a verified manner.
- A Sentinel QPS rule ensures requests exceeding the threshold receive **429 or a proper block response**, not random 500 errors; blocked request counts are recorded.
- When inventory is slow or failing, `order-api` enforces timeouts, caps retries, and returns a distinguishable error rather than fake success.
- Images use immutable versions/digests, and configurations/secrets are never exposed in Git or images.
- Dashboards or metrics exist for p95, error rate, QPS, and blocked/circuit-broken events.
- Rollback runbooks, failure tests, and cost/cleanup plans are verified.

Pod counts, latencies, and QPS targets in this lesson are **lab targets**, not fixed Alibaba Cloud quotas or SLAs.

## 2. Architecture Design on Alibaba Cloud

```mermaid
flowchart LR
    U[Client / Browser] --> ALB[Public ALB + TLS / optional WAF]
    ALB --> OSVC[Kubernetes Service order-api]
    subgraph VPC[Alibaba Cloud VPC]
      subgraph ACK[ACK cluster / commerce namespace]
        OSVC --> O1[order-api pod A]
        OSVC --> O2[order-api pod B]
        O1 -->|Nacos discovery + Feign| I[Inventory pods]
        O2 -->|Nacos discovery + Feign| I
        O1 --> SENT[Sentinel rules in JVM]
        O2 --> SENT
      end
      NACOS[MSE Nacos - registry + config]
      DB[(RDS MySQL - optional)]
      OSS[(OSS private - optional)]
      O1 -. register / config .-> NACOS
      O2 -. register / config .-> NACOS
      I -. register / config .-> NACOS
      O1 --> DB
      O1 --> OSS
    end
    CI[CI test + image scan] --> ACR[ACR private repository]
    ACR --> ACK
    GIT[GitOps / manifests] --> ACK
    ACK --> OBS[ARMS / SLS / CloudMonitor]
```

**Distinguish three address paths:**

1. **Client → ALB → Kubernetes Service:** public entrypoint for Internet API traffic.
2. **order-api → inventory-service:** service discovery via Nacos, with Spring Cloud LoadBalancer picking an inventory instance. Kubernetes Service/cluster DNS is an independent discovery mechanism and does not prove Nacos is working.
3. **ACK workloads → MSE Nacos:** private connection to the MSE instance endpoint over an allowed VPC/network for registration, heartbeats, and config fetching, accounting for the Nacos client's protocol ports.

Nacos stores the service instance list; it is not an API gateway and **does not proxy business requests** between pods. Sentinel is an in-application traffic-protection library/agent; it does not replace ALB, ACK autoscaling, NetworkPolicies, or database connection budgets.

### 2.1. Managed MSE Nacos vs. Self-Hosted Nacos on ACK

| Option | Pros | Risks / Operational Overhead | Recommendation |
| --- | --- | --- | --- |
| **Managed MSE Nacos** | Alibaba Cloud manages registry/config lifecycle with edition-level security/monitoring | Instance fees, region/edition constraints, and access setup | Preferred for cloud-native managed capstone |
| **Self-hosted Nacos on ACK** | Full control over config/version when MSE is unavailable | Must manage storage, backups, HA, upgrades, auth, database, and capacity | Choose only if practicing deep Nacos operations |
| **Plain Kubernetes Service DNS** | Built-in in-cluster discovery | Lacks Nacos Config and the target service governance model | Use for comparison only; does not meet Nacos goal |

Never push a single-pod Nacos container backed by H2 without persistent volumes to production and call it HA. Self-hosting requires a minimum cluster per Nacos recommendations, persistent storage, snapshots/backups, RBAC/network controls, and an upgrade plan.

### 2.2. Sentinel OSS vs. MSE Microservices Governance

| Item | Spring Cloud Alibaba + Sentinel OSS | MSE Microservices Governance |
| --- | --- | --- |
| Execution | Sentinel library embedded in JVM | Managed governance capability with dedicated agent/integration |
| Flow/rules | `@SentinelResource`, `FlowRule`, dynamic datasource | Console and governance policies by product/edition |
| Rule storage | In-memory by default; Nacos datasource can persist | Managed in the MSE control plane |
| Ops | Self-managed client, dashboard/datasource | Cloud-integrated; specific pricing/edition |
| Watch out | OSS dashboard is not a durable policy store by default | Do not assume MSE agent works out of the box alongside Sentinel auto-config |

**Important rule:** 2026 MSE documentation warns that MSE governance connectivity may fail if the application uses Sentinel OSS with `com.alibaba.cloud.sentinel.feign.SentinelFeignAutoConfiguration`. The main project uses **Sentinel OSS** to teach flow/breaker mechanics; if adopting MSE governance in an advanced phase, check compatibility and **remove conflicting auto-configurations** per product docs. Never run both side-by-side simply because features share similar names.

## 3. Versions and Compatibility Principles

Spring Cloud Alibaba, Spring Cloud, and Spring Boot **must be version-compatible**. For example, Spring Cloud Alibaba 2025.x release notes publish:

| Spring Cloud Alibaba | Spring Cloud | Spring Boot | Nacos Component | Sentinel Component |
| --- | --- | --- | --- | --- |
| **2025.0.0.0** | 2025.0.0 | 3.5.0 | 3.0.3 | 1.8.9 |
| **2025.1.0.0** | 2025.1.0 | 4.0.0 | 3.1.1 | 1.8.9 |

This is an **illustrative compatibility matrix from release notes** and does not guarantee every minor patch or MSE edition accepts every combination. This lesson selects the **Spring Boot 3.5.x / Spring Cloud 2025.0.x / Spring Cloud Alibaba 2025.0.x** branch for consistent examples; in real deployments, pin patch versions per the BOM, test compatibility, and track support/security lifecycles.

### 3.1. Important Change in Nacos Config

In Spring Cloud Alibaba 2025.x, Nacos Config uses **`spring.config.import`**. `bootstrap.yml`/`bootstrap.properties` is no longer supported in the **2025.1.x** branch and should also be avoided in 2025.0.x. New examples do not use `bootstrap.yml`.

Additionally, when using the default Public namespace or an empty namespace ID in Spring Cloud Alibaba 2025.x, documentation highlights behavior changes with Nacos Server 3.x. To avoid scope confusion, create an **explicit environment namespace** in the capstone and use its exact **namespace ID** rather than putting the display name into the ID field.

### 3.2. Warning About Older Documentation

Some older MSE guides use Spring Boot 2.1.x, Spring Cloud Greenwich, Sentinel dashboard 1.x, and Nacos client properties with older names. They help explain concepts but **must not be used as a default BOM for new applications**. If your team uses the Spring Boot 4 branch, verify the version matrix and update all dependencies and configurations accordingly.

## 4. Repository Layout and Deliverable Scope

A reference layout (**exact directory names are not mandatory**):

```text
commerce-capstone/
  README.md
  docs/
    architecture.md
    network-and-iam.md
    data-contracts.md
    test-plan.md
    runbook.md
    cost-estimate.md
  services/
    order-api/
      pom.xml
      src/main/java/...
      src/main/resources/application.yml
      Dockerfile
    inventory-service/
      pom.xml
      src/main/java/...
      src/main/resources/application.yml
      Dockerfile
  infra/
    k8s/
      base/
        namespace.yaml
        order-deployment.yaml
        inventory-deployment.yaml
        services.yaml
      overlays/
        lab/
        prod/
    nacos/
      config-manifest.md
      sentinel-flow-rules.json
  ci/
    build-release.md
  test/
    api-contracts.md
    performance-scenarios.md
    failure-drills.md
```

**Never store real credentials** in `infra/nacos`, Helm values, JSON rule files, or curl examples. Non-sensitive Nacos Data IDs and rules can be versioned; secrets belong in KMS/Secrets Manager or an approved credential store.

### 4.1. Mandatory Deliverables

1. Architecture diagram and network/identity matrix.
2. Source code and test endpoints for both services.
3. ACR image tags/digests and scan/pull evidence.
4. Verified YAML manifests/Helm/Kustomize for ACK and Ingress.
5. MSE Nacos instance/namespace/group/Data IDs and sample non-sensitive configs.
6. Sentinel flow rules, persistence/dynamic update setup, and tested block responses.
7. Functional, failure, load, security, and rollback test suites with evidence.
8. Dashboards/logs/traces or documented observable queries.
9. Projected cost table and cleanup checklist.
10. Acceptance report (`PASS/PARTIAL/FAIL`) and remaining risks.

## 5. Preparing Alibaba Cloud Before Deployment

### 5.1. Account, Region, and Network Checklist

- Use an authorized lab account/sub-account; **never use root AccessKeys** for CI or applications.
- Pick a **consistent region** for ACK and MSE Nacos per product availability; placing RDS/OSS/ACR in the same region simplifies networking and lowers data transfer fees.
- Create a VPC, two or more vSwitches/AZs depending on HA goals, security groups, and a node pool with sufficient IP/compute capacity.
- Identify the pod CNI (e.g., Terway or Flannel), CSI storage, ingress controller, and public/private registry endpoints.
- Define inbound paths: only public ALB (HTTPS) for clients; internal services stay non-public.
- Define outbound paths: ACK pods reach Nacos, ACR, RDS/OSS, and APIs privately where supported; use controlled NAT/EIP if Internet access is needed.
- Enable minimal logging/auditing: ACK events, application logs, ARMS/SLS/CloudMonitor, and ActionTrail for infra changes where supported.

### 5.2. Nacos Ports and Connectivity

With Nacos 2.x/3.x, clients typically configure the endpoint on port **8848**, while the gRPC client uses **9848** per Nacos rules. Per MSE troubleshooting documentation, keep `host:8848` in the client config so the client derives the gRPC port; when encountering `Client not connected,current status:STARTING`, check **both 8848 and 9848** alongside VPC/whitelist/SG rules. **Do not arbitrarily change the configured client port to 9848** instead of 8848.

Connection diagram:

```text
ACK Pod (same allowed VPC/network)
  |
  +--> MSE Nacos endpoint:8848   (configured server address)
  +--> MSE Nacos endpoint:9848   (client gRPC as required)
  |
  +--> inventory pod IP/service endpoints
  +--> RDS private endpoint / OSS internal endpoint (extension)
```

If pods use a default-deny NetworkPolicy, allow egress to DNS, Nacos, and target services; verify your CNI actually enforces NetworkPolicy as designed. Never open `0.0.0.0/0` just to skip troubleshooting.

### 5.3. Creating an MSE Nacos Instance

1. Open the MSE console in the target region and create a Nacos instance with a **version/edition supporting your chosen client**.
2. Select the VPC/vSwitch and **private** endpoint matching ACK.
3. Create a namespace, e.g., display name `commerce-lab`; record the actual **namespace ID**.
4. Consider using group `COMMERCE` for both services and configs; note that groups are not a security isolation boundary replacing IAM.
5. Configure authentication/permissions per edition: RAM-based client authentication, whitelists, and role credentials where supported. Do not rely on default usernames/passwords or broad public endpoints.
6. Record the Nacos endpoint, namespace ID, service names, config Data IDs, and owner in a secret-free deployment manifest/config inventory.
7. Verify Nacos client version, gRPC reachability, and MSE metrics/alerts.

**Note:** 2026 MSE documentation notes that when RAM authentication is enabled on MSE Nacos, built-in username/password authentication may **not operate simultaneously**; configure clients with a supported credential method (which may require `nacos-client-mse-extension` and a compatible client version). Never set `nacos/nacos` or force `username/password` in production when RAM auth is active.

## 6. Spring Boot Design and Service Contracts

### 6.1. Demo APIs and Business Boundaries

| API | Service | Meaning | Can Sentinel Block It? |
| --- | --- | --- | --- |
| `GET /internal/inventory/{sku}` | inventory | Read mock stock | Yes |
| `GET /api/quotes/{sku}` | order | Calls inventory via discovery/Feign | Yes |
| `POST /api/orders` | order (extension) | Create order with idempotency key | Yes for admission control; never "fallback to success" |
| `GET /actuator/health/readiness` | Each service | Kubernetes readiness probe | Should not be blindly blocked by user QPS rules |
| `GET /actuator/health/liveness` | Each service | Kubernetes liveness probe | Should not depend on flaky Nacos/RDS |

**There are no real distributed transactions** in the minimal phase: inventory returns fixed data and the quote endpoint is read-only. If implementing `POST /api/orders`, use proper transactions and idempotency—never simulate "order succeeded" when inventory or payment fails.

### 6.2. Compatible Maven BOM

Illustrative setup for each microservice using Spring Boot 3.5.0, Spring Cloud 2025.0.0, and Spring Cloud Alibaba 2025.0.0.0. Pin versions in `dependencyManagement` to avoid mixing incompatible artifacts:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.commerce</groupId>
  <artifactId>order-api</artifactId>
  <version>1.0.0</version>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>
  <properties>
    <java.version>21</java.version>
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
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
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
  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

`inventory-service` does not need OpenFeign if it calls no other services; adjust `artifactId`, dependencies, and application name accordingly. If **MSE Nacos client authentication** is enabled, you may need an extension and credential provider per your MSE version; do not assume the dependencies above suffice alone. This is an **illustrative Maven skeleton**—verify artifact availability/BOM and build in your target environment before marking build PASS.

### 6.3. Mock Inventory Service

```java
package com.example.commerce.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}

record InventoryView(String sku, int available, boolean purchasable) {}

@RestController
@RequestMapping("/internal/inventory")
class InventoryController {
    @GetMapping("/{sku}")
    public InventoryView get(@PathVariable String sku) {
        // Lab only: not real inventory or a reservation transaction.
        return new InventoryView(sku, 100, true);
    }
}
```

The inventory service registers with Nacos using `spring.application.name: inventory-service` and discovery settings. Never expose `/internal/*` on the public ALB; expose only `order-api` and protect internal Services with NetworkPolicy, mTLS, or a service mesh as required.

### 6.4. Order Service Calling Inventory via Nacos

```java
package com.example.commerce.order;

import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@EnableFeignClients
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}

record InventoryView(String sku, int available, boolean purchasable) {}
record QuoteView(String sku, String outcome, int available) {}

@FeignClient(name = "inventory-service", path = "/internal/inventory")
interface InventoryClient {
    @GetMapping("/{sku}")
    InventoryView getInventory(@PathVariable("sku") String sku);
}

@RestController
@RequestMapping("/api/quotes")
class QuoteController {
    private final InventoryClient inventory;

    QuoteController(InventoryClient inventory) {
        this.inventory = inventory;
    }

    @GetMapping("/{sku}")
    @SentinelResource(value = "quoteSku", blockHandler = "blockedQuote")
    public ResponseEntity<QuoteView> quote(@PathVariable String sku) {
        InventoryView i = inventory.getInventory(sku);
        return ResponseEntity.ok(
            new QuoteView(sku, i.purchasable() ? "AVAILABLE" : "UNAVAILABLE",
                          i.available()));
    }

    // Sentinel blockHandler has identical parameters + BlockException at the end.
    public ResponseEntity<QuoteView> blockedQuote(String sku, BlockException ex) {
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .body(new QuoteView(sku, "RATE_LIMITED", 0));
    }
}
```

In a real build, `@SentinelResource` must be intercepted by the starter's aspect, rules must be loaded, and tests must confirm the handler fires. If inventory returns 500 or times out, **`blockHandler` is not a generic fallback for arbitrary exceptions**; map upstream errors separately (e.g., HTTP 503) or configure a dedicated `fallback` with a Sentinel-compatible signature. Never turn an inventory failure into `AVAILABLE` just to "guarantee success."

### 6.5. Feign, Timeouts, and Retry Budgets

Service discovery picks an instance but does not guarantee dependency health:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 1000
            readTimeout: 2000
```

Units in the example are milliseconds per OpenFeign configuration. Verify your Spring Cloud OpenFeign version, retryer, and HTTP client. Do not rely on default retries as a recovery strategy; define an overall deadline and retry budget, especially for POSTs or operations with side effects. When inventory is slow, return `503 Service Unavailable` or a clear degraded response—**never pretend the quote succeeded**.

## 7. Nacos Service Discovery: Namespaces, Groups, and Instance Health

### 7.1. Baseline Configuration on Both Services

`application.yml` for `order-api` (assuming an MSE endpoint inside the VPC):

```yaml
server:
  port: 8080

spring:
  application:
    name: order-api
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: COMMERCE
      config:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: COMMERCE
  config:
    import:
      - "nacos:order-api.properties?group=COMMERCE&refreshEnabled=true"

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
```

On `inventory-service`, change `spring.application.name` to `inventory-service`, the Data ID to `inventory-service.properties`, and keep matching group/namespace so the two services discover each other. Create **both Data IDs in MSE Nacos before deploying**, because `nacos:...` (without `optional:`) requires the config to exist and be readable; this is a **fail-fast** choice for the capstone. If you use `optional:nacos:...`, document the risk of running with defaults when the config center is unreachable.

**Authenticated MSE Nacos instance:** the YAML above specifies only the endpoint, namespace, and Data ID. You must **add a supported client authentication mechanism** (RAM credential provider/extension, RRSA, or MSE-documented method) before connecting to an auth-enabled instance; never embed passwords or AKs in Git.

### 7.2. Creating Nacos Configs

In the MSE Nacos console, create:

| Nacos Namespace | Group | Data ID | Non-Sensitive Content |
| --- | --- | --- | --- |
| `commerce-lab` (use namespace ID) | `COMMERCE` | `order-api.properties` | Feature flags, timeouts, lab rules |
| `commerce-lab` | `COMMERCE` | `inventory-service.properties` | Demo stock visibility |

Example `order-api.properties`:

```properties
app.quote.display-currency=USD
app.quote.feature-enabled=true
app.quote.public-message=Inventory quotation service ready
```

Example `inventory-service.properties`:

```properties
app.inventory.demo-stock=100
app.inventory.allow-backorders=false
```

These keys **do not change code behavior automatically** unless the app binds them via `@ConfigurationProperties` or a configured bean. To demonstrate refresh, expose an endpoint returning the **non-sensitive** value of `app.quote.public-message`, and verify reloading with `refreshEnabled=true` and your bean/version refresh behavior. Never turn Data IDs into plaintext storage for DB passwords, AccessKeys, or payment tokens.

### 7.3. Nacos Namespaces Are Not Kubernetes Namespaces

| Concept | Scope |
| --- | --- |
| Kubernetes namespace `commerce` | Workload grouping, RBAC, quotas, and policies inside ACK |
| Nacos namespace ID `<uuid>` | Logical environment/tenant separation inside Nacos registry/config |
| Nacos group `COMMERCE` | Logical grouping of services/Data IDs inside Nacos |
| Nacos Data ID `order-api.properties` | A specific configuration document |
| Service name `inventory-service` | Logical name used by discovery/Feign |
| Nacos cluster name | Framework-level grouping metadata, not the Kubernetes cluster ID |

Nacos namespaces/groups prevent mixing staging and production configs, but **do not replace RAM auth, Kubernetes RBAC, or network policies**. Enforce access control at every layer.

### 7.4. Testing Genuine Registration and Discovery

1. Deploy `inventory-service` and wait for pods to become Ready.
2. In the MSE console, select the right namespace/group and verify `inventory-service` has healthy instances.
3. Deploy `order-api` and confirm `order-api` self-registers.
4. Call `GET /api/quotes/sku-001` via ALB or lab port-forward and confirm `AVAILABLE` and the expected stock count.
5. Scale inventory from 1 to 2 replicas and observe Nacos registering the second instance.
6. Delete one inventory pod **in the lab**; confirm `order-api` continues using the remaining healthy instance without hardcoded IPs.
7. Verify client errors/timeouts when all inventory pods are unavailable; never return a fake successful quote.

**Distinction to keep in mind:** Kubernetes pod Ready and Nacos instance healthy are **not strictly simultaneous**. When a pod terminates, Nacos heartbeat/deregistration lags slightly; configure graceful shutdown, deregistration, and client timeouts to minimize errors during transitions.

### 7.5. Nacos HealthIndicator and Liveness

In Spring Cloud Alibaba 2025.x, Nacos Config/Discovery `HealthIndicator` is **disabled by default**; you can enable it to observe Nacos connectivity when needed. **Never blindly wire aggregate health including Nacos into a Kubernetes liveness probe**: if Nacos suffers a brief outage, healthy pods still capable of serving from cached registry entries could all restart simultaneously.

Instead, separate:

- `/actuator/health/liveness`: whether the process needs a restart.
- `/actuator/health/readiness`: whether the service is ready for traffic per contract.
- Dedicated monitoring for Nacos connectivity, config fetch errors, and registry heartbeats.

How far readiness depends on Nacos varies by use case: if the registry goes down while apps still hold cached instances and can serve, marking all pods NotReady can turn a minor blip into a full outage. Test failure scenarios rather than throwing every external dependency into liveness.

## 8. Sentinel: FlowRule, blockHandler, and Limiting at the Right Layer

### 8.1. What Problem Does Sentinel Solve?

If `inventory-service` sustains 100 QPS/pod while `order-api` receives 500 QPS, unbounded traffic can overwhelm both the dependency and the database. Sentinel provides:

- **Flow control:** caps QPS or concurrent threads per resource.
- **Circuit breaking/degrade:** throttles downstream calls when error or slow-call ratios cross configured thresholds.
- **System/adaptive protection:** protects nodes/resources under overload where supported by the client.
- **Hot-parameter protection:** protects against skewed traffic on specific "hot" arguments when configured.
- **Authority rules:** distinguishes request origins within Sentinel's model; **does not replace application authentication/authorization**.

Sentinel cannot invent business thresholds on its own. Measure actual capacity and select resources/thresholds via load testing.

### 8.2. Loading a FlowRule in the Lab

Example **not for production as a durable rule store**:

```java
package com.example.commerce.order;

import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.List;

@Configuration
class LabSentinelRules {
    @Bean
    ApplicationRunner loadFlowRule() {
        return args -> {
            FlowRule rule = new FlowRule("quoteSku");
            rule.setGrade(RuleConstant.FLOW_GRADE_QPS);
            rule.setCount(5);
            rule.setLimitApp("default");
            FlowRuleManager.loadRules(List.of(rule));
        };
    }
}
```

This rule limits **`5 QPS` per Sentinel client instance**, not "5 QPS across the entire ACK cluster." With 3 pods and balanced traffic, total successful throughput can approach 15 QPS, though not strictly 15 due to connection distribution, instance selection, and measurement windows. If you need a **global tenant quota**, use a gateway/distributed token bucket or a tested cluster flow-control setup.

To test:

1. Run one `order-api` pod with the `quoteSku` handler.
2. Send more than 5 requests/second with valid traffic while inventory is healthy.
3. Verify responses return `429 RATE_LIMITED`, not 500 or fake 200.
4. Scale `order-api` replicas and observe per-pod/response distributions to verify **per-instance** behavior.
5. Lower traffic and confirm normal requests succeed again.

If tests do not trigger blocking, check annotation interception, resource name matching, AOP proxies, request types, and starter versions before ramping load indefinitely.

### 8.3. QPS Limits vs. Circuit Breaking

| Mechanism | Trigger | Typical Designed Behavior | What Not to Expect |
| --- | --- | --- | --- |
| QPS flow rule | Traffic exceeds threshold | Return 429 or run block handler | Auto-scaling pods or expanding RDS capacity |
| Concurrency isolation | Too many concurrent requests | Reject/limit new requests | Guaranteeing DB transaction consistency |
| Circuit breaker | Slow-call/error ratio exceeds rule with enough samples | Temporarily stop calling dependency; probe recovery after window | Automatically fixing broken inventory |
| Timeout | Dependency slower than deadline | Fail fast and record timeout | Replacing a circuit breaker |
| Retry budget | Transient errors with recovery potential | Bounded backoff+jitter | Unlimited retries against an overloaded DB |

**429** fits application rate limiting and can carry `Retry-After` per policy. For unavailable downstreams, **503** or an explicit degraded response is more appropriate. Never "fallback" to `order confirmed` without a real commit/side effect.

### 8.4. Production Sentinel Rules Must Persist

Rules loaded via `FlowRuleManager.loadRules(...)` live only in process memory. By default, Sentinel Dashboard OSS also manages rules in memory; restarting processes or losing dashboard state drops rules.

Sentinel supports a **dynamic DataSource** backed by Nacos. Architecture:

```mermaid
flowchart LR
    ADMIN[Review + approved rule change] --> CONF[Nacos Data ID: order-api-flow.json]
    CONF --> DS[Sentinel Nacos DataSource in each order pod]
    DS --> RM[FlowRuleManager]
    RM --> API[quoteSku Resource]
    API --> METRIC[Blocked/success metrics]
    METRIC --> OPS[Dashboards / alerts]
```

Sample `FlowRule` JSON stored in Nacos, matching the `@SentinelResource` name:

```json
[
  {
    "resource": "quoteSku",
    "limitApp": "default",
    "grade": 1,
    "count": 5,
    "strategy": 0,
    "controlBehavior": 0
  }
]
```

This follows a common Sentinel **flow** rule schema; verify against your exact Sentinel version. Spring Cloud Alibaba wiring for the Nacos datasource depends on starter version and MSE auth; illustrative configuration:

```yaml
spring:
  cloud:
    sentinel:
      datasource:
        flow:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR}
            namespace: ${NACOS_NAMESPACE_ID}
            group-id: COMMERCE
            data-id: order-api-flow.json
            data-type: json
            rule-type: flow
```

**Note:** this is a reference configuration for Spring Cloud Alibaba's Sentinel Nacos datasource. When **MSE Nacos RAM auth is enabled**, the datasource must also receive a supported credential provider/extension; do not assume the keys above suffice to authenticate. Never combine Java startup rule initialization and a dynamic datasource for the same resource as **two competing sources of truth** in production. Test that Data ID updates reach clients properly and rules survive pod restarts.

### 8.5. Circuit Breaker for Downstream Inventory

To test circuit breaking:

1. Set timeouts on inventory calls and record error/slow-call metrics.
2. Wrap the inventory call in a stable Sentinel resource (e.g., `inventoryLookup`) or version-compatible Feign integration.
3. Configure a `DegradeRule` based on **slow-call ratio or exception ratio**, with enough samples, a minimum request count, and an appropriate time window.
4. Inject inventory latency/failures in the lab—never in production.
5. Verify the breaker opens, reduces calls to inventory, and returns **`INVENTORY_UNAVAILABLE`** rather than a false order success.
6. Wait for recovery and verify the breaker closes once the dependency is healthy.

Do not present a QPS flow rule test as proof of circuit breaking. To score highly, demonstrate **both overload QPS limiting and slow/failing dependency circuit breaking**.

## 9. Packaging Images and Pushing to Alibaba Cloud ACR

### 9.1. Sample Dockerfile per Microservice

```dockerfile
# Dockerfile for order-api; adjust artifact path per module.
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -B -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN groupadd --system app && useradd --system --uid 10001 --gid app app
COPY --from=build /workspace/target/*.jar /app/app.jar
RUN chown -R app:app /app
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70", "-jar", "/app/app.jar"]
```

**Precondition:** the build pipeline must run tests beforehand; `-DskipTests` in the Dockerfile avoids duplicating already-verified pipeline tests rather than skipping testing altogether. If `target` contains multiple JARs or the app needs special filesystem paths, adjust `COPY` and permissions. Use vulnerability-scanned base images, pin digests for supply-chain provenance, and never bake access credentials into images.

### 9.2. Image Publishing Workflow

```bash
# Placeholder: replace registry with your real ACR endpoint.
docker build -t order-api:1.0.0 ./services/order-api
docker tag order-api:1.0.0 \
  registry.example.invalid/commerce/order-api:1.0.0
docker push registry.example.invalid/commerce/order-api:1.0.0

docker build -t inventory-service:1.0.0 ./services/inventory-service
docker tag inventory-service:1.0.0 \
  registry.example.invalid/commerce/inventory-service:1.0.0
docker push registry.example.invalid/commerce/inventory-service:1.0.0
```

These are **illustrative commands**, not executed commands. Authenticate to ACR using an approved credential helper or CI role; never put passwords in command history. Record the registry-returned image digest and reference immutable tags/digests in manifests. Run `docker build` with the multi-stage Dockerfile inside the folder containing the corresponding `pom.xml` and `src`.

## 10. Kubernetes Resources on ACK

### 10.1. Namespace and ServiceAccounts

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce
  labels:
    app.kubernetes.io/part-of: commerce-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: commerce
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-service
  namespace: commerce
```

If a private ACR registry requires `imagePullSecrets`, provision secrets securely or use a password-free helper supported by your cluster/ACR edition. The ServiceAccounts above do not automatically grant MSE Nacos or OSS permissions; configure RAM/RRSA/credential providers per each service's auth model.

### 10.2. ConfigMap for Non-Sensitive Endpoint and Namespace

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: commerce-discovery
  namespace: commerce
data:
  NACOS_SERVER_ADDR: "mse-nacos.example.invalid:8848"
  NACOS_NAMESPACE_ID: "REPLACE_WITH_REAL_NAMESPACE_ID"
```

Console display names are not always namespace IDs. If Nacos enables client auth, do not put credentials in ConfigMaps. Applications read these via `${NACOS_SERVER_ADDR}` and `${NACOS_NAMESPACE_ID}` placeholders in `application.yml`.

### 10.3. Deployment `inventory-service`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-service
  namespace: commerce
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: inventory-service
  template:
    metadata:
      labels:
        app: inventory-service
        version: v1
    spec:
      serviceAccountName: inventory-service
      terminationGracePeriodSeconds: 45
      containers:
        - name: inventory-service
          image: registry.example.invalid/commerce/inventory-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: commerce-discovery
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-service
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app: inventory-service
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

### 10.4. Deployment `order-api`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 2
  revisionHistoryLimit: 5
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v1
    spec:
      serviceAccountName: order-api
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/commerce/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: commerce-discovery
          resources:
            requests:
              cpu: 400m
              memory: 512Mi
            limits:
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

**Placeholders `registry.example.invalid` and `mse-nacos.example.invalid` will not work in live clusters.** Replace them with real ACR endpoints, MSE Nacos endpoints, image digests, namespace IDs, and credential/identity policies **before deploying**. Resource limits here are a lab baseline and do not guarantee production sizing. Ensure HPA/cluster autoscaling leaves node headroom for rolling updates.

### 10.5. Pods vs. Kubernetes Services vs. Nacos Instances

Kubernetes Service `inventory-service` routes via label selectors and ClusterIP; Nacos maintains registered instances (typically client-advertised pod IP + port). Both mechanisms **can coexist**, yet they do not synchronize as a single object. If the goal is testing Nacos discovery, prove Feign resolves instances through Nacos—do not change the Feign URL to `http://inventory-service.commerce.svc.cluster.local` and claim Nacos works.

Verify that pod IPs/ports registered in Nacos **are reachable from `order-api` pods**, permitted by NetworkPolicies, and cleaned up promptly without stale entries on pod replacement.

## 11. ALB Ingress, TLS, and Secure Access Paths

ACK supports ALB Ingress when the **ALB Ingress Controller**, `AlbConfig`, and corresponding `IngressClass` are configured. Minimal manifest:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: order-api
  namespace: commerce
spec:
  ingressClassName: alb
  rules:
    - host: api.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  number: 80
```

This Ingress **does not yet enable HTTPS** and cannot form a complete public entrypoint without the ALB, listener, certificate, DNS, and required add-ons. Production requires valid-hostname TLS, WAF/auth as needed, exposing only necessary routes, and verifying controller settings for your ACK/CNI version. Depending on Flannel/Terway configurations, ALB Ingress support for `ClusterIP` vs. `NodePort` backends varies; verify against your cluster's docs before applying the `ClusterIP` example.

Never expose `inventory-service`, Nacos ports, or debug consoles to the Internet. MSE Nacos should use private connectivity and auth; any lab Sentinel dashboard must never become an Internet-facing admin interface.

## 12. Security Boundaries: RAM, Kubernetes RBAC, Nacos, and Sentinel

### 12.1. Least-Privilege Matrix

| Identity | Required Permissions | Must Not Have |
| --- | --- | --- |
| CI builder | Build/scan/push target ACR repository | ACK `cluster-admin`, RAM `AdministratorAccess` |
| GitOps deployer | Update Deployment/Service/Ingress in `commerce` | Read access to all cluster Secrets |
| `order-api` Pod | Read Nacos Config, register/discover; OSS/RDS as needed | Modify organization-wide Nacos namespaces/rules |
| `inventory` Pod | Register/read Config and inventory data if any | Access orders DB or unrelated invoice buckets |
| Ops/Reviewer | Read logs/metrics and approve rule changes | Hardcoded long-lived AccessKeys |
| Sentinel rule manager | Publish specific Data ID or MSE governance rules | Modify account-wide security policies |

### 12.2. Four Independent Boundaries

1. **RAM:** permissions to call OpenAPI and manage Alibaba Cloud resources/services.
2. **Kubernetes RBAC:** permissions to operate on resources within an ACK cluster/namespace.
3. **MSE Nacos client authn/authz:** permissions to read/write configs and register/discover per instance/namespace/group.
4. **Application/Sentinel:** user authentication/tenant authorization and business traffic limiting.

Sentinel `AuthorityRule` or flow rules do not replace Spring Security, JWT issuer verification, or tenant-scoped queries. A URL is not secured merely by containing `/internal`.

### 12.3. Secrets and Dynamic Configuration

- ConfigMaps store only non-sensitive endpoints/namespace IDs, never RAM AKs or DB passwords.
- Nacos is not a secret vault by default; use KMS/Secrets Manager/supported credential providers.
- RRSA (RAM Roles for Service Accounts) grants pod-level credentials for cloud APIs, yet **does not automatically solve MSE Nacos client auth** unless the client extension/SDK supports it. Verify the actual provider path.
- Separate lab/staging/prod using namespaces, RAM scopes, and resource owners rather than relying solely on Nacos groups.
- Runtime Nacos config edits require review/audit and rollback; never alter JVM heap, pool sizes, or RDS endpoints unreviewed during peak hours.

## 13. CI/CD, GitOps, and Change Management

```mermaid
flowchart LR
    C[Code commit] --> TEST[Unit/contract/integration tests]
    TEST --> BUILD[Build + scan OCI image]
    BUILD --> ACR[ACR immutable tag/digest]
    ACR --> PR[PR update K8s image reference]
    PR --> REVIEW[Review + policy gates]
    REVIEW --> GITOPS[Argo CD/Flux or approved CD]
    GITOPS --> ACK[ACK rolling update]
    ACK --> METRICS[ARMS/SLS/CloudMonitor]
    METRICS --> GATE[SLO verify / revert Git]
```

**Recommended pipeline:**

1. Merge code only after unit tests, contract tests, and secret scanning pass.
2. Build an immutable image tagged by commit SHA or digest and push to private ACR.
3. Run vulnerability scanning and SBOM generation per policy.
4. Open a PR updating the image digest in the target environment overlay.
5. Validate YAML/schemas/policies, review, and promote to staging then production.
6. Monitor Nacos registration, request health, Sentinel blocks, p95/5xx, and RDS/OSS dependencies.
7. Revert the manifest/image in Git if a rollout fails; ensure GitOps does not re-sync the broken revision.

Both Sentinel rules in Nacos and Kubernetes manifests are **critical operational configs**—never let two systems overwrite the same Data ID or Ingress in conflict. Pick one **source of truth**, e.g., PR → approved config publisher → Nacos, with separate write permissions for lab vs. prod.

### 13.1. Nacos Config Changes Do Not Replace Release Processes

Dynamic updates avoid rebuilding images yet still change production behavior without a deployment. Therefore require:

- Version history for Data IDs and named approvers.
- Syntax/schema validation for configs and rules.
- Per-pod rollout verification; do not assume every pod picks up changes simultaneously.
- Config rollback to the prior version and post-rollback state checks.
- Properties requiring a restart must go through a rolling update instead of assuming every bean hot-reloads.

## 14. Integrating RDS and OSS in the Advanced Phase

### 14.1. RDS: Keep a Single Write Source and Manage Pools

In the extended phase, `order-api` writes `orders` records to RDS MySQL via JDBC/JPA. Design guidelines:

- Private RDS endpoint in the same region/VPC (or verified private path) with accurate security whitelisting.
- DB schema enforces unique/idempotency keys so client retries do not create duplicate orders.
- Follow expand → migrate → contract schema migrations so v1/v2 coexist during rolling updates.
- Keep `HikariCP max pool × max replicas` within RDS connection budgets.
- Clear transaction boundaries; never invoke real payment providers inside long-held DB transactions without a saga/outbox plan.

Connection budget example:

```text
2 order-api pods × 8 DB connections/pod = 16 connections
8 order-api pods × 8 DB connections/pod = 64 connections
```

This is a **configured upper bound on connections**, not a guarantee RDS can handle all corresponding queries. HPA can scale application pods only to bottleneck the database; measure SQL p95, locks, CPU/IOPS, and max connections.

### 14.2. OSS: Private Invoice Files

- Private bucket in the matching region accessed from pods via internal endpoints where supported.
- RAM role grants `oss:PutObject`/`oss:GetObject` scoped to the exact prefix—never account-wide `oss:*`.
- Backend authenticates user/tenant before issuing presigned downloads; never log URLs.
- Never store images/invoices on a pod's writable filesystem as durable state.
- Record object keys and business IDs in RDS and reconcile during restores.

### 14.3. "Order Succeeded" Requires a Business Contract

In the minimal project, `GET /api/quotes/{sku}` tests discovery and Sentinel. Adding `POST /api/orders` requires defining stock reservation, payment, eventual consistency, timeouts, retries, auditing, and outbox handling; never use a fallback returning `ORDER_CREATED` when inventory or database side effects failed.

## 15. Autoscaling and Capacity Headroom

### 15.1. Sample HPA for `order-api`

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

The HPA CPU target of `65%` measures usage relative to pod `resources.requests.cpu`, **not 65% node CPU**. HPA raises desired replicas but cannot schedule pods if nodes, vSwitch IPs, or quotas run out; pair with node autoscaling/instant scaling and headroom. Scaling pods will not improve throughput if inventory or RDS is the bottleneck.

### 15.2. Per-Pod Sentinel QPS and Cluster Scaling

With `quoteSku = 5 QPS` per pod:

| Ready `order-api` Pods | Nominal Success Throughput (Balanced) | What to Measure |
| ---: | ---: | --- |
| 1 | ~5 QPS | Actual rate fluctuates by window |
| 2 | ~10 QPS | Does ALB distribute evenly? |
| 4 | ~20 QPS | Can inventory handle it? |
| 8 | ~40 QPS | DB/cache/queue and total business QPS |

These figures are an **approximate model**, not a strict cluster quota. If the entire system must enforce a 20 QPS cap, local Sentinel flow rules combined with HPA **will not satisfy that requirement alone**. Enforce global caps at the gateway/cluster mode or use a fault-tolerant shared limiter.

### 15.3. Graceful Shutdown and Health

- Configure Spring Boot graceful shutdown with sufficient Kubernetes `terminationGracePeriodSeconds`.
- When a pod terminates, controllers stop routing new traffic once readiness/endpoints update, though propagation to ALB, Nacos, and clients still has latency.
- Observe Nacos deregistration and client caching rather than assuming instant connection teardown.
- Outbound calls to inventory must enforce deadlines, retry policies, and proper connection draining.

## 16. Observability and SLO Measurement

### 16.1. Minimal Dashboard

| Layer | Metrics / Logs | Suitable Tooling |
| --- | --- | --- |
| User/API | RPS, p95/p99, HTTP 5xx, 429, 503 | ALB/ARMS/SLS, Micrometer |
| Nacos | Service instance count/health, config fetch failures, reconnects | MSE console/metrics, application logs |
| Sentinel | Passed QPS, blocked QPS, degrade events, rule version | Sentinel client metrics/logs, ARMS/SLS |
| ACK | Ready/desired replicas, Pending/OOM/restarts, HPA status | Kubernetes events, CloudMonitor |
| JVM | Heap, GC pauses, threads, CPU throttling, DB connection pool | ARMS/JVM metrics |
| RDS/OSS (extension) | SQL p95, connections/IOPS, OSS 4xx | RDS/OSS/ARMS/SLS |
| Delivery | Image digest, rollout revision, GitOps sync status | ACR, ACK, CI/CD |
| Cost | ACK worker ECS, MSE Nacos, ALB/LCU/EIP, ARMS/SLS, NAT | Expenses and Costs, Cost Analysis |

**Do not treat 429 as 5xx**: Sentinel flow control returning 429 protects backend survival, yet still counts as rejected demand. Track **served request rate, blocked rate**, business SLOs, and user experience separately.

### 16.2. Exercise SLO

```text
Endpoint: GET /api/quotes/{sku}
Test duration: 15 minutes
Success criteria (lab only):
  - HTTP 5xx < 1% when demand is below Sentinel threshold
  - p95 latency < 400 ms when inventory is healthy
  - >99% valid requests served under baseline test
  - above QPS rule, HTTP 429 returned without rising 500s
  - when inventory is down, never return fake AVAILABLE
```

The 99% lab goal applies to **valid requests within committed load**, not brute-force overload traffic designed to skew totals. In overload tests, report 429/503 counts and business success separately. Trace sampling can make sampled error rates differ from exact HTTP counter ratios.

### 16.3. Log Correlation

Include `trace_id`/`request_id`, service name, version, status, latency, and classified error on each request. Never log AccessKeys, Nacos auth tokens, raw presigned OSS URLs, payment data, or tenant-private payloads. Avoid putting unbounded values like `sku` or `userId` into metric labels, balancing observability against cardinality and cost.

## 17. Phased Implementation Plan

### Phase 0 — Preparation and Approval

1. Lock scope: **two services, Nacos discovery+config, Sentinel QPS**, and at least one failure scenario.
2. Document region, VPC, budget, permissions, owner, and teardown mechanism.
3. Choose the version matrix and confirm the BOM + MSE Nacos edition/client auth.
4. Draw network flows and decide how clients reach the public API.

### Phase 1 — Landing Zone

1. Provision ACK, node pool, VPC/vSwitches, CNI/CSI, and log/metric pipelines.
2. Create MSE Nacos instance, namespace/group/Data IDs, auth, and private endpoint.
3. Create private ACR repositories and CI build identity.
4. Set up ALB Ingress if HTTPS testing is required; earlier stages can use port-forward to cut cost and public surface.
5. Test Nacos 8848/9848 connectivity, DNS, and image pulls from a lab pod; do not switch to public IPs just for convenience.

### Phase 2 — Spring Boot and Images

1. Write `inventory-service` and `order-api`; run unit and contract tests.
2. Configure Nacos discovery by service name; never hardcode inventory pod IPs.
3. Enable Nacos Config via `spring.config.import` and create both Data IDs prior to deployment.
4. Add `@SentinelResource` and a lab flow rule; test the 429 block handler.
5. Build/scan images and push to ACR with immutable tags/digests.

### Phase 3 — Deploy on ACK

1. Apply Namespace, ServiceAccounts, and ConfigMap.
2. Apply `inventory-service` Deployment/Service first and observe Nacos registration.
3. Apply `order-api` Deployment/Service and verify Nacos discovery and `/api/quotes`.
4. Wire ALB/Ingress/TLS once ready.
5. Verify readiness, graceful shutdown, permissions, and logging.

### Phase 4 — Traffic Rules and Observability

1. Measure baseline QPS/p95/5xx.
2. Apply a 5 QPS Sentinel rule for `quoteSku` and ramp load to trigger 429s.
3. Move the flow rule to a Nacos dynamic datasource if supported by your edition/version and auth setup; verify rules persist across restarts.
4. Simulate slow/failing inventory, configure separate timeouts/circuit breakers, and compare against flow control.
5. Inspect MSE/SLS/ARMS/CloudMonitor dashboards and accrued spend.

### Phase 5 — Release, Rollback, and Stability

1. Push `order-api:v2` with a small change via rolling update honoring `maxSurge/maxUnavailable`.
2. Inject a controlled v2 error in the lab and use Git revert/rollout policy to restore v1.
3. Confirm Nacos drops unhealthy instances promptly and traffic stops hitting unready old pods.
4. Summarize SLOs, availability, blocked traffic, security, and costs.
5. Clean up all lab resources cleanly after acceptance.

## 18. Practicing ACK Observation Commands

Use these **read-only** commands once connected to the lab context and namespace:

```bash
kubectl --context ack-lab get nodes -o wide
kubectl --context ack-lab -n commerce get deploy,po,svc
kubectl --context ack-lab -n commerce get pods -o wide
kubectl --context ack-lab -n commerce describe deployment order-api
kubectl --context ack-lab -n commerce describe deployment inventory-service
kubectl --context ack-lab -n commerce get events --sort-by=.lastTimestamp
kubectl --context ack-lab -n commerce rollout status deployment/order-api
kubectl --context ack-lab -n commerce get hpa
```

Connectivity check from an **authorized debug pod** in the lab namespace:

```bash
# Example only; supply an actual debug pod/image and utilities.
# Check the operator-provided registry endpoint:
nc -vz mse-nacos.example.invalid 8848
nc -vz mse-nacos.example.invalid 9848
```

Do not assume every container ships `nc`/`telnet`, and never install ad-hoc debug tools inside production images. Use approved debug containers/ephemeral pods or observability tools instead. Never print Nacos client configs containing AKs/secrets to logs.

### 18.1. Nacos Failure Scenarios

| Symptom | Likely Cause | Evidence / Resolution |
| --- | --- | --- |
| Pod Ready but service missing in Nacos | Discovery disabled, wrong namespace/group, auth/endpoint | Check MSE console in right namespace and app logs |
| `Client not connected,current status:STARTING` | gRPC 9848 blocked, VPC/whitelist, version mismatch | Test 8848/9848 network; check MSE edition/client version |
| App pulls config from wrong environment | Wrong Nacos namespace ID/group/Data ID | Compare config inventory against actual namespace ID |
| `spring.config.import` missing | Config starter present without Data ID import | Add explicit `nacos:...` or intentional `optional:nacos:...` |
| Config updated but bean unchanged | Bean lacks refresh, listener missing, client stale | Check refresh semantics and active property sources |
| Client auth rejected despite healthy network | Misconfigured MSE RAM auth/credential provider | Verify role/session/extension; never revert to default password |
| `order-api` fails to call `inventory` | Unregistered service, unroutable pod IP, wrong Feign name | Check Nacos instance list, network policies, Feign exceptions |
| Pod IP changed but Nacos still stale | Deregistration/heartbeat lag | Graceful shutdown, instance health/cache lag |

## 19. Functional and Resilience Test Matrix

| ID | Scenario | Lab Action | Expected Result |
| --- | --- | --- | --- |
| T01 | Registry success | Start both services | Both register in Nacos under right namespace |
| T02 | Service discovery | `order` calls `inventory` via Feign | Quote returns inventory data |
| T03 | Dynamic instances | Scale inventory 1 → 2 | Nacos list and routing update |
| T04 | Pod replacement | Delete one inventory lab pod | Service continues after convergence window |
| T05 | Config import | Update non-sensitive property | App applies update per configured refresh mode |
| T06 | Config auth isolation | Staging identity reads prod Data ID | Denied by policy |
| T07 | Sentinel baseline | Load below 5 QPS/instance | Quotes succeed within SLO |
| T08 | Sentinel overload | Load above flow rule | HTTP 429; blocked metric increases |
| T09 | Dynamic rule persistence | Restart pod after Nacos rule setup | Rule reloads automatically |
| T10 | Inventory timeout | Inject inventory delay in lab | Order returns clear error/degradation, never fake success |
| T11 | Circuit breaker | Inventory errors cross threshold | Breaker opens per rule and recovers cleanly |
| T12 | Nacos disruption | Temporarily block Nacos connection in lab | Cache/health behave per policy; no restart storm |
| T13 | Image rollback | Deploy faulty v2 regression in lab | Revert image/config; SLO recovers |
| T14 | Tenant auth | Cross-tenant user calls order | Backend denies when authz is implemented |
| T15 | ACR/image pull | Wrong tag or insufficient credentials | Pod fails with clear event; do not widen permissions |
| T16 | Cost/cleanup | Finish lab | Unneeded resources released |

Perform chaos drills only in an **isolated staging/lab** or explicitly approved environment; never inject faults into live customer workloads.

### 19.1. Spike Testing and Measuring QPS

For a 5 QPS/pod rule with 2 pods, drive 20 req/s for 60 seconds using an approved load tool. Record:

```text
Target load:         20 requests/second
Duration:            60 seconds
Replicas:            2
Sentinel flow rule:  5 QPS per instance (lab)
Metrics:
  - HTTP 200 per second:       ...
  - HTTP 429 per second:       ...
  - HTTP 5xx per second:       ...
  - p95 for successful calls:  ...
  - Inventory request rate:    ...
  - Blocked by resource:       quoteSku
```

Do not assert an exact 10 passed/s and 10 blocked/s split: traffic distribution, sliding windows, and concurrency introduce variance. Base conclusions on **measured numbers**, verifying the backend stays healthy without unexpected 5xx errors.

### 19.2. Nacos Outage Scenario

A Nacos outage does not necessarily break all business requests immediately: existing clients hold local registry/config caches and open connections. However, newly starting pods needing to fetch configs/registries may **fail fast**, or stale instance caches may cause timeouts. Therefore:

- Test **running pods** separately from **new pods starting during a Nacos outage**.
- Measure cache TTLs and business-path survival.
- Prevent readiness/liveness probes from causing a restart cascade when MSE temporarily disconnects.
- Document the incident state and restore the dependency before rolling out mass pod changes.

## 20. Incident Drills and Rollback

### 20.1. Sample Runbook for Rising `order-api` 5xx

1. Record UTC time, revision/image digest, MSE namespace, Nacos connection status, and error types.
2. Separate **Sentinel 429 blocks** from **Feign 503 timeouts**, **Nacos discovery failures**, and **application 500s**.
3. Pause ongoing rollouts/canaries when error budgets are threatened.
4. Check the MSE Nacos service list to confirm which inventory instances are healthy and routable.
5. Inspect ACK readiness/pod events, Feign timeouts, Sentinel block counts, and ALB target health.
6. If a Nacos config/rule changed recently, revert **only the modified Data ID** and verify propagation.
7. If a new image is faulty, revert desired state in Git and watch the ACK rolling update; remember GitOps overwrites manual `kubectl rollout undo`.
8. Confirm quotes succeed, p95 and 5xx return to baseline, and inventory is no longer overloaded.
9. Post-incident, finalize the timeline, evidence, and action items; never delete sensitive logs or skip audits.

### 20.2. Pitfalls to Avoid

- Setting Sentinel QPS too low and treating 429 as a "system failure" when it is **policy working as designed**.
- Scaling HPA to 20 pods and pushing total QPS past what RDS or inventory can sustain.
- Pointing liveness at `/actuator/health` including Nacos/RDS, triggering cascading pod restarts.
- Editing in-memory rules on one pod and expecting all replicas to retain them after restarts.
- Storing MSE RAM credentials in ConfigMaps and committing them to Git.
- Letting lab services in the default Nacos Public namespace reach production services.
- Exposing internal ALB endpoints or the Nacos console to the Internet without authentication.
- Enabling the MSE Governance agent alongside conflicting Sentinel Feign auto-config without checking docs.
- Verifying Nacos port 8848 works while ignoring blocked gRPC port 9848.
- Claiming "Sentinel circuit breaking tested" when only a QPS `FlowRule` was exercised.

## 21. Capstone Cost Control

Alibaba Cloud can bill multiple resources concurrently:

| Resource | Cost Components to Check | Lab Optimization |
| --- | --- | --- |
| ACK | Cluster fee by mode/edition, ECS worker nodes or compute charges | Pick minimal test sizing and limit runtime hours |
| ECS/node pools | vCPU/RAM/disk, public networking if enabled | Shut down/clean up lab compute per policy |
| MSE Nacos | Instance, edition/capacity, and mode-specific features | Size modestly and release when unused |
| ALB | Instance fee, LCUs, and public EIP/CDT | Use port-forward for internal tests before public exposure |
| ACR | Image storage/instance/traffic per edition | Apply image retention; avoid unbounded pushes |
| RDS/OSS (extension) | Instance, backups/storage, requests, network | Keep datasets small and clean up post-test |
| CloudMonitor/ARMS/SLS | Metric ingestion, trace/log storage, and retention | Use purposeful sampling and retention |
| NAT/EIP/CDT | Outbound Internet, NAT processed traffic, IP/instance fees | Prefer private endpoints and limit egress |
| KMS/Secrets Manager | API calls and key/secret usage per product | Avoid creating unbounded test secrets |

**Never treat MSE Nacos and MSE Governance as a single charge**: registry/config services and governance may carry distinct billing models, trials, or editions. Before enabling any add-on, check official pricing for your region/date, set a budget, and document cleanup steps.

### 21.1. Illustrative Cost Breakdown

A lab running continuously for 2 days incurs:

```text
3 worker nodes × unit_hour_price × 48 hours
+ MSE_Nacos_instance_hour_price × 48 hours
+ ALB_instance_hour_price × 48 hours
+ ALB_LCU_fee (if applicable)
+ image/log/network/storage usage fees
```

Prices are not hardcoded here; pull actual rates from Billing/Cost Analysis. During cleanup, confirm **clusters, MSE instances, ALBs, EIPs, disks, images, logs, and resource plans** stop accruing unexpected fees. Never delete buckets/RDS holding retention-bound data or another team's shared resources.

## 22. Advanced Options and Technical Limitations

### 22.1. Real Ordering with RDS and Transactions

To add `POST /api/orders`: RDS schema needs `orders`, `order_items`, `idempotency_keys`, and an outbox for event publishing. Requirements:

- Enforce tenant, user, and item authorization.
- Define clear transaction boundaries; never double-charge on retries.
- Test race conditions when concurrent buyers target the same SKU.
- Flow rules protect endpoints from bursts without replacing transaction locks/consistency.
- Test database rollbacks and backward-compatible schemas.

### 22.2. Using MSE Microservices Governance Instead of OSS Client Rules

To test managed MSE governance:

1. Verify ACK/MSE governance availability in your region and supported versions.
2. Review docs and remove conflicting Sentinel OSS Feign auto-configurations.
3. Onboard apps via the supported controller/agent rather than attaching arbitrary Java agents.
4. Configure throttling/isolation/circuit-breaking policies in MSE and verify traffic and billing.
5. Compare ownership, rule persistence, dashboards, auditing, and rollback against Sentinel OSS datasources.

**Do not treat this as a zero-effort "plug-in."** Adopting managed governance is an architectural branch requiring approval and does not automatically alter Nacos service discovery or Kubernetes networking.

### 22.3. Preventing Nacos from Becoming a Single Point of Failure

With managed MSE Nacos, check availability/editions, connection limits, health, backups, and regional support. With self-hosted Nacos, provision node quorum, database, and backups per official guidance. Design clients to handle registry/config unavailability **within bounded limits** so stale caches never direct calls indefinitely to dead instances or honor revoked security configs.

## 23. Project Grading Rubric

| Category | Max Points | Evidence |
| --- | ---: | --- |
| **Architecture and network** | 15 | Diagram, VPC/SGs, ingress exposing only order, private internal paths |
| **ACK/ACR deployment** | 15 | Image digests, 2 deployments, probes, Service/Ingress, rollout |
| **Nacos discovery** | 15 | 2 services registered, Feign calls succeed, pod replacement needs no URL edit |
| **Nacos Config** | 10 | Namespace/group/Data ID, config import, reload test, versioning/rollback |
| **Sentinel traffic protection** | 15 | Flow rule + 429, metrics, persistence; circuit-breaker test for full marks |
| **Security / least privilege** | 10 | No plaintext secrets, private endpoints, RAM/RBAC/client auth |
| **Observability and resilience** | 10 | p95/5xx/429, Nacos/Feign logs, failure and rollback tests |
| **Cost, docs, cleanup** | 10 | Cost inventory, runbooks, artifacts, resource cleanup |
| **Total** | **100** | Backed by verifiable documentation and evidence |

**Suggested passing bar:** 70+ points with zero critical safety violations; leaked Secrets/AccessKeys, sensitive public buckets, or unproven Nacos discovery blocks completion regardless of total numerical score. Instructors/teams may adjust weights as needed.

## 24. Final Acceptance Report Template

```text
SERVICE_NAME:                CLOUD_PROVIDERS_ALIBABA
Project:                     ACK + Nacos + Sentinel Microservices
Region/account:              <lab account / region>
ACK cluster/namespace:       <cluster id / commerce>
Node pool/CNI/CSI:           <...>
MSE Nacos edition/version:   <...>
MSE Nacos endpoint type:     private / ... (no secrets)
Nacos namespace ID/group:    <... / COMMERCE>
Service registrations:       order-api, inventory-service
Config Data IDs:             order-api.properties, inventory-service.properties
Sentinel resource/rules:     quoteSku, 5 QPS/pod; optional inventoryLookup
Rule persistence:            local demo / Nacos datasource / managed governance
Image versions/digests:      <order digest>, <inventory digest>
ALB/TLS/Ingress:             <enabled / not in lab scope>
Functional tests:            <T01-T16 PASS/PARTIAL/FAIL>
QPS load and response codes: <p95, 200, 429, 503, 5xx>
Nacos outage test:           <results for running/new pods>
Rollback test:               <procedure and measured result>
Security review:             <RAM, RBAC, secrets, Nacos auth>
RDS/OSS extension:           <done / out of scope>
Observability evidence:      <dashboards/logs, no secrets>
Cost and cleanup:            <estimate and resources released>
Outstanding risks/actions:   <owner, deadline, acceptance criteria>
Overall outcome:             PASS / PARTIAL / FAIL
```

Mark **PASS** only when measured and verified within actual scope. If RDS/OSS was omitted, state "out of scope" rather than pretending it was tested. If only manifests exist without ACK access, record "design complete / runtime unverified" and do not claim deployment PASS.

## 25. Self-Assessment Questions

1. Why does this lesson require Nacos even though Kubernetes Service DNS already exists?
2. How do a Nacos namespace, Nacos group, and Kubernetes namespace differ?
3. Why should Nacos Config in 2025.x use `spring.config.import` instead of `bootstrap.yml`?
4. Why must port 9848 be checked when MSE Nacos clients configure server address port 8848?
5. How can you prove Feign calls `inventory` via Nacos rather than a hardcoded IP?
6. Why can a brief error window occur when a pod is Ready before Nacos instance health updates?
7. Does Sentinel `FlowRule.setCount(5)` across 4 pods enforce a global 5 QPS cap?
8. How does `blockHandler` differ from `fallback` and circuit-breaking rules?
9. Why can rules created directly in the Sentinel Dashboard vanish after a restart?
10. What auth/ownership risks arise with dynamic Sentinel rules stored by Data ID/Group/Namespace in Nacos?
11. Why should shared Nacos/RDS dependencies not be placed in the liveness probe?
12. When inventory is down, why is returning "order confirmed" from a fallback dangerous?
13. How can scaling up HPA replicas exhaust RDS connections?
14. What are the operational differences between Sentinel OSS and MSE Microservices Governance?
15. Why shouldn't `SentinelFeignAutoConfiguration` be blindly combined with the MSE governance agent?
16. Which metrics prove traffic is properly rate-limited rather than failing with app 500s?
17. How does rolling back a container image differ from rolling back a Nacos Data ID?
18. Which Alibaba Cloud resources can keep accruing charges after deleting a Deployment in ACK?

## 26. Official Documentation

Use these sources to check compatibility and operational guidance; always verify against your **date, Spring Cloud Alibaba branch, MSE edition, ACK version, and region**:

- [Spring Cloud Alibaba — 2025.x Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/): Spring Boot, Cloud, Nacos, Sentinel compatibility matrix.
- [Spring Cloud Alibaba — Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/): discovery and configuration center.
- [Spring Cloud Alibaba — Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/): `spring.config.import`, namespaces/groups, health checks, and refresh.
- [Spring Cloud Alibaba — Sentinel Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/): starter and `@SentinelResource`.
- [Spring Cloud Alibaba — Sentinel Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/): RestTemplate integration and rules/fallbacks.
- [Sentinel — Dynamic Rule Configuration](https://github.com/alibaba/Sentinel/wiki/Dynamic-Rule-Configuration): rule datasources, Nacos, and dashboard persistence.
- [MSE — Connect Spring Cloud to Nacos](https://www.alibabacloud.com/help/en/mse/getting-started/create-a-service-registry-on-mse-for-spring-cloud-applications): registry/consumer/provider setup.
- [MSE — Enable Nacos access authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos): RAM auth, client credentials, and extensions.
- [MSE — Troubleshoot Nacos connections](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-an-application-fails-to-connect-to-an-mse-nacos-instance): 8848/9848, VPC/whitelist, and client compatibility.
- [MSE — Connect ACK applications to governance](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster): integration and Sentinel Feign conflict warning.
- [MSE — Traffic protection](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/): throttling, isolation, circuit breaking, and hotspot controls.
- [Alibaba Cloud ACK](https://www.alibabacloud.com/help/en/ack/): Deployments, node pools, networking, and observability.
- [Alibaba Cloud Container Registry](https://www.alibabacloud.com/help/en/acr/): private registries and image management.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/), [HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/), and [Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): foundational Kubernetes mechanisms.

**Key takeaway:** an ACK + Nacos + Sentinel capstone succeeds when **both microservices run on ACK, Nacos discovery and configuration genuinely operate, and Sentinel enforces verified traffic protection rules**—all deployed with immutable images, least-privilege networking and identities, proper probes, SLO monitoring, rollback capability, and cost control. A demo returning HTTP 200 is not enough; you must prove the system handles **normal traffic, overload, and dependency failures** properly.
