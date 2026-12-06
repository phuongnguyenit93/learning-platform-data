# Upgrading Cloud Auth SDKs Together with Their Identity APIs

> **Spring Vault — Upgrade and Compatibility.** Logging into HashiCorp Vault with a cloud identity is more than bumping a single Java dependency. Spring Vault uses identity proof supplied by **AWS, Azure, or Google Cloud** to prove who the workload is, sends that proof to the **matching Vault auth method**, and receives a **Vault client token** carrying its own policies and TTL. When upgrading a cloud SDK or Spring Vault, you must simultaneously verify **credential types, identity API services, proof formats, role bindings, network routes, token lifecycles, and HTTP clients**. If one link changes while others fall out of sync, the app may compile cleanly yet fail to log in on deploy or when tokens need re-authentication.

## 1. Lesson Goals and Scope

This lesson is written for Java applications using Spring Vault via `VaultTemplate`/`VaultOperations`, authenticating workloads to access KV, Transit, PKI, and other secrets engines under least-privilege policies.

After this lesson, you will be able to:

1. Distinguish **Cloud SDK**, **cloud identity API**, **Vault auth method**, and **Vault token**, rather than treating them as one unit.
2. Identify AWS SDK v1-to-v2 changes in credential and signing APIs for **AWS-IAM auth**.
3. Verify that **Azure MSI** still fetches an identity token with the right resource/audience from Instance Metadata Service (IMDS), even when the Azure Java SDK ecosystem changes versions.
4. Separate **GCP-GCE** (metadata identity tokens) from **GCP-IAM** (JWTs signed via IAM Credentials `projects.serviceAccounts.signJwt`), migrating off deprecated Spring Vault GCP IAM APIs.
5. Cross-check Spring Vault 3.x/4.x versions, especially transport changes in **Spring Vault 4.1** with `VaultClient`.
6. Build a dependency upgrade, integration test, canary, and rollback plan **without unscheduled changes to Vault roles/policies**.
7. Test scenarios that succeed initially yet fail when **cloud credentials or Vault tokens expire**.

**Scope limits:** no single “latest SDK” version set fits every project. Determine exact versions from your dependency graph and consult release notes/Javadocs for the **exact deployment versions**. Examples use synthetic role, account, and domain names and never contain real cloud access keys, JSON service-account private keys, or Vault tokens.

## 2. Four Authentication Layers That Must Align

```mermaid
sequenceDiagram
    participant A as Java workload
    participant S as Cloud identity source / SDK
    participant V as Vault auth method
    participant E as Vault KV / Transit / PKI

    A->>S: Fetch cloud identity proof
    Note over S: AWS signed STS request / Azure MSI token / GCP JWT
    S-->>A: Short-lived identity proof
    A->>V: Login to auth/<mount>/login with role + proof
    V->>S: Verify proof against cloud API/trusted keys
    S-->>V: Verified cloud identity
    V-->>A: Vault client token, TTL, policies
    A->>E: VaultTemplate / VaultOperations using Vault token
    E-->>A: Secrets or operation results
```

This diagram is generalized: for AWS-IAM, Java **signs an STS `GetCallerIdentity` HTTP request** and Vault replays the signed request; for Azure, Java fetches an MSI JWT from metadata; for GCP-IAM, Java calls IAM Credentials to sign a JWT; for GCP-GCE, Java reads the identity JWT directly from metadata. Each path has its own APIs and risks.

| Layer | Concrete Examples | What to Check on Upgrade |
|---|---|---|
| **Cloud credentials source** | AWS role/task/instance credentials, Azure managed identity, GCP ADC/metadata | Credential provider chain, refresh, runtime permissions |
| **Cloud identity API** | STS `GetCallerIdentity`; Azure IMDS; GCE identity endpoint; GCP IAM Credentials `signJwt` | Endpoint, region, audience, request/response schema, headers |
| **Spring Vault auth implementation** | `AwsIamAuthentication`, `AzureMsiAuthentication`, `GcpComputeAuthentication`, `GcpIamCredentialsAuthentication` | Class, methods, dependency types, HTTP client constructors |
| **Vault auth backend and role** | `auth/aws/login`, `auth/azure/login`, `auth/gcp/login` | Binding by ARN, resource ID, tenant, service account, and policies |

Upgrading an SDK may change only the **cloud credentials layer**, or it may alter signing/endpoint selection. Conversely, upgrading Spring Vault may change constructors even when the cloud identity API stays untouched.

## 3. Baseline Inventory Before Changing Dependencies

Before upgrading, assemble a **compatibility profile** from authorized build and configuration sources. Never copy private keys or tokens onto tickets.

| Item to Record | Question to Answer |
|---|---|
| Java/JDK and Spring Boot | Which JDK does the target support? Is there a major framework jump? |
| Spring Vault Core | Is the artifact version managed by a BOM or pinned directly? |
| Spring Cloud Vault (if used) | Which release train matches Spring Boot/Spring Vault? |
| Cloud SDK | Which AWS v1/v2, Google Auth/IAM Credentials, Azure client, or IMDS adapters are present? |
| Runtime | EC2, ECS, Lambda, EKS/IRSA, Azure VM/VMSS, GCE/GKE, or CI? |
| Cloud principal | Which IAM ARN, managed identity object/client ID, or GCP service account email? |
| Vault auth mount/role | What mount path do `auth/aws`, `auth/azure`, `auth/gcp` use? What is the exact role binding? |
| Vault policy | Which KV/Transit/PKI permissions are granted post-login? Token TTL/renewability? |
| Network, proxy, and TLS | How does the workload reach IMDS/STS/IAM Credentials/Vault? Private DNS? |
| Credential lifecycle | Can STS credentials/MSI JWT/GCP ADC refresh on expiry, and can the Vault token re-auth? |

