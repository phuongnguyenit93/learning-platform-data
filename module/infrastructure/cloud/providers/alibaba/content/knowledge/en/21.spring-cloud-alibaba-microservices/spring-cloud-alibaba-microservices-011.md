# Gray Release and Microservice Version Routing

An e-commerce platform operates three microservices—**Order Service → Inventory Service → Pricing Service**—on Alibaba Cloud. The development team prepares to launch Pricing v2 with updated promotional rules. Replacing every instance at once risks impacting all orders if a logic bug ships. Updating only 5% of Pods while **Service Discovery / LoadBalancer still distributes randomly** across v1 and v2 lets the same user see two inconsistent prices. Likewise, if the gateway routes a request to an Order Service canary while the next hop hits stable Inventory, the request chain misses the intended test path.

**Gray release** is a controlled rollout directing a **subset of traffic or target users** to a new version, measuring outcomes, and ramping traffic gradually with halt/rollback controls. **Version routing** determines which service instances carrying a **tag, metadata, or version** receive each HTTP/RPC call. Across multi-hop architectures, **end-to-end canary (full-link gray)** preserves cohort identity across services that have canary instances while falling back to baseline/stable on services without canary deployments per policy.

This lesson belongs to **Microservices with Spring Cloud Alibaba** in the **CLOUD_PROVIDERS_ALIBABA** module, covering Spring Boot operation on Alibaba Cloud across RAM, VPC, ECS, OSS, RDS, containers, serverless, and events with security, scaling, observability, and cost control. Content focuses on **Spring Cloud Alibaba + Nacos Discovery/Config**, **Microservices Engine (MSE) Microservices Governance**, **MSE Cloud-native Gateway / MSE Ingress**, **ACK**, **Serverless App Engine (SAE)**, and **Enterprise Distributed Application Service (EDAS)**, alongside **RocketMQ**, RDS, and observability impacts.

> **Reference scope 2026-11-29.** Features, UIs, compatible frameworks, Java agents, editions, gateways, quotas, and pricing vary by Region and release date. Never conflate **Nacos gray configuration**, **single-service tag routing**, **MSE end-to-end lanes**, **Kubernetes rollouts**, and **SAE/EDAS canary** as one identical feature. Examples are **LAB/simulated**; never deploy to production, alter live routing, grant permissions, mutate databases, or execute destructive commands merely for study.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish rolling updates, blue–green, canary/gray release, A/B testing, feature flags, and gray configurations.
2. Explain **Nacos registration metadata**, **MSE instance tags**, **gateway ingress rules**, and **client-side LoadBalancers**.
3. Design cohort routing using **headers, cookies, query parameters, user/tenant hashes**, or percentages.
4. Separate **single-service MSE tag-based routing** from **full-link lanes** and know when baseline fallback occurs.
5. Attach `alicloud.service.tag` to ACK Pod templates or ECS Java processes and verify live status.
6. Verify JDK/Spring Boot/Spring Cloud/Gateway/MSE Java agent compatibility against 2026 matrices.
7. Trace hop-by-hop routing through Gateway, Feign, RestTemplate, WebClient, and MQ.
8. Protect business correctness when v1 and v2 share RDS, caches, MQ, and payment gateways.
9. Design safe rollbacks using **expand–migrate–contract**, versioned events, and idempotency.
10. Monitor **cohorts, QPS, p95/p99, error rates, saturation, conversion, cost, and rollout guardrails**.
11. Complete tabletop labs, read-only inspections, routing truth tables, and Go/No-Go checklists ahead of production.

## 2. How Deployment and Routing Strategies Differ

| Strategy | How it runs | Best suited for | Does NOT guarantee |
|---|---|---|---|
| **Rolling update** | Replaces v1→v2 Pods in batches | Routine deployments | Sticky user/version routing |
| **Blue–green** | Two complete environments; flips traffic | Fast switchover and rollback | Safe database rollback |
| **Gray/canary** | Directs a subset of users/requests to v2 | Limiting blast radius | End-to-end multi-hop accuracy |
| **A/B testing** | Consistent cohorts observe two variants | Comparing conversion or UX | Business state isolation |
| **Feature flag** | Toggles v2 logic inside one binary | Decoupling deploy from release | Runtime version isolation |
| **Nacos config canary** | Pushes updated config only to select instances | Testing configuration changes | Routing RPCs to new binaries |
| **Tag-based routing** | Matches traffic to nodes by tag | Single service or RPC hop | Propagating tags across full call chain |
| **End-to-end lane** | Propagates lane identity across supported RPCs | Testing multi-service new versions together | Separate RDS/MQ storage |
| **Shadow/mirror** | Clones live requests to a test version | Validating read-only paths | Safety when writes/side effects exist |

A 5% traffic canary does not equal 5% of unique users, especially if heavy VIP users generate disproportionate QPS.

### 2.1. Deploying a Version Does Not Automatically Route It Correctly

Rolling out v2 in Kubernetes launches new Pods, yet Nacos/LoadBalancer still distributes traffic randomly across all v1/v2 Pods registered under that service name. Adding `version: v2` in Kubernetes Deployment labels **does not instruct Spring Cloud LoadBalancer to filter versions**. Always identify **which control plane** governs routing.

### 2.2. Feature Flags vs. Traffic Isolation

When v2 alters only an isolated business branch, feature flags avoid running extra versions while still needing flag rollback, observability, and tests. When swapping networking libraries, JVM versions, or RPC protocols, canary lanes provide cleaner isolation than feature flags alone.

## 3. Spring Cloud Alibaba Architecture on Alibaba Cloud

~~~mermaid
flowchart LR
  USER["Client"] --> GW["MSE Gateway / Ingress / Spring Gateway"]
  GW --> A["Order v1 + gray"]
  A --> B["Inventory v1 + gray"]
  B --> C["Pricing v1 + gray"]
  A -. "registry" .-> NACOS["MSE Nacos"]
  B -. "registry" .-> NACOS
  C -. "registry" .-> NACOS
  MSE["MSE Governance + Java agent"] --> GW
  MSE --> A
  MSE --> B
  MSE --> C
  A --> DB["RDS"]
  A --> MQ["RocketMQ"]
  A --> OBS["ARMS/SLS/CloudMonitor"]
  GW --> OBS
~~~

| Component | Primary role | Limitation |
|---|---|---|
| **Nacos Discovery** | Registry, service instances, namespace/group/metadata | Metadata alone is not a routing policy |
| **Nacos Config** | Config distribution, gray configs | Does not select target binary versions |
| **Spring Cloud LoadBalancer / OpenFeign** | Client instance picking / HTTP calls | Unaware of lanes by default |
| **Spring Cloud Gateway** | L7 ingress predicates and filters | Does not propagate gray automatically down every hop |
| **MSE Microservices Governance** | Agent, tag routing, full-link lanes, protections/metrics | Requires onboarding and compatible frameworks/versions |
| **MSE Gateway/Ingress** | Cloud ingress, routing, authentication | Gateway tag rules can conflict with full-link lanes |
| **ACK** | K8s Deployments, Services, readiness | Labels do not execute L7 routing or agent wiring |
| **SAE/EDAS** | Managed canary deployments and rollbacks | Governed by modes, quotas, and specific control planes |
| **RDS/RocketMQ** | Persistent state and messaging | Not isolated per lane automatically |

**Nacos** locates instances; **MSE Microservices Governance** steers traffic via instrumentation/agents. Using Nacos does not grant full-link gray automatically. Without MSE, teams must implement custom LoadBalancer policies or compatible gateway/mesh routing within their release train.

### 3.1. Conditional Instrumentation

MSE agents propagate lane context across **supported** frameworks and protocols (Spring Cloud, Dubbo, and documented HTTP clients). Raw socket clients, gRPC, Go/PHP services, or custom async thread pools can drop context or require ASM/alternate SDKs. Never assume "zero code changes" holds universally across topologies.

## 4. Routing Decisions Happen Across Four Layers

~~~mermaid
flowchart TD
  IN["Client request"] --> AUTH["Authenticate + trusted identity"]
  AUTH --> COHORT{"Cohort rule"}
  COHORT -->|"Matched"| GRAY["lane=gray"]
  COHORT -->|"Unmatched"| BASE["lane=baseline"]
  GRAY --> REG["Registry: discover healthy instances"]
  BASE --> REG
  REG --> LB{"Tag-aware routing?"}
  LB -->|"Gray available"| G["Choose gray provider"]
  LB -->|"No gray provider"| F["Fallback base / fail closed per policy"]
  LB -->|"Base request"| B["Choose untagged provider"]
  G --> PROP["Propagate context next supported RPC"]
  F --> PROP
  B --> PROP
~~~

Measure each stage independently:

1. **Ingress identity:** which verified user/tenant sent the request?
2. **Cohort assignment:** did the request match a gray cohort rule?
3. **Provider selection:** did the load balancer pick an appropriately tagged node?
4. **Propagation/fallback:** does context survive A→B→C, and what happens if no gray provider exists?

A request can traverse A-gray → B-stable (when B lacks gray) → C-gray **if MSE preserves lane context across B**. If B is uninstrumented or calls C via an unsupported client, C falls back to stable. Falling back to stable B works only for compatible APIs; it is **dangerous** if v2 schemas or side effects require B-gray.

## 5. Content-Based Routing and Sticky Cohorts

2026 MSE docs recommend **content-based routing** whenever traffic identity is recognizable—matching URL paths, headers, cookies, parameters, or HTTP bodies per framework support.

| Rule | Target cohort | Safety prerequisite |
|---|---|---|
| `X-Canary-Cohort=qa` from trusted gateway | QA | Gateway strips client-supplied headers and injects verified one |
| `hash(userId)%100<5` | Consistent 5% of users | Verified `userId`, fixed salt |
| `tenantId=tenant-lab` | Pilot tenant | Extracted from verified auth token |
| Cookie `experiment=b` | A/B slice | Signed/tamper-proof cookie |
| `path=/api/v2/quotes` | v2 API | Enforce full authorization on v2 endpoints |

**Never trust raw headers or cookies sent directly from Internet clients** to unlock endpoints or sensitive data. Header routing is not authentication; gateways must strip or overwrite internal routing headers per policy.

### 5.1. AND, OR, and Rule Predicates

Suppose only QA users inside a test tenant hitting `/pricing/quote` should reach gray. Enforce **AND** across verified role, tenant, and path. Accidentally picking **OR** lets any user matching the path into gray. In the MSE tag-routing console, toggling "Meet all / Meet any" directly alters matching—test both positive and negative cases.

