# Credential Providers and Credential Resolution Chains in the Alibaba Cloud Java SDK

> **Chapter:** Java SDK and OpenAPI  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Integrating Alibaba Cloud OpenAPI into Java/Spring Boot applications deployed on ECS, ACK, SAE, Function Compute, or development environments. Learners build least-privilege infrastructure via RAM, connect within VPCs where available, and use RDS/OSS/MSE/EventBridge securely with scalability, monitoring, and cost control.

## 1. The Problem: One JAR, Multiple Authentication Environments

A `document-service` application needs to upload an object to Alibaba Cloud OSS. On a developer's laptop, the account only has permission for a test bucket; on production ECS, the app may only write to its service-specific prefix; on ACK, each Kubernetes ServiceAccount needs a distinct role. If code hardcodes an AccessKey:

```java
// ANTI-PATTERN: never put real keys into source code, images, or logs.
String accessKeyId = "AKID_FROM_SOURCE_CODE";
String accessKeySecret = "SECRET_FROM_SOURCE_CODE";
// new OssClient(accessKeyId, accessKeySecret, ...);
```

then code sharing, key rotation, permission revocation, and environment isolation all become difficult. When a key leaks into Git history, Docker images, CI logs, or error stack traces, anyone can exercise that identity's privileges until it is revoked.

A **credential provider** solves reading and supplying credentials to the SDK. A **provider chain** attempts to locate a valid credential source according to a specific library/version policy, so the application does not have to decide "am I running on a laptop, ECS, or ACK?" at every API call site.

```mermaid
flowchart LR
    App["Java / Spring Boot"] --> SDK["Alibaba Cloud OpenAPI client"]
    SDK --> C["Credential provider"]
    C --> Chain{"Default/provider chain\nversion-specific"}
    Chain --> Env["Environment source"]
    Chain --> Profile["Local profile/config"]
    Chain --> Role["ECS RAM role / metadata"]
    Chain --> OIDC["ACK RRSA / OIDC federation"]
    Chain --> STS["STS AssumeRole / temporary token"]
    SDK --> API["Alibaba Cloud APIs\nOSS, ECS, RDS, MSE, ..."]
    IAM["RAM policy + trust policy"] -. "Authorize" .-> API
```

**Important:** not every Alibaba Cloud Java library shares the **same chain order** or supports the same sources. The diagram lists candidate sources, **not an official execution order**.

## 2. Learning Objectives

After this lesson, learners can:

1. Distinguish **credential**, **identity**, **RAM policy**, **STS session**, **credential provider**, **provider chain**, and **OpenAPI client**.
2. Explain why exposing long-term AccessKeys is dangerous and why **role/workload-bound temporary credentials** should be preferred.
3. Distinguish explicit providers from the default credential chain in the Java SDK, including **precedence/first-success** behavior.
4. Describe common sources: environment variables, local profiles/configs, ECS instance RAM roles, ACK RRSA/OIDC, STS AssumeRole, and supported runtime identity mechanisms.
5. Design **one provider for multiple SDK clients** without hardcoding secrets.
6. Establish least-privilege rules for local dev, CI, ECS, ACK, SAE, and Function Compute.
7. Avoid the misconception that SDK V1, Alibaba Cloud SDK V2/Darabonba/Tea, and Credentials SDK always use the same providers.
8. Manage token expiration, refresh, caching, clock skew, concurrency, and network errors safely.
9. Diagnose missing credentials, wrong account/role, `InvalidSecurityToken`, `AccessDenied`, wrong endpoint/Region, and metadata timeouts.
10. Design IAM/trust/metadata security to prevent SSRF, credential leakage, confused deputy, and accidental privilege escalation.
11. Write unit/integration tests without embedding real keys in the repository.
12. Build dashboards, runbooks, DR, and cost/quota safeguards for authentication failures.
13. Complete labs for chain precedence, STS, ECS roles, ACK workload identity, and rotation/recovery.

**Version boundaries:** Class names, constructors, Maven artifacts, supported sources, chain evaluation order, environment variables, STS APIs, endpoints, and OIDC capabilities depend on the **Alibaba Cloud Java SDK generation**, `credentials-java` version, product, Region, and deployment environment. This lesson uses architecturally verifiable examples; before compiling or deploying to production, pin versions and cross-check the corresponding **Alibaba Cloud Credentials for Java** and **OpenAPI SDK Java V2** documentation. **Never guess or guarantee default chain order** without verifying the exact version's source/docs.

## 3. Core Vocabulary: Credentials Are Not Authorization

| Concept | Meaning | Example |
| --- | --- | --- |
| **Alibaba Cloud account** | Cloud tenancy/account owning resources and billing | Production account |
| **RAM user** | IAM identity for certain administrative/integration needs | Operator with restricted policy |
| **RAM role** | Identity assumed by trusted principals | `OrderServiceOssWriter` |
| **AccessKey pair** | AccessKey ID + AccessKey Secret, usually long-lived for RAM users | Never stored in Java source |
| **STS temporary credentials** | Time-limited credential, typically ID, secret, and security token | Role session with expiry |
| **OIDC identity token** | Identity token exchanged for an STS session when trust config permits | ACK RRSA service account token |
| **Credential provider** | Object that finds/supplies credentials to the SDK | Env provider, role provider |
| **Provider chain** | Set of providers with lookup/fallback rules | Default credentials strategy |
| **API endpoint** | Hostname receiving regional/service requests | Regional ECS/OSS endpoint |
| **RAM policy** | Allows/denies actions on resources under conditions | `oss:PutObject` in bucket/prefix |
| **Role trust policy** | Defines which principals may assume the role | OIDC identity or ECS service |
| **Authorization** | Checks whether the authenticated identity can act on a resource | SDK with valid credentials can still hit `AccessDenied` |

**Authentication** answers "which identity owns this request?". **Authorization** answers "is that identity allowed to perform this action on this resource?". A credential chain primarily solves **finding and obtaining credentials**; it does not grant RAM policies, create resources, or fix missing permissions.

### 3.1. Credentials Are Not the App's Only Secrets

An application may need:

- Database username/password or token to connect to RDS.
- Alibaba Cloud OpenAPI credentials to call OSS/ECS/MSE.
- JWTs or mTLS certificates for API clients.
- KMS key access to decrypt secrets.

These have **different purposes and trust boundaries**. Never pass a RAM role AccessKey as a JDBC password, never use an end-user JWT to sign OpenAPI requests, and never assume the OpenAPI SDK provider manages database driver credentials.

## 4. Long-Lived AccessKeys vs. STS Temporary Credentials

| Attribute | Long-Lived RAM User AccessKey | Temporary STS Token/Session |
| --- | --- | --- |
| Lifecycle | Persists until rotated/revoked or policy changes | Expires per `expiration` |
| Components | AccessKey ID + secret | Usually access key ID + secret + security token |
| Permission scope | Per RAM user/policies | Per assumed role/session policies and trust |
| Leakage risk | Can persist long-term if undetected | Limits abuse window, still very dangerous within TTL |
| Rotation | Requires manual rotation/revocation ops | Provider can renew if backed by a trusted source |
| Production workload suitability | Avoid if role/workload identity is available | Generally preferred when supported |
| Revocation | Per RAM key/user/policy | Depends on session/role/policy, TTL, and service mechanisms |

**An STS token is not harmless just because it is short-lived.** An attacker can inflict destructive damage in minutes. Least privilege, metadata/identity endpoint protection, auditing, and network controls remain mandatory.

### 4.1. Why Is the Security Token Part of the Signature?

Temporary credentials have more than AccessKey ID/Secret: the security token normally accompanies the request per SDK protocol. If a developer extracts three values from STS but passes only two into a static AccessKey client, requests can fail or accidentally fall back to another identity.

**Do not hand-roll OpenAPI signing algorithms** when an official SDK applies; pass the provider/credentials into the client so the library handles signing, nonces, timestamps, and tokens.

## 5. What Is a Credential Resolution Chain?

A **provider chain** is a policy for searching credentials across multiple sources. Consider a hypothetical chain:

```text
App constructs OpenAPI client
  |
  v
Explicit credential provider supplied?
  |
  +-- YES: use this provider (as configured)
  |
  +-- NO: use SDK's default credential mechanism, if supported
            |
            +--> Candidate source A: env
            +--> Candidate source B: config/profile
            +--> Candidate source C: workload identity/role metadata
            +--> Candidate source D: other supported source
            |
            +--> select according to version-specific chain rules
```

**This is a conceptual model, not Alibaba Cloud's fixed A → B → C → D order.** An implementation may omit a source, skip unconfigured sources, halt on misconfigured sources, or throw errors rather than falling back depending on version.

### 5.1. "Credential Found" Differs from "API Call Succeeded"

A provider may return credentials from environment variables, yet:

- The AccessKey ID has been disabled.
- The key belongs to a staging account lacking access to production resources.
- The temporary security token has expired.
- The HMAC signature is invalid due to a wrong secret or clock skew.
- The RAM role lacks `oss:PutObject` on the right bucket.
- The region/endpoint is wrong.

**Selecting a credential does not mean the SDK validates it before calling the API.** A default chain may accept the highest-priority source and not try another source when the API returns `AccessDenied`. Do not design operations assuming fallback will fix auth errors.

### 5.2. Precedence Is a Security Property

Suppose ECS has an attached least-privilege production RAM role, but the container accidentally inherits a developer's `ALIBABA_CLOUD_ACCESS_KEY_ID` and `ALIBABA_CLOUD_ACCESS_KEY_SECRET`. If the chain version prioritizes environment variables, the app uses the **user's credential** instead of the instance role. Result: calls succeed under the **wrong principal**, corrupting audits and breaking trust boundaries.

Always verify **which source was actually chosen** using safe SDK observability and principal/permission checks; never rely solely on seeing HTTP 200.

## 6. Common Credential Sources and Conditions of Use

| Source | Suitability | Risks / Notes |
| --- | --- | --- |
| Explicit credential object | Unit tests, specialized adapters | Easy to hardcode secrets if misused |
| Environment variables | Local labs, temporary CI, migrations | Leaks into processes/logs/containers, precedence issues |
| Local config/profile | Developer tooling | File permissions, account confusion, varying SDK support |
| ECS RAM role metadata | Workloads on ECS with attached role | Metadata endpoint, SSRF, attached role, timeouts |
| ACK RRSA/OIDC workload identity | Per-ServiceAccount pods when supported | OIDC trust, token projection, STS endpoint, version |
| STS AssumeRole provider | Multi-account/multi-role flows | Source credential, trust policy, session duration, refresh |
| Function Compute/SAE runtime role | Managed runtimes when supported | Token/identity delivery differs from standard ECS |
| External identity federation | CI/on-prem/hybrid when supported | Trust restrictions, token lifetime, issuer/audience |
| Custom credential provider | Legacy integration with clear contract | Requires proper interface, refresh, concurrency, telemetry |

Some sources are **initial sources** (e.g., env AccessKey); others are **exchange steps** generating STS credentials (assume role/OIDC) that depend on an input identity source. Do not treat them as completely independent branches.

## 7. A Crucial Distinction: SDK V1, SDK V2, and Credentials Libraries

Alibaba Cloud's Java ecosystem spans multiple generations and libraries; never infer class names from one generation to another.

### 7.1. Layers of Responsibility

