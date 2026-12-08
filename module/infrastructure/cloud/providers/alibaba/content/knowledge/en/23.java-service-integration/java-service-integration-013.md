# Building Configuration Templates Without AccessKeys or Embedded Secrets

## 1. Problem Statement: Runnable Config Templates That Never Leak Credentials

Suppose a **Java 17 / Spring Boot 3** retail service runs on **Alibaba Cloud ACK or ECS**, reads from **ApsaraDB RDS MySQL**, uploads reports to **OSS**, emits events via **EventBridge**, and fetches operational settings from **MSE Nacos**. The team wants every environment to share one immutable image and one configuration template set in Git.

Storing cloud access keys, database passwords, webhook tokens, private certificates, or credential-laden JDBC URLs directly in `application.yml`, a `Dockerfile`, or Kubernetes manifests is hazardous. A single leaked repository, exposed container image layer, verbose CI log, or unencrypted backup gives attackers the keys to read customer data or mutate infrastructure.

**The right approach:** cleanly separate **non-secret configuration** (Region, service name, bucket identifier, endpoint, timeouts, pool size) from **runtime secrets** (passwords, API tokens, private keys) and **workload identity** (RAM roles / OIDC). Source code and Git repositories hold **safe defaults or secret references only**, while actual secret values arrive at runtime through approved mechanisms. Zero real credentials appear anywhere in this lesson.

Within the **Service Integration in Java** chapter of **CLOUD_PROVIDERS_ALIBABA**, this topic ties directly into accounts, RAM, VPC, ACK/ECS, OSS, RDS, security, testing, observability, and FinOps. The focus is **producing Git-safe reference configurations without embedded AccessKeys or secret values**—without provisioning or altering live production assets.

### Learning Objectives

1. Classify **public/non-secret configuration**, **secret values**, **identity metadata**, and **sensitive operational metadata**.
2. Structure `application.yml`, `local`/`prod` profiles, `@ConfigurationProperties`, and templates containing only safe defaults.
3. Choose **RAM roles/STS**, **ECS instance roles**, or **ACK RRSA/OIDC** over static AccessKeys in code.
4. Use `credentials-java` and its default provider chain while guarding against **credential precedence overrides**.
5. Explain **KMS Secrets Manager**, `Secrets Store CSI Driver`, `ack-secret-manager`, KMS Agent, and Spring Boot mounted secrets.
6. Integrate RDS, OSS, EventBridge, and Nacos via **references** with zero embedded passwords or keys.
7. Prevent secret leaks across Spring Actuator, exceptions, logs, HTTP headers, Docker layers, CI artifacts, and Kubernetes manifests.
8. Validate configuration via **schema validation + fail-closed startup**, offline fakes, secret scanning, and negative tests.
9. Design rotation, revocation, incident response, audit trails, and least privilege.
10. Build labs, acceptance matrices, operational runbooks, and FinOps controls aligned with Alibaba Cloud realities.

**Version scope:** Examples target Spring Boot 3.x and Alibaba Cloud SDK Java V2.0 based on official guidance as of **2026-11-29**. Symbols such as `example.test`, `retail-*`, and `REPLACE_*` are strictly **fictional references**, never real accounts, keys, or live resources. Never insert any real secret value into configuration templates.

## 2. "Secretless Config" ≠ "Unauthenticated Access"

Applications still authenticate to cloud APIs and databases; **keeping secrets out of source/config** never grants anonymous access.

| Item | Example | Safe to Commit Template? | Notes |
|---|---|---|---|
| Region | `ap-southeast-1` | Yes | Non-secret, still subject to data residency |
| OSS bucket name | `retail-reports-prod` | Internal decision | Not a credential, though infra details may be internal-only |
| Event bus name | `retail-events` | Usually yes | Identifier only; RAM still enforces access |
| ECS RAM role name | `retail-report-role` | Usually yes | Not a secret; trust and access policies govern usage |
| OIDC role ARN / provider ARN | Role/provider reference | Conditionally | Identity metadata; contains no token bytes |
| OIDC token **file path** | `/var/run/secrets/...` | Yes | Path string only; never the token bytes |
| RDS hostname | `db.internal.example.test` | Controlled internal | Must never embed `user:password` in the URL |
| Database username | App read/write account | Evaluate | Not always secret, yet best kept out of public exposure |
| Database password | Credential value | **No** | Provided via KMS, file mount, or runtime secret store |
| AccessKey ID / secret | RAM credential pair | **No** | Never hardcode—even realistic-looking dummy values |
| STS session token | Short-lived credential | **No** | Short TTL does not make it safe to expose |
| OAuth/JWT bearer token | API access credential | **No** | Keep out of YAML, curl history, and logs |
| TLS private key | Signing key material | **No** | Public certs differ from private keys |
| KMS secret name / ID | `retail-prod-rds` | Conditionally | Reference only; IAM decides who may read the value |
| Timeouts / pool size | `3s`, `12` | Yes | Non-sensitive operational settings |

**Even though AccessKey IDs are not treated identically to passwords in every product**, neither an AccessKey pair nor any **secret value** belongs in a repository. This guide applies the stricter rule: **never embed any AccessKey string—even fake key-shaped placeholders**.

### 2.1. Four Data Boundaries

~~~mermaid
flowchart LR
  GIT["Git: source + safe YAML + KMS references"] --> BUILD["CI builds one immutable image"]
  BUILD --> RUN["ACK/ECS: workload identity"]
  RUN --> STS["RAM/STS temporary credentials"]
  RUN --> KMS["KMS/CSI: runtime secrets"]
  STS --> OSS["OSS / EventBridge APIs"]
  KMS --> DB["RDS DB authentication"]
~~~

*There is no pipeline path from "Git → real secret values."* Git stores **configuration references**, while the runtime platform issues identities and mounts secrets dynamically. Read access to Git never grants read access to KMS secrets.

## 3. Core Principles for Secretless Configuration Design

1. **One artifact, multiple environments:** deploy the exact same binary/image across dev, staging, and prod—never bake environment passwords into builds.
2. **Separate configuration from secrets:** operational settings live in YAML/Nacos; secrets arrive at runtime.
3. **Identity-based access:** use workload RAM roles and auto-refreshing STS instead of static AccessKeys.
4. **Least privilege:** scope roles to exact APIs/resources and restrict KMS policies by secret name.
5. **Fail closed:** missing mandatory credentials/secrets must fail startup or disable the feature—never fall back silently to another environment's key.
6. **Zero secret logging:** never dump raw `Environment`, full config objects, signed URLs, or auth headers.
7. **Explicit precedence:** control config/credential resolution order so leftover env vars never override workload roles.
8. **Rotation-ready:** apps handle STS refreshes and DB credential rotations without editing code in Git.
9. **Contract tests:** local mode uses H2/fakes offline; cloud integration tests run against approved sandboxes.
10. **Auditability:** audit who edits references, role bindings, KMS policies, and deployments without ever storing secret values.

### 3.1. Common Leak Surfaces Even When `application.yml` Is Clean

| Surface | Risk |
|---|---|
| `.env`, `.env.prod` | Accidentally committed or pasted into tickets |
| Git history | Secrets deleted from `HEAD` remain in older commits |
| Docker `ARG` / `ENV` | Baked into image metadata, layers, or build history |
| CI logs / artifacts | `env`, `printenv`, verbose build reports, debug dumps |
| Kubernetes `Secret` manifest with Base64 `data` | **Base64 is encoding, not encryption** |
| `kubectl describe pod`, process env | Exposes env vars and CLI args to authorized viewers |
| Spring `/actuator/env`, `/configprops` | Exposes values if `show-values` is misconfigured |
| Stack traces / SDK debug logs | Prints signed headers, bodies, URLs, or paths |
| RDS JDBC URLs | Embeds username/password if formatted improperly |
| OSS signed URLs | Query string carries time-limited bearer capability |
| Test fixtures / snapshots | Accidental copy-paste of real payloads or tokens |
| Plaintext Nacos config | Readable/exportable by config operators |

**Do not rely solely on regex secret scanners.** A webhook URL carrying a token query param looks nothing like an AccessKey. Review both **data flows and formats**, not just key names.

## 4. Recommended Repository Layout: Templates Only

~~~text
retail-report-service/
  src/main/java/
    com/example/retail/
      RetailApplication.java
      config/
        RetailCloudProperties.java
        AlibabaClientConfiguration.java
      adapter/
        OssReportStorageAdapter.java
        EventBridgePublisherAdapter.java
  src/main/resources/
    application.yml               # Safe defaults and references
    application-local.yml         # H2 + fake cloud adapters
    application-prod.yml          # Strict prod import/reference only
  deploy/
    deployment.yaml               # ServiceAccount/CSI references only
    secret-provider-class.yaml    # KMS secret ID reference, no secret value
  .gitignore                      # Local secret files and build artifacts
  README.md                       # Configuration contract, no credentials
~~~

In this **STEP 4** lesson, this directory tree is an **illustrative layout inside Markdown**, not files created in the workspace. In real CI, the repo holds valid templates and references with zero credential values.

### 4.1. Every Secret Does Not Need an Environment Variable

Choose delivery per security policy:

- **Cloud APIs:** use the default provider chain **only when sources are controlled**, or explicit OIDC/ECS role providers.
- **RDS:** KMS Secrets Manager Client / Secrets JDBC client, or CSI-mounted files loaded via `configtree:`.
- **Nacos Config:** store non-sensitive settings; if secrets are unavoidable, enable MSE KMS encryption and strict ACLs.
- **TLS private keys:** mount via KMS/secret volumes with tight file permissions and rotation—never bake into images.
- **External webhook tokens:** manage in KMS/secrets manager with expiration and revocation rather than static YAML.

## 5. `application.yml`: Shared Template Free of Keys or Passwords

~~~yaml
# src/main/resources/application.yml
spring:
  application:
    name: retail-report-service
  profiles:
    default: local

server:
  shutdown: graceful

retail:
  cloud:
    region: ${RETAIL_CLOUD_REGION:ap-southeast-1}
    oss:
      bucket: ${RETAIL_REPORT_BUCKET:retail-reports-local}
      prefix: reports/
    events:
      bus: ${RETAIL_EVENT_BUS:retail-events-local}
    client:
      connect-timeout: 2s
      read-timeout: 5s
      retry-max-attempts: 2
  reports:
    page-size: 500
    max-csv-bytes: 65536

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
  health:
    probes:
      enabled: true

logging:
  level:
    root: INFO
    com.example.retail: INFO
~~~

**Important points:**

1. Every entry is **non-secret** or a valueless placeholder—no AccessKeys, passwords, client secrets, `Authorization` headers, or private keys.
2. `spring.profiles.default: local` is safe only if **the `local` profile never touches production cloud resources**—and production deploys must never silently fall back to `local` if `SPRING_PROFILES_ACTIVE=prod` is forgotten.
3. `RETAIL_REPORT_BUCKET` is a **resource identifier**, not a credential, though internal infra names may still be restricted publicly.
4. `include: health,info,prometheus` is illustrative; lock down Prometheus scraping with network/ingress controls rather than exposing it to the Internet.
5. `management.endpoint.env/configprops.show-values: never` adds defense in depth—and better yet, **do not expose `/env` or `/configprops` over HTTP at all**.
6. `retry-max-attempts` is an **application policy property**; do not assume Alibaba SDKs automatically read it unless your adapter binds it explicitly.

### 5.1. Why Avoid `${PASSWORD:changeme}` or `${TOKEN:demo}`?

Spring placeholders allow colon-delimited fallback defaults. Putting a default like `changeme` on a secret can let production **boot up using a weak or bogus credential** instead of failing closed. Always omit fallback defaults on required secrets (or require mounted secret files and fail on boot). Never commit `dummy-secret` defaults that risk shipping in a release.

### 5.2. Keep Cloud Endpoints Out of Business Logic

Region, bucket, event bus, JDBC hostnames, and timeouts belong strictly in the **configuration / composition root**, never passed dynamically from REST callers into `OSSClient` or `EventBridgeClient`. This prevents SSRF, cross-Region mistakes, and accidental data exfiltration.

## 6. `application-local.yml`: Developing and Testing Without Cloud Credentials

~~~yaml
# src/main/resources/application-local.yml
retail:
  adapters:
    cloud-mode: fake
  cloud:
    oss:
      bucket: retail-reports-local
    events:
      bus: retail-events-local

spring:
  datasource:
    url: jdbc:h2:mem:retail_local;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
  sql:
    init:
      mode: never
~~~

**Use H2/fakes strictly in `local`/unit-test profiles**: in-memory H2 does not replicate MySQL/RDS isolation levels, locking, or SQL quirks. `cloud-mode: fake` is a **custom application property** controlling which adapter beans load—not a built-in Spring Boot flag. Include the H2 dependency appropriately and wire adapters with `@ConditionalOnProperty`.