### 5.2. 10% of Requests Is Not 10% of Sessions

If one session issues 5 requests and a router picks **10% independently per request**, the probability at least one hits gray is:

\[
1-(1-0.1)^5\approx40.95\%
\]

Hence multi-step flows should apply **deterministic hashing on verified user/tenant IDs** or signed sticky cohort cookies where possible. MSE docs note **ratio-based** rules can send consecutive requests from the same source to different lanes—do not expect stickiness from percentages alone.

## 6. Ratio-Based Canaries and Rollout Ladders

| Stage | Gray | Stable | Gate |
|---|---:|---:|---|
| Internal smoke | 0% production | 100% | Contract and security tests |
| Canary 1 | 1% | 99% | Error rates, p99, payment side effects |
| Canary 2 | 5% | 95% | Load, DB errors, business KPIs |
| Canary 3 | 10% | 90% | Saturation, retries, timeouts |
| Canary 4 | 25% | 75% | Statistically meaningful stable vs. gray comparison |
| Canary 5 | 50% | 50% | Capacity, retention, backup health |
| Promotion | 100% v2 | 0% v1 | Approvals, ongoing watch, cleanup |

Ratios and steps are **illustrative samples**, not enforced MSE workflows. Gate duration depends on volume: at 100 requests/hour, 1% yields one request/hour, making "zero errors" statistically meaningless.

### 6.1. Sticky Percentage Pseudocode

~~~text
bucket = stableHash(verifiedUserId + experimentSalt) % 100
isCanary = bucket < 5

Requirements:
  verifiedUserId from authentication, not arbitrary header
  fixed experimentSalt during rollout
  deterministic algorithm across all gateway replicas
  record cohort assignment for debugging
  handle anonymous clients with signed sticky cookie
~~~

This is a **conceptual pattern**, not MSE's internal hash formula. Specific MSE rules support percentage hashing on header keys; test exact behavior per gateway, agent, and mode.

### 6.2. Bursts, Heavy Users, and Skew

If the 5% gray cohort includes VIP accounts generating 35% of QPS, small canary pools saturate fast. Monitor **per-version QPS, p50/p95/p99, CPU, memory, GC, connection pools, lock contention, and downstream 429s** rather than promoting purely on healthy Pod status.

## 7. Single-Application MSE Tag-Based Routing

Per **Configure tag-based routing (August 27, 2026)**:

1. Onboard the application to MSE Microservices Governance and assign tags to instances.
2. Open MSE Governance Center → **Application Governance → Traffic Management → Tag-based Routing**.
3. Pick `Application`/`Tag`/`Framework type`, HTTP path, and matching conditions.
4. Matching traffic routes to instances bearing the matching tag.
5. Unmatched traffic follows **Traffic Distribution** weights between tagged and untagged instances.
6. Verify responses carry actual provider version/Pod IP headers and metrics.

LAB example:

~~~text
Application: pricing-service
Canary tag: gray
Traffic Distribution for unmatched requests:
  untagged: 100%
  gray: 0%
Rule: qa-pricing-v2
  framework: Spring Cloud
  path: /pricing/quote
  condition: trusted X-Lab-Cohort == qa
  target tag: gray
Expected:
  QA -> gray Pricing
  normal -> untagged stable Pricing
~~~

Do not paste this illustrative block into the Console as config. Single-service tag routing **does not create a full-link lane**: dropping headers or context on one hop lets downstream calls lose version pinning.

## 8. MSE End-to-End Canary Lanes

Per **MSE Cloud-native Gateway end-to-end canary (July 17, 2026)**:

- **Lane:** group of tagged versions, e.g., `gray`.
- **Lane group:** lanes sharing entry points and applications inside one namespace.
- **Base environment:** **untagged** instances serving as stable/fallback.
- **Traffic entry:** MSE Cloud-native Gateway, MSE Ingress, or integrated self-managed Java Gateway/Zuul per docs.
- **Propagation:** agents carry context across supported Spring Cloud and Dubbo calls.
- **Fallback:** when a target service lacks a gray instance, traffic routes back to base.
- **Conflict warning:** end-to-end lanes leverage **MSE Microservices Governance** tag routing, distinct from gateway tag routing; avoid stacking conflicting manual canary/tag rules on the same apps.

~~~mermaid
flowchart LR
  CLIENT["Client cohort=gray"] --> GW["MSE Gateway"]
  GW --> A1["Order gray"]
  A1 --> B1["Inventory gray"]
  B1 --> C1["Pricing gray"]
  GW --> A0["Order base"]
  A0 --> B0["Inventory base"]
  B0 --> C0["Pricing base"]
  A1 -. "B-gray missing" .-> B0
  B0 -. "supported context propagation" .-> C1
~~~

**Important:** a lane does not isolate RDS or MQ, snapshot transactions, or stop canaries from corrupting stable data. An incompatible schema edit in 1% gray traffic can break 99% stable despite perfect routing.

### 8.1. Content-Based vs. Ratio-Based Within a Lane Group

| Mode | Benefit | Risk |
|---|---|---|
| Content-based | Sticky cohorts, straightforward tracing | Requires trusted identifiers |
| Ratio-based | Works for legacy clients lacking cohort keys | One user can bounce across lanes |
| QA manual cohort | Targeted testing, clear verification | Does not model production load skew |

2026 docs specify keeping **one consistent mode across a lane group**, selected when creating the first lane. Do not treat switching modes mid-rollout as a trivial toggle.

## 9. MSE Gateway, MSE Ingress, and Java Gateways

### 9.1. MSE Cloud-Native Gateway

An L7 gateway integrating ACK, Nacos/service discovery, and auth policies. For full-link gray, choose **ingress type MSE Cloud-native Gateway**, pick your gateway instance, enroll lane-group apps, and align matching rules. 2026 docs specify **gateway 2.0.6+** for latest full-link capabilities—though version 2.0.6 still cannot instrument arbitrary unsupported Java libraries.

### 9.2. MSE Ingress

On ACK / ACK Serverless, **MSE Ingress end-to-end canary (July 17, 2026)** requires an installed/authorized MSE Ingress Controller plus **MSE Microservices Governance Professional Edition**, with lane-group apps recognized. Never invent custom Kubernetes annotations to force routing; rely on documented controller versions and MSE Console configs.

### 9.3. Self-Managed Spring Cloud Gateway or Zuul

**End-to-end canary with self-managed Spring Cloud Gateway/Zuul (June 20, 2026)** supports Java gateway apps carrying the MSE agent. External NGINX/APISIX gateways need appropriate context forwarding. Never combine a custom header-mutating filter with overlapping MSE cohort rules without documenting precedence.

## 10. Tagging ACK Pod Templates for MSE

Per 2026 MSE tag-routing docs, agent/pilot onboarding uses Pod template labels such as:

- `msePilotAutoEnable: "on"`
- `msePilotCreateAppName: pricing-service`
- `alicloud.service.tag: gray`

~~~yaml
# ACK LAB ONLY. Never apply to production.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pricing-canary
  namespace: commerce-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: pricing-service
      release: gray
  template:
    metadata:
      labels:
        app: pricing-service
        release: gray
        msePilotAutoEnable: "on"
        msePilotCreateAppName: pricing-service
        alicloud.service.tag: gray
    spec:
      containers:
        - name: pricing
          image: registry.example.invalid/commerce/pricing:v2-lab
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Labels belong under `spec.template.metadata.labels`: putting `alicloud.service.tag` solely on Deployment `metadata.labels` will not label Pods. `readinessProbe` assumes an active Actuator readiness endpoint, and `registry.example.invalid` is a dummy registry domain requiring valid images and pull permissions.

### 10.1. Base Instances Must Remain Untagged

In MSE full-link lanes, the **base environment** comprises instances **carrying no lane tag**. Never arbitrarily label all stable Pods with `alicloud.service.tag=stable` assuming fallback still works—standalone tag routing behaves differently from full-link baseline fallback. Confirm recognized instances directly in MSE Console.

### 10.2. Kubernetes Service Bypass

A Kubernetes Service selecting `app=pricing-service` spans **both v1 and v2** on raw ClusterIP traffic. Direct `http://pricing-service` DNS calls via non-MSE-aware clients balance randomly across both versions. Inspect **actual call paths** and instrumentation/mesh rules rather than stopping at Pod labels.

### 10.3. Tagging Java Services on ECS

MSE docs support setting tags at JVM startup:

~~~text
-Dalicloud.service.tag=gray
~~~

This works only when agent onboarding, startup arguments, and service identity align; setting an unrelated environment variable is not equivalent to this Java system property.

## 11. Nacos Discovery Metadata Differs from MSE Service Tags

Spring Cloud Alibaba Nacos Discovery supports instance metadata via `spring.cloud.nacos.discovery.metadata`, namespace, group, and cluster-name (EDAS Nacos Discovery docs 2026).

~~~yaml
# Spring Cloud Alibaba LAB application.yml
spring:
  application:
    name: pricing-service
  cloud:
    nacos:
      discovery:
        server-addr: "nacos-lab.internal:8848"
        namespace: "lab-namespace-id"
        group: "DEFAULT_GROUP"
        metadata:
          release: "gray"
          buildVersion: "v2-lab"
~~~

**`metadata.release=gray` does not replace `alicloud.service.tag=gray`.** Nacos metadata exposes instance attributes during discovery without executing MSE lane routing. Without MSE, filtering by metadata requires writing and testing a custom Spring Cloud LoadBalancer selector matching your release train.

| Field | Role | Does NOT replace |
|---|---|---|
| Nacos namespace | Environment/team isolation inside registry | RAM/VPC isolation |
| Nacos group | Organizes registry/config scope | Ingress cohort rules |
| Nacos cluster-name | Locality/cluster affinity | Version tags |
| Nacos metadata | Custom instance key-value pairs | Automatic gray routing |
| MSE `alicloud.service.tag` | Selects tagged instances in governance | DB isolation |
| MSE lane/group | Full-link traffic identity | Business transactions |

### 11.1. Avoid Copying Legacy BOMs

Old Spring Cloud Alibaba tutorials referencing Ribbon or Boot 2 starters conflict with Boot 3 / JDK 21. Choose an officially compatible **Spring Cloud Alibaba / Spring Cloud / Spring Boot release train** and test Nacos registration, Gateway, Feign, and LoadBalancer in CI rather than hardcoding mismatched BOMs and assuming app boot proves routing works.

## 12. Building Your Own Version-Aware LoadBalancer

Outside MSE Governance, apps can implement custom `ServiceInstanceListSupplier` filters on Nacos metadata, provided they handle:

1. Metadata refresh, cache invalidation, and health checks.
2. Preventing client spoofing of trusted gateway context.
3. Sticky cohort propagation across every Feign, WebClient, and Reactor hop.
4. Clear fallback rules when no gray provider exists.
5. Ensuring retries do not flip versions mid-side-effect.
6. Avoiding hotspotting all traffic onto a single gray Pod.
7. Preserving zone routing, circuit breaking, and rate limits.
8. Metrics/traces reporting actual provider versions reached.
9. K8s readiness, deregistration, and graceful shutdown.
10. Cross-version API/schema compatibility.

~~~text
incomingRequest = authenticate(client)
cohort = assignCohort(verifiedUserId, policy)
routingContext = trustedContext(cohort, tenantId, traceId)

for every serviceCall:
  instances = registry.discover(serviceName)
  healthy = filterHealthy(instances)
  target = selectByVersionMetadataAndPolicy(healthy, routingContext)
  if no target: apply documented fallback or fail closed
  call target with supported context propagation
  log actual target version, lane and business outcome
~~~

This is **pseudocode**, not a drop-in implementation. Injecting `X-Gray=true` in Spring Gateway toward `lb://pricing-service` **does not automatically make downstream hops version-aware**.

## 13. MSE Compatibility Matrix: Check Per Feature

Per **Java frameworks supported by MSE Governance (March 11, 2026)**:

| Item | Documented for end-to-end canary in matrix |
|---|---|
| **JDK 8** | Recommended ≥ 8u212 on Kubernetes |
| **JDK 11/17** | MSE agent 2.9.x+ per matrix |
| **JDK 21** | MSE agent 3.2.x per matrix |
| **Spring Boot** | 2.x.x through **3.2.3** |
| **Spring Cloud** | E/F/G/H, 2020.x, 2021.x, 2022.x, 2023.x |
| **Spring Cloud Gateway** | **2.1.x–4.1.0** |
| **Spring Cloud LoadBalancer / Ribbon** | Matching associated Spring Cloud trains |
| **Nacos / Eureka / ZooKeeper** | Listed registry integrations |
| **Dubbo** | 2.7.x, 3.0.x, 3.1.x, 3.2.x |
| **HTTP clients on K8s Service** | Public preview, agent **4.2.5-proxyless** for matching scenarios |

**Never assume Spring Boot 3.4/4.x is supported** simply because it is newer, nor dismiss untested combinations blindly—this matrix reflects Alibaba Cloud's published scope at update time. Always re-check latest docs and POC your exact stack.

### 13.1. Gateway, Agent, and Pilot Versions Act as Separate Constraints

- Gateway **2.0.6+** for latest gateway full-link integration capabilities.
- Agent **3.2.3+** for percentage-based modes in specific MSE guides.
- `ack-onepilot 3.0.18+` in Cloud-native Gateway ratio docs.
- `4.2.5-proxyless` for public-preview proxyless HTTP-client Kubernetes scenarios.

Upgrading one piece does not unlock everything. Validate the full combination: JDK + Spring Boot/Cloud/SCA + gateway + LoadBalancer/client + Nacos + MSE agent/edition + ACK/SAE topology.

### 13.2. Compatibility Checklist

~~~text
JDK vendor/version/patch:
Spring Boot:
Spring Cloud release train:
Spring Cloud Alibaba / Nacos Client:
Nacos Server edition:
Gateway type/version:
RPC/HTTP clients:
MSE edition & agent:
ack-onepilot version:
App platform ACK / SAE / ECS:
Entry mode content / ratio:
Feature support by matrix: yes/no:
POC actual route trace:
Rollback owner/ticket:
~~~

## 14. Nacos Gray Configuration vs. Gray Traffic Routing

Nacos can push **updated configs to a targeted subset of clients** prior to global rollout (**Configure a canary release for a Nacos instance, June 20, 2026**, recommending **Nacos Client 2.x+**).

| Goal | Nacos Config canary | MSE traffic lane |
|---|---|---|
| Update a feature flag/config key | **Yes** | Not its primary role |
| Deliver new config to select instances only | **Yes** | Tagging versions is separate |
| Steer user A onto binary v2 | Does not do automatically | **Yes**, where routes support it |
| Propagate lane identity across A→B→C | No | **Yes**, via supported agents/frameworks |
| Roll back configuration edit | Restore prior config + refresh | Disable lane/rule, roll back Pods |
| Isolate databases | No | No |

Raising `pricing.discount.max-rate` from `0.10` to `0.15` on select instances **does not constrain QA cohorts to those instances**: LoadBalancer still spreads calls across updated and un-updated Pods. Testing per-cohort configs requires **pairing** config canaries with instance routing or per-principal feature evaluation.

### 14.1. Cross-Version Dynamic Config Risks

A v1 binary typically ignores newly added properties, yet renaming keys or changing strings to numbers can break v1 on restart. Map a binary-to-config compatibility matrix before rolling out both:

| Binary | Config v1 | Config v2 |
|---|---|---|
| v1 | OK | Must prove safe; may FAIL |
| v2 | Must stay safe during canary/fallback | OK |
| Legacy job worker | Must test | Must test |

**Never edit global production configs to "test"** expecting only v2 to read them. Use documented namespaces, data IDs, groups, and tag rules with saved rollback snapshots.

## 15. SAE: Batch Canary Releases and Governance Rules

**Serverless App Engine (SAE)** separates **application canary releases** from **MSE microservice governance canary rules**.

Per **SAE Canary release for an application (July 17, 2026)**:

- An app needs **more than one instance** to run a canary release.
- **Max canary batch is 50% of instances** during documented rollouts.
- Supports percentage-based traffic splitting or version/instance batching depending on mode.
- After validating the canary batch, operators decide whether to promote remaining instances or roll back.
- An app-level SAE canary does not automatically span downstream apps as a full-link lane.

Per **SAE Manage canary release rules (July 17, 2026)**:

- Microservice Traffic / Layer-7 canary rules tie to **MSE Governance Professional Edition** (billed separately).
- Applies to microservice apps created **on or after November 8, 2023** per published limits.
- Rules match content-based traffic, ALB Ingress, or microservice traffic by mode.
- **Deleting a rule does not halt MSE agent billing** while Microservices Governance stays enabled.
- **Disabling Microservices Governance** can restart apps and halt other governance features—require change approval.

### 15.1. Disciplined SAE Rollout Steps

Suppose `pricing-service` runs 4 SAE instances and wants a v2 canary:

1. Verify app, Region, namespace, and v1 health.
2. Prepare a signed v2 image/artifact and release notes.
3. Run an SAE canary batch sized within limits, e.g., **1 instance**.
4. Configure/verify rules routing **trusted QA/cohort traffic** to the canary if needed.
5. Verify target instance versions via traces, p95 latency, and business totals.
6. If v2 fails, roll back the batch instead of promoting.
7. If v2 passes, promote subsequent batches while watching downstream metrics.
8. Once the lane is retired, clean up rules/tags and review governance billing.

All steps are **illustrative runbook examples**, not live commands; check your Region and UI options first.

## 16. EDAS: Canary Releases Requiring Manual Approval/Promotion

Per **EDAS Implement canary releases for Kubernetes applications (March 10, 2026)**, EDAS:

1. Deploys v2 canary instances alongside the v1 baseline.
2. Routes traffic by **content**, **ratio**, or **lane** where supported.
3. Monitors health and verifies canary metrics.
4. Requires an operator to **manually approve/promote** v2 across remaining batches.
5. Rolls back the canary group on failure.

**EDAS never auto-promotes remaining batches purely from error-free metrics**; manual sign-off is required per docs.

### 16.1. Key EDAS Constraints

- **HSF** is excluded from the documented canary flow (Spring Cloud and Dubbo are supported per matrix).
- Spring Cloud apps reading `Deployment.Metadata.Name` or `Deployment.Metadata.Uid` internally may behave unexpectedly during EDAS canaries.
- **Direct SLB ingress straight to apps** may bypass EDAS canary policies; route through documented gateways or intermediate clients.
- Canary rules accept cookie, header, parameter, and percentage conditions.

Avoid conflating EDAS Kubernetes canary guides with MSE Cloud-native Gateway lanes or native K8s rollouts simply because all say "canary."

### 16.2. EDAS/SAE vs. ACK/MSE: Choosing a Starting Path

| Current stack | Initial choice | Cost / trade-off |
|---|---|---|
| Native ACK + Spring Cloud/Nacos | MSE Governance end-to-end lane + ACK Deployments | Agent fees, gateway/controller operations |
| Existing SAE managed apps | SAE canary + MSE rules as needed | Extra canary instances + separate MSE billing |
| EDAS-managed K8s apps | EDAS canary workflow | EDAS edition features, manual promotion |
| ECS Java Spring Cloud | MSE agent tags + Gateway or custom LoadBalancer | ECS/agent scaling, JVM startup flags |
| Polyglot ACK | MSE Java agent + ASM service mesh (where supported) | Sidecar overhead, mesh licensing/networking |
| Single stateless API | Gateway percent split or blue–green | Skip full-link agents when no downstream hops exist |

## 17. Cross-Language Full-Link: Java Agent + ASM

Imagine **Order (Java/Spring Boot)**, **Fraud (Go)**, and **Inventory (PHP)**. Instrumenting only Java lets Go/PHP hops strip tags. **Implement end-to-end canary release for polyglot applications (August 27, 2026)** coordinates **MSE Java agents + Alibaba Cloud Service Mesh (ASM) proxies** inside **MSE Governance Enterprise Edition** on supported ACK clusters.

~~~mermaid
flowchart LR
  G["Gateway assigns gray context"] --> JAVA["Order Java + MSE Agent"]
  JAVA --> GO["Fraud Go + ASM proxy"]
  GO --> PHP["Inventory PHP + ASM proxy"]
  JAVA --> J2["Pricing Java + MSE Agent"]
  GO --> REG["Service routing config + telemetry"]
~~~

**ASM does not magically propagate every protocol**: sidecars must match headers/tags, trust boundaries, and policies across actual HTTP/gRPC/RPC calls. Sidecars also add CPU, memory, latency, failure modes, and operational spend—never enable mesh proxies in production casually just for "polyglot support."

## 18. Headers, Cookies, RPC Metadata, and Context Propagation

### 18.1. How Context Traverses A→B→C

In Spring Cloud:

~~~mermaid
sequenceDiagram
  participant U as User
  participant GW as Ingress
  participant A as Order v2
  participant B as Inventory v2
  participant C as Pricing v2
  U->>GW: HTTPS request + auth
  GW->>GW: Resolve trusted cohort=gray
  GW->>A: Forward with managed lane context
  A->>B: Supported Feign/LoadBalancer RPC
  B->>C: Supported RPC with context
  C-->>B: Price
  B-->>A: Stock response
  A-->>GW: Order result
  GW-->>U: HTTPS response
~~~

**Injecting a custom HTTP header** at the gateway achieves nothing unless proxies and clients **accept, forward, and enforce** it. MSE full-link agents handle supported Spring Cloud and Dubbo calls natively—avoid tampering with internal undocumented MSE headers to force routes.

### 18.2. Feign / RestTemplate / WebClient Risks

| Client / hop | Risk |
|---|---|
| **OpenFeign** via service discovery | Hits wrong version if client/agent unsupported or context drops |
| **RestTemplate + LoadBalancer** | Falls back to base providers if uninstrumented |
| **WebClient / Reactor** | `ThreadLocal` context drops across async schedulers |
| **Raw URL / IP client** | Bypasses discovery and tag routing |
| **gRPC / custom clients** | May require ASM/proxy routing |
| **MQ consumer → RPC** | Async messages may carry no gray context |
| **Scheduled task → RPC** | Lacks ingress headers/cookies; must bind trusted job context explicitly |

Never rely blindly on **MDC/`ThreadLocal`** inside Reactor WebFlux, virtual threads, or async pools. Use framework-native context propagation and clear context post-request so pooled threads never leak cohorts or tenants across users.

### 18.3. Logged as Gray, Routed to Stable

Middleware inside Service A might log `lane=gray`, while B calls C over raw K8s ClusterIP and hits stable. Logging **intended lane** never proves **actual target version**. Traces must capture **caller, callee, target instance address, build SHA, tag, routing decision, and fallback reason**.

## 19. Fallback Policy: Availability vs. Isolation

In **MSE end-to-end** docs, missing gray providers typically trigger **fallback to untagged base**. That preserves availability for partially rolled-out chains, yet isn't always business-safe.

### 19.1. Safe Fallback Scenario

Order v2 adds an optional `couponCode` field that stable Inventory ignores cleanly. Routing A-gray → Inventory-base is viable if **API contracts stay backward compatible** and integration tests confirm results.

### 19.2. Dangerous Fallback Scenario

Pricing v2 passes `taxMode=NEW`, which Inventory v1 ignores, computing wrong order totals. Falling back from Pricing-gray to Inventory-v1 can yield **wrong totals with HTTP 200**. Enforce **strict isolation / fail closed** at the app or mesh layer, or postpone releasing Pricing v2 until Inventory is compatible.

### 19.3. Isolation Matrix

| Case | Fallback allowed? | Required proof |
|---|---|---|
| Canary handler adds optional response field | Possible | Consumer compatibility tests |
| Additive DB migration | Possible | Mixed v1/v2 read/write tests |
| Destructive schema change | No | Expand–contract unfinished |
| Revised payment/refund formula | Only post-business audit | Idempotency and ledger reconciliation |
| Shadow-read endpoint | Possible | Zero writes or side effects |
| Canary-only pilot tenant data | Never fall back into prod tenant pools | Strict data isolation guards |
| New MQ event schema | Depends on consumer compatibility | Mixed-version replay tests |

**MSE fallback is merely a routing choice**, not a business risk control. Enforce strict feature/version assertions inside services to fail safely when mixing is invalid.

## 20. Database Schemas and Contracts While v1 and v2 Coexist

Gray releases inherently create a window where **both v1 and v2 run concurrently**, imposing stricter rules than downtime cutovers.

### 20.1. Expand–Migrate–Contract

Evolving order tables:

~~~mermaid
flowchart LR
  EXP["Expand: add nullable column/new table"] --> DUAL["v1 + v2 coexist"]
  DUAL --> MIG["Backfill data + verify"]
  MIG --> FLIP["Cut traffic to v2, verify stable"]
  FLIP --> CONTRACT["Contract: remove legacy only after no v1 consumers"]
~~~

1. **Expand:** add nullable columns with safe defaults or new tables/indexes; v1 keeps running untouched.
2. **Dual read/write:** v2 supports both schemas and versioned APIs; any dual-writes require reconciliation without duplicating entries.
3. **Migrate/backfill:** backfill historical rows in throttled batches while watching locks and replication lag.
4. **Switch:** ramp gray traffic through validated gates while watching business metrics.
5. **Contract:** drop legacy columns/fields only after zero v1 Pods, cron jobs, or consumers remain and backups/PITR are verified.
6. **Rollback:** must allow reverting to v1 **without breaking data already written by v2**.

**Never run `DROP COLUMN` before a gray rollout** expecting container rollbacks to undo schema edits. **Rolling back binaries never rolls back database state.**

### 20.2. API Compatibility Matrix

| Consumer | Order v1 | Order v2 |
|---|---|---|
| Legacy mobile client | Must work | Must work during canary if exposed |
| Spring Gateway v1 | Must work | Must work |
| Inventory v1 | Must work | Must work where fallback permitted |
| Pricing v1 | Must work | Only if contract supports |
| Background worker v1 | Must work | Must handle v2 schemas or buffers |

Services with zero canary Pods still encounter **v2 data formats indirectly** via shared DBs, caches, and MQ—run mixed-version contract tests beyond HTTP.

### 20.3. Shared DB and Concurrent Transactions

When both A-stable and A-gray hit the same RDS:

- Both write to `orders`.
- Column defaults or enum meanings may diverge.
- Both contend on optimistic-locking `version` columns.
- Both race on inventory reservations.
- Retrying payment callbacks can emit duplicate outbox events.

Enforce **unique constraints, idempotency keys, conditional updates, transaction isolation, and lock discipline**. Traffic isolation **never guarantees transaction isolation** across versions.

## 21. Caches, Redis/Tair, and Stateful Sessions

Sharing Redis/Tair across stable and gray introduces serialization and routing risks:

- v2 writes an extended JSON payload that fails v1 deserialization.
- v2 changes cache key namespaces, breaking v1 hit/miss symmetry.
- v2 stores a new enum inside shared session objects unknown to v1.
- Users bouncing across lanes see inconsistent carts or configs.

**Mitigations:** versioned cache keys (`price:v2:{id}`), backward-compatible serializers, bounded TTLs/dual-reads, explicit invalidation, and sticky cohorts. Never flush all of production Redis over a v2 bug and cripple v1. Test session handling across mobile/web clients.

### 21.1. Sticky Cohort vs. Sticky Pod

- **Sticky cohort:** user consistently routes to the same lane across requests.
- **Sticky Pod:** user pins to one exact Pod instance (if LB supports).
- **Sticky transaction:** business mutations execute once via durable DB state.

Favor **stateless services + sticky cohorts + transactional DBs** rather than relying on JVM-local in-memory session state.

## 22. MQ Gray Routing: RocketMQ Default Behavior Can Duplicate Work

HTTP lane propagation **does not automatically place async message consumers in the gray lane**. Per **MSE Configure message canary release (March 10, 2026)**:

- Messaging gray currently targets **RocketMQ** in MSE rather than RabbitMQ/SMQ/Kafka by default.
- Both producers and consumers must be **onboarded with messaging gray enabled** per docs.
- Agents inject environment tags into message properties to filter consumption.
- Version limits apply: Alibaba Cloud RocketMQ 5.x supports server-side filtering; 4.x Platinum offers server-side SQL-92; client-side filtering carries extra cost and risk.
- **MSE Agent excludes transactional messages** in the documented feature.
- Canary consumer groups use suffixed names like `group1_gray` (pre-create in commercial ApsaraMQ).
- Toggling the feature can require node restarts, while certain consumption rules update dynamically per docs.

### 22.1. Critical Watch-Out: Default Can Deliver Canary Messages to Both Groups

2026 docs highlight a crucial default behavior:

- **Baseline messages** → baseline consumers only.
- **Canary messages** → **both baseline and canary consumers**, each group consuming independently.
- To restrict canary messages strictly to gray consumers, **deselect Baseline Consumer** for that tag in configuration.

**Financial/email/inventory risk:** if both groups process `OrderPaid`, both run business logic—potentially **issuing two invoices** or sending duplicate emails. Never enable messaging gray assuming automatic perfect isolation; build idempotent consumers and verify group rules explicitly.

### 22.2. Message Gray Data Flow

~~~mermaid
flowchart LR
  PROD["Gray producer or base handling gray request"] --> MQ["RocketMQ tagged message"]
  MQ --> CAN["Canary group: group1_gray"]
  MQ -. "Baseline consumer enabled?" .-> BASE["Base group: group1"]
  CAN --> IDEM["Idempotent effect ledger"]
  BASE --> IDEM
  IDEM --> DB["RDS business commit once"]
~~~

Dual delivery can be intentional for **read-only/shadow canary consumers**. Whenever consumers mutate state, enforce policy explicitly: disable baseline consumption on gray tags or deduplicate via an effect ledger.

### 22.3. Do Not Delete Canary Consumers Prematurely

For dynamic canary consumers, docs advise comparing **baseline vs. canary group offsets** so gray messages aren't stranded when draining back to baseline. Cutovers can trigger **duplicate deliveries**, demanding idempotent handlers. Also retire unused canary groups cleanly afterward so idle groups do not accumulate backlogs or replay stale messages later.

**Never delete production consumer groups or reset offsets to test.** Require an owner, recovery runbook, DLQ/backlog checks, row counts, and formal approval.

### 22.4. Transactional Outbox Still Matters

If payment v2 writes to RDS and crashes before publishing to MQ, events still vanish regardless of lane routing. Combine **RDS transactional outboxes + dispatchers + idempotent consumers** rather than expecting MSE agents to coordinate distributed commits.

## 23. Reliability: Circuit Breaking, Retries, and Graceful Shutdown

MSE traffic governance adds **traffic protection, circuit breaking, overload protection, and graceful start/shutdown** per 2026 docs. Never judge a gray release by HTTP 200 counts alone.

| Failure | Impact | Control |
|---|---|---|
| Canary Pod not Ready | 5xx bursts or premature fallbacks | Readiness probes, warmup / slow start |
| Gray Pods crash en masse | 5xx spike, DB pool exhaustion | Circuit breaking + automatic/approved halt |
| Cross-version consumer retries | Duplicated effects across stable/gray | Idempotency, per-lane retry policy |
| RPC times out then retries onto stable | One business intent runs twice | Idempotency keys, retry budgets, trace audits |
| Pod killed mid-request | Half-finished orders/payments | Graceful termination, `preStop`, connection drain |
| Divergent gateway configs | Mixed traffic matching stale rules | Controlled rollouts, config convergence checks |
| Stale registry entries | Clients call dead Pods | Health checks, fast discovery TTLs |
| Rising DB lock contention | Degrades stable order throughput too | Resource caps, deadlock gating |

