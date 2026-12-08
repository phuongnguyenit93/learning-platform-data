# Nacos Config, Namespace, Group, and Configuration Change Management on Alibaba Cloud

## 1. Context, Objectives, and Topic Scope

In the **Microservices with Spring Cloud Alibaba** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, Spring Boot applications may run on **ECS, ACK, or SAE**, using **RDS/PolarDB**, OSS, ApsaraMQ, and internal APIs. When a system comprises dozens of services, dev, staging, and production environments often need different parameters:

- URL/timeouts for `order-service` calling `payment-service`.
- Cart item count limits.
- Feature flags, rate-limiting levels, and retry budgets.
- RocketMQ consumer batching.
- Infrastructure endpoints, namespaces, and credentials.
- Cache TTL rules, logging sampling, and worker concurrency.

If every change edits **`application.yml` packaged inside the JAR**, rebuilds, and redeploys all Pods, risks of **configuration drift**, downtime, and missing change accountability rise sharply. Putting all parameters into a shared store without access control means one bad edit can break the entire service cluster.

**Nacos Config** helps applications **load, watch, and receive centralized configuration updates**. Meanwhile **namespace, group, and Data ID** form the model for organizing and identifying configs; **MSE Nacos** is Alibaba Cloud's managed service supporting publishing, version diffing, canary releases, rollbacks, access control, and monitoring per supported version/tier.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **Nacos Config** from **Nacos Naming/Discovery**, and self-hosted Nacos from **MSE managed Nacos**.
2. Identify a configuration precisely using the tuple **Namespace ID + Group + Data ID**.
3. Design namespace/group/dataId naming to avoid collisions and config leakage across dev–test–prod.
4. Understand relationships among **Spring Boot `application.yml`, Spring ConfigData, Nacos remote config, profiles, env vars, and CLI args**.
5. Integrate **Spring Cloud Alibaba 2025.x** with Nacos using **`spring.config.import`**, including required/optional, custom groups, and `refreshEnabled`.
6. Distinguish **dynamically refreshable configs** from **configs requiring restarts/rollouts**.
7. Organize changes along **PR/review → testing → canary → listener reconciliation → full release → monitoring → rollback**.
8. Distinguish **Nacos Group** (logical grouping) from **namespace** (logical partition), **Kubernetes Namespace**, and **Alibaba Cloud account/VPC**.
9. Design **least-privilege RAM, `ConfigAuthEnabled`, KMS/Secrets Manager, and VPC/TLS** to protect configurations and secrets.
10. Write runbooks for Data ID/Group/Namespace errors, startup failures, config drift, and cluster-wide bad changes.
11. Practice on a Nacos/MSE sandbox without affecting production.
12. Evaluate cost, monitoring, and risks when choosing MSE over self-hosted Nacos.

**Scope:** Content cross-referenced against documentation as of **2026-11-29**. Code examples use **Spring Cloud Alibaba 2025.0.x + Spring Boot 3.5.x** for a consistent release train. If choosing the **2025.1.x** branch, use Spring Boot 4.x and Spring Cloud 2025.1.x per the compatibility matrix, and check SDKs/agents, engine versions, and regions before running. Names, IPs, data, and secrets in examples are **synthetic**.

## 2. What Is Nacos Config? What Is It Not?

Nacos has two frequently confused capability groups:

| Nacos Config | Nacos Naming / Discovery |
| --- | --- |
| Manages named **configuration content** | Manages **service instances**, health, metadata |
| Key: **namespaceId, group, dataId** | Logical key: namespace, group, service name |
| Client calls getConfig and subscribes/listens | Client registers/discovers/subscribes to services |
| Example: `timeout-ms = 2500` | Example: `payment-service` has 3 IPs/ports |
| Change: publish/update config | Change: Pod starts, loses health, scales |
| Requires **Query/Update Config** permissions | Requires **Register/Discover service** permissions |

**Nacos is not:** a transactional database, a full-lifecycle secret vault, a mandatory service mesh, a message broker, an API gateway, or a provisioning tool for all cloud resources. A remote config can hold an RDS endpoint, yet never creates an RDS instance or database user.

### 2.1. What Role Does Spring Cloud Alibaba Play?

- Spring Boot loads configurations via **Environment/PropertySources/ConfigData**.
- The Spring Cloud Alibaba Nacos Config starter connects the **Nacos client** and feeds Nacos data into Spring's configuration system.
- MSE Nacos is the **managed server/control plane** if the application uses Alibaba Cloud's managed registry/configuration.
- Alibaba Cloud RAM, KMS, VPC, ActionTrail, and SLS provide **permissions, secrets, networking, and auditing** beyond Nacos's core functions.

**Adding the Maven starter does not automatically start a Nacos Server or create namespaces, Data IDs, or RAM permissions.** Learners must provision/prepare servers and config resources separately.

### 2.2. Why Is Config Also Part of a Production Release?

Changing one configuration line can:
- Raise retries from 1 to 10, causing a **retry storm**.
- Cut timeout from 2 seconds to 10 ms, causing mass API 503s.
- Enable a promo feature for the wrong customer cohort.
- Expose access to an unprotected endpoint.
- Alter cache TTL, multiplying read load against RDS.
- Change broker consumer concurrency, creating sudden load spikes.

Therefore, a **configuration change** should be governed like a **code release**: with owners, reviews, scope, canary, SLOs, and rollbacks.

## 3. Nacos Data Model: Namespace + Group + Data ID

In the Nacos model, a config resource is identified by **three components**:

\[
ConfigKey = (\text{Namespace ID},\ \text{Group},\ \text{Data ID})
\]

All three components must be evaluated **together**, not Data ID alone.

### 3.1. Namespace

**Namespace** is a logical partition isolating config sets and service metadata. Common layout:
- dev.
- test/qa.
- staging.
- prod.
- May also partition by tenant/business domain when justified by governance.

Nacos defaults to the **public** namespace if none is specified. **Custom namespaces use the actual Namespace ID**, not an arbitrary display name. On MSE, copy the namespace ID from Console/API rather than guessing from the display label.

### 3.2. Group

**Group** is the second-level grouping inside a namespace, e.g.:
- ORDER_PLATFORM
- PAYMENT_PLATFORM
- SHARED_BASE
- SEARCH_PLATFORM

When unspecified, Nacos defaults to **DEFAULT_GROUP**. Groups organize configs by **product, module, team, or functional domain**, without creating network isolation on their own.

### 3.3. Data ID

**Data ID** is the identifier of a specific configuration item, e.g.:
- order-service.yaml
- payment-service.yaml
- shared-observability.yaml
- checkout-rate-limits.yaml

It can store YAML, Properties, JSON, XML, or plain text per supported formats. **The `.yaml` suffix is merely a naming convention and/or format hint for clients; set the exact Content Format in Nacos and verify the parser.**

### 3.4. Example of a Concrete Key Tuple

| Namespace | Group | Data ID | Meaning |
| --- | --- | --- | --- |
| dev-id | ORDER_PLATFORM | order-service.yaml | Order dev |
| staging-id | ORDER_PLATFORM | order-service.yaml | Order staging |
| prod-id | ORDER_PLATFORM | order-service.yaml | Order production |
| prod-id | PAYMENT_PLATFORM | payment-service.yaml | Payment production |
| prod-id | SHARED_BASE | observability.yaml | Reviewed shared configuration |
| prod-id | ORDER_PLATFORM | checkout-policy.yaml | Dedicated checkout policy |

`dev-id`, `staging-id`, and `prod-id` are illustrative placeholder names; the actual ID issued by Nacos/MSE must be used.

### 3.5. Critical Distinctions

Two config items with the **same Data ID in different Namespaces** are **two distinct logical resources**.

Two config items with the **same Namespace + Data ID in different Groups** are also **two distinct resources**.

If an app subscribes to **(prod-id, ORDER_PLATFORM, order-service.yaml)**, an entry at **(prod-id, DEFAULT_GROUP, order-service.yaml)** will not substitute for it.

## 4. How Namespace Differs from Group, Profile, and Kubernetes Namespace

| Concept | Level | Example | Effect | What It Is Not |
| --- | --- | --- | --- | --- |
| **Nacos Namespace** | Config/discovery server | prod-id | Logical isolation, selecting config domain | VPC firewall/K8s namespace |
| **Nacos Group** | Inside namespace | ORDER_PLATFORM | Grouping configs/identifiers | RAM account |
| **Nacos Data ID** | Item inside namespace+group | order-service.yaml | Name of one config entry | Auto-synced local file |
| **Spring profile** | App runtime | prod | Activates profile-specific beans/properties | Nacos Namespace |
| **Kubernetes Namespace** | K8s API | commerce-prod | Logical organization/RBAC/resource quotas | Nacos Namespace |
| **Alibaba Cloud account/VPC** | Infra/security | production account/VPC | Identity/network boundary | Nacos Group |

### 4.1. Anti-Pattern: Using a Group as a Prod/Dev Boundary

When sharing the `public` namespace, separate `DEV`/`PROD` Groups do not stop developers from accessing production config. Groups only distinguish identifiers; **enable client authentication and explicit RAM policies**, or better yet isolate instances/accounts per requirements.

### 4.2. Anti-Pattern: Relying on `spring.profiles.active` to Pick Namespace Automatically

Having Spring profile `prod` does not make Nacos infer `Namespace prod`. The app must explicitly configure `spring.cloud.nacos.config.namespace` and Nacos imports for each environment. Profiles exist independently of Namespaces; mis-mapping easily reads the wrong config.

### 4.3. Nacos Config Namespace vs. Nacos Discovery Namespace

Nacos Config and Nacos Discovery have **separate namespace properties** in SCA:
- **spring.cloud.nacos.config.namespace**
- **spring.cloud.nacos.discovery.namespace**

Both can be set to the same ID per architecture, yet **they do not sync automatically** if you set one and omit the other. Verify both whenever an app uses Nacos for both registry and config.

## 5. Designing Long-Lived Naming Conventions

A maintainable convention:

~~~text
Nacos Instance: commerce-prod-mse-nacos
Namespace ID:   <MSE-issued-ID-for-prod>
Group:          ORDER_PLATFORM
Data ID:        order-service.yaml

Nacos Instance: commerce-staging-mse-nacos
Namespace ID:   <MSE-issued-ID-for-staging>
Group:          ORDER_PLATFORM
Data ID:        order-service.yaml
~~~

This is an **internal convention**, not an official Nacos naming standard.

### 5.1. Naming Criteria

- **Clear business meaning:** `order-service.yaml` instead of `config1`.
- **Never embed secrets/user IDs in Data IDs**.
- **Consistent across environments:** keep Group/Data ID fixed while changing namespace/instance/values via promotion workflows.
- **Collision-free:** prevent two teams from sharing `DEFAULT_GROUP` with generic config names.
- **Fine-grained permissions:** payment team cannot release order configs in prod.
- **Reflect owner/criticality** via metadata/tags/audit manifests where supported.
- **Avoid namespace sprawl** without owners/cleanup, which complicates audits and mistakes.