A well-designed `local` profile needs **no** `ALIBABA_CLOUD_ACCESS_KEY_ID`, **no** `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, and **no** RAM permissions, running tests completely offline from production OSS and RDS. Never hit real cloud resources just to confirm YAML parses.

## 7. `application-prod.yml`: References Only in Production

~~~yaml
# src/main/resources/application-prod.yml
spring:
  config:
    # Fail startup if required mount is missing.
    import: "configtree:/run/secrets/retail-report/"
  datasource:
    url: ${RETAIL_RDS_JDBC_URL}
    driver-class-name: com.mysql.cj.jdbc.Driver
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3s

retail:
  adapters:
    cloud-mode: alibaba
  cloud:
    region: ${RETAIL_CLOUD_REGION}
    oss:
      bucket: ${RETAIL_REPORT_BUCKET}
    events:
      bus: ${RETAIL_EVENT_BUS}
~~~

`configtree:/run/secrets/retail-report/` points to a **platform-mounted volume directory**, holding zero secret bytes in Git. If the directory is missing, Spring Boot fails startup cleanly instead of booting with empty credentials. Actual file contents are mounted at runtime by the **platform/secrets provider**, never written in this guide or Git.

### 7.1. Secret File Names and Property Binding

~~~text
/run/secrets/retail-report/
  spring.datasource.username
  spring.datasource.password
~~~

Under Spring Boot **`configtree:`**, each filename maps to a property name and its **file contents** become the runtime value. The listing above shows only **filenames**, never contents—operators populate values via KMS/CSI or approved secret injectors. **Filenames are metadata; file contents are secrets** protected by OS permissions, RBAC, and roles.

### 7.2. When Mounts Are Unavailable at Boot

Do not casually switch to `optional:configtree:` in production—it masks broken secret mounts. Configure startup ordering or sidecar/CSI mount readiness so secrets are ready before the JVM starts. Where apps must survive transient KMS outages, implement an explicit **bounded TTL cache / last-known-good policy** rather than falling back to insecure local defaults.

### 7.3. Profile Activation Safeguard

Set `spring.profiles.active` from the **deployment/platform layer** rather than inside profile-specific files. Never allow production to silently fall back to `local` when the env var is omitted. Enforce `SPRING_PROFILES_ACTIVE=prod` and `retail.adapters.cloud-mode=alibaba` in CI/admission policies and startup preflight checks.

## 8. `@ConfigurationProperties`: Fail Fast on Invalid Config

Avoid scattering dozens of `@Value("${...:default}")` fields across services—they hide missing settings and complicate audits. Use Spring Boot's **type-safe `@ConfigurationProperties`** paired with **Bean Validation** to enforce Region, bucket, timeout, and retry constraints:

~~~java
// file: config/RetailCloudProperties.java
package com.example.retail.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "retail.cloud")
public record RetailCloudProperties(
        @NotBlank String region,
        @Valid @NotNull Oss oss,
        @Valid @NotNull Events events,
        @Valid @NotNull Client client) {

    public record Oss(@NotBlank String bucket, @NotBlank String prefix) {}
    public record Events(@NotBlank String bus) {}

    public record Client(
            @NotNull Duration connectTimeout,
            @NotNull Duration readTimeout,
            @Min(1) @Max(5) int retryMaxAttempts) {}
}
~~~

~~~java
// file: RetailApplication.java
package com.example.retail;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class RetailApplication {
    public static void main(String[] args) {
        SpringApplication.run(RetailApplication.class, args);
    }
}
~~~

Add `spring-boot-starter-validation` for `jakarta.validation` in Spring Boot 3. Notice there are zero AccessKey, token, or password fields on this record—sensitive credentials stay in **dedicated secret-backed bindings**. Even for non-secret records, avoid habitually logging `properties.toString()`, in case a future field carries sensitive metadata.

### 8.1. Spring Validation Does Not Replace Production Policy

`@NotBlank` catches empty buckets, not buckets belonging to the wrong account or Region. Combine Bean Validation with environment allowlists, RAM policies, and **admission checks**. In production, assert `retail.adapters.cloud-mode` equals `alibaba` so `fake` can never slip into live traffic by mistake.

## 9. Workload Identity via RAM Roles Instead of Static AccessKeys

Match authentication sources to runtime environments:

| Environment | Recommended Method | Prerequisites |
|---|---|---|
| Developer laptop | Approved short-lived login/STS provider, or pure fakes | Sandbox isolation; zero root keys |
| ECS | **ECS instance RAM role** | Role trusting ECS, scoped policy, role attached to instance |
| ACK | **RRSA / OIDC RAM role per Kubernetes `ServiceAccount`** | OIDC provider, matching subject trust policy, add-on/webhook |
| FC / SAE | Platform workload execution role / identity | Service-specific RAM policy |
| CI/CD | Identity federation / short-lived STS | Trusted pipeline identity / role grants |
| External providers | OIDC federation or scoped STS | Trust policy, short TTL, external ID / conditions |

**RAM roles put zero AccessKeys in Git.** Workloads fetch **short-lived STS credentials** from the identity plane at runtime to sign cloud calls. STS tokens are still runtime secrets—never print them to stdout or return them over HTTP.

### 9.1. Why Short-Lived STS Does Not Replace Security Reviews

An overly broad role like `oss:*` on all buckets remains dangerous even if tokens expire hourly. Restrict **actions, resource ARNs, and network/source conditions** on both trust and access policies. Separate **read-only reporting** roles from **write-report** roles across dev and prod, and never share one broad ECS node role across unrelated ACK Pods.

## 10. Default Credential Provider Chain in Alibaba Cloud Java SDK V2

Per **Manage credentials** docs (2026-06-21), `credentials-java` walks a **default provider chain** in precedence order, letting identical Java code run locally, on ECS, and on ACK—provided you understand **which source wins**:

| Typical Order | Source Checked | Risk |
|---|---|---|
| 1 | JVM system properties with AccessKey/STS | Stale keys in `JAVA_TOOL_OPTIONS` hijack identity |
| 2 | Environment variables with AccessKey/STS | Node/CI env vars shadow workload roles |
| 3 | OIDC RAM role (`ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE`) | Bad trust policy or ARN breaks OIDC |
| 4 | Shared profile file (`~/.aliyun/config.json`) | Stray profile in container image/host swaps identity |
| 5 | ECS instance RAM role via IMDS | Broad node role shouldn't replace RRSA in multi-tenant ACK |
| 6 | Credentials URI | URI must be trusted, never client-controlled |

Exact ordering can vary across **SDK V1, V2, async providers, and minor releases**—verify your **exact pinned package docs**. Under ACK RRSA, the three OIDC variables hold **identifiers and a file path**, never raw token bytes.

### 10.1. Initializing the Java OpenAPI Client Without Keys

~~~java
// Java SDK V2/OpenAPI style: default credential resolver, zero AccessKeys.
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

public final class AlibabaOpenApiClientConfig {
    public static Config configFor(String endpoint) throws Exception {
        if (endpoint == null || !endpoint.endsWith(".aliyuncs.com")) {
            throw new IllegalArgumentException("Endpoint is not approved");
        }
        Client identity = new Client();  // Default credential provider chain.
        return new Config()
                .setCredential(identity)
                .setEndpoint(endpoint);
    }
}
~~~

This snippet shows the **generic Alibaba Cloud OpenAPI SDK V2** pattern (e.g., ECS OpenAPI), not Java OSS SDK V2 or a specific EventBridge data client. Note that checking `endsWith(".aliyuncs.com")` alone is **not sufficient SSRF defense**—arbitrary cloud endpoints can target the wrong service or Region. Production code should match against a **strict endpoint allowlist in deployment config** alongside TLS hostname verification.

### 10.2. Why Instantiate the Credentials Client Once?

`new com.aliyun.credentials.Client()` caches and refreshes STS credentials internally; sharing it as a **singleton** prevents repeated STS token fetches, throttling, and extra latency. Never construct a fresh credentials client per HTTP request or per OSS object, and close lifecycle resources on shutdown per SDK docs.

### 10.3. Risk of Stale Keys Overriding Workload Identity

Because the default chain checks JVM system properties and environment variables **before** OIDC roles, an ACK Pod carrying RRSA plus leftover static env keys will **silently ignore RRSA**. Guard against this at startup:

~~~java
// Production startup preflight; NEVER log discovered values.
private static void rejectStaticCloudKeysInProduction() {
    var env = System.getenv();
    boolean hasStaticCloudKey =
            env.containsKey("ALIBABA_CLOUD_ACCESS_KEY_ID")
            || env.containsKey("ALIBABA_CLOUD_ACCESS_KEY_SECRET");
    boolean hasSystemPropertyKey =
            System.getProperties().containsKey("alibabacloud.accessKeyId")
            || System.getProperties().containsKey("alibabacloud.accessKeySecret");
    if (hasStaticCloudKey || hasSystemPropertyKey) {
        throw new IllegalStateException(
                "Static cloud credential source forbidden in production");
    }
}
~~~

This is an **opinionated policy check for RRSA/ECS-role workloads**, not a universal requirement for every Alibaba Cloud setup. Run it **before building API clients** alongside security policies eliminating static AKs—never log discovered values. If an integration intentionally injects short-lived STS via env vars, adjust the policy to separate temporary STS from static AccessKeys.

### 10.4. IMDSv2 for ECS Instance Roles

For ECS instance roles, `credentials-java` supports IMDSv2 and `ALIBABA_CLOUD_IMDSV1_DISABLED=true` to block fallback to legacy IMDSv1. Rely on the SDK's provider rather than writing raw IMDS HTTP calls in app code, and still defend the metadata endpoint against SSRF and shared-host privilege creep.

## 11. ACK RRSA: Per-Pod Cloud API Permissions

**RAM Roles for Service Accounts (RRSA)** lets Kubernetes workloads exchange a projected **OIDC `ServiceAccount` token** for temporary RAM role credentials via **STS `AssumeRoleWithOIDC`** instead of inheriting the underlying ECS node role. ACK documentation (2026-10-13) highlights that Pod-level isolation prevents co-located Pods on the same node from sharing overly broad node permissions.

~~~mermaid
sequenceDiagram
  participant P as Spring Boot Pod
  participant SA as K8s ServiceAccount / OIDC token
  participant STS as Alibaba STS
  participant API as OSS / EventBridge OpenAPI
  P->>SA: Read projected token FILE path
  P->>STS: AssumeRoleWithOIDC(roleArn, token)
  STS-->>P: Temporary credentials
  P->>API: Signed API request
  API-->>P: Response / requestId
~~~

**Key inputs:**

- `ALIBABA_CLOUD_ROLE_ARN`: permitted RAM role ARN.
- `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`: cluster OIDC provider ARN.
- `ALIBABA_CLOUD_OIDC_TOKEN_FILE`: **filesystem path** to the projected token file, never token bytes.
- Pod `serviceAccountName`: binds the Pod to its workload identity.
- IAM resource policies: restrict access solely to required OSS prefixes, EventBridge buses, or KMS secrets.

Never copy token files into Git, container images, or CI artifacts. When RRSA role/OIDC trust fails, **fail closed with an explicit identity error** instead of falling back to a broad node role.

### 11.1. Platform Setup Workflow for RRSA

1. Enable RRSA/OIDC on the ACK cluster where supported.
2. Create a **RAM role** with a trust policy scoped to the exact OIDC issuer, namespace, and `ServiceAccount` subject.
3. Attach **least-privilege access policies** for OSS, KMS, and EventBridge.
4. Create a dedicated Kubernetes `ServiceAccount` for `retail-report-service`.
5. Let `ack-pod-identity-webhook` or the cluster's supported token projection mechanism inject the OIDC role references and token path **with zero AccessKeys**.
6. Deploy the Pod referencing that `serviceAccountName` and verify signed sandbox calls.
7. Enable ActionTrail auditing for role assumptions and API calls where supported.

**Never guess annotation keys from memory:** injector labels, Kubernetes versions, and ACK editions vary. Generate manifests using your platform's current ACK documentation, then verify the OIDC env vars and token **path** exist without printing token contents.

### 11.2. RRSA Does Not Authenticate MySQL Databases

RRSA authenticates **Alibaba Cloud APIs**, not password-based `jdbc:mysql://...` RDS connections. Database authentication still relies on **KMS Secrets Manager, the Secrets JDBC client, mounted secret files**, or supported DB auth modes. Keep **cloud control-plane identity** distinct from **database data-plane authentication**.

## 12. ECS Instance RAM Roles and Non-Kubernetes Deployments

For Java processes running directly on ECS:

1. Create a RAM role trusting ECS, scoped to exact OSS/KMS/EventBridge resources.
2. Attach the role to the **ECS instance** and verify hardened instance metadata access.
3. Keep AccessKeys out of `application-prod.yml` and systemd units.
4. Let the Java SDK default chain (or explicit ECS role provider) fetch STS credentials from instance metadata.
5. Guard processes/IMDS against SSRF; if unrelated apps share one host, prefer containers/workload isolation over an oversized node role.
6. Verify STS token refresh across expiry windows—a 2-minute smoke test never proves long-running refresh works.

A systemd `EnvironmentFile` holding non-secret config should carry only Region, endpoints, and feature flags—never AccessKeys or DB passwords. Deliver process secrets from KMS via tightly permissioned files/agents rather than CLI arguments.

## 13. Distinguishing OSS Java SDK V2 from Alibaba OpenAPI SDK V2

Java projects often carry multiple "V2" dependencies:

| Component | Typical Maven / Namespace | Credential Mechanism |
|---|---|---|
| Generic Alibaba Cloud **OpenAPI SDK V2** | `com.aliyun.credentials.Client`, `com.aliyun.teaopenapi.models.Config` | `new Client()` + default chain/role |
| **OSS SDK for Java 2.0** | `com.aliyun:alibabacloud-oss-v2`, `com.aliyun.sdk.service.oss2.OSSClient` | OSS SDK V2 `CredentialsProvider` |
| OSS SDK for Java 1.x | `com.aliyun.oss.OSS` / `OSSClientBuilder` | Distinct API and exception hierarchy |
| RDS MySQL access | MySQL JDBC / Hikari / `JdbcTemplate` | Database account, not OSS SDK credentials |
| MSE Nacos Config | Spring Cloud Alibaba / Nacos client | Nacos identity; KMS encryption needs client support |

**OSS SDK V2 does not accept `tea-openapi.Config`** directly. When OSS SDK V2 needs role-based credentials, wire the appropriate **`CredentialsProviderSupplier` + `credentials-java` bridge** matching your pinned SDK version rather than assuming environment providers handle RRSA automatically. Never put literal AccessKey strings into builders even if quickstart docs show them for local experimentation.

### 13.1. OpenAPI Composition Root Example

~~~java
// Pseudocode bean configuration for generated service SDKs.
@Configuration
class CloudApiConfig {
    @Bean
    com.aliyun.credentials.Client cloudCredentialResolver() throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    com.aliyun.teaopenapi.models.Config ecsApiConfig(
            com.aliyun.credentials.Client identity) {
        return new com.aliyun.teaopenapi.models.Config()
                .setCredential(identity)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
    }
}
~~~

This is a **composition-root fragment** needing Spring imports and pinned dependencies. Do not wire an ECS client inside a reporting app unless it truly calls ECS APIs—the ECS endpoint merely illustrates a generated **service client**. Production deploys select approved regional endpoints with DNS/TLS verification.

## 14. KMS Secrets Manager: Keeping Secrets Out of Git

**Alibaba Cloud Key Management Service (KMS) Secrets Manager** stores secrets by Region with versioning, access policies, and KMS key encryption, offering `GetSecretValue`, auditing, and rotation for supported secret types. 2026 documentation covers **Secrets Manager Client SDK 2.0**, the **Secrets JDBC client**, **KMS Agent**, and CSI integration.

~~~mermaid
flowchart TD
  GIT["Git: safe configuration + secret IDs"] --> DEPLOY["Deployment config only"]
  DEPLOY --> CSI["CSI / KMS Agent / Secrets Manager Client"]
  ROLE["ACK RRSA / ECS RAM Role"] --> CSI
  CSI --> KMS["KMS: encrypted secret versions"]
  CSI --> APP["Spring runtime: short-lived sensitive value"]
  APP --> DB["RDS authentication"]
~~~

| Config Field | Store in Git? | Reason |
|---|---|---|
| Secret name / ID | Conditionally | Reference pointer only, no secret value |
| KMS endpoint / Region | Yes | Routing metadata, not a password |
| KMS key ID | Conditionally | Identifier, not raw key bytes |
| Secret version reference | When needed | Aids deployment pinning and recovery |
| RAM role ARN | Conditionally | Identity metadata gated by trust policy |
| Actual password / token / private key | **No** | KMS/runtime only |

**Never embed PII in KMS secret names**, and still lock down repository access because architecture metadata can be sensitive. Grant workloads `kms:GetSecretValue` strictly on **specific secret IDs**—never `AliyunKMSFullAccess` just to fetch one DB password.

### 14.1. Secrets Manager Client SDK V2

2026 **Secrets Manager Client** docs list `com.aliyun:alibabacloud-secretsmanager-client-v2` supporting OIDC/ECS RAM roles and the default chain alongside caching and retries; pin versions from release notes. Verify authentication mode compatibility rather than assuming SDK V2 supports every legacy V1 mechanism (such as `ClientKey`).

### 14.2. Not Every App Needs the KMS SDK Directly

When the platform mounts secrets as protected **files**, Java apps can load them via Spring `configtree:` without importing KMS SDKs. However, if DB credentials rotate while the app is running, you need the **Secrets JDBC client or an explicit dynamic refresh strategy** managing connection pools rather than reading files once on boot.

## 15. Choosing How to Deliver Secrets to ACK Pods

| Mechanism | Where Secrets Reside | Pros | Limitations |
|---|---|---|---|
| **CSI Secrets Store** mounting KMS directly | Files inside Pod | Nothing committed; can avoid K8s `Secret` objects | File updates do not auto-refresh Spring beans |
| `ack-secret-manager` / ExternalSecrets | K8s `Secret` synced from KMS | Works with apps expecting K8s Secrets | Plain copies live inside Kubernetes API/etcd |
| **KMS Agent** sidecar | Local HTTP + in-memory cache | No KMS SDK inside business code | Adds sidecar, token file, and lifecycle management |
| **Secrets Manager Client** | JVM memory/cache | Rotation-aware Java API/cache | Requires SDK integration and RAM grants |
| Manually managed K8s `Secret` | Kubernetes API/volume | Broadly compatible | Base64 is unencrypted; manual rotation |
| Env vars sourced from `Secret` | Process environment | Simple | Can leak in diagnostics; static for process lifetime |
| Secrets in `application.yml` | Git/image/logs | Zero security benefits | **Strictly forbidden** |

CSI-mounted files pair cleanly with **Spring Boot `configtree:`** for many apps, provided you plan **startup, refresh, rotation, and revocation**. File mounts do not create zero risk—any compromised process sharing read permissions on that file can still read it.

## 16. `SecretProviderClass`: Manifests Holding KMS References Only

ACK's **csi-secrets-store-provider-alibabacloud** (updated 2026-09-21) supports `provider: alibabacloud`, `objectType: kms`, and `objectAlias`. Below is a **reference-only template pointing to two generic KMS secrets** producing files aligned with Spring `configtree:`:

~~~yaml
# deploy/secret-provider-class.yaml — reference only
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: retail-report-kms
  namespace: retail-prod
spec:
  provider: alibabacloud
  parameters:
    objects: |
      - objectName: "retail-prod-rds-user"
        objectType: "kms"
        objectAlias: "spring.datasource.username"
      - objectName: "retail-prod-rds-password"
        objectType: "kms"
        objectAlias: "spring.datasource.password"
~~~

**Zero secret values appear in this manifest**—only KMS entry names and file aliases. Prerequisites for it to work:

1. Cluster has compatible **Secrets Store CSI Driver** and Alibaba Cloud provider installed.
2. Provider's RAM role (ideally RRSA) can read those specific KMS secret IDs.
3. Both generic secrets exist in KMS in the target Region and each stores a single plain value.
4. File aliases mount at `/run/secrets/retail-report/`; inspect **filenames only**—never print contents in terminals.
5. Spring binds `spring.datasource.username` and `spring.datasource.password` from filenames.
6. Verify file permissions, rotation sync, and connection pool behavior on credential changes.

### 16.1. KMS-Managed RDS Secrets Are Often JSON

A **KMS-managed RDS secret** typically holds JSON containing `AccountName` and `AccountPassword`. **Never** map `objectAlias: spring.datasource.password` directly to a JSON secret thinking the raw file is a plain password. For managed RDS secrets, use the **Secrets JDBC client** or a schema-aware secure parser without logging the JSON. The two-file generic pattern above applies strictly when **separate raw username/password values** are coordinated with database rotation.

### 16.2. Base64 Does Not Encrypt Kubernetes Secrets

Kubernetes `Secret.data` uses Base64 encoding, **not encryption**. Never commit Base64-encoded `data` into Git even in a file named `secret.yaml`. If syncing KMS secrets into K8s `Secret` objects at runtime, enable etcd encryption, RBAC, network restrictions, and auditing. Direct CSI mounts **without K8s Secret sync** avoid keeping plaintext copies in etcd.

## 17. ACK Deployment YAML Holding References, Not Secrets

~~~yaml
# deploy/deployment.yaml — SAMPLE ONLY; substitute approved image/endpoint before applying.
# Platform must pre-create namespace, ServiceAccount, CSI provider, and KMS secrets.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: retail-report-service
  namespace: retail-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: retail-report-service
  template:
    metadata:
      labels:
        app: retail-report-service
    spec:
      serviceAccountName: retail-report-workload
      containers:
        - name: report-service
          image: registry.example.test/retail-report-service:1.0.0
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: RETAIL_CLOUD_REGION
              value: ap-southeast-1
            - name: RETAIL_REPORT_BUCKET
              value: retail-reports-prod
            - name: RETAIL_EVENT_BUS
              value: retail-events
            - name: RETAIL_RDS_JDBC_URL
              value: "jdbc:mysql://db.internal.example.test:3306/retail"
          volumeMounts:
            - name: runtime-secrets
              mountPath: /run/secrets/retail-report
              readOnly: true
            - name: writable-tmp
              mountPath: /tmp
          resources:
            requests:
              cpu: 200m
              memory: 512Mi
            limits:
              memory: 1Gi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: runtime-secrets
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: retail-report-kms
        - name: writable-tmp
          emptyDir:
            medium: Memory
            sizeLimit: 128Mi
~~~

**Zero AccessKeys, passwords, JWTs, or tokens** appear in this manifest. `registry.example.test` and `db.internal.example.test` are **reserved placeholder domains**, not runnable production targets. CPU/memory limits and JDBC pool settings are illustrative—tune via load testing. In production, add `runAsNonRoot`, seccomp profiles, immutable image digests, `NetworkPolicy`, `PodDisruptionBudget`, and quotas per platform standards.

### 17.1. Why Does `serviceAccountName` Show No OIDC Token?

ACK's RRSA webhook and Kubernetes `TokenRequest`/projected volumes supply the OIDC token **at Pod runtime**. Git needs only the `ServiceAccount`/role metadata, never token bytes. If a Pod fails to receive its RRSA binding, **fail production startup** and fix the role/trust/webhook rather than falling back to a permissive ECS node role.

### 17.2. Is `readOnly` Enough to Protect Mounted Secrets?

`readOnly: true` prevents containers from modifying mounted files, **not from reading them**. Enforce tight UID ownership/file modes, avoid mounting the secret volume into unrelated sidecars, restrict `kubectl exec`/debug access, isolate `ServiceAccount`s per app, and avoid running Pods as root.

### 17.3. File Refresh Does Not Automatically Refresh Hikari Passwords

CSI can update mounted files on rotation, yet **Spring Boot `configtree:` binds properties at startup**, and HikariCP retains initialized credentials. Pair rotation with **controlled rolling restarts or dynamic credential refresh**, monitoring new/active connections and error budgets. When K8s Secrets are injected as environment variables, running processes **never see updated env values** without restart.

### 17.4. Templates Do Not Install CSI Drivers or RRSA Automatically

This Deployment only **references** `retail-report-kms` and `retail-report-workload`. If add-ons or secrets are missing, the Pod stays in `ContainerCreating` or fails Spring startup—which matches **fail closed**. Never hardcode a quick K8s `Secret` in the manifest just to force the Pod to `Running`.

## 18. KMS Agent and Secrets Manager Client for Dynamic Secret Refresh

### 18.1. KMS Agent Sidecar

Per 09/2026 docs, **KMS Agent** acts as a local HTTP caching proxy fetching KMS secrets over TLS, compatible with **RRSA** on ACK. It typically listens on loopback and authenticates the app via a **runtime token file**, keeping KMS SDK code out of business modules. Still, protect the token file, restrict sidecar privileges, manage lifecycle/health, and prevent secret values from entering access logs.

### 18.2. Secrets Manager Client SDK

