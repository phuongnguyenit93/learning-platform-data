# SDK Dependencies Specific to Each Cloud Authentication Method

When a Java application uses **Spring Vault** to read KV secrets with `VaultTemplate`, manage tokens/leases, call Transit encryption, or use PKI, the first question is **which workload identity does the application use to obtain a Vault token?** When running on AWS, Azure, or Google Cloud, Spring Vault can use the identity provided by the cloud environment to log in to HashiCorp Vault. However, **each authentication method requires different proof and dependencies**: methods fetching identity documents or JWTs from a metadata service usually need no cloud SDK, whereas methods that sign AWS STS requests or invoke the Google IAM Credentials API require the corresponding library.

**Chapter:** Versions and Dependencies. This lesson focuses on picking the right SDKs for cloud authentication methods, distinguishing Spring Vault Core from the Spring Cloud Vault starter, and verifying the end-to-end flow from workload identity to Vault ACLs.

After this lesson, you should be able to:

- Distinguish **AWS IAM vs. AWS EC2**, **GCP IAM vs. GCP GCE**, **Azure MSI**, **Kubernetes/JWT**, and AppRole.
- Declare SDKs **only for the method actually used**, avoiding bundling AWS/GCP/Azure SDKs indiscriminately.
- Separate cloud provider identity, **Vault login token**, **Vault policy**, and **dynamic secret leases**.
- Inspect the dependency tree, token lifecycle, and Vault role bindings, and troubleshoot 401/403/metadata/SDK errors during integration.

> **Reference baseline: 2026-11-25.** Java examples target **Spring Vault 4.1.2**, Java 17+, and Spring Framework 7.0.11+. One detail deserves attention: some prose/examples on the *Authentication Methods* page still mention AWS SDK v1 class names or older Google IAM methods, while **Javadoc 4.1** publishes newer signatures. For Java code, check the **Javadoc and parameter types of the exact artifact you are building against** before choosing an SDK.

## 1. Where Does the Cloud SDK Participate?

```text
                 AWS / Azure / GCP / Kubernetes
                       Workload Identity
                    (metadata, SDK, JWT)
                              │
                              ▼
               Spring Vault ClientAuthentication
                   + AuthenticationOptions
                              │
                  POST /v1/auth/<mount>/login
                              │
                              ▼
                     HashiCorp Vault
           Verify IAM/JWT/metadata + Vault role
                              │
                              ▼
                   Vault LoginToken / TTL
                              │
                              ▼
           SessionManager / VaultTemplate / VaultClient
                              │
                    Vault ACL policies
                              │
                              ▼
                KV · Transit · PKI · leases
```

Separate four concepts:

1. **Cloud identity:** IAM role, service account, managed identity, or Kubernetes ServiceAccount of the workload. It proves *who* the application is.
2. **Cloud SDK / metadata client:** purely a tool to obtain credentials or generate signed proof. It never grants secret-reading permissions in Vault by itself.
3. **Vault auth role and token:** Vault verifies the proof and applies a role to issue a token with a TTL and policies.
4. **Secrets engine and lease:** the Vault token's policies determine whether it can read KV, call Transit/PKI, or obtain dynamic credentials. Token TTL and lease TTL are two distinct lifecycles.

For example, a pod with a valid AWS IAM role still receives `403` when calling `secret/data/orders` if the Vault policy lacks `read`. Adding the full AWS SDK will not change ACLs.

## 2. Dependency Matrix by Authentication Method

