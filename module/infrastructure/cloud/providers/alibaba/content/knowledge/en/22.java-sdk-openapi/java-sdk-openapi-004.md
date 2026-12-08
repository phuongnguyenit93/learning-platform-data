# Using RAM Roles, STS, and Automatic Credential Refresh

## 1. The Problem: Calling Alibaba Cloud OpenAPI from Java Without Keeping Long-Term AccessKeys

An e-commerce platform's **Spring Boot** application runs on **Elastic Compute Service (ECS)** or **Container Service for Kubernetes (ACK)**. The application needs to call **Alibaba Cloud OpenAPI** to inspect ECS info, access **Object Storage Service (OSS)**, read/write configurations, and operate resources within permitted scopes.

The legacy approach copies `AccessKeyId` and `AccessKeySecret` into `application.yml`, environment variables, or Docker images and creates clients from those two strings. That creates many issues:

- AccessKeys persist long-term and can leak via Git, SLS logs, CI artifacts, container inspection, or crash dumps.
- Key rotation requires updating secrets and often restarting multiple pods.
- Using a root account AccessKey makes the blast radius of a leak massive.
- Multi-pod apps easily end up sharing an overly broad RAM user privilege set.
- Copying an STS token into an app looks safer, yet the token will **expire**, and the SDK cannot obtain a new token if given only three static values.

The Alibaba Cloud solution uses **RAM roles** holding no long-term AccessKeys; trusted environments fetch **temporary credentials** from **Security Token Service (STS)**, and **Alibaba Cloud Credentials for Java** supplies providers managing caching and refresh as needed.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore building and operating Alibaba Cloud apps spanning accounts, RAM permissions, VPC, ECS, OSS, RDS, containers, serverless, and event integration, emphasizing security, scalability, monitoring, and cost control. This lesson sits in the **Java SDK and OpenAPI** chapter, focusing directly on **Using RAM roles, STS, and automatic credential refresh**.

### Learning Objectives

Learners can:

1. Distinguish **RAM user**, **RAM role**, **trust policy**, **permission policy**, **STS session**, and **credential provider**.
2. Distinguish **static credentials**, **temporary credentials**, **auto-reissuing sources**, and **auto-refreshing caches**.
3. Design authentication for **ECS instance roles**, **ACK RRSA/OIDC**, **Function Compute roles**, **developer SSO**, and **cross-account AssumeRole**.
4. Configure **Alibaba Cloud Credentials for Java** alongside **OpenAPI Java SDK V2.0** without hardcoding keys.
5. Control the **default credential provider chain**, preventing an old AccessKey from outranking RRSA/ECS roles.
6. Harden **ECS IMDSv2**, ServiceAccount OIDC tokens, and RAM trust policies.
7. Understand caching/renewal on token expiry; handle STS/metadata outages, permission denials, clock skew, and retries safely.
8. Test a Java service across credential lifecycles and organize observability/incident response.
9. Estimate quotas/costs and practice least privilege with cleaned-up ECS/ACK labs.

> **Scope:** Content aligns with **Alibaba Cloud Credentials for Java / OpenAPI SDK V2.0**, RAM/STS/ECS/ACK documentation updated in **2026**, verified as of **29/11/2026**. Java SDK V1.0, dedicated OSS SDKs, or custom SDKs use different providers/APIs. All ARN, bucket, namespace, role, and endpoint strings are **examples**, not real credentials.

## 2. IAM Diagram: Runtime Identity, STS, and OpenAPI

```mermaid
flowchart LR
    APP["Java service ECS / ACK / local"]
    SRC["Identity source<br/>ECS IMDSv2 / RRSA OIDC / SSO"]
    STS["Security Token Service"]
    CACHE["Credentials Java client<br/>cache + renew"]
    OPEN["Alibaba Cloud OpenAPI<br/>ECS / OSS / RAM"]
    APP --> CACHE
    SRC -->|"Identity evidence"| STS
    STS -->|"Temporary credential + expiration"| CACHE
    CACHE -->|"Signed requests"| OPEN
```

The diagram merges three flows for clarity. For **ECS instance roles**, ECS metadata supplies **service-managed STS credentials**, so the app does not call `AssumeRole` itself. For **ACK RRSA**, the ServiceAccount OIDC token is exchanged for STS credentials via **`AssumeRoleWithOIDC`**. For **developer/user-to-role**, an authenticated principal calls **`AssumeRole`**.

### 2.1. Glossary

| Term | Nature | Has Long-Term AK? |
|---|---|---|
| **Alibaba Cloud account** | Root identity, owns resources | Can have root AccessKey, **never use** |
| **RAM user** | Human/app identity with attached policies | Can create long-term AccessKeys |
| **RAM role** | Assumed identity with trust policy and permissions | **No** |
| **Trust policy** | *Who* may **assume the role** | Not OSS read/write permission |
| **Identity/access policy** | Which API actions a RAM identity can invoke on which resources | Not a list of users in a role |
| **STS session credentials** | Temporary AK ID, AK secret, security token | Expires |
| **Credential provider** | Strategy to locate/cache/refresh credentials | Provider-dependent |
| **Default chain** | Lookup order when no explicit provider is configured | Risks picking the wrong identity |
| **Product OpenAPI Client** | Uses credentials to sign/send API requests | Takes provider or snapshot per SDK |

### 2.2. A RAM Role Is Not a RAM User Group

A role has no list of "members." A trusted principal **assumes the role** and receives a **session**. Multiple principals can assume a role independently per its trust policy; each session gets its own name and expiration.

### 2.3. An "STS Token" Actually Consists of **Three Credential Fields** Plus Expiry

```json
{
  "AccessKeyId": "STS.REDACTED_EXAMPLE",
  "AccessKeySecret": "REDACTED_NOT_A_REAL_SECRET",
  "SecurityToken": "REDACTED_NOT_A_REAL_TOKEN",
  "Expiration": "2026-12-01T00:00:00Z"
}
```

Signing OpenAPI requests with STS requires **one matching set** of AK ID/AK secret/security token from the same issuance. `SecurityToken` is not an **OAuth access token**, **OIDC JWT**, or **IMDSv2 metadata access token**. Never mix a token from session A with an AK ID from session B.

### 2.4. Refresh Does Not Immediately Invalidate Old Credentials

When STS issues session B, session A may **remain valid** until expiration or revocation. Auto-refresh therefore reduces reliance on long-lived keys but never replaces narrow permissions, leak investigations, or revocation procedures.

## 3. Choosing a Credential Source by Where the Java Service Runs

| Runtime Location | Preferred | STS Source | Refresh Mechanism |
|---|---|---|---|
| **ECS instance** | Instance RAM role + IMDSv2 | ECS metadata | `ecs_ram_role` provider |
| **ACK Pod** | Per-ServiceAccount **RRSA** | OIDC file → `AssumeRoleWithOIDC` | `oidc_role_arn` provider |
| **Function Compute** | Function-associated RAM role | FC runtime/provider credentials | Per FC/SDK docs |
| **Developer laptop** | CloudSSO/role-based SSO | Sign-in/assume role | CLI/profile refresh or re-auth |
| **On-prem/third-party compute** | Federation or secure token broker | Identity → STS | OIDC/credential URI provider |
| **Multi-account access** | Role chaining | Source workload role → target `AssumeRole` | Chainable provider |
| **Legacy lacking workload identity** | Least-privilege RAM user AK, secret manager | Static AK | Manual rotation, with sunset |

**Prefer workload roles over RAM user AccessKeys in environment variables.** Some specialized clients do not yet use Credentials SDK V2.0; verify whether they support STS, dynamic providers, or separate auth adapters.

### 3.1. Two Mandatory Sides of Authorization

A role permitted to read `shop-lab-archive` only works when:

1. **The caller is allowed to assume the role** per its trust policy and `sts:AssumeRole` permission (for RAM-to-RAM AssumeRole).
2. **The role is allowed to perform the OSS action** on the matching resource, without a session policy cutting permissions.

Trust without role access policy → **STS succeeds, OpenAPI returns 403**. Role permissions without caller assume rights → **STS denies, no session credentials issued**.

## 4. Trust Policy, Permission Policy, and Session Policy

### 4.1. Distinct Policy Layers

| Policy | Attached Where? | Decides |
|---|---|---|
| **Role trust policy** | Target RAM role | *Who* can request role credentials |
| **Caller identity policy** | Source RAM user/role | Which *target roles* caller can `sts:AssumeRole` |
| **Role access policy** | Target RAM role | Which *API actions* the role can call once assumed |
| **STS session policy** | `Policy` parameter on `AssumeRole` | **Narrows** permissions within the session |

With `AssumeRoleWithOIDC`, the source is an external OIDC identity and the trust policy validates issuer/audience/subject, requiring no RAM user identity policy. With an instance RAM role, the **ECS service principal** is trusted by the role.

### 4.2. Trust Policy for an ECS Instance Role

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Service": ["ecs.aliyuncs.com"]
      }
    }
  ]
}
```

This is a service trust policy. It does **not** automatically allow any RAM user to call `AssumeRole`. Operators attaching roles require appropriate ECS/RAM management rights and scoped `ram:PassRole`.

### 4.3. Role Policy Reading OSS Objects Under a Prefix

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:shop-lab-archive/reports/*"]
    }
  ]
}
```

No need for `oss:*` or `Resource:*` just to download one prefix. If the app needs to **list objects**, grant the appropriate bucket-level action/resource per OSS RAM Policy rules. Bucket policies or explicit denies can still block requests even when the role allows them.

### 4.4. Trust Policy for a Source RAM Role Calling `AssumeRole`

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "RAM": [
          "acs:ram::<SOURCE_ACCOUNT_ID>:role/source-ci-role"
        ]
      }
    }
  ]
}
```

This is the **target role's trust policy**, which must pair with a **caller identity policy** permitting the source role to assume the target role ARN:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["sts:AssumeRole"],
      "Resource": [
        "acs:ram::<TARGET_ACCOUNT_ID>:role/shop-report-reader"
      ]
    }
  ]
}
```

Never grant `AliyunSTSAssumeRoleAccess` for all roles when only one target role is needed. Cross-account setups must also check organization policies, explicit denies, and environment trust constraints.

### 4.5. Session Policies Can Only Narrow

If a role allows `oss:GetObject` across `reports/`, a session policy can restrict it to `reports/2026/*`. It **cannot expand** permissions to `private/*` or `oss:DeleteObject` even if written as Allow in JSON. Effective permissions are the intersection of role/session policies and any deny layers.

### 4.6. `ExternalId` Reduces Confused Deputy Risk

Cross-account role assumption by third parties faces **confused deputy** risks if trust is overly broad. `ExternalId` adds an extra condition to `AssumeRole` where supported by the SDK/integration. Restrict trusted role ARNs, manage `ExternalId` carefully, and inspect session names. **`ExternalId` is not a secret replacing trust policies, MFA, or role permissions.**

## 5. STS `AssumeRole` Flow and Session Lifetimes

```mermaid
sequenceDiagram
    autonumber
    participant A as Java Caller/Source role
    participant STS as STS AssumeRole
    participant RAM as RAM Trust + Policy
    participant C as Credentials Provider Cache
    participant API as Alibaba Cloud OpenAPI
    A->>STS: RoleArn, RoleSessionName, DurationSeconds
    STS->>RAM: Source sts:AssumeRole + target trust
    RAM-->>STS: Allow / Deny
    STS-->>C: AK ID, AK Secret, SecurityToken, Expiration
    A->>C: Resolve current credentials
    C-->>A: Cached session credentials
    A->>API: Signed request + security token
    API->>RAM: Evaluate role/resource/session policies
    RAM-->>API: Allow / Deny
    API-->>A: Response and RequestId
    Note over C,STS: Near expiry/expired -> provider fetches new session
```

### 5.1. `RoleSessionName` Supports Auditing

A name like `orders-sandbox-reader-20261129` makes **ActionTrail** lookups far clearer than `session1`. Do not put unnecessary PII in session names; comply with `AssumeRole` validation limits.

### 5.2. `DurationSeconds` per 2026 STS Docs

| Parameter | Value |
|---|---|
| Default `DurationSeconds` | **3,600 seconds** |
| Minimum `DurationSeconds` | **900 seconds** |
| Default RAM role max session duration | **1 hour** |
| Configurable max RAM role session duration | **12 hours** |
| Effective maximum `DurationSeconds` | Capped by the role's max session duration |

These bounds apply to the **OpenAPI `AssumeRole` family**, not to **IMDSv2 metadata tokens**, **OIDC JWTs**, **OSS signed URLs**, or **JDBC connections**. Overly long durations widen the exposure window if credentials leak.

### 5.3. Multiple Replicas Can Hold Separate STS Sessions

Each Java process/Pod keeps its own provider cache and can request its own sessions. Sharing one STS tuple across Redis for the whole cluster is unnecessary. Bound startup bursts when hundreds of replicas boot together and check STS throttling/quotas.