When Java apps need versioned lookup or restart-free secret refresh, wire **Secrets Manager Client V2** using a RAM role, bounded cache TTL, rotation policy, and retries—strictly in the infrastructure/configuration root, never calling `GetSecretValue` inside domain logic. Any `last-known-good` fallback must be bounded and approved so revoked credentials are not cached indefinitely.

### 18.3. Never Call KMS on Every HTTP Request

Calling KMS `GetSecretValue` at 1,000 HTTP requests/s hits quotas, spikes latency, and runs up bills. Start with caching/automatic refresh and a **singleton secret/credential client**, balanced against fast revocation targets and memory hygiene—never cache secrets with an infinite TTL.

## 19. RDS MySQL and Rotating Passwords

RDS data-plane authentication is **separate** from RAM STS credentials used for OSS/OpenAPI calls. Password-authenticated JDBC clients still require a password at runtime; even when source templates contain zero secret values, **RDS still requires valid credentials**.

### 19.1. KMS RDS Secret Rotation Models

| Model | Behavior | Impact |
|---|---|---|
| **Single-account managed** | KMS rotates the password of one DB account | Brief transition window where old credentials fail |
| **Dual-account managed** | Alternates between two DB accounts | Better HA when driver/app supports dual-account rotation |
| Generic text secret | KMS stores a raw password string | Requires an external runbook syncing DB password edits |

**Updating a generic KMS secret value does not automatically alter an RDS user's password.** KMS provides the **Secrets JDBC client** for database rotation with matching account schemas; verify compatibility with your exact JDBC driver and connection pool before production.

### 19.2. Testing Rotation at Runtime

1. Connect to sandbox RDS using KMS-managed credentials.
2. Drive synthetic read/write load through a bounded connection pool.
3. Trigger rotation following the **sandbox runbook**.
4. Observe active/new connections, auth errors, pool wait times, and latency.
5. Verify dynamic credential refresh or rolling restart policies.
6. Never dump DB passwords or `GetSecretValue` responses into logs to "verify" rotation.
7. Approve production rollout only after proving RTO and error budgets pass.

### 19.3. Never Put Passwords in the JDBC URL

Keep JDBC URLs strictly to host, port, database, and approved TLS/driver flags. Avoid `user:password@host`, CLI flags, or secret query parameters that leak in process listings and exception stack traces; pass credentials cleanly via DataSource runtime secret binding.

## 20. MSE Nacos Config: Never Store Plaintext Passwords

MSE Nacos manages **configuration**, release history, namespaces, groups, canary rules, and cross-environment sync. However, **MSE Configuration encryption** docs (updated 2026-09-01) explicitly note Nacos configs are **stored in plaintext by default** unless encryption is enabled. Never paste DB passwords, AccessKeys, or webhook tokens into regular Nacos YAML.

### 20.1. Non-Secret Nacos Configuration Example

~~~yaml
# Nacos Data ID: retail-report-common.yaml
# Group: RETAIL_SERVICE; Namespace: project-dev
retail:
  reports:
    page-size: 500
    export-enabled: true
    expected-completion-hour: 7
  cloud:
    client:
      retry-max-attempts: 2
      connect-timeout: 2s
~~~

These are purely operational settings—zero passwords, tokens, or keys. **Nacos namespaces, groups, and Data IDs are organizational identifiers**, not security guarantees; enforce Nacos authentication, TLS, and least-privilege access.

### 20.2. Spring Cloud Alibaba Nacos Import

~~~yaml
# Alternative fragment for application-prod.yml when using the Nacos Config starter.
spring:
  config:
    import:
      - "configtree:/run/secrets/retail-report/"
      - "nacos:retail-report-common.yaml?group=RETAIL_SERVICE&refreshEnabled=true"
  cloud:
    nacos:
      config:
        server-addr: ${MSE_NACOS_SERVER}
        namespace: ${MSE_NACOS_NAMESPACE}
~~~

**Do not duplicate `spring.config.import` from Section 7**: this fragment shows the combined alternative when Nacos is enabled. Confirm version compatibility across **Spring Boot, Spring Cloud Alibaba, and the Nacos Config starter**. Note `refreshEnabled=true` does not mean Hikari pools, SDK clients, and `@ConfigurationProperties` all reload identically without restart or `@RefreshScope` considerations.

### 20.3. When Encrypted Nacos Configuration Is Required

MSE offers **KMS-backed encryption** requiring matching MSE Nacos editions, client/plugin versions, and KMS keys:

1. Provision the KMS key/policy and bind it to MSE Nacos per docs.
2. Enable **Data Encryption** when creating the config using the `cipher-` Data ID prefix per docs.
3. Run the compatible client extension decrypting via an authorized runtime role.
4. Enable TLS, namespaces, auditing, and change-history reviews.
5. Test caching/refresh/revocation, noting **decrypted plaintext still resides in JVM memory**.

**Encrypted Nacos config is not automated RDS password rotation.** Keep rotating DB passwords in KMS Secrets Manager / Secrets JDBC client while keeping feature flags, endpoints, timeouts, and secret references in Nacos.

### 20.4. Risks of Syncing Config Across Environments

MSE supports syncing configs across namespaces and Regions. Syncing dev config to prod can accidentally overwrite **buckets, endpoints, retention rules, or permissions**. Enforce diff approvals, canaries, environment guards, and narrow Nacos operator roles.

## 21. OSS, EventBridge, FC: Commit Endpoints and Identity References Only

| Service | Safe to Commit (Internal) | Runtime Identity | Never Commit |
|---|---|---|---|
| OSS | Region, bucket, prefix, timeouts | RRSA/ECS role → STS | AccessKeys, signed URLs |
| EventBridge | Region, event bus name, schema version | RAM role/STS | Long-lived event publisher tokens |
| Function Compute | Region, function/alias, invoke timeout | Workload invoke role | Invocation secrets/tokens |
| RDS | JDBC hostname, database, pool size | KMS DB secret / Secrets JDBC client | Passwords |
| MSE Nacos | Server address, namespace/group/Data ID | Nacos auth / KMS plugin | Plaintext passwords |
| SLS | Project/Logstore, retention | RAM role / agent identity | Sensitive ingestion tokens |

### 21.1. Adapter Configuration vs. Credential Material

Adapters read Region, bucket, and timeouts from `RetailCloudProperties` and receive **credential resolvers/clients** via Spring DI. Domain services and DTOs never accept AccessKeys as method arguments or carry credential strings.

### 21.2. Generic OpenAPI Java V2 Client

~~~java
com.aliyun.credentials.Client identity =
        new com.aliyun.credentials.Client();
com.aliyun.teaopenapi.models.Config clientConfig =
        new com.aliyun.teaopenapi.models.Config()
                .setCredential(identity)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
~~~

Zero AccessKeys. Note `ecs.ap-southeast-1.aliyuncs.com` is **strictly an illustrative ECS endpoint**—never point EventBridge or OSS clients to ECS endpoints. Service-specific clients require their matching dependencies; OSS Java V2 uses its own `CredentialsProvider`.

### 21.3. Never Pass Tokens in URLs

Avoid callback URLs carrying tokens in query parameters: they leak into proxy logs, browser histories, and distributed traces. Pull external tokens from the secret store and send them via **`Authorization` headers or HMAC signatures** with strict log redaction and rotation.

## 22. Spring Boot Property Precedence Can Override Clean Config

Spring Boot merges packaged YAML, profile YAML, external imports, environment variables, JVM `-D` system properties, and CLI flags according to **property source precedence**. Higher-precedence overrides can subvert clean defaults in Git.

### 22.1. Override Hazards

`retail.cloud.oss.bucket` might look safe in Git while a wrong `RETAIL_REPORT_BUCKET` env var in the Deployment writes to another bucket. Worse, `-Dspring.datasource.password=...` passed on the JVM command line overrides mounted secrets and appears in OS process lists. Audit **CI/CD variables, Pod env vars, JVM options, Nacos configs, and launch scripts**—not just YAML files.

### 22.2. Production Preflight: Fail Closed

~~~text
assert active profile includes prod, excludes local/test
assert cloud adapter mode == alibaba
assert Region, bucket, eventBus match deployment allowlist
assert required configtree mount exists and has restricted permissions
assert RRSA variables/token path exist if ACK, or ECS role policy if ECS
assert unexpected static AccessKey sources are absent
assert unsafe Actuator show-values/debug is not enabled
then initialize SDK clients and mark application ready
~~~

Implement this **pseudocode** using configuration validation, bean initialization checks, and platform admission controllers (without forcing OIDC checks onto ECS roles). Missing mandatory secrets must **halt startup** or fail the dependent capability per policy.

### 22.3. Using `optional:` Is a Risk Decision

`optional:configtree:` hides missing secret mounts and leaves APIs limping along half-broken. For mandatory RDS connections, **always use non-optional imports**. Reserve `optional:` strictly for truly optional features backed by health/readiness reporting, feature flags, and tests.

## 23. Hardening Spring Actuator and Runtime Diagnostics

Per Spring Boot Actuator docs, `/actuator/env` and `/actuator/configprops` can expose sensitive values. `show-values` accepts `never`, `when-authorized`, or `always`—**never set `always` in production**.

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
  health:
    show-details: when-authorized
~~~

Beyond omitting `/env` and `/configprops`:

- Lock down the management port/interface via VPC, `NetworkPolicy`, ingress, and Spring Security.
- Never expose `/heapdump`, `/threaddump`, `/logfile`, `/httpexchanges`, or unauthenticated JMX—memory dumps contain live secrets.
- Never log `System.getenv()`, the full Spring `Environment`, SDK client configs, or raw HTTP headers.
- Mask `Authorization`, `Cookie`, signed URLs, STS tokens, and database connection properties.
- Strictly limit who can `kubectl exec`, attach debuggers, download crash dumps, or query SLS logs.

### 23.1. Actuator Masking Does Not Cover Every Surface

Actuator sanitization does not scrub secrets from **JVM heaps, custom app logs, core dumps, exception messages, CI artifacts, or process environments**. One careless `log.debug(clientConfig.toString())` leaks far more than `/actuator/env`.

## 24. `.gitignore` and Secret Scanning

`.gitignore` stops only **untracked files**—it never scrubs secrets already committed in Git history, image layers, PR comments, or build logs. Combine pre-commit hooks, CI secret scanners, and branch protection.

~~~gitignore
# .gitignore example; intentionally no secrets inside.
.env
.env.*
!.env.example
*.p12
*.pfx
*.pem
*.key
*.jks
*.keystore
local-secrets/
secrets/
target/
build/
*.hprof
heapdump*
~~~

This ignore list is intentionally strict: legitimate public PEM certificates or test fixtures should receive **explicitly reviewed exceptions** rather than allowing all `*.pem` files indiscriminately. Any committed `.env.example` may list **variable names and descriptions only**—never real values or AccessKey-shaped placeholders.

### 24.1. Defense in Depth Across CI/CD Checks

| Layer | What to Inspect | Blind Spots |
|---|---|---|
| IDE / pre-commit | Secret regexes, private key headers, entropy | False positives |
| CI repository scan | PR diffs and relevant Git history | Misses runtime-injected secrets |
| Container image scan | Image layers, `ENV`/`ARG`, build history | Misses SLS logs |
| Kubernetes/Helm/IaC policy | `Secret` `data`/`stringData`, literal env secrets, open endpoints | Cannot verify KMS values exist |
| Runtime verification | Actuator, logs, headers, mounts, STS roles | Inspects deployed environments only |
| Credential inventory | Orphaned RAM AccessKeys, KMS secret owners, rotation status | Requires account-wide audits |

Tools like Gitleaks or TruffleHog should run pinned versions with reviewed allowlists—and **never echo matched secret values into CI logs**; emit only file/line, detector rule, masked fingerprint, and owner.

### 24.2. When a Secret Leaks into Git

1. **Revoke and rotate immediately** at the cloud/DB provider—do not wait for a PR to merge.
2. Scope blast radius by auditing ActionTrail, CloudMonitor, and SLS logs.
3. Scan forks, PR artifacts, caches, container images, and downstream consumers sharing that credential.
4. Update role/secret references and deploy rotated credentials safely.
5. Rewrite Git history per org policy where needed, **never treating history rewrites as a substitute for rotation**.
6. Document the incident, owner, and preventive guardrails.

## 25. CI/CD: Building Images Without Secrets

~~~mermaid
flowchart LR
  PR["PR: code + safe YAML"] --> SCAN["Secret/dependency/IaC scans"]
  SCAN --> TEST["Unit tests + config validation"]
  TEST --> BUILD["Build image with no credentials"]
  BUILD --> SBOM["SBOM / image signing / provenance"]
  SBOM --> DEPLOY["Deploy with OIDC/STS + KMS references"]
  DEPLOY --> SMOKE["Sandbox security smoke tests"]
  SMOKE --> APPROVE["Production approval"]