| Environment / Method | API in Spring Vault Core | Proof Source | Additional SDK When Using That API | Notes |
| --- | --- | --- | --- | --- |
| **AWS IAM** | `AwsIamAuthentication` | AWS credentials signing an STS `GetCallerIdentity` request | **AWS SDK v2**: `software.amazon.awssdk:auth` and related AWS SDK dependencies per BOM | Pick the credentials provider for EC2/ECS/Lambda/IRSA; Vault verifies the signed request |
| **AWS EC2** | `AwsEc2Authentication` | PKCS#7 instance identity document from EC2 metadata | **No AWS SDK required** just to read metadata | Check IMDSv2/nonce and EC2 instance/AMI/Vault role bindings |
| **Azure MSI** | `AzureMsiAuthentication` | Managed identity token and VM details from Azure IMDS | **No Azure SDK required** for the built-in method | Do not add `azure-identity` just because the app runs on an Azure VM |
| **GCP GCE** | `GcpComputeAuthentication` | Signed instance JWT from the Google metadata server | **No Google IAM Credentials SDK required** | Requires a valid GCE/metadata environment and matching Vault GCP role |
| **GCP IAM** | `GcpIamCredentialsAuthentication` | JWT signed via `projects.serviceAccounts.signJwt` | **Google IAM Credentials SDK**: `com.google.cloud:google-cloud-iamcredentials` and companion dependencies | Requires `iam.serviceAccounts.signJwt`; this API uses a synchronous flow |
| **Kubernetes** | `KubernetesAuthentication` | ServiceAccount JWT inside the pod | **No Kubernetes Java client required** just for login | Vault verifies via TokenReview or the auth mount's configured mechanism |
| **Issued JWT/OIDC token** | `JwtAuthentication` | JWT supplied by an identity provider | **No cloud SDK required** when a JWT supplier is already available | Vault role validates issuer/audience/claims |
| **AppRole** | `AppRoleAuthentication` | Role ID + Secret ID or wrapped token | **No cloud SDK required** | Must distribute Secret ID securely and manage TTL/usage limits |
| **TLS certificate** | `ClientCertificateAuthentication` | Client certificate and private key | **No cloud SDK required**; requires TLS keystore/truststore | Vault role binds based on cert/CA |

**This matrix is for Spring Vault Core 4.1.** If you only configure **Spring Cloud Vault** via its starter and properties, SDK libraries may be managed differently by the starter/BOM; inspect the **actual resolved versions on the classpath**. Do not assume one SDK artifact works across every API or Spring Vault generation.

### Quick Selection Rules

- Want to log in to Vault from **AWS ECS/EKS/EC2 with an AWS IAM role** using `AwsIamAuthentication`: prepare **AWS SDK credentials/signing** matching the API of your running version.
- Want to prove **EC2 instance identity** via PKCS#7: consider `AwsEc2Authentication` and IMDS, without assuming the AWS IAM SDK is needed.
- On an **Azure VM** with a managed identity: consider `AzureMsiAuthentication` and the Azure metadata endpoint; a separate Azure Java SDK is not needed just for login.
- On a **GCE VM**: consider `GcpComputeAuthentication` and the instance JWT from metadata.
- When you need **Google IAM Credentials `signJwt`**: select `GcpIamCredentialsAuthentication` and the IAM Credentials SDK.
- On **multi-cloud Kubernetes**: you can often choose Kubernetes/JWT auth, reducing cloud-provider SDK coupling. The decision still depends on your threat model and Vault auth mount.

Sources: [Spring Vault 4.1.2 – Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html), [Spring Vault 4.1 – Authentication API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/package-summary.html).

## 3. AWS IAM: Why Is the AWS SDK Needed, and Which Generation?

### 3.1. The `GetCallerIdentity` Mechanism

`AwsIamAuthentication` uses the workload's AWS credentials to build an **STS `GetCallerIdentity` request signed with AWS Signature Version 4**. The request is sent to Vault; Vault executes/verifies the request against AWS STS, matches the IAM principal against the Vault role, and issues a Vault token. Credentials can come from an instance profile, ECS task role, IRSA, or an AWS environment supporting the provider chain—**never hard-coded access keys**.