### 23.1. Retries Must Never Alter Business Semantics

Timing out on `POST /payments` to gray and retrying onto stable risks **two payment charges** lacking shared idempotency keys. Write paths must preserve business keys, verify provider state rather than blind-retrying, and favor strict route isolation over "fallback to stable on error."

### 23.2. Circuit Breakers Can Mask Broken Canaries

If a failing canary triggers automatic fallback/shedding onto baseline, aggregate HTTP success appears healthy while the **canary actually failed**. Separate telemetry into:

- Intended gray traffic.
- Actual gray-provider requests handled.
- Fallback-to-base count and reason.
- Canary error and breaker-open rates.
- Confirmed business success and duplicate counts.

Alert if a canary **drops to zero traffic** while its rule remains Enabled—silent starvation does not mean healthy code.

## 24. Security: Routing Tags Are Not Identity or Authorization

### 24.1. Security Layers

| Layer | Requirement |
|---|---|
| **Ingress/Gateway** | TLS, auth, trusted cohort mapping, strip client-forged internal headers |
| **RAM/STS** | Least-privilege permissions over MSE rules, agents, and Nacos |
| **Nacos/MSE** | Namespace isolation, service/instance auth, change auditing |
| **VPC/SG/NetworkPolicy** | Only authorized services/clients reach RPC and RDS |
| **Application** | Enforce tenant authorization in API/DB, independent of gray tags |
| **Secrets/KMS** | Keep production payment secrets isolated from gray sandboxes |
| **CI/CD** | Signed images, SBOM/SCA scans, approvals, immutable digests |
| **Observability** | Include trace IDs/tags while masking PII; team-scoped log access |
| **MQ** | Topic/group least privilege; block cross-tenant consumption |
| **Database** | Native grants, row-level tenant ownership, audits, backups/PITR |

**A client must never unlock unreleased features merely by sending `X-Canary-Cohort=qa`.** Backend endpoints must verify entitlements independently—gray only picks which code path serves authorized calls.

### 24.2. Lane Bleed and Cross-Tenant Data Leaks

If pilot tenant A enters gray and falls back to stable B reading tenant B data due to dropped auth context, that constitutes a **security incident**, not a minor routing glitch. Validate tenant ID, roles, and scopes inside every service; lane context complements but **never replaces authorization**.

### 24.3. QA Headers and Hygiene

Gates may inject `X-Lab-Cohort: qa` exclusively for IAM-authenticated QA testers in LABs. Never log session cookies, JWTs, or PII inside debug headers, and never copy live production auth tokens into canary configs.

## 25. Observability: Capturing Hop-by-Hop Evidence

### 25.1. What MSE and ARMS Provide

**MSE Application Governance (June 18, 2026)** surfaces **QPS and top interfaces** in overviews, **response times, abnormal calls, and concurrency** per API, and OS/node traffic stats. Pair with **ARMS**, **SLS**, and **CloudMonitor** for distributed traces, logs, and alerts as integrations permit.

**Never assume a built-in metric named `lane_fallback_total` exists out-of-the-box in every edition.** Business conversion, fallback reasons, and per-user cohort consistency frequently require **custom instrumentation**.

### 25.2. Recommended Structured Log Fields

~~~json
{
  "timestampUtc": "2026-11-29T03:20:00Z",
  "traceId": "trace-demo-777",
  "requestId": "req-demo-001",
  "service": "pricing-service",
  "instanceVersion": "v2-lab",
  "actualLane": "gray",
  "intendedLane": "gray",
  "routeDecision": "MATCHED_TAG",
  "caller": "inventory-service",
  "tenantScope": "tenant-demo",
  "httpStatus": 200,
  "durationMs": 38,
  "businessOutcome": "QUOTE_CREATED"
}
~~~

This is a **custom log schema**, not MSE's native log format. Exclude raw user IDs, tokens, and secrets, and pseudonymize `tenantScope` if sensitive.

### 25.3. SLOs and Rollout Guardrails

| SLO / Metric | Stable | Gray | Decision rule |
|---|---|---|---|
| Availability success | Baseline | Normalized to traffic share | Halt if error budget burns faster |
| HTTP 5xx/4xx | Per endpoint | Match identical cohort mix | Do not misclassify client 4xx as 5xx |
| p50/p95/p99 latency | Baseline | Compare delta & sample confidence | Halt if p99 breaches limit |
| DB commit errors / deadlocks | Baseline | Break out by caller version | Halt immediately if shared DB harms stable |
| Payment/refund invariants | Zero errors | Zero errors | **Hard No-Go** on any duplicate |
| Conversion / revenue | Baseline | Cohort-normalized | Watch out for selection bias |
| CPU/Memory/GC | Normal | Equivalent load test | Balance limits and HPA |
| MQ retries/DLQ | Normal | Per consumer group | Halt on leaked/duplicated events |
| Route accuracy | Stable→base | Gray→expected tags | No-Go on cross-tenant/wrong-lane leaks |
| Fallback rate | Baseline | Within policy | Spikes signal missing canaries or faults |
| Cost per request | Baseline | Canary | Look beyond just agent fees |

### 25.4. End-to-End Trace

~~~mermaid
sequenceDiagram
  participant GW as Ingress
  participant O as Order gray
  participant I as Inventory base (fallback)
  participant P as Pricing gray
  GW->>O: cohort=gray, trace=777
  O->>I: lane still gray? fallback reason=NO_PROVIDER
  I->>P: context must survive supported hop
  P-->>I: quote v2
  I-->>O: response
  O-->>GW: business result
~~~

From this trace, verify: why did Inventory pick base? Is B-base → C-gray supported in the compatibility matrix? Did writes touch schemas safely shared across v1/v2?

### 25.5. Before/After Evidence Snapshot

~~~text
Release ID / image digest / build SHA:
MSE namespace / gateway / agent versions:
Tag routing rule / lane group:
Expected cohort and actual QPS distribution:
Per-service actual provider version:
Full call chain trace IDs:
p50/p95/p99 response time by route:
HTTP 5xx / exception / circuit-open:
RDS errors/deadlocks/row totals:
MQ producer/consumer groups and DLQ:
Fallback-to-baseline counts and causes:
Business idempotency/revenue invariants:
Cost delta and headroom:
Decision: PROCEED / HOLD / ROLLBACK
Approver, evidence links, timestamp:
~~~

## 26. Release Pipeline and Manual Gates

A canary pipeline separates **deploying artifacts**, **enabling routing**, **ramping traffic**, and **cleaning up**.

~~~mermaid
flowchart TD
  BUILD["Build signed v2 + unit/contract/security tests"] --> STAGE["Staging integration tests"]
  STAGE --> DEPLOY["Deploy gray pods; 0% production"]
  DEPLOY --> SMOKE["Smoke via authenticated QA cohort"]
  SMOKE --> G1{"Routing + business checks pass?"}
  G1 -->|"No"| STOP["Disable gray route, investigate/rollback"]
  G1 -->|"Yes"| R1["1% traffic"]
  R1 --> G2{"SLO, p99, side effects OK?"}
  G2 -->|"No"| STOP
  G2 -->|"Yes"| R2["5% → 10% → 25% → 50%"]
  R2 --> G3{"All required metrics OK?"}
  G3 -->|"No"| STOP
  G3 -->|"Yes"| PROM["Promote stable version to v2"]
  PROM --> CHECK["Monitor + remove old resources safely"]
~~~

### 26.1. Evidence Required at Every Gate

- **Build gate:** SBOM/dependency scans, unit tests, API contract tests.
- **Staging gate:** Nacos, Gateway/Feign, RDS/MQ integration checks.
- **Gray smoke:** live tag routing trace and per-user consistency.
- **Business gate:** payment, invoice, inventory invariants, tenant isolation.
- **Performance gate:** statistically valid sample sizes, p99, resource saturation.
- **Rollback gate:** tested lane/rule disablement, image reversion, non-destructive DB state preservation.
- **Approval:** appropriate service, SRE, DBA, or security sign-offs.

### 26.2. Promotion Does Not Mean Deleting History Immediately

Once v2 serves 100% traffic: keep v1 digests and rollback windows per policy; verify zero v1 Pods, consumers, or cron jobs remain before running the DB contract phase; update Nacos metadata/version tags and keep monitoring. Never purge evaluation traces or DB backups just to save trivial storage fees.

## 27. Layer-by-Layer Rollback

### 27.1. What Happens When You "Turn Off a Gray Lane"?

Disabling/closing a lane redirects new requests back to baseline, yet:

- **In-flight** requests may finish on gray Pods.
- Already-emitted jobs and MQ messages may still process downstream.
- DB writes committed by gray **never undo automatically**.
- Cache entries populated by gray remain live.
- Mobile clients may still cache responses or feature flags.

### 27.2. Rollback Playbook

1. **Freeze promotions** and log release/incident IDs.
2. For critical security/financial bugs: **disable lane rules or drain gray traffic back to baseline** per approved steps.
3. Prove via traces that incoming traffic actually hits untagged stable instances cleanly.
4. Inspect in-flight requests, downstream retries, and MQ consumer groups.
5. Roll back deployment images if needed—never merely delete a Pod label while leaving gray Pods reachable on another path.
6. Confirm backward compatibility of DB writes; if broken, run DBA-guided **forward-fixes** and reconciliation.
7. Reconcile payments, inventory, and invoices rather than replaying all messages blindly.
8. Watch error budgets and p99 return to baseline SLOs.
9. Archive audits, root causes, owners, and patch plans.
10. Clean up canary Pods/groups only after proving zero active dependencies remain.

### 27.3. Rollback Decision Table

| Failure | First action |
|---|---|
| v2 5xx spike, zero corrupt writes | Disable gray route, roll back Pods |
| v2 wrote enum unreadable by v1 | Halt gray, deploy compatibility fix, never blindly roll back DB |
| Duplicate payments | P0 halt writes, reconcile PSP and effect ledgers |
| Cross-tenant misroute | Security incident: fail closed and revoke rule |
| MQ canary backlog growing | Retain durable messages, inspect offsets/runbooks, do not delete group immediately |
| Pod loses MSE tag | Cordon/remove misbehaving Pod, fix agent onboarding |
| Canary gets 0 QPS via fallback | Inspect gray readiness and alerts; never score "0 errors" as PASS |
| Conflicting gateway rules | Designate one control plane and remove duplicate rule |
| Config canary crashes Pods | Revert targeted Nacos config snapshot without pushing globally |