## 6. Java SDKs to Distinguish

### 6.1. Library Layers

| Maven Artifact | Role | Notes |
|---|---|---|
| `com.aliyun:credentials-java` | Find/reissue/cache credentials | `ecs_ram_role`, `oidc_role_arn`, `ram_role_arn` |
| `com.aliyun:tea-openapi` | `com.aliyun.teaopenapi.models.Config` | Accepts dynamic `setCredential` |
| `com.aliyun:tea` | SDK runtime/helpers | Required by docs if using Credentials standalone |
| `com.aliyun:ecs20140526` | ECS OpenAPI V2.0 generated client | `DescribeRegions` demo |
| `com.aliyun:sts20150401` | STS OpenAPI V2.0 generated client | Only needed when calling STS directly |
| `com.aliyun:aliyun-java-sdk-core` | Alibaba Cloud Java SDK V1.0 | Different provider and client APIs |
| Product-specific SDK | OSS SDK and other generated clients | Verify dynamic credential interface per SDK |

### 6.2. Minimum Versions and Dependency Management Principles

Alibaba Cloud SDK Java V2.0 **has no single global version number** across all product clients. Confirmed minimum feature requirements from docs:

- **ECS IMDSv2:** `credentials-java` version **0.3.10 or higher**.
- **ACK RRSA/OIDC:** Java Credentials SDK version **0.2.10 or higher** per RRSA docs.
- **Shared credentials file** in default chain: `credentials-java` **0.3.8 or higher**.
- **Java SDK V1.0** auth guide updated 2026 requires `aliyun-java-sdk-core 4.7.3` or higher.

These are **feature minimums**, not "latest" or current security baselines. Pick releases **published on Maven Central**, check security advisories, and inspect the resolved graph; e.g., a Maven POM declaring project-pinned properties:

```xml
<!-- Maven template: declare reviewed property versions in parent POM. -->
<dependencies>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>credentials-java</artifactId>
        <version>${CREDENTIALS_JAVA_VERSION}</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>tea-openapi</artifactId>
        <version>${TEA_OPENAPI_VERSION}</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>ecs20140526</artifactId>
        <version>${ECS_SDK_VERSION}</version>
    </dependency>
</dependencies>
```

In real projects, set Maven properties (or BOM/`dependencyManagement`) to **actual concrete versions**; never pass documentation strings like `latest-version` to resolve dependencies. If using `credentials-java` standalone, include `com.aliyun:tea` per official instructions. Check Tea, Netty, and Jackson/HTTP conflicts before integrating into Spring Boot.

### 6.3. V1.0 Cannot Use V2.0 Code Directly

SDK V1.0 uses `DefaultAcsClient` and `IAcsClient` with providers like `InstanceProfileCredentialsProvider` and `STSAssumeRoleSessionCredentialsProvider` per version. V2.0 typically uses generated `com.aliyun.<product-version>.Client` and `com.aliyun.teaopenapi.models.Config.setCredential`.

Never copy V1.0 examples with `DefaultProfile.getProfile(region, ak, secret, token)` into a V2.0 client expecting refresh. When migrating:

1. Check `aliyun-java-sdk-core` version and V1 default provider ordering.
2. Migrate to the right V2 generated product SDK and Credentials Java provider.
3. Verify endpoints, request/response classes, exception handling, retries, and timeouts.
4. Avoid snapshotting STS values from V1 into static V2 config.

## 7. Static STS vs. Self-Refreshing Providers

| Credential Type | Input Source | Auto-Refreshes STS? | Use Case |
|---|---|---|---|
| `access_key` | RAM user AK ID/secret | **No**; remains long-lived AK | Restricted legacy |
| `sts` | **Pre-issued** AK ID, AK secret, security token | **No** | Short scripts/debugging |
| `ram_role_arn` | Source AK + target role ARN | **Yes** | Migration/on-prem |
| `ecs_ram_role` | ECS instance role metadata | **Yes** | Apps on ECS |
| `oidc_role_arn` | RAM role ARN + OIDC provider ARN + OIDC file | **Yes** | ACK RRSA |
| `credentials_uri` | Contract-compliant STS-issuing endpoint | **Yes** | External token broker |
| Default chain | Highest-priority matching provider | **Depends on selected source** | Portable code |

### 7.1. Static STS Tokens Contain No Re-Issuance Logic

```java
// Illustrative anti-pattern; never use in long-running services.
com.aliyun.credentials.models.Config cfg =
    new com.aliyun.credentials.models.Config();
cfg.setType("sts");
cfg.setAccessKeyId(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_ID"));
cfg.setAccessKeySecret(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET"));
cfg.setSecurityToken(System.getenv("ALIBABA_CLOUD_SECURITY_TOKEN"));

com.aliyun.credentials.Client provider =
    new com.aliyun.credentials.Client(cfg);
// Provider holds three static STS fields; no source identity to call AssumeRole.
```

After expiration, this session returns `InvalidSecurityToken.Expired`. The failure is not because a Java scheduler thread stopped running; **the credential source itself was static from the start**.

### 7.2. Never Freeze a Credential Snapshot into a Product Client

```java
// PSEUDOCODE depicting an anti-pattern.
CredentialModel once = provider.getCredential();
productConfig.setAccessKeyId(once.getAccessKeyId());
productConfig.setAccessKeySecret(once.getAccessKeySecret());
productConfig.setSecurityToken(once.getSecurityToken());
// A long-lived product client keeps the startup STS tuple forever.
```

**Instead**, pass `productConfig.setCredential(provider)` where supported by the V2.0 product client so every OpenAPI request fetches active credentials from the provider. Avoid building custom timers that manually fetch STS and rebuild clients per request.

### 7.3. Auto-Refresh Does Not Cure Everything

Providers still depend on the source identity and networking. If IMDS is blocked, the OIDC file vanishes, STS is unreachable, the role is revoked, or session policies change, refreshes fail. Always **separate refresh failures from permission denials** and fail closed—never fall back to a root AK.

## 8. Default Credential Provider Chain: Understand Before Using `new Client()`

**Alibaba Cloud Credentials Java V2.0** docs specify this order:

1. **Java system properties:** `alibabacloud.accessKeyId`, `alibabacloud.accessKeySecret`, optional `alibabacloud.sessionToken`.
2. **Environment variables:** `ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, optional `ALIBABA_CLOUD_SECURITY_TOKEN`.
3. **OIDC role:** when `ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, and `ALIBABA_CLOUD_OIDC_TOKEN_FILE` are all present.
4. **Shared profile file:** `~/.aliyun/config.json` or configured path; since `credentials-java 0.3.8`.
5. **ECS instance role:** via metadata, with optional `ALIBABA_CLOUD_ECS_METADATA`.
6. **Credentials URI:** `ALIBABA_CLOUD_CREDENTIALS_URI`.

```mermaid
flowchart TD
    A["new com.aliyun.credentials.Client()"]
    SYS{"System properties found?"}
    ENV{"Environment AK / STS found?"}
    OIDC{"OIDC RRSA vars complete?"}
    FILE{"Shared ~/.aliyun/config.json?"}
    IMDS{"ECS metadata role accessible?"}
    URI{"Credentials URI available?"}
    OK["Choose first matched provider"]
    ERR["CredentialException"]
    A --> SYS
    SYS -- Yes --> OK
    SYS -- No --> ENV
    ENV -- Yes --> OK
    ENV -- No --> OIDC
    OIDC -- Yes --> OK
    OIDC -- No --> FILE
    FILE -- Yes --> OK
    FILE -- No --> IMDS
    IMDS -- Yes --> OK
    IMDS -- No --> URI
    URI -- Yes --> OK
    URI -- No --> ERR
```

### 8.1. Picks First Source by Precedence, Never Merges Permissions

On an ACK Pod with RRSA enabled, if the Dockerfile/Deployment still injects `ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET` from an older version, **env AKs win over OIDC**, causing the app to run as the **wrong principal** with broader permissions or losing auto-refresh. This is **credential shadowing**, easily missed because calls still return 200.

### 8.2. Local Profiles Can Shadow ECS Instance Roles

An image accidentally bundling `~/.aliyun/config.json` takes precedence over ECS metadata. Never bake credentials/profiles into container images; in production, pick an explicit `ecs_ram_role` provider or verify a clean startup chain and confirm identity without logging tokens.

### 8.3. Notable Variables

| Variable | Effect | Warning |
|---|---|---|
| `ALIBABA_CLOUD_ACCESS_KEY_ID` / `_SECRET` | High-priority static AK in chain | Never use on role-based ECS/ACK production |
| `ALIBABA_CLOUD_SECURITY_TOKEN` | STS paired with AK ID/secret | Does not auto-refresh when source is static |
| `ALIBABA_CLOUD_ROLE_ARN` | Target role ARN | Insufficient alone for OIDC |
| `ALIBABA_CLOUD_OIDC_PROVIDER_ARN` | OIDC identity provider ARN | Must match trust issuer |
| `ALIBABA_CLOUD_OIDC_TOKEN_FILE` | Mounted token file path | Reads active valid token |
| `ALIBABA_CLOUD_PROFILE` | Selects profile from `config.json` | Prod must not use dev profiles |
| `ALIBABA_CLOUD_ECS_METADATA` | Specifies instance role name | Saves role-name lookups |
| `ALIBABA_CLOUD_IMDSV1_DISABLED=true` | Enforces IMDSv2 | Instance must support tokens |
| `ALIBABA_CLOUD_ECS_METADATA_DISABLED=true` | Excludes ECS metadata from default chain | Useful for pod isolation |
| `ALIBABA_CLOUD_CREDENTIALS_URI` | Token broker endpoint | Secure URI, TLS, auth, network |

### 8.4. When to Use Explicit Providers?

- **ECS production:** `ecs_ram_role` with `disableIMDSv1=true` so static AKs are never chosen accidentally.
- **ACK production:** `oidc_role_arn` for RRSA, blocking fallback to node metadata.
- **Developers:** default chain via CloudSSO/CLI profiles with verified principal, never baked into images.
- **Cross-account:** explicit chained providers with clear role trusts and session scopes.

## 9. Singleton Credential Provider and Product OpenAPI Java V2.0 Client

### 9.1. Pattern Without Manually Fetching AccessKeys

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.ecs20140526.models.DescribeRegionsRequest;
import com.aliyun.ecs20140526.models.DescribeRegionsResponse;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsReadOnlyDemo {
    private EcsReadOnlyDemo() {}

    public static void main(String[] args) throws Exception {
        // Create one provider and reuse across OpenAPI calls.
        // In Spring Boot production: inject as a singleton @Bean.
        Client credentials = new Client();
        Config cfg = new Config();
        cfg.setEndpoint(System.getenv("ECS_OPENAPI_ENDPOINT"));
        cfg.setCredential(credentials);

        com.aliyun.ecs20140526.Client ecsClient =
                new com.aliyun.ecs20140526.Client(cfg);

        DescribeRegionsResponse response =
                ecsClient.describeRegionsWithOptions(
                    new DescribeRegionsRequest(),
                    new RuntimeOptions()
                );

        // Log status only; never dump credentials or sensitive responses.
        System.out.println("OpenAPI HTTP status: " + response.statusCode);
    }
}
```

**Execution prerequisites:** Java SDK dependencies pinned, valid ECS endpoint per region/account/network, caller RAM role holds `ecs:DescribeRegions` per resource action, and runtime supplies a valid provider source. `ECS_OPENAPI_ENDPOINT` must be a **hostname** from official docs/Console, never an end-user URL, to prevent SSRF/credential exfiltration.

### 9.2. Spring Boot `@Bean` Sharing One Provider

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaOpenApiConfiguration {
    @Bean
    Client alibabaCredentialProvider() {
        // Default chain; use only when environment identity is verified.
        return new Client();
    }

    @Bean
    com.aliyun.ecs20140526.Client ecsOpenApiClient(
            Client alibabaCredentialProvider) throws Exception {
        Config config = new Config();
        config.setEndpoint(System.getenv("ECS_OPENAPI_ENDPOINT"));
        config.setCredential(alibabaCredentialProvider);
        return new com.aliyun.ecs20140526.Client(config);
    }
}
```

In production, use validated properties and startup identity checks rather than leaving endpoints unchecked. `@Bean` defaults to singleton scope in Spring, so the credentials cache is **reused across the process**. Never call `new Client()` inside every HTTP controller call or message handler.

### 9.3. Why Never Print `CredentialModel` to the Console?

SDK docs sometimes print AK ID, AK secret, and STS token to show values changing; **never copy that logging into production**. Record only **provider type, role ARN (if policy allows), expiration (not the token), refresh success/failure**, request ID, error code, and target OpenAPI operation.

### 9.4. SDK V2.0 Is Only the Transport/Signing Layer