~~~

### 25.1. CI Security Checklist

1. Authenticate pipelines via **OIDC identity federation / temporary STS** rather than long-lived AccessKeys stored in CI variables.
2. Never pass DB passwords or cloud AccessKeys via Docker `ARG`, `Dockerfile` `ENV`, build contexts, or Helm values.
3. Never enable `set -x` or print `env`, `printenv`, debug client configs, or response headers where credentials exist.
4. Lock down CI artifact stores, build caches, registries, retention, and access logs.
5. Build **one immutable image** and promote by digest from staging to production.
6. Deployment manifests contain only `ServiceAccount`, KMS references, and non-secret configs.
7. Admission policies block production from running `local` profiles or unapproved buckets/Regions.
8. Negative tests prove roles fail closed outside scope—never "fix" failing tests by swapping in root credentials.

### 25.2. Terraform, Helm, and Pipeline State

Terraform `sensitive = true` masks selected CLI outputs **without keeping secrets out of Terraform state files**. Passing passwords via `helm --set` leaks them into shell histories and Helm release metadata. Keep IaC focused on **KMS secret IDs, role policies, and `SecretProviderClass`**, leaving actual values to dedicated secrets administration workflows.

## 26. Rotation, Revocation, and Compromised Credential Response

**Rotation** provisions a new credential; **revocation** invalidates the old credential; **rollout/refresh** switches running apps onto the new credential. These are **three distinct steps**:

~~~mermaid
flowchart LR
  NEW["Generate / activate new secret version"] --> TEST["Canary retrieval & authentication"]
  TEST --> ROLL["Refresh app / rolling update"]
  ROLL --> VERIFY["Verify all new connections"]
  VERIFY --> REVOKE["Revoke old credential"]
  REVOKE --> AUDIT["Audit / cleanup history"]
~~~

### 26.1. RDS Password Rotation Runbook

1. Inventory all apps, Pods, replicas, and connection pools using the DB account.
2. Confirm whether the KMS managed secret uses **single-account or dual-account** rotation and check downtime budgets.
3. For dual-account setups, verify the SDK/driver's account-alternation behavior.
4. Trigger rotation per the approved runbook without pasting passwords into terminals or logs.
5. Confirm the new KMS version, driver/CSI refresh, and healthy new DB connections.
6. Canary first, rolling forward or back within error budgets.
7. Revoke the old credential per policy and confirm zero lingering old-credential auth failures.
8. Log timestamps, roles, RDS host, KMS secret ID, and audit links **without storing secret values**.

### 26.2. STS Refreshes Automatically Yet Can Still Fail

STS tokens expire and providers refresh them ahead of expiry. If STS endpoints fail or OIDC/role trust breaks, SDKs raise auth errors. Never configure clients to reuse expired tokens indefinitely or fall back to static keys baked into images; apply bounded retries/circuit breakers, pause unsafe jobs, and alert owners.

### 26.3. Incident Response When an AccessKey Leaks

This is a security incident, not a routine config tweak:

- Immediately disable/revoke the leaked AccessKey and create a least-privilege replacement identity.
- Audit ActionTrail API calls, RAM trust modifications, and accessed resources.
- Check whether KMS secrets or data were read and rotate downstream credentials accordingly.
- Rebuild any images/configs that embedded the key and purge caches/artifacts per policy.
- Hunt down every occurrence across Git history, PRs, CI logs, and Helm/Terraform state.
- Audit sibling environments sharing keys to stop recurrence.

Never paste leaked credentials into chat, tickets, or incident reports—record only a **masked fingerprint** and audit metadata.

## 27. Secretless Observability

Apps must prove identity and secret plumbing work without leaking values:

| Relatively Safe Metric / Log Field | Purpose |
|---|---|
| `service`, `environment`, `region` | Locate failures quickly |
| `credentialSource=oidc` or `ecs-role` | Verify expected workload identity path |
| `credentialRefreshSuccess`/`Failure` | Alert ahead of STS expiry |
| `secretMountReady` boolean | Detect missing CSI mounts |
| `kmsGetSecretSuccess`/`Failure` | Track KMS reachability without logging content |
| `dbAuthFailureCount` | Spot out-of-sync rotation |
| `cloudRequestId` | Correlate SDK and Alibaba logs |
| `stsAssumeRoleLatency` | Track token-exchange latency |
| `outboundApiStatus` / `retryCount` | Monitor quotas and timeouts |
| `configReleaseId` / `imageDigest` | Detect configuration drift |

### 27.1. Safe Structured Log Example

~~~json
{
  "service": "retail-report-service",
  "environment": "prod",
  "region": "ap-southeast-1",
  "operation": "cloud-client-initialization",
  "credentialSource": "oidc-role",
  "status": "READY",
  "correlationId": "req-example-42",
  "durationMs": 184
}
~~~

This is **illustrative JSON** containing zero credentials. Avoid logging exact token expiry timestamps if combining fields leaks session identity unless permitted by policy. Keep **metric label cardinality low**—never put tokens, request IDs, ServiceAccount token paths, secret values, or signed URLs into Prometheus labels.

### 27.2. SLS, ARMS, CloudMonitor, ActionTrail

- **SLS:** store redacted structured logs with retention, Logstore ACLs, and alerts.
- **ARMS:** trace Java services while stripping headers/bodies containing credentials.
- **CloudMonitor:** monitor KMS/OSS/RDS/API error and latency metrics where supported.
- **ActionTrail:** audits cloud control-plane events (e.g., RAM role/KMS policy edits); do not assume data-plane `GET`/`PUT` objects are logged unless explicitly configured.
- **KMS audit logs:** record secret ID/role, status, version, and rotation events—never secret values.

### 27.3. Testing "Zero Secret Logging" Explicitly

Do not trust generic regex redactors untested; inject a **synthetic non-credential marker** in tests, exercise logging and exception paths, and scan generated logs/artifacts to verify:

1. `Authorization` HTTP headers are redacted.
2. KMS `GetSecretValue` payloads never appear.
3. Spring `Environment` and Actuator endpoints hide values.
4. JDBC drivers/pools never print passwords inside exceptions.
5. Signed OSS URL query strings are masked.
6. Heap/core dumps cannot land in public artifact storage.

## 28. FinOps: Secretless Does Not Mean Free

Replacing static AccessKeys with RAM roles, STS, and KMS lowers breach risk and simplifies rotation while introducing per-layer usage and quotas:

~~~text
Runtime operating cost =
  ACK/ECS compute + network
  + KMS instance/gateway/secret reads/cache/rotation service
  + SLS/ARMS logging/tracing
  + OSS/RDS/EventBridge API/data charges
  + retry or incident overhead
  + cross-Region transfers if enabled
~~~

### 28.1. Caching KMS Reads Often Dictates Cost

Suppose 10 Pods each serve 100 requests/s. Fetching KMS **on every HTTP request** generates:

\[
10 \times 100 = 1{,}000\ \text{KMS secret reads/s}.
\]

Refreshing each Pod **once every 5 minutes** where appropriate yields:

\[
10 / 300 \approx 0.033\ \text{reads/s at steady state}.
\]

This is purely **request-volume arithmetic**, not a universal TTL rule. Factor in restart bursts, cache TTLs, revocation SLAs, KMS quotas/pricing, and version checks. When KMS Agent or Secrets Manager Client caches internally, avoid stacking extra polling loops in application code.

### 28.2. Never Cut Security Corners to Shrink Bills

- Never disable mandatory audit logs just to cut SLS ingestion.
- Never slash KMS key or DB backup retention below policy.
- Never revert to static AccessKeys "to reduce STS calls."
- Never turn off etcd encryption to simplify operations.
- Never share one RAM role across 50 Pods purely for convenience.
- Never disable rotation because the app lacks refresh logic—fix and test the integration.

### 28.3. Assign Billing Ownership

Tag KMS, ACK, RDS, OSS, and SLS resources by environment and owner. Measure **cost per secured business transaction** or report generated—not just `GetSecretValue` counts. Failures from expired credentials often trigger cloud API retry storms far costlier than proper KMS caching.

## 29. Case Study: Migrating a Three-Environment App to Secretless Config

**Fictional setup:** `retail-report-service` runs on ACK (2 dev, 3 staging, 6 prod Pods). Previously `application-prod.yml` held static cloud keys and DB passwords (omitted intentionally here). The goal is standardizing configuration **without altering business features**.

### 29.1. Target Architecture

~~~mermaid
flowchart TB
  GIT["Git: application YAML + KMS secret IDs only"] --> IMG["One Java 17/Spring Boot 3 image"]
  IMG --> ACK["ACK Pods per environment"]
  ACK --> RRSA["ServiceAccount-specific RAM role via OIDC/STS"]
  ACK --> CSI["CSI mounts DB secret files from KMS"]
  RRSA --> OSS["OSS private reports bucket"]
  RRSA --> EB["EventBridge event bus"]
  CSI --> RDS["RDS MySQL database"]
  ACK --> NACOS["MSE Nacos non-secret config"]
  ACK -. "redacted metrics/logs" .-> SLS["SLS/ARMS"]
~~~

### 29.2. Before and After Comparison

| Criterion | Before (Anti-Pattern) | After |
|---|---|---|
| Cloud identity | Static credentials in config | RRSA RAM role / STS |
| RDS password | Baked into image / Git | KMS / CSI / Secrets JDBC at runtime |
| Config changes | Rebuild image containing secrets | Non-secret Nacos/ConfigMap + KMS versions |
| Local development | Required live cloud access | H2 + offline fake adapters |
| Secret rotation | Edit YAML, commit, redeploy | KMS rotation + controlled refresh/restart |
| Pod isolation | Shared broad node role | Scoped per-`ServiceAccount` role |
| Auditing | Unclear who edited credentials | KMS, RAM, and CI audit trails |
| Breach blast radius | Potentially account-wide | Bounded to specific role and resource policies |

### 29.3. Migration Order

1. Inventory every secret location: Git, Dockerfiles, Helm values, Nacos, CI variables, configs, and logs.
2. Provision per-environment least-privilege roles and test denied actions.
3. Provision KMS secrets per security workflow and configure CSI / Secrets JDBC.
4. Create shared `application.yml` and reference-only `application-prod.yml`.
5. Verify local fake/H2 tests run 100% offline with zero credential literals.
6. Enable RRSA and Secrets Store CSI in ACK sandbox/staging with approval.
7. Canary one Pod verifying OSS/RDS/EventBridge calls, STS refresh, and DB rotation.
8. Promote the immutable image digest with reviewed Deployment and `SecretProviderClass`.
9. Revoke legacy static keys and scan images/history—never keep old keys around "for quick rollback."
10. Roll back via approved image/config/role references, never by restoring revoked AccessKeys.

### 29.4. Verifiable End State

**Zero secrets in Git, images, manifests, or plaintext Nacos**; production runs cleanly via roles and KMS; missing KMS/STS fails closed; logs and Actuator pass redaction checks; rotation honors SLOs with clear cost ownership.

## 30. Lab 1: Creating a Clean Spring Boot Configuration Template Set

**Goal:** Author Git-ready config files that a reviewer can audit end-to-end **without encountering any AccessKey or secret value**.

**Prerequisites:** No Alibaba Cloud account required; use an IDE, Spring Boot starter, or paper review.

### 30.1. Requirements

1. Design `application.yml` with Region, placeholder/reference OSS bucket, service name, timeouts, and retry policy.
2. Design `application-local.yml` using H2 and fake OSS/EventBridge adapters.
3. Design `application-prod.yml` enforcing a **mandatory `configtree:` mount**, env-sourced RDS JDBC URL, and `alibaba` cloud mode.
4. Ensure zero secret values, AccessKey-shaped strings, DB passwords, or auth headers appear in all three files.
5. Write `.gitignore` excluding `.env`, private keys/keystores, local secret directories, and heap dumps.
6. Implement validated `RetailCloudProperties` binding.
7. Explain why a missing `@ConfigurationProperties` field must fail startup in production.
8. Write a check blocking `SPRING_PROFILES_ACTIVE=local` in production.

### 30.2. Verification Matrix

| Check | Expected |
|---|---|
| `spring.application.name` present | Yes |
| Region/bucket/event bus references present | Yes |
| Timeout/retry budgets defined | Yes |
| AccessKey ID/secret values present | **No** |
| DB password literals present | **No** |
| Private key PEM contents present | **No** |
| Prod `configtree:` directory mandatory | Yes |
| Local fake/H2 makes zero cloud calls | Yes |
| Actuator `show-values: never` set | Yes |

### 30.3. Review Exercise

