# IMDS and Options Supported by Client Version

When a Java application runs on EC2, an Azure VM, or Google Compute Engine, the **Instance Metadata Service (IMDS)** supplies information about the workload and, in some cases, identity proofs or short-lived credentials. Spring Vault can use this information to log in to HashiCorp Vault, receive a **Vault token**, and then access KV secrets, Transit encryption, or PKI within Vault policy limits.

A common mistake is treating all IMDS implementations as identical or configuring a property that **the Spring Vault/Spring Cloud Vault version in use does not yet support**. For example, AWS IMDSv2 requires obtaining a metadata session token before reading the EC2 identity document; meanwhile, AWS-IAM uses a signed STS request, Azure MSI retrieves VM info and an identity token, and GCP-GCE relies on an identity JWT from the metadata server. This lesson in the **Cloud Authentication** chapter covers the flow, client-version constraints, configuration, and testing.

## 1. Distinguishing IMDS, Cloud Identity, and Vault Token

These three items play different roles:

| Component | Issued By | Used For | Are They Interchangeable? |
| --- | --- | --- | --- |
| Instance metadata / identity proof | Cloud platform's metadata service | Proves the workload runs on a specific instance or VM | Not a Vault token |
| **AWS IMDSv2 session token** | IMDS running on EC2 | Allows the client to issue HTTP GET calls to the EC2 metadata server while the session is valid | Not used as a credential to call Vault |
| **Vault client token** | Vault after successful cloud authentication | Sent in `X-Vault-Token` to use KV, Transit, PKI, etc. per ACL policy | Not an IMDS token, IAM access key, or Azure/GCP identity token |

General flow:

```mermaid
sequenceDiagram
    participant App as Java / Spring Vault
    participant Meta as Cloud metadata / identity API
    participant Vault as HashiCorp Vault
    App->>Meta: Obtain workload identity proof
    Meta-->>App: Instance identity / cloud credential / JWT
    App->>Vault: POST /v1/auth/<mount>/login
    Vault->>Vault: Verify cloud identity and role binding
    Vault-->>App: Vault client token + TTL/policies
    App->>Vault: Use Vault token to call KV/Transit/PKI
    Vault-->>App: Data permitted by ACL
```

In AWS-IAM, the client does not necessarily fetch an identity document; it signs an `STS GetCallerIdentity` request using AWS credentials and sends the signed request data to Vault. Having the **AWS SDK fetch credentials from IMDS** is only one of several possible sources depending on the workload and credential provider.

IMDS is a service located in the cloud runtime environment. Calling the link-local address directly from a developer machine or a container not running on EC2/Azure VM is expected to fail and does not mean Vault is broken.

## 2. AWS IMDSv1 and IMDSv2: Differences in Protocol

On EC2, the IPv4 metadata address is typically `http://169.254.169.254` (an IPv6 endpoint can be used when the instance and network support it). The two versions differ in how they are accessed:

| Attribute | IMDSv1 | IMDSv2 |
| --- | --- | --- |
| Session initialization | None | `PUT /latest/api/token` with TTL |
| Reading metadata | Direct `GET` | `GET` with `X-aws-ec2-metadata-token` header |
| When instance sets `HttpTokens=required` | Rejected | Works with a valid token |
| Recommendation for new deployments | Avoid relying on it | Choose IMDSv2 and require tokens on EC2 |

IMDSv2 protocol example on EC2 (illustrating the exchange; **does not run outside EC2**):

```http
PUT /latest/api/token HTTP/1.1
Host: 169.254.169.254
X-aws-ec2-metadata-token-ttl-seconds: 120

HTTP/1.1 200 OK

<IMDS_SESSION_TOKEN>
```

```http
GET /latest/dynamic/instance-identity/pkcs7 HTTP/1.1
Host: 169.254.169.254
X-aws-ec2-metadata-token: <IMDS_SESSION_TOKEN>

HTTP/1.1 200 OK

<PKCS7_SIGNED_EC2_IDENTITY_DOCUMENT>
```

Strings inside `<...>` are placeholders only. In real applications, Spring Vault accesses metadata according to its configuration; avoid calling these URLs manually in application code when the library already supports them.

The IMDSv2 token TTL ranges from **1 second to 6 hours**, independent of the Vault login token TTL. Upon expiration, the client must request a new IMDS token. If EC2 enforces IMDSv2 while the client performs only an IMDSv1-style GET, metadata requests typically return `401 Unauthorized`; the cause lies in **the metadata retrieval step**, not in a Vault policy.