An `ecs20140526.Client` with valid credentials can still receive 403 if the role lacks `ecs:DescribeRegions`, or time out due to DNS/network/VPC endpoints. That does not mean the provider failed. Diagnose along **identity acquisition → signing → network → API authorization**.

## 10. ECS Instance RAM Roles and IMDSv2 Protection

### 10.1. Model

```mermaid
sequenceDiagram
    autonumber
    participant OP as RAM/ECS Operator
    participant ECS as ECS Instance
    participant IMDS as 100.100.100.200 IMDSv2
    participant C as Java Credentials Client
    participant API as Alibaba Cloud OpenAPI
    OP->>ECS: Attach RAM Role (trusted ecs.aliyuncs.com)
    C->>IMDS: PUT /latest/api/token (TTL)
    IMDS-->>C: Metadata access token
    C->>IMDS: GET /ram/security-credentials/<role> with token
    IMDS-->>C: STS AK/Secret/SecurityToken/Expiration
    C->>API: Signed request by role
    API-->>C: Authorized response
    Note over C,IMDS: Provider refreshes STS credentials automatically
```

**An IMDS token is not an STS token**: the first token guards the HTTP metadata endpoint against arbitrary access; the subsequent metadata response returns the STS credentials used to call Alibaba Cloud APIs.

### 10.2. Attaching a Role to ECS (Console, Lab Only)

1. Create a RAM role trusting **ECS** (`ecs.aliyuncs.com` service).
2. Attach a narrow policy for required OpenAPI actions (e.g., `ecs:DescribeRegions` or OSS `GetObject` on a lab bucket).
3. The operator needs **attach/detach role** permissions on ECS instances and matching **`ram:PassRole`**.
4. In ECS Console → Instance Settings → **Attach/Detach RAM Role**, select the created role.
5. Set **Metadata Access Mode = Security Hardening Mode**, requiring tokens for metadata where supported by the image/instance.
6. Record instance ID, role ARN, region, and lab owner. An ECS instance **attaches only one RAM role**.
7. On ECS, configure the Java app to use `ecs_ram_role` and test from inside the instance, not from a laptop.

**Never attach sensitive OSS/RAM roles to an ECS host shared by untrusted apps.** Any process on the node can reach IMDS without network/process isolation.

### 10.3. Metadata Endpoints

```text
http://100.100.100.200

IMDSv2 PUT:
  /latest/api/token

Role name:
  /latest/meta-data/ram/security-credentials/

Temporary credentials:
  /latest/meta-data/ram/security-credentials/<role-name>
```

Metadata addresses are reachable only from supported ECS environments. **Never query metadata from browsers or external client code**, and never expose responses via HTTP APIs. `curl` commands reading metadata return **sensitive data**, so prefer the SDK in labs rather than printing raw STS tokens in terminals.

### 10.4. IMDSv2 Enforcement and Fallback

Per `credentials-java` docs updated 2026:

- The provider attempts **IMDSv2** first.
- With `disableIMDSv1=false` (default), if IMDSv2 fails, it may **fall back to IMDSv1**.
- With `disableIMDSv1=true` or `ALIBABA_CLOUD_IMDSV1_DISABLED=true`, the provider **uses IMDSv2 exclusively**, failing closed if unreachable.
- Requires `credentials-java >= 0.3.10` and compatible ECS metadata support/config.
- `ALIBABA_CLOUD_ECS_METADATA_DISABLED=true` excludes ECS metadata from the default chain.

**Production best practice:** enforce security hardening mode on ECS **and** disable IMDSv1 fallback in the SDK. Enabling only one side is incomplete.

### 10.5. Backend SSRF Warning

Suppose Spring Boot exposes an endpoint accepting image URLs and fetching them:

```text
POST /images/preview
{"url":"http://100.100.100.200/latest/meta-data/ram/security-credentials/..."}
```

This is an **illustrative SSRF risk payload**, not an instruction to test on real systems. If an app follows arbitrary URLs/redirects and can reach metadata, attackers can exfiltrate STS credentials. Defense in depth:

- Block metadata/private IP ranges, guard against DNS rebinding, and validate redirect targets.
- Route URL fetches through an isolated egress network/proxy.
- Enforce IMDSv2 with zero IMDSv1 fallback.
- Scope role permissions minimally.
- Never allow browsers/public APIs to read metadata/credential responses.
- Audit anomalous requests without logging STS secrets.

## 11. Java SDK Explicit `ecs_ram_role` Provider

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

public final class EcsRoleCredentialFactory {
    private EcsRoleCredentialFactory() {}

    public static Client createForEcs() throws Exception {
        Config cfg = new Config();
        cfg.setType("ecs_ram_role");
        // Optional: attached role name, reduces metadata role-list calls.
        String roleName = System.getenv("ALIBABA_CLOUD_ECS_METADATA");
        if (roleName != null && !roleName.isBlank()) {
            cfg.setRoleName(roleName);
        }
        // Disallow fallback to IMDSv1.
        cfg.setDisableIMDSv1(true);
        return new Client(cfg);
    }
}
```

Wiring into an OpenAPI product client:

```java
Client provider = EcsRoleCredentialFactory.createForEcs();
com.aliyun.teaopenapi.models.Config openApi =
    new com.aliyun.teaopenapi.models.Config();
openApi.setCredential(provider);
openApi.setEndpoint("<ECS_ENDPOINT_FOR_REGION>");
com.aliyun.ecs20140526.Client ecs =
    new com.aliyun.ecs20140526.Client(openApi);
```

The second snippet is a **fragment** requiring imports and a real endpoint. `Client` collides across both packages; use **fully-qualified class names** where needed. Keep providers/clients as **singleton Spring beans** rather than recreating per request.

### 11.1. What If Java Runs Outside ECS?

Explicit `ecs_ram_role` fails on a laptop/on-prem because no ECS IMDS or RAM role attachment exists. That is a **correct fail-closed outcome**, preventing silent static fallback. For local dev, use a **dedicated SSO/STS provider** or a default chain backed by an approved dev identity.

### 11.2. What If the ECS Role Is Changed?

When an admin swaps role attachments or policies, credential caches may hold old sessions briefly. You must:

- Identify issued sessions, remaining TTL, and active authorizations.
- Refresh providers/rotate roles per procedure, accounting for propagation delay.
- For emergency revocation, remove policies/disable roles per docs and verify old tokens lose access; never assume waiting for cache refresh equals revocation.
- Never hardcode old role names in deployments after ops switched roles.

## 12. ACK RRSA: One RAM Role per Kubernetes ServiceAccount

### 12.1. Why Not Share the ECS Node Role?

Multiple Pods on the same ACK ECS worker node can share the **node instance role** if all access IMDS. **RAM Roles for Service Accounts (RRSA)** assigns one RAM role per ServiceAccount; the Pod receives a projected **OIDC JWT token file**, and the SDK calls **STS `AssumeRoleWithOIDC`** for Pod-scoped STS credentials.

```mermaid
sequenceDiagram
    autonumber
    participant K as ACK OIDC Token Projector
    participant P as orders-sa Pod
    participant C as Credentials Java Provider
    participant STS as AssumeRoleWithOIDC
    participant API as OSS/ECS OpenAPI
    K->>P: Mount OIDC token file, inject env
    P->>C: Role ARN, OIDC provider ARN, token path
    C->>P: Read current OIDC token
    C->>STS: OIDC token and role/provider ARNs
    STS->>STS: Check issuer, audience, subject trust
    STS-->>C: STS AK/Secret/Token + expiration
    C->>API: Sign requests with current STS
    API-->>C: Authorized response
    Note over K,STS: Token file rotates; provider can renew STS
```

### 12.2. Requirements per 2026 Docs

- Supported ACK Managed/Serverless/Edge editions, Kubernetes **1.22+**.
- Cluster **RRSA OIDC** enabled, with issuer URL and provider ARN.
- RAM role trust policy matching **issuer, audience, subject**.
- Pod runs with the **assigned ServiceAccount**, not accidentally `default`.
- Token file mounted/rotated via Kubernetes service account token projection.
- Application uses **Alibaba Cloud SDK V2.0** and an OIDC-capable credential provider.
- VPC permits traffic to **STS and OpenAPI** endpoints in the right region.

Minimum Java Credentials version **0.2.10** for RRSA per Alibaba Cloud docs; pick a newer release vetted for security and compatibility.

### 12.3. Three Commonly Confused Fields

| Field | Example Value | Role |
|---|---|---|
| RAM role ARN | `acs:ram::<account-id>:role/orders-oss-reader` | Target STS role |
| OIDC provider ARN | `acs:ram::<account-id>:oidc-provider/ack-rrsa-...` | Cluster's trusted IdP |
| OIDC subject | `system:serviceaccount:commerce-test:orders-sa` | `oidc:sub` condition |

OIDC `aud` is normally **`sts.aliyuncs.com`** in ACK RRSA. That is an **audience claim**, not a network endpoint; private STS calls can use an endpoint like `sts-vpc.<region>.aliyuncs.com`.

### 12.4. Trust Policy Restricted to One Namespace/ServiceAccount

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Federated": ["<CLUSTER_OIDC_PROVIDER_ARN>"]
      },
      "Condition": {
        "StringEquals": {
          "oidc:iss": "<CLUSTER_OIDC_ISSUER_URL>",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "system:serviceaccount:commerce-test:orders-sa"
        }
      }
    }
  ]
}
```

Replace issuer/ARNs with exact ACK Console values. **Never wildcard the entire cluster in `oidc:sub`** when only one ServiceAccount needs access. Trust allows STS exchange, while the **role access policy** still needs `oss:GetObject` or permitted actions attached.

## 13. ACK RRSA: Webhook Configuration, ServiceAccounts, and Token Injection

### 13.1. Documented Workflow

1. Enable **RRSA OIDC** under ACK Cluster Information → Security and Auditing.
2. Record the **OIDC issuer URL** and **OIDC provider ARN**.
3. Create a RAM role trusting the cluster's OIDC IdP and exact `oidc:sub` ServiceAccount.
4. Attach a narrow policy to the role.
5. Install **`ack-pod-identity-webhook`** if using auto-injection.
6. Label the namespace `pod-identity.alibabacloud.com/injection: "on"`.
7. Annotate the ServiceAccount with `pod-identity.alibabacloud.com/role-name`.
8. Deploy the Pod/Deployment with the right `serviceAccountName`, verifying env vars/token files.

### 13.2. Lab ServiceAccount Manifest

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-test
  labels:
    pod-identity.alibabacloud.com/injection: "on"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-sa
  namespace: commerce-test
  annotations:
    pod-identity.alibabacloud.com/role-name: orders-oss-reader
```

### 13.3. Sample Deployment Manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: commerce-test
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-sa
      containers:
        - name: app
          image: <APPROVED_ACR_IMAGE_DIGEST>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
```

This is an **educational manifest**, not a production-hardened Deployment. Production requires real image digests, CPU/memory limits, non-root `securityContext`, `NetworkPolicy`, graceful shutdown, secret-free logging, probes, and disruption budgets.

### 13.4. Env Variables Injected by the Webhook

| Name | Meaning |
|---|---|
| `ALIBABA_CLOUD_ROLE_ARN` | Target role ARN |
| `ALIBABA_CLOUD_OIDC_PROVIDER_ARN` | OIDC IdP ARN |
| `ALIBABA_CLOUD_OIDC_TOKEN_FILE` | Projected OIDC JWT path |
| `ALIBABA_CLOUD_STS_ENDPOINT` | STS endpoint (may be VPC endpoint) |
| `ALIBABA_CLOUD_STS_REGION` | STS region |
| `ALIBABA_CLOUD_VPC_ENDPOINT_ENABLED` | VPC access option |

The OIDC JWT file is a **credential exchanged with STS**, even though it is not an Alibaba AK. Never log JWT contents or copy them into ConfigMaps or static env vars; ACK rotates the file automatically, and the SDK must read the **current** token on each authentication.

### 13.5. Prevent Fallback to the Node Role in ACK

If OIDC vars are absent, the default credential chain may keep searching profiles or ECS metadata—dangerous because the service would run as the **broad node role**. To fail closed:

- Never bundle AKs or `~/.aliyun/config.json` into images.
- Verify OIDC vars and token file presence.
- Use an **explicit OIDC provider** or disable metadata fallback via `ALIBABA_CLOUD_ECS_METADATA_DISABLED=true`.
- Negative test: a Pod with a different ServiceAccount must fail to access `orders-sa`'s bucket role.

## 14. Java Credentials SDK with `oidc_role_arn`

### 14.1. Explicit Provider for ACK