### 5.2. Choosing Shared Config Groups Carefully

Suitable for sharing:
- Baseline log sampling.
- HTTP client standards.
- Non-secret feature defaults.

Never share:
- Payment credentials.
- Tenant-specific authorization.
- Environment-sensitive endpoints.
- Business rules with independent rollout cadences.

**Shared configs** reduce duplication while widening the **blast radius**: one change can impact every importing app. Enforce versioning, change approvals, and scoped rollouts.

### 5.3. Choosing Data ID Granularity

| Approach | Pros | Cons |
| --- | --- | --- |
| One Data ID per service | Simple, easy to locate | Every edit touches the whole file |
| Multiple Data IDs per service by domain | Easy ownership split, canary | Harder to track precedence and subscription counts |
| One shared Data ID for all | Few files | Huge blast radius, hard access control |
| Data ID per property | High granularity | Key explosion, latency/audit overhead |

**Recommendation:** Usually start with **one primary Data ID per service** plus a few shared Data IDs if genuinely needed. Split configs by ownership and change lifecycle, not per individual variable.

## 6. Architecture: Spring Boot ↔ Nacos Config ↔ MSE

~~~mermaid
flowchart LR
    DEV["Developer/PR"] --> REV["Code review + policy validation"]
    REV --> PIPE["Release pipeline/approver"]
    PIPE --> MSE["MSE Nacos Config: Namespace/Group/Data ID"]
    MSE -. "ConfigData fetch + change listener" .-> O["order-service Pods on ACK"]
    MSE -. "ConfigData fetch + change listener" .-> P["payment-service Pods on ACK"]
    O --> DB["RDS/PolarDB"]
    P --> PSP["Sandbox/production PSP according to environment"]
    AUDIT["RAM/ActionTrail/SLS/ARMS"] -. "Change & runtime signals" .-> MSE
    AUDIT -. "SLO & logs" .-> O
    AUDIT -. "SLO & logs" .-> P
~~~

**Important:** Nacos configs are loaded at startup and updated via listeners/refresh when enabled. **There is no remote HTTP call to Nacos per business request** in normal operation; the app holds values in Spring Environment/runtime.

### 6.1. Control Plane and Application Plane

- **Control plane:** publishing, storing/reading/subscribing to configs, changing policies.
- **Application plane:** using timeouts, rate limits, feature flags to serve HTTP/messages.
- **Operations plane:** change audits, alerts, history, rollbacks, and incident response.

A control-plane outage can break **startup/refresh**; never kill healthy serving Pods by default when a Nacos connection flickers.

### 6.2. Networking and Credentials

- Spring Boot apps in **ACK/ECS/SAE** connect to MSE Nacos via Console-provided endpoints.
- Traffic must flow through matching VPC/routing/Security Groups; never invent public hosts/ports.
- When client auth is enabled, app identities must hold **read config** permissions for the exact Namespace/Group/Data ID.
- Release pipelines hold dedicated **update config** rights; ordinary apps **do not need update rights**.
- Nacos endpoints, TLS/auth, and protocols vary by engine/version, so inspect the support matrix.

## 7. MSE Managed Nacos vs. Open-Source Nacos

| Aspect | Self-hosted Nacos | MSE managed Nacos |
| --- | --- | --- |
| Server deployment | Self-managed ECS/ACK storage and upgrades | Alibaba Cloud managed engine |
| Console and configs | Nacos Console/API | MSE Console + Nacos capabilities |
| HA/backup | Self-designed | Per edition/service level |
| Config history/rollback | Per Nacos version/config | Supported by MSE within documentation limits |
| Canary release | Per Nacos version/features | MSE offers IP/tag canary with engine/client prerequisites |
| Authentication/authorization | Nacos server/RBAC config | MSE + RAM + client authentication |
| Configuration encryption | Self-managed plugins/keys | MSE + KMS per edition/version |
| Monitoring/audit | Self-integrated | MSE/ActionTrail/SLS per provisioned resources |
| Cost | Compute/storage/O&M | MSE instance + KMS/SLS/traffic/other fees |

**Managed does not mean free, secure by default, or auto-syncing environments.** Verify edition, region, VPC, and operational policies.

## 8. Spring Cloud Alibaba: Picking the Right Release Train

According to **SCA Release Notes 2025.x**:

| SCA | Spring Cloud | Spring Boot | Nacos client in BOM |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0** | **3.0.3** |
| **2025.1.0.0** | **2025.1.0** | **4.0.0** | **3.1.1** |

This is a **baseline published mapping**, not a guarantee for arbitrary Spring Boot patch/minor combinations. Nacos client version differs from **MSE Nacos server engine version**; check client-server compatibility, especially for the `public` namespace, auth, and encryption.

### 8.1. Key Changes Across Branches

- **2025.0.x:** retains a legacy Bootstrap compatibility path, yet docs recommend **`spring.config.import`**.
- **2025.1.x:** **no longer supports `bootstrap.yml`/`bootstrap.properties`** for Nacos Config.
- With the Nacos Config starter, missing a Nacos entry in **`spring.config.import`** can raise: **`The spring.config.import property is missing a nacos: entry`**.
- You can disable the import check, though it masks missing config dependencies and should not be the default fix.
- 2025.0.x quick-start docs also note that using the **`public` namespace** or empty namespace ID requires checking Nacos 3.x server guidance.

### 8.2. Avoid Outdated Tutorials

An old tutorial might show:
- Spring Boot 2.x.
- Spring Cloud Greenwich/Hoxton.
- Nacos configs in **`bootstrap.yml`**.
- `shared-configs`/`extension-configs` fields with 2021.x precedence rules.

Do not paste these straight into Spring Boot 3.5/4.0 with SCA 2025.x. Read **release notes + SCA Nacos Advanced Guide for your exact branch** before migrating.

## 9. Maven BOM for Spring Boot 3.5 and SCA 2025.0

This example uses Spring Boot 3.5.0, Spring Cloud 2025.0.0, and SCA 2025.0.0.0 per the published compatibility table. **Not built/runtime-tested** inside this lesson.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.training</groupId>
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
      <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
    </dependency>
  </dependencies>
</project>
~~~

### 9.1. Scope Starters Appropriately

If using only **Nacos Config**, **Nacos Discovery** is not mandatory. If the service needs registration and discovery, add **`spring-cloud-starter-alibaba-nacos-discovery`**. Fewer starters reduce auto-configuration conflicts and security surface.

### 9.2. BOM Does Not Replace Engine Compatibility Tests

Before production:
- Verify SCA release and Nacos server engine version.
- Check Spring Boot Actuator, Jackson, and Java runtime.
- Verify MSE client auth/KMS extension compatibility.
- Inspect Spring dependency trees and vulnerability advisories.
- Test startup both when Nacos is reachable and temporarily unreachable.

## 10. `application.yml`: Connecting Nacos Config via `spring.config.import`

This is a **credential-free** template for SCA 2025.0.x:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
  cloud:
    nacos:
      config:
        server-addr: "REPLACE_WITH_MSE_NACOS_VPC_ENDPOINT:8848"
        namespace: "REPLACE_WITH_REAL_NAMESPACE_ID"
        group: "ORDER_PLATFORM"
server:
  port: 8080
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**Skeleton configuration only.** Address/port **8848** is common in Nacos docs, while MSE has its own exact endpoints/ports and protocol/client restrictions: copy from **MSE Console**. When client auth is enabled, configure credential providers/RAM roles supported by your engine and SCA version; never write AK/SK directly into Git.

### 10.1. Meaning of Each Part

- **`spring.application.name`:** Spring app name; does not automatically determine Data ID on newer branches.
- **`spring.config.import`:** declares exact remote configs the application must load.
- **`nacos:order-service.yaml?group=ORDER_PLATFORM`:** Data ID `order-service.yaml`, Group `ORDER_PLATFORM`.
- **`spring.cloud.nacos.config.namespace`:** target namespace **ID**.
- **`server-addr`:** Nacos/MSE endpoint.
- **`server.port`:** local application HTTP port, **not** Nacos port.

### 10.2. Required vs. Optional

~~~yaml
spring:
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
      - "optional:nacos:noncritical-ui.yaml?group=SHARED_BASE"
~~~

- **`nacos:`** for **required** configs—when missing or unloadable, startup fails fast per ConfigData.
- **`optional:nacos:`** for **optional** content—valid local defaults must exist.
- Never use `optional` to "work around" missing prod permissions or a wrong namespace.
- When an app mixes required and optional items, test exact behavior on your branch/SDK for **Nacos server unavailable vs. Data ID not found**.

### 10.3. Specifying Group per Import

The SCA Advanced Guide 2025.x allows **`?group=...`** to override the default Group. This helps when an app loads a service-specific config alongside an approved shared config. Still, **key sets must be documented as a contract** so Team A does not accidentally alter the Group and impact Team B.

### 10.4. Disabling Refresh on an Import

Official docs describe the parameter:

~~~yaml
spring:
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
      - "optional:nacos:static-runtime.yaml?group=SHARED_BASE&refreshEnabled=false"
~~~

The second entry **does not subscribe to dynamic refreshes** per the import config. This suits configs requiring **planned rollouts/restarts** rather than changing mid-traffic.

## 11. Creating Configurations in the MSE Console

Per **MSE Create Configuration** (updated 03/2026), main steps:

1. Log in to the MSE Console with an **authorized RAM identity**.
2. Select the exact **region** (e.g., where the ACK/ECS app resides).
3. Go to **Microservices Registry → Instances**.
4. Select the provisioned Nacos engine instance.
5. Open **Configuration Management → Configurations**.
6. Select **Namespace** from the dropdown.
7. Click **Add Configuration**.
8. Enter **Data ID = order-service.yaml**, **Group = ORDER_PLATFORM**.
9. Select **Configuration Format = YAML**.
10. Enter illustrative config content, without secrets.
11. Review **Diff/Review** if supported by workflow, recording owner/ticket details.
12. Click **Release** to publish and verify it appears under the right Namespace/Group.
13. Start the sandbox consumer and verify properties load.
14. Inspect listeners/metrics and record the config version.

### 11.1. Sample Data ID Content

~~~yaml
checkout:
  max-items: 20
  allow-coupons: false
  payment-timeout-ms: 2500
resilience:
  payment-retry:
    max-attempts: 1
  inventory:
    request-timeout-ms: 1200
observability:
  sampling-rate: 0.1
~~~

This sample holds zero secrets and only synthetic numbers. Add **schema validation** because valid YAML syntax alone does not guarantee valid business values.