When deploying applications inside containers on EC2, also check network namespaces, firewalls, proxies, and the **metadata response hop limit**. Adjust the hop limit only when required by network topology and preserve least-privilege metadata access.

## 3. Which Spring Vault Version Supports IMDSv2?

**Spring Vault 3.2 and later** provide AWS-EC2 authentication options for both IMDSv1 and IMDSv2 via `AwsEc2AuthenticationOptions`. On versions earlier than 3.2, do not assume `AwsEc2Authentication` knows how to obtain an IMDSv2 session token.

Key APIs:

| API / Option | Spring Vault pre-3.2 | Spring Vault 3.2.x | Spring Vault 4.0.x | Spring Vault 4.1.x |
| --- | --- | --- | --- | --- |
| `AwsEc2Authentication` for EC2 signed identity | Yes | Yes | Yes | Yes |
| `AwsEc2AuthenticationOptions.builder().version(V2)` | No | Yes | Yes | Yes |
| `metadataTokenTtl(Duration)` | No | Yes | Yes | Yes |
| `metadataTokenRequestUri(URI)` | No | Yes | Yes | Yes |
| Constructor taking `RestOperations` | Yes | Yes | Yes (compatibility) | Present but deprecated |
| Constructor taking `RestClient` | No | No | Yes | Yes |
| Constructor taking `VaultClient` for AWS-EC2 | No | No | Not in 4.0 API | Available from 4.1 |

`InstanceMetadataServiceVersion` has two values, `V1` and `V2`; IMDS versions here are unrelated to **KV secrets engine v1/v2**. To avoid behavior shifts across library/BOM defaults, **explicitly configure `V2`** when the EC2 environment requires IMDSv2. Exact class names, builder methods, and constructors should be verified against the Javadoc of the **resolved dependency version**, as many online examples target 3.x while applications may run 4.x.

Example options configuration with Spring Vault **3.2+**:

```java
import java.time.Duration;
import org.springframework.vault.authentication.AwsEc2AuthenticationOptions;
import org.springframework.vault.authentication.AwsEc2AuthenticationOptions.InstanceMetadataServiceVersion;

AwsEc2AuthenticationOptions options = AwsEc2AuthenticationOptions.builder()
        .path("aws-ec2")              // Must match the auth mount in Vault
        .role("orders-ec2")           // Role bound to EC2 identity
        .version(InstanceMetadataServiceVersion.V2)
        .metadataTokenTtl(Duration.ofMinutes(2))
        .build();
```

Example client initialization by API branch (`vaultRestOperations` and `vaultClient` are already created in your Vault connection configuration):

```java
// Spring Vault 3.2.x: uses RestOperations.
ClientAuthentication auth32 = new AwsEc2Authentication(
        options, vaultRestOperations, new RestTemplate());

// Spring Vault 4.1.x: uses VaultClient + RestClient for IMDS.
ClientAuthentication auth41 = new AwsEc2Authentication(
        options, vaultClient, RestClient.create());
```

The two snippets above illustrate **two approaches for two version branches**; do not place both together in the same source file against two library versions. For 4.0.x, check the constructor taking `RestClient` for both Vault and metadata. `vaultRestOperations` must point to Vault's base URL; the HTTP client used for metadata sends requests to the IMDS address and must not reuse Vault's token interceptor. Configure finite timeouts for metadata requests, especially in environments where `169.254.169.254` may be unreachable.

**Spring Cloud Vault note:** `spring.cloud.vault.authentication: AWS_EC2` selects the authentication method at the Spring Cloud Vault level. Common properties like `aws-ec2.role`, `aws-ec2.aws-ec2-path`, `aws-ec2.identity-document`, and `aws-ec2.nonce` **are not equivalent** to the `version(V2)` builder API. Do not invent a property like `spring.cloud.vault.aws-ec2.imds-version` and assume every Spring Cloud Vault branch binds it. If your Spring Cloud Vault version does not expose this option, register a custom `ClientAuthentication` bean / version-supported config or upgrade the dependency appropriately.

## 4. Choosing AWS-EC2 or AWS-IAM?

Both log in to Vault using an AWS identity, yet **the proof sent to Vault differs**.