A Gradle command **should only run within CI/build processes managed by your team**, and is not proof that auth works:

```bash
# Reference commands for inventorying dependencies in a Gradle project.
./gradlew dependencyInsight \
  --dependency spring-vault-core \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency software.amazon.awssdk \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency google-cloud-iamcredentials \
  --configuration runtimeClasspath
```

During upgrades, save the lockfile/BOM snapshot, JDK version, and dependency tree in the deployment report. Never claim “SDK upgraded” if runtime still pulls an older transitive dependency or runs an un-rebuilt image.

### 3.1. Do Not Bundle Too Many Changes in One PR

Independent changes include:

- Migrating the **AWS credential provider API** from v1 → v2.
- Migrating **GCP IAM signing API** from deprecated → IAM Credentials `signJwt`.
- Upgrading **Spring Vault** and HTTP client configuration.
- Changing **Vault auth mounts, roles, principal bindings, or token policies**.
- Migrating runtime infrastructure (EC2 → EKS, Azure VM → AKS, GCE → GKE Workload Identity).

Prefer verifiable incremental steps. If changes must deploy together, design gated test checkpoints; avoid altering role bindings alongside library bumps without a way to isolate root causes.

## 4. AWS-IAM: Credentials SDK v2 and Signed STS Requests

**How AWS-IAM works:** Spring Vault constructs a **SigV4-signed STS `GetCallerIdentity` HTTP request** using the workload's AWS credentials. The request (method, URL, body, headers) is sent as login data to Vault at `auth/aws/login`. Vault replays the signed request to AWS STS to verify the principal. This **does not** send the raw AWS secret access key to Vault.

```mermaid
sequenceDiagram
    participant W as Java workload
    participant P as AWS credentials provider
    participant V as Vault auth/aws
    participant S as AWS STS
    W->>P: Resolve credentials
    P-->>W: Access key + secret + session token (in memory)
    W->>W: Sign STS GetCallerIdentity with SigV4
    W->>V: role + signed request details
    V->>S: Replay signed GetCallerIdentity
    S-->>V: Account / ARN / userId
    V->>V: Check role binding / allowed principals
    V-->>W: Vault client token
```

### 4.1. Moving from AWS SDK v1 to v2 Changes Types, Not Just Versions

| SDK v1 (legacy code) | SDK v2 (modern code) |
|---|---|
| `com.amazonaws.auth.AWSCredentialsProvider` | `software.amazon.awssdk.auth.credentials.AwsCredentialsProvider` |
| `com.amazonaws.auth.DefaultAWSCredentialsProviderChain` | `software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider` |
| `com.amazonaws.auth.BasicAWSCredentials` | `software.amazon.awssdk.auth.credentials.AwsBasicCredentials` |
| Regions under `com.amazonaws.regions.*` | `software.amazon.awssdk.regions.Region` / `AwsRegionProvider` |
| Getter methods like `getCredentials()` | Provider returns `AwsCredentials` via `resolveCredentials()` |
| Credential lifecycle handled by SDK v1 | v2 providers have distinct refresh/caching contracts per source |

**Do not mix v1 and v2 types** in modern Spring Vault `AwsIamAuthenticationOptions`. Current Spring Cloud Vault docs require the AWS SDK v2 module `software.amazon.awssdk:auth`; Spring Vault 4.1's typed API uses v2's `AwsCredentialsProvider` and `Region`.

Illustrative dependency configuration (versions managed by an appropriate BOM/platform):

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    implementation("software.amazon.awssdk:auth")
    implementation("software.amazon.awssdk:regions")
}
```

If using Spring Cloud Vault, apply the Spring Cloud BOM matching Spring Boot; never put two conflicting Spring Vault versions on the classpath. For AWS SDK v2, use the SDK BOM/constraints so `auth`, `regions`, and sibling modules resolve to a tested aligned version. Do not copy hard-coded versions from examples.

### 4.2. Spring Vault 4.1 Example: AWS Workload Credentials

```java
import org.springframework.vault.authentication.AwsIamAuthentication;
import org.springframework.vault.authentication.AwsIamAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;

import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
import software.amazon.awssdk.regions.Region;

public final class AwsVaultAuthFactory {