### 11.2. Data ID Content Is Versioned as a Whole

When one Data ID contains multiple properties, **publishing updates the entire item**, not an atomic multi-service update across all subscribers. Clients may apply changes at slightly different times. If multiple Data IDs must switch together, design **versioned rollouts** or app-side compatibility logic.

## 12. Publish, Listen, and Refresh Model

~~~mermaid
sequenceDiagram
    participant DEV as Publisher/MSE Console
    participant N as Nacos Config
    participant A as Order Pod A
    participant B as Order Pod B
    DEV->>N: Publish new Data ID revision
    N-->>A: Notify/Deliver update to listener
    N-->>B: Notify/Deliver update to listener
    A->>A: Update Spring config / refresh supported beans
    B->>B: Update Spring config / refresh supported beans
    Note over A,B: Two Pods may apply updates at different instants
    A-->>DEV: Metrics/report config revision
    B-->>DEV: Metrics/report config revision
~~~

### 12.1. Publish Success Does Not Guarantee Full App Application

Distinguish:
1. **Publisher succeeded:** Nacos saved the revision.
2. **Config listener received update:** client SDK received new content.
3. **Application property refreshed:** Spring Environment/beans switched to new values.
4. **New business behavior works properly:** requests/threads/connection pools reflect the config.
5. **SLOs and business invariants still hold:** the change is operationally accepted.

Seeing **Release succeeded** in the Console alone is insufficient for high-risk changes.

### 12.2. Listener Delivery Does Not Refresh Every Bean

A bean reading a property via constructor injection or caching it at startup may not update on Nacos changes. You must:
- Use **`@RefreshScope`** on appropriate beans when Spring Cloud refresh supports it.
- Or read from **`Environment`** at point of use (if suitable), evaluating performance/consistency trade-offs.
- For **`@ConfigurationProperties`**, check binding/refresh behavior on your exact Spring version.
- For HttpClients/DB connection pools, you may need **reconfiguration/restarts** to apply safely.
- Guard in-flight requests during refreshes so one workflow does not mix half-old and half-new configs.

### 12.3. Config Is Not a Cluster-Wide Transaction

Across 100 Pods:
- 90 Pods receive the new revision within seconds.
- 10 Pods experience transient network drops to Nacos.
- During the skew window, two behaviors coexist.

Design for **backward compatibility**, phased rollouts, config revision observability, and rollbacks. For payment policies, never assume "all Pods switch instantaneously" without stronger safeguards at the application/business data layer.

## 13. Configuration Precedence in Spring Boot and Multiple Data IDs

A Spring Boot app typically draws from multiple config sources:
- Code defaults.
- `application.yml`/`application-prod.yml` packaged in the JAR.
- Spring profiles and externalized config files.
- Nacos remote Data IDs via **`spring.config.import`**.
- Environment variables, system properties, and command-line arguments.
- PropertySources added by libraries/agents.

### 13.1. Why Precedence Is Easy to Misunderstand

Suppose `application.yml` contains:

~~~yaml
checkout:
  max-items: 10
spring:
  config:
    import:
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
~~~

While Nacos `order-service.yaml` contains:

~~~yaml
checkout:
  max-items: 20
~~~

Under **Spring ConfigData** import rules, configs imported from Nacos enter PropertySources/ConfigData in a framework-defined order. Typically, imported properties override same-named properties in the document declaring the import; **however, never deduce an absolute precedence table** across all profiles, system properties, env vars, and multiple imports without testing on your actual version.

### 13.2. Test Precedence at Runtime Instead of Guessing

In a sandbox:
1. Set `checkout.max-items` in `application.yml` = 10.
2. Set `checkout.max-items` in Nacos = 20.
3. Boot the app and read the effective property.
4. Set an **environment variable** mapped by Spring Boot to `checkout.max-items = 30` per standard conventions.
5. Re-read the property and record which source won and why.
6. Test profile-specific `application-prod.yml` and multiple Nacos Data IDs.
7. Inspect **Spring Environment**/Actuator env in sandbox with **sanitization**; never expose secrets.
8. Pin the release train and re-test after any Spring Boot/SCA upgrade.

### 13.3. Multiple Imports: Avoiding Key Collisions

~~~yaml
spring:
  config:
    import:
      - "nacos:shared-logging.yaml?group=SHARED_BASE"
      - "nacos:order-service.yaml?group=ORDER_PLATFORM"
~~~

A clean convention dictates:
- Shared logging only holds **`observability.*`**.
- Order-service holds **`checkout.*`** and **`resilience.*`**.
- Never put the same key `checkout.max-items` in both files and rely on ambiguous import order.
- If overrides are intentional, write integration tests proving **order, profile, and precedence** on the running version.

**Multiple Data IDs do not form cross-item transactions.** If you edit Data ID A then B, consumers may see new A with old B during the transition.

### 13.4. Spring Profiles Do Not Select Groups Unless Declared

If the app activates profile **`prod`**, Nacos still reads the exact **Data ID and Group** specified in the import—it will not automatically switch from `ORDER_PLATFORM` to `ORDER_PLATFORM_PROD` without explicit conventions/imports. SCA 2025.x emphasizes explicit ConfigData imports rather than implicit auto-loading behaviors from legacy branches.

## 14. Spring Boot Code: Reading and Refreshing Properties

There are several ways to consume Nacos properties in Spring:

| Approach | Usage | Risk |
| --- | --- | --- |
| **`@Value`** into startup fields | Few simple properties | Values may not refresh if bean is not recreated |
| **`@RefreshScope`** + `@Value` | Recreates bean on config refresh | Bean lifecycle, scoped proxies, and in-flight requests |
| **`@ConfigurationProperties`** | Typed config groups + validation | Verify binding/refresh on your Spring version |
| **`Environment.getProperty`** | Reads property at call time | Read overhead/lacks multi-property snapshot consistency |
| **Nacos Java SDK Listener** | Direct callback on Nacos config changes | Must handle parsing, validation, and thread safety yourself |
| **Spring Cloud Bus/Actuator refresh** | Refreshes multiple instances via events/endpoints per config | Does not replace canary/approval policies; secure endpoints |

### 14.1. `@ConfigurationProperties` Example

~~~java
// Spring Boot imports abbreviated for learning clarity.
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

@Validated
@ConfigurationProperties(prefix = "checkout")
public class CheckoutSettings {
    @Min(1)
    @Max(100)
    private int maxItems = 10;
    private boolean allowCoupons = false;
    @Min(100)
    @Max(30000)
    private int paymentTimeoutMs = 2500;

    public int getMaxItems() { return maxItems; }
    public void setMaxItems(int value) { maxItems = value; }
    public boolean isAllowCoupons() { return allowCoupons; }
    public void setAllowCoupons(boolean value) { allowCoupons = value; }
    public int getPaymentTimeoutMs() { return paymentTimeoutMs; }
    public void setPaymentTimeoutMs(int value) {
        paymentTimeoutMs = value;
    }
}
~~~

This is a **sample POJO** requiring `@EnableConfigurationProperties(CheckoutSettings.class)` or `@ConfigurationPropertiesScan`, plus a Jakarta Validation implementation for runtime validation. The Nacos content illustrated earlier uses prefix **`checkout`** to match this class.

### 14.2. Illustrative Endpoint Reading Values

~~~java
// Sandbox demo—never expose sensitive internal info on public APIs.
@RestController
@RequestMapping("/internal/demo")
public class CheckoutDebugController {
    private final CheckoutSettings settings;

    public CheckoutDebugController(CheckoutSettings settings) {
        this.settings = settings;
    }

    @GetMapping("/max-items")
    public int maxItems() {
        return settings.getMaxItems();
    }
}
~~~

If the property source updates yet the bean has not refreshed/rebound per version mechanics, the endpoint may still return the old value. This serves as **a verification probe**, not a promise that publishing to Nacos updates every bean automatically.

### 14.3. Using `@RefreshScope` Deliberately

~~~java
// Illustrates @RefreshScope; requires spring-cloud-context and valid refresh events.
@RefreshScope
@Component
public class CheckoutPolicy {
    private final Environment env;

    public CheckoutPolicy(Environment env) {
        this.env = env;
    }

    public boolean allowCoupons() {
        return env.getProperty(
            "checkout.allow-coupons", Boolean.class, false);
    }
}
~~~

Verify on SCA 2025.x that Nacos listener/`refreshEnabled` triggers refresh events and recreates scoped beans properly. **Never slap `@RefreshScope` indiscriminately onto `DataSource`, `TransactionManager`, or critical stateful beans** without testing. Connection pools/socket clients have active operations and lifecycles better handled by safe rolling restarts.

### 14.4. Pattern: Holding a Consistent Config Snapshot per Request

When business logic requires multiple properties to change together (e.g., checkout max amount, discount rate, retry mode):
- Bundle them into **one immutable policy object**.
- Parse/validate the entire new config upon receipt.
- Atomically swap the reference only if validation passes.
- Each request reads **one snapshot** for its entire execution.
- When rolling out across multiple services, use an explicit **`policyVersion`** in events/APIs with backward compatibility.

Nacos only delivers **content**; atomicity across multiple business fields and requests is the application's responsibility.

## 15. Nacos Java SDK: Get, Listen, and Publish

Not every application uses SCA. The Nacos Java SDK provides **`ConfigService`**:
- `getConfig(dataId, group, timeoutMs)`.
- `addListener(dataId, group, listener)`.
- `removeListener(dataId, group, listener)`.
- `publishConfig(dataId, group, content)` per permissions.

Per Nacos SDK docs, **namespace is chosen when initializing `ConfigService`**, while get/listen operate on **Data ID + Group**.

### 15.1. Simple Listener Example

~~~java
// Nacos Java SDK pseudocode; import and initialize ConfigService
// with environment-appropriate endpoint + namespace + credential provider.
ConfigService configService = createSandboxConfigService();

String dataId = "order-service.yaml";
String group = "ORDER_PLATFORM";

Listener listener = new Listener() {
    @Override
    public Executor getExecutor() {
        return null; // SDK handles default executor per version.
    }

    @Override
    public void receiveConfigInfo(String content) {
        // Never log full content as it could contain secrets.
        validateSchemaThenUpdateNonSensitiveState(content);
    }
};

String initial = configService.getConfig(dataId, group, 5000);
validateSchemaThenUpdateNonSensitiveState(initial);
configService.addListener(dataId, group, listener);
~~~

**Conceptual example.** In production, listener registration must avoid missing events between `getConfig` and `addListener`; Nacos docs provide **`getConfigAndSignListener`** to fetch initial values and attach listeners atomically. Handle exceptions/callback threads, validation, memory visibility, and listener removal on shutdown.

### 15.2. Do Not Let Every App Instance Publish Config

