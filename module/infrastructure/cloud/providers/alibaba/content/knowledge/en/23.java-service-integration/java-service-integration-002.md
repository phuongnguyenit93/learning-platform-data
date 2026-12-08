# Configuring Spring Boot by Environment and Cloud Account on Alibaba Cloud

## 1. Context and goals

An online learning platform uses Spring Boot to manage courses, orders, and media files. Developers run the application on local laptops, QA tests in dev/staging, and production deploys to **Elastic Compute Service (ECS)** or **Container Service for Kubernetes (ACK)** on Alibaba Cloud. The application uses **ApsaraDB RDS**, **Object Storage Service (OSS)**, **ApsaraMQ for RocketMQ**, **Microservices Engine (MSE)**, and management APIs.

Core requirement: **one JAR/container image runs across multiple environments and cloud accounts without modifying source code, without storing access keys in the repository, and without accidentally calling production resources from dev**.

The lesson **"Configuring Spring Boot by Environment and Cloud Account"** belongs to the **Service Integration in Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The content connects with account architecture, RAM, VPC, ECS, OSS, databases, containers, serverless, events, security, scaling, observability, and cost.

### 1.1. Learning outcomes

After this lesson, learners can:

1. Distinguish **Spring profile, Alibaba Cloud account, region, VPC, runtime identity, and resource identity**.
2. Design **build once, deploy many**: same artifact, environment-specific config.
3. Understand the precedence order of **Spring Boot externalized configuration**, profile-specific files, env vars, config imports, and command-line overrides.
4. Use **@ConfigurationProperties** and Bean Validation to validate cloud configuration fail-fast.
5. Use **ECS instance RAM Role, ACK RRSA/OIDC, STS**, and Credentials providers without hardcoding AccessKeys.
6. Configure RDS/JDBC, OSS, RocketMQ, and MSE Nacos per account/region/VPC.
7. Manage **KMS Secrets Manager**, Kubernetes Secrets, ConfigMaps, and config trees with lifecycle/rotation.
8. Deploy Spring Boot to ECS/ACK/Function Compute appropriately and verify readiness/liveness.
9. Design configurations for multi-account setups, cross-account roles, disaster recovery, and environment promotion.
10. Protect Actuator, logs, and metrics, and prevent leaking secrets/PII.
11. Test both positive and negative cases and diagnose misconfigurations before production.
12. Budget for RDS pools, cross-region egress, OSS/MQ, retries, and observability.

### 1.2. Versions and scope

- Examples prioritize **Spring Boot 3.5.x** on **Java 17+**. For Spring Boot 4.x or other Spring Cloud Alibaba versions, check the compatibility matrix at deployment time.
- **Spring Cloud Alibaba 2025.1.x** requires **spring.config.import** when connecting to Nacos Config; the legacy **bootstrap.yml** mechanism is no longer supported in this release line.
- **Alibaba Cloud Java SDK V2.0 Credentials tool** supports ECS instance roles and ACK RRSA/OIDC; data-plane OSS/MQ/JDBC have their own clients and permissions.
- No production account, region, ARN, endpoint, or secret is assumed. Examples use dummy names and must be replaced per sandbox.
- Some manifests are reference skeletons; they require valid infrastructure, images, RAM policies, Secrets, and versions to run.

## 2. Separating application environment from cloud account and region

| Axis | Examples | What it governs |
|---|---|---|
| Spring profile | local, dev, staging, prod | Feature flags, logging, timeouts, mock/real adapters |
| Alibaba Cloud account | sandbox, nonprod, prod | Billing, quotas, RAM/resource boundaries |
| Region | cn-hangzhou, ap-southeast-1 | Data residency, availability, endpoints |
| VPC/vSwitch | dev-vpc, prod-vpc | Routing, private RDS/OSS/MQ access |
| Runtime principal | ECS RAM Role, ACK RRSA, STS | Alibaba Cloud OpenAPI permissions |
| Resource identity | RDS instance ID, OSS bucket, MQ topic | Where data is read/written |
| Build artifact | JAR checksum/image digest | Running code version |
| Config revision | Git SHA, ConfigMap revision, Nacos DataId | Deployed configuration version |

**Spring profile `prod` does not prove the app is using the prod account.** A laptop can run with profile `prod` while default credentials still belong to the `dev` account; conversely, a staging pod might accidentally have the production RAM role attached. Verify **both config and identity/network** before allowing side effects.

### 2.1. Build-once, deploy-many architecture

~~~mermaid
flowchart TD
  SOURCE["Git: code + nonsecret defaults"] --> CI["CI build immutable JAR/image"]
  CI --> D["Dev deployment"]
  CI --> S["Staging deployment"]
  CI --> P["Production deployment"]
  D --> DI["Profile dev + role dev\nVPC/RDS/OSS/MQ dev"]
  S --> SI["Profile staging + role stage\nVPC/RDS/OSS/MQ stage"]
  P --> PI["Profile prod + role prod\nPrivate VPC/RDS/OSS/MQ"]
  PI --> KMS["KMS Secret Manager"]
  PI --> OBS["SLS/ARMS/CloudMonitor"]
~~~

### 2.2. Property classification

| Group | Examples | Where stored |
|---|---|---|
| Defaults | app name, HTTP port, health policy | `application.yml` in Git |
| Environment | service endpoint, region, RDS hostname, OSS bucket | Access-controlled ConfigMap/env/Nacos |
| Runtime identity | RAM Role, OIDC ServiceAccount | ECS/ACK/FC infrastructure/IAM |
| Secrets | RDS password, MQ ACL credentials | KMS/Secrets Manager/controlled secret volume |
| Build versions | JDK, SDK, Boot version | Maven BOM/container image |
| Dynamic toggles | Feature flag, throttling policy | Nacos/ConfigMap with change approval |
| Observability | Metric namespace, log sampling | Per-environment config |
| Resource protection | Allowed account/region/bucket/topic | IaC + startup checks + RAM/ACL |

Even though an internal RDS hostname or VPC ID is not a password, it is still **sensitive metadata**; do not expose it in public logs, issue trackers, or client HTTP responses.

## 3. Spring Boot externalized configuration

Spring Boot 3.5 lets the same code consume multiple sources: packaged `application.yml`, profile-specific YAML, external files, operating-system environment variables, Java system properties, command-line arguments, test properties, and **spring.config.import**.

### 3.1. General precedence order

For common property sources, priority increases in this order:

1. Application default properties set on `SpringApplication`.
2. `@PropertySource` (loaded during context refresh, which may be too late for logging/main).
3. **Config Data**: packaged application files, packaged profile files, external application files, external profile files.
4. `RandomValuePropertySource`.
5. **Operating-system environment variables**.
6. **Java system properties**.
7. JNDI/Servlet sources if present.
8. `SPRING_APPLICATION_JSON`.
9. **Command-line args**.
10. Test-level property sources and devtools settings in their respective contexts.

**Later sources typically override earlier ones.** There are additional nuances regarding **config location groups**, profile/import ordering, and extra sources; read the docs and test when combining multiple sources rather than assuming each YAML file is an isolated environment.

### 3.2. Override rules

~~~yaml
# application.yml - defaults
spring:
  application:
    name: course-service
server:
  port: 8080
app:
  integration:
    mode: mock
  cloud:
    region: cn-hangzhou
~~~

~~~yaml
# application-prod.yml - environment config
app:
  integration:
    mode: real
  cloud:
    region: ap-southeast-1
~~~

When **SPRING_PROFILES_ACTIVE=prod**, the prod profile applies the values above. If the deployment passes **APP_CLOUD_REGION=ap-southeast-5**, the env var overrides the region. This **does not change the account/permissions** of SDK credentials and can create a region mismatch with RDS/OSS.

### 3.3. Relaxed binding for environment variables

Spring Boot normalizes property names by: **replacing dots with underscores, removing hyphens, and converting to uppercase**.

| Canonical property | Environment variable |
|---|---|
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |
| `server.port` | `SERVER_PORT` |
| `spring.datasource.url` | `SPRING_DATASOURCE_URL` |
| `app.cloud.region` | `APP_CLOUD_REGION` |
| `app.cloud.region-id` | `APP_CLOUD_REGIONID` |
| `app.oss.bucket-name` | `APP_OSS_BUCKETNAME` |
| `management.server.port` | `MANAGEMENT_SERVER_PORT` |

Do not assume `app.cloud.region-id` reads **APP_CLOUD_REGION_ID**: the canonical name is **APP_CLOUD_REGIONID**. Nested maps/lists have additional relaxed binding rules; verify them with tests.

### 3.4. Profiles and config import