    public static ClientAuthentication create(VaultClient vaultClient) {
        AwsIamAuthenticationOptions options =
                AwsIamAuthenticationOptions.builder()
                        .role("orders-aws")
                        .path("aws")
                        .region(Region.AP_SOUTHEAST_1)
                        .credentialsProvider(
                                DefaultCredentialsProvider.create())
                        .serverId("vault.internal.example")
                        .build();

        return new AwsIamAuthentication(options, vaultClient);
    }
}
```

**Code context:** the constructor accepting `VaultClient` is a Spring Vault **4.1+** API; earlier versions take `RestOperations` or `RestClient` depending on minor version. Do not copy a 4.1 Javadoc constructor into a 3.x app without checking versions. `DefaultCredentialsProvider` relies on the runtime chain to obtain IAM role/task credentials rather than hardcoding static keys. The factory/auth bean should be shared in the Spring context; never recreate providers and log in before **every business request**.

Verify the actual STS **region**, endpoint overrides, SigV4 signatures, and anti-replay header:

- The **`X-Vault-AWS-IAM-Server-ID`** header must match Vault's `iam_server_id_header_value` config and **must be signed** into the request. It prevents replay across Vault environments.
- When using a regional STS endpoint, signing region, endpoint, and Vault configuration must align. A mismatched region causes signature or verification errors.
- Temporary session credentials carry an **AWS session token**; never drop this token during migration to v2.
- EKS IRSA, ECS task roles, Lambda, and EC2 instance roles each use different credential chains; never rely on a developer laptop to verify which principal a runtime workload presents.
- Check Vault role bindings: an IAM role ARN differs from an **assumed-role session** ARN in some STS representations. Bindings must match Vault's auth rules and bound principal conditions.

### 4.3. AWS-IAM Differs from AWS-EC2 Auth

**AWS-EC2 auth** relies on signed instance identity documents/PKCS#7 and TOFU nonces in certain setups. **AWS-IAM auth** relies on STS signed requests. Never switch from AWS-EC2 to AWS-IAM solely because you upgraded the AWS SDK. That is an **auth method change** requiring dedicated role/policy/identity design and migration testing.

## 5. Azure MSI: Metadata Endpoints and Managed Identity

**Azure MSI** in Spring Vault typically calls **Azure Instance Metadata Service (IMDS)** to retrieve VM environment info and an OAuth2 access token bound to a managed identity. Vault's `auth/azure/login` validates the Microsoft Entra ID JWT alongside role constraints such as tenant, subscription, resource group, VM/VMSS, or resource ID.

This call path uses the **platform's identity API**, not necessarily a specific Azure SDK:

```text
Java workload
  -> Azure IMDS instance metadata
     http://169.254.169.254/metadata/instance
  -> Azure IMDS managed identity token
     http://169.254.169.254/metadata/identity/oauth2/token
  -> Vault auth/azure/login (role + jwt + resource metadata)
  -> Vault client token
```

IMDS requires specific headers and `api-version` per Azure docs. Query parameters for the access token's **resource/audience** must match Vault/Entra configuration; when using a user-assigned identity on a VM, select the exact identity via client ID or an API-supported selector.

### 5.1. New SDKs Do Not Automatically Fix `aud`/`tid`

| Value to Preserve | Why It Matters |
|---|---|
| `aud` (audience/resource) | Vault only accepts tokens matching the configured auth audience |
| `iss` and `tid` / tenant | Token must originate from the expected tenant/issuer |
| Managed identity object/client ID | Hosts with multiple identities must select the workload's identity |
| Subscription/resource group/VM name or resource ID | Vault Azure roles can bind to specific Azure resource attributes |
| IMDS endpoint and `api-version` | Metadata/token APIs have strict contracts; URLs cannot be guessed |
| Metadata/proxy networking | Link-local IMDS traffic must reach the metadata service directly, not an unrelated proxy |

If an Azure SDK upgrade shifts the default credential chain to a different identity, the app may obtain a **valid JWT for the wrong principal or audience**. Never fix that by broadening Vault's bound roles everywhere.

### 5.2. Spring Vault 4.1 Java: Azure MSI Configuration

```java
import org.springframework.vault.authentication.AzureMsiAuthentication;
import org.springframework.vault.authentication.AzureMsiAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;

public final class AzureVaultAuthFactory {

    public static ClientAuthentication create(VaultClient vaultClient) {
        AzureMsiAuthenticationOptions options =
                AzureMsiAuthenticationOptions.builder()
                        .role("orders-azure")
                        .build();

        return new AzureMsiAuthentication(options, vaultClient);
    }
}
```

This example assumes Spring Vault is permitted to fetch subscription ID, resource group, VM name, and tokens from IMDS in a supported environment. If running outside VM/VMSS or with multiple managed identities, read the deployment-appropriate auth/plugin docs, configure the explicit identity/token source, and test on the **real runtime**. Never assume every AKS Workload Identity flow uses `AzureMsiAuthentication`; AKS WIF may require JWT auth or distinct configuration.

**Note:** when switching Azure credential libraries, token-acquisition classes/constructors may change, yet **what Vault validates remains JWT claims, Azure role bindings, and TTL**. Never fall back to another tenant or identity if login fails.

## 6. GCP-GCE and GCP-IAM: Two Distinct Proof Mechanisms

Vault's GCP auth has two primary modes:

| Vault Mode | Proof Source | Identity API Path | Scenario |
|---|---|---|---|
| **GCE** | Instance/service-account identity token/JWT | Metadata service `/computeMetadata/v1/instance/service-accounts/default/identity` with `Metadata-Flavor: Google` | GCE/GKE with suitable identity metadata |
| **IAM** | JWT signed on behalf of a service account | IAM Credentials API `projects.serviceAccounts.signJwt` | Workloads authorized to sign JWTs via IAM Credentials |

Both typically call `POST /v1/auth/gcp/login` with `role` and `jwt`, yet **how the JWT is produced** and the required cloud permissions differ. GCE JWTs do not simulate `signJwt`; IAM JWTs require permissions on the signing API.

### 6.1. GCP-GCE: Audience and Instance Identity

Example fetching a GCE identity JWT from a supported GCP runtime, for authorized lab use only:

```bash
# Run on a GCE/GKE runtime with an enabled metadata service.
# The response is a sensitive JWT: DO NOT print it into CI logs or tickets.
curl --silent --show-error \
  --header "Metadata-Flavor: Google" \
  --get \
  --data-urlencode "audience=http://vault/orders-gce" \
  --data-urlencode "format=full" \
  "http://metadata/computeMetadata/v1/instance/service-accounts/default/identity"
