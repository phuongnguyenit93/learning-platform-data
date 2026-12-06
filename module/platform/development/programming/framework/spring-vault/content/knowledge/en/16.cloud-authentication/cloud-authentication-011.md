# Role Options, Auth Path, and Additional SDKs

When deploying **Spring Vault** on AWS, Google Cloud, or Microsoft Azure, a Java application can authenticate to HashiCorp Vault using a **cloud-issued workload identity**. The app does not need to bundle a long-lived Vault token inside its image to call `VaultTemplate`. Instead, it proves the identity under which it runs on the cloud platform, Vault verifies that proof, and then Vault issues a policy-scoped **Vault client token**.

In the **Cloud Authentication** chapter, three option groups are easily confused: **role**, **auth path**, and **supporting SDKs/libraries**. They answer three distinct questions:

- **Role:** which workload is allowed to log in to Vault, and what permissions does the issued token carry?
- **Auth path:** to **which auth mount** in Vault does the app send its login request?
- **Additional SDKs:** through which mechanism does Java obtain and sign cloud identity proof?

This lesson explains how to choose and verify those three groups, from Vault configuration to the Spring application. Examples use KV v2 to verify login; the same client token can be authorized by Vault for Transit encryption, PKI, or other backends when matching policies are granted.

## 1. Understanding the Identity Layers Properly

A cloud login typically passes through three layers:

| Layer | Example | Function |
| --- | --- | --- |
| **Cloud identity / principal** | AWS IAM role attached to EC2/ECS/EKS; GCP service account; Azure managed identity | Proves the process is running under a valid cloud identity |
| **Vault auth role** | `order-api` under auth mount `aws-production` | Declares which identities may log in and the Vault token's policies/TTL |
| **Vault client token** | Token returned by Vault after login | Used in KV, Transit, and PKI calls via `VaultOperations` |

**A cloud IAM role and a Vault role are not the same entity.** An AWS IAM role has an ARN such as `arn:aws:iam::<account-id>:role/orders-workload`; a Vault role has a name like `order-api`. The Vault role holds rules binding the cloud principal to Vault token policies. Picking the right role name without configuring the identity binding will still fail login.

**Auth mount and Vault role are also independent.** Role `order-api` under `auth/aws-production/role/order-api` differs from a role of the same name under `auth/aws-development/role/order-api`. Setting `role=order-api` must be paired with the exact mount path.

```mermaid
flowchart LR
    W[Cloud Java workload] --> C[Cloud identity / SDK]
    C --> P[Identity proof<br/>signed request or JWT]
    P --> A[Vault auth mount<br/>auth/aws-production/login]
    R[Vault role<br/>order-api] --> A
    A --> T[Vault client token<br/>policy: order-kv-read]
    T --> V[VaultTemplate / VaultOperations]
    V --> K[KV v2]
    V --> X[Transit / PKI when authorized]
```

Note: an application can run on AWS yet log in via Kubernetes auth, or run in Kubernetes yet choose AWS IAM auth. The platform name alone does not dictate the auth method; choose the proof type the environment actually supplies and Vault is configured to verify.

## 2. Comparing Cloud Authentication Options

| Mechanism | Proof Sent to Vault | Where Commonly Used? | Key Prerequisites |
| --- | --- | --- | --- |
| **AWS IAM** | STS `GetCallerIdentity` request signed with AWS Signature V4 | EC2 instance profiles, ECS task roles, EKS workload IAM identities, apps with short-lived AWS credentials | Workload has a valid credential chain; Vault role binds the IAM principal |
| **AWS EC2** | EC2 instance identity document and signature, optionally with a nonce | EC2 when authenticating based on instance identity | Fits EC2 identities only; requires protecting metadata and configuring role/nonce |
| **GCP GCE** | Instance identity JWT from the metadata service | Compute Engine or supported GCP environments | Vault role binds project, zone, service account, or VM attributes supported by backend |
| **GCP IAM** | JWT signed using a GCP service account identity via the matching IAM API | Workloads authorized to use a GCP service account identity | JWT signing permissions, claims/audience, and GCP auth backend config must match |
| **Azure MSI / managed identity** | Azure managed identity token fetched from the environment's metadata endpoint | VMs, App Service, and Azure services supporting managed identity | Managed identity and Vault role must match subscription/resource group/service principal bindings |