A service that only **reads configuration** should not hold **`UpdateNacosConfig`** permissions. Restrict publish rights to CI/CD roles or authorized operators. If an app Pod is compromised while holding read-only access to its own Data ID, attackers cannot tamper with cluster-wide rules.

### 15.3. CAS Helps Prevent Concurrent Overwrites

Newer Nacos SDKs support **Compare-And-Swap (CAS)** config publishing based on version/hash metadata per API. This stops Operator A from silently overwriting Operator B's changes during automation runs.

In the MSE Console, use **Diff/History** and approvers, yet do not assume every API path or engine version guarantees strong optimistic locking. If building custom publishers, verify actual API/CAS behavior before claiming updates are safe from lost updates.

## 16. Configuration Change Management Is a Workflow

A production configuration must have **an owner, source of truth, and scope**.

~~~mermaid
flowchart TD
    NEED["Business/Incident requires config change"] --> PROPOSE["PR: before/after + reason + risk"]
    PROPOSE --> CHECK["Schema, security, integration validation"]
    CHECK --> APPROVE{"Owner/Reviewer approved?"}
    APPROVE -->|No| REJECT["Do not publish"]
    APPROVE -->|Yes| STAGING["Publish staging + smoke/load tests"]
    STAGING --> CANARY["Canary config on Pod subset"]
    CANARY --> METRICS["Listener, applied version, SLO, business invariants"]
    METRICS --> PASS{"Pass acceptance gates?"}
    PASS -->|No| ROLLBACK["Stop canary / Rollback config"]
    PASS -->|Yes| RELEASE["Full release or expand scope gradually"]
    RELEASE --> AUDIT["Audit event + version + owner"]
    AUDIT --> REVIEW["Post-change review + cleanup"]
~~~

### 16.1. Change Request Contents

| Field | Example |
| --- | --- |
| Change ID | CFG-2026-TEST-014 |
| Service | order-service |
| Namespace | MSE-issued `prod-namespace-ID` |
| Group | ORDER_PLATFORM |
| Data ID | order-service.yaml |
| Owner | Order team |
| Approver | Team lead + SRE for risky changes |
| Diff | max-items 20 → 25 |
| Objective | Allow larger carts during campaign |
| Risk | Higher checkout DB writes / request size |
| Sandbox tests | YAML/schema/performance smoke |
| Canary scope | 1–2 instances or canary tag |
| Deployment window | Approved release schedule |
| Rollback | Revert to prior revision, verify listeners |
| Evidence | Audit events, metrics, dashboard snapshots |

**Never paste** plaintext secrets or sensitive config content into tickets, chats, or CI logs.

### 16.2. Config Changes Require an Owner, Not Just an Editor

Having Console access does not mean someone holds **business authority** to alter payment retries, tax rates, or permission switches. Apply **separation of duties**:
- Requester.
- Data/config owner.
- Security reviewer for auth/secret/data-exposure changes.
- Publisher/operator (CI/CD).
- Observer/auditor.

Roles can overlap in small teams, yet root/full-access must never be the default publishing path.

### 16.3. Criteria for an "Unsuccessful Change"

A change is considered failed if:
- A subset of Pods fails to receive the new config.
- SLO p95/p99 or error rate breaches thresholds.
- Any key business invariant is violated.
- Any application reports parse/bind errors.
- Apps run inconsistent versions outside an active canary window.
- Client permissions are denied after auth changes.
- Test/canary configs cannot be proven cleaned up.

Publish success is only **a technical prerequisite**, not **operational success**.

## 17. Canary Release for Nacos Config on MSE

Per **MSE Configure a Canary Release, 2026-06-20**, MSE supports pushing config to **a subset of instances** prior to full release.

### 17.1. IP-Based Canary

Suitable for small instance counts with stable IPs:

1. Open **Configuration Management → Configurations** in the right Nacos instance/Namespace.
2. Select Data ID/Group and click **Edit**.
3. Choose **IP-based Canary Release**.
4. Pick the IPs of **subscribed application nodes**.
5. Inspect the diff between official and canary configurations.
6. Click **Canary Release**.
7. Confirm target listeners and values on those nodes.
8. Monitor SLOs and business invariants.
9. If healthy, **Full Release**; if failing, **Stop Canary Release**.

**Limitation:** With Nacos Client 1.x behind an SLB, client IPs may not be detected accurately. In ACK/Kubernetes, Pod IPs change upon rescheduling; IP-based canary easily goes stale or misses scope.

### 17.2. Tag-Based Canary

2026 MSE docs list support thresholds:
- **MSE Nacos engine ≥ 2.2.3.3**.
- **Nacos open-source Client ≥ 2.3.2** for custom application tags.
- **Nacos Client ≥ 2.4.2** when injecting tags via environment variables per docs.

Commonly used built-in tag: **`nacos.config.gray.label`**.

Example logical canary label:

~~~text
Application: order-service
Namespace:  prod-id
Group:      ORDER_PLATFORM
Data ID:    order-service.yaml
Tag key:    nacos.config.gray.label
Tag value:  checkout-canary
Scope:      Pod subset labeled checkout-canary per Nacos client config
~~~

These fields illustrate logical configuration. Tags are passed into clients via **properties/JVM args/env** per supported version; never assume an arbitrary Kubernetes Pod label is forwarded to the Nacos SDK automatically. Verify in **MSE listener query**.

### 17.3. Note on Nacos Client 2025.x

SCA 2025.0.0.0 ships Nacos client 3.0.3 and 2025.1.0.0 ships 3.1.1 per release notes, yet **that does not automatically confirm every MSE engine version and tag-injection method behaves identically**. Run end-to-end tests with your exact MSE/Nacos/SCA combination rather than comparing version numbers alone.

### 17.4. Config Canary vs. Traffic Canary

- **Config canary:** a subset of application instances receives a **different config revision**.
- **Traffic canary:** gateway/governance routes a subset of requests to specific versions/instances.

The two mechanisms can be combined, yet **they are not the same feature**. Applying config canary only to Pod A while no traffic reaches Pod A hides any real impact. Coordinate labels/routing, validate business cohorts, and maintain rollbacks.

### 17.5. Verifying the Exact Canary Targets

- Count listeners matching the tag.
- Query listener versions and push status.
- Read applied config revision via an internal endpoint **exposing no secrets** or a metric label.
- Confirm real traffic hits the canary instances.
- Ensure no out-of-scope Pod received the canary config.
- After Full Release, confirm no stale versions linger past acceptable windows.

## 18. Version History, Diff, and Rollback in MSE

Per **MSE View Historical Versions, updated 2026-08-13**, MSE retains **configuration change history for 30 days** for the described feature. In Console:

1. Select region → MSE Registry instance.
2. Go to **Configuration Management → Versions**.
3. Select Namespace.
4. Enter both **Data ID and Group**; both are required when searching history.
5. Inspect each revision, timestamp, and operator metadata.
6. Select a previous revision and inspect content/diff.
7. If needed, click **Roll Back** to restore values.
8. Verify listeners/application and SLOs after rollback.

### 18.1. 30 Days Is Not Permanent Audit Retention

**MSE Console's 30-day history cannot be extended via an option in this feature.** For longer evidence retention:
- Store approved non-secret desired configs in a GitOps repo.
- Configure ActionTrail events/SLS with dedicated retention.
- Keep signed/protected config version artifact manifests.
- Maintain change tickets with approvers and rationale.
- Never store plaintext secrets in Git or audit logs.

If legal/contract rules require >30 days retention, build an independent audit pipeline per policy.

### 18.2. Restoring Config Does Not Roll Back Side Effects

If a bad config allowed 100% of customers to apply a coupon and generated thousands of orders, reverting the config **does not delete orders** or refund charges already issued. You need:
- Incident response.
- Reconciliation and business compensation.
- Config rollback.
- Separately approved data corrections.
- Verification of ongoing event processing when configs flip back.

**Config rollback ≠ database rollback.**

### 18.3. When Two People Edit the Same Data ID Concurrently

Scenario:
- Person A opens revision v1 at 09:00.
- Person B edits and publishes v2 at 09:05.
- Person A still has v1 open and publishes edits at 09:10.

Without version/diff/CAS checks, A overwrites B. Safeguards:
- Verify the current revision before publishing.
- Diff against the reviewed base revision.
- Use CAS/optimistic updates where the API supports it.
- Enforce a single pipeline owner or merge queue per `namespace/group/dataId`.
- Audit operators and roll back quickly if a lost update occurs.

## 19. Listener Query: How to Know Pods Received the Update?

MSE provides **Configuration Listening Query** to inspect apps subscribed to a Data ID/Group and their push status.

### 19.1. Post-Publish Verification Workflow

1. Select the exact MSE Nacos instance and namespace.
2. Locate the Data ID/Group.
3. Open **Listening Query**.
4. Inspect listener count and node identity/IP/tags.
5. For canary, confirm target nodes match scope and show expected revision/push status.
6. Reconcile expected Pod count on ACK against actual listeners.
7. Check startup/application logs for parse/bind errors.
8. Check internal metrics reporting **`config_applied_revision`** or a safe hash.
9. Verify business behavior on both canary and stable nodes.
10. If listeners are missing or application fails, halt full release and investigate.

### 19.2. Listener Push Success Does Not Guarantee Behavioral Success

A listener showing "Push succeeded" may only confirm the SDK received the payload, while:
- A bean cached the value at startup.
- The parser rejected the content.
- A connection pool did not resize.
- A business method still reads an old config reference.
- An exception occurred inside a callback.
- Traffic is routing to a different version.

Collect **both listener evidence and app-level metrics/assertions**.

### 19.3. When Listeners Are Missing

Check in order:
- Does the application actually include the Nacos Config starter?
- Is there a `spring.config.import` entry for that Data ID?
- Do Namespace **ID**, Group, and `server-addr` match?
- Did a required import throw startup errors?
- Does client auth/RAM policy grant read permission?
- Are network/VPC/DNS/ports/protocols open properly?
- Was listening disabled by `refreshEnabled=false`?
- Which config version is the app actually running?
- Is a profile/env override masking the Nacos value?

Never start troubleshooting by granting **`AliyunMSEFullAccess`** to a service account "just to see if it works."

## 20. Synchronizing Configurations Across Namespaces and Regions

MSE Configuration Management can **clone configurations** between namespaces in the same region and **export/import** across regions/instances within documented scopes.

### 20.1. Same-Region Clone

1. Select source Namespace and items.
2. Click **Clone**.
3. Choose destination Namespace.
4. If Data ID+Group collide, inspect **Configuration Conflicts**.
5. Use **View Diff** before permitting overwrite.
6. Choose skip/overwrite per change approval—never click overwrite blindly.
7. Verify destination configs and listeners after cloning.
8. Release to prod only after staging acceptance.

### 20.2. Cross-Region Export/Import