Spring Boot automatically loads **application-{profile}.yml** when a profile is active. You can use **spring.config.import** to load files or directories such as **configtree:/etc/config/**. For Nacos 2025.1.x, use the **nacos:** scheme supported by the starter.

**Do not** use profiles to carry full AccessKeys or bucket secrets; let the **credentials provider and secret store** supply them at runtime.

## 4. Structure of `application.yml` and profile-specific files

### 4.1. Recommended source layout

~~~text
src/main/resources/
  application.yml
  application-local.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml
src/test/resources/
  application-test.yml
deployment/
  dev/       # GitOps/ConfigMap, managed separately
  staging/
  prod/
~~~

This is a **reference layout**, not files generated by a worker. Organizations with strict security policies may package only defaults in the JAR while keeping all endpoints/buckets/topics in separate GitOps manifests with proper access control.

### 4.2. Shared `application.yml`: no secrets

~~~yaml
spring:
  application:
    name: learning-course-service
  profiles:
    default: local

server:
  port: 8080
  shutdown: graceful

management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info

app:
  cloud:
    region: UNCONFIGURED
    account-alias: UNCONFIGURED
  oss:
    enabled: false
    bucket: UNCONFIGURED
  events:
    enabled: false
    topic: UNCONFIGURED
  clients:
    connect-timeout: 3s
    read-timeout: 10s
~~~

**Do not expose Actuator `env`/`configprops` publicly**, even with `show-values: never`; metadata like property names and structure can still leak. The `prometheus` endpoint only appears when the registry dependency is added; do not list it by default if metrics are not configured.

### 4.3. `application-local.yml`: mock and isolated

~~~yaml
app:
  cloud:
    region: local
    account-alias: local-only
  oss:
    enabled: false
  events:
    enabled: false

spring:
  datasource:
    url: jdbc:h2:mem:localdb;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password: ""

logging:
  level:
    root: INFO
    com.example.learning: DEBUG
~~~

The H2 example requires the corresponding test/runtime dependency. H2 does not have full MySQL semantics; for transactions, indexes, JSON, and locking, use **Testcontainers MySQL** or a sandbox RDS rather than concluding production works based solely on H2.

### 4.4. Dev and staging: real adapters, nonprod identity

~~~yaml
# application-dev.yml
app:
  cloud:
    region: cn-hangzhou
    account-alias: account-dev
  oss:
    enabled: true
    bucket: learning-media-dev-example
  events:
    enabled: true
    topic: learning.dev.course-events
  clients:
    connect-timeout: 2s
    read-timeout: 5s
logging:
  level:
    root: INFO
~~~

~~~yaml
# application-staging.yml
app:
  cloud:
    region: ap-southeast-1
    account-alias: account-staging
  oss:
    enabled: true
    bucket: learning-media-stage-example
  events:
    enabled: true
    topic: learning.stage.course-events
  clients:
    connect-timeout: 3s
    read-timeout: 8s
~~~

These buckets/topics are **hypothetical**, not claimed to exist. Staging RAM/ACL/DB permissions are isolated from production; never share real production data to save cost.

### 4.5. `application-prod.yml`: production policy

~~~yaml
# application-prod.yml
app:
  cloud:
    region: ap-southeast-1
    account-alias: account-prod
  oss:
    enabled: true
    bucket: learning-media-prod-example
  events:
    enabled: true
    topic: learning.prod.course-events
  clients:
    connect-timeout: 3s
    read-timeout: 10s

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

logging:
  level:
    root: INFO
    org.springframework.security: WARN
~~~

Forbid local/mock profiles in production via **deployment policy/startup validation**, because a developer-friendly local default is not a strong enough control for production.

### 4.6. Configuring JDBC via environment

Do not write passwords in YAML. Spring Boot datasource auto-configuration can accept these environment variables:

~~~text
SPRING_DATASOURCE_URL=jdbc:mysql://private-rds-host:3306/learning?sslMode=VERIFY_IDENTITY
SPRING_DATASOURCE_USERNAME=<value-from-secret>
SPRING_DATASOURCE_PASSWORD=<value-from-secret>
SPRING_PROFILES_ACTIVE=staging
~~~

These are **variable name examples, not shell commands**: `<value-from-secret>` must be supplied by a secret injector. Only use TLS `VERIFY_IDENTITY` when the certificate and hostname are valid; if using a private CA, configure the truststore per MySQL driver instructions. Passing passwords via env vars can expose them to anyone able to read the process/pod spec; see the configtree and KMS sections to reduce exposure.

## 5. `@ConfigurationProperties` and fail-fast validation

### 5.1. Configuration as a typed contract

Use a record with Bean Validation on Java 17:

~~~java
package com.example.learning.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import java.time.Duration;

@Validated
@ConfigurationProperties(prefix = "app")
public record ApplicationCloudProperties(
    @Valid @NotNull Cloud cloud,
    @Valid @NotNull Oss oss,
    @Valid @NotNull Events events,
    @Valid @NotNull Clients clients) {

    public record Cloud(
        @NotBlank String region,
        @NotBlank String accountAlias) {}

    public record Oss(boolean enabled, String bucket) {}
    public record Events(boolean enabled, String topic) {}

    public record Clients(
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout) {}
}
~~~

Requires the **spring-boot-starter-validation** dependency and Jakarta Validation matching Spring Boot 3.x. Record constructor binding is supported in Spring Boot 3.5. **@NotBlank** only ensures the field is non-empty; it does not verify that the AWS/Alibaba Cloud resource actually exists.

### 5.2. Registration and injection

~~~java
package com.example.learning;

import com.example.learning.config.ApplicationCloudProperties;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(ApplicationCloudProperties.class)
public class LearningApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningApplication.class, args);
    }
}
~~~

~~~java
package com.example.learning.service;

import com.example.learning.config.ApplicationCloudProperties;
import org.springframework.stereotype.Service;

@Service
public class DeploymentInfoService {
    private final ApplicationCloudProperties config;

    public DeploymentInfoService(ApplicationCloudProperties config) {
        this.config = config;
    }

    public String region() {
        return config.cloud().region();
    }
}
~~~

Do not serialize the entire config record to a public REST endpoint. In production, VPC/endpoint metadata can be sensitive even without passwords.

### 5.3. Cross-property startup checks

When real cloud integration is enabled:

1. Region must not be `UNCONFIGURED`/`local`.
2. Account alias must be valid and match deployment inventory; however, **an alias does not prove cloud principal**.
3. OSS enabled → bucket matches expected format and environment allowlist.
4. Event messaging enabled → topic namespace is valid; never publish from dev to prod.
5. Required datasource → URL matches VPC/RDS, username/password come from a real secret provider.
6. Timeouts and connection pools fall within SLO bounds.
7. Production profile does not use mock adapters.
8. SDK clients receive the right region/endpoints and workload role.

Use **custom Bean Validation** or an `ApplicationRunner` validator that only reads state and never creates resources during preflight. Run a read-only `Describe` API identity check if needed, with a timeout and least privilege; never print credentials.

### 5.4. Conditional activation of mock/real adapters

~~~java
@Configuration
class MediaIntegrationConfiguration {
    @Bean
    @ConditionalOnProperty(prefix = "app.oss",
        name = "enabled", havingValue = "false", matchIfMissing = true)
    MediaStore mockMediaStore() {
        return new InMemoryMediaStore();
    }

    @Bean
    @ConditionalOnProperty(prefix = "app.oss",
        name = "enabled", havingValue = "true")
    MediaStore cloudMediaStore(OssClientAdapter adapter) {
        return adapter;
    }
}
~~~

This is only an **excerpt**: interfaces/imports/adapter implementations are omitted. A production startup guard should forbid mock mode if the deployment is expected to use real OSS, preventing a typo from making uploads "succeed" only inside a Pod's memory.

## 6. Separating application configuration and cloud identity

~~~mermaid
flowchart LR
  CONFIG["Spring Config\nregion/endpoint/bucket/topic"] --> APP["Spring Boot adapters"]
  ROLE["ECS Role / ACK RRSA\nTemporary STS credentials"] --> SDK["Alibaba OpenAPI SDK V2"]
  APP --> SDK
  SDK --> API["Alibaba Cloud management APIs"]
  APP --> RDS["RDS JDBC\nSQL account/secret"]
  APP --> OSS["OSS product SDK\nBucket policies"]
  APP --> MQ["RocketMQ gRPC\nACL and topic"]
~~~

Configuration can fail in two independent ways:

- **Right config, wrong permissions:** region/bucket match, but the RAM role lacks permissions or the MQ ACL rejects the client.
- **Right permissions, wrong config:** the role has broad permissions in the production account, while a staging profile has one misconfigured bucket name, leading to cross-environment data leakage.

**Do not fix this by granting FullAccess**; verify identity, endpoint, and resource scope. SDK OpenAPI credentials, SQL database users, RocketMQ client ACLs, and Kubernetes RBAC are distinct permission planes.

## 7. Alibaba Cloud Credentials Provider and Spring Boot

### 7.1. Choosing identity by runtime

| Runtime | Credential source | Owner |
|---|---|---|
| Local | Approved STS/profile or mock | Developer/IAM |
| ECS | **Instance RAM Role**, IMDSv2 metadata | Platform/IAM |
| ACK | **RRSA/OIDC** per ServiceAccount | Cluster platform/IAM |
| Function Compute | Execution role, runtime STS | FC/Platform |
| Cross-account | AssumeRole with trust policy, ExternalId if required | Both account owners |
| CI/CD | Federated identity or short-lived STS | DevOps/Security |
| RocketMQ message client | Separate ACL per instance/protocol | Messaging owner |
| RDS SQL | Database user, credential manager | DBA |

**Never use a root AccessKey** in Spring Boot. If local work requires real credentials, use an approved profile or short-lived STS; never commit secrets to `application.yml` or Docker images.

### 7.2. Default credential chain for SDK V2

Per Alibaba Cloud's Credentials for Java documentation (2026), the provider chain searches **Java system properties, OS env, OIDC role, shared profile/config, ECS RAM role metadata, and CredentialsURI** in the order defined by the installed version. If **ALIBABA_CLOUD_ACCESS_KEY_ID/ALIBABA_CLOUD_ACCESS_KEY_SECRET** exist in the environment, they may take precedence over the ECS/ACK role. Always verify the **credential source**, and never print tokens.

### 7.3. Java Bean for OpenAPI client

~~~java
package com.example.learning.config;

import com.aliyun.teaopenapi.models.Config;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaOpenApiConfiguration {
    @Bean
    com.aliyun.credentials.Client credentialClient() throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    com.aliyun.ecs20140526.Client ecsClient(
            com.aliyun.credentials.Client credentials,
            ApplicationCloudProperties settings) throws Exception {
        Config sdk = new Config()
            .setCredential(credentials)
            .setRegionId(settings.cloud().region());
        return new com.aliyun.ecs20140526.Client(sdk);
    }
}
~~~

This example requires compatible versions of **com.aliyun:ecs20140526** and **credentials-java/tea-openapi**. Product SDKs can resolve endpoints from `RegionId` when supported; in production, verify the endpoint and VPC network, or configure an explicit endpoint through controlled config. **Do not use the ECS Bean** to `SELECT` data in RDS or produce RocketMQ messages.

### 7.4. Config does not replace permissions

- `RegionId`/Endpoint is the **address and region** of the API call.
- Credential provider is the **identity** signing the request.
- RAM policies are the **permissions for actions/resources**.
- VPC/SG/network is **reachability**.
- OSS bucket/DB user/RocketMQ ACL are separate **data-plane permissions**.

Successful client initialization does not prove the role has `ecs:DescribeInstances`; only a read-only sandbox call is a valid test.

## 8. Spring Boot on ECS: RAM Role and systemd

### 8.1. Credential retrieval flow

~~~mermaid
sequenceDiagram
  participant A as Spring Boot ECS
  participant C as Credentials tool
  participant M as IMDSv2
  participant API as Alibaba OpenAPI
  A->>C: Get credentials
  C->>M: Fetch RAM role session
  M-->>C: Temporary credentials
  C-->>A: Credentials provider
  A->>API: Signed DescribeInstances
  API-->>A: Response or permission denied
~~~

Avoid writing a custom IMDS crawler or saving STS tokens to plaintext files when the SDK already provides auto-refreshing providers. Disable IMDSv1 fallback where compatible, and protect metadata from SSRF and untrusted processes.

### 8.2. ECS configuration runbook

1. IAM owner creates an ECS RAM Role with the proper trust policy.
2. Grant only the exact actions needed, e.g., `ecs:DescribeInstances`.
3. Attach the role to the ECS instance in the appropriate account/environment.
4. Pass `SPRING_PROFILES_ACTIVE`, `APP_CLOUD_REGION`, and resource identifiers through the deployment mechanism.
5. Configure VPC/private DNS and product-supported HTTPS endpoints.
6. Provide RDS credentials separately via secret manager/mounted files.
7. Run the JAR as a non-root user.
8. Verify a read-only API call, private DB connection, and negative permissions.
9. Monitor STS refresh/expiration and on-call logs; never log credentials.

### 8.3. Illustrative systemd unit

~~~ini
[Unit]
Description=Learning Course Spring Boot
After=network-online.target
Wants=network-online.target

[Service]
User=courseapp
WorkingDirectory=/opt/learning
Environment=SPRING_PROFILES_ACTIVE=prod
Environment=APP_CLOUD_REGION=ap-southeast-1
Environment=APP_CLOUD_ACCOUNTALIAS=account-prod
Environment=JAVA_TOOL_OPTIONS=-XX:MaxRAMPercentage=70.0
ExecStart=/usr/bin/java -jar /opt/learning/course-service.jar
Restart=on-failure
RestartSec=10
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
~~~

This is only a **configuration example**; no real file/unit is created. `APP_CLOUD_ACCOUNTALIAS` is the env key for `app.cloud.account-alias` under relaxed binding. A systemd unit must never store AccessKeys, DB passwords, or RocketMQ ACL secrets. The OS service account should have least privilege and proper filesystem permissions.

## 9. Spring Boot on ACK: ServiceAccount, RRSA, and config injection

### 9.1. RRSA/OIDC instead of static AccessKeys

**RAM Roles for Service Accounts (RRSA)** lets a pod use a projected OIDC token mounted for its Kubernetes ServiceAccount. The Alibaba Cloud Credentials tool exchanges the OIDC token via **STS AssumeRoleWithOIDC** for temporary credentials scoped to a workload-specific RAM role. This mechanism requires **cluster/ServiceAccount/RAM trust** configured by the platform team.

~~~mermaid
flowchart LR
  POD["ACK Pod\ncourse-service"] --> TOKEN["Projected OIDC token"]
  TOKEN --> CRED["Credentials tool\noidc_role_arn"]
  CRED --> STS["STS AssumeRoleWithOIDC"]
  STS --> ROLE["Temporary RAM credentials"]
  ROLE --> ECS["ECS/OpenAPI and compatible product SDKs"]
~~~

Common variable names:

~~~text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
~~~

**Never hardcode or hand-craft OIDC tokens.** Tokens are issued/projected by Kubernetes and RRSA; the trust policy must restrict the OIDC issuer, namespace, ServiceAccount, and appropriate audience/subject claims. Never share one full-access RAM role across an entire namespace.

### 9.2. Minimal Kubernetes ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: course-service
  namespace: learning-prod
~~~

**This is not yet a complete RRSA setup.** An administrator must enable RRSA on the ACK cluster, configure OIDC trust, bind the RAM Role to the ServiceAccount per the ACK version's mechanism, and verify projected tokens/envs; never copy guessed annotations. The Deployment will reference the properly configured ServiceAccount.

### 9.3. Kubernetes RBAC differs from RAM/SQL/MQ

- Kubernetes RBAC governs API calls against Kubernetes resources.
- RAM Role/STS governs Alibaba Cloud OpenAPI permissions.
- RDS users govern SQL grants.
- OSS bucket policies/STS govern object access.
- RocketMQ instance ACLs govern publish/subscribe.
- KMS secret permissions govern which secrets can be decrypted.

Granting Kubernetes `cluster-admin` to a pod **will not fix** OSS 403 errors; it only increases security risk.

### 9.4. Multi-account configuration in a single Pod

Never mutate process-wide `ALIBABA_CLOUD_ROLE_ARN` across threads. If an application genuinely must call two accounts, use **separate providers/clients** with explicit cross-account `AssumeRole`, or split out a service gateway. Record the target account in the operation ledger, scope role trust per account/workload, and avoid wildcard policies.

## 10. Function Compute, local dev, and CI/CD

### 10.1. Function Compute

Spring Boot can run on **Function Compute** with a suitable runtime/container, using a **function execution role** and env settings. Evaluate startup/cold start, timeouts, memory, concurrent invocations, VPC ENI/network paths, RDS connection pools, and secret injection. Use the runtime STS/role instead of copying ECS metadata flows or embedding root AccessKeys.

### 10.2. Local laptop

- Default the `local` profile to mock adapters/test DBs.
- If real cloud access is needed, use a sandbox account with STS sessions or an approved shared profile.
- Never store secrets in `application-local.yml` or committed scripts.
- Never connect directly to production RDS from a developer machine.
- Use MySQL Testcontainers for transaction and charset integration tests, not just H2.
- Verify sandbox regions/endpoints against the portal/API docs.

### 10.3. CI/CD pipelines

The **build identity** does not necessarily need cloud permissions. The **deploy identity** has permissions to update the target environment's resources. The **runtime identity** has only the permissions the app needs after deployment. Separate these three roles so a runtime vulnerability cannot modify deployments or IAM.

If CI uses OIDC federation/AssumeRole, scope by repo, branch, environment, role session duration, and auditing; avoid storing long-term AKs in pipeline variables. Record **image digest, config revision, RAM role ARN, region, and approval ID** in release records—never secret values.

## 11. Multi-account and multi-region: client configuration strategy

### 11.1. Never treat account alias as authentication

Suppose the app has:

~~~yaml
app:
  cloud:
    account-alias: account-prod
    region: ap-southeast-1
~~~

This is only **application metadata**. It does not change the principal used by the Credentials tool. To enforce account boundaries, the platform configures IAM trust/resource policies, and can perform an authorized read-only identity check or cross-check role bindings from deployment metadata.

### 11.2. Separating clients by product, region, and principal

~~~mermaid
flowchart TD
  APP["Course Service"] --> ROUTE["Cloud client registry\nproduct + region + principal"]
  ROUTE --> A["ECS reader\naccount A / region A / role A"]
  ROUTE --> B["OSS writer\naccount A / region A / role A"]
  ROUTE --> C["ECS reader\naccount B / region B / role B"]
  A --> AUDIT["SLS/ActionTrail\naccount + operation + requestId"]
  B --> AUDIT
  C --> AUDIT
~~~

In multi-region apps, a singleton ECS Client configured for region A will not automatically switch to region B when a method receives a resource ID from B. Key clients by **product/region/credential provider/endpoint** with bounded caching/lifecycle; never share mutable Config/Request objects across threads.

### 11.3. Cross-account scenario

**Account A** runs the application API; **Account B** owns a shared OSS bucket. Approach:

1. Owner B creates a role permitted to read only the required bucket prefix (or sets an appropriate bucket policy).
2. Trust policy allows A's principal/role to `AssumeRole` within approved scope.
3. A uses **STS AssumeRole** with short session duration and an external ID when required by business rules.
4. The dedicated OSS client for B uses temporary credentials and the endpoint matching the bucket's region.
5. Audit role sessions, object operations, and errors; never store B's long-term keys in A.
6. Forbid falling back to a production-wide role if `AssumeRole` fails.
7. Test denial against unauthorized buckets/prefixes.

Avoid a cross-account role holding both OSS FullAccess and RAM FullAccess, because a compromise in one app can spread across the entire account.

### 11.4. DR/failover must switch multiple components, not just RegionId

If region A becomes unavailable, you cannot simply set `APP_CLOUD_REGION=region-B`. You must coordinate:

- RDS replica promotion and write permissions.
- OSS replication/synchronization, object versions, and bucket names.
- RocketMQ topic/consumer group progress and duplicate delivery.
- DNS/MSE service discovery, API Gateway/ALB.
- STS role trust/resource permissions and KMS key regions.
- Data residency, billing, cross-region egress, and failover SLOs.
- State of in-flight Sagas/workflows.

A misconfiguration can route new traffic to region B while the app still queries RDS in A, creating split brain. Failover must follow a **runbook with data verification and rollback**, not an ad-hoc profile edit.

## 12. Region, endpoint, TLS, and VPC for Spring Cloud adapters

### 12.1. Product region vs endpoint configuration

| Value | Example | Role |
|---|---|---|
| Region | `ap-southeast-1` | Logical resource location |
| ECS OpenAPI endpoint | Verify on API portal | API management host |
| OSS endpoint | Region/bucket-specific OSS host | Object data operations |
| RDS endpoint | Private MySQL connection string | SQL connection |
| RocketMQ endpoint | gRPC/Remoting per instance | Broker transport |
| MSE Nacos endpoint | Private namespace/instance endpoint | Discovery/config data |
| KMS endpoint | Matches the secret's region | Secret reads |
| VPC/vSwitch | Account+region scoped | Routing and SG |

Do not reuse an ECS endpoint to call the OSS data plane or MySQL. If an SDK offers automatic resolution from `RegionId`, use it only where supported for that product/region; for private endpoints, verify the network mode.

### 12.2. Why does connecting from ECS succeed while ACK fails?

- The Pod runs in a namespace/cluster/network policy blocking egress.
- DNS resolver differs from the ECS VPC.
- ACK cluster/vSwitch lacks available IPs or uses the wrong Security Group.
- RDS whitelist allows the ECS SG but not the ACK node/pod path.
- NAT/proxy is missing routes or blocks TLS.
- ECS obtains credentials via IMDS while the ACK pod's RRSA lacks OIDC trust.
- A public endpoint was chosen when the app only has a private VPC route.

**Do not fix by opening `0.0.0.0/0`, disabling TLS verification, or granting an Admin role.** Debug layer by layer: DNS → TCP/TLS → authentication → authorization → operation/region.

### 12.3. Connection pools and client lifecycles

Create Alibaba OpenAPI Clients per region/identity and reuse them. Spring's HikariCP datasource must be sized against **DB max connections and replica count**, not CPU count alone. For example, 10 replicas × pool 20 = up to **200 DB connections**, excluding jobs and other services. If ACK HPA scales to 50 replicas, it can open **1,000 connections**, overloading RDS without any code changes.

OSS and RocketMQ SDKs have their own lifecycles: close `OSSClient` per its contract, and close RocketMQ producers/consumers on shutdown; never instantiate new ones per HTTP request.

## 13. Configuring RDS/MySQL by environment

### 13.1. Do not confuse management APIs with the SQL data plane

Alibaba Cloud RDS OpenAPI manages instances, backups, whitelists, and parameters; **Spring JDBC/JPA/MyBatis** uses a **database user/password and JDBC URL** to `SELECT`/`INSERT`/`UPDATE` business tables. A RAM role granted `DescribeDBInstances` does not grant SQL `SELECT` access.

### 13.2. Connection pool configuration

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 5000
      validation-timeout: 3000
      max-lifetime: 1700000
  jpa:
    open-in-view: false
~~~

**Connection pool values are examples**: calculate them from the real RDS `max_connections`, total replicas, worker count, and transaction duration. MySQL driver TLS must verify the server certificate/hostname using the account truststore; never set `useSSL=false` in production just because a handshake failed. **RDS passwords never go in YAML**; provide them via a secret provider or mounted files bound by the application.

### 13.3. Database configuration by environment

| Environment | Host | User | Policy |
|---|---|---|---|
| Local | Testcontainers or local MySQL | local lab account | No production network |
| Dev | Private RDS dev | DB user read/write in dev schema | TTL/lab cleanup |
| Staging | Private RDS staging | Separate DB role | Sanitized data |
| Prod | Private RDS production | Least-privileged DB principal | TLS, backup, rotation, audit |

RDS usernames/passwords can be managed by **KMS Secrets Manager**. For periodically rotated secrets, understand **whether Spring Boot reloads values**. Updating a mounted secret volume does not automatically force Hikari to open new connections with the new password; integrate refresh/connection recreation or rolling restarts per runbook. Always plan an overlap window and retries during credential transitions.

### 13.4. Database schemas and migrations

**Flyway/Liquibase** can manage schemas, but the **migration identity** should be separate from the runtime DML user; an app service does not need schema-wide `DROP` privileges. When multiple replicas start simultaneously, run migrations via a locked/approved release job; never increase startup timeouts indefinitely to work around migration deadlocks. Test changes on staging with a matching schema first.

### 13.5. Key error symptoms

- **Access denied for user**: wrong DB grants/password, not an ECS RAM permission issue.
- **Communications link failure**: DNS/VPC/SG/port/TLS.
- **Too many connections**: pool × replicas exceeds DB limit.
- **Unknown database/table**: wrong schema/migration/connection URL.
- **Data truncation/charset**: DB collation/driver mismatch.
- **Rotated password, old connections still working**: credential reload has not been handled yet.

## 14. OSS: buckets, endpoints, policies, and SDK config

### 14.1. What the profile should choose

~~~yaml
app:
  oss:
    enabled: true
    bucket: learning-media-prod-example
    prefix: course-uploads/
    endpoint-type: private
~~~

**A bucket is a globally named resource within OSS naming rules**, tied to a fixed region and its own policy; do not infer bucket region from the Spring profile if another team owns the bucket. The OSS data-plane **OSS Java SDK V2** has its own client/config and does not accept all Tea OpenAPI configs like ECS does.

### 14.2. OSS adapter configuration

An adapter should be built from:

1. **Bucket/RegionId** in strongly typed `ApplicationCloudProperties`.
2. A **credentials provider** supported by OSS V2 (workload role/STS where compatible), never hardcoded AKs.
3. **Endpoint mode** (public/intranet/accelerate) supported by OSS docs for that bucket.
4. **Upload prefix**, content type validation, size limits, and encryption policy.
5. **Timeouts/retries** aligned with `PutObject`/Multipart semantics.
6. **Private ACL** and signed URL TTL/method constraints for downloads.
7. Object keys containing a **business ID or unique upload ID** to prevent cross-environment overwrites.
8. ETag/checksum/version ID for post-retry verification.

### 14.3. Cross-account OSS and risks

Never use a production `FullAccess` role to "read a bucket from another account". The bucket owner grants a resource policy or `AssumeRole` scoped to the exact prefix, checking principal/tenant. Never make a bucket `public-read` to work around ECS/ACK permission errors. When using **signed URLs**, the URL is a time-limited bearer capability; never log raw URLs to SLS or return them from unauthorized endpoints.

### 14.4. Object key conventions

~~~text
learning-media-dev-example:
  dev/course-991/upload-uuid-123/source.mp4

learning-media-prod-example:
  prod/course-991/upload-uuid-987/source.mp4
~~~

Do not rely on `dev/` and `prod/` prefixes in **the same production bucket** to replace account/bucket isolation. If financial constraints require sharing an account, at minimum separate buckets/prefixes, RAM identities, and enforce strict auditing with approved risk acceptance.

## 15. ApsaraMQ and Spring Boot: data plane differs from control plane

### 15.1. Choosing clients by protocol

| Goal | Java client | Authorization |
|---|---|---|
| RocketMQ 5.x send/receive messages | `rocketmq-client-java` gRPC or matching Spring starter | Instance ACL user, topic/group |
| RocketMQ create topic/group | Alibaba Cloud OpenAPI SDK matching product API version | RAM management actions |
| ApsaraMQ Kafka publish/consume | Apache Kafka client | SASL/TLS, Kafka topic/group |
| ApsaraMQ RabbitMQ publish/consume | AMQP Java client | vhost/exchange/queue |
| EventBridge publish event | EventBridge API/SDK | RAM/EventBus rule permissions |

**Spring Cloud Alibaba starter versions are not the same as RocketMQ SDK protocol versions.** Pick dependencies/versions from the instance and Spring Boot/Spring Cloud compatibility guide; do not mix gRPC client samples with Remoting endpoints.

### 15.2. Separating topic config and secrets

~~~yaml
app:
  events:
    enabled: true
    topic: learning.prod.course-events
    consumer-group: course-indexer-prod
    publish-timeout: 5s
    max-in-flight: 200
~~~

Topics and groups are not credentials. RocketMQ 5.x may use RAM OpenAPI permissions for instance administration and **instance-level client ACLs** for app messaging; grant them separately. Client ACL secrets belong in **KMS/secret mounts**, not `application-prod.yml`.

### 15.3. Why a wrong profile loses or duplicates events

If the staging profile accidentally publishes to the prod topic:

- Production consumers may process fake events as real orders.
- Event ID deduplication cannot save you from a valid new event ID targeting the wrong tenant.
- Retention/DLQ may store staging payloads containing test PII.
- Production billing and metrics become skewed.

Mitigations: **account isolation, topic naming allowlists, producer ACLs, envelope tenant/environment validation, and automated negative tests**. Never treat a topic prefix as the sole security barrier.

### 15.4. Retries, DLQ, and graceful shutdown

- Producer ACK does not prove all downstream consumers have processed the message.
- Consumer ACK/commit only after the business side effect has **COMMITTED**.
- Retries must be bounded with backoff and idempotency keys.
- RocketMQ 5.x DLQ retention must be configured per consumer group and protocol.
- Spring Boot shutdown must close producers/consumers, stop accepting new events, and drain tasks within a deadline.
- When scaling ACK, monitor consumer group rebalancing, message lag, in-flight count, and DB pool usage.
- Never "fix" lag by resetting consumer offsets to latest on payment/order topics.

### 15.5. Does changing config require restarting the message client?

Yes. Many SDKs establish connections/subscriptions at startup. If Nacos updates a topic or consumer group at runtime without safely rebuilding the client, the app may keep the old subscription or spawn duplicate consumers. For **topics/groups/credentials/endpoints**, prefer **immutable config + rolling restarts** per playbook; only hot-refresh when atomic swap and draining have been thoroughly tested.

## 16. MSE Nacos and Spring Cloud Alibaba Config

### 16.1. When is a config server needed?

When many services/clusters need centralized configuration (service discovery, namespaces/groups, non-secret feature flags, frequently adjusted settings), **MSE Nacos** helps. However, not every Spring Boot app needs Nacos; for a handful of services, **GitOps + Kubernetes ConfigMaps + KMS** can be simpler.

### 16.2. Notes on the 2025.x release line

Per the **Spring Cloud Alibaba Nacos Advanced Guide 2025.x**:

- 2025.1.x **no longer supports `bootstrap.yml`/`bootstrap.properties`** for Nacos integration.
- Use **spring.config.import** to load Nacos Config.
- If the Nacos Config starter is present without an import entry, you may see: **The spring.config.import property is missing a nacos: entry**.
- For 2025.x, check Spring Boot/Spring Cloud/Nacos server compatibility in the **release train matrix**.
- Public/default namespaces and Nacos Server versions have constraints; 2025.0.x docs require upgrading to Nacos Server 3.x for public/empty namespaces.
- Nacos health indicators may be disabled by default; do not assume `/health` includes Nacos automatically.

### 16.3. Example Nacos import

~~~yaml
spring:
  application:
    name: course-service
  cloud:
    nacos:
      config:
        server-addr: mse-nacos-private.example.invalid:8848
        group: COURSE_SERVICE
  config:
    import:
      - nacos:course-service.yml?group=COURSE_SERVICE
~~~

**example.invalid** is an unreachable dummy name. Replace it with the **private MSE Nacos endpoint** provisioned in your region/VPC. To make it optional locally, use **optional:nacos:...** only in the local profile or omit the Nacos starter; never let prod silently ignore a failed config server and run with missing configuration.

### 16.4. Namespace/Group/DataId and account boundaries

- **Namespace:** isolates config sets within Nacos, does not replace IAM account isolation.
- **Group:** categorizes/assigns config ownership, e.g., `COURSE_SERVICE`.
- **DataId:** the configuration document being imported.
- **MSE instance:** the actual service/endpoint, governed by network/role policies.
- **RBAC/auth:** restricts who can read/edit DataIds.
- **Config revision:** recorded in change/audit logs and rollbacks.

Never share a namespace between prod and dev hoping a `prod` label in DataId protects you. Separate config editing permissions; if keys change in running production, enforce approval/rollout controls.

### 16.5. Dynamic refresh has limits

Nacos config refresh works well for low-risk flags and timeouts, but **DB passwords, RocketMQ endpoints/groups, cloud regions, and RAM roles** have lifecycles outside Spring beans. Do not assume updating Nacos updates all clients, pools, producers/consumers, and STS providers correctly. For sensitive settings, use **rollouts/rolling restarts** or tested hot-swap code with change audits and rollback.

### 16.6. MSE Nacos authentication

MSE Nacos offers authentication/encryption mechanisms by edition and client extension. Choose clients and extensions per current docs and apply least privilege; never keep default admin usernames/passwords in repositories. Do not expose a public Nacos endpoint just for local access; use VPN/bastion/private routes and temporary credentials.

## 17. KMS Secrets Manager, Kubernetes Secrets, and Spring configtree

### 17.1. Where is the source of truth for secrets?

**KMS Secrets Manager** manages secrets such as database passwords, API tokens, and client credentials. In ACK, the **ack-secret-manager** plugin can sync from KMS into **Kubernetes Secrets**, which pods mount as files or expose as environment variables. This does not make K8s Secrets invisible: anyone with cluster permissions to read Secrets can still obtain plaintext. Enforce RBAC, KMS encryption-at-rest, auditing, and namespace isolation.

~~~mermaid
flowchart TD
    OWNER["DBA / Security\nrotate credential"] --> KMS["KMS Secrets Manager"]
    KMS --> PLUGIN["ack-secret-manager\nExternalSecret sync"]
    PLUGIN --> K8S["Kubernetes Secret\nnamespace learning-prod"]
    K8S --> VOL["Read-only secret volume"]
    VOL --> SPRING["Spring Boot configtree\nloaded during startup"]
    SPRING --> POOL["HikariCP JDBC connections"]
    OWNER --> ROLL["Credential rotation runbook\nrollout/rebuild pool"]
    ROLL --> SPRING
~~~

### 17.2. ConfigTree import in Spring Boot

Spring Boot 3.5 supports **spring.config.import=configtree:/path/**. Each file in the directory becomes a property whose name is the filename and whose value is the file contents.

Suppose the pod mounts:

~~~text
/etc/learning/secrets/
  spring.datasource.username
  spring.datasource.password
~~~

Configuration:

~~~yaml
# Example placed in application-prod.yml
spring:
  config:
    import:
      - configtree:/etc/learning/secrets/
~~~

Do not use **optional:** for required production secrets; a missing volume must **fail startup** rather than silently falling back to local credentials. If the app uses both Nacos and configtree, **declare both imports intentionally** in a tested precedence order, preventing `SPRING_CONFIG_IMPORT` env overrides from wiping out the list.

### 17.3. ConfigMap is not a Secret

ConfigMaps typically hold region, bucket, topic, feature flags, timeouts, and client endpoint types. Secrets hold DB passwords, MQ credentials, and external API tokens. **Do not Base64-encode a password in a ConfigMap** and call it encryption; Kubernetes Secret values in manifests are also just Base64 representations, offering no protection if someone can read the manifest.

### 17.4. Non-secret ConfigMap example

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: course-service-config
  namespace: learning-prod
data:
  SPRING_PROFILES_ACTIVE: prod
  APP_CLOUD_REGION: ap-southeast-1
  APP_CLOUD_ACCOUNTALIAS: account-prod
  APP_OSS_BUCKET: learning-media-prod-example
  APP_EVENTS_TOPIC: learning.prod.course-events
  SPRING_DATASOURCE_URL: jdbc:mysql://rds-private.example.invalid:3306/learning?sslMode=VERIFY_IDENTITY
~~~

**private.example.invalid is a placeholder**, pointing to no real RDS. The ConfigMap holds the database URL without any password. If internal hostnames are restricted info, restrict read permissions on ConfigMaps/Deployments accordingly.

### 17.5. Existing Secrets synced by KMS or safely provisioned by admins

When the KMS plugin syncs into Secret **course-db-credentials**, the keys can be:

~~~text
spring.datasource.username
spring.datasource.password
~~~

This Kubernetes Secret must be provisioned by **ack-secret-manager/ExternalSecret** or an approved IAM workflow. Never put real secret values into YAML in source control. The plugin can sync on a polling interval, but **Spring Boot configtree reads at startup and does not recreate the Hikari pool** when files change; password rotation requires a rollout/reload policy.

### 17.6. Rotation runbook

1. DBA/Security creates a new credential or uses a dual-user window if supported by the DB.
2. Verify the KMS secret version and IAM access without writing plaintext to tickets.
3. Sync the secret into the right namespace and check Secret resource version/age without dumping its body.
4. Perform a rolling restart of pods or trigger a tested refresh/pool recreation.
5. Verify new JDBC connections authenticate properly with no transaction disruption.
6. Revoke the old secret after a grace period and confirm no old clients remain.
7. Monitor RDS access-denied errors, Hikari pool reconnects, and request error budgets.
8. Audit, update the runbook, and roll back if needed.

**Do not change a DB password abruptly assuming all long-lived connections switch to the new credential**; existing open connections can keep working until they reconnect, at which point they fail en masse.

## 18. ACK Deployment: inject configuration without rebuilding the image

### 18.1. Illustrative manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: course-service
  namespace: learning-prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: course-service
  template:
    metadata:
      labels:
        app: course-service
      annotations:
        rollout-config-revision: "example-revision-001"
    spec:
      serviceAccountName: course-service
      terminationGracePeriodSeconds: 45
      containers:
        - name: course-service
          image: registry.example.invalid/learning/course-service@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: course-service-config
          volumeMounts:
            - name: db-secret-volume
              mountPath: /etc/learning/secrets
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 20
            periodSeconds: 20
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            failureThreshold: 30
            periodSeconds: 5
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
      volumes:
        - name: db-secret-volume
          secret:
            secretName: course-db-credentials
~~~

**This is not an apply-ready manifest:** the image digest is an invalid placeholder, the RRSA role must be configured separately, the resources/ConfigMap/Secret must exist, and Actuator dependencies and health endpoints must be enabled. Secret file keys must match **Spring configtree**. VPC/SG/NetworkPolicy/DNS must also be ready.

### 18.2. Why mount Secrets instead of environment variables?

- With a **Secret volume**, the operator can update files on the node after sync; however, **the app still needs a reload/restart** to re-read them per its lifecycle.
- With **`secretKeyRef` env**, values are injected at process start and never update when the K8s Secret changes.
- Environment variables can leak through debug endpoints, crash dumps, or anyone with permissions to read pod metadata/exec.
- Volume permissions, `runAsUser`, `fsGroup`, `readOnlyRootFilesystem`, and K8s RBAC help restrict access.

Do not promote Secret volumes as universally immune: a compromised pod can still read any secrets the pod is authorized to access.

### 18.3. Rollout when ConfigMap changes

**ConfigMap `envFrom`** is read at container startup; editing the ConfigMap does not make the JVM pick up new values. Use a GitOps controller/Helm checksum annotation or a controlled rollout restart to launch new Pods. With 3 replicas, keep rolling strategy, readiness, and `maxUnavailable` tuned so traffic is not completely cut off. **Do not bulk-restart pods** while RocketMQ consumers hold in-flight business messages.

### 18.4. Consistent port/probe configuration

If setting a separate `MANAGEMENT_SERVER_PORT`, Kubernetes probes must target that management port. If liveness directly checks RDS, an RDS outage can cause **all pods to restart simultaneously**, triggering a storm; readiness can reflect ability to serve traffic, while liveness should only reflect an unrecoverable app process. With Spring Boot Actuator probes, verify health groups and security exposure.

### 18.5. Server-side policies and resource isolation

- Only authorized namespaces/service accounts may read Secrets.
- OIDC role trust restricts namespace/SA and policies.
- Containers are non-privileged, with read-only root filesystems where possible.
- Secret volumes are mounted `readOnly`, and files are never logged.
- NetworkPolicy/SG only allows pods to reach required RDS/MQ/OSS endpoints.
- Images are pinned by digest rather than `latest` for reproducible rollouts/rollbacks.
- HPA must not push RDS connection pools past `max_connections`.
- Pod graceful shutdown closes MQ consumers/publishers and DB connections.

## 19. Release automation: controlling config promotion and rollback

### 19.1. Build once, promote the artifact

~~~mermaid
flowchart LR
  GIT["Source Git SHA"] --> BUILD["CI build + SBOM\nimmutable image digest"]
  BUILD --> DEV["Dev deployment\nconfig revision D"]
  DEV --> TEST["Automated tests"]
  TEST --> STAGE["Staging deployment\nconfig revision S"]
  STAGE --> APPROVE["Production approval"]
  APPROVE --> PROD["Production deployment\nconfig revision P"]
  PROD --> OBS["SLO monitoring\nrollback decision"]
~~~

Code and config are versioned independently. A release record should capture:

| Item | Example |
|---|---|
| Source commit | git SHA |
| JAR/image | SHA-256 digest |
| Spring Boot version | Pinned and tested |
| Active profile | `prod` |
| ConfigMap revision | GitOps commit |
| Nacos DataId/version | Release artifact/digest |
| RAM role binding | ARN or logical role ref, no secret |
| Account/region | Approved inventory mapping |
| KMS secret name/version | Reference only |
| DB migration version | Flyway/Liquibase record |
| Approval ticket | Change ID |
| Rollback plan | Previous image/config/DB compat |

### 19.2. Essential CI gates

1. Maven dependency and vulnerability scanning.
2. Unit tests for `@ConfigurationProperties`.
3. YAML/Kubernetes schema validation in the CI pipeline.
4. No keys/passwords in Git/images/logs.
5. Account/region/bucket/topic allowlist checks.
6. Cloud role least-privilege policies and RRSA trust checks.
7. Dry-run/Kubernetes diff against the target cluster.
8. Negative tests ensuring dev never uses prod resources.
9. Deployment strategy, drain, readiness, and timeout rollback verification.
10. Monitoring/rollback conditions tied to business SLOs.

### 19.3. Changing config can be a risky deployment

Changing **APP_OSS_BUCKET**, **APP_EVENTS_TOPIC**, **SPRING_DATASOURCE_URL**, or Nacos DataId can route business data to different resources without touching code. Therefore, config changes must be reviewed just like code changes, with an owner, diff, deployment gate, audit trail, and rollback. Do not use auto-refresh on sensitive properties without a state migration plan.

## 20. Multi-environment configuration security

### 20.1. Ten layers of control

| Layer | Mechanism | Risk when misconfigured |
|---|---|---|
| Alibaba account | RAM/Resource Directory | Dev accesses prod resources |
| Network/VPC | SG, routing, DNS/TLS | RDS exposed publicly or wrong zone |
| ECS/ACK/FC identity | RAM Role/STS/OIDC | Leaked AK or role escalation |
| Kubernetes access | RBAC/Namespace | Reading another environment's Secrets |
| KMS | Secret versions, key grants | Leaked passwords or failed rotation |
| Database | SQL GRANT/connection policy | App modifies data outside its schema |
| OSS | Bucket/prefix policies | Object leakage or accidental deletion |
| ApsaraMQ | Instance ACL/topic/group | Spoofed events or unauthorized DLQ reads |
| Nacos | Namespace/Group/DataId RBAC | Unauthorized prod config edits |
| CI/CD/Observability | Approvals/Actuator/SLS | Forged artifacts, logs containing secrets |

### 20.2. Where must secrets NEVER appear?

- Application YAML and Spring properties in Git.
- Dockerfiles, image layers, and committed Helm values.
- Logs/stack traces/request dumps and cloud SDK `lastRequest`.
- ConfigMaps, public Kubernetes manifests, and CI artifacts.
- Actuator `env`/`configprops`/`heapdump` exposed beyond controlled boundaries.
- Nacos config exports, message payloads/DLQs, and SLS traces.
- Support tickets or screenshots of Pod environments.

**Never print the entire Spring Environment or OS env for debugging.** Those sources may contain database passwords, STS tokens, signed URLs, PII, or private VPC metadata.

### 20.3. Fail-closed in production

A production deployment must refuse to start if the profile is not valid for production, account/region is undeclared, bucket/topic is still `UNCONFIGURED`, DB Secret is missing, TLS verification is disabled, or a mock adapter is enabled against policy. Simultaneously, IAM/NetworkPolicy must block access outside the allowlist.

A startup validator **does not prove the real principal** merely because `account-alias` matches. Combine IaC role bindings, read-only authorization checks, and policy enforcement. Never run hundreds of remote `Describe` API calls every time HPA spawns a Pod.

## 21. Actuator, health probes, and configuration observability

### 21.1. Distinguishing readiness and liveness

| Endpoint | Meaning | Access |
|---|---|---|
| `/actuator/health/liveness` | JVM/app can continue running | Internal |
| `/actuator/health/readiness` | Ready to accept traffic | Internal |
| `/actuator/health` | Aggregate health | Restricted |
| `/actuator/info` | Non-sensitive metadata | Controlled |
| `/actuator/prometheus` | Metrics scrape | Internal/authorized |
| `/actuator/env` | Property sources | **Never public** |
| `/actuator/configprops` | Bound configuration | **Never public** |
| `/actuator/heapdump` | Heap may contain secrets | **Never public** |
| `/actuator/loggers` | Can alter logging levels | Very strict RBAC |

If **liveness** checks RDS and RDS suffers an outage, the entire cluster can enter a restart storm. Liveness should only reflect unrecoverable JVM state; readiness can reflect request-serving capability, but avoid overly strict non-essential dependencies.

### 21.2. Safe Actuator YAML

~~~yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Spring Boot 3.5 sanitizes sensitive values in `env`/`configprops` by default, yet **those endpoints should still not be exposed**. If scraping Prometheus, add `micrometer-registry-prometheus` and a private management Service/NetworkPolicy rather than exposing all endpoints to the Internet.

### 21.3. Logging that traces config changes

Log sanitized **service, release version/image digest, environment, account alias, region, config revision, operation, provider requestId, traceId, error code, latency, and retryAttempts**. Never log AccessKeys, tokens, passwords, raw customer data, SQL credentials, OSS signed URLs, or full exception request dumps.

A trace should distinguish **config failure**, **authentication failure**, **authorization denial**, **network/TLS failure**, **resource not found**, **quota**, and **business error**. An HTTP 200 from an SDK call does not prove the underlying data workflow completed.

### 21.4. Key metrics

- Startup and **`ConfigurationProperties` validation failures** by release/profile.
- Alibaba Cloud SDK 401/403 by product/operation, never by secret.
- STS/OIDC refresh/AssumeRole failures.
- RDS Hikari active/idle/pending connections and connection timeouts.
- OSS Put/Get failures, ACL denials, and egress.
- RocketMQ lag/retries/DLQ oldest message age.
- Nacos config fetch/refresh errors and DataId revision mismatches.
- ACK readiness flaps/restarts and FC cold starts/timeouts.
- Cost per account/region/environment and resource owner tags.

Never put `orderId`, `userId`, `instanceId`, or raw ARNs in high-cardinality metric labels; store references in logs/traces with proper retention, auditing, and access control.

## 22. Configuration troubleshooting matrix

| Symptom | Likely cause | Verification step |
|---|---|---|
| App uses prod bucket in dev | Wrong env override, overly broad RAM role | Property source, IAM, bucket |
| App does not load `application-prod.yml` | Missing `SPRING_PROFILES_ACTIVE` | Startup active profiles |
| `APP_CLOUD_REGION_ID` override has no effect | Wrong relaxed binding | `APP_CLOUD_REGIONID` or `APP_CLOUD_REGION` |
| Nacos import check failed | SCA 2025.1.x starter missing import | `spring.config.import` |
| Configtree file missing password | Mismatched mount path/key | Secret volume, filenames |
| DB Access denied after rotation | Secret rotated, pool still uses old password | KMS revision/restart |
| RDS too many connections | Pool × HPA replicas exceeds quota | Hikari + DB metrics |
| OSS AccessDenied | Wrong RAM/bucket policy/region | Principal/resource prefix |
| SDK cannot obtain credentials | STS/OIDC/IMDS env/trust | Role/chain/metadata |
| ACK RRSA AssumeRoleWithOIDC fails | OIDC issuer/audience/SA trust | STS error, trust conditions |
| ECS IMDS fails | Metadata mode/role/network | IMDSv2 and credentials SDK |
| API `InvalidRegionId` | Resource/endpoint/region mismatch | OpenAPI region |
| TLS handshake fails | CA/SNI/hostname/proxy | Truststore/certificate |
| RocketMQ connection refused | gRPC/Remoting endpoint mismatch | SDK protocol matrix |
| MQ sends to wrong topic | Wrong ConfigMap/Nacos/ACL | Topic/event environment |
| Staging works, prod fails | Secret/IAM/VPC differs | Release diff/permissions |
| ConfigMap updated but pod unaware | `envFrom` only loads at startup | Rollout restart |
| KMS Secret synced but app errors | Configtree does not auto-rebind Hikari | Pool restart plan |
| Actuator env leaks config | Wrong endpoint exposure/`show-values` | Security policy |
| Pods restart during RDS outage | Liveness depends on DB | Health groups |
| ACK DNS fails, ECS works | VPC/DNS/NetworkPolicy/NAT | In-pod DNS test |
| Cross-account 403 | Incomplete AssumeRole/resource trust | IAM source/target |
| Cost rises despite unchanged code | HPA/retry/cross-region/egress config | Billing per account |
| Boot fails to bind property | Typo/nested field naming | Validation/Environment debug |

### 22.1. Risk-reducing investigation workflow

1. Record **image digest, active profile, config revision, and deployment owner**.
2. Inspect property sources per Spring Boot precedence, **showing only masked values**.
3. Verify the RAM/OIDC principal and resource scope.
4. Check DNS → TCP/TLS → authentication → authorization → business action.
5. Cross-check account/region/resources against the IaC inventory.
6. Check KMS/Secret revision and rollout/restart status.
7. Read downstream RDS/OSS/MQ/Nacos health metrics.
8. Use **read-only sandbox checks**; never call Create/Delete to test.
9. Roll back config/image rather than granting extra Admin rights.
10. Document the RCA and add a targeted negative test.

## 23. Cost, quotas, and capacity by environment

### 23.1. Configuration values that change the bill

| Setting | Cost impact |
|---|---|
| `APP_CLOUD_REGION` | Pricing, availability, data residency |
| `APP_OSS_BUCKET` | Storage/requests/egress, owner account |
| `SPRING_DATASOURCE_URL` | RDS instance/edition/backup costs |
| Hikari pool | DB connection count and query pressure |
| MQ topic/group | Message traffic, retention, retries/DLQ |
| Request retry/timeout | Extra SDK/FC/DB calls |
| ACK replicas/HPA | ECS/ACS/ECI CPU/RAM |
| SLS/ARMS sampling | Ingest/log/trace storage |
| KMS polling | Secrets APIs/rotation overhead |
| Cross-region RDS/OSS endpoints | Transfer fees, latency |
| FC memory/concurrency | Compute per invocation |

### 23.2. Estimating RDS connections

Suppose dev runs **2 replicas × 8 connections = 16 connections**. Prod runs **20 replicas × 20 connections = 400**. If RDS supports at most 300 effective connections and other apps share it, production can fail immediately upon rollout even though dev tests passed completely.

An estimate:

\[
C_{\mathrm{potential}}=
\sum_{i=1}^{n} \mathrm{replicas}_i \times \mathrm{poolMax}_i
+ C_{\mathrm{batch}} + C_{\mathrm{admin}}
\]

Set max pool size with headroom and monitor active/pending counts. When HPA scales to 50 pods, `poolMax=20` means **1,000 potential connections**. Scaling HPA indefinitely does not replace database optimization.

### 23.3. Nested retries amplify load

A business operation may pass through API Gateway Retry, Spring Retry, Java SDK Retry, and RocketMQ retry. If each layer retries 3 times independently, the worst case is **3⁴ = 81 attempts** (illustrative). State-mutating operations (ECS provisioning/payment/OSS object upload) require **ClientToken/idempotency keys** and reconciliation; during an RDS outage, unbounded retries trigger a thundering herd.

### 23.4. Idle environments can still incur charges

An RDS/MSE/RocketMQ instance or ECS node still incurs subscription/hourly charges even at zero traffic. For sandboxes, record **owner, budget, tags, and TTL/cleanup policy**. Never auto-delete shared resources or RDS instances holding needed data; cleanup must be approved. Review storage/SLS/KMS charges after stopping apps.

### 23.5. Network choices affect charges

Cross-region calls add latency and egress/transfer fees; NAT Gateways and public endpoints have their own pricing models. When private endpoints are supported by the service, prefer VPC routes after verifying TLS/IAM and residency. **Never move regions just to save a minor fee** if business rules require specific data residency.

## 24. Testing configuration: positive, negative, cross-env, and rotation

### 24.1. Test matrix

| Case | Trigger | Expectation |
|---|---|---|
| Local mock | Profile `local` | No cloud SDK side effects |
| Valid dev | Dev profile + dev role/bucket/topic | Read-only API and app health succeed |
| Valid staging | Staging profile + staging resources | Sandbox RDS/OSS/MQ accessible properly |
| Prod missing region | `UNCONFIGURED`/empty | Startup fails |
| Prod missing Secret | Missing configtree mounted files | Startup fails, no fallback |
| Prod with mock adapter | `app.oss.enabled=false` violates policy | Startup fails, no in-memory upload |
| Prod read-only ECS role | Attempts `DescribeInstances` | Succeeds if in scope |
| Prod read-only ECS role | Attempts mutation in mock policy test | Denied, no resource created |
| Dev points to prod bucket | `APP_OSS_BUCKET` overridden | Startup/Policy gate fails |
| Role A points to account B | Cross-account without trust | `AccessDenied` |
| Endpoint wrong region | RDS/OSS/ECS endpoint mismatch | Clear failure, no auto-routing to prod |
| OIDC token expired | RRSA STS refresh | Auto refreshes or fails with metric; no leak |
| Secret rotated | KMS sync + rolling restart | New JDBC auth succeeds, no broad outage |
| ConfigMap changed | `envFrom` does not restart pod | App keeps old value, rollout required |
| Nacos unavailable | Required `nacos` import | Fails startup or follows defined policy |
| Nacos dynamic flag | `refreshEnabled` with proper bean | Only safe flags change |
| Pod DB outage | Readiness fails per policy | Liveness does not cause restart storm |
| RDS pool capacity | Replicas scale up | Connection budget not exceeded |
| RocketMQ duplicate | Redelivery after DB COMMIT | Inbox/idempotent consumer avoids double write |
| CI credential exposure | Secret scanning | Build blocked |
| Config rollback | Deploy previous revision | App reverts to right endpoints/flags with no data loss |

### 24.2. Unit testing `ConfigurationProperties` with `ApplicationContextRunner`

This is a Spring Boot 3.x oriented excerpt focused on configuration, **requiring no Alibaba Cloud calls**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class CloudPropertiesTest {
    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
          .withUserConfiguration(PropsConfig.class)
          .withPropertyValues(
              "app.cloud.region=ap-southeast-1",
              "app.cloud.account-alias=account-test",
              "app.oss.enabled=false",
              "app.events.enabled=false",
              "app.clients.connect-timeout=3s",
              "app.clients.read-timeout=10s"
          );

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(ApplicationCloudProperties.class)
    static class PropsConfig {}

    @Test
    void bindsRegion() {
        runner.run(ctx -> {
            assertThat(ctx).hasNotFailed();
            ApplicationCloudProperties p =
                ctx.getBean(ApplicationCloudProperties.class);
            assertThat(p.cloud().region()).isEqualTo("ap-southeast-1");
        });
    }
}
~~~

**Prerequisites:** the `ApplicationCloudProperties` class from section 5, Spring Boot test dependencies, and AssertJ. To test fail-fast validation, include a **Bean Validation provider** on the classpath and supply missing/invalid properties; with `ApplicationContextRunner`, also register `ValidationAutoConfiguration` if the test context does not auto-create a `Validator`. Do not infer from a compiling test that real IAM/region setup works.

### 24.3. Priority negative tests

- **Missing profile**: verify whether the service boots with a safe local default or fails as required in production.
- **Wrong binding**: `APP_CLOUD_REGIONID` vs `APP_CLOUD_REGION_ID` for property `region-id`.
- **Nacos import missing**: 2025.1.x starter warns and fails startup properly.
- **Wrong KMS secret mapping**: misnamed username/password files fail Spring configtree binding.
- **Extra static AK env**: default provider chain picks the wrong identity; security test must catch it.
- **Role without OSS PutObject**: upload is denied without opening ACLs.
- **Wrong JDBC URL**: app fails readiness/connection rather than silently altering passwords.
- **Public Actuator env**: security scan confirms external access is blocked.
- **HPA scale**: connection budget caps DB and consumer quotas.

### 24.4. Integration tests with Testcontainers and cloud environments

MySQL Testcontainers verifies SQL transactions, inbox/outbox, Flyway migrations, connection pools, and charsets. However, it cannot verify real **ECS IAM roles, VPC routes, OSS bucket policies, or RocketMQ instance ACLs**. Those checks require an approved cloud sandbox with temporary credentials and isolated resources.

**Do not run provisioning/deletion APIs in unit tests**; if end-to-end infrastructure tests are needed, manage resources via IaC test fixtures with TTL/cost limits and owned cleanup.

### 24.5. GitOps/config diff check

Before promoting staging → prod:

1. Compare image digest (same artifact) and configuration revision.
2. Compare account, role ARN trust, VPC, region, bucket, topic, and RDS hostname.
3. Verify KMS secret references without displaying values.
4. Check replicas, Hikari pool budget, and FC/MQ quotas.
5. Diff ConfigMaps/Deployments against expected manifests.
6. Verify TLS certificates/CA/hostnames resolve in the target network.
7. Review the approved change ticket.
8. Run read-only smoke checks before shifting traffic.
9. Monitor canary metrics and rollback thresholds.
10. Store redacted evidence for auditing.

## 25. Lab: running one Spring Boot service across simulated local, staging, and prod

**Goal:** Learners prove that the same source/JAR (or image) changes behavior via profiles and deployment config while cloud identity is managed independently. The lab uses mock/sandbox resources; **creating real ECS/RDS/OSS is not required**.

### 25.1. Preparation

| Item | Requirement |
|---|---|
| Java runtime | Java 17 |
| Spring Boot | 3.5.x line, pinned dependencies |
| Java project | Web, Actuator, Validation, Test; JDBC optional |
| Cloud sandbox | Not required for the configuration portion |
| Credentials | None by default; optional read-only RAM/STS |
| Kubernetes | Manifests can be reviewed on paper if ACK is unavailable |
| KMS/MSE | Optional, only if account/permissions are granted |
| Secret values | Completely fake in local tests, no real secrets needed |
| Cost | Do not provision ECS/RDS/MQ without a budget |
| Permissions | Do not touch production resources |

### 25.2. Step A — Design the configuration DTO

1. Create a Spring Boot project with `@EnableConfigurationProperties`.
2. Implement the `ApplicationCloudProperties` record from section 5.
3. Add default `application.yml` and profile files from section 4 into `resources`.
4. Build a service returning only **region, profile, mode, and boolean `featureEnabled`**, never exposing credentials or internal buckets to the Internet.
5. Add **validation** forbidding `UNCONFIGURED` in `real` mode.
6. Write tests for local/dev/staging/prod with expected values.
7. If adding Actuator, expose only `health`/`info` on loopback/internal network.

### 25.3. Step B — Local safe mode

Configuration:

~~~text
SPRING_PROFILES_ACTIVE=local
app.oss.enabled=false
app.events.enabled=false
datasource=H2 or Testcontainers
cloud_calls=disabled
~~~

Expectations:

- Startup succeeds.
- No calls to STS/OpenAPI when unneeded.
- `InMemoryMediaStore`/mock `EventsPublisher` are selected.
- Local liveness/readiness health endpoints respond.
- No AccessKeys in app config or logs.

If the app fails because the Credentials tool cannot find credentials even though cloud adapters are disabled, that indicates **eager Bean creation or faulty conditions**. Configure Alibaba SDK clients to instantiate only when real integration is enabled, and retest.

### 25.4. Step C — Different dev/staging configs with the same JAR

Run a local dry-run with `dev` and `staging` profiles using **fake cloud adapters** that log only masked logical targets without creating resources:

| Test | Dev | Staging |
|---|---|---|
| Profile | `dev` | `staging` |
| Region config | `cn-hangzhou` | `ap-southeast-1` |
| Account alias | `account-dev` | `account-staging` |
| OSS bucket | `learning-media-dev-example` | `learning-media-stage-example` |
| Events topic | `learning.dev.course-events` | `learning.stage.course-events` |
| Client timeout | 2s/5s | 3s/8s |
| Active cloud calls | Off in dry-run | Off in dry-run |

Verify results via the **in-memory `ConfigurationProperties` bean**, never by printing the full raw environment. When enabling real adapters, use a sandbox account, private endpoints, and tested IAM.

### 25.5. Step D — Verify override precedence

1. Default `application.yml` sets region to `UNCONFIGURED`.
2. Profile `dev` sets `cn-hangzhou`.
3. Env **`APP_CLOUD_REGION=ap-southeast-1`** overrides profile `dev`.
4. Command-line argument **`--app.cloud.region=ap-southeast-5`** (unless blocked by process policy) overrides env per Spring Boot property order.
5. Startup guard flags the mismatch between active profile and target region if an allowlist policy exists.

**Learning objective:** know which property wins, but **never** use override privileges to bypass account policies. Negative cases must fail when a staging deployment accidentally targets a prod bucket.

### 25.6. Step E — ConfigTree and fake Secrets

In an authorized lab environment, mount the directory:

~~~text
/etc/learning/secrets/
  spring.datasource.username -> fakeuser
  spring.datasource.password -> fakepassword
~~~

Add the `configtree` import as in section 17; verify the Datasource bean receives the values without **printing them to logs/Actuator**. Removing/missing a file must fail startup when the source is required. On a local laptop, test with a temporary directory outside the repo; **never commit password files**.

### 25.7. Step F — ACK deployment on paper or in sandbox

1. Review the ConfigMap and Deployment in sections 17–18.
2. Verify names/namespace/ServiceAccount match.
3. Confirm RRSA/role trust is configured; never treat a placeholder ServiceAccount as proof.
4. Verify Secret volume keys match property names and mount path.
5. Replace the image digest with an approved sandbox image.
6. Check liveness/readiness paths and Actuator dependency.
7. Calculate resource requests/limits and RDS `pool × replicas`.
8. Run a rolling deployment in sandbox (if available) and inspect rollout status.
9. Update the ConfigMap revision; verify `envFrom` **does not hot-update the JVM** until restart.
10. Simulate secret rotation: the app requires a restart/pool refresh; verify rollback.

### 25.8. Step G — Negative IAM/region tests

- With a role having only `DescribeInstances`, reading metadata succeeds while mutations are denied.
- Sending a request from the dev role to the prod bucket (if sandbox policy permits testing denial) must be rejected.
- If OIDC trust is misconfigured, the app must report an auth failure without logging the token.
- A wrong-region endpoint must clearly fail/time out; never fall back to the prod account.
- Missing Secrets or `app.oss.enabled=false` when the production guard requires `true` must fail startup.
- Never escalate the role to `FullAccess` just to "complete the lab".

### 25.9. Step H — Evidence and cleanup

Submit records for:

| Criterion | Evidence |
|---|---|
| One artifact, three profiles | Same checksum, env-specific config values |
| Precedence | Default → profile → env → command-line |
| Typed binding | `@ConfigurationProperties` tests |
| Local safe mode | No cloud calls, mocks selected |
| Cloud identity | Role/STS source documented, no AK logs |
| Secrets | ConfigTree mapping, missing-secret failure |
| ACK policy | ServiceAccount/RRSA ready, private VPC |
| Health | Liveness/readiness and endpoint restrictions |
| Wrong environment | Dev → prod resources denied |
| Rotation | Restart/refresh and connection recovery |
| Cost | Resource count, RDS pool budget, cleanup |
| Rollback | Config revision/image digest restored |

Clean up only **lab-owned resources**: stop the app, delete temporary fake secrets outside the repo, revoke temporary STS grants/roles via the owner, clean up test OSS objects if approved, and release sandbox RDS/MQ per policy. Never delete production buckets, shared DBs, or Secrets.

**Pass criteria:** the same artifact receives different configs by profile, the startup guard catches wrong environments, the app hardcodes no AccessKeys, the learner can distinguish RAM/SQL/MQ/Kubernetes permissions, and every secret/release change has a rollback procedure.

## 26. Architectural scenarios and configuration decisions

### 26.1. Same image, two cloud accounts

**Context:** a container image is built from a single Git SHA; dev and production run in two Alibaba Cloud accounts.

- The build artifact keeps the exact same image digest.
- Dev uses profile `dev`, its own ConfigMap, and an RRSA role scoped only to dev.
- Prod uses profile `prod`, its own ConfigMap, and a role trusting production.
- OSS buckets, topics, and RDS endpoints are completely separated.
- CI checks resource/account allowlists and never shares AccessKeys.
- Audit via ActionTrail, GitOps revisions, and per-environment business metrics.

**Trap:** `account-alias=prod` does not switch the principal if the default credential chain still picks up a dev AK. Enforce boundaries in RAM/OIDC.

### 26.2. Migrating Spring Boot from ECS to ACK

**Context:** Course Service runs under systemd on ECS with an instance RAM Role; the team wants to migrate to ACK for HPA.

- Migrate identity from **ECS instance role** to **ACK RRSA/OIDC ServiceAccount**.
- Do not mount a root AK as a shortcut for replacing the ECS role.
- Move non-secret config from unit `Environment` to ConfigMap/`envFrom`.
- Move DB passwords from server files to KMS → K8s Secret/configtree or a service adapter.
- Verify probes and graceful shutdown.
- Calculate `Hikari pool × max pods` to prevent connection storms.
- Test private RDS/MQ/OSS DNS and VPC endpoints from **inside the pod**.
- Audit RAM policies/owner/region; do not assume ECS SGs match ACK networking.

### 26.3. Adding MSE Nacos to a new Spring Boot app

**Context:** the team wants centralized config and dynamic refresh.

- Choose compatible Spring Boot/Spring Cloud/Spring Cloud Alibaba versions with a pinned BOM.
- With SCA 2025.1.x, use **`spring.config.import: nacos:`**, not legacy `bootstrap.yml`.
- Provision separate MSE Nacos instances/namespaces/groups/DataIds for dev and prod.
- Use private endpoints and proper authentication.
- Limit dynamic refresh to safe flags and timeouts; DB credentials/roles/regions require controlled rollouts.
- Decide policy during Nacos outages: fail-start on mandatory config vs optional fallback.

### 26.4. Secret rotation triggers prod 403s and JDBC Access Denied

**Context:** Security rotated STS/DB passwords, KMS sync succeeded, yet the app fails.

- For **Alibaba OpenAPI 403**, investigate the credentials provider chain, RAM role/STS refresh, and action policies; do not confuse with DB passwords.
- For **JDBC Access denied**, check DB secret version, mounted files, and Hikari connection recreation.
- Separate metrics for API vs SQL authentication, and roll back if needed.
- Never print old/new secrets to compare them; use version references/hashes in audits.

### 26.5. Accidental OSS media upload from staging to production

**Context:** the staging app wrote objects into the production bucket due to a copy-pasted ConfigMap.

- The strongest boundary is **ensuring the staging RAM role has no `PutObject` permission on the prod bucket**.
- Startup guards verify bucket allowlists per environment.
- Namespaces/prefixes are supporting layers, not replacements for bucket policies.
- Post-incident, inspect OSS request IDs, object ownership/versioning, reconcile data, and revoke permissions.
- Update GitOps templates so production resource names are never copied verbatim.

### 26.6. Regional failover during an outage

**Context:** Region A fails; the team changes `APP_CLOUD_REGION` to B.

**Not enough.** You need RDS replication/cutover, OSS replication, MQ message/consumer progress, KMS key/secret replicas, IAM role trust, and DNS. Changing only the region can leave the app reading DB A, writing OSS B, and publishing to MQ C. Rehearse DR before production, preserving **single-writer/fencing** and business reconciliation.

### 26.7. Spring Boot on Function Compute

**Context:** running a lightweight API on FC.

- Choose a runtime/container supporting Java/Spring Boot.
- Function env vars alter config without modifying code.
- Function execution roles supply temporary STS credentials; never hardcode secrets.
- **FC environment variables have a total size limit** (2026 docs specify 4 KB); do not use env vars as a huge config store.
- Account for RDS connections, cold starts, concurrency, and VPC access.
- If using Secrets Manager, manage rotation and avoid logging env vars.
- Separate the CI deployer role from the FC runtime role.

### 26.8. Staging profile uses real APIs without a sandbox

**Context:** the team wants to test a release before production without sufficient cloud resources.

- Isolate configuration and contract tests using mocks/Testcontainers.
- Run read-only smoke tests against minimal provisioned resources.
- If no RocketMQ/RDS/OSS sandbox exists, simulate side effects and clearly state **cloud integration is unverified**.
- Never pivot testing to production and call Create/Delete for a "quick test".
- Request budget for a small sandbox or an isolated preprod account.

## 27. Self-assessment questions

1. Is a Spring profile an Alibaba Cloud account?
2. Why can an app running the `prod` profile still call the `dev` account?
3. How do `RegionId`, endpoint, and VPC differ?
4. Why must bucket names be validated against region and account?
5. What does "build once, deploy many" mean?
6. Why must AccessKeys never be packaged in a JAR or Docker image?
7. What is the precedence order among `application.yml`, profile YAML, and environment variables?
8. Which sources do Java system properties and command-line arguments normally override?
9. What problem does `spring.config.import` solve?
10. How does ConfigTree differ from importing a YAML file?
11. By what rules does relaxed binding transform dots and hyphens?
12. Which property corresponds to `APP_CLOUD_REGIONID` vs `APP_CLOUD_REGION_ID`?
13. What advantages does `@ConfigurationProperties` have over scattered `@Value` annotations?
14. When does Bean Validation fail fast?
15. Why does `@NotBlank` on `region` not prove the region exists?
16. Why should you not return the entire config record through a REST API?
17. What happens if production accidentally enables the mock OSS adapter?
18. Does changing the Spring profile automatically change the Alibaba Cloud SDK's RAM role?
19. How can the default credential chain accidentally select a static AK?
20. What advantages does an ECS RAM Role have over static AccessKeys?
21. What does IMDSv2 protect against?
22. How does ACK RRSA/OIDC use `STS AssumeRoleWithOIDC`?
23. Does ServiceAccount RBAC automatically grant `oss:PutObject`?
24. How do Alibaba OpenAPI RAM policies differ from RocketMQ client ACLs?
25. Does an RDS database user automatically inherit an ECS RAM Role?
26. What trust/resource policies are needed in a cross-account setup?
27. Why should you not mutate a process-wide credentials provider when switching accounts?
28. How does an FC execution role differ from a deploy role?
29. How are ConfigMaps and Secrets distinguished?
30. Is Base64 in a Kubernetes Secret encryption?
31. What does KMS `ack-secret-manager` provide in ACK?
32. Does Spring Boot `configtree` automatically reload passwords when files change?
33. When a secret rotates, does HikariCP need a restart or pool renewal?
34. Why does `envFrom` on a ConfigMap not hot-update the JVM?
35. Does Nacos 2025.1.x still support `bootstrap.yml` for importing Config?
36. Does a Nacos namespace replace IAM account isolation?
37. Which properties are safe for dynamic refresh and which should trigger rolling restarts?
38. What risk does making liveness depend on RDS introduce?
39. Why shouldn't Actuator `env`/`configprops`/`heapdump` be public?
40. Which metrics help detect misconfigured roles/STS/DB settings?
41. How can HPA scaling replicas overload RDS?
42. How many attempts can multi-layer retries generate if each layer retries 3 times?
43. Why can cross-region public endpoints increase costs?
44. When staging accidentally uploads to prod OSS, which control layer must block it?
45. Is changing `RegionId` sufficient for disaster recovery?
46. Why must the CI role and runtime role be separate?
47. Does a config change need change review and rollback like a code change?
48. How can you test config in a lab without a cloud account?
49. Which negative tests prove dev cannot access production?
50. What are the acceptance criteria for a secure multi-environment Spring Boot deployment?

### 27.1. Answer hints

| Questions | Key points |
|---|---|
| 1–6 | Profile selects behavior only; account/role/network live in infrastructure; one artifact, varying config |
| 7–12 | Externalized Config precedence; ConfigTree; relaxed binding |
| 13–18 | Typed properties, validation, mock/real guards; profiles do not change IAM |
| 19–23 | Default Credentials provider, ECS instance role/IMDSv2, ACK RRSA/OIDC, Kubernetes RBAC vs RAM |
| 24–28 | SQL/MQ/API permissions differ, cross-account `AssumeRole`, FC roles |
| 29–34 | ConfigMap vs Secret/KMS, configtree does not auto-hot-reload, rolling restart |
| 35–40 | Nacos import, namespace/RBAC, refresh policy, Actuator and health |
| 41–45 | HPA×pool, retries, egress, policy boundaries, and DR state |
| 46–50 | CI/runtime separation, config approvals, mock + sandbox tests, negative permissions |

## 28. Official documentation and pre-production verification steps

Sources were cross-referenced as of **2026-11-29**. Because Alibaba Cloud, Spring Boot, and Spring Cloud Alibaba continue releasing new versions, **actual SDK/Boot/Nacos/ACK versions must be checked against the compatibility matrix at deployment time**. Buckets/topics/regions, secrets, and IAM values in examples are placeholders, not existing configurations of any real account.

### 28.1. Spring Boot config and Actuator

- [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html) — property sources, override precedence, profile-specific files, relaxed binding, config import, configtree.
- [Spring Boot — Externalized Configuration, current reference](https://docs.spring.io/spring-boot/reference/features/external-config.html) — documentation policy updates for newer Spring Boot releases, mounting secrets/config.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html) — health endpoints, access control, `env`/`configprops` sanitizer, `show-values`.
- [Spring Boot — Production-ready Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — newer endpoint configurations, security exposure checks.

### 28.2. Alibaba Cloud credentials, ECS, and ACK RRSA

- [Alibaba Cloud Java SDK V2 — Manage Credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — Credentials tool, default provider chain, ECS role, OIDC role, and STS.
- [Alibaba Cloud — Access credential best practices](https://www.alibabacloud.com/help/en/sdk/developer-reference/best-practices-for-using-access-credentials-to-access-alibaba-cloud-openapi) — ECS RAM role, ACK RRSA, local/FC STS, and avoiding hardcoded AKs.
- [Alibaba ECS — Attach an instance RAM role](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) — ECS trust/role, IMDSv2, temporary credentials.
- [Alibaba ECS — Instance metadata](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/) — region, instance identity, and metadata security.
- [Alibaba Cloud CLI — Credential configuration](https://www.alibabacloud.com/help/en/cli/configure-credentials) — STS/OIDC/Role authentication suited for CI/dev workflows.

### 28.3. Nacos and Spring Cloud Alibaba

- [Spring Cloud Alibaba 2025.x — Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — Nacos Config/Discovery and breaking changes.
- [Spring Cloud Alibaba 2025.x — Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — `spring.config.import`, Group/DataId, `refreshEnabled`, 2025.1.x drops `bootstrap.yml`.
- [Alibaba MSE — Connect Spring Cloud to Nacos](https://www.alibabacloud.com/help/en/mse/use-cases/create-a-service-registry-on-mse-for-spring-cloud-applications) — network access, service registry, namespaces. **Some snippets on that page use older Spring Boot/Spring Cloud versions**; consult the current version matrix instead of copying old BOMs.
- [Alibaba MSE — Nacos authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) — MSE Nacos client auth/extensions and credentials.

### 28.4. KMS Secrets and Function Compute

- [Alibaba KMS — Integrate KMS Secrets into ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/integrate-kms-secrets-into-ack) — `ack-secret-manager`, secret syncing, polling policy.
- [Alibaba ACK — Import KMS Secrets via ack-secret-manager](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/security-and-compliance/use-ack-secret-manager-to-import-alibaba-cloud-kms-service-credentials) — SecretStore/ExternalSecret and Kubernetes Secret synchronization.
- [Alibaba KMS — Secrets Manager Client](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client) — reading secrets securely and client setup.
- [Alibaba Function Compute — Environment variables](https://www.alibabacloud.com/help/en/functioncompute/environment-variables) — function env, AES at-rest protection, total env size limits, and role-provided runtime credentials.

### 28.5. Seven concluding principles

1. **A Spring profile is not a cloud account or cloud principal**: enforce identity and account boundaries in RAM/IaC.
2. **One immutable artifact runs across environments**, varying only external config and workload roles.
3. **Never place secrets in Git, images, raw logs, or Actuator**; use KMS/STS/RRSA and least privilege.
4. **Typed, validated config fails fast**: missing regions/secrets or invalid buckets/topics must be rejected before serving traffic.
5. **ConfigMaps, KMS sync, and Nacos refresh do not guarantee Java clients/pools auto-update**; use verified lifecycle/rollout procedures.
6. **Health, retries, HPA, and DB pools must share a capacity budget** to avoid restart storms and unexpected costs from misconfiguration.
7. **A config change is a real production change**: version, approve, smoke-test, monitor metrics, roll back, and reconcile data.

**Conclusion:** Configuring Spring Boot by environment on Alibaba Cloud is an exercise in designing **correctness, identity, networking, lifecycles, and observability**, not merely creating a few `application-dev.yml`/`application-prod.yml` files. A reliable system distinguishes accounts/roles/regions from Spring profiles, uses **`@ConfigurationProperties` and externalized configuration**, deploys to ECS/ACK/FC with **temporary credentials**, protects secrets with KMS, uses proper RDS/OSS/MQ/MSE endpoints, runs **negative tests**, manages rolling restarts when secrets rotate, and monitors costs per account. Only with auditing and rollback for both artifacts and configuration revisions can teams ship rapidly without accidentally writing data to the wrong environment or account.