If a teammate adds `spring.datasource.password` with a **default value** in `application.yml`, why is that risky even if the value only works in staging? Your answer should cover **property precedence, profile inheritance, copy/paste mistakes, and Git history**.

## 31. Lab 2: Spring Boot Local Mode Without Cloud Credentials

**Goal:** Prove application core logic and unit tests run with zero cloud permissions.

### 31.1. Execution

1. Define business `ReportStorage` and `EventPublisher` ports.
2. Implement `InMemoryReportStorage` and `InMemoryEventPublisher` fakes under the `local` profile.
3. Wire an H2 in-memory datasource or fake repository.
4. Run the test suite in a clean environment containing **zero cloud credential sources**.
5. Generate a T-1 report using fakes, store CSV bytes in memory, and inspect the fake outbox event.
6. Assert `cloud-mode=fake` creates zero `OSSClient` or EventBridge cloud beans.
7. Inject invalid config (blank Region, negative timeout, blank bucket) and assert **startup validation fails**.
8. Repeat with `prod` active and the mandatory secret mount absent in an isolated test: startup must fail rather than falling back to `local`.

### 31.2. Test-Driven Pseudocode

~~~java
// JUnit-style pseudocode; requires project imports and test dependencies.
@Test
void localUseCaseDoesNotNeedCloudIdentity() {
    ReportStorage store = new InMemoryReportStorage();
    ReportId id = ReportId.random();
    StoredReport ref = store.saveCsv(id, "id,total\nr-1,100\n");
    assertEquals("id,total\nr-1,100\n", store.readCsv(ref));
}

@Test
void invalidRegionOrBucketFailsConfiguration() {
    // Start Spring context with invalid non-secret test properties,
    // assert configuration binding/validation failure.
}
~~~

`ReportId`, `StoredReport`, `ReportStorage`, and fakes are **illustrative domain/test types** to implement in your project. Never add real cloud credentials just to get local tests passing.

## 32. Lab 3: Least-Privilege RRSA Pod on ACK

**Prerequisites:** ACK sandbox with RRSA enabled and platform-managed approved roles/workload identities. **Never** create AccessKeys or root user credentials.

### 32.1. Paper Design First

| Resource | Lab Example |
|---|---|
| Cluster namespace | `retail-lab` |
| `ServiceAccount` | `retail-report-lab` |
| RAM role | `retail-report-lab-role` |
| OIDC trust subject | Exact lab `ServiceAccount`/namespace |
| OSS bucket | Assigned private sandbox bucket |
| Allowed operation | Read one demo object in the lab prefix |
| Denied operation | Delete objects or read another bucket |
| Worker credentials | OIDC token projection → STS |

### 32.2. Steps

1. Platform team enables RRSA/OIDC and binds a trust policy strictly to the **lab namespace/`ServiceAccount`**.
2. Use an OIDC-capable `credentials-java` version; rely on the default chain **with zero static AKs in env** (or an explicit approved OIDC provider).
3. Deploy the Pod with `serviceAccountName=retail-report-lab` and zero AccessKey Secrets mounted.
4. Confirm the **token file path** and role ARN metadata exist without running `cat` on the token.
5. Execute one allowed read via the sandbox adapter.
6. Attempt a controlled denied operation; confirm `AccessDenied`—**never "fix" with `FullAccess`**.
7. Scale Pods 1→2 and confirm both assume the scoped role with zero secrets logged.
8. If allowed, run across an STS expiry boundary to verify automatic token refresh.
9. Collect redacted evidence: `serviceAccount`, role, Region, result code, and `requestId`.

### 32.3. Acceptance Criteria

- Zero AccessKeys in Kubernetes manifests, container images, or Java code.
- Role fails to read resources outside its prefix/scope.
- Zero credentials printed during startup or debugging.
- Projected token file path mounts cleanly and runtime STS refreshes work.
- Misconfigured trust fails closed with clear errors instead of falling back to node roles.

## 33. Lab 4: CSI / KMS Secret Mounts and Spring `configtree:`

**Goal:** Deploy a Pod referencing KMS secrets without placing any database password in manifests.

**Prerequisites:** Platform/security has provisioned KMS, Secrets Store CSI Driver + Alibaba provider, and RRSA in sandbox; learners **never author secret values** in Git or lab answers.

### 33.1. Exercises

1. Review `SecretProviderClass` from Section 16: two KMS `objectName`s and aliases.
2. Review the `Deployment` in Section 17: `serviceAccountName`, CSI volume, `readOnly` mount, `SPRING_PROFILES_ACTIVE`.
3. Confirm the provider's namespace/RAM role holds `kms:GetSecretValue` strictly on those resources.
4. Confirm **filenames** `spring.datasource.username` and `spring.datasource.password` appear inside the mount.
5. Never run `cat`, `xxd`, or `base64` to view file contents.
6. Verify Spring Boot `configtree:` binds credentials to the sandbox RDS `DataSource`.
7. Remove `SecretProviderClass` on a test Pod and confirm fail-closed behavior (no silent fallback).
8. Simulate KMS unavailability to observe mount/refresh errors, health status, and alerts.
9. Test file rotation, separating **CSI file refresh** from **JDBC pool credential refresh**.
10. Record evidence using only approved resource IDs, timestamps, and `OK`/`FAIL` statuses.

### 33.2. Questions to Answer

- If a KMS secret holds `AccountName`/`AccountPassword` JSON, can it mount directly as `spring.datasource.password`? **No**.
- When the CSI driver refreshes a mounted file, does a running Spring Boot app update HikariCP automatically? **Not by default**.
- If `secretObjects` syncs into a K8s `Secret`, do values end up in etcd? **Yes**, requiring etcd encryption and RBAC.
- If `SecretProviderClass` names the wrong KMS secret, should you add a literal password to the Deployment? **No**—fix the reference or permissions.

## 34. Lab 5: CI and Secret Scanning Without Real Credentials

**Goal:** Catch insecure configs using synthetic test markers without risking real credentials.

### 34.1. Fixtures and Rules

Instead of fabricating AccessKey-shaped dummies, use explicit **non-credential test markers**:

~~~text
SCAN_TEST_MARKER_ONLY_DO_NOT_USE
NOT_A_PASSWORD_VALUE
NO_REAL_TOKEN_IN_THIS_LAB
~~~

Use these strictly for **redaction and validation unit tests**, never real data. Real scanners may ignore non-key strings—test scanners using **vendor-provided test patterns or approved detection fixtures**, never real or usable tokens.

### 34.2. Pipeline Acceptance Checks

1. Run scanning across source files, relevant Git diffs/history, and container images.
2. Test a sample policy violation: add `spring.datasource.password` with a **non-empty literal** and confirm policy checks reject the key/value class even for synthetic values.
3. Verify CI output prints only file/line/detector rather than echoing entire matched secrets.
4. Test that a `Dockerfile` containing sensitive `ARG`/`ENV` keys is rejected by policy.
5. Test that a Kubernetes `Secret` manifest committing `data`/`stringData` in Git is rejected even though Base64-encoded.
6. Test that an untracked `.env` stays ignored by `.gitignore`, while noting `.gitignore` **cannot erase Git history**.
7. Test that production Deployments referencing approved KMS secret IDs and role ARNs pass.
8. Inspect images/artifacts to verify zero `.env`, keystores, `.hprof` heap dumps, or private keys exist.
9. Simulate an exception waiver review requiring security approval, justification, and expiration.
10. Keep all secret values out of CI logs and test evidence.

### 34.3. What Secret Scanners Cannot Prove

Scanners cannot prove **RAM roles are least-privilege**, **KMS policies are tight**, **HikariCP handles rotation**, **Actuator endpoints are locked down**, or **runtime logs strip signed URLs**. Always pair scanning with sandbox negative tests and security reviews.

## 35. Lab 6: Rotation and KMS/STS Outage Drill

**Goal:** Prove the app handles credential rotation and secret-plane outages within SLOs without falling back to embedded secrets.

### 35.1. Scenario

Simulated setup: 3 ACK Pods, dedicated RRSA role, KMS-managed RDS secret, HikariCP pool, and a report API hitting RDS + OSS.

| Condition | Expected Behavior |
|---|---|
| Normal startup | Pods assume scoped role, CSI mounts secrets, DB connects |
| Sandbox role trust removed | STS `AssumeRole` fails, alerts fire, zero fallback to static AK |
| KMS `GetSecretValue` times out | Bounded retries/unhealthy status; zero secrets logged |
| Single-account DB password rotation | Brief 5xx window possible; measured and bounded |
| Dual-account DB secret rotation | App/driver alternates accounts per policy, cutting downtime |
| CSI updates file while Hikari holds old secret | New connections may fail until pool refresh/restart |
| Restricted `oss:GetObject` scope | Returns `AccessDenied` with `RequestId`; zero privilege escalation |
| Reusing revoked credential | Rejected cleanly; never reads plaintext backups |
| Pod restarts post-rotation | Picks up latest secret version, not stale image values |
| App code rollback | Never resurrects revoked AccessKeys |

### 35.2. Drill Steps

1. Record baseline SLOs, RDS pool metrics, and cloud API success rates.
2. Inspect secret cache TTLs and provider refresh intervals without printing values.
3. Rotate the **sandbox** RDS/KMS secret per runbook while watching all 3 Pods.
4. Track DB auth errors and new Hikari connection failures.
5. Confirm all Pods use the new credential via **auth health signals**, never by reading the password.
6. Verify roll-forward/rollback within error budgets.
7. Inject a brief STS/KMS outage under an **approved chaos policy**—never disrupt shared KMS.
8. Verify alerts, owners, runbooks, and zero static-key fallback.
9. Audit SLS, ARMS, and Actuator output for zero leaked values.
10. File an incident/cost/quota report with remediations.

### 35.3. Deliverables

| Artifact | Content |
|---|---|
| Timeline | UTC start/end timestamps for rotation and refresh/restart windows |
| Metrics | 401/403/5xx rates, DB pool waits, STS/KMS retry rates |
| IAM | Scoped roles/trusts/secret IDs and negative test results |
| Security | Proof zero credentials appeared in Git or logs |
| Operations | Observed RTO, rollback/runbook notes, owner |
| Cost | KMS read volume, SLS ingestion, restart/rollout overhead |

## 36. Secretless Configuration Acceptance Matrix