Per MSE docs (2026-06-20):
- Export items to a ZIP file.
- Import the ZIP into the destination region/namespace.
- Select a conflict policy: **Stop Import**, **Skip**, or **Overwrite**.
- Never manually edit the exported ZIP as it can corrupt imports; import first and edit via Console/pipeline per policy.
- Check export/import compatibility between older and newer Nacos versions.
- Review contents for secrets before downloading ZIPs or archiving artifacts.

### 20.3. Syncing Must Not Copy Secrets/Endpoints Verbatim

Typically there are:
- **Shared cross-environment configs:** initial thresholds, feature definitions, standard timeouts.
- **Environment-specific configs:** RDS/OSS endpoints, credentials, PSP mode, broker topics, tenant policies.

Blindly cloning dev → prod without filtering can cause:
- Prod to hit a mock payment provider.
- Dev to hit the prod RDS endpoint.
- Secrets to leak into unauthorized environments.
- Feature flags to turn on for the wrong users.

Use **templates + environment overlays + approvals**, rather than treating cloning as safe publishing.

### 20.4. Cross-Region DR

Nacos configs across two regions do not automatically maintain strong global consistency. For disaster recovery:
- Keep approved snapshots/desired configs per runbook.
- Track differing namespace IDs across engines.
- Run sync/diffs matching RPO/RTO targets.
- Verify client auth and KMS region/key permissions.
- Test startup in the DR region beforehand.
- Never define failover as merely changing `server-addr` if databases, MQ, and OSS endpoints have not failed over.

## 21. MSE Nacos Authentication and RAM Authorization

MSE Nacos **2026** docs describe two permission paths:

1. **Console access:** RAM identity administering MSE instances/configs.
2. **Client authentication:** Nacos SDK/SCA clients reading/writing via engine connections with credential providers and instance-level switches.

Some engines/editions have client auth **disabled by default**. Check and enable **`ConfigAuthEnabled`** (and **`NamingAuthEnabled`** if using discovery), then grant least privilege.

### 21.1. Least-Privilege Principles

| Identity | Recommended Permission | What It Must Not Have |
| --- | --- | --- |
| `order-service` runtime | Query only `ORDER_PLATFORM/order-service.yaml` and non-secret shared configs | Update configs or read payment secrets |
| `payment-service` runtime | Query payment Data IDs in prod namespace | Read access across all namespaces |
| CI config publisher | Update approved Group/Data IDs only | Full-access across all Nacos instances |
| On-call SRE | Read/audit/history, time-boxed break-glass | Permanent root AccessKeys |
| Security reviewer | View policies/change metadata in scope | Plaintext secrets unless required |
| Dev sandbox | Full scoped sandbox permissions | Write access to production |

### 21.2. Fine-Grained MSE RAM Actions

Per **Fine-grained authentication for the configuration center, 2026-09-08**:

- **`mse:QueryNacosConfig`:** permission to read/get/listen to configs via SDK.
- **`mse:UpdateNacosConfig`:** permission to publish/update configs.
- Resource ARNs can scope down to instance, namespace, group, and dataId in the form:

~~~text
acs:mse:*:*:instance/<instance-id>/<namespace-id>/<group>/config/<data-id>
~~~

This is an **illustrative format**; verify exact placeholders against MSE/RAM documentation. Use the **RAM JSON Script Editor** when fine-grained MSE custom actions do not appear in the visual policy editor.

### 21.3. Read-Only RAM Policy Illustration

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "mse:QueryNacosConfig",
      "Resource": "acs:mse:*:*:instance/REPLACE_INSTANCE_ID/REPLACE_NAMESPACE_ID/ORDER_PLATFORM/config/order-service.yaml"
    }
  ]
}
~~~

**Illustrative policy example only**—substitute real instance ID/namespace ID, verify ARN syntax/region/account/wildcard scopes, and test with a sandbox identity. Never use account-wide wildcards when only one Data ID is needed.

### 21.4. Enabling Authentication Safely

1. Inventory all clients connecting to the engine.
2. Grant read permissions by Group/Data ID.
3. Configure supported client credential providers/roles.
4. Test on a staging engine.
5. Enable **`ConfigAuthEnabled`** (and **`NamingAuthEnabled`** if using Naming) per supported version.
6. Detect unauthorized clients via logs/metrics.
7. Migrate all services and verify listeners/registrations.
8. Revoke unused legacy AccessKeys.
9. Monitor for outages/permission errors after cutover.

**Never flip authentication on abruptly** on a production engine before apps have credentials ready: all instances can fail config reads/refreshes or fail startup.

## 22. Secrets and KMS: Do Not Put Everything in Plaintext YAML

Nacos Config is great for distributing **non-secret runtime parameters**. It should never become a plaintext broadcast mechanism for:
- Database passwords.
- AccessKey/SecretKey pairs.
- Payment provider API tokens.
- OAuth client secrets.
- Private signing keys.
- Customer personal data.

### 22.1. MSE Configuration Encryption

MSE **Configuration Encryption, 2026-09-01** docs state:
- MSE Nacos configs are stored in **plaintext** by default unless encryption is enabled.
- MSE integrates with **KMS** to encrypt/decrypt configs.
- Support depends on edition; docs mention **Developer, Professional, and Serverless** editions with KMS prerequisites.
- Enabling **Data Encryption** on a config may automatically prepend **`cipher-`** to the Data ID via UI mechanics.
- Client decryption requires compatible **versions/SDKs/KMS endpoints/roles** and authorization.

**Caution:** If you create Data ID **`cipher-order-service.yaml`**, imports must reference the actual Data ID as supported; do not assume Nacos automatically decrypts under the original `order-service.yaml` name in every scenario.

### 22.2. Encryption at Rest Does Not Solve the Entire Secret Lifecycle

Even when MSE stores ciphertext:
- Any client authorized to decrypt receives plaintext.
- Logs, heap dumps, and debug endpoints can still leak it.
- Long-lived AccessKeys still require rotation lifecycles.
- A config shared across apps widens secret exposure.

For sensitive secrets, use **KMS/Secrets Manager** or proper credential providers with per-app/role permissions, rotation, and auditing. Never put secrets into public Git repos or print them in logs/Actuator.

### 22.3. Principle: Separate Config and Secrets

~~~yaml
# Nacos Config (contains no secrets)
payment:
  provider:
    mode: "sandbox"
    request-timeout-ms: 2500
  retry:
    max-attempts: 1
  idempotency:
    enabled: true
~~~

Provider API credentials come from **Secret Manager/authorized runtime identity**; never paste keys into the Nacos YAML above for convenience.

### 22.4. Config Read Permission Is Not Universal System Access

A runtime identity granted **`QueryNacosConfig`** does not automatically receive `SELECT` on RDS or `GetObject` on OSS. Conversely, if a config-reading client holds overly broad RDS credentials stored inside a shared config, a compromise can pivot to other resources. Use **scoped service roles** and minimize shared secrets.

## 23. Networking, TLS, and Attack Surface Reduction

- Use **private VPC endpoints** for MSE Nacos when apps run on ACK/ECS/SAE in the same network or permitted routes.
- Verify Security Groups, ACLs, DNS, vSwitches, and exact engine endpoints/ports.
- Use TLS/transport encryption per supported protocol/client version; do not assume every Nacos endpoint enables TLS automatically.
- Never expose Nacos Console/public ports to the Internet unnecessarily.
- Separate app runtime credentials (read) from pipeline publish credentials (write).
- Restrict management APIs and Console logins via RAM/MFA/organization policies.
- Evaluate cross-region traffic, egress fees, and data residency.
- Never expose **`/actuator/env`**, **`/actuator/configprops`**, or config-dumping debug endpoints to the Internet.
- Audit dev/CI workstations allowed to export config ZIPs, as ZIPs could carry sensitive values.

### 23.1. Configuration Isolation Differs from Network Isolation

Merely creating prod and dev Namespaces on the same Nacos engine **does not replace**:
- VPC network segmentation.
- RAM authentication/authorization.
- Database access policies.
- Kubernetes NetworkPolicies.
- Tenant-level auth.
- Secret encryption.

Under strict compliance or high criticality, consider **separate instances, accounts, or regions** rather than relying solely on logical Namespaces.

## 24. Change Observability and Long-Term Auditing

MSE Console provides history and listener queries; to record events across services, combine **ActionTrail + SLS + alerts**.

### 24.1. ActionTrail for Configuration Changes

MSE use case docs (**2026-03-11**) illustrate:
- MSE config updates emit management events, e.g., **`UpdateNacosConfig`**.
- ActionTrail captures the event.
- SLS queries by `event.serviceName`/`eventName`/`region`.
- SLS alerts send notifications via integrations such as DingTalk webhooks.

**Do not assume this pipeline is active automatically** just because an MSE instance exists. Create the trail, delivery/retention, filters, and alert rules.

### 24.2. What Metadata Should Be Logged?

- UTC timestamp and region.
- Instance ID, `namespaceId`, `group`, `dataId`.
- Operator principal / CI job ID.
- Old/new revision identifier or non-leaking content hash.
- Change request ID, approver, and risk classification.
- Canary scope and listener reachability.
- Schema validation/SLO gate results.
- Rollback event if triggered.

**Never write plaintext configs or secrets into ordinary audit logs.** When proof of exact changed content is required, use an encrypted evidence store with separate access control and retention policy.

### 24.3. Config Delivery Metrics

| Suggested Metric | Meaning | Alert Trigger |
| --- | --- | --- |
| `expected_listeners` | Expected subscribed instances | Missing listener on 1 Pod |
| `active_listeners` | Current active listeners | Sudden drop |
| `config_publish_total` | Change count by scope | Release outside change window |
| `config_delivery_errors` | SDK push/pull failures | Spike after auth/network change |
| `config_parse_errors` | YAML/binding validation failures | Any in prod critical config |
| `applied_revision` | Revision actually active in app | Skew from planned version |
| `change_to_applied_latency` | Time from publish to applied | Exceeds rollout SLO |
| `config_rollback_total` | Rollback count | Spike after rollout |
| `service_error_rate` | 5xx/functional errors | Exceeds threshold |
| `p95_latency` | User-facing latency | Rises after config change |

**Metric names are implementation conventions**, not guaranteed built-in names in MSE/ARMS. Instrument applications, exporters, and dashboards accordingly.

### 24.4. Checking SLOs Before, During, and After Publish

- Capture a 15–30 minute baseline (or appropriate window).
- Watch canary cohort latency/errors/business metrics.
- Compare against the stable cohort and traffic shifts.
- If thresholds breach, Stop Canary or Rollback.
- After full release, verify zero drift across Pods.
- Record conclusion/owner; never declare safety based solely on listener push success.

## 25. GitOps and Configuration as Code