```

The `audience` above must match the Vault GCP role and metadata token contract. Check this whenever changing runtime images, proxies, Google auth libraries, or metadata routes; never take a JWT minted for another API and send it to Vault.

Spring Vault provides `GcpComputeAuthentication` and `GcpComputeAuthenticationOptions` for GCE. Never use GCE mode to replace IAM signing in environments lacking a suitable GCE metadata token.

### 6.2. GCP-IAM: Moving from Legacy APIs to IAM Credentials `signJwt`

Spring Vault **deprecated `GcpIamAuthentication` and `GcpIamAuthenticationOptions` in 2.3.2**, recommending **`GcpIamCredentialsAuthentication`** and `GcpIamCredentialsAuthenticationOptions`. The newer implementation calls IAM Credentials `projects.serviceAccounts.signJwt` to obtain a JWT signed on behalf of the service account.

This is a textbook case of **upgrading an SDK alongside its identity API**: renaming the Java class without enabling the IAM Credentials API, granting `iam.serviceAccounts.signJwt`, or targeting the right service account will break login.

Required dependencies per Spring Vault reference docs:

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    implementation("com.google.cloud:google-cloud-iamcredentials")
}
```

Manage Google Cloud dependency versions with an aligned BOM/constraints; avoid pulling in an incompatible legacy Google SDK stack just to keep deprecated imports compiling.

Typed API example on **Spring Vault 4.1+**:

```java
import java.io.IOException;

import com.google.auth.oauth2.GoogleCredentials;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthenticationOptions;
import org.springframework.vault.client.VaultClient;

public final class GcpVaultAuthFactory {

    public static ClientAuthentication create(VaultClient vaultClient)
            throws IOException {

        GcpIamCredentialsAuthenticationOptions options =
                GcpIamCredentialsAuthenticationOptions.builder()
                        .role("orders-gcp-iam")
                        .credentials(
                                GoogleCredentials.getApplicationDefault())
                        .serviceAccountId(
                                "orders@my-project.iam.gserviceaccount.com")
                        .build();

        return new GcpIamCredentialsAuthentication(
                options, vaultClient);
    }
}
```

Note that `serviceAccountId` is the **target service account being signed for**; ensure ADC represents a **caller authorized to sign** for that service account. Where the account ID cannot be inferred from ADC, specifying it explicitly prevents principal mismatches. Never bake JSON private-key files into container images to “fix ADC errors”: prefer workload identity/federation with least-privilege IAM permissions.

**Reactive limitation:** `GcpIamCredentialsAuthentication` uses the synchronous Google IAM Credentials Java API; Spring Vault docs note that it **does not support `AuthenticationSteps` required for the reactive stack**. If your system uses `ReactiveVaultOperations`, do not swap the class assuming reactive login will work automatically; design a dedicated non-blocking auth flow and verify it never blocks the event loop.

### 6.3. Why Never Use a Cloud Token as a Vault Token?

A GCE JWT or a `signJwt`-signed JWT is an **identity proof sent to Vault**. Once Vault verifies it, Vault issues **its own Vault client token**. Only that Vault client token is attached by `VaultTemplate` to KV/Transit/PKI requests. Never pass a GCP identity JWT directly as `X-Vault-Token` to secrets APIs.

## 7. Spring Vault and Spring Cloud Vault: Two Independent Version Layers

- **Spring Vault Core**: provides `AwsIamAuthentication`, `AzureMsiAuthentication`, `GcpComputeAuthentication`, `GcpIamCredentialsAuthentication`, `VaultTemplate`, and auth/session APIs.
- **Spring Cloud Vault**: auto-configures Vault and imports secrets into the Spring `Environment`, exposing properties such as `spring.cloud.vault.authentication` and per-cloud settings.
- **Spring Boot/Spring Framework**: governs compatible library versions and HTTP clients.
- **Cloud SDKs**: AWS/Google/Azure modules supplying credentials, signing, HTTP transport, or metadata depending on the flow.

Spring Vault 4.1 introduces `VaultClient` (backed by `RestClient`) into the client API and deprecates many constructors taking `RestOperations`/`RestTemplateBuilder`. Upgrading can therefore require updating both **SDK types** and **Spring Vault constructors**, even when the Vault auth mount stays unchanged.