```text
AWS workload identity
    └─ AwsCredentialsProvider (AWS SDK)
             └─ signs STS GetCallerIdentity request
                       └─ sends signed request to Vault
                               └─ Vault verifies with AWS STS
                                    └─ Vault role → Vault token
```

**Common documentation pitfall:**

- Spring Vault **4.1** Javadoc defines `AwsIamAuthenticationOptions.Builder.credentialsProvider(software.amazon.awssdk.auth.credentials.AwsCredentialsProvider)` and `credentials(software.amazon.awssdk.auth.credentials.AwsCredentials)`, which is **AWS SDK v2**.
- At the time of writing, the prose guide page still shows `BasicAWSCredentials` and `InstanceProfileCredentialsProvider` from **SDK v1**, along with a mention of `com.amazonaws:aws-java-sdk-core`. **Do not copy those v1 types verbatim into a 4.1 codebase**: they do not match the 4.1 Javadoc signatures.
- When maintaining an older Spring Vault branch, check the **Javadoc of that exact branch**: if the API actually expects `com.amazonaws.auth.*`, use SDK v1 accordingly; if it expects `software.amazon.awssdk.*`, use v2. Never put both generations on the classpath "just in case."

**AWS SDK v2 dependency**, when the project already imports a compatible AWS SDK BOM:

```xml
<dependency>
    <groupId>software.amazon.awssdk</groupId>
    <artifactId>auth</artifactId>
</dependency>
```

`auth` includes `DefaultCredentialsProvider`; `AwsIamAuthenticationOptions` also uses `software.amazon.awssdk.regions.Region`, so make sure related AWS SDK modules resolve consistently. **Without an AWS SDK BOM or dependency management, Maven requires an explicit version on this dependency.**

Spring Vault 4.1 example using the provider chain instead of static keys:

```java
import org.springframework.vault.authentication.AwsIamAuthentication;
import org.springframework.vault.authentication.AwsIamAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;
import software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider;

class AwsVaultAuth {
    static ClientAuthentication create(VaultClient vaultClient) {
        var options = AwsIamAuthenticationOptions.builder()
                .role("orders-aws-role")
                .serverId("vault.internal.example")
                .credentialsProvider(DefaultCredentialsProvider.create())
                .build();

        return new AwsIamAuthentication(options, vaultClient);
    }
}
```

Here `vaultClient` is a Vault client already configured with HTTPS/TLS and the right endpoint at the infrastructure layer. `orders-aws-role` and `vault.internal.example` are illustrative; `serverId` must match `iam_server_id_header_value` on the Vault auth mount if enabled to mitigate replay attacks. The AWS credentials provider must resolve the expected workload role in the real runtime.

**Do not treat `DefaultCredentialsProvider` as an automatic security guarantee.** It searches an ordered chain of credential sources; in CI or local runs it may pick up developer profiles/environment variables instead of the intended production IAM role. Verify the resolved principal and restrict IAM role permissions.

API sources: [AwsIamAuthenticationOptions.Builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthenticationOptions.AwsIamAuthenticationOptionsBuilder.html), [AwsIamAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthentication.html).

### 3.2. AWS EC2: Instance Identity Is Not AWS IAM

`AwsEc2Authentication` uses a **PKCS#7 instance identity document** retrieved from EC2 metadata, without constructing an AWS SigV4 STS request. Since Spring Vault 3.2, metadata retrieval supports both IMDSv1 and IMDSv2. **Prefer IMDSv2** in AWS infrastructure; do not enable IMDSv1 just to accommodate legacy configuration.

Vault applies a default **nonce** for Trust On First Use protection. The nonce is held in memory and lost on JVM restarts, so understand how restarts and redeployments interact with duplicate-detection policies. Do not use AWS EC2 auth for non-EC2 containers with mocked metadata and treat it as production authentication.

High-level configuration illustration:

```java
// aws-ec2: no com.amazonaws / software.amazon.awssdk needed
// just to fetch the instance identity document via metadata.
ClientAuthentication auth = new AwsEc2Authentication(vaultClient);
```