MSE Console is convenient, yet pure click-ops causes **desired-state drift**:
- Config in Git diverges from Console.
- On-call edits without review.
- Unclear which Data IDs are actually deployed.
- Rollbacks beyond the 30-day history window become difficult.

### 25.1. Recommended Governance Structure

~~~text
config-repository/
  environments/
    dev/
      order-service.yaml
      payment-service.yaml
    staging/
      order-service.yaml
      payment-service.yaml
    production/
      order-service.yaml
      payment-service.yaml
  schemas/
    order-service.schema.json
  metadata/
    owners-and-risk.yaml
  policies/
    allowed-changes.md
~~~

**Illustrative structure only**—no need to create these files in the current module. For credentials/PII, **never store plaintext** in the repo; use secret references or an approved encrypted secrets workflow.

### 25.2. Safe GitOps Pipeline

1. Developer opens a PR modifying config.
2. Schema linting and semantic constraints run on the draft.
3. Security scan blocks AK/SK/API tokens and unsafe endpoints.
4. Review by owner + SRE/Security per risk tier.
5. CI publishes to MSE Nacos staging using **scoped `UpdateNacosConfig`**.
6. Integration tests verify Nacos import/refresh.
7. Production canary via IP/tag per supported feature.
8. Monitor listeners, app revisions, p95/errors/business invariants.
9. Promote to full release or stop/rollback.
10. Record changed revision/hash, ticket, and audit event.
11. Reconcile Git desired state vs. actual MSE config periodically.
12. When drift is detected, never auto-overwrite blindly; check whether an emergency hotfix is valid.

### 25.3. Sample Policy Gate

~~~yaml
# Illustrative internal policy manifest, NOT an official MSE API.
change:
  id: "CFG-TEST-014"
  owner: "order-team"
  reviewer_role: "sre"
  risk: "medium"
target:
  environment: "staging"
  group: "ORDER_PLATFORM"
  data_id: "order-service.yaml"
checks:
  yaml_valid: true
  schema_valid: true
  secrets_scanned: true
  canary_required: true
rollout:
  initial_scope: "tag=checkout-canary"
  abort_on_error_rate_percent: 1.0
  max_applied_delay_seconds: 120
rollback:
  restore_previous_revision: true
~~~

All thresholds are **internal examples**, not default Alibaba Cloud limits. Never include real namespace IDs/credentials in manifests placed in public documentation.

## 26. Validating Configuration Content Before Publishing

Nacos handles storing, querying, and distributing configs within feature scope, yet **does not guarantee YAML values are valid for business logic**. A syntactically valid document can still cause an outage.

### 26.1. Invalid Values Inside Valid YAML

~~~yaml
checkout:
  max-items: -100
  payment-timeout-ms: 0
resilience:
  payment-retry:
    max-attempts: 99999
cache:
  ttl-seconds: 0
~~~

This is an **unsafe** example. Validate before publishing:

| Property | Illustrative Constraint | Why |
| --- | --- | --- |
| `checkout.max-items` | 1..100 | Reject negative/excessive values |
| `checkout.payment-timeout-ms` | 100..30000 | Prevent near-zero timeouts |
| `payment-retry.max-attempts` | 0..3 | Block retry storms |
| `cache.ttl-seconds` | 10..86400 | Avoid unnecessary DB load |
| `payment.provider.mode` | Match environment | Never hit real PSP from staging |
| `logging.root-level` | No DEBUG with PII in prod | Prevent data leaks/cost spikes |
| `gateway.allowed-origins` | Domain allowlist | Never open CORS arbitrarily |

Thresholds are **hypothetical lab targets**, not Alibaba Cloud service limits.

### 26.2. Validation Chain

1. Parse YAML/JSON and validate syntax.
2. Reject duplicate keys/unknown properties per policy.
3. Enforce JSON Schema or Spring Boot typed properties validation.
4. Scan for AccessKeys/passwords/tokens and dev/prod endpoint mix-ups.
5. Check cross-field invariants.
6. Diff against the approved revision.
7. Run integration tests with Spring Boot/SCA on the exact release train.
8. Canary in a sandbox or small cohort.
9. Verify applied revision, SLOs, and business effects.
10. Proceed to full release only if all gates PASS.

### 26.3. Schema Drift Between Two App Versions

A v2 app adds **`inventory.reserve-timeout-ms`** that v1 does not recognize. When v1/v2 coexist:
- Does the new property have a safe default?
- Will v1 ignore or reject the new config?
- Does the old config break v2 startup?
- Can v2 roll back without rolling back the new Data ID?
- Should Data IDs be split or use a backward-compatible **`policyVersion`**?
- Were startup/refresh tested on both v1 and v2?

**Nacos does not automatically solve compatibility between code versions and config versions.**

## 27. Runtime Refresh or Rolling Restart?

The right question is not "Does Nacos support refresh?"—it is **"Can this component safely apply changes while running?"**

| Category | Preferred Approach | What to Test |
| --- | --- | --- |
| Simple feature flag | Dynamic canary | In-flight requests, caching |
| Display text, simple thresholds | Dynamic if consumer code supports | Binding and consistency |
| Client retries/timeouts | Careful dynamic | Retry storms, existing connections |
| Thread pool/connection pool | Reconfigure/rolling restart | Active work, thread safety |
| JDBC URL/credentials | Secret rotation/rolling restart | Transactions, pooled connections |
| Consumer group/topic | Planned redeploy | Rebalancing, offsets, at-least-once |
| Nacos Namespace/endpoint | Planned cutover | Config client lifecycle |
| Tenant auth/security policy | High review, often coordinated rollout | Bypasses across mixed versions |
| RDS schema | Database migration | Not a Nacos refresh |

### 27.1. One Policy Snapshot per Request

When updating discount rate, max order amount, and payment retries simultaneously:
- Parse **the full new payload** and validate first.
- Build an **immutable versioned policy snapshot**.
- Atomically swap the reference for incoming code.
- Each request uses one snapshot throughout its entire workflow.
- Record **`business policyVersion`** on event/transaction rows if replay is needed.

Nacos publishes a single document; **it does not guarantee consistency across multiple requests, Data IDs, or services**.

### 27.2. Changing Interdependent Flags

Safe sequence:
1. Deploy code that understands both old and new configs.
2. Publish new fields in disabled state.
3. Canary service v2.
4. Enable the new feature for a small cohort.
5. Measure SLOs/business metrics.
6. Expand traffic, then remove old config fields afterward.

Never edit multiple Data IDs assuming all Pods pick them up in one system-wide transaction.

## 28. Capacity, Caching, and Nacos Connectivity Outages

Nacos has quotas/capacities and **server local dump/client snapshot** mechanisms depending on version. **Never use Nacos Config like a database or OSS** to store large CSVs, PII, or millions of business records.

### 28.1. Cache Is Not a New Source of Truth

- Source of truth is the authoritative config state on Nacos persistence/control plane.
- Server local dumps/caches assist reads/recovery.
- Clients provide caching/failover per SDK/version.
- Cache updates across nodes may not be instantaneous.
- Never hand-edit dump files to "force new config" on managed Nacos.

### 28.2. Nacos Failure While Applications Are Running

- Pods that already loaded config **may** keep running on cached values.
- New config updates will not arrive until connectivity recovers.
- Cold-starting Pods with **required `nacos:`** may fail startup.
- Pods using **`optional:nacos:`** may boot with defaults yet risk wrong business/safety behavior.
- A Nacos outage should never cascade into mass Pod restarts via liveness probes.

### 28.3. Kubernetes Health Probes

SCA 2025.x docs warn: Nacos HealthIndicator is off by default; if enabled and the entire `/actuator/health` is wired to **liveness**, a brief Nacos network glitch can restart Pods en masse even though business logic is healthy.

- **Liveness:** is the process wedged?
- **Readiness:** can this Pod handle requests per contract right now?
- **Nacos health:** independent diagnostic/alert signal within scope.
- Test cold/warm startups and real fallback behavior on your exact version.

## 29. Layered Troubleshooting

| Error | Typical Cause | What to Check |
| --- | --- | --- |
| Missing nacos import error | Starter present without `spring.config.import` | `application.yml`, SCA version |
| Data ID not loaded | Wrong namespace/group/Data ID | Verify exact triple |
| Prod reads staging config | Wrong Namespace ID or endpoint | Runtime config/env |
| App uses dangerous fallback | `optional:` import/unsafe defaults | Startup policy |
| 403 unauthorized | `ConfigAuthEnabled`, RAM policy, role/token | `QueryNacosConfig` scope |
| Console works, SDK fails | Console permission differs from client auth | Engine-level credentials |
| Nacos connection refused | VPC/DNS/SG/port/protocol | MSE Console endpoint |
| Published yet app keeps old value | Listener, bean cache/refresh | Listening Query, applied revision |
| Only some Pods update | Tag canary, network/cached state | Listener status/labels |
| IP canary unstable | Pod IPs change on reschedule | Tag canary if version supports |
| Tag canary does not match | Wrong tag injection or old SDK | Engine/client matrix |
| Concurrent overwrite | Two users edited the same Data ID | Revision/diff/CAS |
| Wrong KMS Data ID | `cipher-` prefix/SDK decrypt config | Encryption setup |
| New content fails to parse | Invalid schema/charset/YAML | Config validator |
| Runtime field unchanged | Env/JVM precedence, bean cache | Spring Environment |
| History older than 30 days | MSE retention policy | ActionTrail/SLS archive |
| Cloned wrong environment | Overwrite conflict policy | Diff/source/destination |
| Enabling auth causes outage | App credentials unprepared | Phased auth rollout |
| Nacos error restarts Pods | Health indicator inside liveness | Split probes |
| Content too large | Quota/maxSize/content overhead | Product limits and instance metrics |

### 29.1. Checklist When App Fails to Load Config

1. Verify **region/MSE instance** and VPC endpoint.
2. Verify the actual **Namespace ID**, not display name.
3. Verify exact case-sensitive **Group** and **Data ID**.
4. Check imports in **`application.yml`** per SCA release.
5. Confirm the Nacos config item exists with the right content format.
6. Confirm RAM principal has **`mse:QueryNacosConfig`** in scope.
7. Check network/DNS/port/auth handshake.
8. Check listener subscription and `refreshEnabled`.
9. Check property precedence (env/CLI/profile).
10. Check actual bean values/applied config revision.
11. Cross-check Logs/ARMS/SLS and timestamp of last successful update.
12. On production failure, execute the rollback and escalation runbook.

**Never grant `AliyunMSEFullAccess` to a Pod** to test permissions, as a compromised Pod could rewrite all configurations.

## 30. Runbook: Bad Config Pushed to Production

### 30.1. Scenario

An operator changes **`checkout.payment-timeout-ms` from 2500 → 100**, causing 40% of checkout requests to time out. Nacos reports release succeeded, yet a few Pods still hold the old value.