| Code Location | What to Check When Upgrading |
|---|---|
| AWS credentials type | v1 `AWSCredentialsProvider` → v2 `AwsCredentialsProvider` |
| GCP IAM implementation | Deprecated `GcpIamAuthentication` → `GcpIamCredentialsAuthentication` |
| Auth HTTP constructor 3.x/4.0 | May accept `RestOperations` or `RestClient` |
| Auth HTTP constructor Spring Vault 4.1+ | Prefer constructor accepting `VaultClient` |
| `VaultTemplate` low-level client | Avoid `RestTemplate`-style builders deprecated in 4.1 |
| Business APIs | Keep `VaultOperations` as the abstraction to contain change blast radius |

**Never** pair a Spring Vault 4.1 constructor with 3.x dependencies; nor should you replace `VaultTemplate` with `RestClient` throughout business code merely because low-level transport changed.

### 7.1. Declarative Spring Cloud Vault Example for AWS-IAM

If the module uses Spring Cloud Vault config instead of declaring `ClientAuthentication` manually:

```yaml
spring:
  cloud:
    vault:
      authentication: AWS_IAM
      aws-iam:
        role: orders-aws
        aws-path: aws
        region: ap-southeast-1
        server-name: vault.internal.example
```

These properties follow current Spring Cloud Vault docs; check the exact major/minor release aligned with your Spring Boot version. Never put AWS access/secret keys or Vault root tokens into `application.yml`. Runtime IAM principals and Vault roles/policies must be provisioned ahead of time.

## 8. Before-and-After Cloud Identity Contract Checklist

Build a **before → after** comparison from observed evidence, not source code alone:

| Check | AWS-IAM | Azure MSI | GCP-GCE | GCP-IAM |
|---|---|---|---|---|
| Identity principal | AWS account/role ARN, STS caller | Tenant, managed identity object/client ID | Project/instance/service account | Caller ADC + target SA to sign |
| Identity API | STS `GetCallerIdentity`, signed request | IMDS metadata + OAuth token | Metadata identity JWT | IAM Credentials `signJwt` |
| Critical request data | Region, STS URI, signature, server ID header | Resource/audience, IMDS `api-version`, identity selector | Audience, metadata header, service account | JWT claims/audience, SA email, IAM signing permission |
| Vault auth mount | `auth/aws` | `auth/azure` | `auth/gcp` | `auth/gcp` |
| Vault role binding | Bound IAM ARN/account | Tenant/subscription/resource constraints | Project/zone/instance/SA bounds | Bound SA/project/role and JWT policy |
| Token result | Vault client token + TTL/policy | Same | Same | Same |
| SDK-change risk | Wrong credentials selected, lost session token, wrong signing region | Wrong IMDS auth/audience/identity selector | Wrong audience/metadata route | Wrong `signJwt` API/permission/SA ID |

**Invariant to prove:** after the upgrade, the workload **remains the approved principal**, logs into **the right auth role/mount**, receives **the same or narrower policy scope**, and uses the token in the right Vault namespace. An HTTP 200 proves nothing if the role was overly broadened.

## 9. Dependency Management and Controlled Build Changes

A sound library upgrade workflow:

1. Pick target Spring Boot/Spring Framework, Spring Vault, or Spring Cloud Vault versions **supported together by the maintainers**.
2. Add BOMs/platforms or dependency constraints to keep cloud SDK modules aligned; never pin random JARs at runtime.
3. Update **imports and API types** in auth configuration first, then update Vault HTTP client constructors if needed.
4. Verify the classpath contains no conflicting SDK generations or incompatible HTTP/Jackson implementations.
5. Build images with the target runtime JDK, CA truststores, and proxy configuration of the real environment.
6. Run automated tests, sign images, and deploy via a rollback-ready canary.

Example import shift:

```java
// Legacy (AWS SDK v1):
// import com.amazonaws.auth.AWSCredentialsProvider;

// Modern (AWS SDK v2):
import software.amazon.awssdk.auth.credentials.AwsCredentialsProvider;
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;
```

Do not equate a passing build with cloud API equivalence. On a developer workstation, default providers may pick a local profile; inside a Pod, they pick web identity, container credentials, or instance metadata. When testing, **inspect the actual authenticated principal in cloud and Vault audit logs**, not merely the provider class name.

### 9.1. Keep Clients and Sessions Shared

All auth examples here belong in **startup factory/configuration beans**, never inside per-request controllers. Pair them with `LifecycleAwareSessionManager` to handle token renewal and re-authentication per TTL. SDK upgrades must verify **re-login when needed**, especially as underlying cloud credentials (AWS STS sessions, GCP ADC access tokens, Azure MSI tokens) rotate at runtime.

Vault token TTL **differs** from cloud JWT/temporary credential lifetimes. A successful initial login does not guarantee a re-login hours later will succeed if the SDK caches stale credentials or upstream tokens expire.

## 10. Start with Unit Tests, Do Not Stop at Mocks

Unit tests can verify role/mount config, auth strategy branching, and error mapping. Mocks cannot prove that an STS request is signed properly or that Azure/Google issues an accepted JWT.

### 10.1. Contract for the Auth Selection Layer

A small application-side abstraction lets tests verify auth **selection** without mocking SDK internals:

```java
public enum CloudAuthKind {
    AWS_IAM, AZURE_MSI, GCP_GCE, GCP_IAM
}

public record CloudAuthSettings(
        CloudAuthKind kind,
        String vaultRole,
        String vaultAuthMount) {

    public CloudAuthSettings {
        if (kind == null ||
                vaultRole == null || vaultRole.isBlank() ||
                vaultAuthMount == null || vaultAuthMount.isBlank()) {
            throw new IllegalArgumentException(
                    "Cloud Vault auth settings incomplete");
        }
    }
}
```