This snippet assumes Spring Vault classes are imported and a valid Vault client is passed; supply `AwsEc2AuthenticationOptions` when a specific role, mount path, or metadata mode is needed.

## 4. GCP: Distinguishing `GcpComputeAuthentication` and `GcpIamCredentialsAuthentication`

### 4.1. GCP GCE Obtains a JWT from Metadata

`GcpComputeAuthentication` fetches an **instance identity JWT** from the GCE metadata service. The application does not call `projects.serviceAccounts.signJwt` directly to sign a JWT; therefore, **you do not need the Google IAM Credentials SDK** for this method itself.

Deployment requirements: the workload runs in an environment with a valid metadata service, the instance/service account has the right role attached, and Vault has the GCP auth mount and matching role configured. Local tests or standard Docker containers do not provide GCE metadata automatically, so metadata `404`/timeout errors are distinct from missing-library errors.

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.GcpComputeAuthentication;
import org.springframework.vault.authentication.GcpComputeAuthenticationOptions;
import org.springframework.vault.client.VaultClient;

class GceVaultAuth {
    static ClientAuthentication create(VaultClient vaultClient) {
        var options = GcpComputeAuthenticationOptions.builder()
                .role("orders-gce-role")
                .build();
        return new GcpComputeAuthentication(options, vaultClient);
    }
}
```

### 4.2. GCP IAM Calling `signJwt`: Requires a Separate SDK

`GcpIamCredentialsAuthentication` uses the Google IAM Credentials API **`projects.serviceAccounts.signJwt`**. Google credentials may come from Application Default Credentials (ADC), a delegated service account, or the cloud environment; the calling principal must hold `iam.serviceAccounts.signJwt` permission on the target service account.

**Primary dependency** for the Spring Vault Core 4.1 path:

```xml
<dependency>
    <groupId>com.google.cloud</groupId>
    <artifactId>google-cloud-iamcredentials</artifactId>
    <!-- Version taken from the Google Cloud libraries BOM / dependency management -->
</dependency>
```

The SDK pulls in transitive libraries such as Google Auth, gRPC, and GAX; keep them aligned in the same version set and avoid forcing `google-auth-library-oauth2-http` or gRPC down to outdated versions.

4.1 API example:

```java
import java.io.IOException;
import com.google.auth.oauth2.GoogleCredentials;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthentication;
import org.springframework.vault.authentication.GcpIamCredentialsAuthenticationOptions;
import org.springframework.vault.client.VaultClient;

class GcpIamVaultAuth {
    static ClientAuthentication create(VaultClient vaultClient) throws IOException {
        var options = GcpIamCredentialsAuthenticationOptions.builder()
                .role("orders-gcp-role")
                .credentials(GoogleCredentials.getApplicationDefault())
                .build();
        return new GcpIamCredentialsAuthentication(options, vaultClient);
    }
}
```

**Watch the method signature:** Javadoc 4.1 declares **`credentials(GoogleCredentials)`** and `credentialsSupplier(...)`. Some older prose examples use singular `credential(...)`; follow the **Javadoc of the version you are building**. Never commit JSON key files containing private keys to source code or artifacts; prefer ADC/workload identity with narrow permissions.

**Reactive limitation:** Spring Vault docs confirm `GcpIamCredentialsAuthentication` uses a **synchronous** Google API and **does not support `AuthenticationSteps`** for the standard reactive authentication path. Applications using `ReactiveVaultTemplate` should not assume it can automatically turn this mechanism into non-blocking I/O. Choose a reactive-supported auth mechanism or explicitly design external credential acquisition, caching, and blocking-I/O isolation where needed.

Sources: [GcpIamCredentialsAuthenticationOptions.Builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthenticationOptions.GcpIamCredentialsAuthenticationOptionsBuilder.html), [GcpIamCredentialsAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthentication.html), [Spring Vault – GCP IAM](https://docs.spring.io/spring-vault/reference/vault/authentication.html).

## 5. Azure MSI: Uses Metadata, No Azure Java SDK Needed Yet

`AzureMsiAuthentication` uses a **Managed Service Identity token** and Azure VM metadata from the Instance Metadata Service (IMDS) to log in to Vault. The program must run in an environment assigned a managed identity, and the Vault auth role must configure the matching subscription, resource group, VM name, or other required constraints.

```java
import org.springframework.vault.authentication.AzureMsiAuthentication;
import org.springframework.vault.authentication.AzureMsiAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;