### 30.2. Response Sequence

1. **Freeze changes** on the affected Namespace/Group/Data ID.
2. Inspect revision/operator/timestamp and diff.
3. Check p95/p99, 5xx, retry rates, and business metrics.
4. Contain retry storms/circuit breakers per runbook.
5. If in canary, click **Stop Canary Release**.
6. If already Full Release, open **MSE Config Versions**, select the prior revision, and Roll Back with approval.
7. Query **Listening information** to verify applied revisions across Pods.
8. If payments entered unknown states, reconcile with provider/ledger; never mark success automatically.
9. Monitor SLOs until stable and confirm zero drift remains.
10. Save ticket/audit metadata; add schema lower bounds to prevent recurrence.

### 30.3. When Console Rollback Is Unavailable

This can happen if history exceeds 30 days, permissions are lacking, the control plane is impaired, or batch changes conflict. Use desired configuration from Git or approved encrypted backups via a scoped pipeline. **Never modify managed Nacos databases/local dumps** or hand out root permissions recklessly.

**Config rollback only fixes behavior from the moment it applies onward**—it does not undo payments, emails, or DB mutations that already happened.

## 31. Lab A: Namespace and Group Isolation

**Prerequisites:** Configured Nacos/MSE sandbox and Spring Boot sample; never use production.

### 31.1. Create Three Config Resources

| Namespace | Group | Data ID | `checkout.max-items` |
| --- | --- | --- | ---: |
| dev-id | ORDER_PLATFORM | order-service.yaml | 10 |
| staging-id | ORDER_PLATFORM | order-service.yaml | 20 |
| staging-id | PAYMENT_PLATFORM | order-service.yaml | 5 |

Namespace IDs here are **placeholders**; use the IDs issued by your engine.

### 31.2. Steps

1. Create dev/staging namespaces.
2. Create Groups/Data IDs matching the exact triples.
3. Publish the three configs with the values in the table.
4. Run `order-service` with dev Namespace ID/Group `ORDER_PLATFORM`; expect `10`.
5. Switch to staging Namespace ID, same Group; expect `20`.
6. Switch to `PAYMENT_PLATFORM` in staging namespace; expect `5`.
7. Inspect Config Listening Query for each triple.
8. Grant a read-only RAM principal access to `staging/ORDER_PLATFORM` only.
9. Using that account, try updating the Data ID; expect **AccessDenied** with proper client auth/policy.
10. Try reading a config outside scope; expect denied without content leakage.
11. Record results, delete test configs, and revoke credentials.

### 31.3. Verification Sheet Template

| Check | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| dev / ORDER_PLATFORM | max-items=10 | ... | ... |
| staging / ORDER_PLATFORM | max-items=20 | ... | ... |
| staging / PAYMENT_PLATFORM | max-items=5 | ... | ... |
| Wrong namespace/group | Does not read wrong item | ... | ... |
| Read-only role publish | Denied | ... | ... |
| QA role read prod | Denied | ... | ... |

Do not fill in empirical measurements without actually running the service.

## 32. Lab B: `spring.config.import` and Refresh

### 32.1. Objectives

Load configuration via SCA 2025.x, verify **publish → listener → bean applied**, and distinguish required vs. optional imports.

### 32.2. Procedure

1. Use Maven BOM SCA 2025.0.0.0/Spring Boot 3.5.0 and the Nacos Config starter.
2. Create sandbox Data ID `order-service.yaml` with `max-items=20`.
3. Configure **`spring.config.import`** per Section 10 using real endpoint/Namespace ID.
4. Start the app and read `max-items` via the internal endpoint.
5. Publish `max-items=25`.
6. Use MSE **Listening Query** to confirm the client received the new revision.
7. Re-query the endpoint and record value/propagation time.
8. If still `20`, inspect bean refresh/Environment/config precedence.
9. Test a non-critical Data ID with **`refreshEnabled=false`**.
10. Test a missing optional Data ID in sandbox and observe fallback.
11. Test a missing required Data ID and record startup behavior.
12. Roll back the revision and confirm applied config.
13. Clean up test Data IDs/app, verifying logs hold no secrets.

### 32.3. Post-Lab Questions

- Why must Group and Namespace both match?
- How does publish success differ from listener success and application behavioral success?
- When is `@RefreshScope` needed vs. a restart?
- Why can `optional:nacos` be dangerous for payment/security policies?
- Why should Nacos health not be placed in Kubernetes liveness?

## 33. Lab C: MSE IP/Tag Canary and Rollback

**Objective:** Release a `max-items` change to a subset of Pods first, then expand or roll back.

### 33.1. Prerequisites

- MSE Nacos sandbox engine and edition supporting canary.
- At least two apps/Pods subscribed to the same Data ID.
- If using tag canary, confirm **MSE engine ≥ 2.2.3.3**, tag-capable Nacos client, and matching tag injection method.
- An internal endpoint/metric showing applied revision without leaking secrets.
- Defined SLO/owner and rollback plan.

### 33.2. Steps

1. Create Data ID `order-service.yaml`, Group `ORDER_PLATFORM`, sandbox Namespace.
2. Publish `checkout.max-items = 20` as baseline.
3. In MSE **Edit Configuration**, pick IP-based or Tag-based Canary Release.
4. For tags, inject **`nacos.config.gray.label=checkout-canary`** into the Nacos client per SDK/version.
5. Open **Listening Query** to verify the tag actually appears on the subscriber.
6. Diff current official content against canary revision `max-items=25`.
7. Publish canary, recording ID/time/reviewer.
8. Query listeners to confirm **only the canary cohort** received the new revision.
9. Send test requests to that cohort; watch p95/errors and business constraints.
10. If errors occur, click **Stop Canary Release** and confirm the app reverts to baseline.
11. If passing, click **Full Release** and monitor all subscribers.
12. Record the new revision, config diff, and decision in the change ticket.
13. Clean up sandbox and revoke temporary permissions.

### 33.3. Negative Tests

- Pod outside cohort receives canary revision → **FAIL**.
- Listener receives update yet bean keeps old value → **Application application FAIL**.
- Applied version matches yet business errors rise → **Business FAIL**.
- Pod disappears and recreates with a new IP breaking IP canary → evaluate switching to tag-based canary.
- Unauthorized user still able to publish → **Security FAIL**.

### 33.4. Measurement Sheet Template

| Phase | Expected listeners | Applied revision | p95 | Error rate | Conclusion |
| --- | --- | --- | --- | --- | --- |
| Baseline | ... | ... | ... | ... | ... |
| Canary | ... | ... | ... | ... | ... |
| Full release | ... | ... | ... | ... | ... |
| Rollback (if any) | ... | ... | ... | ... | ... |

## 34. Case Study: Checkout Configuration on ACK and MSE

### 34.1. Context

A simulated e-commerce platform runs:
- **`order-service`** Spring Boot/SCA across 8 ACK Pods.
- **`payment-service`** across 4 Pods, calling PSP with idempotency keys.
- **MSE Nacos** as configuration center.
- **RDS/PolarDB** storing orders/payment attempts.
- **ApsaraMQ for RocketMQ** sending order events.
- **ARMS/SLS/ActionTrail** recording metrics, traces, and config change events.
- During a flash sale, the Order team wants to raise **`max-items` 20→25** and payment timeout **2500→3500 ms**.

Numbers are **illustrative**, not Alibaba Cloud limits.

### 34.2. Architecture

~~~mermaid
flowchart TD
    PR["Pull request changing config"] --> VALID["YAML/schema/secret scan"]
    VALID --> APPROVE["Owner + SRE/Security approve"]
    APPROVE --> MSE["MSE Nacos Namespace/Group/Data ID"]
    MSE -. "Canary config revision" .-> CANARY["ACK order Pods tagged checkout-canary"]
    MSE -. "Stable config" .-> STABLE["ACK order Pods stable"]
    CANARY --> PAY["payment-service"]
    STABLE --> PAY
    PAY --> DB["RDS/PolarDB"]
    OBS["ARMS + SLS metrics/traces"] -. "SLO, errors, applied revisions" .-> CANARY
    OBS -. "SLO, errors, applied revisions" .-> STABLE
    AT["ActionTrail config audit"] -. "Update events" .-> MSE
~~~

### 34.3. Configuration and Permission Choices

| Component | Example | Policy |
| --- | --- | --- |
| Namespace | MSE-issued ID for prod | Logical isolation |
| Group | ORDER_PLATFORM | Order owner group |
| Data ID | order-service.yaml | Versioned config item |
| Canary tag | checkout-canary | Subset receiving new revision |
| App principal | order-config-reader | Scoped `mse:QueryNacosConfig` |
| CI principal | order-config-publisher | Scoped `mse:UpdateNacosConfig` |
| Secrets | KMS/Secret Manager | No plaintext in YAML |
| Audit | ActionTrail/SLS | Retention per policy |

### 34.4. Why Split Into Two Changes?

Changing `max-items` and payment timeout simultaneously makes it hard to identify which change caused a checkout latency regression. Splitting into two change requests gives:
- Separate PRs/approvals.
- Separate canary scopes.
- Clear SLOs and rollbacks.
- Deployment ordering reducing coupling.
- Evidence that each change was verified independently.

### 34.5. Execution Sequence

1. Verify old file and active version.
2. Validate `max-items=25` against contracts and run staging API/load tests.
3. Canary `max-items` to a few Pods; inspect listeners.
4. Compare p95/errors with the stable cohort.
5. Full release `max-items` if SLOs hold.
6. Open a separate PR for payment timeout with Payment/SRE reviewers.
7. Test payment fallbacks and idempotency under longer timeouts.
8. Canary payment config, monitoring duplicate charge/retry rates.
9. On errors, roll back by Data ID/revision.
10. Reconcile any affected **`UNKNOWN/PENDING`** payment states.
11. Archive ActionTrail/change tickets and summarize findings.

### 34.6. Acceptance Criteria

- Zero Pods received configs from another environment.
- Apps reflect exact applied revisions backed by listener evidence.
- Zero secrets leaked in Console exports/logs.
- Zero broken business effects like duplicate charges.
- Error/latency SLOs and DB load remain within thresholds.
- Rollback tested and proven working.
- MSE actual state matches Git desired state post-release.

## 35. Costs and Operational Choices

Open-source Nacos does not mean a cloud microservice config platform is free.

| Cost | Example |
| --- | --- |
| MSE Nacos instance | Edition/SKU/capacity/HA |
| Compute hosting | ECS/ACK/SAE resources |
| Networking | VPC, transfer, and cross-region links if any |
| Audit | ActionTrail trails, SLS ingestion/retention |
| Observability | ARMS/CloudMonitor and metrics storage |
| Encryption | KMS keys/requests, Secrets Manager |
| DR | Standby region, export/import/sync, and drills |
| Operations | Security patches, release workflows, on-call |