Exact authentication enum names, properties, and methods directly supported by Spring Vault/Spring Cloud Vault **depend on the version**. Check the docs for your exact dependency rather than guessing config property names from Vault mechanism names. If native authentication does not support a needed cloud variant, build a proper `ClientAuthentication` component rather than putting static credentials into business services.

### Choosing a Mechanism by Workload

1. If running on AWS with an IAM role and able to sign STS requests: **AWS IAM** is usually convenient because it leverages platform-issued short-lived credentials.
2. If you must prove a specific EC2 instance and accept EC2 identity constraints: consider **AWS EC2**.
3. On Google Cloud, consider **GCP GCE** when instance identity metadata is available, or **GCP IAM** when a service account identity with proper JWT signing capability is required.
4. On Azure, prefer **managed identity** when the service supports it and Vault Azure auth is configured.
5. If the workload already has another identity mechanism like a Kubernetes service account/JWT, evaluate that auth method before adopting cloud auth to avoid unnecessary credential layers.

Never choose solely because an SDK happens to be in `build.gradle`. Verify that the auth method matches the real identity, scopes permissions, and handles token expiration.

## 3. Role: The Link Between Cloud Identity and Vault Policy

### 3.1. What a Vault Role Does

A Vault role is created by a **Vault administrator** under an auth mount. Depending on the mechanism, the role typically defines constraints such as:

- Which cloud principal is allowed to authenticate: AWS IAM principal ARN; GCP service account or VM/project; Azure resource/subscription and service principal.
- Which **policies** the issued Vault token receives—for example, read-only access to `kv/data/orders/runtime`.
- Token lifetime, renewability, usage limits, and additional backend-supported bindings.
- Mechanism-specific security parameters: IAM server ID header for AWS, nonce/identity binding for EC2, or claims/audience/resource conditions on other clouds.

Java code **only needs to know the Vault role name to log in**, not administrative rights to create or modify roles. If a workload receives overly broad token permissions, fix the Vault role/policy configuration; renaming the Java service does not narrow permissions.

### 3.2. Vault Role Example for AWS IAM

Suppose production has an AWS IAM role `orders-workload` in an AWS account, and the application should only read KV v2 secret `kv/orders/runtime`.

HCL policy `order-kv-read.hcl`:

```hcl
path "kv/data/orders/runtime" {
  capabilities = ["read"]
}
```

The Vault administrator runs **in a test or approved configuration environment**:

```bash
vault policy write order-kv-read order-kv-read.hcl

# Create an AWS auth mount named aws-production if it does not yet exist.
vault auth enable -path=aws-production aws

# Configure the AWS IAM role for the orders workload.
vault write auth/aws-production/role/order-api \
  auth_type=iam \
  bound_iam_principal_arn="arn:aws:iam::<account-id>:role/orders-workload" \
  token_policies="order-kv-read" \
  token_ttl="20m" \
  token_max_ttl="1h"
```

`<account-id>` is illustrative; replace it with the real account ID. Depending on deployment and AWS verification mode, admins also configure permissions/how Vault verifies the IAM principal, AWS endpoint/region parameters, and related security constraints. Do not treat this snippet as the entire production AWS auth deployment checklist.

Here:

- `orders-workload` is the workload's **AWS IAM role**.
- `order-api` is the **Vault auth role**; Spring Vault sends this name when logging in.
- `aws-production` is the **auth mount path**, not an AWS region name.
- `order-kv-read` is the **Vault policy** attached to the returned client token.

Never confuse `bound_iam_principal_arn` with the Vault role name. If a workload uses an STS assumed-role session, ensure Vault's ARN resolution and binding rules actually match the principal; never wildcard every role just to pass login checks.

### 3.3. Role Permissions and KV Behavior

With KV v2, the data-reading API uses system path `kv/data/orders/runtime`, so the Vault policy must grant `read` on that exact path. In Spring Vault's `opsForKeyValue("kv", KV_2)` API, the application passes logical path `orders/runtime`; the library handles KV v2 API structure.

The policy does not allow reading other secrets, editing Vault roles, or calling Transit or PKI. If the app needs Transit encryption or PKI, grant explicit policies for those specific operations and paths. That keeps workload identity cleanly decoupled from business authorization sets.