class AzureVaultAuth {
    static ClientAuthentication create(VaultClient vaultClient) {
        var options = AzureMsiAuthenticationOptions.builder()
                .role("orders-azure-role")
                .build();
        return new AzureMsiAuthentication(options, vaultClient);
    }
}
```

With `AzureMsiAuthentication`, the `com.azure:azure-identity` SDK is **not a required dependency** solely to call Azure IMDS as documented by Spring Vault. Add the Azure SDK only when the application uses **other Azure APIs**, or when a custom identity provider explicitly requires that SDK.

If running outside an Azure VM/host with a managed identity, do not expose a mocked public metadata endpoint as a production auth method. For the link-local address `169.254.169.254`, restrict network access so only trusted workloads can retrieve tokens.

Sources: [Azure MSI – Spring Vault](https://docs.spring.io/spring-vault/reference/vault/authentication.html), [AzureMsiAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AzureMsiAuthentication.html).

## 6. Kubernetes, JWT, and AppRole: Options Reducing Cloud SDK Coupling

In many architectures, Spring Vault can log in to Vault **without installing AWS, GCP, or Azure SDKs**:

### Kubernetes Auth

Pods carry a **ServiceAccount JWT**, typically at `/var/run/secrets/kubernetes.io/serviceaccount/token`. `KubernetesAuthentication` sends the JWT along with the Vault role to the Kubernetes auth mount. Vault verifies service account/namespace bindings and runs TokenReview or its configured validation mechanism.

Configuration example with the Spring Cloud Vault starter:

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-k8s-role
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
```

This configuration is illustrative: it still requires CA/TLS, the Vault auth mount, policies, and a real JWT. **No Kubernetes Java client is needed** merely to read a token from a file and log in. If the application also calls the Kubernetes API to manage pods or Secrets, that is a separate requirement and may call for a Kubernetes SDK.

### JWT Auth

`JwtAuthentication` uses a JWT from an issuer/JWKS or an identity provider trusted by Vault. No cloud SDK is necessary if the JWT is already delivered via a secure environment. Verify `aud`, `iss`, expiration, role, and claims. A JWT issued for a different system does not automatically become valid for a Vault auth mount.

### AppRole Auth

`AppRoleAuthentication` accepts a role ID and secret ID / response-wrapped token. No cloud SDK is required, but the **secret bootstrap problem** shifts to securely distributing and rotating the Secret ID. Never hard-code `secret_id` in Git or logs. When running on Kubernetes or a trusted cloud identity platform, consider workload identity instead to reduce initial secret-distribution overhead.

**No auth method creates Vault policies automatically.** KV v1/v2, Transit encryption, PKI, and leases depend on the Vault token's policies after login—not on whether AWS/GCP/Azure SDKs are installed.

## 7. Spring Vault Core vs. Spring Cloud Vault Starter: Do Not Mix Dependencies Arbitrarily

**Spring Vault Core** (`org.springframework.vault:spring-vault-core`) supplies `ClientAuthentication` classes and `VaultTemplate`, whereas **Spring Cloud Vault** (`org.springframework.cloud:spring-cloud-starter-vault-config`) provides **Config Data** (`spring.config.import: vault://`), property binding, and Spring Boot auto-configuration.