| ID | Check | Required Outcome |
|---|---|---|
| CFG01 | `application.yml` in Git | Zero AccessKeys, passwords, or token values |
| CFG02 | `application-local.yml` | Runs H2/fakes with zero cloud credentials |
| CFG03 | `application-prod.yml` | References only; mandatory `configtree:` |
| CFG04 | `spring.profiles.default=local` in prod | Admission/preflight blocks wrong active profile |
| CFG05 | Missing `RETAIL_CLOUD_REGION` in prod | Fails config validation |
| CFG06 | Missing mounted secret dir in prod | Fails startup; zero fallback |
| CFG07 | Literal `spring.datasource.password` in Git | Rejected by secret/IaC policy |
| CFG08 | JWT/private key in `.env.example` | Rejected by scan/review |
| CFG09 | Deleted secret still in Git history | Triggers rotation + incident response, not `.gitignore` |
| CFG10 | Credentials in `Dockerfile` `ARG`/`ENV` | Rejected by image policy |
| CFG11 | Password passed via `helm --set` | Rejected due to release/history exposure |
| CFG12 | Base64 `Secret.data` committed in Git | Policy rejects; Base64 is not encryption |
| CFG13 | `SecretProviderClass` with secret names only | Approved after review |
| CFG14 | CSI driver/provider missing | Pod fails volume mount with clear alert |
| CFG15 | Wrong KMS secret name | Fails closed; zero hardcoded fallback |
| CFG16 | CSI alias `spring.datasource.password` | Spring `configtree:` binds raw password cleanly |
| CFG17 | Managed RDS secret is JSON | Never treated as raw password string directly |
| CFG18 | `readOnly` CSI volume | Container cannot modify secret files |
| CFG19 | Non-root file permissions | Readable solely by intended app user |
| CFG20 | Mounted file rotated, Spring not refreshed | Test detects stale Hikari pool credentials |
| CFG21 | Env-injected K8s Secret rotated | Process keeps old env until restarted |
| CFG22 | Pod sets `serviceAccountName` | Injects RRSA/OIDC identity |
| CFG23 | Pod receives OIDC token path | Never logs or `cat`s token bytes |
| CFG24 | Trust scoped to exact `ServiceAccount`/namespace | Other Pods denied on `AssumeRole` |
| CFG25 | Static env AccessKey competes with OIDC | Startup preflight blocks unexpected static keys |
| CFG26 | Valid OIDC role with zero static keys | OpenAPI client authenticates smoothly |
| CFG27 | ECS app with instance role | Needs zero static AccessKeys in systemd config |
| CFG28 | IMDSv1 fallback banned by policy | Enforces IMDSv2 where supported |
| CFG29 | RRSA broken while node holds broad role | Fails closed; never falls back to node role |
| CFG30 | OSS SDK V2 given Tea OpenAPI `Config` | Caught as mismatched SDK family |
| CFG31 | `DefaultCredentialsProvider` rebuilt per HTTP call | Caught in review/caching tests |
| CFG32 | RAM role grants `oss:GetObject` on lab prefix only | `oss:DeleteObject` returns `AccessDenied` |
| CFG33 | Role reads out-of-scope KMS secret | Denied and audited |
| CFG34 | Read-only RDS user attempts write | Permission denied |
| CFG35 | Wrong-Region EventBridge bus | Adapter fails clearly rather than cross-routing |
| CFG36 | Plaintext Nacos config stores DB password | Rejected by config policy |
| CFG37 | MSE encrypted config missing client plugin | Integration test fails cleanly for remediation |
| CFG38 | Dev→prod Nacos sync points at dev bucket | Blocked by approval/preflight |
| CFG39 | Spring Actuator `/env` | Disabled publicly and `show-values: never` |
| CFG40 | Public `/actuator/heapdump` | Rejected by security test |
| CFG41 | App logs echo synthetic secret marker | Fails redaction test |
| CFG42 | SDK exception contains signed URL | Log sanitizer masks query/token |
| CFG43 | CI scanner flags secret | Reports masked location/fingerprint, not raw line |
| CFG44 | STS token expires and rotates | Provider refreshes without source edits |
| CFG45 | KMS `GetSecretValue` times out | Bounded retry + alert; zero static-key fallback |
| CFG46 | Single-account RDS rotation | Connection errors/downtime measured |
| CFG47 | Dual-account RDS rotation | Driver compatibility tested before relying on it |
| CFG48 | KMS Agent sidecar token file missing | Local auth fails closed; zero bypass |
| CFG49 | 10 Pods refresh KMS simultaneously | Caching/quotas/bursts monitored |
| CFG50 | Staging digest promoted to prod | Only runtime references change |
| CFG51 | Staging app references prod role | Environment isolation blocks access |
| CFG52 | Config `toString()` dumped to logs | Caught by review/lint/tests |
| CFG53 | Password query param in JDBC URL | Rejected by policy |
| CFG54 | Secrets inside Terraform state | Never treat `sensitive=true` as full encryption |
| CFG55 | KMS rotates, client keeps hitting auth errors | Pool refresh/restart runbook handles it |
| CFG56 | Git secret leak discovered | Revoked/rotated + audited, not merely history-rewritten |
| CFG57 | KMS read bill spikes | Alerts/caching tuned without disabling IAM |
| CFG58 | PII in resource IDs | Caught in data-classification review |
| CFG59 | `retail.adapters.cloud-mode=fake` in prod | Startup/admission fails closed |
| CFG60 | Missing owner, retention, or rollback plan | Blocked from production approval |

**Acceptance evidence:** masked Git diff/history scan reports, config validation tests, KMS/CSI role & resource IDs, Pod identity startup evidence, allowed/denied cloud API traces, JDBC rotation results, metrics/alerts, IAM policy diffs, SLS redaction logs, image digests, and change tickets. **Never collect raw tokens or passwords as "evidence."**

## 37. Operational Troubleshooting Runbooks

### 37.1. Spring Reports Missing Property / `ConfigDataLocationNotFoundException`

1. Verify actual active profile: `prod` vs. `local`/`test`.
2. Confirm `application-prod.yml` is loaded and `spring.config.import` points to the exact `configtree:` path.
3. Inspect CSI volume **filenames** without printing contents.
4. Check file permissions, container UID, `SecretProviderClass`, and namespace.
5. Check property source precedence across env vars, JVM `-D` flags, and external files.
6. Never add a fallback password or `optional:` just to turn startup green.

### 37.2. `unable to get credentials from any of the providers in the chain`

1. Confirm **SDK family and version** (OpenAPI V2, OSS V2, or KMS Secrets Client).
2. Confirm ECS instance role or ACK `ServiceAccount` attachment.
3. For RRSA, verify OIDC provider ARN, role ARN, and token **path** exist without opening the token.
4. Check STS endpoint, VPC/DNS/`NetworkPolicy`, OS clock skew, and trust conditions.
5. Check whether unexpected static env sources exist in the chain **without logging values**.
6. On ECS, verify IMDSv2 access and role attachment.
7. Fix IAM, trust, or networking—never hardcode an AccessKey.

### 37.3. `AccessDenied` on OSS / KMS / EventBridge

1. Collect masked operation/resource ID, Region, `RequestId`, error code, and role ARN.
2. Audit RAM role policies, KMS secret/key policies, and OSS bucket policies.
3. Confirm resource ARN, prefix, bus, and namespace match deployment config.
4. Distinguish missing IAM permissions from network timeouts or wrong credential resolution.
5. Run one **intentional negative test** confirming least privilege.
6. Never attach `AdministratorAccess` or `AliyunKMSFullAccess` to a read-only workload.

### 37.4. CSI `FailedMount` or `ContainerCreating`

1. Confirm `SecretProviderClass` name and namespace match the Pod.
2. Check CSI driver/provider add-on versions, Pod logs, and provider IAM rights.
3. Verify KMS endpoint, Region, secret existence, and role/OIDC trust.
4. Check `objectAlias` names and mount syntax.
5. Check node mount permissions and non-root UID access.
6. Never create a plaintext Kubernetes `Secret` in Git as a workaround.

### 37.5. RDS Auth Failures Spike After Rotation

1. Check KMS secret type: generic raw value vs. RDS managed JSON.
2. Check single-account vs. dual-account transition windows.
3. Check whether CSI updated the file while HikariCP still caches the old password.
4. Inspect active connections, new connection failures, and redacted Hikari logs.
5. Execute pool refresh, controlled rolling restart, or Secrets JDBC client integration per runbook.
6. Verify recovery and alerts—never revert to old hardcoded passwords.

### 37.6. Secret Leaked in Logs, CI, or Container Images

1. **Declare a security incident** and lock down access to affected logs and artifacts.
2. Revoke and rotate compromised credentials immediately without waiting to scrub logs.
3. Audit unauthorized usage across RAM, KMS, SLS, and ActionTrail.
4. Purge/rotate affected logs, images, and history per retention/legal procedures.
5. Tighten scanners, log redactors, and admission gates to block recurrence.
6. Log only masked fingerprints and owners—never paste raw secrets into tickets.

### 37.7. Encrypted Nacos Config Cannot Be Read by App

1. Check MSE edition, Nacos client, and KMS plugin version compatibility.
2. Verify `cipher-` Data ID, group, namespace, and KMS key binding.
3. Verify TLS/KMS endpoints, RAM role, and decrypt permissions.
4. Test decryption in sandbox using a **synthetic non-sensitive fixture**.
5. Never disable encryption and store plaintext passwords just to "debug."

## 38. Pre-Release Production Checklist

### 38.1. Source Code and Repository

- [ ] `application.yml` and profile files hold strictly **non-secret settings and references**.
- [ ] Zero AccessKey IDs/secrets, STS tokens, DB passwords, private keys, or signed URLs in code, docs, or fixtures.
- [ ] `.env`, keystores, and heap dumps ignored by `.gitignore`; scanners check history and artifacts.
- [ ] Java clients initialize via **role-based providers**, never static-key builders.
- [ ] `@ConfigurationProperties` validation blocks invalid Regions, buckets, or timeouts.
- [ ] Deployment enforces `spring.profiles.active=prod`.
- [ ] Zero fallback passwords in placeholders or `local` overrides.
- [ ] Zero calls logging raw `System.getenv()` or `Environment.toString()`.

### 38.2. Alibaba IAM, KMS, and Networking

- [ ] ECS uses instance RAM roles or ACK uses per-`ServiceAccount` RRSA.
- [ ] Trust policies constrain exact principals, namespaces, subjects, and role ARNs.
- [ ] RAM policies limit access strictly to required OSS prefixes, KMS secret IDs, and EventBridge buses.
- [ ] Default credential chain **cannot be hijacked by stray static AccessKeys**.
- [ ] STS refresh and OIDC projected tokens work with zero logged token bytes.
- [ ] KMS secret names, types, versions, and rotation owners documented.
- [ ] CSI, KMS Agent, or Secrets Manager Client uses bounded caching/refresh, least privilege, and auditing.
- [ ] KMS-managed RDS JSON secrets are never misbound as raw password files.
- [ ] Region, VPC endpoints, DNS, TLS, and connectivity verified without broad public exposure.

### 38.3. Kubernetes and Application

- [ ] Deployment uses references only; zero `Secret` `data`/`stringData` literals in Git.
- [ ] Pod `serviceAccountName` verified with active RRSA injection.
- [ ] `SecretProviderClass` entries exist with least-privilege provider rights.
- [ ] CSI mounts are `readOnly`, tightly permissioned, and excluded from unnecessary sidecars.
- [ ] File aliases match Spring `configtree:` keys exactly.
- [ ] Missing mounts or roles fail closed and raise alerts.
- [ ] Env-var secrets are never assumed to hot-reload without restarts.
- [ ] Hikari/DB password rotation integration-tested.
- [ ] Actuator `/env`, `/configprops`, `/heapdump`, and `/logfile` are disabled publicly.
- [ ] Logs, traces, error responses, and metric labels exclude credentials and PII.

### 38.4. Operations and Testing

- [ ] Offline H2/fake tests pass without an Alibaba Cloud account.
- [ ] Sandbox contract tests verify both allowed and denied IAM operations.
- [ ] Tested STS expiry, KMS outages, CSI `FailedMount`, wrong Region, and DB rotation.
- [ ] CI secret/IaC/image scanning outputs masked findings cleanly.
- [ ] Metrics and alerts cover KMS, STS, RDS, and OSS with assigned owners.
- [ ] Leak incident response procedures cover revoke, rotate, and audit.
- [ ] Cost budgets and tags track KMS reads, ACK, OSS, RDS, SLS, and ARMS.
- [ ] Change approvals and rollbacks never restore revoked credentials.

## 39. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| "No real secrets, just realistic dummy AccessKeys in YAML" | Gets copied to prod; dulls secret scanners | Keep even key-shaped dummies out of templates |
| "Adding `${PASSWORD:changeme}` is harmless" | Weak defaults boot silently | Require runtime secrets; fail closed |
| "`.env` is in `.gitignore`, so history is clean" | Leaked commits stay in Git history | Rotate/revoke and audit history |
| "Kubernetes `Secret` Base64 counts as encryption" | Decoded trivially from manifests | Use KMS/etcd encryption + Git references |
| "KMS `secretName` is the password" | Mixes reference ID with value | Fetch value via authorized runtime mount/SDK |
| "Bind KMS RDS JSON directly as JDBC password" | DB auth fails | Use Secrets JDBC client or JSON parser |
| "CSI refreshed the file, so Hikari updated" | Post-rotation auth outage | Trigger pool refresh or rolling restart |
| "Updated K8s `Secret`, so Pod env var updated" | Process retains startup env | Restart/refresh per policy |
| "Both RRSA and static env keys exist, SDK picks RRSA" | Default chain prefers env keys first | Reject static key env vars in preflight |
| "RRSA role ARN and token path are secret values" | Confuses metadata with credentials | Protect token **bytes**; manage metadata |
| "`serviceAccountName` creates the trust policy automatically" | `AssumeRoleWithOIDC` denied | Platform creates OIDC trust and role bindings |
| "Fall back to ECS node role when RRSA breaks" | Pod gains overly broad permissions | Fail closed and fix RRSA |
| "OSS RAM role also logs into RDS MySQL" | DB authentication fails | Manage DB secrets separately in KMS |
| "`AliyunKMSFullAccess` is fine with temporary STS" | Oversized blast radius | Scope KMS rights per secret ID |
| "Nacos Config encrypts passwords automatically" | Plaintext leakage | Store non-secrets in Nacos or enable KMS encryption |
| "Enabling Nacos encryption rotates DB passwords" | Broken rotation/auth | Separate secret lifecycle in KMS |
| "OSS SDK V2 uses Tea OpenAPI `Config`" | Wrong SDK family and client types | Match SDK family and `CredentialsProvider` |
| "Create a fresh credentials client per request" | STS throttling and latency spikes | Share a caching singleton |
| "Expose `/actuator/env` since sanitization is on" | Drift can still expose sensitive data | Disable endpoint and set `show-values: never` |
| "Print full matched secret lines in CI to debug faster" | CI logs leak secrets | Output masked locations and detectors only |
| "Docker `ARG` never ends up in the image" | Build history/layers can retain values | Keep secrets out of Docker builds |
| "Terraform `sensitive=true` keeps secrets out of state" | State files still store plaintext | Keep only KMS references in IaC |
| "Poll KMS `GetSecretValue` aggressively for security" | Quota exhaustion, high bills, retry storms | Cache within bounded TTL + revocation SLA |
| "Rotation finishes once KMS generates a new version" | Clients still hold old credentials | Refresh apps, verify, then revoke |
| "Fastest rollback is re-enabling the leaked AccessKey" | Reopens compromise | Roll back config/images using rotated roles |
| "Zero logged secrets means zero exposure" | Heap, sidecars, and network still expose data | Enforce defense in depth and runtime checks |
| "Pointing sandbox at a prod bucket read-only is fine" | Data residency and access violations | Strict env isolation + explicit denies |
| "Clone KMS secrets into every namespace for convenience" | Expands read access unnecessarily | Scope per-service secret access |
| "If the Pod can read KMS, every user/sidecar can read the file" | Cross-container secret theft | Enforce file permissions and Pod isolation |
| "Passing YAML unit tests proves production readiness" | Misses runtime roles, mounts, and networking | Run sandbox negative and rotation tests |