## 4. Auth Path: Where Vault Receives Login Requests

Vault allows mounting the same auth method type multiple times under distinct names. For example:

| Environment | Auth Mount | Login Endpoint | Vault Role |
| --- | --- | --- | --- |
| Development AWS | `aws-development` | `auth/aws-development/login` | `order-api` |
| Production AWS | `aws-production` | `auth/aws-production/login` | `order-api` |
| Production GCP | `gcp-production` | `auth/gcp-production/login` | `order-api` |
| Production Azure | `azure-production` | `auth/azure-production/login` | `order-api` |

Two roles sharing the same name under different mounts can have different policies, cloud principal bindings, and TTLs. Always check the **triplet** `authentication type + mount path + role`. Changing only the role while keeping the wrong auth path will not switch to the intended identity.

### Path Mapping Rules

- Vault API path: `auth/<mount-name>/login`.
- In Spring Cloud Vault properties like `aws-path`, `gcp-path`, or `azure-path`, enter the **mount name** such as `aws-production` without the `auth/` prefix or `/login` suffix.
- Never substitute the **KV mount** `kv` for the **authentication mount** `aws-production`. They serve separate purposes.
- If admins mounted the auth method at a custom name, the client must specify that custom name; defaults like `aws`/`gcp`/`azure` do not automatically redirect to the custom mount.

Verify using an administrative identity permitted to inspect mounts:

```bash
vault auth list
vault read auth/aws-production/role/order-api
```

`vault read auth/.../role/...` is an administrative/diagnostic operation, **not a required consumer step**. If a consumer gets `403` reading role configuration yet logs in fine, that can be completely expected under least privilege.

### Namespaces and Paths in Vault Enterprise

When using Vault Enterprise namespaces, the **namespace** is the context in which auth mounts and policies are resolved; it is not an arbitrary extension of `aws-path`. For example, mount `aws-production` can exist in multiple namespaces with different settings. Applications must send the right Vault namespace via the namespace/header mechanism supported by the client version, alongside the mount name within that namespace.

## 5. Spring Cloud Vault Configuration: AWS IAM Example

In the Spring ecosystem, **Spring Vault** provides `VaultOperations`/`VaultTemplate` and authentication implementations; **Spring Cloud Vault** helps configure clients and integrate with Spring Boot environments.

Example for a Java app running on AWS, receiving AWS credentials from the runtime via instance profile/task role/workload identity, with Vault role `order-api` under mount `aws-production`:

```yaml
spring:
  cloud:
    vault:
      uri: ${VAULT_URI}
      authentication: AWS_IAM
      aws-iam:
        role: order-api
        aws-path: aws-production

app:
  vault:
    kv-mount: kv
    secret-path: orders/runtime
```

`spring.cloud.vault.aws-iam.role` and `spring.cloud.vault.aws-iam.aws-path` illustrate properties for Spring Cloud Vault AWS IAM support; for any specific version, confirm exact property names in that version's metadata/configuration reference. `VAULT_URI` should use HTTPS with a properly configured TLS trust chain. If the app uses Vault as a Spring Config Data source, configure bootstrap/import matching your Spring Boot/Spring Cloud version (e.g., `spring.config.import`); that choice is independent of AWS IAM role selection.

At runtime:

1. Spring Vault requires a **valid AWS credential provider** from the workload environment.
2. The authentication component constructs a **signed STS `GetCallerIdentity` request** per AWS IAM rules.
3. The request is sent to Vault's login endpoint at `auth/aws-production/login` with Vault role `order-api`.
4. Vault verifies the proof and the role's principal binding, then returns a client token per `token_policies`.
5. `VaultTemplate`/`VaultOperations` uses that token for KV, Transit, or PKI operations permitted by policy.

At this stage, no long-lived `VAULT_TOKEN` needs to live in app configuration. Avoid static `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` values in source; prefer workload-attached temporary AWS credentials, reliable credential provider chains, and least-privilege IAM policies.