```java
package example.identitylab;

import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

public final class RrsaCredentialFactory {
    private RrsaCredentialFactory() {}

    public static Client createForAck() throws Exception {
        Config cfg = new Config();
        cfg.setType("oidc_role_arn");
        cfg.setRoleArn(requireEnv("ALIBABA_CLOUD_ROLE_ARN"));
        cfg.setOidcProviderArn(requireEnv(
                "ALIBABA_CLOUD_OIDC_PROVIDER_ARN"));
        cfg.setOidcTokenFilePath(requireEnv(
                "ALIBABA_CLOUD_OIDC_TOKEN_FILE"));
        cfg.setRoleSessionName("orders-sandbox-rrsa");
        cfg.setRoleSessionExpiration(3600);
        return new Client(cfg);
    }

    private static String requireEnv(String key) {
        String v = System.getenv(key);
        if (v == null || v.isBlank()) {
            throw new IllegalStateException(
                "Required identity configuration is missing: " + key);
        }
        return v;
    }
}
```

This provider **needs no long-lived AK**. Combining with a product SDK:

```java
com.aliyun.credentials.Client provider =
    RrsaCredentialFactory.createForAck();
com.aliyun.teaopenapi.models.Config cfg =
    new com.aliyun.teaopenapi.models.Config();
cfg.setEndpoint("<APPROVED_OPENAPI_ENDPOINT>");
cfg.setCredential(provider);
// Instantiate the matching generated product Client; reuse as singleton in Spring Boot.
```

The second snippet is a **fragment** needing an actual endpoint and product SDK. Session expiration must fit within the role's allowed limit. Once ACK injection is verified, you could use the default chain's `new com.aliyun.credentials.Client()`, provided AK/profile shadowing is prevented.

### 14.2. Three Tokens That Never Substitute for One Another

| Token | Issuer | Purpose |
|---|---|---|
| ServiceAccount OIDC JWT | ACK token projector | STS `AssumeRoleWithOIDC` |
| STS AK/Secret/SecurityToken | Alibaba STS | Sign Alibaba OpenAPI |
| Kubernetes API ServiceAccount token | Kubernetes API server | K8s API via RBAC |

Never use a K8s/OIDC JWT directly to sign `ecs:DescribeRegions`. The app must use a provider exchanging OIDC for STS credentials before calling OpenAPI.

## 15. `AssumeRole` and Cross-Account Role Chaining

### 15.1. When Use `AssumeRole` Instead of a Direct Instance Role?

- CI/CD in account A deploying to account B without storing B's AKs.
- Developers temporarily elevating privileges within an account via role-based SSO.
- A Java service on ECS in account A reading an OSS bucket in account B.
- Automation needing a narrow session policy for a batch job.
- External workloads lacking ECS/RRSA yet holding a source identity to assume roles.

### 15.2. Cross-Account Flow

```mermaid
flowchart LR
    APP["ECS Workload Account A"]
    RA["Instance role A STS"]
    STS["STS AssumeRole target B"]
    RB["Target role B STS"]
    OSS["OSS Account B"]
    TRUST["Target role B trusts role A ARN"]
    APP --> RA --> STS
    TRUST --> STS
    STS --> RB --> OSS
```

Checklist:

1. Role A has `sts:AssumeRole` on **the exact role B ARN**.
2. Role B trust policy permits **role A's ARN**, avoiding whole-account trust unless required.
3. Role B permissions allow only necessary APIs/resources.
4. Session policy can narrow further, never expand.
5. Product client uses the **role B STS provider**, auto-renewing as needed.
6. ActionTrail records session name/source role; consider `ExternalId` for third-party integrations.

### 15.3. Credential Source Using AK: `ram_role_arn`

```java
import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

Config cfg = new Config();
cfg.setType("ram_role_arn");
cfg.setAccessKeyId(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_ID"));
cfg.setAccessKeySecret(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET"));
cfg.setRoleArn(System.getenv("ALIBABA_CLOUD_ROLE_ARN"));
cfg.setRoleSessionName("shop-lab-assume-role");
cfg.setRoleSessionExpiration(3600);
Client provider = new Client(cfg);
// Provider uses source AK to call AssumeRole and renew STS.
```

**Transitional pattern only:** the source still uses a RAM user AK in environment variables. Never use root AKs; prefer role-based SSO/ECS/ACK to eliminate permanent AKs wherever possible.

### 15.4. Chaining Without Long-Lived AKs

Per Credentials Java V2.0 docs, shared profile `config.json` supports **`ChainableRamRoleArn`** and `source_profile`, allowing an ECS instance role or OIDC source to assume a target role. Illustrative structure:

```json
{
  "current": "target-reader",
  "profiles": [
    {
      "name": "source-ecs",
      "mode": "EcsRamRole",
      "ram_role_name": "shop-source-instance-role"
    },
    {
      "name": "target-reader",
      "mode": "ChainableRamRoleArn",
      "source_profile": "source-ecs",
      "ram_role_arn": "acs:ram::<TARGET_ACCOUNT_ID>:role/shop-report-reader",
      "ram_session_name": "shop-lab-report-reader",
      "expired_seconds": 3600
    }
  ]
}
```

Never commit profiles containing **AccessKeys** or STS secrets to Git, and never copy `~/.aliyun/config.json` from a laptop into images. If production uses profile chaining with ECS metadata, enforce IMDSv2, a current SDK version, and security review.

### 15.5. Limits of Role Chaining

Chaining adds trust boundaries, overhead, and session duration/quota limits per STS/role rules. Never assume `DurationSeconds=43200` works inside chains; check STS docs for the scenario. Prefer direct role trust over three-hop chains unless organizationally required.

## 16. Credentials URI and External Token Brokers

### 16.1. When Apps Run Outside ECS/ACK

An on-prem workload can use an organization-managed **credential broker**. Alibaba Cloud Credentials supports `credentials_uri`, where the provider calls an HTTP(S) endpoint adhering to a contract returning temporary credentials, caching and renewing them.

```json
{
  "Code": "Success",
  "AccessKeyId": "STS.REDACTED_EXAMPLE",
  "AccessKeySecret": "REDACTED",
  "SecurityToken": "REDACTED",
  "Expiration": "2026-12-01T00:00:00Z"
}
```

### 16.2. Sample Java Config

```java
com.aliyun.credentials.models.Config cfg =
    new com.aliyun.credentials.models.Config();
cfg.setType("credentials_uri");
cfg.setCredentialsUri(System.getenv("ALIBABA_CLOUD_CREDENTIALS_URI"));
com.aliyun.credentials.Client provider =
    new com.aliyun.credentials.Client(cfg);
```

### 16.3. Broker/Token Proxy Risks

This endpoint returns **AK secrets + security tokens** and must be tightly guarded:

- Never accept URIs from untrusted client inputs, preventing SSRF/credential exfiltration.
- Use private networking, TLS certificate validation, and workload auth/mTLS where supported.
- The broker server must verify **caller identity**, tenant-to-role mappings, and scopes.
- Audit issuance/expiration metadata without logging credential values.
- Rate-limit requests, monitor availability, and alert when the broker is down.
- Never dispense admin role credentials just because a caller can reach the URL.

## 17. Auto-Refresh Mechanics in Java Credentials

### 17.1. Provider-Maintained Cache

Per docs dated **21/06/2026**, `ram_role_arn`, `ecs_ram_role`, `oidc_role_arn`, and `credentials_uri` support auto-refresh:

1. On the first `getCredential()`, the provider fetches STS credentials from the source.
2. The provider caches the credential set and `Expiration`.
3. Subsequent calls on the same client instance reuse the cache without re-calling STS/IMDS.
4. Once expired, the provider fetches fresh credentials and updates the cache.
5. Specifically, **`ecs_ram_role`** is documented as proactively refreshing **15 minutes** before expiration.

```mermaid
flowchart TD
    REQ["Product SDK needs credentials"]
    CACHE{"Cached credential valid?"}
    USE["Sign with cached credential"]
    REF["Fetch from IMDS / STS / URI"]
    OK{"Refresh succeeded?"}
    SAVE["Cache new STS and expiration"]
    ERR["Bounded error path, no insecure fallback"]
    REQ --> CACHE
    CACHE -- Yes --> USE
    CACHE -- No --> REF
    REF --> OK
    OK -- Yes --> SAVE --> USE
    OK -- No --> ERR
```

### 17.2. Do Not Apply the 15-Minute Rule to Every Provider

Docs specifically cite **15-minute** proactive refresh for **`ecs_ram_role`**. Never assume `ram_role_arn`/`oidc_role_arn` share that exact threshold or background scheduler; behavior depends on SDK/version. Test refreshes across real lifetimes and monitor logs/STS errors.

### 17.3. Use a Singleton and Do Not Rebuild Clients per Request

```java
// Spring Boot @Configuration fragment; add imports for real usage.
@Bean
com.aliyun.credentials.Client credentialsForEcs() throws Exception {
    com.aliyun.credentials.models.Config cfg =
        new com.aliyun.credentials.models.Config();
    cfg.setType("ecs_ram_role");
    cfg.setDisableIMDSv1(true);
    return new com.aliyun.credentials.Client(cfg);
}
```

Product OpenAPI clients reference the provider bean via `setCredential`. If an app needs two roles, create **two clearly scoped providers** rather than mutating one provider across request threads.

### 17.4. Illustrative Timeline

```text
AssumeRole duration: 3,600 s.

T+0:      Cache empty -> provider fetches session A.
T+300:    Reuse session A.
T+3600+:  Session A expired -> provider fetches session B when needed.
T+3900:   Session B still valid -> reuse B.

Note: ECS provider may proactively refresh earlier.
Timeline illustrates lifecycle concepts, not a scheduler SLA.
```

Never verify refresh by printing AK secrets and tokens to logs. Log only **credential acquisition outcomes**, permitted role identity metadata, expiration/age, request IDs, and OpenAPI success. In CI, use mock providers or sandbox STS audit trails.

### 17.5. Calling STS on Every Request Is Both Costly and Risky

If a service makes 1,000 API calls/s and runs `AssumeRole` on every call, 3,600 seconds produce **3.6 million STS calls** by rough multiplication. That inflates latency, session counts, quota usage, and throttling, whereas one shared provider cache serves countless requests within the session lifetime.

### 17.6. Do Not Write Custom Timers Instead of Using the SDK Unnecessarily

A DIY timer must handle clock skew, races, stale reads, retry storms, refresh locks, atomic updates across AK/secret/token triples, and STS outages. Prefer official providers; write custom ones only when integrations lack official support and with thorough unit/integration/observability coverage.

## 18. Concurrency, STS Outages, and Session Lifetimes in Spring Boot

### 18.1. Many Request Threads Hitting Expiration Simultaneously

If 200 servlet threads each instantiate `new Client()` and call STS, massive redundant traffic ensues. Use singleton Credentials providers and product clients to share caches. Each process keeps one provider, yet **200 ACK Pods** maintain 200 caches; rolling deployments/`maxSurge`, backoff, and quota planning mitigate startup bursts.

### 18.2. Clock Skew and UTC

Token expiration and request signatures fail if ECS/Pod clocks drift. Maintain NTP sync; use `Instant.now()`/UTC when evaluating `Expiration`. Never compare token expiry in browser timezones; never alter system clocks to "extend" STS.

### 18.3. STS Endpoints and VPC Networking

ACK RRSA often injects `ALIBABA_CLOUD_STS_ENDPOINT=sts-vpc.<region>.aliyuncs.com`. Verify:

- Private STS endpoint supports your region/edition.
- VPC DNS, routes, NACLs/SGs, HTTPS 443, and TLS trust.
- Whether the SDK version honors the env var or needs explicit `STSEndpoint`.
- Proxies never intercept/steal STS HTTP headers/bodies.

**Metadata endpoint `100.100.100.200` is not an STS API endpoint.** Never put the metadata IP into Java STS endpoint configuration.

### 18.4. Timeouts/Retries Must Not Breach Business SLOs

Suppose an OSS GET request has a 3-second deadline, yet the credential provider waits 10 seconds on STS after token expiry. Enforce bounded timeouts/bulkheads and graceful 503/retries at the request layer; never let client threads hang indefinitely. Credential refresh errors and OSS permission denials require **different retry strategies**.

### 18.5. After a Role Is Revoked

Providers may still cache an earlier credential session. Role policy changes take effect in the authorization pipeline; never equate cached tokens with active permissions. In emergency revocations, verify actual resource access via controlled negative tests and ActionTrail while disabling/detaching roles/policies per incident response—never just wait for cache expiry.

## 19. When Issue STS to Browser/Mobile Instead of the Java Server?

### 19.1. Never Embed Permanent AKs in External Clients

Mobile/web apps often upload images directly to OSS. Embedding a **long-lived RAM user AK** in JavaScript or mobile APKs is dangerous: users can extract binaries/bundles or network payloads.

Common solution:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser/Mobile
    participant API as Spring Boot Identity Backend
    participant STS as Alibaba STS
    participant OSS as OSS Bucket
    B->>API: Authenticated request for upload scope
    API->>API: Authenticate user, authorize object key
    API->>STS: Assume narrow upload role / session policy
    STS-->>API: Temporary scoped STS credentials
    API-->>B: Scoped temporary credential / upload policy
    B->>OSS: Upload object with STS or signed URL
    OSS-->>B: Upload status