This contract can be extended with AWS STS server ID, Azure audience, or GCP service account ID using **typed fields**. Never throw everything into a shared `Map<String,Object>` where providers read each other's properties arbitrarily; that easily mixes up roles or mounts.

Configuration validation unit test example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CloudAuthSettingsTest {

    @Test
    void rejectsMissingRoleBeforeCloudRequest() {
        assertThrows(IllegalArgumentException.class, () ->
                new CloudAuthSettings(
                        CloudAuthKind.AWS_IAM, "", "aws"));
    }

    @Test
    void acceptsConfiguredGcpIamRoleAndMount() {
        var settings = new CloudAuthSettings(
                CloudAuthKind.GCP_IAM,
                "orders-gcp-iam",
                "gcp");
        assertEquals("gcp", settings.vaultAuthMount());
    }
}
```

These tests prove **validation of the config adapter**; they do not prove AWS/Azure/GCP signed properly or that Vault accepted the identity.

## 11. Integration Tests: Prove Real Identity, Never Use a Root Token

The most critical tests must run in a **production-like runtime** with real cloud networking and identity, talking to a test Vault (or isolated namespace) configured with the workload's least-privilege role/policy.

A JUnit 5 smoke test illustrating login and reading an **authorized test key** through a Spring context:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@SpringBootTest
class CloudIdentityVaultIT {

    @Autowired VaultOperations vault;

    @Test
    void workloadIdentityCanReadOnlyItsContractSecret() {
        Assumptions.assumeTrue(
                Boolean.getBoolean("vault.cloud.it"),
                "Cloud identity integration tests require enabled sandbox");

        VaultResponse response = vault.opsForKeyValue(
                "kv-it", KeyValueBackend.KV_2)
                .get("integration/orders-api");

        assertNotNull(response);
        assertNotNull(response.getData());
        assertEquals(
                "expected-test-marker",
                response.getData().get("marker"));
    }
}
```

For a PASS to mean anything, the test must use a **controlled workload cloud identity and Vault role**, never a root token or overly broad dev token. This test proves read access to one path; pair it with negative tests on forbidden paths while verifying principal, Vault auth mount, role, policy, and TTL in audit/telemetry.

### 11.1. Three-Layer Compatibility Matrix

| Test | Purpose | Assertion |
|---|---|---|
| AWS-01 | Default credentials chain on new runtime | IAM principal matches target role/account, not a developer profile |
| AWS-02 | STS SigV4 + region + endpoint | Vault AWS login PASSES with properly configured signer |
| AWS-03 | Signed server ID header | Valid server ID PASSES; wrong header/value FAILS |
| AWS-04 | Temporary session token rotation | After AWS credential refresh, Vault re-login still PASSES |
| AZ-01 | MSI system/user-assigned identity | Selects exact client/object ID and tenant |
| AZ-02 | IMDS `api-version`/resource/audience | JWT has expected `aud`/`iss`/`tid`; Vault role accepts it |
| AZ-03 | Metadata/proxy isolation | IMDS bypasses foreign proxies; tokens never leave expected boundary |
| GCE-01 | GCE identity JWT | Valid audience; Vault `gcp` GCE role login PASSES |
| GCE-02 | Wrong audience | Vault login rejected; no fallback to another cloud principal |
| GCP-01 | IAM Credentials `signJwt` | Caller authorized to sign for target SA; valid JWT |
| GCP-02 | Missing `iam.serviceAccounts.signJwt` | Cloud 403 error, never misclassified as Vault KV policy failure |
| GCP-03 | Deprecated API migration | No `GcpIamAuthentication` usage; new code uses `GcpIamCredentialsAuthentication` |
| VAULT-01 | Post-login token | Policies match paths, TTL, and renewability per contract |
| VAULT-02 | Out-of-scope path denial | 403 returned, no secrets leaked |
| VAULT-03 | Re-login after token expiry | Mints fresh cloud proof without triggering a login storm |
| BUILD-01 | Dependency tree | No legacy v1 cloud APIs left in target code |
| BUILD-02 | Runtime image | Uses target JDK, CA truststore, and proxy/IMDS routing |
| OPS-01 | Rolling deployment | No spike in 401/403/5xx or login latency |
| OPS-02 | Rollback | Can revert to prior image/config without loosening policies |

Never declare success solely because cloud CLI tools work. CLI tools and the Java SDK can pick **different credential provider chains**, and either may use a different identity than the production workload.

## 12. Two-Phase Rollout and Rollback

A dependable cloud auth upgrade plan:

```mermaid
flowchart TD
    A["Record baseline: versions + principal + policies"] --> B["Upgrade SDK and Java APIs in dedicated branch"]
    B --> C["Unit/compile + dependency validation"]
    C --> D["Cloud identity sandbox integration tests"]
    D --> E{"Identity + policy preserved?"}
    E -->|"No"| F["Stop and fix signer/API/binding"]
    E -->|"Yes"| G["Deploy canary to a few Pods"]
    G --> H["Measure login, renew, re-login, and KV/Transit/PKI"]
    H --> I{"Within safety thresholds?"}
    I -->|"No"| J["Roll back image + config to prior release"]
    I -->|"Yes"| K["Expand rollout with post-deploy monitoring"]
```