**A Kubernetes Deployment rollback** is not a universal business "Undo." Safe rollback restores clean traffic routing **and** safeguards persisted transactions.

## 28. FinOps and Dual-Version Running Costs

### 28.1. Cost Drivers

| Component | Primary driver | Canary impact |
|---|---|---|
| **MSE Governance agents** | Agent count × active hours × edition rate | Every Pod/JVM generally counts as an agent |
| **MSE Gateway/Ingress** | Gateway instance/throughput and tier | Separate from Java agent billing |
| **MSE Nacos** | Registry/config engine edition and quota | Separate from Governance billing |
| **ACK** | Nodes, Pod CPU/RAM, load balancers, traffic | Gray Pods raise reserved capacity |
| **SAE/EDAS** | App instances/resources and management tiers | Own billing separate from agent rates |
| **RDS/PolarDB** | Connections, read/write IOPS, indexes, backups | Concurrent v1+v2 load |
| **RocketMQ** | Topics, groups, message volume/retention | Canary groups may consume messages redundantly |
| **ARMS/SLS/CloudMonitor** | Spans, log ingestion, retention, alerts | Lane labels increase tag cardinality |
| **CDN/ALB/API Gateway** | Requests, bandwidth, rule tiers | Shadow/mirrored calls increase request counts |
| **CI/CD/ACR** | Builds, image storage, scans, pipelines | Maintaining dual artifacts |
| **Operations** | Monitoring, drills, on-call testing | Investment preventing outages and false positives |

### 28.2. Reference Agent Pricing in March 2026 Docs

**MSE Governance Billing Overview (March 2, 2026)** lists:

| Edition | Reference price |
|---|---|
| **Professional** | **USD 0.008 / agent / hour** |
| **Enterprise** | **USD 0.025 / agent / hour** |

MSE Governance bills pay-as-you-go by **running application agents × duration**, rounded per published hourly rules, where one agent maps to one governed app process/Pod. **This is a documentation snapshot, not an account/Region quote, excluding taxes or discounts.**

Assume Professional Edition with 10 stable instances adds 5 gray instances, running 15 total for 24 hours:

\[
C_{15}=15\times24\times0.008=2.88\ \mathrm{USD/day}
\]

Baseline cost with 10 agents:

\[
C_{10}=10\times24\times0.008=1.92\ \mathrm{USD/day}
\]

Incremental spend from **5 gray agents**:

\[
\Delta C=0.96\ \mathrm{USD/day}
\]

This covers **MSE agents alone**, excluding 5 Pods' CPU/RAM, RDS, MSE Gateway, Nacos, MQ, and observability.

### 28.3. Full TCO

\[
TCO_{\mathrm{gray}}=
C_{\mathrm{MSE}}+
C_{\mathrm{extra\ compute}}+
C_{\mathrm{gateway}}+
C_{\mathrm{database}}+
C_{\mathrm{messaging}}+
C_{\mathrm{observability}}+
C_{\mathrm{operations}}
\]

Canaries rarely save direct infra compute compared to full swaps because dual stacks run concurrently; value lies in **shrinking blast radius and catching defects early**. Evaluate **cost + risk against identical SLO and security gates**, never agent fees in isolation.

### 28.4. MSE Governance Charges Persist After Rule Deletion

Per SAE docs, **deleting a canary rule does not stop MSE Governance billing** while agents remain enabled. Do not disable governance impulsively just to cut spend—doing so can **restart apps and strip graceful shutdown and traffic protections**. Track costs via billing consoles, `owner`/`environment`/`cost-center` labels, budgets, rightsizing, and post-release cleanup schedules.

## 29. Lab 1 — Designing a Gray Policy for Order→Inventory→Pricing

**Goal:** Tabletop exercise only; do not create or modify live MSE rules.

### 29.1. Scenario

- Order v1 and Pricing v1 run on ACK; Inventory v1 uses Nacos.
- Order v2 and Pricing v2 have canary Pods; Inventory has no v2 yet.
- Verified QA tester uses `userId=qa-001`.
- Production pilot caps at **5% of requests**, leaving non-cohort user orders unaffected.
- Pricing v2 introduces optional `couponCode`, which stable Inventory ignores.
- Versions share RDS and RocketMQ.
- Release succeeds only with accurate lane routing, zero duplicate invoices, and p99 within limits.

### 29.2. Lane Design

~~~mermaid
flowchart LR
  U1["QA user"] --> GW["MSE Gateway: trusted cohort=gray"]
  U2["Normal user"] --> GW
  GW --> O2["Order gray v2"]
  GW --> O1["Order base v1"]
  O2 --> I1["Inventory base (no gray)"]
  I1 --> P2["Pricing gray v2"]
  O1 --> I0["Inventory base v1"]
  I0 --> P1["Pricing base v1"]
~~~

Student deliverables:

1. List apps belonging to the **lane group**.
2. Choose content-based mode for QA to maintain stickiness.
3. Explain why Inventory **falls back to base** and how to prove `couponCode` compatibility.
4. Specify trusted gateway headers/cookies and anti-spoofing steps.
5. State the invariant: **every PAID order holds at most one invoice and one inventory reservation**.
6. Describe deterministic `userId` hashing for the 5% production cohort.
7. Specify Pod tags and MSE agent checks.
8. Design a test catching **Pricing v2 writing data unreadable by Inventory v1**.
9. Define rollback triggers if Pricing-gray p99 doubles.
10. Name at least six mandatory metrics to collect.

### 29.3. Answer Hints

- Use a **content-based lane** keyed on verified `userId`, never raw `X-Gray`.
- Tag Order and Pricing gray Pods with `alicloud.service.tag=gray`; leave Inventory untagged.
- MSE end-to-end agents propagate context across supported hops.
- Inventory v1 fallback is **permitted only** with verified contract tests.
- Default traffic hits base; QA enters gray explicitly, and the 5% cohort uses stable hashing where load headroom permits.
- Never score "Pricing v2 HTTP 200" as success if order totals compute inaccurately.

## 30. Lab 2 — Inspecting YAML and Nacos Metadata Architecture

**Goal:** Separate Kubernetes labels, Nacos metadata, and MSE routing without applying manifests.

### 30.1. Two Configurations

**A — Nacos metadata:**

~~~yaml
spring:
  cloud:
    nacos:
      discovery:
        metadata:
          release: gray
~~~

**B — ACK Pod template:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service-gray
spec:
  template:
    metadata:
      labels:
        msePilotAutoEnable: "on"
        msePilotCreateAppName: order-service
        alicloud.service.tag: gray
~~~

Manifest B is an **illustrative YAML fragment** missing full Kubernetes Deployment fields. Questions:

1. Does A enable MSE end-to-end routing automatically? **No.**
2. Is B sufficient alone to guarantee traffic routes to gray? **No**—agents, registry, lane rules, and gateways must align.
3. Should baseline Pods set `alicloud.service.tag=stable` or remain untagged? **Untagged**, per MSE full-link definitions.
4. Does calling a raw Kubernetes ClusterIP Service obey MSE routing? **Not by default.**
5. Does Feign returning 200 from `pricing-service` prove v2 handled the request? **No**; inspect actual provider version traces.
6. Can Helm/CI/CD inject labels into charts? Yes, with template, version, ownership, and change controls.

### 30.2. Read-Only Commands in an Authorized LAB Cluster

~~~bash
# Run only with a read-only kube-context on an approved LAB namespace.
kubectl config current-context
kubectl get deployments -n commerce-lab
kubectl get pods -n commerce-lab -l app=pricing-service --show-labels
kubectl get pods -n commerce-lab -l app=pricing-service -L alicloud.service.tag

# Inspect metadata only; never apply, edit, delete, or rollout restart.
~~~

Without a LAB cluster/kubeconfig, inspect the YAML above and submit as a **tabletop** exercise. Never request production permissions for labs.

### 30.3. Acceptance Criteria

- State exact prerequisites for MSE agent activation and supported frameworks.
- Separate **metadata `release=gray`** from **service tag `gray`**.
- Never claim K8s labels handle HTTP header propagation alone.
- Require baseline capacity, fallback safety, and IAM audits before proposing rollout.
- Capture both an expected `A-gray→B-base→C-gray` trace and a negative trace.

## 31. Lab 3 — Content/Ratio Routing Truth Table

### 31.1. Sample Policy

Gateway pseudopolicy (conceptual logic, not MSE DSL):

~~~yaml
# Pseudopolicy: for architecture review only; never import to Console.
cohort:
  type: content
  allow:
    - authenticatedUserRole: QA
      tenant: tenant-test
      pathPrefix: /checkout
  stableHash:
    field: verifiedUserId
    rolloutPercent: 5
route:
  grayLane: gray
  baseLane: untagged
onGrayProviderMissing:
  strategy: fallback-if-contract-compatible
security:
  stripUntrustedInternalHeaders: true
~~~

### 31.2. Test Matrix

| Request | QA role? | Tenant | Path | Hash cohort | Expected outcome |
|---|---|---|---|---|---|
| T1 | Yes | tenant-test | /checkout/100 | any | gray |
| T2 | No | tenant-test | /checkout/100 | base | stable |
| T3 | No | tenant-test | /checkout/100 | gray 5% | gray if hash branch active |
| T4 | Yes | tenant-prod | /checkout/100 | base | stable |
| T5 | Yes | tenant-test | /public | base | stable |
| T6 | No | tenant-prod | /checkout/100 | base | stable |
| T7 | No | tenant-test | /checkout/100 + forged gray header | base | stable |
| T8 | Yes | tenant-test | /checkout/100 | gray, yet Pricing-gray down | fallback or fail closed per gate |

**Note:** QA allow rules and the 5% hash branch may combine via **OR** at the top level while keeping **`QA role AND tenant AND path`** strictly intact inside the allow clause. Changing evaluation order alters T3/T8—write exact predicates rather than guessing tag names.

### 31.3. Route Trace Record

Fill out per trace:

~~~text
requestId:
authenticated principal:
cohort assignment:
ingress rule matched:
Order actual version:
Inventory actual version:
Pricing actual version:
any fallback? reason:
DB effect / message effect:
HTTP outcome:
time p99 measurement:
Go/No-Go:
~~~

## 32. Lab 4 — MQ Canary and Duplicate Side Effects

**Goal:** Understand how async MQ canaries differ from full-link HTTP.

A gray producer emits `OrderPaid{id=order-007}` with MSE RocketMQ messaging gray enabled on producer + consumers tagged `gray`, while default config keeps **baseline consumer enabled** for canary messages.