```

The backend must scope access strictly to the **bucket/prefix/key the user is authorized for**, with short lifetimes, size/content-type constraints where supported, and anti-abuse rate limits. Never issue an account-wide `oss:*` token just to skip writing authorization logic.

### 19.2. STS vs. Presigned URLs

| Option | When Suitable | Risks to Control |
|---|---|---|
| Temporary STS credentials | Client needs multiple scoped OSS operations | Over-granting actions/prefixes |
| Short-lived presigned URL | One specific PUT/GET | URL leakage, replay within TTL, content constraints |
| Backend proxy upload | Direct content/compliance inspection needed | Bandwidth/backend CPU/cost |

**Never issue STS tokens letting the client pick `RoleArn` or `Policy` arbitrarily.** The backend must construct/pin policies server-side from verified permissions. Reject any client attempts requesting admin roles at the application layer.

### 19.3. Why Never Hand ECS Instance Role Credentials Directly to Browsers?

An ECS instance role may hold service-wide privileges. Returning raw metadata STS credentials to browsers exposes internal privileges never meant for end users. Issue dedicated upload roles or **backend-generated presigned URLs** scoped to specific authorizations instead.

### 19.4. Client-Side Refresh Differs from Backend Refresh

A Java backend provider auto-renews role credentials for hours. **Mobile/browsers** do not share that source identity; when client-side STS expires, the client re-authenticates with the backend to obtain a new token/upload URL. Never store long-lived STS-issuing AKs on clients.

## 20. Session Permissions, Role Trust, and Resource Policies: Layer-by-Layer Triage

### 20.1. Three Stages Where Access Can Be Blocked

```mermaid
flowchart TD
    START["Java needs OpenAPI access"]
    SOURCE{"Identity source available?"}
    TRUST{"STS AssumeRole/trust succeeds?"}
    RESOURCE{"Product API permission allowed?"}
    OK["OpenAPI success"]
    A["IMDS/OIDC/profile/credential URI issue"]
    B["Caller sts:AssumeRole / trust / issuer mismatch"]
    C["Role policy / session policy / bucket policy / resource"]
    START --> SOURCE
    SOURCE -- No --> A
    SOURCE -- Yes --> TRUST
    TRUST -- No --> B
    TRUST -- Yes --> RESOURCE
    RESOURCE -- No --> C
    RESOURCE -- Yes --> OK
```

### 20.2. STS Assumption Succeeds Yet OSS Returns `AccessDenied`

This is **not a credential refresh failure**. Check:

- Does the role hold `oss:GetObject` on the exact Resource ARN?
- Does a Bucket/Object Policy impose an explicit deny or extra rule?
- Did an `AssumeRole` `Policy` session policy cut away the permission?
- Were key/prefix or region/bucket mistyped?
- Are there bucket ownership/cross-account resource constraints?
- Did the STS session assume the intended role, or did the default chain pick another identity?

Never grant `AdministratorAccess` as a "quick fix" for a bad prefix ACL.

### 20.3. STS `AssumeRole` Returns `AccessDenied`

Verify both the **source role/user identity policy** granting `sts:AssumeRole` on the target role and the **target trust policy** listing the source principal ARN. For OIDC RRSA, check issuer/audience/subject/ServiceAccount namespace and JWT file; external OIDC identities need no RAM-user identity policy like RAM-to-RAM AssumeRole does.

### 20.4. Token Length Is Not Fixed

2026 RAM FAQ docs note `SecurityToken` has no fixed maximum length for apps to rely on. Never declare a `VARCHAR(256)` DB column and truncate STS tokens. **Never store STS tokens in RDS** unless a security-approved credential broker workflow specifically requires it—with encryption, TTLs, access audits, and zero plaintext logs.

## 21. Observability for Credential Acquisition and Refresh

### 21.1. Metrics to Track

| Metric / Signal | Purpose | Avoid |
|---|---|---|
| `credential_acquisition_success_total` | Tracks STS acquisition | Full tokens as labels |
| `credential_refresh_failure_total` | Renewal errors per provider | Logging AK secrets |
| `credential_time_to_expiry_seconds` | Time remaining before expiry | Wrong-timezone alerts |
| `sts_assume_role_latency_ms` | STS network/auth latency | Logging token request bodies |
| `sts_throttling_count` | STS quota hits during rollouts/bursts | Unbounded retries |
| `imds_v2_error_count` | ECS metadata unreachable | Falling back to IMDSv1 |
| `oidc_token_file_read_error_total` | ACK injection/permission/rotation bugs | Logging OIDC JWTs |
| `openapi_403_count` | Role/session/resource policy denials | Conflating with STS timeouts |
| `openapi_5xx_or_network_timeout` | API service/connectivity faults | Treating as access denied |
| `wrong_identity_detected` | Default chain selected wrong principal | Exposing unnecessary principal data |

Metric names are **suggested instrumentation**, not built-in metrics from `credentials-java` or CloudMonitor. If the SDK lacks safe refresh metrics, wrap operation boundaries/exception handlers or use dependency instrumentation **without capturing raw STS values**.

### 21.2. ActionTrail and STS Session Audits

When a RAM role is assumed, **STS calls** and resource access can produce audit trails depending on ActionTrail/region/service support. Record:

- Role ARN/source account identity and session name.
- Target OpenAPI action, resource, timestamp, result/code, and `RequestId`.
- Build SHA/image digest/Pod/instance ID for correlation.
- Changes to trust policies, permission policies, role attachments, and OIDC providers.
- Spikes in `AssumeRole` calls or assumptions from unexpected sources.

Never copy STS secrets/tokens into logs even partially masked. **Source logs themselves can be sensitive data**; apply SLS/ActionTrail RBAC, retention, and masking.

### 21.3. Health Probes Should Not Call STS Every Time

If `/actuator/health/readiness` calls live STS every few seconds, hundreds of pods generate heavy STS load; during a brief STS blip, every Pod turns unready, causing cascading failures even though cached credentials are still valid. Instead:

1. Liveness checks only the process, calling neither STS nor OSS.
2. Readiness combines local state and essential business checks without requiring every external dependency to be UP on every probe.
3. Synthetic monitors run on a controlled cadence to test credential renewal in sandboxes.
4. Alert separately on refresh failures and time-to-expiry without storing secrets.

### 21.4. Structured Log Sample **Containing Zero Credentials**

```json
{
  "timestamp": "2026-11-29T08:00:00Z",
  "service": "orders-api",
  "environment": "lab",
  "provider_type": "oidc_role_arn",
  "role_alias": "orders-readonly",
  "operation": "ecs:DescribeRegions",
  "status": "success",
  "request_id": "synthetic-request-id",
  "credential_refresh_result": "not_logged_per_request"
}
```

This is an **illustrative** log structure. Never include `SecurityToken`, raw credentials, OIDC JWTs, signed `Authorization` headers, tokenized signed URLs, or secret-bearing query parameters.

## 22. Handling Retries, Expiration, and STS-Specific Errors in Java

### 22.1. Layered Error Table

| Symptom | Error Layer | Analysis and Remediation |
|---|---|---|
| `unable to get credentials from any provider` | Default chain | No configured identity; check env/profile/IMDS/OIDC |
| `InvalidAccessKeyId.NotFound` | AccessKey/identity | Stale/revoked AK, wrong ID/source |
| `InvalidSecurityToken.Expired` | STS expiration | Static STS or failed auto-refresh; check provider/source |
| `InvalidSecurityToken` | Signature/triple mismatch | Three STS fields not from same session, clock skew |
| `NoPermission` on `AssumeRole` | STS trust/caller policy | Check both source `sts:AssumeRole` and target trust |
| `EntityNotExist.Role` / wrong ARN | RAM resource | Wrong Role ARN/account/role name |
| `AccessDenied` after STS succeeds | Product API permission | Role/session policy/bucket ACL/resource |
| ECS IMDS `403` | IMDSv2 required/metadata mode | Check SDK version, token mode, no IMDSv1 fallback |
| Metadata `404` for role | Role name/attachment | ECS has no attached role or wrong name |
| `Read timed out` on OIDC STS | Network/proxy/endpoint | VPC DNS/HTTPS, NACL/SG, TLS |
| OIDC `InvalidIdentityToken`/trust deny | RRSA | Issuer/aud/sub mismatch, stale projected token |
| `Throttling`/`ServiceUnavailable` | STS/OpenAPI capacity | Bounded exponential backoff+jitter |
| Works on laptop, 403 on Pod | Wrong provider/identity | Env AK shadows OIDC or wrong Pod role policy |
| Fails after scaling/redeploy | Stampede/STS quota | Reuse provider + rolling updates |
| Root AK unexpectedly used | Credential shadowing | Static env/system properties/profiles took precedence |

Exact error codes **can vary across products and SDK versions**. Use `RequestId` and masked error payloads against the matching error docs rather than assuming all 403s share one root cause.

### 22.2. Retry Policies Must Classify Errors

| Error | Retry? | Reason |
|---|---|---|
| STS timeout / transient 5xx | **Yes**, bounded backoff/jitter | Potentially recoverable |
| STS `Throttling` | **Yes**, honoring `Retry-After`/backoff | Avoid retry storms |
| Malformed `RoleArn` | **No** until config is fixed | Permanent error |
| OIDC issuer/audience mismatch | **No** until trust/token is fixed | Role cannot be assumed |
| OpenAPI `AccessDenied` | **No** infinite auto-retry | Missing permissions/scope |
| OpenAPI idempotent GET timeout | **Possible**, within budget and deadline | Side-effect free |
| OpenAPI create/update/delete timeout | **Careful** | Operation may have succeeded despite lost response |

### 22.3. Never Loop `AssumeRole` Infinitely in Exception Handlers

Anti-pattern:

```java
// DO NOT DO THIS: infinite uncategorized retries.
while (true) {
    try {
        return callAlibabaApi();
    } catch (Exception ignored) {
        // Immediate retry: may hit AccessDenied forever.
    }
}
```

Instead:

- Let the SDK provider manage credential refreshes.
- Retry OpenAPI only on retryable error classes with **max attempts** and **overall timeouts**.
- Ensure operations are idempotent or carry `ClientToken` where supported.
- Retain `RequestId` to verify outcomes before retrying resource mutations.
- Return controlled errors upstream without leaking secrets.

### 22.4. Classified Error Handling Example (Pseudocode)

```java
try {
    // call product SDK with provider (not static STS)
    invokeReadOnlyOperation();
} catch (Exception ex) {
    String code = extractAlibabaErrorCodeWithoutSecrets(ex);
    if (isTransientNetworkOrThrottling(code)) {
        // Bounded retry/backoff/jitter within deadline.
        scheduleLimitedRetry();
    } else if (isAuthOrPermissionError(code)) {
        // Fail closed; triage RAM/trust/provider identity.
        alertSecurityOrOperator();
    } else {
        throw ex;
    }
}
```

This is **pseudocode**; implement helpers, checked exception handling, metrics, and SDK-specific exception parsing. Never copy this fragment into production claiming you have complete retry safety.

## 23. Security: From Metadata SSRF to OIDC/STS Credential Leaks

### 23.1. Easily Overlooked Leak Paths

- `System.out.println(credential)` or logging full SDK Configs.
- Custom wrapper `exception.toString()` dumping request headers.
- HTTP access logs recording query strings with presigned OSS URLs.
- Publicly exposed Actuator `/env`, `/configprops`, or debug endpoints.
- `kubectl describe pod` exposing secret env vars in certain setups.
- OIDC token files mounted into unprivileged sidecars/containers.
- Docker images containing `~/.aliyun/config.json` or `application-prod.yml` with AccessKeys.
- CI/CD artifact dumps, unit test reports, APM traces, or broad SLS log retention.
- SSRF hitting the ECS metadata endpoint and stealing instance role STS credentials.

### 23.2. Use Secrets Manager When Workload Identity Is Impossible

If a legacy SDK strictly requires a permanent AK:

1. Use a **least-privilege RAM user AK** (never root).
2. Store in **KMS Secrets Manager**/vault with audited rotation.
3. Never bake secrets into images/IaC.
4. Restrict IAM/network access, monitor usage, and track expiration/rotation.
5. Plan migration to ECS roles/RRSA/OIDC providers.

KMS protects storage/distribution far better than plaintext files, yet **never turns a permanent AK into temporary STS**.

### 23.3. Minimal Policy Design and Evaluation

| Principle | Example |
|---|---|
| Scoped action | `oss:GetObject`, not `oss:*` |
| Scoped resource | Specific bucket prefix |
| Scoped trust | Specific OIDC `sub` namespace/ServiceAccount |
| Short session | `DurationSeconds` fit for the job, not maxed out blindly |
| No static fallback | Explicit ECS/RRSA provider |
| Separation of duty | Platform admin attaches roles; app roles only call data APIs |
| Transport security | STS/OpenAPI HTTPS, IMDSv2 |
| Audit | STS sessions, role/policy changes, OpenAPI requests |
| Rotation/revoke | Runbooks ready for token/role exposure |

### 23.4. Broad Trust Policies Are More Dangerous Than You Think

A trust policy open to an entire account or unconstrained OIDC subjects lets unintended principals assume the role. If an app role has `oss:DeleteObject` or ECS/VPC admin rights, the blast radius is huge. Review `Principal`, `Condition`, `ExternalId`, and `AssumeRole` change logs—never inspect only the role's permission policy.

### 23.5. Temporary Credentials Are Still Real Credentials

Even if an STS token expires in one hour, **it authorizes real actions during that hour**. Never share publicly, never embed in browsers outside controlled scoped delegation, never paste into tickets/chats, and never log STS pairs "for debugging."

## 24. Credential Exposure Incident Response Plan

### 24.1. Containment Priorities

1. Identify the leaked credential type: **RAM user AK**, **STS session**, **OIDC JWT**, or **IMDS metadata token**.
2. Record timestamp, source workload, assumed role/session, and accessible resources without copying the token into incident notes.
3. Constrain permissions and revoke via supported RAM mechanisms; for suspected STS leaks, you may need to **remove/detach role policies**, disable the role, or follow FAQs to strip permissions from active sessions.
4. Fix the leak source (repo, debug endpoint, token file mount, CI secrets, SSRF).
5. Inspect ActionTrail/OSS/ECS API access logs for anomalies within the exposure window.
6. Rotate any permanent AKs involved and purge secret-bearing caches/log artifacts per policy.
7. Restore least-privilege access cleanly through security-reviewed roles/policies without breaking production unexpectedly.
8. Re-test IMDSv2/RRSA trust and negative access from unrelated workloads.

### 24.2. Why "Wait One Hour" Is Not Incident Response

Max role sessions and STS TTLs can span multiple hours depending on config; before expiration, attackers stay active. Once role permissions change, verify **effective access is revoked** via controlled tests and audits rather than assuming credential provider refreshes protect you while old tokens remain valid.

### 24.3. If an OIDC JWT Leaks

A JWT can be exchanged for STS within its validity window and trust scope. Narrow `oidc:sub`/`aud` trust, lock down token file ACLs/volumes, rotate workload/service accounts, and audit cluster OIDC IdP configuration. Never swap a JWT for a static AccessKey as a "quick fix."

## 25. Costs, Quotas, and Availability of STS/SDKs

### 25.1. RAM/STS Is Control Plane; Costs Span the Whole Workload

Usually far more consequential than any direct STS call fee are:

- **STS API quotas/throttling** when hundreds of Pods renew simultaneously.
- **ECS/ACK compute** for Java processes and networking.
- **OpenAPI product request quotas/fees** across ECS, OSS, RDS, etc.
- **ActionTrail/SLS/ARMS** audit/trace/metric storage.
- **Private endpoints, NAT/Internet egress** per network topology.
- **KMS Secrets Manager** if using a secret broker.

Never assume every STS call is billed or every OpenAPI call is free; check current pricing per product/region. Provider caching lowers STS load/quotas/latency, though it does not eliminate all API costs.

### 25.2. "Refresh Storm" Math

```text
200 Pods × 1 credential refresh per hour = 200 calls/hour
  (approximate model; excludes retries, rebalances, role chaining).