**Preparation phase:** pin BOMs, leave Vault roles/policies unchanged unless required, grant minimal cloud permissions such as GCP IAM signing for test roles, and verify API endpoints/network/tenants. Prepare a pre-signed rollback image.

**Canary phase:** deploy a few Pods to verify cold-start logins, TTL-boundary re-logins, and KV/Transit/PKI policies. Categorize auth errors by **cloud API** vs. **Vault auth**, then roll out the rest once green.

On rollback, ensure the older image still works with current Vault auth config and cloud APIs. If operations revoked old cloud permissions during rollout, rolling back the image will fail; maintain an approved **compatibility window** with a clear deprecation date.

### 12.1. Never Broaden Policies to Silence 403s

A common mistake:

- GCP IAM signing returns 403: caller lacks `iam.serviceAccounts.signJwt` on the service account.
- Vault `auth/gcp/login` returns 403: JWT does not match the Vault role.
- Login succeeds yet `secret/data/...` returns 403: Vault **secrets engine policy** lacks permission.

These are three distinct layers. Never open `path "*" { capabilities = ["sudo", ...] }` or issue root tokens to mask missing cloud API permissions.

## 13. Post-Upgrade Quick Triage Runbook

| Symptom | Root-Cause Layer | How to Check |
|---|---|---|
| `NoClassDefFoundError` or AWS type mismatch | Both SDK v1/v2 on classpath, dependency exclusions/BOM | Inspect `com.amazonaws.*` vs. `software.amazon.awssdk.*` |
| AWS login signature mismatch | SigV4, region, STS URI, server ID header, session token | Check signer config and safe request metadata |
| AWS login works on laptop, fails on ECS/EKS | Credential chain resolved a different principal | Inspect task/IRSA role and Vault bound ARN |
| Azure IMDS returns errors | Unsupported runtime, blocked metadata, wrong `api-version`/resource | Check networking, headers, and IMDS contract |
| Valid Azure JWT yet Vault returns 403 | Wrong `aud`, `tid`, managed identity, or role/resource binding | Compare metadata/claims without exposing tokens |
| GCE JWT returns 403 | Wrong audience or service account/zone/project bindings | Check GCE identity token source and Vault GCP role |
| GCP IAM `signJwt` returns 403 | Missing IAM Credentials API/permission or wrong target SA | Check `iam.serviceAccounts.signJwt` and ADC caller |
| GCP IAM fails in reactive mode after migration | Signing API is synchronous; `AuthenticationSteps` unsupported | Redesign auth flow; never block the event loop |
| Vault login returns 404 | Wrong auth mount or method disabled in that namespace | Check `auth/aws`, `auth/azure`, `auth/gcp` paths |
| Vault login succeeds, KV returns 403 | Workload token policy/mount or namespace mismatch | Check KV v2 `data/` route and policies |
| Fails again after several hours | Cloud credential refresh, JWT expiration, Vault token TTL/re-auth | Test TTL boundaries, `SessionManager` lifecycle, audit logs |
| Multi-Pod rollout causes 429/503 | Auth/login storm or cloud API rate limits | Apply rate limits, concurrency caps, jitter/backoff |

**Safe logging:** record auth type, approved role name, mount name, exception category, HTTP status, correlation/request ID, latency, and environment label. Never log AWS signed request bodies/`Authorization` headers, Azure/GCP JWTs, IAM credentials, Vault tokens, or plaintext secrets.

## 14. Post-Upgrade Compatibility Observability

A dashboard should separate:

- **Cloud proof acquisition:** fetching AWS credentials, Azure MSI tokens, GCE metadata JWTs, or GCP IAM Credentials `signJwt`; duration, errors, and retries.
- **Vault auth login:** `auth/aws/login`, `auth/azure/login`, `auth/gcp/login`; counts, success/error rates, p95 latency, tokens issued per role.
- **Vault token lifecycle:** renew/re-login failures and re-authentication counts; safe TTL buckets if tracked.
- **Business Vault operations:** KV reads, Transit encrypt/decrypt, PKI issue/renew; latency/error rates and 403 policy denials.
- **Deployment:** cold starts, readiness failures, Pod restarts, instance counts, and login bursts during autoscaling.

Never attach raw JWTs, account session IDs, token strings, or PII-bearing secret paths as metric tags. For environments with many service accounts, keep metric labels at an approved role granularity to avoid cardinality explosions and information leaks.

**Never treat a 100% auth success rate as sufficient.** Also verify **right principal + right policy + successful re-login**, because a new SDK could pick up an overly privileged identity that logs in cleanly yet violates security design.

## 15. Hands-On Exercise

**Scenario:** the Java service `orders-api` currently uses Spring Vault AWS-IAM auth, while the organization also runs Azure VM and GCP workloads sharing a common auth integration suite. The team upgrades Spring Vault to 4.1 and bumps cloud SDKs via a new BOM.