## 40. Self-Check Questions

**1. Does "no embedded AccessKeys" mean the app authenticates anonymously?** No; cloud calls authenticate via RAM roles/STS or approved runtime credential providers.

**2. Which config types belong safely in Git?** Regions, timeouts, service names, approved resource references, and non-sensitive feature flags.

**3. Is committing a Base64-encoded DB password safe?** No; Base64 is reversible encoding, not encryption.

**4. Why avoid hardcoding "fake" keys shaped like real AccessKeys?** They get copied into live configs, increase risk, and distort scanner validation.

**5. How does Spring Boot inject external configuration outside the JAR?** Through externalized configuration precedence across env vars, JVM properties, YAML profiles, `configtree:` files, etc.

**6. What does `configtree:` do?** Maps filenames inside a mounted directory to Spring property keys and file contents to runtime values.

**7. Why avoid `optional:configtree:` for mandatory RDS credentials?** It masks broken secret mounts and lets the service start broken.

**8. Is `${PASSWORD:changeme}` safe for production?** No; missing secrets cause silent startup with weak defaults.

**9. Should `spring.profiles.default=local` replace `SPRING_PROFILES_ACTIVE=prod` at deploy time?** No; production must explicitly enforce `prod` and reject `local`/`fake`.

**10. What are `@ConfigurationProperties` benefits?** Type-safe binding, Bean Validation, centralized config contracts, and easier testing.

**11. What does a CSI-mounted file named `spring.datasource.password` mean?** The filename supplies the Spring `configtree:` property key; the file body supplies the secret value.

**12. What is RRSA?** RAM Roles for Service Accounts, mapping Kubernetes `ServiceAccount`/OIDC tokens to temporary STS RAM roles.

**13. Does `ALIBABA_CLOUD_OIDC_TOKEN_FILE` contain token bytes in manifests?** No; it holds a filesystem path where the token mounts at runtime.

**14. Does enabling RRSA eliminate trust policies?** No; `AssumeRoleWithOIDC` requires an explicit trust policy matching issuer and subject.

**15. How do ECS instance roles differ from RRSA?** ECS roles bind to the VM/instance, whereas RRSA scopes permissions per Pod/`ServiceAccount`.

**16. Why forbid Pods from falling back to the ECS node role when RRSA fails?** Node roles often carry broader permissions, breaking tenant/app isolation.

**17. What hazard exists when both OIDC and static AccessKeys appear in the environment?** The default credential chain checks static system/env keys ahead of OIDC roles.

**18. Is logging resolved credential values safe for debugging?** No; log only the credential source type and readiness status.

**19. Which credential class does Java OpenAPI V2 use?** `com.aliyun.credentials.Client` paired with `com.aliyun.teaopenapi.models.Config` per docs.

**20. Does OSS Java SDK V2 take `tea-openapi.Config` directly?** No; OSS V2 uses its own `CredentialsProvider`.

**21. Does a RAM role automatically grant RDS MySQL login?** No; RDS data-plane logins require separate DB credentials/auth.

**22. What does KMS Secrets Manager store vs. application config?** KMS stores encrypted secret values/versions under policies; apps keep reference IDs only.

**23. Can `SecretProviderClass` live in Git?** Yes, after review, when it holds only KMS IDs and aliases with zero secret values.

**24. How do direct CSI mounts differ from syncing Kubernetes `Secret`s?** Direct mounts avoid storing plaintext copies inside etcd; synced objects create native K8s `Secret`s.

**25. Is a Kubernetes `Secret` secure automatically?** No; it relies on RBAC, etcd encryption, runtime file permissions, and auditing.

**26. When CSI refreshes a mounted secret file, does HikariCP automatically switch passwords?** Not by default; Spring `configtree:` binds at startup.

**27. Can a KMS-managed RDS JSON secret be mounted straight as a raw password file?** No; parse per schema or use the Secrets JDBC client.

**28. How do single-account and dual-account DB rotations differ?** Single-account rotates one user (risking brief auth drops); dual-account alternates between two accounts.

**29. Does Secrets Manager Client V2 support OIDC roles?** Yes per 2026 docs; confirm exact client version and Region support.

**30. What must you harden when using the KMS Agent sidecar?** Loopback access, local auth token files, sidecar roles, and cache behavior.

**31. Are MSE Nacos configs encrypted by default?** No; they store plaintext unless KMS encryption is enabled per docs.

**32. Does Nacos KMS encryption rotate DB passwords automatically?** No; encryption at rest is distinct from secret rotation lifecycles.

**33. Why audit Nacos config sync between dev and prod?** It can overwrite buckets, endpoints, permissions, or data policies across environments.

**34. Should production set `management.endpoint.env.show-values=always`?** No; leave `/env` and `/configprops` unexposed and set `never`.

**35. Does Actuator redaction protect secrets inside heap dumps?** No; block `/heapdump` and protect process memory.

**36. Does `.gitignore` scrub secrets already in Git history?** No; rotate/revoke credentials and clean history per incident procedures.

**37. Should secret scanners print matched secrets verbatim into CI logs?** No; output file/line, detector rule, and masked fingerprint only.

**38. Can Docker build `ARG` passwords leak?** Yes; build layers, history, and metadata can preserve values.

**39. Does Terraform `sensitive=true` keep secrets out of state files?** Not completely; store KMS references rather than secret values in IaC.

**40. Why avoid calling KMS on every incoming API request?** Spikes latency, exhausts quotas, inflates bills, and creates bottlenecks.

**41. After generating a new KMS secret version, what comes next?** Refresh/roll out clients, verify new connections, and only then revoke the old version.

**42. When a static AccessKey leaks, what is step one?** Revoke/rotate immediately and scope blast radius—do not merely delete the file.

**43. Why never fix HTTP 403 errors using a root AccessKey?** Expands account-wide risk and masks broken least-privilege policies.

**44. Should logs print full signed OSS URLs?** No; signed URLs grant time-limited bearer access to anyone reading the log.

**45. Why isolate IAM/Pod roles between dev and prod?** Prevents sandboxes from touching production and limits breach blast radius.

**46. Does `readOnly: true` block all Pod processes from reading a secret file?** No; enforce UID permissions and container isolation.

**47. Can you test configuration without real cloud credentials?** Yes; run offline tests with H2 and fake adapters.

**48. What do sandbox contract tests verify beyond unit tests?** Real IAM/STS/OIDC resolution, KMS mounts, JDBC rotation, networking, and SDK signing.

**49. Which KMS/STS metrics matter for FinOps?** Secret read/refresh rates, latency, quota consumption, cache hit ratios, and cost per transaction.

**50. What defines "done" for production configuration?** Zero secrets in Git, images, manifests, or logs; least-privilege roles/KMS; tested refresh/revocation; fail-closed validation; and audited operational evidence.

## 41. Official References

Sources prioritized from **2026** Alibaba Cloud and Spring Boot documentation. SDKs, Regions, plugin versions, quotas, and policies evolve—always verify against your **exact deployed versions** instead of copying snippets across versions.

1. [Alibaba Cloud SDK V2 — Manage credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default credential provider chain, OIDC roles, ECS instance roles, IMDSv2, refresh/caching; updated 2026-06-21.
2. [Alibaba Cloud SDK Java V1 — Manage access credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/credentials) — SDK V1 provider chain comparison; updated 2026-09-09.
3. [Alibaba Cloud Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — credential chain troubleshooting, dependencies, timeouts; updated 2026-10-22.
4. [Alibaba Cloud SDK V2 Java — Generic SDK integration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — generated clients, OpenAPI configuration, versions.
5. [ACK — Use RRSA for pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services) — Pod `ServiceAccount`/OIDC→STS roles, least privilege; updated 2026-10-13.
6. [ACK — ack-pod-identity-webhook](https://www.alibabacloud.com/help/en/ack/product-overview/ack-pod-identity-webhook) — OIDC token mount/env injection and RRSA automation.
7. [ACK — Import KMS secrets by CSI](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-csi-secrets-store-provider-alibabacloud-to-import-alibaba-cloud-kms-service-credentials) — `SecretProviderClass`, KMS `objectAlias`, Secret sync, rotation; updated 2026-09-21.
8. [ACK — Data encryption and secret management](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/data-encryption-and-secret-management) — K8s Secrets Base64/etcd, CSI/KMS, RBAC, encryption.
9. [ACK GitOps — Secret management](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/secret-management) — KMS references vs. encrypted Git secrets, ExternalSecrets/CSI.
10. [ACK — Import KMS secrets for applications](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/security-and-compliance/guidelines-for-importing-alibaba-cloud-kms-credentials-for-applications/) — `ack-secret-manager`, CSI, KMS Agent integration.
11. [KMS — Secrets Manager Client](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client) — Java SDK V2, ECS/OIDC, caching APIs, rotation-aware reads.
12. [KMS — Credentials SDK integration](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-sdk/) — Secrets JDBC client and RDS credential integration.
13. [KMS — Manage ApsaraDB RDS secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-apsaradb-rds-secrets) — single-account vs. dual-account managed rotation and availability.
14. [KMS — Getting started with Secrets Manager](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/getting-started-with-secrets-manager) — secret names/versions and access policies.
15. [KMS — KMS Agent overview](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/kms-agent-overview) — caching, SSRF/token guardrails, TLS/loopback, runtime access.
16. [KMS — Deploy KMS Agent in ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/deploy-kms-agent-in-ack-container-environment-to-obtain-credentials) — sidecar with RRSA; updated 2026-09-18.
17. [KMS — Create and use RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets) — managing and rotating RAM secrets.
18. [MSE Nacos — Configuration encryption](https://www.alibabacloud.com/help/en/mse/user-guide/create-and-use-encrypted-configurations) — default plaintext Nacos, KMS encryption, client plugin versions; updated 2026-09-01.
19. [MSE Nacos — Configuration management](https://www.alibabacloud.com/help/en/mse/user-guide/manage-configurations/) — Data ID/Group/Namespace, version history/canary/sync.
20. [MSE Nacos — Create a configuration](https://www.alibabacloud.com/help/en/mse/user-guide/create-a-configuration) — non-secret configs, encryption flags, file limits.
21. [MSE Nacos — Enable TLS](https://www.alibabacloud.com/help/en/mse/user-guide/enable-tls-for-mse-nacos-instances) — client-to-server transport encryption.
22. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — property sources, profiles, `configtree:`, env var precedence.
23. [Spring Boot Actuator — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — sanitization, `show-values`, security hardening.
24. [OSS SDK for Java 2.0](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — OSS `CredentialsProvider` differences vs. generic OpenAPI SDK V2.
25. [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role) — STS, trust policies, and temporary permissions.

### Conclusion

**Secretless configuration templates without AccessKeys or embedded secrets** mean far more than swapping real passwords for YAML placeholders. They require designing the entire **build, release, and runtime pipeline**: Git holds safe defaults and references; ACK/ECS authenticates via RAM roles/STS; KMS/CSI/Secrets Manager Client delivers scoped runtime secrets; Spring Boot validates and fails closed; and logs, Actuator, CI, Docker, and IaC surfaces are continuously locked down.

For Java services integrating Alibaba Cloud, choosing **RRSA/ECS instance roles**, blocking static credential precedence hijacks, understanding **RDS password rotation and JDBC pool refresh**, separating **non-secret Nacos config from KMS secrets**, and testing offline without real cloud keys are essential steps. A deployment is production-ready only when **zero secrets appear in source, images, manifests, or logs**, role and secret permissions stay minimal, rotation/revocation work end-to-end, and missing credentials always fail closed rather than falling back to static keys.