If every HTTP request assumes a role:
  200 Pods × 50 req/s/Pod × 3600 s
  = 36,000,000 STS calls/hour.
```

These illustrative numbers highlight caching benefits; they are **not** Alibaba Cloud STS billing or quota forecasts. Across 200 Pods, each source role/chain may need multiple STS calls. Check regional STS quotas and burst behavior.

### 25.3. Availability and Cached Credentials

During a brief STS outage:

- Still-valid cached credentials can keep serving product API calls per provider/cache behavior.
- Once expired, failed renewals cause OpenAPI requests to fail.
- Never artificially extend TTLs or strip `SecurityToken` when signing.
- Reduce blast radius with staggered rollouts, backoff/jitter, and keeping health probes off STS.
- Use regional VPC STS endpoints and verify DNS/networking/credential retries locally.

### 25.4. Overly Short Role Sessions Have Trade-Offs

A 15-minute session lowers exposure for a batch job, but across thousands of service replicas with unoptimized refreshes, STS load rises. Choose durations balancing **risk, quotas, latency, role permissions, and revocation models**, rather than blindly picking the shortest option everywhere.

## 26. CI/CD, Environments, and Identity Controls Across Releases

### 26.1. Dev/Staging/Prod Must Use Distinct Identities

| Environment | Credential Source | Guardrail |
|---|---|---|
| Developer local | SSO/CloudSSO + temporary role | Never export root AK; never commit STS to Git |
| CI build | Workload federation/short-lived CI runner role | Build artifacts contain zero credentials |
| Staging ECS | Staging instance RAM role | Accesses only staging buckets |
| Staging ACK | Staging namespace RRSA role | `oidc:sub` scoped strictly to staging SA |
| Production ECS | Production instance role | IMDSv2 required, no static fallback |
| Production ACK | Production RRSA role | Separate trust, namespace, explicit permissions |
| Incident tooling | Break-glass role with approval/MFA | Audited/expiring/minimal scope |

**Never use a production role inside integration tests** just because staging lacks an API permission. Privileged debugging commands run under separate audited identities, never embedded inside Java app images.

### 26.2. Required Pipeline Gates

```mermaid
flowchart TB
    SRC["Git commit / PR"]
    DEP["Pinned Credentials SDK + product SDK versions"]
    SCAN["SBOM + secrets/CVE scan"]
    UNIT["Provider config / policy unit tests"]
    IT["STS + OpenAPI integration sandbox"]
    IMG["Immutable ECS/ACK image with no AK"]
    STAGE["Staging role / trust / identity verification"]
    DRILL["Expiry / auth deny / outage negative tests"]
    CANARY["Production canary + ActionTrail/metrics"]
    SRC --> DEP --> SCAN --> UNIT --> IT --> IMG --> STAGE --> DRILL --> CANARY
```

### 26.3. Verifying Zero Static AKs in Artifacts

- Run SAST/secret scanning on source code and build outputs.
- Inspect Docker image layers, `application*.yml`, and Jenkins/GitHub Actions logs.
- Never copy `~/.aliyun/config.json`, shell history, or token files into images.
- Test staging startup with **zero** `ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET`.
- Log provider type and expected role ARN (controlled metadata), never tokens.
- Ensure deployment templates cannot inject root AKs via shared secret mounts.

### 26.4. Swapping Policies or Roles in a Canary

When migrating an app from static AKs to RRSA:

1. Create a RAM role with equivalent yet **narrow-scoped** permissions.
2. Enable cluster RRSA and configure the ServiceAccount/trust.
3. Deploy **one canary Pod** with zero static AK env vars; verify STS identity and OSS permissions.
4. Test from another service's Pod to confirm denial on the target resource.
5. Watch 403s, refresh errors, and STS rates before shifting traffic.
6. Roll out incrementally with a clear rollback plan—**never rolling back to a compromised secret**.
7. Post-cutover, revoke/remove the old static AK per change plan and audit logs.

### 26.5. Rolling Back IMDSv2 Metadata Enforcement

Switching ECS metadata mode from optional to required can break older SDK clients. Before enforcing required:

- Inventory `credentials-java`, SDK V1.0, Cloud Assistant, and boot agents.
- Upgrade to `credentials-java >= 0.3.10` for IMDSv2 support.
- Test staging ECS with required mode and `disableIMDSv1=true`.
- Verify startup, credential renewal, and all metadata-dependent processes/agents.
- Prepare an approved rollback plan if production still runs incompatible SDKs; **never leave IMDSv1 as the permanent default**.

## 27. Lab A – Spring Boot Java V2 on ECS with an Instance RAM Role

This first **hands-on lab** proves credentials are issued and refreshed directly inside ECS without long-term AccessKeys. The second lab in section 28 uses ACK RRSA/OIDC to contrast both workload identity sources.

### 27.1. Objective

A **test ECS instance** inside an Alibaba Cloud VPC calls read-only **ECS `DescribeRegions`** using Credentials Java **`ecs_ram_role`**. Place no AccessKeys in code/env/profiles. Verify one OpenAPI call right after startup and another across a renewal boundary without printing tokens to logs.

**Use only an authorized sandbox/account; never attach new roles or change metadata access modes on production ECS.**

### 27.2. Resource Preparation

| Resource | Lab Configuration | Prohibited |
|---|---|---|
| Test ECS | Linux, JDK 17+, private VPC | Do not share instances |
| RAM role | `ecs-lab-describe-regions`, trusts ECS service | Never attach `AdministratorAccess` |
| Role permission | `ecs:DescribeRegions` per supported policy | Never use `ecs:*` |
| IMDS | **Security Hardening Mode** | No IMDSv1 fallback |
| Java | `credentials-java >= 0.3.10`, ECS V2 SDK | Never hardcode AKs |
| Network | Route to regional ECS OpenAPI endpoint | Never expose public 8080 unnecessarily |
| Logging | `RequestId`/status, expiration if safely available | Never log STS tokens/AK secrets |
| Budget | ECS runtime quota/tags/cleanup | Never leave instances running indefinitely |

### 27.3. Step 1 – Create and Attach Role

1. Create a role with **ECS trusted principal**.
2. Attach a narrow `ecs:DescribeRegions` policy (verify policy format and resource scope per ECS RAM docs).
3. Attach the role to the test ECS instance in the ECS Console and verify attachment.
4. Enable **IMDSv2 required** metadata mode; confirm OS/SDK compatibility.
5. Use a dedicated operator identity holding `ram:PassRole` on that exact role ARN.

### 27.4. Step 2 – Code + Dependencies

Create a Spring Boot/Java test project with **ECS product SDK V2.0**, `credentials-java`, and `tea-openapi`. Use **`EcsRoleCredentialFactory`** from section 11 and `EcsReadOnlyDemo` from section 9. Provide the matching regional endpoint, e.g., **`ecs.cn-hangzhou.aliyuncs.com`** only when the lab truly resides in that region and the service supports it.

```text
Environment:
  ECS_OPENAPI_ENDPOINT=<approved-region-ecs-endpoint>
  ALIBABA_CLOUD_ECS_METADATA=ecs-lab-describe-regions
  ALIBABA_CLOUD_IMDSV1_DISABLED=true

Must NOT set:
  ALIBABA_CLOUD_ACCESS_KEY_ID
  ALIBABA_CLOUD_ACCESS_KEY_SECRET
  ALIBABA_CLOUD_SECURITY_TOKEN