- **Legacy Alibaba Cloud Java SDK V1:** has its own client/auth/provider conventions, differing from V2.
- **Alibaba Cloud OpenAPI SDK Java V2:** service clients generated via OpenAPI/Darabonba/Tea, normally taking a `Config` and compatible credentials integration.
- **Alibaba Cloud Credentials for Java:** dedicated library for locating and supplying credentials, integrable with OpenAPI V2.
- **Service-specific SDKs:** OSS or certain product SDKs may have client builders and credential provider interfaces **distinct** from OpenAPI V2.
- **Alibaba Cloud CLI:** the CLI's login/profile chain is **not automatically** the chain used by every Java SDK.

Do not take a constructor from one version of the OSS SDK and apply it verbatim to ECS/RDS OpenAPI V2.

### 7.2. Dependency Management

With Maven, an example of managing versions **via project-defined properties**:

```xml
<properties>
    <!-- Pin exact values after checking official docs/BOM -->
    <aliyun.credentials.version>REPLACE_WITH_TESTED_VERSION</aliyun.credentials.version>
    <aliyun.tea.openapi.version>REPLACE_WITH_TESTED_VERSION</aliyun.tea.openapi.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>credentials-java</artifactId>
        <version>${aliyun.credentials.version}</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>tea-openapi</artifactId>
        <version>${aliyun.tea.openapi.version}</version>
    </dependency>
    <!-- Add the service-specific OpenAPI client chosen for the product/version. -->
</dependencies>
```

These artifact/version snippets are **examples of common library groups**; verify Maven coordinates and compatibility for your exact client SDK. `REPLACE_WITH_TESTED_VERSION` is a placeholder, not a valid dependency version.

### 7.3. Prevent Transitive Dependencies from Upgrading Wrong Versions

A Spring Boot app includes SDKs for OSS, ECS, RAM, and STS. If each SDK pulls in different versions of credentials/Tea/HTTP libraries, you risk `NoSuchMethodError`, signature mismatches, or request serialization bugs. Pin compatible dependency versions and maintain integration tests for all clients.

## 8. Explicit Providers vs. Default Chain

Two design choices exist:

1. **Explicit:** the application specifies a provider (e.g., a particular role/STS provider) and passes it to the SDK.
2. **Default chain:** the application lets the credentials library select from supported sources based on version and environment config.

| Criterion | Explicit Provider | Default Chain |
| --- | --- | --- |
| Principal control | High if code/config is strict | Must verify precedence and environment |
| Portability across laptop/ECS/ACK | Needs different adapters/configs | Easier when the same SDK supports sources |
| Misconfiguration detection | Can fail fast | May fall back to an unintended identity |
| Security audit | Easy to bind roles and policies | Must safely log provider type/principal |
| Tests | Easy to inject test providers | Must isolate env/profile during tests |
| Production multi-account | Can assume a specific role | Default identity may target wrong account |
| Rotation | Depends on provider implementation | Depends on chain's refresh capabilities |

**Recommendation:** use the default chain only after verifying source precedence and environment contracts; use explicit role/workload identity providers whenever policy demands **never falling back** to developer keys or the wrong identity.

## 9. Do Not Guess the Default Credential Chain Order

Documentation often says "by default the SDK tries environment then role metadata." In practice, order can vary by:

- SDK generation and `credentials-java` version.
- Activation conditions for each provider via environment variables.
- How profile/CLI files are enabled.
- Presence of an OIDC token file or ECS role name.
- Explicit client config or credentials URI endpoints.
- Behavior toward **partially configured** sources.
- Whether the SDK performs caching/lazy resolution and refresh.

### 9.1. How to Verify Order **Without Exposing Secrets**

1. Pin the chosen dependency version.
2. Read the official docs or source/tests for that exact version during project QA.
3. Write isolated tests per source using dummy values, without connecting to real cloud APIs.
4. Test two sources coexisting to verify which takes precedence.
5. Test a source with AccessKey ID only and missing secret to see whether it falls back or fails.
6. Test expired STS tokens and metadata unavailable/timeout conditions.
7. Verify the principal via a suitably scoped read-only API in a lab account, **never printing keys/secrets/tokens**.
8. Record findings in a runbook/version matrix; re-run whenever upgrading the SDK.

### 9.2. Representative Acceptance Tests

| Env | Profile | ECS/ACK role | Expected per organizational policy |
| --- | --- | --- | --- |
| None | None | None | Fail fast, no anonymous fallback |
| Lab credential | None | None | Uses the exact lab principal |
| None | Local dev credential | None | Uses profile only when policy permits |
| None | None | ECS role | Uses the exact attached role |
| Stranded staging key | None | ECS prod role | **Must detect wrong source**, not silently switch identity |
| Partial AK_ID missing secret | Role present | Role present | Result must be known for the SDK version; never guess |
| Expired session | None | Role present | Do not switch identities outside policy |
| Wrong region | Correct identity | Role present | Distinguish endpoint failure from auth failure |

This table describes **control objectives**, not a claim of which source the chain selects in every row.

## 10. RAM Policy: Valid Credentials Can Still Lack Permissions