### Example Business Service Using VaultOperations

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrderRuntimeSettings {

    private final VaultKeyValueOperations kv;

    public OrderRuntimeSettings(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public String requireRegion() {
        VaultResponse response = kv.get("orders/runtime");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault configuration unavailable");
        }
        Object region = response.getData().get("region");
        if (!(region instanceof String) || ((String) region).isBlank()) {
            throw new IllegalStateException("Vault region configuration invalid");
        }
        return (String) region;
    }
}
```

The service neither handles AWS credentials directly, calls STS, nor creates a Vault client per request. It simply injects `VaultOperations` configured by Spring with the selected auth method. That boundary holds even if the workload later moves to GCP or Azure.

## 6. Switching Clouds or Auth Paths While Keeping Business Code Intact

Configuration management aims to keep input property names stable across environments while changing only the authentication-specific values. The table below **illustrates the configuration groups to verify**:

| Method | Config Selector | Role to Match | Path to Match | Proof to Obtain |
| --- | --- | --- | --- | --- |
| AWS IAM | `AWS_IAM` | Vault AWS IAM role | AWS auth mount | AWS credentials to sign STS request |
| AWS EC2 | `AWS_EC2` | Vault AWS EC2 role | AWS auth mount | EC2 instance identity metadata |
| GCP GCE | GCP GCE auth (if supported by client version) | Vault GCP GCE role | GCP auth mount | GCE instance identity JWT |
| GCP IAM | GCP IAM auth (if supported by client version) | Vault GCP IAM role | GCP auth mount | Signed JWT for matching service account |
| Azure MSI | Azure managed identity auth (if supported by client version) | Vault Azure role | Azure auth mount | Workload managed identity token |

**Azure MSI example:** the cloud identity attached to the VM/App Service must satisfy the Vault Azure role's conditions. The managed identity token must target the resource/audience expected by Vault Azure auth. An Azure role can bind subscription, resource group, or principal; setting the right `role` when the identity mismatches bindings still leads to login denial.

**GCP example:** GCE identity JWTs and IAM-signed JWTs are two distinct proofs. A GCP service account may exist in both cases, yet the signing mechanism and fields Vault inspects differ. Never swap enums, issuers, or token audiences just because both are on GCP. Ensure Vault's GCP auth backend and IAM Credentials API permissions are configured.

**AWS EC2 example:** when choosing EC2 auth, the library fetches the instance identity document from the metadata service; this differs from AWS IAM auth signing `GetCallerIdentity`. A workload not running on an eligible EC2 instance or blocked from metadata by policy cannot generate a valid EC2 identity document.

On a cloud with multiple environments, you can use **one auth mount with multiple Vault roles** or **separate auth mounts**. Choose based on administrative boundaries, policy control, and operability; never treat distinct path names as a security control by themselves. Every mount/role still needs explicit principal bindings and policies.

## 7. Additional SDKs: What Is Needed and When?

Cloud auth mechanisms have two jobs to complete:

1. **Obtain cloud identity proof:** credentials, metadata tokens, or signatures from the environment.
2. **Log in to Vault and manage sessions:** send requests to the right auth mount, obtain a Vault token, and use it in `VaultOperations`.

Spring Vault handles the Vault side; **obtaining/signing cloud proof** may require specialized libraries, modules, or SDKs depending on the mechanism and version. There is no single universal "cloud auth SDK" covering AWS, GCP, and Azure.

| Case | What May Need to Be Added | How to Decide |
| --- | --- | --- |
| AWS IAM | AWS credential provider and AWS Signature V4 signing for STS; corresponding AWS SDK dependency depending on version | Check the chosen Spring Vault auth documentation and runtime dependencies |
| AWS EC2 | Ability to call the instance metadata endpoint and handle instance identity documents | Check EC2 environment, IMDSv2/security settings, and client support |
| GCP GCE | Client fetching JWTs from metadata server; may require Google auth libraries | Check GCE runtime and the Spring Vault module in use |
| GCP IAM | Ability to sign JWTs for a service account; sometimes requires IAM Credentials API / Google auth SDK | Check `signJwt` permissions, APIs, and integration version |
| Azure MSI | Managed identity token client / IMDS requests; may require Azure identity SDK for custom integrations | Check runtime MSI support and Spring Vault auth implementation |

### Gradle Dependency Illustration

When integrating via **Spring Cloud Vault**, the baseline dependency is usually the Vault Config starter:

```groovy
dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-vault-config")

    // Add SDKs only as needed for the chosen mechanism and exact version guide.
    // For example, if writing custom credential / JWT / token retrieval:
    // implementation("software.amazon.awssdk:sts")
    // implementation("com.google.auth:google-auth-library-oauth2-http")
    // implementation("com.azure:azure-identity")
}
```

These are **examples of libraries useful when integrating cloud APIs yourself**, not a mandatory dependency list for Spring Cloud Vault to support all three clouds. For AWS IAM, Spring Vault's implementation may use a different AWS SDK version than one added manually by the app; adding `software.amazon.awssdk:sts` does not automatically replace the signer Spring Vault uses. Manage Spring Cloud versions through a BOM compatible with Spring Boot.

A practical dependency verification workflow:

1. Identify the exact **Spring Vault / Spring Cloud Vault version** the project uses.
2. Confirm whether the native auth method supports your workload's mode and credential retrieval mechanism.
3. Read the matching dependency documentation and inspect the runtime classpath: missing signers/SDKs fail immediately when building the auth client or at login time.
4. Add SDKs or a custom `ClientAuthentication` only for missing pieces—do not replace the entire `VaultOperations` pipeline.
5. Rely on the runtime's default credential provider chain/managed identity; customize only with clear justification and test coverage.

With **plain Spring Vault**, the application wires `VaultEndpoint`, `RestOperations`/request factory, `ClientAuthentication`, and `VaultTemplate` or session manager itself. When writing custom authentication, avoid signing and minting tokens inside controllers/business services; encapsulate login in a dedicated bean that can be tested and observed independently.

## 8. Protecting Cloud Proof and Managing Tokens

Even though cloud auth reduces reliance on static passwords, **cloud proof and Vault tokens remain sensitive**:

- **AWS IAM:** signed STS requests carry authentication material; never log full signed requests, authorization headers, or credentials. Restrict access to EC2/ECS/EKS metadata and configure least-privilege IAM roles.
- **AWS EC2:** instance identity documents/nonces should only come from the trusted metadata service; account for metadata SSRF risks and backend binding/replay controls.
- **GCP:** metadata identity tokens or signed JWTs can be abused within their TTL; protect tokens, audiences, and service account IAM permissions.
- **Azure:** managed identity tokens must have valid resource/audience values; restrict access to the managed identity endpoint and avoid sharing identities across apps.
- **Vault tokens:** have separate TTLs/renewal/revocation. Issued tokens serve KV/Transit/PKI; keep them out of logs, traces, and HTTP error responses. Roles and auth mounts must choose TTLs matching application lifecycles.

A single `VaultTemplate` bean can be reused across many requests, yet that **does not guarantee** tokens will be renewed or re-authenticated automatically. Spring Vault and its session manager must be configured compatibly with the cloud auth method and proof regeneration capability. Tokens can be revoked before TTL expiration; applications must handle errors cleanly and support re-authentication.

**Non-negotiable boundaries:** cloud/IAM permissions determine which workload can generate proof; the Vault role determines which proof is accepted to issue a token; the Vault policy determines which resources that token can read/write. Test all three boundaries thoroughly.

## 9. Diagnosing Role, Auth Path, and SDK Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Vault login returns `404` | Wrong auth mount name, backend not mounted, wrong API path | Check mount name and `auth/<mount>/login` endpoint; avoid prepending `auth/` twice |
| Login returns `400` or `403` | Vault role missing, principal mismatch, invalid/insufficient proof, role binding rejected | Check auth method, Vault role, principal ARN/claims, backend restrictions |
| AWS IAM fails to sign STS request | Missing AWS credentials, wrong credential chain, SDK error, or STS endpoint/region | Check runtime identity, SDK signer, AWS region, and network |
| AWS EC2 metadata unreachable | Not running on eligible EC2, metadata blocked, misconfigured IMDS | Check instance/IMDS policy and metadata networking |
| GCP login JWT error | Invalid audience/issuer/signature or unbound service account | Check GCP auth type, claims, IAM Credentials API, and Vault role |
| Azure login identity error | Managed identity not enabled, wrong identity selected, or wrong resource/audience | Check token source, managed identity principal, and Vault role |
| App throws `ClassNotFoundException`/`NoClassDefFoundError` | Missing runtime dependency or SDK version mismatch | Check dependency tree/BOM for your exact Spring Vault version |
| Login succeeds, yet KV returns `403` | Vault token lacks permission on `kv/data/...` | Inspect `token_policies` and exact KV v2 path |
| Runs fine, then fails later | Token expired/revoked; auth client failed to refresh credentials or re-auth | Check token TTL, session manager, and cloud credential rotation |
| Works in dev, fails in production | Auth path, namespace, cloud account/project, role, or metadata differs by environment | Compare per-environment config; avoid hard-coded defaults |

When logging, record only **non-sensitive** auth types, role/mount names, and error codes. Even role names or paths can disclose system topology, so confine them to appropriate internal log channels. Never log access keys, metadata JWTs, signed STS requests, client tokens, or secret values.

Never retry `403` policy errors indefinitely. For transient network or cloud service errors, retries must use timeouts, max attempt caps, and backoff; unthrottled login retries can also mint excessive Vault tokens.

## 10. Hands-On Exercise: Switching Mounts and Catching Misconfigurations

This exercise uses an isolated Vault and an AWS workload with a valid IAM role. Cloud role setup should happen in a test environment; never test with production root tokens or credentials.

1. Create policy `order-kv-read` allowing read-only access to `kv/data/orders/runtime`; create test secret `orders/runtime` in KV v2 mount `kv`.
2. Enable AWS auth at mount `aws-development` and configure Vault role `order-api` bound to the workload's exact AWS IAM principal.
3. Configure Spring Cloud Vault with `authentication: AWS_IAM`, `role: order-api`, and `aws-path: aws-development`; verify the Java service reads the test secret.
4. Change **only `aws-path`** to a nonexistent mount. Observe the login error and confirm the cause is the auth path rather than the KV path.
5. Restore the right auth path, then change `role` to a nonexistent role. Observe the role error; do not arbitrarily edit Vault policies just to make a test pass.
6. Add a valid role bound to a different AWS principal. Verify Vault does not issue a token to the current workload.
7. Restore the right role, then remove KV read permission from the test policy. Login may succeed, while the KV operation must be denied.
8. Confirm logs contain no signed STS payloads or tokens; verify the app does not create a new `VaultTemplate` per request.

For GCP and Azure, run the equivalent test suite: separate **cloud identity failures**, **Vault role binding failures**, **auth mount failures**, and **Vault policy failures** into distinct cases. The expected result is an application restricted strictly to its declared role/policy—not every login succeeding blindly.

### Recommended Automated Tests

- **Unit tests:** mock `VaultOperations` to confirm business code handles missing or denied KV data without leaking secrets.
- **Configuration tests:** verify auth method, role, and mount bind properly from properties; switching dev/prod profiles never carries over the wrong role/path.
- **Integration tests:** use a test Vault with explicit auth mounts and roles; test login, policy denial, and re-authentication paths. Cloud signature/metadata testing requires suitable test credentials or environments; pure mocks do not prove Vault verified a real principal.
- **Operational tests:** verify short-lived credential refresh, Vault token expiration/revocation handling, proper TLS/timeouts, and complete runtime dependencies.

## 11. Pre-Operations Checklist

- Clearly identify the **cloud principal**, **Vault auth role**, **Vault auth mount path**, and **Vault policy** for each workload.
- Confirm the authentication mode is genuinely supported by your **Spring Vault/Spring Cloud Vault version**.
- Verify every environment has the right mount/role/namespace; supply paths in the exact property format expected, avoiding confusion between `auth/`, `/login`, and KV mounts.
- Bind Vault roles to specific cloud identities; enforce least privilege and appropriate TTLs for client tokens.
- Use the workload's credential provider chain or managed identity; minimize static credentials and restrict metadata access.
- Add only the SDKs required by your version and mechanism; lock versions via dependency management and verify the runtime classpath.
- Keep signed requests, JWTs, and Vault tokens out of logs, metrics, and traces; enforce TLS and control outbound endpoints.
- Test login, KV reads, policy denials, wrong roles, wrong auth paths, SDK failures, and re-auth lifecycles; verify Transit/PKI permissions separately if used.

**Remember:** `role` chooses the rules for **who gets a Vault token and what rights it carries**; `auth path` chooses **where Vault processes login**; the right SDK lets the app **prove its cloud identity**. Configuring all three accurately allows `VaultTemplate` to access HashiCorp Vault reliably, with least privilege and clear operability.