```

### 27.5. Step 3 – Run from ECS

On the **lab ECS** with Java/Maven Wrapper and approved networking:

```bash
# Example commands in the lab project; never run on workspace workers.
java -version
./mvnw -B -ntp clean verify
./mvnw -B -ntp exec:java -Dexec.mainClass=example.identitylab.EcsReadOnlyDemo
```

`exec:java` requires matching Maven plugin versions in the project; otherwise package a JAR and run `java -jar` or use an authorized IDE. **Never treat documentation source fragments as a complete runnable project.**

### 27.6. Step 4 – Verify Automatic Refresh

1. Call `DescribeRegions` once; save **status 200 and request ID**.
2. Keep the **same JVM/provider instance** running.
3. After sufficient time to verify renewal, call `DescribeRegions` again.
4. Confirm token validity via **OpenAPI call success and audit events**, without printing tokens/secrets.
5. For ECS providers, the SDK proactively refreshes 15 minutes before expiry per docs; **automated grading need not wait a full hour** if mock clocks/providers are used.
6. If the role/policy is revoked in the sandbox, verify permission denial and recover per runbook.

### 27.7. ECS-Specific Negative Tests

| Test | Safe Action | Expected |
|---|---|---|
| No role attached | Test ECS without role, explicit provider | Credential acquisition fails |
| Role lacks `ecs:DescribeRegions` | Different read-only policy in sandbox | STS fetch succeeds, API returns 403 |
| `ALIBABA_CLOUD_IMDSV1_DISABLED=true` without v2 support | Isolated test | Fails closed, no downgrade |
| Wrong `ALIBABA_CLOUD_ECS_METADATA` | Wrong role name | Metadata role fetch fails |
| Accidental static AK env (no real secret) | Test chain precedence via mock/test process | Explicit ECS provider ignores static AK |
| Metadata lost in lab | Approved network isolation test | Refresh fails/alerts without logging credentials |
| STS aging | Long-lived SDK provider or fake provider test | Never uses stale STS snapshot |

**Never use production ECS to simulate lost IMDS**; the metadata IP may serve other agents on that instance.

## 28. Lab B – ACK RRSA for Java Pods Reading OpenAPI

### 28.1. Objective

A Java app on test ACK uses **RRSA OIDC + `oidc_role_arn`** to invoke read-only Alibaba Cloud OpenAPI. Another Pod under a different ServiceAccount **must lack** that permission.

### 28.2. Preparation

- ACK test cluster supporting RRSA; version and addons per docs.
- Namespace `commerce-test`, ServiceAccount `orders-sa`.
- RAM role `orders-oss-reader` or another narrowly scoped test role.
- Role trust matching `oidc:iss`, `oidc:aud`, and `oidc:sub=system:serviceaccount:commerce-test:orders-sa`.
- Webhook injection or manual projected token mount per docs.
- Java app using `RrsaCredentialFactory` and product SDK V2.0, **zero static AKs**.
- Token file path, STS endpoint, and OpenAPI endpoint reachable from the Pod/VPC.

### 28.3. Execution Steps

1. Enable RRSA OIDC and create the role trust per section 12.
2. Install the `ack-pod-identity-webhook` addon and labels/annotations per section 13.
3. Deploy the test Java app with `serviceAccountName: orders-sa`.
4. Run `kubectl get pod -o yaml` to inspect **env names and volume mounts**, never printing OIDC token contents.
5. Run a permitted read-only API operation and record `RequestId`/status.
6. Verify everything works **without permanent AKs**.
7. Test another Pod under `default` or ServiceAccount `viewer-sa` and verify denial on the target resource.
8. Check ActionTrail/session name and role trust update policies when changing service accounts.
9. Verify the app across rolling updates and credential lifecycles within quotas.
10. Delete lab workloads and revoke **only lab resources** upon completion; never delete shared production OIDC providers/roles.

### 28.4. ACK Negative Test Matrix

| Scenario | Expected |
|---|---|
| Blank `ALIBABA_CLOUD_ROLE_ARN` with explicit OIDC factory | Startup fails fast |
| JWT file missing/mis-mounted | Credential acquisition fails, no fallback |
| Trust `oidc:sub` wrong namespace | `AssumeRoleWithOIDC` denied |
| Trust `oidc:aud` wrong | OIDC token rejected |
| Role trust valid, permission missing | STS succeeds, product API returns 403 |
| Pod uses different ServiceAccount | Cannot assume target role |
| Accidental static AK env present | Default chain may shadow OIDC; explicit OIDC prevents it |
| STS VPC endpoint unreachable | Renewal fails cleanly with bounded errors/alerts |
| Projected token file copied into fixed string | After JWT rotation, next `AssumeRole` fails |
| Provider bean created per request | Excess credential fetches/quota pressure; caught by instrumentation |

### 28.5. Grading Criteria

The lab passes when learners provide evidence of **role ARN/ServiceAccount mapping**, credential provider type, OpenAPI success + controlled deny, valid VPC trust/networking, **zero raw tokens** in logs, lifecycle testing, and cleanup. A screenshot of a Running Pod alone never proves RRSA and auto-refresh work.

## 29. Runbook: Java OpenAPI Credential Failures on ECS/ACK

### 29.1. Diagnostic Decision Tree

```mermaid
flowchart TD
    A["Java OpenAPI request fails"]
    B{"Credential provider resolves?"}
    C["Check static chain, IMDS, OIDC file, profile, broker"]
    D{"STS assumption / metadata retrieval succeeds?"}
    E["Check trust, source sts:AssumeRole, token expiry, endpoint"]
    F{"Product API reachable?"}
    G["Check DNS/VPC/HTTPS/endpoint/timeouts"]
    H{"Product action allowed?"}
    I["Check role/session/resource/bucket policies and account"]
    J["Check response and RequestId, retries, business outcome"]
    A --> B
    B -- No --> C
    B -- Yes --> D
    D -- No --> E
    D -- Yes --> F
    F -- No --> G
    F -- Yes --> H
    H -- No --> I
    H -- Yes --> J