At the time of writing, **Spring Cloud Vault 5.1.0** docs specify **AWS SDK v2 `software.amazon.awssdk:auth`** for AWS IAM. Spring Vault Core 4.1 Javadoc also uses AWS SDK v2 types. However, the Spring Vault Core prose page still has SDK v1 examples, and Spring Cloud Vault pages contain some GCP IAM descriptions referencing older Google APIs. Therefore:

1. Choose a **compatible Spring Boot BOM + Spring Cloud release train** if using the starter. Do not force a Core version from a different generation than Cloud Vault.
2. Check the **exact Javadoc signatures** of the classes you call, such as `AwsIamAuthenticationOptions` or `GcpIamCredentialsAuthenticationOptions`.
3. Run `mvn dependency:tree` / Gradle `dependencyInsight` to inspect the **final resolved SDK artifacts and versions** after BOMs and overrides.
4. Explicitly declare optional SDKs only when **the chosen auth method actually requires them**; do not ship every cloud SDK into production images.
5. When upgrading Spring Vault, re-run authentication, Vault token issuance, and KV/Transit/PKI access tests; a green build does not prove IAM/metadata flows work.

Minimal Maven sample using Core 4.1.2 and a JSON mapper, assuming the project already uses a **Spring Boot 4.x BOM**:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
        <version>4.1.2</version>
    </dependency>
    <dependency>
        <groupId>tools.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

If choosing **AWS IAM**, add `software.amazon.awssdk:auth` and import the matching **AWS SDK BOM**; if choosing **GCP IAM**, add `com.google.cloud:google-cloud-iamcredentials` and manage versions via the Google Cloud libraries BOM. Never add both when deploying only one method.

Gradle Kotlin DSL sample for a project that **already imports the required BOMs**:

```kotlin
dependencies {
    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    implementation("tools.jackson.core:jackson-databind")

    // Choose only one line matching your real login mechanism:
    // implementation("software.amazon.awssdk:auth")                   // AWS IAM
    // implementation("com.google.cloud:google-cloud-iamcredentials") // GCP IAM
}
```

To use these snippets directly, configure the **right BOMs or explicit versions** for Jackson/AWS/GCP; **do not assume** the Spring Boot BOM manages every cloud SDK. Examples for the Cloud Vault starter rely on the Spring Cloud release train's dependency management, unlike adding Core alone to a plain Spring Framework application.

Sources: [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html), [Spring Cloud Vault – Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html), [Spring Cloud Vault – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html).

## 8. Reactive Authentication, Token Lifecycle, and Synchronous SDKs

`AuthenticationStepsFactory` is the contract for login steps composable in a reactive flow. Most Spring Vault auth mechanisms support it, though **not all**:

| Mechanism | Reactive Consideration |
| --- | --- |
| AWS IAM | `AwsIamAuthentication` implements `AuthenticationStepsFactory`. Javadoc notes credentials are resolved eagerly when creating steps because the AWS credentials provider may perform blocking I/O |
| AWS EC2, Azure MSI, GCP GCE | Metadata-based auth can be expressed as steps; metadata HTTP calls still need timeouts and error handling |
| GCP IAM Credentials | **Does not implement `AuthenticationStepsFactory`** because the Google IAM Credentials SDK uses synchronous APIs; do not assume it works with reactive auth configuration |
| Kubernetes/JWT/AppRole | Generally well suited for reactive flows, provided the supplier/token is configured properly and support is verified for your exact version |

Applications using `ReactiveVaultTemplate`/`ReactiveVaultClient` still need a `ReactiveSessionManager`/`VaultTokenSupplier` to fetch and cache tokens. Writing `Mono.just(blockingAuthentication.login())` **does not make login non-blocking**; the blocking call runs before the Publisher is ever subscribed.