### 32.1. Scenario

- Stable group `invoice-workers` receives the event.
- Gray group `invoice-workers_gray` receives the event.
- Both groups write invoices to the same RDS.
- Both share business key `invoice:order-007:payment-v1`.

**Question:** Can both consumer groups receive the message? **Yes, under documented default behavior.** What prevents issuing two invoices? **A unique business effect ledger and DB transaction**, alongside disabling baseline consumption of gray tags when strict isolation is required.

### 32.2. Before/After Comparison

| Option | Baseline gets gray message? | Risk |
|---|---|---|
| Default (Baseline Consumer stays checked) | Yes | Double side effects without idempotency |
| Uncheck Baseline Consumer for `gray` tag | No per policy | Backlog if canary consumers go offline |
| Shut down all gray consumers without re-enabling baseline | Backlog / dropped coverage | Needs offset/runbook handling |
| Re-enable baseline then remove gray group per docs | Controlled handover | Potential duplicates—requires ledger |

Never touch **production RocketMQ consumer groups** to test this table; simulate consumer counts or isolate inside a sandbox MQ instance.

### 32.3. Release / Retraction Checklist

- Verify agent, client, and broker compatibility.
- Pre-create `group1_gray` on commercial ApsaraMQ.
- Prefer SQL-92 server-side filtering where supported over unbounded client filtering.
- Enable and restart both producers and consumers as required.
- Review and approve the canary/baseline consumption matrix.
- Compare offsets before retiring dynamic canary groups.
- Verify durable dedupe ledgers and downstream provider idempotency.
- Monitor DLQ/backlog age and consumer lag alerts.
- Never treat MSE messaging gray as a distributed transaction coordinator.

## 33. Lab 5 — Canary Game Day and Rollback Tabletop

`pricing-v2` runs at 10% traffic. After 8 minutes:

- Gray QPS 800/s, stable 7,200/s.
- Gray p99 1.2 s, stable p99 0.35 s.
- Gray HTTP 5xx 1.2%, stable 0.1%.
- Fallback-to-base jumped from 0% to 20% of gray requests.
- DB deadlocks jumped 4× under dual versions.
- QA reports miscalculated order totals on certain checkouts.

### 33.1. Decision

**Immediate No-Go / Rollback.** Do not advance 10→25% merely because QPS holds steady: corrupt business totals are a hard stop-ship defect, and HTTP errors, latency, and DB deadlocks breach safe release limits.

### 33.2. Group Runbook Deliverables

1. Record release ID/digest, MSE lane rules, owners, and UTC timestamp.
2. Freeze traffic ramps and disable the gray route per incident procedures.
3. Verify via traces that live traffic returns strictly to untagged stable Pods.
4. Inspect in-flight writes, Feign retries, and async MQ consumer groups.
5. Freeze high-risk side effects if needed and reconcile mispriced orders.
6. Audit DB state/schemas so rolling back binaries never breaks v2-written rows.
7. Investigate the fallback spike (missing gray Pods, agent issues, registry drift, or circuit breakers).
8. Collect p99/error/DB metrics and pinpoint root cause.
9. Prepare fixes, contract tests, and peer reviews—**never blindly replay all orders**.
10. Close incident post-recovery with a formal postmortem.

### 33.3. Required Evidence

Submit **traces A/B/C**, mock screenshots/tables, rollback timeline, business invariants, TCO estimates, and Go/No-Go gates without needing a production cluster.

## 34. Troubleshooting: Requests Reaching the Wrong Version

| Symptom | Possible cause | First check |
|---|---|---|
| App missing in MSE Console | Agent not onboarded or wrong namespace | `ack-onepilot`, app name, Region |
| Pod has tag yet skips gray routing | Label on wrong YAML level or disabled rule | Pod template labels, MSE instance details |
| Nacos metadata `release=gray` routes randomly | No MSE or custom tag-aware policy active | LoadBalancer and actual provider logs |
| Gray gets 0 QPS with rule Enabled | Unmatched conditions, 0% split, missing providers | Rule predicates, traces, cohort samples |
| Normal users hit gray | Unmatched Traffic Distribution > 0% gray | Traffic Distribution settings & priorities |
| QA sends gray header yet hits base | Header stripped or failed auth check | Gateway trusted context injection |
| User flips between v1 and v2 | Unsticky random percentage rule | Switch to deterministic cohort hash/cookie |
| A-gray calls B-stable | B lacks gray instances → fallback policy | Provider inventory and lane group |
| A-gray→B-base→C-base even with C-gray present | B fails to propagate context | Check B's framework/agent/HTTP client path |
| Direct K8s Service hits both v1 and v2 | ClusterIP selector spans all Pods | Call path and service endpoints |
| Spring Cloud Gateway rule ignored | Self-managed gateway not onboarded to MSE | Ingress type and agent status |
| MSE Gateway config overrides full-link | Stacked gateway tag rule conflicts with lane | Gateway vs. governance policies |
| MSE Ingress missing | Controller/permissions missing | ACK add-on and Region |
| Nacos fails service discovery | Namespace/group/network/RAM mismatch | Registration state and registry health |
| Feign hits wrong version on retry | LB picks another instance mid-retry | Retry policy and idempotency |
| WebClient drops gray context | Unsupported Reactor/HTTP client path | MSE agent matrix and propagation |
| Go/PHP hop loses tag | Missing ASM proxy or header forwarding | Mesh sidecar policies |
| Config differs from v1 on same binary | Using Nacos gray config instead of lane | Config canary vs. traffic lane |
| SAE canary batch stalls | Single-instance app or rule inactive | SAE batch limits and MSE edition |
| SAE billing continues after rule deletion | Governance agent still enabled | Billing metrics and active agent count |
| EDAS rollout pauses after first batch | Awaiting manual approval | EDAS release workflow |
| EDAS ingress ignores canary rule | Direct SLB straight to app | EDAS documented ingress limits |
| Gray RocketMQ creates duplicate invoices | Baseline consumer also reads gray tag | MSE message gray policy + dedupe ledger |
| Canary consumer group backs up | Offline consumers without drain policy | Offsets and consumption matrix |
| SQL-92 filtering fails | Unsupported client/broker version | RocketMQ compatibility matrix |
| Duplicate payment after rollback | Cross-version retry missing effect key | Ledger and PSP reconciliation |
| New v2 DB enum crashes v1 | Non-backward-compatible schema | Expand–contract rollout plan |
| Stable p99 degrades at 5% gray | Contention on shared DB/Redis/CPU | RDS and cache metrics |
| Cache deserialization failures | v2 wrote format unreadable by v1 | Versioned cache keys and serializers |
| Routing passes yet PII leaks | Tag treated as auth/tenant boundary | Tenant and role authorization checks |
| Canary p99 fast with missing business writes | Measuring HTTP 200 instead of outcomes | Verify business tables and audits |
| High fallback yet low 5xx | Circuit breaker silently draining to base | Compare intended vs. actual routing metrics |
| CPU climbs post-MSE onboarding | Agent/telemetry/network overhead | Benchmark identical load and agent build |
| Spend stays elevated post-cleanup | Orphaned agents, gateways, or gray Pods | Inventory audit and chargeback |
| Rollback cannot revert to v1 | Destructive schema/data migration | PITR backups and forward-fixes |

### 34.1. Structured Investigation Flow

~~~mermaid
flowchart TD
  S["Client request reached wrong version"] --> A{"Authenticated cohort correct?"}
  A -->|"No"| AUTH["Fix trusted header/cookie/hash"]
  A -->|"Yes"| B{"Gateway entry rule matches?"}
  B -->|"No"| GW["Check ingress/rule precedence"]
  B -->|"Yes"| C{"Gray instance registered & healthy?"}
  C -->|"No"| REG["Check Nacos/MSE tag/pod readiness"]
  C -->|"Yes"| D{"Supported client and agent propagation?"}
  D -->|"No"| INSTR["Fix client/agent/ASM path"]
  D -->|"Yes"| E{"Fallback/Retry policy selected base?"}
  E -->|"Yes"| FALL["Review compatibility/strict isolation"]
  E -->|"No"| F["Capture trace with actual node version"]
  AUTH --> TEST["Run positive + negative routing tests"]
  GW --> TEST
  REG --> TEST
  INSTR --> TEST
  FALL --> TEST
  F --> TEST
~~~

**Never "debug" by ramping traffic to 100% "to see if errors clear."** Doing so exposes every user to an unproven release before diagnosing root causes.

## 35. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Deploying v2 to 5% of Pods routes 5% of users to v2." | Explicit routing is required; Pod ratios don't form user cohorts. |
| "Nacos metadata `release=gray` activates MSE lanes." | Nacos metadata differs from MSE service tags. |
| "Deployment labels apply automatically to Pods." | Labels must sit inside the Pod template. |
| "Attaching service tags alone builds a full-link lane." | Needs MSE onboarding, lane/ingress setup, and supported calls. |
| "Feign automatically honors gray headers from Spring Gateway." | Propagation requires agent/framework support or custom code. |
| "MSE full-link lanes never fall back to stable." | Docs document untagged baseline fallback when gray is absent. |
| "Baseline fallback is always safe." | Incompatible contracts break silently. |
| "Gray lanes isolate databases." | Shared RDS still sees all concurrent writes and locks. |
| "5% canary requests equals 5% of users." | Session stickiness and heavy-user skew change ratios. |
| "Content-based headers serve as authentication." | Spoofable headers require gateway stripping and verified auth. |
| "Nacos namespaces isolate tenant data." | Enforce IAM, app auth, and native DB tenant scoping. |
| "Agents instrument every Java HTTP client automatically." | Check the compatibility matrix; some sit in preview. |
| "Newer Spring Boot releases automatically work with existing agents." | Never extrapolate beyond published matrices and POCs. |
| "Stacking MSE Gateway tag routing and full-link rules works fine." | Docs explicitly warn of conflicts. |
| "Nacos gray config deploys canary binaries." | It only targets config updates to select clients. |
| "SAE canary is equivalent to MSE end-to-end lanes." | App batching and multi-hop lanes operate at separate layers. |
| "EDAS auto-promotes healthy canaries." | Docs require manual promotion approval. |
| "1% gray traffic cannot harm stable." | Shared DB, cache, and MQ affect 100% of users. |
| "Rolling back container images restores DB state." | Schema and data mutations never auto-revert. |
| "Circuit breakers rerouting gray to base prove gray is healthy." | They can mask regressions and hide wrong outputs. |
| "Only gray RocketMQ consumers read MSE gray messages." | Defaults can deliver to baseline too unless disabled. |
| "Having a message ID prevents duplicate side effects." | Idempotency needs durable effect ledgers and provider tokens. |
| "Deleting a canary consumer group mid-test is harmless." | Offset/backlog recovery must be managed carefully. |
| "Kubernetes Service DNS always obeys MSE tags." | Direct ClusterIP calls can bypass instrumentation. |
| "Zero 5xx for one minute in gray clears promotion." | Needs adequate sample size, business KPIs, and p99 checks. |
| "Deleting canary rules stops MSE agent billing." | Billing tracks running governed agents. |
| "Full-link lanes cover every language out of the box." | Polyglot flows require MSE + ASM support and verification. |
| "Clients can pick their own routing header safely." | Never trust client headers for auth; trusted gateways assign cohorts. |
| "Adding worker Pods fixes bad canary p99." | Check DB locks, retries, and downstream quotas first. |
| "Rollbacks don't need to inspect MQ." | Old async events may still sit in queues or DLQs. |