### 35.1. Estimation Model

\[
C_{\text{TCO}}\approx C_{\text{MSE}}+
C_{\text{compute}}+C_{\text{network}}+
C_{\text{audit}}+C_{\text{KMS}}+
C_{\text{DR}}+C_{\text{operations}}
\]

This is solely a cost-grouping framework, not an official price list or billing formula. Check the Pricing/Billing Console for real region/SKU rates.

### 35.2. Ways to Save

- Avoid creating excessive tiny Data IDs or ownerless namespaces.
- Never use Nacos as a large data store.
- Do not run two configuration centers doing the same job without justification.
- Cap logs/traces retention per compliance needs.
- Clean up expired namespaces, canary revisions, and sandbox configs.
- Choose managed Nacos when self-hosted operational TCO is higher.
- Never weaken security/HA to save cost without evaluating risk.
- Attach owners/tags and billing alarms to instances/compute/KMS/SLS.

## 36. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Nacos Config and Naming are the same" | Config distributes content; Naming stores service instance info |
| "Data ID alone is unique" | Must consider Namespace + Group + Data ID |
| "Group is a firewall" | Logical grouping only; RAM/VPC/auth are still required |
| "Spring profile `prod` auto-selects Nacos `prod`" | Namespace ID must be configured explicitly |
| "Custom Namespace uses display name" | Must use the **Namespace ID** |
| "MSE auth is always enabled out of the box" | Check `ConfigAuthEnabled` per engine/edition |
| "App Pods need publish permissions" | Runtime normally needs only `QueryNacosConfig` |
| "Nacos Config encrypts every value automatically" | Stored in plaintext unless encryption is enabled |
| "`spring.config.import` works the same in every old SCA" | Differs by train; 2025.1 drops Nacos Bootstrap |
| "`optional:nacos` is always safe" | Can leave prod running without mandatory policies |
| "Publish succeeded = app applied" | Requires listeners and app-level validation |
| "Refresh updates all beans" | Lifecycle/binding/consumers have conditions |
| "Multiple Data IDs update atomically cluster-wide" | No such guarantee exists |
| "IP canary always works on ACK" | Pod IPs change on reschedule; consider tag canary |
| "Kubernetes Pod label equals Nacos tag" | Tags must be injected per Nacos client |
| "Full release needs no further checks" | Verify applied revisions and SLOs across the entire cohort |
| "Config rollback is database rollback" | Past side effects still require reconciliation |
| "MSE keeps history forever" | Docs state 30 days; use an independent audit store |
| "Nacos client local dump is source of truth" | It is a cache/failover artifact; do not hand-edit |
| "Putting HealthIndicator in liveness is helpful" | Can trigger cascading restarts |
| "Cloning staging→prod is safe" | Can copy mock endpoints/secrets/conflicting values |
| "Self-hosted is always cheaper than managed" | Compare total cost of ownership |

## 37. Production Operations Checklist

- [ ] Documented Namespace/Group/Data ID map and owners per resource.
- [ ] Every app configures the **actual Namespace ID**, not profile auto-mapping.
- [ ] Nacos Config and Discovery namespaces checked separately if both are used.
- [ ] Verified SCA/Boot/Cloud release train and Nacos engine/client versions.
- [ ] On SCA 2025.1, using **`spring.config.import`**, not legacy `bootstrap.yml`.
- [ ] Separated required vs. optional imports by business criticality.
- [ ] Tested ConfigData precedence and profile/env overrides.
- [ ] Added schema/type/range validation and secret scanning pre-publish.
- [ ] Tested runtime code and bean refresh on the exact target version.
- [ ] Avoided assuming multi-Data-ID or multi-Pod atomic refreshes.
- [ ] Critical configs carry `policyVersion` and rollback/reconciliation plans.
- [ ] Client auth enabled properly; runtime holds only **`mse:QueryNacosConfig`**.
- [ ] CI publisher holds scoped **`mse:UpdateNacosConfig`** with approvals.
- [ ] Zero root/FullAccess grants given to runtime Pods.
- [ ] MSE Nacos uses private VPC connectivity and TLS where supported.
- [ ] Secrets managed via KMS/Secrets Manager, absent from logs/Git.
- [ ] Verified encryption edition and `cipher-` Data ID naming if enabled.
- [ ] Change requests, PRs, reviewers, owners, diffs, and audits enforced.
- [ ] High-risk changes require canary and SLO gates.
- [ ] MSE IP/tag canary verified against engine/client compatibility.
- [ ] Listener queries and app-level applied revision metrics active.
- [ ] Rollback tested in sandbox, distinct from business compensation.
- [ ] History and audit pipeline exceed 30-day retention if policy requires.
- [ ] Drift checks compare Git desired state vs. MSE actual state.
- [ ] Runbooks ready for Nacos outages, refresh failures, permission errors, bad configs.
- [ ] Transient Nacos failures excluded from Kubernetes liveness probes.
- [ ] DR/region plans and cross-region config synchronization tested.
- [ ] Config storage sizes/quotas and MSE billing monitored.
- [ ] Sandbox namespaces/revisions/tags cleaned up on completion.

## 38. Review Questions

1. How does Nacos Config differ from Nacos Naming?
2. Why is Data ID insufficient to identify a configuration uniquely?
3. When should you separate MSE instances instead of sharing Namespaces?
4. How does Namespace ID differ from display name and Spring profile?
5. If Group is wrong while Data ID is right, can an app read the wrong config?
6. Why does SCA 2025.1 not use `bootstrap.yml` to connect to Nacos Config?
7. How do required imports and optional imports differ in failure policy?
8. Why does listener push success not guarantee business config application?
9. Should changing a DB URL use dynamic refresh like a feature flag?
10. How does IP canary on ACK differ from tag canary?
11. What engine/client versions does tag canary require?
12. Why is configuration canary different from traffic-routing canary?
13. Is 30-day config history sufficient for a one-year audit requirement?
14. Does rolling back config reverse payments that already executed?
15. Should runtime Pods hold `QueryNacosConfig` or `UpdateNacosConfig`?
16. Why does encryption at rest not replace secret rotation and least privilege?
17. How do MSE Console publish success and applied revision differ?
18. Describe a GitOps + canary + rollback workflow for a prod Data ID.
19. What should you inspect if some Pods retain an old config?
20. Why avoid placing Nacos HealthIndicator inside default liveness probes?

## 39. Official Documentation and Conclusion

### 39.1. Spring Cloud Alibaba and Nacos

1. [Spring Cloud Alibaba — Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — Namespace/Group, `spring.config.import`, and health checks.
2. [Spring Cloud Alibaba — Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — Nacos starter and breaking changes.
3. [Spring Cloud Alibaba — Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — Boot/Cloud/SCA compatibility.
4. [Nacos — Configuration Overview](https://nacos.io/en/docs/next/manual/user/config/overview/) — Namespace/Group/Data ID.
5. [Nacos — Publish, Query and Listen](https://nacos.io/en/docs/next/manual/user/config/publish-query-listen/) — configuration lifecycle.
6. [Nacos — Java SDK Usage](https://nacos.io/en/docs/next/manual/user/java-sdk/usage/) — get, subscribe, CAS.
7. [Nacos — Operations and Troubleshooting](https://nacos.io/en/docs/next/manual/user/config/ops-and-troubleshooting/) — capacity, caching, history, rollback.

### 39.2. MSE Nacos, Security, and Auditing

8. [MSE — Configuration management](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations/) — overview, canary, history.
9. [MSE — Create a configuration](https://www.alibabacloud.com/help/en/mse/user-guide/create-a-configuration) — Data ID/Group/Namespace.
10. [MSE — Manage configurations](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations-3) — edit/delete/listening.
11. [MSE — Synchronize configurations](https://www.alibabacloud.com/help/en/mse/user-guide/synchronize-configurations) — clone/export/import.
12. [MSE — Configure a canary release](https://www.alibabacloud.com/help/en/mse/user-guide/configure-canary-release) — IP/tag canary.
13. [MSE — View historical versions](https://www.alibabacloud.com/help/en/mse/user-guide/view-historical-configurations) — 30-day history/rollback.
14. [MSE — Compare configuration content](https://www.alibabacloud.com/help/en/mse/user-guide/comparison-of-configuration-contents) — diff current/historical versions.
15. [MSE — Nacos authentication](https://www.alibabacloud.com/help/en/mse/user-guide/mse-nacos-authentication-authentication) — console and client auth.
16. [MSE — Nacos client authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) — credentials.
17. [MSE — Fine-grained config authorization](https://www.alibabacloud.com/help/en/mse/user-guide/fine-grained-authorization-in-configuration-centers) — Query/Update actions.
18. [MSE — Nacos permission management](https://www.alibabacloud.com/help/en/mse/user-guide/nacos-permission-management/) — auth/encryption support.
19. [MSE — Configuration encryption/KMS](https://www.alibabacloud.com/help/en/mse/user-guide/create-and-use-encrypted-configurations) — KMS, `cipher-` Data ID, supported editions.
20. [MSE — ActionTrail for config change notifications](https://www.alibabacloud.com/help/en/mse/use-cases/implementation-of-nacos-configuration-change-notification-based-on-actiontrail) — ActionTrail→SLS alerts.
21. [MSE — Feature release record](https://www.alibabacloud.com/help/en/mse/product-overview/feature-release-record) — features by version.
22. [Nacos — Console Manual](https://nacos.io/en/docs/next/manual/admin/console/) — publish/compare/rollback in Console.

**Version Note:** Limits, SDKs, and canary/auth/encryption capabilities vary by MSE region, edition, Nacos engine/client, and SCA release train. Never apply thresholds from Nacos 3.3 open-source docs to every MSE managed instance without checking product-specific limits.

### 39.3. Conclusion

**Nacos Config is a place to manage and distribute centralized configuration, not a mechanism that guarantees every change is safe automatically.** In Spring Cloud Alibaba, applications use **`spring.config.import`** to fetch Data IDs keyed by **Namespace ID + Group + Data ID**; those logical boundaries do not replace **RAM/`ConfigAuthEnabled`, VPC/TLS, or KMS/Secrets Manager**. On Alibaba Cloud, **MSE managed Nacos** adds Console management, listener queries, diffs, IP/tag canarying, history, and rollbacks.

Every production change must be treated like **a software release**: with an owner, review/validation, staging, measurable canary, verified **applied revision** on apps, SLO gates, and a rollback plan. If a bad config already triggered payments, emails, or database edits, rolling back the config alone **does not undo side effects**—reconciliation is still needed. When pairing a disciplined Namespace–Group–Data ID model with controlled refreshes and lifecycle governance, Spring Boot on ECS/ACK/SAE operates safely, scalably, observably, and cost-effectively.