Suppose `document-service` only needs to write objects under the `documents/` prefix in a bucket. Reference RAM JSON policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:example-docs-prod/documents/*"
      ]
    }
  ]
}
```

**Illustrative policy only.** Exact bucket names, RAM policy syntax/resource ARNs, and additional actions needed for multipart uploads, tagging, KMS, or list/HEAD must be verified per product and real workflow. `example-docs-prod` is not a real permitted bucket; never grant wildcard access to all of OSS just to make a sample run.

### 10.1. Role Trust and Permissions Are Two Separate Conditions

- **Trust policy:** which principals can assume the role.
- **Permission policy:** once assumed, which Alibaba Cloud APIs the role may call.
- **Session policy/conditions:** can further restrict scope via STS mechanisms.
- **Resource policy:** where supported by a product, can add resource-level constraints.

Having `sts:AssumeRole` in the source account is **insufficient** if the target role's trust policy does not trust the source principal. Conversely, succeeding at `AssumeRole` does not prove the role has `oss:PutObject` on the right prefix.

## 11. STS and Temporary Credential Lifecycles

STS (Security Token Service) issues temporary credentials for a RAM role when an actor is authorized. General flow:

```mermaid
sequenceDiagram
    participant App as Java workload
    participant Source as Source identity/provider
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role trust/policy
    participant SDK as OpenAPI Client
    participant OSS as OSS API
    App->>Source: Obtain trusted source identity
    App->>STS: AssumeRole or OIDC exchange
    STS->>RAM: Check trust/permissions
    RAM-->>STS: Allowed/denied
    STS-->>App: Temporary AK + secret + security token + expiry
    App->>SDK: Supply temporary credential provider
    SDK->>OSS: Signed API request including token
    OSS-->>SDK: Success or authorization error
```

### 11.1. An STS Session Does Not Grant Unbounded Privilege

The role itself is the boundary. The caller/source role may need assume permission; trust and target permissions must align, and conditions/temporary session policies can narrow scope further. Never use STS to "escalate beyond RAM": it operates strictly within effective policies.

### 11.2. Expiration Is Not Optional Metadata

An STS credential needs to store:

- AccessKey ID.
- AccessKey Secret.
- Security token.
- UTC expiration or equivalent TTL.
- Non-sensitive **identity/source/role metadata** only when needed for observability.

If building a custom provider, omitting expiration risks continuing to use stale tokens until APIs fail en masse. **Prefer official auto-refreshing providers** over custom code calling STS on every request.

## 12. Model of Credential Resolution and OpenAPI Signing

```mermaid
flowchart TD
    Start["Build Java OpenAPI client"] --> Config{"Credentials configured?"}
    Config -->|Explicit provider| P["Selected provider"]
    Config -->|Default chain| Chain["Resolve provider via\nSDK-version chain"]
    P --> Cred{"Credential available/valid?"}
    Chain --> Cred
    Cred -->|No| Fail["Fail safe\nno anonymous/unreviewed fallback"]
    Cred -->|Yes| Sign["SDK signs request\nwith correct token/scope"]
    Sign --> Endp["Product endpoint / Region"]
    Endp --> Auth{"API auth + RAM policy"}
    Auth -->|Denied| Deny["Investigate identity,\naction, resource, conditions"]
    Auth -->|Allowed| Result["API response"]
```

Do not hand-code HMAC Signature v1/v3 from memory; different API generations or service endpoints follow different rules. Use the official SDK to prevent canonicalization errors, token injection bugs, retry signing mistakes, and clock skew issues.

## 13. Java OpenAPI SDK V2: Wiring the Credentials Client

Generations of Alibaba Cloud OpenAPI Java V2 use `com.aliyun.credentials.Client` and `com.aliyun.teaopenapi.models.Config`. An **illustrative** factory pattern:

```java
// Illustrative sample showing how to pass a credential provider into OpenAPI V2.
// Pin versions and verify imports/setters/constructors against the real SDK.
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

public final class AlibabaOpenApiConfigFactory {
    private AlibabaOpenApiConfigFactory() {}

    public static Config configFor(
            Client credentialsClient, String serviceEndpoint) {
        if (serviceEndpoint == null || serviceEndpoint.isBlank()) {
            throw new IllegalArgumentException("Endpoint is required");
        }
        Config config = new Config();
        config.setCredential(credentialsClient);
        config.setEndpoint(serviceEndpoint);
        return config;
    }
}
```

In compatible versions, callers create a Credentials Client matching their chosen strategy and pass it into the service client's `Config`:

```java
// Conceptual usage; check constructor/API of the selected credentials-java version.
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client(); // Default chain if supported.

com.aliyun.teaopenapi.models.Config config =
        AlibabaOpenApiConfigFactory.configFor(
            credentials,
            "ecs.<approved-region>.aliyuncs.com");

// A service-specific client is built from config:
// new com.aliyun.ecs20140526.Client(config);  // verify SDK version
```

**Neither snippet can be guaranteed to compile on every version**: setter names, constructors, credential client types, and endpoint support must be tested in a real Maven project. Yet the principle holds: application business code contains no AccessKeys, and service-specific SDKs receive a **provider** instead of hardcoded secrets.

### 13.1. Distinguishing the Provider Client from the OpenAPI Service Client

- `credentials.Client`: fetches, refreshes, and supplies credentials.
- `teaopenapi.models.Config`: describes how the service client connects and authenticates.
- Service SDK client: sends requests to OSS/ECS/RDS/MSE/STS APIs.
- Business service: implements business logic and invokes adapters without handling signing.

Do not instantiate a new credentials provider per HTTP request if it triggers repeated metadata/STS calls; maintain a lifecycle aligned with the SDK contract.

## 14. Spring Boot: Injecting a Credential Strategy Through an Adapter

Separate infrastructure from domain:

```text
document-service/
  application/
    DocumentUploadService
  infrastructure/alibaba/
    AlibabaCredentialConfiguration
    OssObjectStorageAdapter
    CloudClientFactory
  config/
    application.yaml
  tests/
    FakeCredentialProvider / SDK client mock
```

**Goal:** multiple service-specific clients share controlled credential strategies and endpoint configs, never exposing raw AccessKeys to controllers.

### 14.1. Sample Bean Configuration

```java
// SPRING BOOT ILLUSTRATION; verify classes/methods against exact versions.
import com.aliyun.teaopenapi.models.Config;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaClientConfiguration {
    @Bean
    public com.aliyun.credentials.Client cloudCredentialsClient()
            throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public Config ecsOpenApiConfig(
            com.aliyun.credentials.Client cloudCredentialsClient,
            @Value("${alibaba.ecs.endpoint}") String endpoint) {
        return AlibabaOpenApiConfigFactory.configFor(
                cloudCredentialsClient, endpoint);
    }
}
```

Notes:

- This is a **wiring template**; it does not guarantee a runnable app without pinned dependencies and valid endpoints.
- `new credentials.Client()` is a common initialization form across library versions; verify default chain semantics for your version.
- **Never put secrets in `application.yaml`**; keep only non-sensitive endpoint/Region/role identifiers per policy.
- If bean creation finds no credentials locally, fail safely; never auto-fallback to `AnonymousCredential` for production workloads.
- SDK/HTTP client thread safety and close lifecycles must follow docs; do not assume all clients can be shared or closed identically.

### 14.2. Spring Config for Region and Endpoints

```yaml
# application.yaml - contains no AccessKeys or STS tokens.
alibaba:
  region: <approved-region-id>
  ecs:
    endpoint: ecs.<approved-region-id>.aliyuncs.com
  oss:
    bucket: <approved-private-bucket-name>
    object-prefix: documents/
```

`<approved-region-id>` is a placeholder. Never configure endpoints via arbitrary string concatenation in production; products use differing endpoint conventions (regional OSS, internal endpoints, dualstack, global services). Consult official endpoint resolution docs and allowlist permitted endpoints to reduce SSRF/credential exfiltration risks.

## 15. Environment Variables: Convenient Source, Easy to Shadow

Many Alibaba Cloud credential integrations recognize environment variables such as:

```text
ALIBABA_CLOUD_ACCESS_KEY_ID
ALIBABA_CLOUD_ACCESS_KEY_SECRET
ALIBABA_CLOUD_SECURITY_TOKEN
```

**These are common names**, not a guarantee that all SDK generations honor all three identically. Read the docs for your pinned `credentials-java` version and test before deploying. Some role/OIDC providers also use their own variables; do not guess which variables trigger a provider.

### 15.1. Appropriate Uses

- Local sandboxes using **temporary scoped credentials**, injected via shell and cleared after the session.
- CI pipelines receiving temporary credentials from a secret manager when workload federation is unavailable.
- Controlled debugging in test environments with explicit awareness of precedence.

### 15.2. Inappropriate Uses

- Long-lived AccessKeys in Dockerfile `ENV` or `ARG`.
- Plaintext Kubernetes ConfigMaps holding production AccessKeys.
- Application logs printing the entire environment for debugging.
- Copying `.env` files into a public OSS bucket.
- Putting AccessKeys in Jenkins/GitHub Actions YAML inside the repo.
- Sharing a single RAM user key across all developers and production.
- Using static env keys in ECS/ACK when instance/workload roles are already configured to replace them.

### 15.3. Partial Environment Configuration

If `ALIBABA_CLOUD_ACCESS_KEY_ID` is present without the secret, **behavior may be to fail or skip/fall back depending on the SDK**. Either way, it is a misconfiguration that must be caught; do not treat lower-priority sources as an "automatic fix" unless policy permits and tests verify it.

## 16. Local Development: Profiles, SSO/Federation, and Explicit Identity

Working on a laptop offers several options:

1. **Temporary credentials** for a developer sandbox account, with TTL and least privilege.
2. **Profile/config files** from tooling supported by your Credentials Java provider/version.
3. **SSO/OIDC/federation** if your organization integrates a mechanism issuing STS sessions supported by the SDK.
4. **Explicit credential injection** for tests (fake/mock, no real privileges).
5. Remote dev workloads (containers/VMs) with attached roles instead of local static keys.

**Do not assume Alibaba Cloud CLI profiles are automatically read by the Java SDK.** Verify the profile mechanism of your SDK/extension; CLI logins may use different caches/files. Saying "I'm logged into the CLI" does not prove the Java SDK selects that identity.

### 16.1. Safety with Local Credential Files

- Keep them in the user's home directory with restricted file permissions.
- Never commit config files to Git.
- Separate dev/staging/prod accounts; prefer denying prod writes from developer laptops.
- Never print raw credentials to Gradle/Maven console output.
- Audit IDE plugins, shell history, and debug dumps.
- Ensure clear logout/revocation/session expiration flows.
- When someone leaves the team, revoke role/user access rather than merely deleting files on a laptop.

### 16.2. Multiple Profiles Do Not Guarantee the Right Account

A profile named `prod` in a local file might point to a staging account after a config edit. Before running operations with side effects, verify the target account, role, Region, and resource IDs. **Never treat a profile name as security proof.**

## 17. AssumeRole: Separating Source Identity and Execution Role

A service may need to read an OSS bucket in another account. It should not store a RAM user AccessKey from the target account. Instead:

1. The workload obtains base credentials from an ECS/ACK/service role in account A.
2. A role in account B trusts the principal from account A via its trust policy.
3. The principal in account A has permission to call `sts:AssumeRole` on the target role when required.
4. STS returns a temporary session for the target role.
5. The SDK calls target OSS using **assumed-role credentials** rather than the base identity.
6. The session auto-refreshes before expiry per the provider implementation.
7. Audits record both the assumed role/session and the target resources.

```mermaid
flowchart TD
    App["Spring Boot in account A"] --> Source["Source provider\nworkload identity A"]
    Source --> STS["STS AssumeRole"]
    Trust["Role trust policy\naccount B"] -. "Authorizes principal" .-> STS
    STS --> Temp["Temporary role B session\nwith expiration"]
    Temp --> OSS["OSS bucket\naccount B"]
    Perm["Role B permissions"] -. "Allow only scoped actions" .-> OSS
```

### 17.1. Having Only a Role ARN Does Not Auto-Assume

A role ARN environment variable or config string is not enough on its own. You need the right provider/SDK, trust policy, source credential, STS endpoint, session name/duration, resource policy, and network connectivity.

### 17.2. Cross-Account Least Privilege

Do not grant role B `AdministratorAccess` just to copy objects. Restrict `oss:GetObject` to the exact bucket/prefix, and review KMS decryption permissions and OSS bucket policies. When automation only reads, never grant write/delete.

## 18. ECS Instance RAM Roles and the Metadata Service

On ECS, a RAM role can be attached to an instance per Alibaba Cloud capabilities. Workloads on that instance can use metadata/instance identity to fetch **temporary role credentials** instead of storing AccessKeys on disk or in environment variables.

```mermaid
sequenceDiagram
    participant App as Java process on ECS
    participant Provider as ECS role credential provider
    participant Metadata as ECS instance metadata service
    participant STS as RAM/STS infrastructure
    participant OSS as OSS API
    App->>Provider: Obtain credential for SDK
    Provider->>Metadata: Request role/session credential
    Metadata-->>Provider: Temporary credential + expiry
    Provider->>App: Refreshable credential view
    App->>OSS: Signed PutObject
    OSS-->>App: Result per RAM policy
```

**This diagram is conceptual**; it does not assert that metadata endpoints, IMDS modes, HTTP methods, or role credential JSON are identical across all ECS instances/versions.

### 18.1. Conditions for Success

- The ECS instance has the right RAM role attached.
- The role trusts the ECS service properly and has scoped permissions.
- The metadata service is enabled and reachable by the workload as designed.
- The Credentials SDK version supports this mechanism and handles refresh.
- No other env/static credentials unintentionally take higher precedence.
- ECS clock sync and network/region connectivity work.
- Target service endpoints and RAM resource policies are correct.

### 18.2. SSRF and Metadata Credential Theft

If a service accepts user URLs and fetches them arbitrarily, an attacker can exploit SSRF to reach the metadata endpoint and steal temporary credentials. Defenses:

- Never allow users to pass arbitrary URLs to server-side HTTP fetchers.
- Allowlist domains/ports/protocols, guard against DNS rebinding, and block redirects to metadata.
- Restrict app/container egress; check mechanisms to block metadata access for untrusted processes.
- Enable metadata service security modes/tokens where ECS supports and recommends them.
- Attach only least-privilege roles to instances/tenants.
- Never log metadata responses or STS credentials.
- Use per-workload identity if multiple apps with differing privileges share a node.

**An instance role creates a shared blast radius** when multiple containers on the same ECS host can reach host metadata; design process/network isolation accordingly.

## 19. ACK: RRSA/OIDC Workload Identity Instead of Node Roles

In Kubernetes, one cluster may run `order-service`, `analytics-service`, and `admin-service` on the same node. If all pods share the ECS **node instance role** to call Alibaba APIs, the analytics app inherits node-level privileges outside its business boundary.

With **RRSA (RAM Roles for Service Accounts)** or ACK's equivalent supported workload identity mechanism:

1. A Kubernetes ServiceAccount represents the workload.
2. The cluster configures an OIDC issuer/federation per Alibaba Cloud documentation.
3. A RAM role trust policy allows a **specific ServiceAccount/namespace** to assume the role via OIDC.
4. The Pod receives a projected OIDC token via the supported integration.
5. The Credentials SDK/exchange provider trades the token with STS for a temporary role session.
6. The service client uses that session to call OSS/ECS/OpenAPI.

```mermaid
flowchart LR
    SA["Kubernetes ServiceAccount\norder-service, namespace commerce"] --> Token["Projected OIDC identity token"]
    Token --> Provider["Java OIDC credential provider"]
    Provider --> STS["STS AssumeRoleWithOIDC\nwhen supported"]
    Trust["RAM OIDC provider + role trust\nissuer/audience/subject"] -. "Verify" .-> STS
    STS --> Session["Temporary RAM role session"]
    Session --> OSS["OSS prefix for order-service"]
```

### 19.1. Creating a ServiceAccount Alone Does Not Bind a RAM Role

You need matching ACK product/cluster support, OIDC integration, annotations/config maps/identity injection, a RAM OIDC provider, role trust, an SDK provider, and an STS endpoint. Exact ServiceAccount annotation names and environment variables **change across versions/mechanisms**; copy them only from official ACK RRSA documentation for your version.

### 19.2. Trust Policy Is a Critical Security Boundary

Trust policies should properly validate:

- The cluster's real OIDC issuer.
- The expected audience for STS exchange.
- The exact subject/namespace/ServiceAccount.
- The target RAM role and allowed principals.
- TTL/token rotation and clock skew.
- Avoiding cluster-wide wildcards whenever workload scoping is possible.

If every ServiceAccount can assume an admin role, RRSA provides zero isolation. Never rely solely on a Pod's role ARN annotation as proof of security while leaving the trust policy overly broad.

### 19.3. Common RRSA Failure Modes

- OIDC issuer disabled or misconfigured.
- Projected token file missing or unreadable.
- Audience does not match trust policy.
- Pod runs under the wrong ServiceAccount.
- Role trust restricts to a different namespace.
- SDK lacks support for the token exchange source.
- STS endpoint unreachable or wrong Region.
- Node clock skewed; token not yet valid or already expired.
- An env AccessKey from CI leaked into the pod and took precedence in the chain.

Never "fix" these by attaching an admin RAM role to the ACK node and sharing it across all pods.

## 20. SAE and Managed Application Roles

Alibaba Cloud Serverless Application Engine (SAE) is a managed deployment/scaling environment, **not equivalent** to a self-managed ECS VM. Workloads may receive credentials via product- and SDK-supported role/identity/credential injection.

Before choosing a provider on SAE:

1. Check app/service RAM role features and identity binding for your exact SAE edition/Region.
2. Verify which env/metadata/credential endpoints the runtime actually exposes.
3. Confirm your chosen `credentials-java` version has a compatible provider or requires an explicit one.
4. Ensure the role holds only permissions needed by that service.
5. Test startup after scale-from-zero/redeploy and refresh near token expiry.
6. Verify private networking to STS/target OpenAPI endpoints when required.
7. Do not hardcode the ECS metadata endpoint assuming SAE exposes it identically to ECS.
8. Test after credential rotation/permission changes, not just initial startup.

**Auto-scaling in SAE does not imply the SDK automatically picks up the right RAM role.** Verify against the actual runtime and product docs.

## 21. Function Compute and Service Execution Roles

Function Compute uses runtime/service role concepts depending on generation/edition. When a function calls OSS, RDS OpenAPI, or EventBridge, runtime-supplied roles/temporary credentials are preferred where supported.

### 21.1. Distinctions to Make

- **Service execution role:** privileges for the function runtime to call Alibaba APIs.
- **Event trigger/invocation role:** privileges for EventBridge, API Gateway, or other sources to invoke the function.
- **Function identity:** function/service name and tenant boundaries.
- **API caller identity:** end users sending HTTP requests to the function, who must not automatically receive the execution role's privileges.
- **Cloud resource policy:** OSS bucket/RDS resource permissions must also match.

Do not attach `oss:DeleteObject` to a function whose sole job is writing invoices just because of a permission-denied error. Grant the exact action and prefix, log audits, and guard against untrusted callers manipulating paths.

### 21.2. Provider Lifecycle in Serverless

- Do not assume container/function instances live long.
- Tokens may be refreshed per runtime mechanism and SDK provider.
- Singleton clients can help reuse connections but must support refresh and lifetime management.
- Function retries can execute API side effects multiple times; ensure idempotency.
- Cold starts and STS latency can affect p95, so measure and avoid calling STS per invocation.

## 22. CI/CD Pipelines and External Federation

CI running outside Alibaba Cloud (e.g., a Git provider or self-hosted runner) may lack an ECS role. Approaches:

1. Workload identity federation/OIDC to exchange short-lived identity tokens for an STS role session where supported by your org and Alibaba Cloud integration.
2. Temporary credentials from a secure secret manager with strict TTL and scope.
3. Managed CI runners on ECS/ACK with dedicated roles/SAs.
4. Manual approval for risky production operations.

**Never store long-lived RAM user AccessKeys as "permanent" repository secrets when federation is viable.** If unavoidable, scope tightly, rotate, audit, and prepare a leak/revocation plan.

### 22.1. Protecting Pipelines from Untrusted PRs

A PR from a fork or untrusted source must never read production credentials or assume a prod role just because CI runs build tests. Separate secret-free code verification jobs from deployment jobs requiring approvals and trusted branches/environments. Restrict OIDC trust by subject/repository/environment where supported.

### 22.2. Keep Tokens Out of Build Artifacts

Temporary credentials can accidentally persist in:

- Maven/Gradle debug logs.
- Docker layers or build args.
- Test reports/snapshots.
- Shell environment dumps.
- Artifact archives.
- Exception/error telemetry.

All of these can outlive token TTLs and expose additional details. Redaction and artifact scanning remain essential.

## 23. Multi-Account and Multi-Region: Is One Provider Enough?

A workload may call:

- OSS in account A in Region A.
- ECS in account B in Region B.
- CloudMonitor in a shared observability account.
- STS endpoints to assume roles into other accounts.

**Do not use a single default provider holding organization-wide permissions.** Instead, configure a base workload identity provider and explicit assumed-role providers for each target account/action. Each provider maintains its own cache/expiration and role session.

```mermaid
flowchart TB
    App["Spring Boot in account A"] --> Base["Base workload identity"]
    Base --> ClientA["OSS client A\nleast privilege"]
    Base --> STSB["Assume role B"]
    Base --> STSC["Assume role C"]
    STSB --> ClientB["ECS read-only client B"]
    STSC --> ClientC["CloudMonitor client C"]
```

### 23.1. Region Is Not Automatically Embedded in Credentials

A RAM identity/STS session determines principal and permissions, whereas the OpenAPI client requires the right endpoint/Region. Valid credentials for account A do not prove a resource exists in Region B; some services are global, others Region-scoped.

### 23.2. Cross-Account Failure Handling

- `AccessDenied` on `AssumeRole` may stem from source policy or target trust.
- `AssumeRole` succeeding followed by API deny may stem from role permissions or resource conditions.
- Wrong target endpoints can produce `InvalidRegionId` or network timeouts, not credential errors.
- A target bucket/RDS KMS key may require additional permissions.
- A session role name does not substitute for account ID and ARN evidence.

## 24. Refresh/Caching: Avoid Calling STS on Every Request

Temporary credentials must be renewed before expiry. Good providers implement **caching and proactive/lazy refresh** per library contract.

### 24.1. Why Avoid Calling STS per API Call?

If an app serves 2,000 requests/s and calls STS before every OSS request, you generate 2,000 unnecessary STS calls/s, inflating latency, quota pressure, operational costs, and blast radius during STS outages.

```text
BAD:
HTTP request -> STS assume -> OSS request
HTTP request -> STS assume -> OSS request
HTTP request -> STS assume -> OSS request

BETTER (provider lifecycle):
App/provider -> obtain temporary STS session
HTTP requests -> reuse valid credential -> OSS requests
Near expiration -> refresh once/according to SDK
```

### 24.2. Refresh Window

A provider with expiration `T_expire` may refresh at `T_expire - margin` to absorb network latency and clock skew. The proper margin depends on STS TTL, network latency, clock skew, endpoints, and SDK refresh logic; do not apply one hardcoded threshold everywhere.

**Do not override the SDK's caching policy with a per-second timer** if the library already handles rotation; flawed custom refresh logic can trigger concurrent STS storms across threads.

### 24.3. Refresh Concurrency

```mermaid
sequenceDiagram
    participant T1 as Thread A
    participant T2 as Thread B
    participant P as Credential provider
    participant STS as STS
    T1->>P: Get valid credential
    T2->>P: Get valid credential
    Note over P: Cache expired / refresh needed
    P->>STS: One refresh operation (desired behavior)
    STS-->>P: New session + expiry
    P-->>T1: Credential snapshot
    P-->>T2: Credential snapshot
```

This diagram illustrates **desired concurrency behavior**; verify whether a library provider offers single-flight caching or thread safety in your exact version. If writing a custom provider, ensure atomic credential snapshots, no token/secret mixing, and bounded concurrent refreshes.

### 24.4. Refresh Failure Policy

- Token still valid and refresh transiently fails: continue using until expiration if SDK permits; log a warning.
- Token expired: **fail closed**; never sign with expired credentials or fall back to developer static keys.
- Prolonged STS outage: apply admission control/circuit breakers and alert on-call.
- Role trust changed causing refresh denial: investigate IAM/config drift.
- Resource creation/deletion operations must avoid blind retries when outcomes are uncertain.

## 25. Distinguishing Credential Source Errors from API Errors

| Layer | Issue | Example Symptom |
| --- | --- | --- |
| Provider selection | No source configured | No credential source configured |
| Source parsing | Malformed env/profile | Missing secret/security token |
| Metadata access | ECS/ACK endpoint unreachable | Connection refused/timeout |
| STS exchange | Wrong trust/audience/role | AssumeRole denied |
| Refresh | Expired token or clock skew | `InvalidSecurityToken`/`ExpiredToken` |
| OpenAPI signing | Wrong secret/token/SDK version | `SignatureDoesNotMatch` |
| RAM authorization | Missing action/resource permission | `Forbidden`/`AccessDenied` |
| Endpoint/Region | Wrong URL/service absent in Region | `InvalidRegion`/network error |
| Network/TLS | Proxy, DNS, certificate | Handshake failure/timeout |
| Business API semantics | Wrong resource ID/quota | `ResourceNotFound`/`Throttling` |

**Diagnose layer by layer from closest to the app toward the API**, never assuming every 403 is a bad key, every timeout is a broken provider, or every 404 means the resource truly does not exist.

## 26. Security When Using the Default Chain

### 26.1. Preventing Credential Shadowing

Suppose a workload has a low-privilege attached role, yet a static AccessKey exists in env and takes priority in the chain. Even if API calls succeed, that is **credential shadowing**: the app runs as an identity violating your security design.

Prevention:

1. Never inject static AccessKeys in production unless an approved exception exists.
2. Pin allowed production providers/sources.
3. At boot, emit metrics/logs with **verified credential source type and role/account identity**, never actual tokens/secrets.
4. Fail startup if the credential principal falls outside the allowlist.
5. Test chain order when env/profile coexist with a runtime role.
6. Separate CI execution identities from app runtime identities; never share environments.
7. Scan deployment manifests/secrets to detect static key injection.

### 26.2. Never Fall Back from Low Privilege to High Privilege

If STS assume-role for `OrderWriter` fails, trying a RAM user admin AccessKey next causes the task to "self-heal" via privilege escalation. A provider chain is a **convenience**, never authorization to self-escalate on denial.

### 26.3. Never Log Credential Objects

Some objects hold secrets in memory. Never do:

```java
// DO NOT do this in production:
log.debug("Credential = {}", credentialObject);
System.out.println(System.getenv()); // may print secrets
```

Log only safe metadata such as source type, validated role name, expiration **if non-sensitive**, endpoint, request ID, and error classification. Credential IDs may also need masking as credential metadata; strictly never log AccessKey Secrets or STS tokens.

## 27. Metadata Endpoints and SSRF Prevention

Metadata services on ECS/containers supply temporary credentials to workloads. If an app offers an "arbitrary URL fetch" or unguarded proxy feature, an attacker can force the server to call the metadata endpoint.

### 27.1. Threat Model

```mermaid
flowchart TD
    Attacker["Untrusted user"] --> Fetch["App URL fetch endpoint"]
    Fetch -->|If unrestricted| Meta["Instance metadata endpoint"]
    Meta --> Cred["Temporary role credentials"]
    Cred --> Abuse["Cloud API actions\nwithin attached role permissions"]
    Controls["URL allowlist, egress, metadata controls,\nleast privilege and monitoring"] -. "Block attack path" .-> Fetch
```

### 27.2. Mitigations

- Validate full URLs: scheme, hostname, port, DNS resolution, and redirects.
- Block private/link-local/metadata addresses whenever the feature does not need them.
- Do not rely solely on regex blocking literal `169.254`; DNS rebinding and IPv6 aliases can bypass it.
- Configure VPC/host/container egress restrictions carefully without breaking the SDK's legitimate metadata provider.
- Enable security-enhanced instance metadata service modes supported by Alibaba Cloud ECS.
- With multiple workloads per node, prefer per-workload identity where available.
- Keep role permissions minimal to limit blast radius if a token is stolen.
- Monitor abnormal Cloud API audit/actions, not only HTTP access logs.

## 28. Identity Verification: Knowing Which Principal the SDK Uses

Verify provider effectiveness by checking:

- Actual Alibaba Cloud **account ID** and RAM role/user principal used by the SDK.
- Permitted/denied API actions via scoped read-only tests.
- Target resource IDs and Region.
- Token expiry/caching behavior via SDK-supported metrics.
- Network paths, endpoints, and environment boundaries.

### 28.1. Identity Verification APIs

Alibaba Cloud STS offers APIs to retrieve caller identity in supported SDKs/Regions; exact request/response API names like `GetCallerIdentity` must be verified per version. If no compatible API exists or permission is absent, use a scoped test action and audit trail rather than printing AccessKeys.

### 28.2. Safe Identity Fingerprint

```json
{
  "environment": "production",
  "service": "document-service",
  "credentialSource": "ecs-instance-role",
  "accountAlias": "prod",
  "expectedRole": "OrderServiceOssWriter",
  "region": "cn-example-1",
  "verification": "PASS",
  "secretMaterialLogged": false
}
```

This is an **internal sample log**, not SDK output. `cn-example-1` is a dummy placeholder; never use it as a real API Region.

## 29. Sharing One Credential Source Across Multiple OpenAPI Clients

An application uses OSS, read-only ECS, and STS. You can manage them with beans/provider factories, though **permission scopes may need separation**:

```text
Spring Boot application
    |
Base workload identity provider
    |
    +-- OSS writer adapter (role scoped to bucket/prefix)
    |
    +-- ECS describe adapter (read-only role, possibly cross-account)
    |
    +-- STS role exchange adapter (only if needed)
```

**Using a single credential holding the union of all privileges is not always sound.** If ECS Describe targets another account, an explicit AssumeRole provider isolates roles. If clients in the same service/account legitimately share the exact same trust/permission scope, reusing the source provider reduces STS calls.

### 29.1. Clients and Lifecycle

- Instantiate at application startup and reuse per thread-safety docs.
- Never construct `credentials.Client` on every HTTP request.
- Close HTTP connections/client resources on shutdown when supported by the SDK.
- When tokens refresh, service clients must obtain new credentials from the provider per contract rather than holding a one-time startup copy.
- Never close a shared provider inside one adapter while other adapters still use it.
## 30. Designing Provider Abstractions at the Right Boundary

Never let business services read environment variables, fetch tokens, or sign requests directly. Define business interfaces so **cloud infrastructure remains an implementation detail**:

```java
public interface ObjectStorage {
    ObjectReceipt putDocument(String tenantId, String key, byte[] content);
}

public record ObjectReceipt(String bucket, String key) {}
```

An OSS adapter uses the injected SDK and credential provider. Unit tests use a fake `ObjectStorage`, avoiding dummy AccessKeys that might accidentally fire live cloud HTTP requests.

### 30.1. Selecting Providers by Application Policy

An application can define **internal** modes:

```yaml
# APPLICATION-DEFINED, not an Alibaba SDK property.
cloud:
  identity:
    mode: workload-role-required
    expected-account: production
    allow-static-access-key: false
  target:
    region: <approved-region>
    oss-bucket: <approved-bucket>
```

- `local-test`: creates no live credentials, uses fake adapter.
- `local-lab`: accepts temporary scoped identity/profile.
- `workload-role-required`: verifies appropriate ECS/ACK/SAE/FC identity, rejects static keys outside exceptions.
- `cross-account`: explicit AssumeRole provider for the target resource.
- `dr`: uses identity/roles provisioned in the DR Region, never borrowing production AccessKeys.

**This is a policy wrapper**, not a reimplementation of the SDK credential chain. Whenever `credentials-java` provides an explicit provider meeting requirements, use it instead of writing custom STS logic.

### 30.2. Preventing "Success by Wrong Privilege"

A bug more dangerous than 403 is a request succeeding because it used a CI RAM admin user credential instead of the runtime RAM role. Verify the expected principal/account/role at startup or pre-deployment with audits, rather than only checking if the action succeeded.

## 31. Environment-by-Environment Source Selection Matrix

| Environment | Preferred Identity Source When Supported | Mandatory Checks |
| --- | --- | --- |
| Unit test | Fake adapter/credential source | Zero live cloud calls |
| Developer laptop | Temporary scoped profile/federation | Sandbox account, no prod writes |
| CI untrusted code build | No cloud credentials | Prevent forked PRs from assuming roles |
| CI deploy | OIDC/STS or dedicated role | Protected environment, approval |
| ECS production | Attached RAM instance role | Metadata security, no env shadowing |
| ACK production | RRSA/OIDC per ServiceAccount | Trust issuer, subject, audience |
| SAE production | Product-supported managed app identity/role | Verified SDK runtime integration |
| Function Compute | Runtime execution role per docs | Separate from trigger/invoke role |
| Cross-account service | Workload role → explicit AssumeRole | Trust + target permissions |
| Hybrid/on-prem | Approved federation or STS broker | TTL, audit, network, fail-safe |
| DR Region | DR-specific role/trust/endpoint | Reconciliation and RTO/RPO |

Never assume every source is supported by the **default chain** in your chosen version. "Having workload identity" also does not mean "the Java SDK picks it up automatically" without the right provider integration.

## 32. Simulating Precedence Without Real Secrets

To study provider chain mechanics, build a model returning **dummy identity markers** rather than AccessKeys.

```java
import java.util.List;
import java.util.Optional;

// TEACHING MODEL: DO NOT use this class to replace
// com.aliyun.credentials.Client in real applications.
interface CandidateSource {
    String name();
    Optional<String> identityMarker();
}

final class DemonstrationChain {
    private final List<CandidateSource> sources;

    DemonstrationChain(List<CandidateSource> sources) {
        this.sources = List.copyOf(sources);
    }

    Optional<String> resolveMarker() {
        for (var source : sources) {
            var marker = source.identityMarker();
            if (marker.isPresent()) return marker;
        }
        return Optional.empty();
    }
}
```

### 32.1. JUnit Test for the Model

```java
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DemonstrationChainTest {
    @Test
    void firstConfiguredWins_onlyInThisTeachingModel() {
        CandidateSource env = new CandidateSource() {
            public String name() { return "env"; }
            public Optional<String> identityMarker() {
                return Optional.of("sandbox");
            }
        };
        CandidateSource role = new CandidateSource() {
            public String name() { return "role"; }
            public Optional<String> identityMarker() {
                return Optional.of("production-role");
            }
        };
        var chain = new DemonstrationChain(List.of(env, role));
        assertEquals("sandbox", chain.resolveMarker().orElseThrow());
    }
}
```

This result only proves the order **within the simulated list**; it does not prove Alibaba Cloud Credentials Java defaults to trying env before role. To establish real precedence, test the **exact SDK version and runtime conditions**.

### 32.2. Why Not Build a Custom Production Provider?

A real provider must handle token expiry, refresh margins, STS signing, thread safety, error classification, metadata access, role trust, source precedence, and secret lifecycles. A bug in one branch can affect hundreds of services. Write a custom provider only when the official SDK cannot satisfy requirements, with thorough review/testing and without inventing unsupported vendor protocols.

## 33. Testing the Real Java SDK Chain

Release verification process:

1. Pin `credentials-java`, service SDK, and JDK versions.
2. Read the docs/source/tests of that exact release during technical review.
3. Run tests in a process/container **that does not inherit** developer machine credentials.
4. Test a valid env source with a temporary sandbox identity.
5. Test a profile source **if supported by the provider version**.
6. Test a role source on an ECS/ACK sandbox where possible.
7. Test **env + role** coexisting to confirm precedence.
8. Test AccessKey ID only without a secret.
9. Test expired tokens and missing security tokens.
10. Test metadata/STS timeouts and recovery behavior.
11. Test token refresh across runs exceeding TTL or via clock test hooks.
12. Test 10+ concurrent requests right at refresh time.
13. Test IAM explicit deny and resource mismatch.
14. Test wrong Region/endpoint to distinguish them from authentication failures.
15. Verify principal and audit trails without printing keys/tokens.
16. Record a per-version compatibility matrix to prevent regressions on SDK upgrades.

### 33.1. Startup Does Not Necessarily Validate Credentials

Some SDKs **lazily resolve** credentials on the first request. Thus `new Client()` succeeding does not mean a token was issued, trust is valid, or RAM policy allows calls. Acceptance tests must invoke a sandbox-scoped identity/read-only API.

### 33.2. Sample Results Template

| Case | SDK version | Expected principal | Observed principal | Result |
| --- | --- | --- | --- | --- |
| Env only | Pinned | Sandbox RAM role/user | Empirical | PASS/FAIL |
| Profile only | Pinned | Local lab identity | Empirical | PASS/FAIL |
| Env + role | Pinned | Per policy | Empirical | PASS/FAIL |
| Partial env | Pinned | Defined fail/fallback | Empirical | PASS/FAIL |
| Expired STS | Pinned | Refresh/fail closed | Empirical | PASS/FAIL |
| STS unreachable | Pinned | No admin fallback | Empirical | PASS/FAIL |

Never pre-fill "PASS" before running actual tests. Never assume V1 precedence rules apply automatically to V2.

## 34. Principal Verification and Environment Contracts

Bind each application release to an **expected credential identity**:

```text
Workload: document-service
Environment: production
Expected account: production account
Expected principal: approved OSS writer role
Allowed actions: PutObject on approved bucket/prefix
Forbidden actions: DeleteBucket, PutBucketAcl, broad ECS admin
Default credential source: validated workload identity
```

### 34.1. Verification Method

- Call a caller-identity API such as STS identity APIs **if supported by SDK/product and permitted for the role**, or use a scoped read-only test API/audit.
- Cross-check the actual principal's account/role ID/ARN.
- Cross-check target resource/Region.
- Test an unauthorized action in a sandbox; it must be denied.
- Log allowed role aliases/source types; never log temporary tokens.

**Do not check only the role name.** A role named `ReadOnly` could still have an admin policy attached. **Do not check only the account ID** when an account holds multiple roles with differing permissions.

### 34.2. Avoid Destructive Probes

Never use `DeleteBucket`, `DeleteInstance`, or security group changes in production to test identity. If write privileges must be verified, use a scoped test object/key with approved change cleanup and idempotency.

## 35. Refresh and Token Lifecycle in Long-Running Java Apps

STS tokens have finite lifetimes, whereas Spring Boot APIs can run for months.

```mermaid
sequenceDiagram
    participant App as Spring Boot threads
    participant P as Credential provider
    participant STS as STS endpoint
    participant OSS as OSS API
    App->>P: Get credential
    P->>STS: Obtain/refresh session when needed
    STS-->>P: Temporary credential + expiration
    P-->>App: Credential snapshot
    App->>OSS: Signed request
    Note over App,P: Cache while valid
    App->>P: Get credential near expiry
    P->>STS: Refresh with bounded concurrency
    STS-->>P: New session
    P-->>App: Updated credential
```

This diagram shows **desired behavior**. Each SDK implements caching/refresh differently; test concurrently and verify the SDK client pulls fresh credentials when signing rather than holding a static snapshot.

### 35.1. Concurrent Refresh

If 100 Java threads notice a session nearing expiry simultaneously, an unsynchronized provider could fire 100 STS requests. Official providers may already handle caching; do not bolt on external timers/locks that break thread safety. If writing a wrapper, perform a single refresh operation and publish snapshots atomically, never mixing AccessKey ID from session A with secret/token from session B.

### 35.2. Refresh Failure Policy

| State | Handling |
| --- | --- |
| Token valid, STS transiently failing | May continue per SDK contract; alert early |
| Token expired | Fail closed; never call APIs with stale tokens |
| STS returns throttling | Backoff/jitter and limit concurrency |
| Trust policy revoked | Honor deny; never fall back to admin |
| Metadata endpoint lost | Debug network/IMDS; bounded retries |
| Many pods restart simultaneously | Startup jitter; prevent refresh storms |
| App receives `InvalidSecurityToken` | Check expiry/secret/token consistency |

**Never extend STS lifetimes** by altering client clocks. Expiration is enforced server-side.

### 35.3. Never Fetch STS on Every Request

At 2,000 business requests/second, calling `AssumeRole` per request creates 2,000 unnecessary STS calls/second. Reuse the provider/client with a proper lifecycle to cut latency, quota pressure, and failure surface.

## 36. Fail-Closed and Fallback: A Security Policy

A provider chain can hit three failure modes:

```text
NO_SOURCE_CONFIGURED:
  No env/profile/role found; fail safely.

SOURCE_CONFIGURED_BUT_INVALID:
  Partial env, malformed profile, expired token; do not mask
  as a different identity unless explicitly approved and tested.

SOURCE_UNAVAILABLE:
  STS/metadata timeout; retry bounded on expected identity,
  do not silently switch to RAM admin static key.
```

### 36.1. `AccessDenied` After Signing Is Not a Fallback Signal

When OpenAPI returns `AccessDenied` for `oss:PutObject`, the identity may be completely valid yet unauthorized. That is an authorization decision, **not a reason to try a stronger credential source**.

### 36.2. Production Strict Mode

A strict policy may enforce:

- Only RAM role/STS workload identities are accepted.
- Zero static AKs from env/profile.
- Account ID and role ARN must be in the allowlist.
- Role permissions in IaC must be reviewed.
- When unsatisfied, refuse side-effecting operations.
- Alert if source type/principal deviates from expectations.

The default chain aids portability, **never substituting for security guardrails**.

## 37. Network Path of the Credential Provider

An OpenAPI call can depend on multiple endpoints:

```text
Spring Boot process
    -> [ECS metadata | projected OIDC token | local profile]
    -> STS endpoint (if role exchange needed)
    -> service OpenAPI endpoint (OSS/ECS/RDS/MSE)
```

If a VPC blocks STS, the provider fails even if OSS connectivity works. If a client attempts the ECS metadata endpoint on a runtime that does not expose it, expect timeouts/provider errors.

### 37.1. Egress and TLS

- Permit only SDK-supported endpoints/modes.
- Check DNS, routing, security groups, and proxies.
- Validate TLS certificate hostnames and trust chains.
- Never route credential exchanges through user-controlled HTTP URLs.
- If using a credential URI provider, point only to trusted endpoints with proper auth contracts.
- Ensure proxy logs never retain `Authorization` headers or tokens.
- Never copy `NO_PROXY` lists from other clouds without verifying Alibaba Cloud's ECS metadata path.

### 37.2. SSRF Remains a Risk Whenever a Role Is Attached

An HTTP fetch service taking arbitrary caller URLs can be steered to the metadata endpoint. Defend with allowlists, redirect limits, private/link-local filtering, DNS rebinding protection, egress policies, and product-supported metadata security modes. Never rely solely on blocking the literal string `169.254`.

## 38. Secrets Manager and Credential Providers Complement Each Other

Credential providers give the application its initial identity for calling cloud APIs. Secrets Manager/KMS manages other **business secrets** such as database passwords, third-party tokens, or encryption keys.

```mermaid
flowchart LR
    App["Java application"] --> Workload["Role/OIDC credential provider"]
    Workload --> SecretAPI["KMS / Secrets Manager"]
    SecretAPI --> DBSecret["Database secret"]
    Workload --> OSS["OSS OpenAPI"]
    App --> DB[("RDS connection")]
```

### 38.1. Bootstrap Circular Dependency

If an app tries to read an AccessKey from Secrets Manager **in order to call Secrets Manager itself**, it needs another initial credential source. Never hide a static admin key in the image. Prefer a workload role/federation permitted to read **specific secrets**, then use those secrets for downstream dependencies.

### 38.2. Do Not Confuse OSS Permissions with KMS Permissions

KMS-encrypted objects may require separate KMS permissions beyond `oss:GetObject` or `oss:PutObject`. Verify the encryption mode and policies; never grant `kms:*` to every app just to silence decrypt errors.

## 39. Separating Identities Across Bounded Contexts

| Service | Cloud API Needs | Permissions NOT to Grant |
| --- | --- | --- |
| `order-service` | Write order docs to dedicated OSS prefix | OSS delete bucket, ECS admin |
| `inventory-service` | Read catalog objects if needed | Payment ledger secrets |
| `payment-service` | Fetch a specific secret and write ledger events | Account/OSS-wide full access |
| `analytics-service` | Read scoped data exports | Write/delete order RDS |
| `ci-deploy` | Deploy resources via approval | Runtime payment operations |
| `sre-readonly` | Describe/monitor/audit | Production delete/modify by default |

**A role named "ReadOnly" is not guaranteed to be read-only.** Inspect effective policies and trusts. If every pod uses a full-admin node role, a vulnerability in analytics could delete `order-service` documents—that is why per-workload identity matters.

## 40. Observability for Credential Resolution and Refresh

Design application metrics:

```text
cloud_credential_resolution_attempts_total
cloud_credential_resolution_failures_total
cloud_credential_refresh_attempts_total
cloud_credential_refresh_failures_total
cloud_credential_time_to_expiry_seconds
cloud_credential_wrong_principal_total
cloud_openapi_auth_failure_total
cloud_openapi_access_denied_total
cloud_openapi_request_latency_seconds
cloud_openapi_throttling_total
```

**These are suggested custom metric names, not built-in Alibaba Cloud SDK metrics.** If the SDK does not expose source type/expiry safely, instrument at API boundaries or track failure signals; never reflect into private fields/secret objects to extract metrics.

### 40.1. Alert Routing

| Signal | Owner |
| --- | --- |
| No credentials / startup failed | App on-call + platform |
| Wrong principal/source | Security + platform; halt deployment |
| Repeated STS refresh failures near expiry | Platform/SRE |
| ECS metadata timeout | Compute/network owner |
| ACK OIDC AssumeRole denied | IAM/ACK platform owner |
| API `AccessDenied` after policy change | IAM owner |
| Unexpected cloud API calls | Security/audit |
| STS throttling | Platform capacity owner |
| Failed rotation/revocation | Security/credential owner |

Keep metric labels low-cardinality: `service`, `environment`, `credential_source_type`, `error_class`, and target service. **Never use full AccessKey IDs, tokens, per-request unique session names, or emails** as metric labels.

### 40.2. Latency Breakdown

```text
credential_source_latency
+ STS_exchange_latency (only when required)
+ OpenAPI_signing_and_network_latency
+ service_processing_latency
= observed operation latency (approximate conceptual breakdown)
```

Do not sum stage p95s and treat that sum as end-to-end p95; measure across the operation trace/transaction. Clock skew, retries, and client caching all affect latency.

## 41. Logging and Auditing: Evidence Without Secret Exposure

Example log entry:

```json
{
  "timestampUtc": "2026-11-29T04:20:10Z",
  "service": "document-service",
  "environment": "production",
  "credentialSourceType": "ecs-instance-role",
  "expectedAccount": "production",
  "roleAlias": "DocumentOssWriter",
  "apiAction": "oss:PutObject",
  "resourceClass": "approved-prefix",
  "region": "approved-region",
  "result": "AccessDenied",
  "errorClass": "AUTHORIZATION",
  "secretLogged": false
}
```

This is a **custom-designed log format**, not default output from Alibaba Cloud Credentials SDK or ActionTrail. Log the request ID when returned by the provider and the policy revision if known; never print tokens, secrets, or full HTTP `Authorization` headers.

### 41.1. ActionTrail and Audit Data

ActionTrail and service logs can help trace management/API calls depending on product coverage. **Do not assume every OSS data-plane action or every SDK provider selection emits a corresponding log.** To investigate, correlate app request IDs, credential source types, RAM policy changes, product responses, and service metrics.

### 41.2. Suspected Key Exposure Response

1. Contain the exposure source: Git, Docker image, logs, CI, metadata.
2. Block public access/stop the leak and apply incident controls.
3. Revoke/rotate credentials or role permissions via supported mechanisms.
4. Audit cloud API activity across the exposure window.
5. Search related artifacts/history/backups for secrets.
6. Deploy a fresh role/workload identity if needed.
7. Do not merely delete a recent code line; Git history and build caches persist.
8. Write a postmortem, add static scanning, and enforce least-privilege constraints.

## 42. Runbook: Java SDK Cannot Find Credentials

### 42.1. Scoping

- SDK V1 or OpenAPI V2/Tea? Which `credentials-java` version?
- Local app, CI, ECS, ACK, SAE, or Function Compute?
- Default chain or explicit provider?
- Error on client creation or first request?
- What is the policy-expected source?
- Any recent SDK upgrade, role rotation, or VPC change?

### 42.2. Steps

1. Verify pinned dependency versions and deployment image.
2. Check the **presence** of env variables without printing values.
3. Check profile/file permissions and whether the SDK supports profiles.
4. On ECS, verify the attached RAM role and metadata service reachability.
5. On ACK, inspect ServiceAccount, projected OIDC token, and trust conditions.
6. On SAE/FC, verify the runtime identity contract for your edition.
7. Check STS/metadata DNS, proxy, TLS, networking, and host clock.
8. Inspect provider error classification in sanitized logs.
9. Test an identity/read-only API in a lab.
10. Never "fix" it by pasting an administrator AccessKey into `application.yaml`.

## 43. Runbook: `InvalidSecurityToken` / `ExpiredToken`

Possible causes:

- STS session expired while the client cached a stale snapshot.
- Provider failed to refresh due to implementation bug.
- Client signed the request with AccessKey ID/Secret but omitted the security token.
- Secret/token/ID came from mismatched sessions.
- Clock skew or drifted Pod time.
- IAM/trust/STS network change.
- SDK version bug or incompatible endpoint/signature format.

**Actions:** collect the request ID and token expiration metadata without exposing secrets, verify the refresh source, check STS quota/network/time, perform a planned canary restart/refresh, and confirm auth success and business SLOs. Never fall back to long-lived keys to mask the error.

## 44. Runbook: `AccessDenied` Despite Valid Credentials

1. Verify actual principal account/role via read-only calls/audits.
2. Identify the exact action/resource ARN/Region the service called.
3. Inspect RAM policy allows/explicit denies/conditions.
4. Inspect the trust policy separately if `AssumeRole` was denied.
5. Inspect session policies, resource policies, or KMS permissions where applicable.
6. Review provider request IDs and permitted audit records.
7. Grant **least-privilege permissions** and verify in a sandbox.
8. Never rotate AccessKeys to "fix" missing policy permissions.
9. Never grant account-wide `oss:*`/`ecs:*` because one API was denied.
10. Add an integration test to prevent recurrence.
## 45. Runbook: ECS Instance RAM Role Metadata Timeout

When a Java application on ECS fails to obtain credentials:

1. Confirm the ECS instance has the right RAM role attached.
2. Check that the metadata service is enabled, its security mode, and SDK compatibility.
3. Check DNS, routing, proxy, firewall, and the process's network namespace.
4. Confirm the container did not inherit an AccessKey env var shadowing the attached role.
5. Check instance clock sync and network access to metadata.
6. Check `credentials-java` version, transport configuration, and timeouts.
7. Inspect provider error class without printing the metadata credential response.
8. Test fixes/restarts on a **canary instance**, not by rebooting all of production.
9. Verify the right role via an identity/read-only API and monitor business API success.
10. Document incident/root cause and add a regression test.

**Never expose a web endpoint returning raw metadata service JSON for debugging.** Metadata responses can contain temporary AccessKey Secrets and security tokens. If the app fetches arbitrary URLs, guard against SSRF, DNS rebinding, and redirects to the metadata endpoint.

## 46. Runbook: ACK RRSA/OIDC Fails `AssumeRole`

### 46.1. Checklist

- Does the ACK cluster/edition support RRSA/OIDC?
- Is the cluster's OIDC issuer/provider trusted per Alibaba Cloud guidelines?
- Which ServiceAccount and namespace is the Pod running under?
- Is the token projection mounted/readable and within its validity period?
- Do the token's audience/subject/issuer match the trust policy?
- Does the RAM role allow the exact OIDC principal to `AssumeRole`?
- Does your Java Credentials SDK version include a provider supporting the token?
- Is the STS endpoint reachable with the right Region/permissions?
- Is the host clock skewed or the token expired?
- Is a static env key taking precedence in the chain?
- After token rotation, does the provider refresh properly?

### 46.2. Negative Trust Test

Beyond testing that `document-writer` can assume the OSS writer role, test `analytics-reader` or the same ServiceAccount in another namespace. When trust is scoped tightly, unauthorized principals **must be denied**. A single positive test never proves workload isolation.

### 46.3. Never Fix with a Node Admin Role

Attaching `AdministratorAccess` to the ACK node RAM role so every Pod can access STS/OSS destroys isolation. Fix the OIDC issuer/trust/ServiceAccount mapping or SDK provider integration; never broaden permissions unconditionally.

## 47. Runbook: Upgrading Java Credentials SDK Alters the Provider Source

An upgrade can change source precedence, config/profile parsers, env key names, metadata modes, retry/backoff, refresh margins, eager/lazy resolution, or signature compatibility.

Procedure:

1. Pin and diff old vs. new dependencies.
2. Cross-check documentation/release notes for the exact version.
3. Re-run the precedence matrix in an isolated sandbox.
4. Verify the expected principal/account/role on a canary.
5. Test invalid/partial env, expired tokens, metadata outages, and STS retries.
6. Check for AccessKey shadowing after deployment.
7. If the principal is wrong, **halt the release/roll back the SDK**, never grant extra permissions to the wrong identity.
8. Update tests, version matrices, security reviews, and audits.

## 48. HA/DR: Identity and API Clients Are Also Dependencies

A DR Region may restore the application and database yet fail to call OSS if RAM roles, trusts, STS paths, or endpoints differ from the primary Region.

| Component | Required Plan |
| --- | --- |
| ECS | Instance role attachment, metadata security |
| ACK | OIDC issuer, RAM OIDC provider, RRSA service account trust |
| SAE/Function Compute | Compatible runtime execution identity/role |
| RAM | Role policies, trust principals, and conditions |
| STS | Network endpoints, session refresh, and quotas |
| Application config | Client SDK, service endpoints, and allowed Regions |
| OSS/RDS/MSE | Target resources, resource policies, and KMS permissions |
| Secrets | KMS/secret access and rotation in DR |
| Audit | Logs, IAM change trails, monitoring/alerts |
| Data consistency | Correct account/bucket/DB and RPO/RTO |

### 48.1. Drills

1. Provision IAM/roles/trusts using reviewed IaC.
2. Launch a synthetic Java workload in the DR environment.
3. Verify principal and invoke read-only APIs on lab resources.
4. Test allowed and denied actions per IAM policy.
5. Simulate metadata/STS unavailability in a lab and observe fail-safe behavior.
6. Test token expiry and refresh over long runtimes.
7. Test wrong-Region/wrong-account guards.
8. Measure time-to-first-authorized-API-call within overall RTO.
9. Never copy production static AccessKeys to DR for "convenience."
10. Clean up lab resources without deleting shared roles or OIDC providers.

**Multi-AZ availability does not guarantee cross-Region IAM, STS, and data synchronize automatically.** DR must be verified end-to-end by business workflow, not just port reachability.

## 49. Performance, Quotas, and Cost of Credential Providers

Suppose an app handles **1,200 business requests/s**. If each request calls `STS AssumeRole`, you generate **1,200 STS calls/s** on top of the main API, driving up latency, quota pressure, and failure risk during STS downtime.

Optimizations:

- Reuse credential providers/clients per SDK lifecycle and thread-safety rules.
- Cache temporary sessions per official provider contract.
- Refresh near expiration with an appropriate margin, not excessively often.
- Bound concurrent STS refreshes and apply backoff/jitter.
- Avoid running an identity check API on **every** business request.
- Prevent all 300 pods from refreshing at the exact same instant.
- Measure STS/metadata latency separately from product API latency.
- Never use a shared public cache holding STS secrets to reduce refreshes.
- Pin dependencies and avoid recreating clients on every HTTP request.

### 49.1. Cost Drivers

| Item | Impact |
| --- | --- |
| ECS/ACK/SAE compute | Client initialization, signing, TLS, refresh |
| STS/metadata | Requests, rates/quotas, timeouts, and retries |
| Network | Egress/proxy/cross-Region where applicable |
| KMS/Secrets Manager | Extra API operations and secret rotation |
| Logs/ARMS/SLS | Auth errors, traces, and retention |
| Multi-account AssumeRole | Separate role session/cache lifecycles |
| Security incidents | Key exposure/rotation/auditing |
| DR | IAM provisioning, endpoints, and testing |

**Do not assume STS APIs have a per-request fee without checking.** Always consult current pricing and quota sheets. Total cost includes compute, networking, observability, maintenance, and outage blast radius.

## 50. Credential Strategy Selection Matrix

| Context | Options to Consider | Control Points |
| --- | --- | --- |
| Developer laptop | Temporary scoped profile/federation | Sandbox, no prod credentials |
| ECS production | Attached instance RAM role | Metadata SSRF, no static env |
| ACK production | RRSA/OIDC per ServiceAccount | Trust issuer/audience/subject |
| SAE production | Supported runtime application identity | Verified SDK provider wiring/refresh |
| Function Compute | Execution role per docs | Separate from trigger/invocation role |
| External CI/CD | Workload federation/OIDC→STS where supported | Trusted branch/environment |
| Cross-account | Explicit AssumeRole target | Source permission + target trust/permission |
| Multi-Region DR | DR-specific roles/identities + endpoints | No wrong-account fallback |
| Unit tests | Fake adapter/credential source | No network/cloud credentials |
| Legacy integration | Scoped temporary credentials via trusted broker | Rotation and migration plan |

This table offers architectural guidance, **not a guarantee that a given runtime/SDK supports every provider**. A convenient default chain does not guarantee security if env/profile/source precedence can be unexpectedly hijacked.

## 51. Lab 1 — Testing the Default Credential Chain in a Sandbox

**Prerequisites:** pinned Java SDK version, sandbox account, and an approved read-only action. Never use production AccessKeys.

### 51.1. Steps

1. Initialize the credentials client per your exact version's documentation.
2. Call an identity/read-only API in a process with no credential source.
3. Configure a temporary sandbox source per SDK docs.
4. Verify principal/account without printing tokens.
5. Test a local profile source **if supported by the SDK**.
6. Test env + profile together and record actual precedence.
7. Test partial env (missing secret) and record fail/fallback behavior.
8. Test expired tokens and unavailable providers.
9. Test an unauthorized action; it must be denied without admin fallback.
10. Clean up test credentials and record the version/source matrix.

| Case | Observation to Record |
| --- | --- |
| No source | Fails closed vs. lazy client failure |
| Temp env only | Right sandbox principal |
| Supported profile only | Right sandbox principal |
| Env and profile | Which source was actually selected |
| Partial env | How this SDK version handles it |
| Expired STS | Refresh vs. deny |
| Valid credentials, forbidden action | `AccessDenied` |
| SDK upgrade | Precedence regressions |

**Never pre-fill results** from memory regarding provider chain order.

## 52. Lab 2 — AssumeRole, Permissions, and Token Refresh

1. Create a lab RAM role allowed only to read OSS objects in a dedicated prefix.
2. Grant the source principal `sts:AssumeRole` permission as appropriate.
3. Configure target trust to trust only that source principal.
4. Build an `AssumeRole` provider with your pinned Credentials SDK version.
5. Use the temporary session to call a read-only API and verify the principal.
6. Call an out-of-policy action and confirm denial.
7. Inspect expiration metadata without printing secrets/tokens.
8. Keep the app running across a refresh boundary or test with an appropriate clock hook.
9. Simulate STS timeout/throttling in a lab adapter.
10. Verify there is no fallback to an admin AccessKey when refresh fails.
11. Clean up test roles/policies only when unused by other workloads.

**Explanation:** role trust controls who can assume; role permissions control which API actions are allowed once assumed. Succeeding at `AssumeRole` does not grant access to every bucket.

## 53. Lab 3 — ECS Instance Role Without Static AccessKeys

1. Create a lab ECS instance with attached RAM role `DocumentOssWriter`.
2. Grant only `oss:PutObject` to an approved test bucket/prefix.
3. Remove static AK env/profiles from the process/container.
4. Use the SDK provider to read ECS role metadata per docs.
5. Call `PutObject` with a synthetic object and verify the caller role.
6. Attempt an action outside the prefix/permission and expect denial.
7. Restart the app and observe how the provider obtains a fresh session.
8. Simulate metadata endpoint unavailability **in a test environment**.
9. Inspect retry/refresh/logging without printing metadata responses.
10. Design SSRF protections and egress constraints.
11. Clean up the lab object/instance per ownership.

## 54. Lab 4 — ACK RRSA/OIDC with Two ServiceAccounts

```text
Namespace: commerce-lab
  SA: document-writer  -> OSS writer prefix lab-documents/
  SA: analytics-reader -> OSS reader prefix lab-analytics/
```

**Prerequisites:** ACK/Region/edition supports RRSA and trust configuration per official docs.

1. Enable or verify the cluster's OIDC issuer.
2. Create a RAM OIDC provider and roles **strictly for the lab**.
3. Restrict the writer role's trust to the exact ServiceAccount/namespace/audience.
4. Deploy the writer pod; verify the projected token exists without dumping the file.
5. Use the OIDC/STS provider of a compatible SDK version.
6. Verify the writer calls OSS within scope successfully.
7. From the reader pod, try assuming the writer role; it must be denied.
8. Test token refresh/STS endpoint failures and ensure the app fails safely.
9. Confirm env AccessKeys do not shadow RRSA.
10. Save sanitized request IDs and clean up lab roles/pods.

Never elevate the node role to admin to "fix" OIDC failures. Never delete a shared OIDC provider if other workloads depend on it.

## 55. Lab 5 — Multi-Account Spring Boot with Multiple SDK Clients

A service reads OSS in account A and reads ECS info in account B.

```mermaid
flowchart LR
    App["Spring Boot service"] --> A["Base provider account A"]
    A --> OSS["OSS client A\nscoped read"]
    A --> STS["AssumeRole account B"]
    STS --> ECS["ECS client B\nread-only"]
```

Exercises:

1. Decouple the `ObjectStorage` adapter from business code.
2. Create base provider A from workload identity.
3. Create target role B trusting strictly source role A.
4. Create assumed-role provider B per SDK docs.
5. Configure read-only ECS client B with provider B.
6. Verify account/role identity and right Region.
7. Test read-only API success.
8. Test ECS write/delete denial.
9. Simulate refresh failure/revoked trust; confirm no fallback to A.
10. Test provider reuse and audit request IDs.

## 56. Lab 6 — Credential Shadowing and Simulated Incident

**Scenario:** Production ECS uses instance RAM role `DocumentOssWriter`; a new image/deployment injects a staging AccessKey into the environment, and many API calls return `AccessDenied`.

1. Document the expected source/principal for the app.
2. Check the SDK version and precedence tests.
3. Identify which env vars exist without printing secret values.
4. Confirm the actual principal via a read-only identity call.
5. Roll back to a valid deployment environment.
6. If the staging AccessKey was exposed, revoke/rotate and audit.
7. Test that the SDK reverts to the approved ECS role.
8. Test allowed/denied OSS actions by prefix.
9. Check whether retries created duplicate objects/business effects.
10. Write a postmortem and add a CI guard detecting static key injection.

**Passing criteria:** zero keys/tokens in logs, app uses the expected principal, least privilege holds, and business SLOs recover.

## 57. Lab 7 — FinOps and Refresh Storms

Assumptions:

```text
Peak business traffic: 1,200 requests/second
Running instances:     300
Requests/instance:     4 per second
Hypothetical STS TTL:  1 hour
Bad pattern:           AssumeRole for each business request
Better pattern:        Cached provider refresh by expiry
```

The poor design produces roughly **1,200 STS calls/s**. The ideal design refreshing once per hour per instance averages theoretically **300/3600 ≈ 0.083 STS calls/s**, excluding multiple roles, startup bursts, retries, clock skew, or session refresh margins.

Tasks:

- Calculate peak STS calls when 300 instances restart simultaneously.
- If each instance assumes three roles, how do call counts change?
- With a 15-minute TTL, by how much does refresh load increase?
- Propose jitter/backoff and concurrency budgets.
- Propose time-to-expiry, refresh error metrics, and alert thresholds.
- Compare security/cost trade-offs between roles and static keys.
- Never treat these numbers as official STS quotas or billing rates.

## 58. Acceptance Matrix

| Aspect | Criterion |
| --- | --- |
| Identity model | Distinguishes RAM user/role, STS, source, and permissions |
| SDK compatibility | Pins Java SDK/Credentials versions |
| Chain precedence | Tested per version, never guessed |
| Credential source | Appropriate workload identity/temporary credential |
| Java integration | Provider passed into SDK clients |
| Spring Boot | Beans/adapters reuse providers and contain no secrets |
| Security | Least privilege/trust, no static key fallback |
| ECS | Attached role, metadata access, and SSRF guards |
| ACK | Per-SA RRSA/OIDC trust and negative tests |
| SAE/FC | Verified runtime role integration |
| Cross-account | Separated source/target roles |
| Expiration | Refresh, clock skew, and concurrency tested |
| Observability | Source type, principal verification, and auth failures |
| DR | DR identity path provisioned/tested |
| FinOps | No per-request STS, quota/latency modeled |
| Audit | Request IDs, no raw credentials in logs |
| Cleanup | Lab roles/pods/resources properly cleaned up |

## 59. Production Checklist

- [ ] Identify Alibaba Cloud Java SDK generation, product, and Region.
- [ ] Pin `credentials-java`, Tea/OpenAPI, and service SDK versions.
- [ ] Test chain precedence for the exact version.
- [ ] Do not assume AWS/GCP SDK ordering applies to Alibaba Cloud.
- [ ] Never hardcode RAM AccessKeys/STS tokens in source/Git/images.
- [ ] Local developers use sandbox/temp credentials, never prod keys.
- [ ] Untrusted CI code cannot assume production roles.
- [ ] ECS uses attached RAM roles and metadata security where supported.
- [ ] ACK uses RRSA/OIDC per ServiceAccount where supported.
- [ ] SAE/FC identity providers verified against actual runtimes.
- [ ] Multi-account uses role-specific providers and trusts/permissions.
- [ ] Never use RAM wildcard admin just to "make it work."
- [ ] Verify expected account/role/principal before production operations.
- [ ] Detect env static AccessKeys shadowing workload roles.
- [ ] Tokens/AccessKey Secrets never leak in env dumps/logs/CI.
- [ ] Token expiration/refresh, concurrent access, and retries have tests.
- [ ] Never create a new STS session on every business request.
- [ ] Never silently fall back to higher-privilege identities on deny.
- [ ] STS/metadata endpoints have proper network, TLS, and clock sync.
- [ ] API clients use SDK signing rather than hand-rolled HMAC missing tokens.
- [ ] Wrong Region/endpoint distinguished from auth errors.
- [ ] `AccessDenied` investigated via RAM action/resource/conditions.
- [ ] `InvalidSecurityToken` investigated via expiry/token/refresh.
- [ ] SSRF and metadata credential theft mitigated.
- [ ] OIDC trust restricts issuer/audience/subject and role scope.
- [ ] Role/permission changes are audited and approved.
- [ ] Request IDs/metrics suffice for debugging without high-cardinality secrets.
- [ ] Rotation/leak runbooks cover revoke/scan/audit/restore.
- [ ] SDK upgrades re-run precedence/identity tests.
- [ ] DR Region has roles/trusts/endpoints and identity verification.
- [ ] STS/metadata/API quotas/costs measured in load tests.
- [ ] Sandbox lab resources cleaned up without touching shared identities.

## 60. Review Questions

1. How does a credential provider differ from a RAM role and policy?
2. How does an STS token differ from a static RAM user AccessKey?
3. Why is the security token part of STS credentials?
4. How does a provider chain solve multi-environment deployment?
5. Why must chain precedence be verified per Java SDK version?
6. How does the default chain differ from an explicit provider?
7. Does "credential found" guarantee the API is authorized?
8. What risk does env credential shadowing create?
9. On an SDK upgrade, what should regression tests check?
10. How does a trust policy differ from a permission policy?
11. Why can `AssumeRole` succeed yet OSS calls still return 403?
12. How do token expiration and proactive refresh affect availability?
13. Why is calling STS on every request an anti-pattern?
14. What should happen if refresh fails when the token expires?
15. Why must temporary tokens still be guarded strictly?
16. What can SSRF against the ECS metadata service expose?
17. Why does an ACK node role not replace per-pod identity?
18. Which OIDC fields does RRSA trust evaluate?
19. Should the wrong ServiceAccount be able to assume the role?
20. Do SAE/FC runtime roles default to behaving identically to ECS metadata?
21. Does logging into Alibaba Cloud CLI guarantee the Java SDK reads that profile?
22. How should Spring Boot beans manage the Credentials Client?
23. Why shouldn't a static STS snapshot be cached forever?
24. Why can printing `System.getenv()` leak secrets?
25. How do you verify the principal without printing raw tokens?
26. Distinguish `AccessDenied` from `InvalidSecurityToken`.
27. Is a wrong endpoint/Region a provider chain issue?
28. Why is falling back to RAM admin dangerous?
29. How do you keep secrets out of Docker layers and CI artifacts?
30. When is explicit `AssumeRole` into another account needed?
31. Does a provider automatically determine the service endpoint/Region?
32. What can a Pod do if it accesses exposed node credentials?
33. What must concurrent refresh testing observe?
34. Why alert on an expiry margin?
35. Which identity resources must be restored in a DR Region?
36. What risks can a custom credential URI introduce?
37. How do you test chain precedence without production keys?
38. How big an STS burst can 300 pods restarting cause?
39. Are more sources in a chain always better?
40. What conditions prove a Java workload has production-ready identity?

## 61. Capstone Project: Spring Boot Credential Strategy on Alibaba Cloud

**Context:** `document-service` stores metadata in RDS, saves files to OSS, and reads ECS config via read-only OpenAPI. The app runs on dev laptops, production ECS, and DR ACK, with a secondary account requiring `AssumeRole`.

### 61.1. Requirements

1. Diagram the three environments and their credential sources.
2. Select default/explicit providers per security policy.
3. Decouple the `ObjectStorage` interface from the Alibaba SDK adapter.
4. Pin SDK generations and dependency versions.
5. Specify a precedence matrix and secret-free tests.
6. Create a RAM role allowing only `oss:PutObject` on a test/approved prefix.
7. Design ECS metadata role usage and SSRF protections.
8. Design per-ServiceAccount ACK RRSA/OIDC trust.
9. Create an assumed-role provider for read-only ECS in account B.
10. Write Spring Boot bean wiring and provider lifecycles.
11. Create fake adapters for unit tests.
12. Use a sandbox identity/read-only API to verify the principal.
13. Test env shadowing, partial config, and wrong-account scenarios.
14. Test STS expiry, refresh, and concurrent access.
15. Test `AccessDenied`, `InvalidSecurityToken`, and metadata timeouts.
16. Write RAM/audit/rotation/leaked-key runbooks.
17. Design CloudMonitor/SLS/ARMS metrics without logging secrets.
18. Estimate STS calls when 300 instances scale/restart.
19. Design DR identity/trust/endpoint verification.
20. Write acceptance checklists and cleanup procedures.

### 61.2. Evaluation Rubric

| Axis | Passing Condition |
| --- | --- |
| Correctness | Single business codebase runs across environments |
| Security | Zero hardcoded keys; least-privilege RAM role/trust |
| SDK | Provider integration and precedence tested |
| Reliability | Refresh, failure handling, and concurrency sound |
| Identity | Right principal/account/role verified and audited |
| Multi-account | Target roles and endpoints separated |
| Observability | Redacted logs/metrics and request IDs |
| DR | Credentials path works after recovery |
| FinOps | No per-request STS, cost/quota controlled |
| Evidence | Test results, IAM matrix, runbooks |

## 62. Official Documentation to Cross-Check

Before real deployment, consult documentation matching your exact **SDK generation, Credentials Java version, runtime, Region, edition, and date**:

- **Alibaba Cloud Credentials for Java:** default chain, supported sources/order, config/env variables, refresh/caching, and constructors.
- **Alibaba Cloud OpenAPI Java SDK V2 / Tea/Darabonba:** passing credentials to `Config`, signing, endpoints, exceptions, and retries.
- **Alibaba Cloud Java SDK V1:** interfaces/authorization conventions may differ from V2.
- **Alibaba Cloud RAM:** RAM users/roles, trust policies, actions/resources/conditions, AccessKey lifecycle.
- **Alibaba Cloud STS:** `AssumeRole`, `AssumeRoleWithOIDC` where supported, token/session expiration, scopes, endpoints, and quotas.
- **Alibaba Cloud ECS:** attached instance roles, metadata security, and role credentials.
- **Alibaba Cloud ACK RRSA/OIDC:** OIDC issuer, ServiceAccount injection, role mapping, trust audience/subject, and SDK integration.
- **Alibaba Cloud SAE / Function Compute:** runtime execution roles, identity injection, and refresh behavior.
- **Alibaba Cloud OSS/ECS/RDS/MSE OpenAPI:** Regions/endpoints, resources, RAM policy scopes, and error diagnostics.
- **Alibaba Cloud KMS/Secrets Manager:** secret bootstrap, encryption, rotations, and role permissions.
- **Alibaba Cloud VPC/ActionTrail/CloudMonitor/SLS/ARMS:** networking, IAM auditing, logs, metrics, alerts, and quotas.
- **Spring Framework / Spring Boot:** DI/bean lifecycle, HTTP resources, configuration properties, and testing.
- **Kubernetes docs:** ServiceAccount tokens, workload identity isolation, and pod networking.
- **Security references:** SSRF mitigation, least privilege, secret scanning, CI/CD federation, and incident response.

**Final principle:** **The credential provider locates and supplies credentials; the provider chain selects a source per the SDK version's rules; RAM/STS governs identity and permissions; the OpenAPI client signs requests to the service.** Avoid hardcoding AccessKeys, verify the right principal, never guess precedence, and never fall back to admin keys. Whether running on a laptop, ECS, ACK, or serverless, a Java workload is only truly production-ready when **identity, expiration/refresh, policies, networking, auditing, and DR all have tested evidence**.