```

### 29.2. Case: STS Expires After 1 Hour

1. Check whether the client uses static **`sts`** or dynamic **`ecs_ram_role`/`oidc_role_arn`**.
2. Check whether the app **captured a `CredentialModel` at startup** and set static AK fields on the product SDK.
3. Verify the same Java Credentials client is reused across requests.
4. Check token expiry/refresh results **without logging secrets**.
5. Check STS endpoints, networking, role trust, and NTP.
6. If a dynamic provider fails renewal, fix the identity source/networking instead of masking errors via periodic restarts.

### 29.3. Case: ACK Pod Gets 403 While ECS in Same VPC Succeeds

1. Does the ACK Pod have complete RRSA vars/token files?
2. Is Pod `serviceAccountName` right, and does trust `oidc:sub` match?
3. Did the default chain pick a static AK, shared config, or ECS metadata ahead of RRSA?
4. Does the Pod's role ARN have the policy for the target resource?
5. If OpenAPI returns `AccessDenied`, check role/session/resource policies; if STS `AssumeRoleWithOIDC` denies, check trust/OIDC.
6. Isolate a test Pod to verify denials; never raise node role permissions.

### 29.4. Case: ECS IMDSv2 Returns 403

1. Is ECS metadata set to `HttpTokens=required` or optional?
2. Is `credentials-java >= 0.3.10` installed?
3. Are `setDisableIMDSv1(true)` and ECS metadata settings compatible?
4. Does the instance actually have a role attached?
5. Is the app running on real ECS, or inside local Docker/Pod lacking IMDS access?
6. Is a proxy, host firewall, or container network blocking `100.100.100.200`?
7. Never fix this by re-enabling IMDSv1 in production outside an approved temporary rollback while upgrading the SDK.

### 29.5. Case: A Static AccessKey Gets Used "Automatically"

1. Check system properties and environment variable **names without printing values**.
2. Check whether `~/.aliyun/config.json` / `ALIBABA_CLOUD_PROFILE` exists.
3. Confirm whether provider code uses an explicit provider or the default chain.
4. Confirm runtime identity via **STS `get-caller-identity`/ActionTrail** using approved tooling.
5. Strip leftover AKs/profiles, rotate any exposed tokens, and redeploy cleanly.
6. Add CI scanners/identity assertions, especially when migrating from AKs to RRSA.

### 29.6. Case: Cross-Account `AssumeRole` Returns `NoPermission`

Check both sides:

- Does caller role A's policy grant `sts:AssumeRole` on role B's ARN?
- Does role B's trust policy list exact caller A's ARN (not root/all)?
- Do `ExternalId`/conditions match?
- Is role B's max session duration high enough for the requested `DurationSeconds`?
- Does target role B have permissions for the product API once assumed?
- Are resource policies/bucket ownership rules denying access?

Never strip trust conditions or grant `AdministratorAccess` just to turn errors into successes.

### 29.7. Case: Refresh Storms During Rollouts

Reduce concurrent Pod rollouts, reuse singleton providers, and apply bounded retries/jitter. Inspect STS request counts/latency, network ACLs/DNS, token issuance rates, GC/thread pools, and image startup times. Never push `RoleSessionExpiration` past role max, and never share one root AK across everything to "cut STS traffic."

## 30. Production Pre-Flight Go/No-Go Checklist

| Item | GO When | NO-GO When |
|---|---|---|
| Identity | Specific ECS instance role or ACK RRSA | Root AK or shared static AK in app |
| Trust | Narrow ECS service/OIDC subject/caller ARN | Unapproved wildcard trust |
| Permissions | Only required actions/resources | `AdministratorAccess`, `oss:*` across all buckets |
| SDK | Credentials/providers and product SDKs pinned | Hardcoded STS credential snapshots |
| IMDS | IMDSv2 required, no v1 fallback | Legacy tokenless metadata exposure |
| OIDC | Token projection/injection/rotation working | Missing OIDC vars, node-role fallback |
| Refresh | Tested past expiry or via controlled mock | Only tested <1 min after startup |
| Network | Regional HTTPS/private endpoints | Untrusted STS URLs/proxies |
| Errors | 403 vs. STS timeout/expired classified | Infinite retries on all errors |
| Logging | Zero AK secrets/security tokens/OIDC JWTs | Credentials dumped to SLS |
| Audit | STS sessions and role/trust changes tracked | Unknown which role issued tokens |
| CI | SBOM/secret scan/identity tests | Images/profiles containing AKs |
| Rollback | Swap roles/configs without leaking secrets | Rolling back to a compromised secret |
| Cost/quota | STS calls/Pods/costs/cleanup estimated | `AssumeRole` on every HTTP request |

**Go/No-Go never rests on a single `DescribeRegions` call succeeding.** Proving a secure architecture requires verifying **right principal, permission scope, post-expiry refresh, and denial of invalid roles**.

## 31. Common Misconceptions About RAM Roles, STS, and Java Credentials

| Misconception | Reality |
|---|---|
| "A RAM role is a type of RAM user with an AccessKey." | Roles have **no** long-lived AccessKeys; trusted principals assume them for STS. |
| "A RAM role contains a list of member users." | Roles have **trust policies**, not member lists like RAM groups. |
| "An STS token is just a single `SecurityToken` string." | STS credentials comprise **AK ID + AK secret + `SecurityToken`** plus expiry. |
| "An STS token is the IMDSv2 metadata access token." | IMDSv2 tokens access metadata; STS tokens sign OpenAPI calls. |
| "An OIDC JWT signs Alibaba OpenAPI directly." | OIDC JWTs are exchanged via STS `AssumeRoleWithOIDC`. |
| "A Kubernetes ServiceAccount token is always identical to the RRSA projected OIDC token." | Token audience, file path, and purpose can differ. |
| "A role trust policy grants OSS object read rights." | Trust only governs who assumes the role; role policies grant OSS actions. |
| "If a role has OSS permissions, any RAM user can assume it." | Callers still need trust and `sts:AssumeRole` for RAM-to-RAM assumption. |
| "`AssumeRoleWithOIDC` requires a RAM user AK with `sts:AssumeRole`." | External OIDC principals are verified via IdP/JWT/trust; no RAM user AK needed. |
| "A session policy Allow can grant more permissions than the role." | Session policies only **restrict/narrow** role permissions. |
| "When STS issues session B, session A immediately invalidates." | Multiple STS sessions can remain valid concurrently. |
| "Role ARN and `RoleSessionName` are the same value." | ARN identifies the role; session name identifies an assumption instance for audits. |
| "A 12-hour session always works just by passing `DurationSeconds`." | Capped by the role's max session duration and chaining rules. |
| "Minimum STS TTL is 1 minute for every `AssumeRole`." | OpenAPI docs specify default 3,600s, minimum **900 seconds** for `AssumeRole`. |
| "Enabling auto-refresh means expired-token errors never happen." | Source identity/STS/IMDS/OIDC/networking can still fail. |
| "Credential type `sts` calls STS again automatically on expiry." | `sts` takes static values with no underlying source to renew. |
| "A `CredentialModel` fetched at startup keeps `Config` String fields updated." | Copying static AK fields snapshots them permanently. |
| "`setCredential(provider)` and `setAccessKeyId/Secret/Token` are equivalent." | Providers support dynamic resolution/caching; static fields never change. |
| "Call `AssumeRole` on every HTTP request to keep tokens fresh." | Inflates latency/quotas/throttling and sessions; use a cached provider. |
| "Creating a Java Credentials client per request has no downside." | Loses reuse/caching and hammers STS/IMDS. |
| "Every Java Credentials provider proactively refreshes 15 minutes early." | Docs specify 15-minute proactive refresh specifically for **`ecs_ram_role`**. |
| "SDK V1.0 and V2.0 share the same `Config` API." | V1 uses `DefaultAcsClient`; V2 uses `teaopenapi Config` and generated SDKs. |
| "`credentials-java 0.2.10` is enough to enforce ECS IMDSv2." | IMDSv2 Java docs require **0.3.10+**. |
| "Enabling IMDSv2 on ECS automatically stops SDKs from falling back to v1." | Configure both metadata **required** and `disableIMDSv1=true`. |
| "`100.100.100.200` is a public STS endpoint." | It is the internal ECS **instance metadata** endpoint. |
| "Reading metadata STS and returning it to browsers is safe." | Exposes the entire instance role; issue scoped roles or presigned URLs instead. |
| "An ECS instance can attach arbitrarily many roles." | An ECS instance normally attaches only **one instance RAM role**. |
| "An app on ECS automatically gets OSS permissions." | Only if a role is attached and its policy grants the exact scope. |
| "All ACK Pods should share the ECS worker-node RAM role." | Use RRSA to isolate roles per ServiceAccount/pod. |
| "Annotating a role name works even if the cluster has RRSA disabled." | Also requires OIDC provider, webhook/projection, trust, and env/file injection. |
| "`oidc:sub` is unnecessary once the issuer is trusted." | Subject constraints restrict assumption to the exact namespace/SA. |
| "`oidc:aud=sts.aliyuncs.com` is the network host to call." | Audience claims differ from STS endpoints; private VPC STS endpoints can still be used. |
| "Reading the JWT file once at startup suffices for multi-day Pods." | Projected JWTs rotate; read the current file on each auth exchange. |
| "A Pod lacking OIDC env vars always fails instead of using the node role." | Default chain can fall back to profiles/ECS metadata, causing shadowing. |
| "The default chain always checks OIDC before env AKs." | System properties/env AKs have **higher precedence than OIDC**. |
| "Running on role-attached ECS makes static env AKs harmless." | The default chain picks env AKs **before** instance roles. |
| "Having `~/.aliyun/config.json` won't affect production." | Shared profiles are checked **before ECS metadata**. |
| "Role B trusting A is enough for cross-account `AssumeRole`." | Source A also needs an identity policy allowing `sts:AssumeRole` on B. |
| "Role A can read bucket B, so role B isn't needed." | Cross-account resource policies/trusts/identities depend on topology. |
| "`ExternalId` is a password replacing trusted role policies." | It is an extra guardrail against confused deputy attacks. |
| "A Credentials URI isn't a secret because the URL returns JSON." | The response contains **raw temporary credentials**, requiring auth/network/TLS. |
| "An expired token can be extended by editing `Expiration`." | Expiry is issued and enforced server-side by STS, not client-side. |
| "Clock skew doesn't affect STS/OpenAPI requests." | Drift causes expiry and signature validation failures. |
| "If a role lacks permissions and gets 403, just retry." | Permission denials are policy errors; infinite retries fix nothing. |
| "`InvalidSecurityToken.Expired` proves an OpenAPI outage." | Often caused by static credentials or refresh/clock failures. |
| "Disabling TLS speeds up debugging STS VPC endpoints." | Creates MITM risk; fix DNS/routing/certs at the right layer. |
| "Storing an AccessKey in KMS turns it into temporary STS." | KMS secures storage; the underlying AK remains long-lived. |
| "IMDSv2 alone stops all SSRF." | Still require URL validation, egress isolation, narrow roles, and app security. |
| "Temporary STS credentials can be logged since they expire in an hour." | They are real live credentials until expiry. |
| "Issuing a new token automatically revokes all prior tokens." | Multiple sessions remain active concurrently; incidents need active revocation. |
| "Revoking a role policy means no post-incident access check is needed." | Verify effective denial and audit resource activity. |
| "Actuator UP proves STS refresh will run smoothly forever." | Dedicated synthetic renewal tests and metrics are needed. |
| "One successful startup OpenAPI call proves auto-refresh works." | Tests must cross the expiry boundary or use controlled test providers. |
| "If one SDK supports Credentials providers, all custom OSS SDKs do too." | Each product SDK needs a compatible dynamic provider interface/adapter. |
| "No AccessKeys in Java means zero IAM risk." | Mis-scoped trusts/policies/OIDC/STS/metadata still pose major risks. |

## 32. Review Questions

1. Why are RAM roles and STS generally safer than hardcoding RAM user AccessKeys?
2. Distinguish RAM user, RAM role, RAM user group, and service-linked role.
3. What does a role's trust policy decide versus its permission policy?
4. What required fields make up an STS credential set?
5. How does an STS `SecurityToken` differ from an OIDC JWT and an IMDSv2 metadata token?
6. Why can't STS `Expiration` be altered by the Java client?
7. Can two STS sessions for the same role exist concurrently? Why?
8. How does `RoleSessionName` assist ActionTrail auditing?
9. What is the default `DurationSeconds` for STS `AssumeRole`, and what governs min/max?
10. If a source RAM user has `sts:AssumeRole` yet the target role's trust omits it, what happens?
11. If STS assumption succeeds yet OSS `GetObject` returns 403, in what order do you inspect policies?
12. Can a session policy grant `oss:DeleteObject` when the role only grants `oss:GetObject`?
13. Why is `ExternalId` needed in third-party cross-account integrations?
14. Outline a pattern for Spring Boot on ECS calling ECS OpenAPI without storing AKs.
15. How many instance RAM roles can an ECS instance attach? When must apps be separated?
16. What action does `ram:PassRole` govern in ECS role attachment?
17. What is `100.100.100.200`, and who can reach it under ECS conditions?
18. What is the IMDSv2 PUT token for, and how does it differ from STS credentials?
19. Why enforce `HttpTokens=required` on ECS?
20. Why pair `setDisableIMDSv1(true)` with ECS security hardening mode?
21. What is the minimum `credentials-java` version for IMDSv2?
22. If an ECS provider returns 403 under required metadata, what are three common causes?
23. Which layers defend against SSRF stealing STS from metadata?
24. What does `ALIBABA_CLOUD_ECS_METADATA` do?
25. Why never copy metadata responses into browsers or logs?
26. Distinguish Java SDK V1.0 `DefaultAcsClient` from Java V2.0 `teaopenapi.Config`.
27. How do `credentials-java` responsibilities differ from product SDK `ecs20140526`?
28. In V2.0, how does `setCredential(provider)` differ from setting three static AK fields?
29. Why instantiate the Credentials client as a singleton in Spring Boot?
30. Does `new Client(Config(type="sts"))` auto-refresh? Why or why not?
31. List the provider types supporting auto-refresh per 2026 docs.
32. Which provider is documented as proactively refreshing 15 minutes before expiry?
33. In what order does Java Credentials' default chain check system properties, env, and OIDC?
34. If ACK RRSA has complete OIDC vars yet a static AK exists in env, what does the default provider pick?
35. How does a shared `~/.aliyun/config.json` affect the ECS default chain?
36. Why set `ALIBABA_CLOUD_ECS_METADATA_DISABLED=true` in certain RRSA Pods?
37. How does RRSA solve the shared node RAM role risk in ACK?
38. What do OIDC issuer, audience, and subject represent in a trust policy?
39. Write the `oidc:sub` condition for namespace `commerce-test` and ServiceAccount `orders-sa`.
40. Why is `oidc:aud=sts.aliyuncs.com` not equivalent to a private STS endpoint?
41. Which environment variables does `oidc_role_arn` require?
42. Why must the OIDC projected JWT be re-read from the live file?
43. How do webhook injection and manual projection differ on ACK?
44. If a Pod running a different ServiceAccount still reads OSS, what must you investigate?
45. When should you use `ram_role_arn` with a source AK versus role chaining?
46. On which sides are permissions/trusts needed for cross-account A → B?
47. How does `ChainableRamRoleArn` in a shared profile express source and target?
48. What secrets can an external credentials URI expose?
49. In Java product SDKs, why avoid capturing a `CredentialModel` into static Config?
5. With a 3,600-second role session duration, describe the cache and renewal cycle.
51. Why shouldn't STS be called on every HTTP request?
52. How do you detect wrong credential sources from chain shadowing without printing raw tokens?
53. How do STS API throttling and OpenAPI `AccessDenied` differ in retry strategy?
54. What are three possible causes of `InvalidSecurityToken.Expired`?
55. Why is clock sync/NTP critical for STS and signed OpenAPI?
56. Once role permissions are revoked, what must you do to ensure active sessions lose access?
57. What guardrails does a backend issuing STS for browser OSS uploads need?
58. How do STS credentials and presigned OSS URLs compare in scope, expiry, and operations?
59. Design negative tests for ECS IMDSv2/ACK OIDC trust without leaking credentials.
60. Write a Go/No-Go checklist covering RAM role trust, policies, SDK versions, refresh, log security, CI, and rollback.

## 33. Official References

The Alibaba Cloud documents below were consulted/verified on **29/11/2026**. Tables, methods, and environment variables reflect **SDK Java V2.0 / Credentials Java** unless noted as SDK V1.0. Before production, review the latest **product versions, instance editions, regions, STS endpoints, and release notes**.

### RAM Roles, STS, Permissions, and Token Lifecycles

- [Alibaba Cloud RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) (updated 13/10/2026).
- [Alibaba Cloud RAM — What is STS?](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-sts) (11/09/2026).
- [Alibaba Cloud RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role) (01/09/2026).
- [Alibaba Cloud RAM — Max session duration](https://www.alibabacloud.com/help/en/ram/user-guide/specify-the-maximum-session-duration-for-a-ram-role) (17/07/2026).
- [Alibaba Cloud RAM — Role/STS FAQs](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens).
- [Alibaba Cloud RAM — Policy evaluation for Assuming a Role](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role) (20/03/2026).
- [Alibaba Cloud RAM — Create RAM role for trusted identity provider](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-idp).
- [Alibaba Cloud RAM — AssumeRoleWithOIDC API](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc) (02/09/2026).
- [Alibaba Cloud RAM — Overview of RAM policies](https://www.alibabacloud.com/help/en/ram/policy-overview).
- [Alibaba Cloud OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/) (12/10/2026).

### Alibaba Cloud Java SDK and Credential Providers

- [Alibaba Cloud SDK Java V2.0 — Manage credentials (default chain, types, auto-refresh)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) (21/06/2026).
- [Alibaba Cloud SDK — Best practices for accessing Alibaba Cloud OpenAPI](https://www.alibabacloud.com/help/en/sdk/developer-reference/best-practices-for-using-access-credentials-to-access-alibaba-cloud-openapi) (29/09/2026).
- [Alibaba Cloud SDK — Java V2.0 common dependencies/Config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/).
- [Alibaba Cloud SDK — Java SDK V1.0 credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/credentials) (09/09/2026).
- [Alibaba Cloud SDK — Java SDK FAQ and credential errors](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq).
- [Alibaba Cloud SDK — Java asynchronous SDK credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials).
- [Alibaba Cloud Credentials Java — GitHub](https://github.com/aliyun/credentials-java).
- [Alibaba Cloud OpenAPI Portal](https://next.api.aliyun.com/).

### ECS Instance RAM Roles and Metadata Hardening

- [Alibaba Cloud ECS — Attach an instance RAM role to an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) (23/10/2026).
- [Alibaba Cloud ECS — Access ECS instance metadata/IMDSv2](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/).
- [Alibaba Cloud ECS — Security best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/best-security-practices).
- [Alibaba Cloud ECS — Account/credential leakage prevention](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage).
- [Alibaba Cloud CLI — Temporary STS Token profiles](https://www.alibabacloud.com/help/en/cli/temporary-security-credentials-sts-token) (explains why static `StsToken` profiles do not auto-renew).

### ACK RRSA and Pod-Level OIDC Identity

- [Alibaba Cloud ACK — RRSA pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services) (13/10/2026).
- [Alibaba Cloud ACK — Authorization overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/).
- [Alibaba Cloud ACK — RBAC and RAM authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/grant-rbac-permissions-to-ram-users-or-ram-roles).
- [Alibaba Cloud ACS — Configure pod-level permissions with RRSA](https://www.alibabacloud.com/help/en/cs/user-guide/use-rrsa-to-configure-ram-permissions-for-serviceaccount-to-implement) (02/11/2026).
- [Alibaba Cloud ACK Serverless — RRSA examples with STS VPC endpoint](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services).

### OSS Temporary Access and Java Runtime

- [Alibaba Cloud OSS — Access OSS by using STS temporary credentials](https://www.alibabacloud.com/help/en/oss/developer-reference/use-temporary-access-credentials-provided-by-sts-to-access-oss).
- [Spring Boot — Externalized configuration and secrets](https://docs.spring.io/spring-boot/reference/features/external-config.html).
- [Spring Boot — Actuator endpoints/health](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

### When Sources Show Unsafe or Version-Specific Examples

- Some SDK pages display `CredentialModel` and **print `AccessKeySecret`/`SecurityToken`** to demonstrate refresh. **Never copy that logging into real applications.**
- Some RAM/OSS tutorials use broad `oss:*` or `Resource:*` permissions for demos. Replace them with **least-privilege policies** for real roles/apps.
- Java SDK **V1.0**, **V2.0**, **asynchronous SDK**, and product-specific SDKs expose different provider APIs; never splice snippets across branches.
- The ECS IMDSv2 minimum `credentials-java 0.3.10` does not guarantee every newer release works across every image; inspect dependency trees and test instances.
- Server-side STS session duration, OIDC JWT TTL, IMDS metadata access token TTL, and presigned URL expiry are **four distinct time concepts**.

**Conclusion:** Java services on Alibaba Cloud should use **workload identities** instead of holding long-term AccessKeys: **ECS instance RAM roles via IMDSv2**, **ACK RRSA via OIDC**, or **`AssumeRole`/role chaining** for cross-account access. The **Alibaba Cloud Credentials Java provider** caches and supports refreshing STS for `ecs_ram_role`, `oidc_role_arn`, `ram_role_arn`, and `credentials_uri`, whereas credential type `sts` takes static values **that never auto-renew**. Secure architectures must verify **trust policies, role permissions, session scopes, STS expiration, provider precedence, SDK versions, TLS/metadata hardening, monitoring, and incident response**. Never declare success from a single HTTP 200 `DescribeRegions` call at startup: verify **exact principal, scoped permissions, token renewal, and failure paths**.