In synchronous runtimes, `LifecycleAwareSessionManager` tracks Vault token TTLs and handles renewal/re-login. For KV secrets and leased dynamic credentials, refreshing the application's passwords or certificates is a separate lifecycle and does not happen automatically just because the login token renewed.

## 9. Detecting Missing SDKs and Classpath Conflicts

### Maven

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
```

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency auth
./gradlew dependencyInsight --configuration runtimeClasspath --dependency google-cloud-iamcredentials
./gradlew dependencyInsight --configuration runtimeClasspath --dependency google-auth-library
```

On Windows, use `gradlew.bat` if needed. Check the **actual resolved** versions, including transitive dependencies or excluded SDKs. Inspect both the JDK and Spring Framework dependencies inside the packaged container image.

| Symptom | Check First |
| --- | --- |
| `NoClassDefFoundError` for `software.amazon.awssdk.*` | AWS SDK v2 missing from runtime classpath; did you copy an SDK v1 snippet into Spring Vault 4.1? |
| Compile error on mismatched `AwsCredentialsProvider` | Builder signature mismatch across AWS SDK generations; check Spring Vault Javadoc for your exact version |
| `NoClassDefFoundError` for Google IAM Credentials/GAX/gRPC | IAM Credentials SDK missing or transitive module excluded; Google Cloud BOM versions mixed |
| Compile cannot find `credential(...)` | Per 4.1 Javadoc, the builder uses plural `credentials(...)` |
| Metadata endpoint timeout / `404` | Workload is not in a supported cloud environment; IMDS blocked, wrong metadata version or route |
| AWS IAM login `400/403` | Mismatched IAM principal, STS signature/region, Vault role, STS endpoint, or `serverId` header |
| GCP IAM login fails on `signJwt` | IAM Credentials API disabled, missing `iam.serviceAccounts.signJwt`, or wrong ADC/project |
| Azure MSI login receives no token | Managed identity not assigned, wrong subscription/resource group/VM/Vault role, or Azure IMDS failure |
| Vault login succeeds yet KV read returns `403` | Vault policy lacks capability/path; check KV v1/v2 mount and received token |
| Secret readable yet Transit/PKI denied | Policies require separate permissions per engine and role; unrelated to cloud auth SDK |
| Token expires after running for a while | Session manager failed to renew/re-login properly, or Vault role/TTL/policy changed |

**Never log** AWS credentials, Google JWTs, Azure identity tokens, Kubernetes ServiceAccount JWTs, or Vault tokens for diagnostics. On errors, log the method, endpoint category (with sensitive details redacted), timestamp, HTTP status, request correlation ID, and classified cause.

## 10. Integration Testing for the Chosen Method

A thorough auth test should verify **two distinct authorization boundaries**:

1. **Cloud identity → Vault token**: the workload logs in using the right role/mount; the Vault token receives the expected TTL and policies.
2. **Vault token → secrets engines**: it can read only granted KV paths, call Transit/PKI per policy, and gets denied on out-of-scope paths.

Suggested test matrix:

| Case | Expected Result |
| --- | --- |
| AWS IAM with the right workload role | Login succeeds; zero hard-coded access keys |
| AWS IAM switched to an unbound role | Vault rejects login; no fallback to a root token |
| AWS EC2 after restart | Verify nonce behavior and EC2 identity checks |
| GCP IAM lacking `signJwt` | Login fails diagnostically; not misreported as missing KV permissions |
| GCP GCE / Azure MSI outside a metadata environment | Identity/metadata error reported clearly, never mocked into a fake valid login |
| Kubernetes JWT with changed namespace/ServiceAccount | Vault role rejects mismatched bindings |
| Valid token accessing a forbidden KV path | Engine returns `403`, proving least privilege |
| Vault token expires and renews / re-logs in | Application keeps working per chosen session policy |
| Vault unreachable / bad TLS | Layer-appropriate timeout or TLS error, with metrics and zero credential leakage |