1. Legacy Java code imports `com.amazonaws.auth.AWSCredentialsProvider`. Write the AWS SDK v2 import and explain why bumping the Maven version alone is insufficient.
2. What role does signing the `STS GetCallerIdentity` request play in AWS-IAM? What error can appear if the AWS session token is dropped during signing?
3. Why must `X-Vault-AWS-IAM-Server-ID` match backend config and be included in signed headers?
4. Azure MSI receives a JWT with the right tenant but the wrong `aud`. Should you broaden production Vault's allowed audience just to unblock the deploy?
5. Distinguish a GCE metadata identity token from a GCP-IAM token signed via `signJwt`. Which one requires the IAM Credentials API?
6. After moving from `GcpIamAuthentication` to `GcpIamCredentialsAuthentication`, a cloud 403 occurs before Vault login. Which permission must you check?
7. A Spring Vault 3.x app copies a `VaultClient` constructor from 4.1 docs. Which layer fails, and how should it be resolved?
8. Canary login PASSES, yet the Vault token fails to renew and re-login fails after TTL expiry. Why is the migration not complete?
9. Do passing unit tests that mock `ClientAuthentication.login()` prove Cloud SDK and identity API compatibility?
10. Name three metrics that detect IAM signing/API mismatches and distinguish them from KV 403s.
11. A workload receives the `root` policy after migration even though secret reads succeed. Is the upgrade successful?
12. If rolling back to an old image requires a cloud signing API that was disabled during rollout, what fallback plan should have been prepared?

**Hints:** (1) `AwsCredentialsProvider` is in `software.amazon.awssdk.auth.credentials`; types and provider chains differ; (2) proves IAM principal; missing session tokens invalidate signatures; (3) anti-replay protection; (4) no—fix resource/audience or approved binding; (5) IAM uses `signJwt`, GCE uses metadata JWT; (6) `iam.serviceAccounts.signJwt` on the target service account; (7) API compilation—consult exact-version Javadoc or upgrade in sync; (8) TTL boundary handling is part of the contract; (9) no—integration tests are required; (10) cloud proof errors, Vault login errors, KV operation errors; (11) no—violates least privilege; (12) maintain a controlled compatibility window/dual path or roll back configs in order.

## 16. Official References

- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): AWS-IAM, Azure MSI, GCP-GCE, GCP-IAM; identity proof details and Java classes.
- [Spring Vault — `AwsIamAuthentication` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthentication.html): STS signing and the 4.1 `VaultClient` constructor.
- [Spring Vault — `AwsIamAuthenticationOptions` Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthenticationOptions.AwsIamAuthenticationOptionsBuilder.html): `credentialsProvider`, `region`, `serverId`, `endpointUri`.
- [Spring Vault — `AzureMsiAuthentication` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AzureMsiAuthentication.html): Azure VM metadata/MSI token usage.
- [Spring Vault — `GcpIamCredentialsAuthentication` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthentication.html): IAM Credentials `signJwt`, synchronous API, 4.1 constructor.
- [Spring Vault — GCP IAM Credentials Options](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthenticationOptions.GcpIamCredentialsAuthenticationOptionsBuilder.html): `credentials`, `serviceAccountId`, `role`, `jwtValidity`.
- [Spring Vault — Deprecated APIs](https://docs.spring.io/spring-vault/reference/api/java/deprecated-list.html): legacy constructors/HTTP builders; check deprecations per release.
- [Spring Vault — `VaultClient`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClient.html): 4.1 API backed by Spring `RestClient`.
- [Spring Cloud Vault — Authentication Methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): property configuration and AWS SDK v2 / GCP IAM Credentials dependency requirements.
- [HashiCorp Vault — AWS Auth](https://developer.hashicorp.com/vault/docs/auth/aws) and [AWS Auth API](https://developer.hashicorp.com/vault/api-docs/auth/aws): IAM identity, signed `GetCallerIdentity`, server ID header, and role binding.
- [HashiCorp Vault — Azure Auth](https://developer.hashicorp.com/vault/docs/auth/azure) and [Azure Auth API](https://developer.hashicorp.com/vault/api-docs/auth/azure): managed identity, JWT tenant/resource, VM/VMSS claims, and roles.
- [HashiCorp Vault — GCP Auth](https://developer.hashicorp.com/vault/docs/auth/gcp) and [GCP Auth API](https://developer.hashicorp.com/vault/api-docs/auth/gcp): GCE metadata JWTs and IAM signed JWTs.
- [Google IAM Credentials API — signJwt](https://cloud.google.com/iam/docs/reference/credentials/rest/v1/projects.serviceAccounts/signJwt): request and permission requirements for signing JWTs with a service account.
- [AWS SDK for Java 2.x — Credentials Chain](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/credentials-chain.html): credential lookup order and AWS runtime session tokens.
- [Azure IMDS](https://learn.microsoft.com/en-us/azure/virtual-machines/instance-metadata-service): metadata/token endpoints and header/parameter requirements.

> **Remember:** upgrading a cloud SDK requires upgrading **both credential acquisition and identity proof to match the cloud API**. AWS-IAM needs SDK v2 credentials and a signed STS request with matching region/server ID; Azure MSI needs an IMDS JWT with matching identity/audience; GCP-GCE needs a metadata identity JWT; GCP-IAM uses IAM Credentials `signJwt`. An upgrade is complete only when **login, policies, token renewal/re-login, and business operations** pass integration tests in an authorized runtime—not merely when Java compiles.