| Aspect | AWS-EC2 Auth | AWS-IAM Auth |
| --- | --- | --- |
| Authenticated subject | EC2 instance identity document (PKCS#7) and nonce | IAM principal via a SigV4-signed `STS GetCallerIdentity` request |
| IMDS dependency | Directly reads EC2 identity metadata | Indirectly if the credential provider fetches credentials from an EC2 instance profile |
| Typical environments | EC2 with auth roles bound to instance/AMI attributes | EC2 instance profiles, ECS task roles, Lambda execution roles, or matching credential providers |
| Spring Vault API | `AwsEc2Authentication`, `AwsEc2AuthenticationOptions` | `AwsIamAuthentication`, `AwsIamAuthenticationOptions` |
| Vault-side setup | Mount AWS EC2 auth and proper role bindings | Mount AWS IAM auth and proper ARN/principal bindings |

On **ECS and Lambda**, do not assume an EC2 identity document exists for `AwsEc2Authentication`. With `AwsIamAuthentication`, the SDK can obtain temporary credentials from the ECS task endpoint, runtime environment, or other sources. On EC2, the credential provider can contact IMDS to fetch IAM role credentials; in that case, the **AWS SDK and its version** govern how it communicates with IMDS.

When using AWS-IAM, also verify the AWS SDK dependency compatibility with your Spring Vault/Spring Cloud Vault version. Older Spring Vault 3.x/4.1 docs illustrated AWS SDK v1 (`com.amazonaws:aws-java-sdk-core`), while newer Spring Cloud Vault / Spring Vault branches use AWS SDK v2 (`software.amazon.awssdk:auth`). Configuring a class like `InstanceProfileCredentialsProvider` from an old example without the matching SDK on the classpath causes compile or runtime errors.

Furthermore, an AWS IAM role **does not automatically become a Vault policy**. The Vault server must have a matching auth role, bind the right principal, and attach least-privilege policies so `VaultTemplate` can reach the required secret paths.

## 5. IMDS on Azure and GCP: Same Idea, Different Protocols

| Platform | Spring Vault Method | Data Fetched from Environment | Key Notes |
| --- | --- | --- | --- |
| Azure VM / Managed Identity | `AzureMsiAuthentication`, `AzureMsiAuthenticationOptions` | VM metadata and managed identity OAuth2 token from Azure Instance Metadata Service | Vault role/identity must match; endpoint and request headers follow Azure's contract |
| Google Compute Engine | `GcpComputeAuthentication`, `GcpComputeAuthenticationOptions` | Signed identity JWT for the service account from the GCE metadata server | Token carries audience and identity bound per Vault role |
| GCP IAM | `GcpIamCredentialsAuthentication`, `GcpIamCredentialsAuthenticationOptions` | Credentials authorized to call the IAM Credentials `signJwt` API | Requires JWT signing permission and appropriate Google Cloud dependencies; flow need not start from GCE IMDS |
| Kubernetes | `KubernetesAuthentication` | ServiceAccount JWT mounted inside the pod | This is Kubernetes auth, not cloud IMDS |

**Azure:** `AzureMsiAuthenticationOptions` can accept environment metadata directly; if omitted, Spring Vault queries the Azure metadata endpoint. Azure has its own header requirements (such as `Metadata: true`) and token retrieval flow. Never copy AWS's `PUT /latest/api/token` mechanism to Azure.

**GCE:** the metadata server follows its own HTTP contract (e.g., the `Metadata-Flavor: Google` header). `GcpComputeAuthentication` obtains an instance identity JWT to log in to Vault; it does not use AWS PKCS#7 or IAM SigV4.

**GCP IAM:** accepts a JWT signed by the IAM Credentials API; it differs from fetching a JWT from Compute Engine metadata. In modern Spring Vault versions, `GcpIamCredentialsAuthentication` replaces the deprecated `GcpIamAuthentication`. For Google SDK credentials and OAuth2 lifecycles, check synchronous/reactive support in your exact client version.

Decision tree:

```text
Where is the application running?
|
+-- EC2, want instance-based binding        -> AWS-EC2 (check IMDSv2)
|
+-- EC2/ECS/Lambda, want IAM binding        -> AWS-IAM (SDK credential provider)
|
+-- Azure VM with managed identity          -> Azure MSI
|
+-- Google Compute Engine service account   -> GCP-GCE
|
+-- GCP with IAM signJwt permission         -> GCP-IAM Credentials
|
+-- Kubernetes pod with service account     -> Kubernetes auth
```

The final choice also depends on how roles and policies are structured in Vault. Never choose an auth method solely because a metadata endpoint happens to be reachable.

## 6. Checking Client Version Repeatably

In a Spring Boot / Spring Cloud Vault project, proceed step by step:

1. Identify the **actual resolved `spring-vault-core` version**, instead of only reading the Spring Boot version in configuration files.
2. Check whether the Spring Cloud Vault BOM/starter adds another authentication configuration layer or property constraints.
3. Open the Javadoc for the **exact minor version** of `AwsEc2AuthenticationOptions`, its builder, and `AwsEc2Authentication`; verify `version`, `metadataTokenTtl`, `metadataTokenRequestUri`, and `RestOperations`/`RestClient`/`VaultClient` constructors.
4. Cross-check the auth mount path, role, Spring Vault/Spring Cloud Vault, AWS SDK, and JDK the application runs on.
5. In a test EC2 environment, enforce `HttpTokens=required`; verify the client flow executes `PUT /latest/api/token` before reading the identity document and completing Vault login.
6. Verify the resulting policy with one allowed secret read and one forbidden path read.

Example with Maven or Gradle (run **in the learner's Java project**, not a requirement of this article):

```bash
# Maven: determine the actual version in the dependency graph
./mvnw dependency:tree -Dincludes=org.springframework.vault:spring-vault-core

# Gradle: inspect the dependency selected for runtime
./gradlew dependencyInsight --dependency spring-vault-core --configuration runtimeClasspath
```

Official documentation to reference:

- Spring Vault Authentication Methods: https://docs.spring.io/spring-vault/reference/vault/authentication.html
- Spring Vault Javadoc AwsEc2AuthenticationOptions: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsEc2AuthenticationOptions.html
- Builder Javadoc, including IMDS version and TTL: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AwsEc2AuthenticationOptions.AwsEc2AuthenticationOptionsBuilder.html
- Spring Cloud Vault Authentication: https://docs.spring.io/spring-cloud-vault/reference/authentication.html
- AWS IMDSv2 protocol: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html

The `reference/` URLs above generally point to the current release documentation; for projects on older releases, select the matching documentation version rather than blindly applying newer APIs.

## 7. Testing IMDSv2 Without Real EC2

To test the cloud authentication flow, a unit test that simply mocks `ClientAuthentication.login()` is insufficient: you need to observe **HTTP requests to the metadata server** and **login HTTP requests to Vault**. You can spin up two independent mock servers (WireMock or MockWebServer), each playing one role.

For AWS-EC2 IMDSv2, the three minimum steps to verify are:

```mermaid
sequenceDiagram
    participant Client as Spring Vault
    participant IMDS as Fake IMDS
    participant Vault as Fake Vault
    Client->>IMDS: PUT /latest/api/token (TTL header)
    IMDS-->>Client: 200, token-test-only
    Client->>IMDS: GET /latest/dynamic/instance-identity/pkcs7 (metadata token header)
    IMDS-->>Client: 200, fake PKCS#7 identity
    Client->>Vault: POST /v1/auth/aws-ec2/login (role, pkcs7, nonce)
    Vault-->>Client: 200, auth.client_token
```

Example **IMDS** fixture used in HTTP mocks:

```http
PUT /latest/api/token
X-aws-ec2-metadata-token-ttl-seconds: 120

HTTP/1.1 200 OK
Content-Type: text/plain

token-test-only
```

```http
GET /latest/dynamic/instance-identity/pkcs7
X-aws-ec2-metadata-token: token-test-only

HTTP/1.1 200 OK
Content-Type: text/plain

FAKE-PKCS7-FOR-HTTP-MOCK
```

Separate **Vault login** fixture example:

```http
POST /v1/auth/aws-ec2/login
Content-Type: application/json

{"role":"orders-ec2","pkcs7":"FAKE-PKCS7-FOR-HTTP-MOCK","nonce":"<GENERATED_NONCE>"}
```

```json
{
  "auth": {
    "client_token": "vault-token-for-test-only",
    "lease_duration": 300,
    "renewable": true,
    "policies": ["orders-read"]
  }
}
```

In the mock, verify `role`, the presence of `pkcs7`, and `nonce`; the default nonce is randomly generated so never hardcode its value. The `FAKE-...` values above **are not real PKCS#7 data or real tokens**; they fit stubbed HTTP contract tests, but cannot log in to a real Vault instance.

To redirect metadata requests to the fake server, use `identityDocumentUri(...)` and `metadataTokenRequestUri(...)` (available since Spring Vault 3.2) along with a separate HTTP client. For 4.1, inject the metadata `RestClient` into the corresponding constructor; for 3.2, use `RestOperations`. Point the Vault client to the second mock server.

Assertions to include:

| Scenario | Expectation |
| --- | --- |
| EC2 requires IMDSv2, client uses `V2` | PUT token request occurs; GET PKCS#7 includes token header; then POST login |
| IMDS token endpoint returns `401` or `403` | Fails at metadata step; does not misreport as a Vault ACL error |
| Metadata GET missing token or using expired token | Handles IMDS error cleanly; does not send empty proof to Vault |
| IMDS timeout / network unreachable | Authentication fails clearly; finite timeout, bounded retries |
| Vault login returns `403` | IMDS succeeded, yet Vault auth role/binding rejected login |
| Vault login succeeds but KV path is denied | Authentication succeeded; failure is in the Vault policy for the secret path |
| Re-running after restart | Verify nonce strategy and re-authentication under realistic conditions |

When testing against a real Vault test instance, create a dedicated auth mount and role, authenticate from a test workload, then call `VaultTemplate` to read a KV key, or test Transit encryption / PKI issuance if Vault policies permit. These tests complement HTTP mocks because only a real Vault server validates identity signatures, IAM principals, and policies.

## 8. Common Errors and How to Isolate Them

| Symptom | Most Likely Cause | Check First |
| --- | --- | --- |
| IMDS returns `401` on EC2 | EC2 enforces IMDSv2 while client performs v1 GET, or missing token | Configure `version(V2)`, HTTP PUT, and GET header |
| `404` on metadata URL | Wrong endpoint/path, or using AWS endpoint on Azure/GCP | Provider-specific URL, metadata token URI, identity document URI |
| Timeout at `169.254.169.254` | Running outside EC2, container/network blocking route, proxy, or hop limit | Runtime environment, no-proxy for link-local, network namespace |
| Metadata succeeds, Vault login `403` | Wrong auth mount/role, or role binding policy mismatch | `auth/<mount>/login`, role, Vault auth backend configuration |
| Vault login OK, KV read `403` | ACL policy missing path/capability | Vault token's policies, actual KV v1/v2 path |
| `NoSuchMethodError`/`NoClassDefFoundError` | Spring Vault/Spring Cloud Vault/AWS SDK version mismatch | Dependency tree and constructor/method signatures in Javadoc |
| AWS-EC2 login fails on app restart | Prior nonce was not preserved across restart | AWS-EC2 auth nonce behavior and re-authentication design |
| AWS-IAM fails even though EC2 IMDS works | STS signature, principal binding, credential provider, or IAM permissions | Selected IAM role, region/STS endpoint, Vault role |

Never log metadata session tokens, Vault client tokens, IAM credentials, identity JWTs, signed requests, or real PKCS#7 payloads. For monitoring, prefer authentication success/failure counts, error categories, IMDS/Vault latency, and Vault token renewal timestamps. Configure `LifecycleAwareSessionManager` appropriately to manage the Vault token lifecycle; **IMDS token TTL** and **Vault token TTL** are separate lifecycles.

Pay special attention to the AWS-EC2 auth nonce: **Trust On First Use** (TOFU) creates a nonce to support re-authentication, yet in the default flow the nonce lives only in memory. Application restarts lose the nonce and may require login policy intervention. Never disable nonces or switch to a static nonce merely to make a test pass; re-evaluate the auth role's trust model and workload operations instead.

## 9. Hands-On Exercise

A Spring Vault application runs on EC2 with `HttpTokens=required`; the team is upgrading from Spring Vault 3.1 to 3.2+ and wants to read KV v2 after AWS-EC2 login.

1. Describe why the older client can hit `401` directly at IMDS even when Vault is completely healthy.
2. Write `AwsEc2AuthenticationOptions` with role `orders-ec2`, `version(V2)`, and `metadataTokenTtl(Duration.ofMinutes(2))`.
3. Create two HTTP fixtures for `PUT /latest/api/token` and `GET /latest/dynamic/instance-identity/pkcs7`; verify the token header is sent only to IMDS.
4. Mock Vault login returning `auth.client_token`; use `VaultTemplate` to read KV v2 with the post-login token (optionally add an integration test against a test Vault instance).
5. Return `403` in turn at the metadata step, Vault login step, and KV read step; accurately classify which layer failed.
6. Check the constructor used against the resolved `spring-vault-core` version and document the corresponding configuration capability in Spring Cloud Vault.

**Completion criteria:** distinguish IMDSv1/IMDSv2, IMDS session tokens, and Vault tokens; select the right auth method per workload; clearly identify **which options appeared only starting in Spring Vault 3.2**; align API calls with the exact minor version; and test both success and layer-specific failure flows without real cloud credentials.