## 36. Self-Assessment Questions

1. How does gray release differ from rolling updates, blue–green, and A/B testing?
2. Why doesn't 5% of Pods equal 5% of users?
3. How do Nacos metadata, Nacos gray config, and MSE service tags differ?
4. With default Spring Cloud LoadBalancer, does instance metadata route versions automatically?
5. How does a full-link canary lane differ from single-service tag routing?
6. What compose an MSE lane group and base environment?
7. Why should MSE base instances remain untagged?
8. Under MSE docs, what happens when a service lacks a gray instance?
9. When is baseline fallback an unacceptable business risk?
10. Why can ratio-based rules split one user across multiple lanes?
11. How do you build a sticky cohort using verified `userId` hashing?
12. Why is `X-Gray=true` not authorization?
13. Why avoid stacking gateway tag rules atop MSE full-link lane rules?
14. Where must `alicloud.service.tag` live inside an ACK Deployment?
15. Must MSE agents match Spring Boot, Spring Cloud, and Gateway versions?
16. Why doesn't JDK 21 agent support guarantee every Spring Boot version works?
17. When choose MSE Ingress over a self-managed Java Gateway?
18. What is the max SAE canary batch percentage per 2026 docs?
19. Does EDAS promote post-canary batches automatically?
20. What EDAS ingress/SLB limitations must you respect?
21. When is ASM needed alongside MSE for Go/PHP services in a full-link lane?
22. Why do Feign and WebClient lose route context differently?
23. Can a single request traverse `A-gray → B-base → C-gray`?
24. How can a shared RDS undermine version isolation?
25. Why must DB migrations follow expand–migrate–contract?
26. How should cache keys and serializers be versioned?
27. How does a sticky cohort differ from a sticky Pod?
28. Do baseline consumers read MSE RocketMQ canary messages by default?
29. How do you restrict gray RocketMQ messages strictly to gray consumers?
30. Why pre-create `group1_gray` in certain RocketMQ deployments?
31. Does the MSE agent support transactional message gray routing per docs?
32. What offset/backlog hazards arise when retiring a gray consumer?
33. Why are unique payment/invoice effect keys essential even with accurate routing?
34. Which telemetry fields verify the actual provider version on every hop?
35. Why isn't HTTP 200 proof of business correctness?
36. How should you compare stable vs. gray p95/p99, error rates, fallbacks, and DB locks?
37. How long should a 1% canary observe before gating?
38. What minimum gates apply when stepping 5% → 25%?
39. When turning off a gray lane, which effects fail to undo automatically?
40. What billing unit drives MSE Governance charges?
41. With 15 Professional agents running 24 hours at sample rates, what is the agent-only daily cost?
42. Why doesn't deleting an SAE canary rule stop agent charges?
43. Which security and financial invariant breaches force an immediate No-Go?
44. If Pods carry proper labels yet traffic routes wrongly, which layers do you inspect?
45. How do you test `A→B→C` when B has no canary version?
46. Why can a custom RPC bypassing Nacos/LoadBalancer leak traffic?
47. Is a canary showing "zero QPS and zero errors" successful?
48. When prefer strict isolation / fail-closed over baseline fallback?
49. If a gray rollout spikes deadlocks on shared RDS, in what order do you roll back?
50. List the full evidence package required before promoting v2 to stable.

## 37. Official Alibaba Cloud References

Sources below were checked against documentation current through **2026-11-29**. Capabilities vary by **Region, MSE edition, agent/controller version, framework matrix, and SAE/EDAS deployment type**—verify before enabling in production. These references support study and design reviews, not unapproved production edits.

1. [MSE — Configure tag-based routing](https://www.alibabacloud.com/help/en/mse/user-guide/configure-tag-based-routing): tags, traffic distributions, HTTP path/header/cookie/param/body rules, 2026-08-27.
2. [MSE — End-to-end canary with MSE Cloud-native Gateway](https://www.alibabacloud.com/help/en/mse/user-guide/implement-an-end-to-end-canary-release-by-using-mse-cloud-native-gateways): lanes, tag labels, by-content/by-ratio, fallback, gateway 2.0.6+, 2026-07-17.
3. [MSE — End-to-end canary with self-managed Spring Cloud Gateway/Zuul](https://www.alibabacloud.com/help/en/mse/user-guide/implement-an-end-to-end-canary-release-by-using-self-managed-spring-cloud-or-zuul-gateways): Java ingress, propagation, agent limits, 2026-06-20.
4. [MSE — End-to-end canary via MSE Ingress](https://www.alibabacloud.com/help/en/mse/user-guide/configure-an-end-to-end-canary-release-based-on-mse-ingress-gateways): ACK ingress + Professional, controller/labels, 2026-07-17.
5. [MSE — Supported Java frameworks and JDK versions](https://www.alibabacloud.com/help/en/mse/product-overview/frameworks-supported-by-microservices-governance): Boot/Cloud/Feign/Gateway/HTTP clients/JDK/agent matrix, 2026-03-11.
6. [MSE — Traffic governance](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/): traffic protection, graceful start/shutdown, tag routing, and message gray, 2026-06-18.
7. [MSE — Traffic protection](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/): rate limiting, circuit breaking, and system load guardrails, 2026-06-16.
8. [MSE — Application governance](https://www.alibabacloud.com/help/en/mse/user-guide/application-governance/): QPS, interfaces, nodes, and metrics, 2026-06-18.
9. [MSE — Nacos configuration canary](https://www.alibabacloud.com/help/en/mse/user-guide/configure-canary-release): gray config vs. traffic routing, 2026-06-20.
10. [MSE — Configure message canary release](https://www.alibabacloud.com/help/en/mse/user-guide/configure-a-canary-release-for-messaging-for-traffic-protection): RocketMQ producer/consumer, baseline defaults/gray groups, 2026-03-10.
11. [MSE — End-to-end canary with RocketMQ](https://www.alibabacloud.com/help/en/mse/use-cases/implement-an-end-to-end-canary-release-based-on-message-queue-for-apache-rocketmq): async gray, SQL-92, restarts, consumer group settings, 2026-08-21.
12. [MSE — Polyglot full-link canary with ASM](https://www.alibabacloud.com/help/en/mse/implementation-of-multi-language-full-link-gray-scale-based-on-mse-and): Java/Go/PHP, ASM proxies, and MSE Enterprise, 2026-08-27.
13. [MSE — CI/CD end-to-end canary with Jenkins](https://www.alibabacloud.com/help/en/mse/use-cases/implement-an-end-to-end-canary-release-by-using-ci-or-cd-pipelines-in-jenkins): lane automation and release gates.
14. [MSE — Gateway service versions](https://www.alibabacloud.com/help/en/mse/user-guide/manage-service-versions-1): gateway-tag version registration/management vs. full-link lanes.
15. [MSE — Governance billing](https://www.alibabacloud.com/help/en/mse/product-overview/billing-overview): per-agent/hour Professional/Enterprise rates, 2026-03-02.
16. [MSE — Feature release history](https://www.alibabacloud.com/help/en/mse/product-overview/historical-feature-release-record): agent/pilot and governance enhancements, 2026.
17. [SAE — Canary release for an application](https://www.alibabacloud.com/help/en/sae/perform-a-canary-release-for-an-application): max 50% canary batch and lifecycle, 2026-07-17.
18. [SAE — Manage canary release rules](https://www.alibabacloud.com/help/en/sae/manage-canary-release-rules): Microservice Traffic vs. ALB ingress, edition/billing, 2026-07-17.
19. [SAE — Full-link gray with MSE Gateway](https://www.alibabacloud.com/help/en/sae/full-link-gray-scale-based-on-mse-cloud-native-gateway): SAE Nacos/governance apps and lane groups, 2026-06-20.
20. [SAE — Full-link gray with Java service gateway](https://www.alibabacloud.com/help/en/sae/implementation-of-full-link-gray-based-on-java-service-gateway): tagged g1/g2 and fallback, 2026-06-20.
21. [SAE — Full-link gray via cloud-native API Gateway](https://www.alibabacloud.com/help/en/sae/implement-an-end-to-end-canary-release-based-on-cloud-native-api-gateway): gateway integration and caveats, 2026-06-20.
22. [EDAS — Spring Cloud canary in Kubernetes](https://www.alibabacloud.com/help/en/edas/user-guide/use-the-edas-console-to-implement-canary-releases-of-applications-in-kubernetes-clusters): content/ratio/lane, manual promote, and ingress limits, 2026-03-10.
23. [EDAS — Nacos service registration and discovery](https://www.alibabacloud.com/help/en/edas/developer-reference/implement-service-registration-and-discovery): Spring Cloud Alibaba metadata/namespace/group/cluster properties.
24. [EDAS — Manage Kubernetes clusters](https://www.alibabacloud.com/help/en/edas/user-guide/use-the-edas-console-to-manage-kubernetes-clusters): EDAS canary, rollback, and observability architecture.

**Conclusion:** **gray release is far more than running v1 and v2 side by side**. Reliable microservice version routing on Alibaba Cloud demands assigning **cohorts at ingress** with trusted identities, tagging **MSE services** and configuring **full-link lanes** with compatible framework agents across multi-hop A→B→C chains, enforcing **fallback vs. strict-isolation** policies, shielding **RDS/caches/RocketMQ** from breaking schemas and duplicate side effects, and monitoring **actual provider versions, p99 latencies, business invariants, and cost**. Promote only with **release gates, negative tests, rollback/forward-fix plans, audits, and Go/No-Go evidence**—a working route rule never guarantees the entire business flow is safe.