You can use **Testcontainers Vault** to test Vault auth roles/policies, KV v2/Transit/PKI, and error responses. However, a Vault container **cannot generate real AWS/Azure/GCP identities**. To verify metadata/IAM providers, use a restricted cloud test environment or isolate JWT/metadata signing behind a controlled test client—never claim mocks prove the cloud provider trust chain.

**Scenario example:** the Java service `orders-api` runs on EKS and only needs `secret/data/orders/config` and `transit/encrypt/orders-key`. The team can choose Vault Kubernetes auth or AWS IAM (IRSA) per organizational policy. If using Kubernetes auth, there is no need to add the AWS SDK just because EKS runs on AWS. If using AWS IAM, use the SDK v2 provider chain and verify the Vault role binds the exact IAM principal; in both cases, Vault ACLs for KV/Transit are still required.

## 11. Pre-Release Checklist

- [ ] Specific **auth method** is chosen per workload, not just by cloud provider name.
- [ ] Optional SDKs are added only if the chosen Spring Vault API requires them; Javadoc matches the SDK generation.
- [ ] No mixing of AWS SDK v1/v2 or old/new Google IAM APIs from copying snippets across branches.
- [ ] Spring Boot / Spring Cloud BOMs and cloud SDK BOMs are compatible; dependency tree confirms runtime classpath.
- [ ] Vault auth mount, role, identity binding, region/project/namespace, and `serverId` are configured accurately.
- [ ] Credentials come from workload identity/metadata/ADC—never commit access keys, service account private keys, or root tokens to Git.
- [ ] TLS and CA trust are configured; HTTP timeouts, bounded retries, Vault HA, and metadata endpoints are tested.
- [ ] Reactive auth does not accidentally call synchronous SDKs on the event loop; session/token renewal or re-login is tested.
- [ ] Least-privilege Vault policies for KV/Transit/PKI and lease lifecycles are tested independently.
- [ ] Logs, metrics, and traces never record tokens, JWTs, secrets, or keys.

**Key takeaway:** **AWS IAM needs the SigV4-signing SDK; AWS EC2/GCP GCE/Azure MSI generally rely on metadata; GCP IAM needs the IAM Credentials SDK; Kubernetes/JWT/AppRole usually need no cloud SDK.** When writing Spring Vault 4.1 code, **follow the Javadoc signatures of the version you are building against**, then pick matching artifacts. Having the right SDK only solves obtaining identity proof; Vault roles, sessions, and policies decide whether the application accesses secrets safely.

### Official Documentation

1. [Spring Vault 4.1.2 – Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
2. [Spring Vault 4.1.2 – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
3. [Spring Vault 4.1 – AWS IAM options builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthenticationOptions.AwsIamAuthenticationOptionsBuilder.html)
4. [Spring Vault 4.1 – AwsIamAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsIamAuthentication.html)
5. [Spring Vault 4.1 – GCP IAM options builder Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthenticationOptions.GcpIamCredentialsAuthenticationOptionsBuilder.html)
6. [Spring Vault 4.1 – GcpIamCredentialsAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/GcpIamCredentialsAuthentication.html)
7. [Spring Vault 4.1 – AzureMsiAuthentication Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AzureMsiAuthentication.html)
8. [Spring Vault – Authentication package reference](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/package-summary.html)
9. [Spring Cloud Vault 5.1 – Authentication Methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
10. [Spring Cloud Vault – Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html)
11. [HashiCorp Vault – Authentication methods](https://developer.hashicorp.com/vault/docs/auth)
12. [AWS – IAM auth with Vault](https://developer.hashicorp.com/vault/docs/auth/aws)
13. [Google Cloud – IAM Credentials signJwt](https://cloud.google.com/iam/docs/reference/credentials/rest/v1/projects.serviceAccounts/signJwt)
14. [Kubernetes – ServiceAccount tokens](https://kubernetes.io/docs/concepts/configuration/secret/#serviceaccount-token-secrets)
