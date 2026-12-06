# Checking Cloud Environment Permissions and Vault Policies Separately

In **SPRING_VAULT**, a Java application can authenticate to HashiCorp Vault using a workload identity on AWS, Azure, or Google Cloud, and then use `VaultTemplate` to read KV secrets, call Transit encryption, or request certificates from PKI. When a request fails with `403`, the first thing to verify is **which layer denied the operation**: the cloud environment, the Vault authentication backend, or Vault's resource access policy.

This lesson belongs to the **Cloud Authentication** chapter. Its goal is to establish a workflow for checking **cloud IAM/identity permissions and Vault ACL policies independently**, reading error signals accurately, configuring least privilege, and verifying real permissions through controlled operations. Distinguish three elements carefully: the cloud identity the workload uses, the identity bindings inside the **Vault auth role**, and the **Vault policy** attached to the post-login token.

## 1. Three Checkpoints and Two Authorization Systems

A Spring Vault request using cloud authentication typically passes through this sequence:

```mermaid
flowchart TD
    W[Java workload / Spring Vault] --> C[Obtain identity and proof from cloud runtime]
    C -->|Valid credentials / JWT / signed request| A[Vault auth mount: aws / azure / gcp]
    C -->|Missing signing permission, identity, or metadata| E1[Cloud credential / IAM failure]
    A -->|Auth role rejects principal| E2[Vault login rejected]
    A -->|Accepted| T[Vault token with token policies]
    T --> R[VaultTemplate calls KV / Transit / PKI]
    R --> P{Vault policy allows path + capability?}
    P -->|Yes| OK[Vault executes operation]
    P -->|No| E3[Vault ACL: 403 permission denied]
```

**Cloud IAM** determines who the workload is and what it can do with **cloud** resources/APIs. Some Vault auth mechanisms also require specific cloud permissions to produce identity proof, such as signing a JWT via Google IAM. A **Vault auth role** maps valid cloud proof to a Vault-configured role, checking principals, projects, accounts, subscriptions, or environment bindings. A **Vault ACL policy** decides what operations a Vault token can execute on secrets engine paths.

| Layer | Where Managed | Question to Answer | Allowed Example | Denied Example |
| --- | --- | --- | --- | --- |
| **Cloud identity / IAM** | AWS IAM/STS, Azure identity/RBAC, Google Cloud IAM | Which principal is the workload? Can it fetch or sign identity proof? | Workload uses properly assigned role/managed identity | No identity, lacks `iam.serviceAccounts.signJwt`, metadata service failure |
| **Vault authentication role** | Vault auth method at `auth/<mount>/` | Is this principal allowed to log in under the defined Vault role? | AWS role ARN matches bound principal | Wrong Vault role name, principal outside binding, audience mismatch |
| **Vault token policy** | Vault ACL/policy engine | Does the post-login token hold `read`, `list`, `update`, etc. on the **exact API path**? | `read` on `secret/data/apps/orders` | Token only reads KV yet calls `transit/encrypt/orders` |
| **Secret engine / resource state** | KV, Transit, PKI, service backends | Does the path exist, is the engine enabled, and is the lease/key/cert valid? | KV v2 mounted and secret exists | Wrong KV mount, missing Transit key, expired certificate |

These layers complement each other yet **never replace one another**. An IAM role with S3 read permission **does not automatically** grant KV read permission in Vault. Conversely, a Vault `read` policy for KV **grants no** S3 read permission. Successful cloud authentication also **does not prove** every Vault operation is allowed.

## 2. Trust Boundaries: Cloud Principal, Vault Role, and Vault Token

Suppose `orders-service` runs with AWS IAM role `arn:aws:iam::111122223333:role/orders-vault-login`. The client uses cloud credentials to prove identity to Vault; the `aws` auth backend verifies the request and compares it against bindings on a Vault role named `orders-service`. If login is allowed, Vault issues a token carrying policy `orders-kv-reader`. That policy—and only that policy—permits reading `secret/data/apps/orders`.

Three uses of the word "role" are easily confused:

1. **AWS IAM role** identifies the workload inside AWS and constrains its cloud operations.
2. **Vault auth role** (e.g., `auth/aws/role/orders-service`) specifies which cloud principals may log in and which policies/token settings are issued.
3. **Vault ACL policy** (e.g., `orders-kv-reader`) defines capabilities per Vault API path.

Giving all three objects the same name can help human tracking, yet matching names **create no permission link**; always verify actual bindings, token policies, and paths.

### Distinguishing Workload Permissions from Vault Server Permissions

In some mechanisms, the Vault server also needs its **own cloud identity/permissions to verify proof** or look up metadata. For example, the AWS EC2 backend may need to query APIs to verify instance details; Azure/GCP backends may need cloud API access depending on configuration. Those permissions belong to the **Vault server or verifier plugin**, not to the Java application's KV read permissions.

Therefore, when cloud auth fails, identify **which principal called the denied cloud API**: the workload fetching/signing an assertion, or the Vault server verifying identity. Adding IAM policies to the workload will not fix a Vault verifier permission failure; granting admin permissions to the Vault server will not compensate for a misconfigured workload identity either.

## 3. AWS Case: IAM Auth and EC2 Auth

Spring Vault or Spring Cloud Vault can use different AWS mechanisms. Two common types of Vault's AWS auth backend are **IAM** and **EC2**:

| Checkpoint | AWS IAM Auth | AWS EC2 Auth |
| --- | --- | --- |
| Login proof | AWS STS `GetCallerIdentity` request signed with the workload's AWS credentials | EC2 instance identity document with EC2 signature proof |
| Identity verified | IAM principal/role and constraints in the Vault auth role | EC2 instance and instance/AMI/VPC/subnet/role constraints |
| Application credential source | Matching credential chain such as runtime IAM role (EC2/ECS/EKS) or other temporary issuance | Instance identity data via the EC2 environment |
| Cloud permission check | Permission to obtain/assume valid credentials if required by workload setup | Instance metadata access and Vault-side EC2 lookup/verification ability |
| KV/Transit/PKI authorization | Still governed by Vault token policies | Still governed by Vault token policies |

**An easily misunderstood AWS detail:** `sts:GetCallerIdentity` identifies the caller, and AWS does not require an explicit IAM `Allow` policy for this API; even with an explicit deny, the API can still return identity info. Therefore, never conclude "AWS IAM auth failed because `Allow sts:GetCallerIdentity` is missing" simply from not seeing it in an IAM policy. Check credential validity, signature, endpoint/region, auth role config, networking, and backend permissions.

For workloads running on EKS with IRSA or newer platform identity mechanisms, check trust relationships, ServiceAccount bindings, the credential provider chain, and the actual resolved principal. A Pod assigned the wrong role can obtain **completely valid** AWS credentials yet still be rejected by Vault because its role ARN is not in the bound principals.

### Practice 1: Inspect the AWS Principal at the Actual Runtime

Run inside the container/Pod/VM running the application (in a test environment or via an approved diagnostic mechanism):

```bash
aws sts get-caller-identity --query '{Account:Account,Arn:Arn,UserId:UserId}'
```

Hypothetical output:

```json
{
  "Account": "111122223333",
  "Arn": "arn:aws:sts::111122223333:assumed-role/orders-vault-login/session-abc",
  "UserId": "AROATESTEXAMPLE:session-abc"
}
```

This proves which principal the workload is using; it **does not prove** Vault login succeeds. An `assumed-role` session ARN can differ from the IAM role ARN `arn:aws:iam::...:role/...` bound in Vault. Understand the AWS auth backend's principal normalization/matching behavior rather than doing arbitrary string comparisons. If the output shows an unexpected role, fix cloud workload identity/bindings before inspecting Vault policies.

### Practice 2: Configure Vault Policy for the Exact KV v2 API Path

Suppose Vault mounts **KV v2** at `secret/` and the application only needs to read `apps/orders`. A Vault HCL policy could be:

```hcl
# orders-kv-reader.hcl
path "secret/data/apps/orders" {
  capabilities = ["read"]
}
```

A Vault operator with policy admin privileges applies the policy and creates the Vault AWS IAM auth role (for example, in a lab environment with a fictional AWS account):

```bash
vault policy write orders-kv-reader orders-kv-reader.hcl
vault write auth/aws/role/orders-service auth_type=iam bound_iam_principal_arn=arn:aws:iam::111122223333:role/orders-vault-login token_policies=orders-kv-reader token_ttl=15m
```

Prerequisites: the `aws` backend is enabled/configured at `auth/aws/` and the operator holds backend/policy admin permissions. The command uses an illustrative role ARN and does not directly grant permissions in AWS. IAM ARN bindings, unique-ID verification options, and metadata lookup permissions must be evaluated for your exact Vault version/configuration.

**Why is the path `secret/data/apps/orders`?** KV v2 uses the `data` API endpoint to read/write secret contents, whereas Java code passes mount `secret` and logical path `apps/orders`. Granting permissions at `secret/apps/orders` out of KV v1 habit normally fails for KV v2. If listing keys is needed, grant `list` on the corresponding `secret/metadata/...` endpoint; never add `list`/`create`/`update` when the app only needs to read a single secret.

### Practice 3: Java Client Reading Secrets with Spring Vault

The example below assumes the Spring Vault client authenticates via cloud auth and `VaultOperations` is configured:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersConfigReader {
    private final VaultOperations vault;

    public OrdersConfigReader(VaultOperations vault) {
        this.vault = vault;
    }

    public String readServiceEndpoint() {
        VaultResponse response = vault
            .opsForKeyValue("secret", KeyValueBackend.KV_2)
            .get("apps/orders");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required Vault secret not found");
        }

        Object endpoint = response.getData().get("serviceEndpoint");
        if (!(endpoint instanceof String value) || value.isBlank()) {
            throw new IllegalStateException("Required field is missing");
        }
        return value;
    }
}
```

The service depends on `VaultOperations` without embedding cloud access keys or Vault tokens in Java code. Spring Vault's job here is targeting the right KV v2 endpoint and supplying the session manager's token; Vault enforces the `read` capability. Never log secret values just to prove the policy works.

When using **Spring Cloud Vault** with an AWS IAM mechanism supported by your version, configuration may look like:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: AWS_IAM
      aws-iam:
        role: orders-service
```

The example assumes the starter and valid truststore/TLS are configured. Spring Cloud Vault locates AWS credentials using the integrated client mechanism; it **does not** grant cloud permissions through this YAML and **does not** auto-create Vault auth roles. Mount, region, STS endpoint, and other settings depend on library version, deployment environment, and Vault backend; verify version-specific documentation.

## 4. Azure Case: Managed Identity, Azure RBAC, and Vault Policy

Azure Managed Identity provides a workload identity without embedding static client secrets. In Vault's Azure auth model, the workload obtains a token/identity proof from Azure's identity endpoint as required by the auth method; Vault checks it against bindings on the Azure auth role, such as subscription, resource group, or specific identity.

Separate these checks:

1. **Is a Managed Identity assigned to the workload?** For user-assigned identities, did the client select the right identity/ID? Does the identity endpoint return a valid token?
2. **Is Azure RBAC on the identity** needed for a separate Azure operation? Permissions to read Azure Key Vault, Storage, VMs, etc. apply only to those Azure resources.
3. **Does the Vault Azure auth role** admit this identity/subscription/resource group? Does the Vault server have sufficient permissions/conditions to verify the identity per deployed backend?
4. **Does the Vault token policy** hold capabilities on `secret/data/...`, `transit/...`, or `pki/...`?

For example, a managed identity with `Reader` on an Azure resource group can still be rejected by Vault at login if role bindings do not match; an identity that logs in successfully can still receive Vault `403` when reading KV if the token lacks `read`. Never try fixing a Vault `403` by granting `Owner`/`Contributor` on the Azure subscription, because the two authorization systems are independent.

When checking, distinguish the Azure token used to **authenticate to Vault** from the token **Vault** issues after login. They have different issuers, audiences, TTLs, and permission models. Never treat a Microsoft Entra ID access token as a Vault token to call Vault KV endpoints directly.

## 5. Google Cloud Case: GCP IAM and GCE Auth

Two common GCP authentication methods are **GCP IAM auth** and **GCE auth**:

| Mechanism | Cloud Proof | Cloud IAM/Identity Check | Vault-Side Check |
| --- | --- | --- | --- |
| **GCP IAM auth** | JWT signed on behalf of a service account via a backend-supported mechanism | Signing principal must hold `iam.serviceAccounts.signJwt` on the target service account if using the IAM Credentials API; valid credential/workload identity | Does the Vault IAM role accept the JWT's service account/claims and attach the right policies? |
| **GCE auth** | Instance identity token/metadata from Compute Engine | VM/service account properly attached, metadata identity available, runtime meets token retrieval conditions | Does the Vault GCE role match project, service account, zone/instance group, and declared bindings? |

With GCP IAM auth, never grant `Owner` just to sign JWTs. When using the IAM Credentials API, grant exact `iam.serviceAccounts.signJwt` on the **matching service account**, typically via a built-in role containing it or a minimal custom role. Who can sign on behalf of an identity is sensitive: signing for another service account expands impersonation risk.

With GCE auth, a VM reaching the metadata endpoint does not imply the Vault role allows that VM to log in. Furthermore, the Vault token issued after login does not give the service account extra permissions on GCS, BigQuery, or Cloud KMS. Conversely, GCP IAM permissions on those services do not open Vault KV policies.

If using Workload Identity Federation, distinguish the federated credential source, mapped service account identity, and final token/JWT accepted by the Vault backend. Verify the **actual identity at runtime** rather than inferring from project names or Kubernetes namespaces.

## 6. Checking Layer by Layer in a Repeatable Order

Each step should have clear ownership: the **cloud/deployment operator** checks workload identity; the **Vault auth administrator** checks auth mounts and role bindings; the **Vault policy administrator** checks ACLs; the **application developer** checks actual Spring Vault paths and operations.

```mermaid
flowchart TD
    A[Spring Vault request fails] --> B{Has cloud credentials/proof?}
    B -->|No| C[Check workload identity, mounts, metadata, cloud IAM]
    B -->|Yes| D{Vault login succeeds?}
    D -->|No| E[Check auth path, role binding, claims, verifier, and TLS]
    D -->|Yes| F{Token has policy/path capability?}
    F -->|No| G[Check token_policies and Vault ACL]
    F -->|Yes| H{Secret engine/path/operation valid?}
    H -->|No| I[Check mount, KV version, Transit key, PKI]
    H -->|Yes| J[Check app mapping, network, resource state]
```

### Step 1 — Verify the Cloud Identity of the **Exact Process**

Never check from a laptop and assume a Pod or VM uses the same identity. On AWS, run `aws sts get-caller-identity` inside the test runtime. On Azure/GCP, use the appropriate identity/metadata API or SDK to **verify subject, client ID/service account, and project/subscription**, without printing access tokens/JWTs to the console. If the runtime cannot obtain an identity, fix cloud provisioning or cloud IAM first.

### Step 2 — Verify Login to the **Exact Vault Auth Mount**

Vault role name, auth mount, and identity bindings must match; for example, `auth/aws/` differs from `auth/aws-prod/`. Check Vault endpoint, TLS trust chain, namespace (if using Vault Enterprise), IAM principal/claims/audience, and role constraints. Inspect login outcomes at the level of **success/failure, policy names, and TTL**, without logging raw Vault tokens. If the backend fails querying cloud APIs, investigate the verifier's own identity/permissions.

### Step 3 — Inspect the Token and Capabilities After Login

From a **validly issued test Vault token**, inspect attached policies and capabilities on specific API paths:

```bash
vault token lookup
vault token capabilities secret/data/apps/orders
vault token capabilities transit/encrypt/orders
vault token capabilities pki/issue/orders
```

Run in a lab environment with a minimally scoped test token; `lookup` can show **token metadata**, so avoid pasting full output into public logs. `capabilities` checks the exact token used by the CLI; if the app uses a different token, those results do not apply to the app. Check the policy names attached to the token; changing a role binding does not automatically revoke previously issued tokens. Updating a Vault policy document can affect active tokens referencing that policy.

### Step 4 — Match Operations Against **Real** Secret Engine Paths

| Spring Vault / Purpose | Sample Vault API Path | Typically Required Capability |
| --- | --- | --- |
| KV v2 read `apps/orders` from mount `secret` | `secret/data/apps/orders` | `read` |
| KV v2 list keys under `apps/` | `secret/metadata/apps` | `list` |
| Transit encrypt using key `orders` | `transit/encrypt/orders` | `update` |
| Transit decrypt using key `orders` | `transit/decrypt/orders` | `update` |
| PKI issue certificate with role `orders` | `pki/issue/orders` | `update` |

These are **sample paths** for fictional mounts/roles. Actual policies depend on the engine, API endpoint, and method called. With Transit, callers that only encrypt normally **do not need** decrypt permission. With PKI, `issue` is powerful; restrict PKI roles, domains, TTLs, and issuance rules in Vault. Never use `path "*" { capabilities = ["sudo", ...] }` to "quick-fix" app errors.

## 7. Four Different 403 Scenarios

| Symptom | Layer States | Conclusion | Action |
| --- | --- | --- | --- |
| Workload lacks cloud identity or cannot sign assertion | **Cloud credential/IAM FAIL**; Vault has not processed login | Pre-authentication failure | Fix identity assignment, signing permissions, or credential provider |
| Cloud identity exists, yet Vault login rejected | Cloud may PASS, **Vault auth role FAIL** | Principal/claim mismatch, misconfigured auth mount/role, or verifier error | Check bindings, role, audience, auth path, verifier permissions |
| Vault login succeeds, KV v2 read returns `403` | Cloud PASS, Vault auth PASS, **Vault ACL FAIL** | Token lacks `read` on `secret/data/...` | Check token policies, capabilities, and KV v2 API path |
| Token has `read`, calling `transit/decrypt/orders` denied | Cloud PASS, Vault auth PASS, KV permission PASS, **Transit permission FAIL** | Permissions per engine and operation are independent | If decrypt is truly needed, grant `update` on the specific decrypt path per least privilege |

`403` errors can originate from Azure/GCP APIs, Vault auth endpoints, or Vault secret engines. **The same HTTP status code does not prove the same root cause**; first identify the request URL/phase and principal used. `404` from wrong mounts/paths and TTL errors must also be distinguished—never assume everything is a policy error.

## 8. Least Privilege in Both Cloud and Vault

When designing permissions, keep the two policies independent:

- **Cloud side:** the workload needs only permissions to fetch/mint identity proof per auth method plus permissions for cloud services it actually uses. Access to other cloud resources is evaluated separately. For IAM `signJwt`, narrow signing permission to the exact service account; for AWS IAM auth, verify credential chains and principals rather than assuming `Allow sts:GetCallerIdentity` is the fix.
- **Vault side:** the auth role binds the expected principals/identities; tokens receive explicit policies and suitable TTLs. Grant KV `read` on exact paths, and grant `update` on Transit encrypt/decrypt or PKI issue only as required. Split policies by function, avoiding mount-wide wildcards or `sudo`.
- **Operations side:** manage identities and policies with reviewed IaC; audit cloud role and Vault policy changes via separate review paths. Production inspection accounts should have read-only observability permissions without needing root.
- **Application side:** use configured Spring Vault `ClientAuthentication`/`SessionManager`, manage token/lease lifecycles properly, bound retries and timeouts, and never log credentials or secrets.

A clean design for `orders-service` might allow **KV read** and **Transit encrypt**, while **disallowing** Transit decrypt, KV delete, arbitrary PKI issuance, or access to unrelated cloud buckets. That is two (or more) small permission layers combined, not one all-purpose admin role.

### Sample Policy When the App Only Needs KV Read and Transit Encrypt

```hcl
# orders-app.hcl
path "secret/data/apps/orders" {
  capabilities = ["read"]
}

path "transit/encrypt/orders" {
  capabilities = ["update"]
}
```

If substituting this policy for `orders-kv-reader` in a lab, the operator must update the Vault role so new tokens receive `orders-app`. Do not add `transit/decrypt/orders` if the service only encrypts; when changing token policies, account for token re-issuance timing and revoke older tokens if the change reduces security scope.

## 9. Error Observability, Tokens/Leases, and Integration Testing

### Safe Logging

Log structured classification fields such as:

```text
component=spring-vault
phase=vault_operation
auth_method=aws_iam
vault_mount=secret
operation=kv_v2_read
outcome=permission_denied
request_id=<correlation-id>
```

This is an illustrative structure, not a built-in library log format. Never print Vault tokens, AWS signing headers, Azure/GCP access tokens, ServiceAccount JWTs, secret IDs, private keys, KV responses, sensitive ciphertexts, or full exceptions containing payloads. Log paths only in a controlled form if paths could carry tenant/user IDs. Vault audit logs may be collected per log-protection policy, but never expose raw audit payloads on public dashboards.

### Token and Lease Lifecycles

Cloud credentials may rotate, Vault tokens have their own TTLs, and Vault-issued database credentials/PKI certificates have independent leases or validity periods. When a token expires, `SessionManager` can renew or re-login per configuration; if the cloud identity expires or is revoked, re-login will fail too. Changes to cloud IAM or Vault auth roles typically affect new logins; never assume they automatically revoke already-issued tokens. Maintain a revocation/rotation procedure when narrowing policies or identities during security incidents.

`SecretLeaseContainer` or an appropriate lease manager tracks dynamic secrets, yet it does not replace Vault ACL policies. When a backend credential's TTL expires, the client can fail even while both cloud identity and Vault token remain valid. Distinguish token TTL, lease TTL, PKI certificate validity, and cloud credential rotation in metrics.

### Permission-Boundary Test Matrix

| Test | Minimal Setup | Expectation |
| --- | --- | --- |
| Wrong cloud principal | Swap role/service account in test runtime | Actual identity detected; Vault login fails on binding |
| Missing GCP IAM signing permission | Remove `iam.serviceAccounts.signJwt` in isolated env | Proof cannot be created; Vault ACL is not blamed |
| Vault auth role omits principal binding | Keep valid cloud credentials, alter binding in lab Vault | Login rejected directly at auth endpoint |
| Valid Vault role binding, missing token policy | Login succeeds with scoped token | KV read returns `403` and `capabilities` lacks `read` |
| Confusing KV v1 with KV v2 | Grant only `secret/apps/orders`, then call KV v2 | Operation denied; fix to `secret/data/apps/orders` |
| Transit encrypt-only | Grant `update` on `transit/encrypt/orders`, omit decrypt | Encrypt PASSES, decrypt denied |
| Token TTL expired, cloud identity still valid | Short-lived token and retry via session management | Re-login/renew per config or controlled failure state |
| Vault server lacks metadata verification permission | Remove backend verifier permission in suitable lab | Auth fails at verifier, not misdiagnosed as KV policy |
| Rolling shutdown | Stop context during renew/retry | Schedulers/resources stop cleanly per ownership without leaking secrets |

Separate the Vault operator's lab-setup privileges from test tokens issued to the application. You can use Vault dev/Testcontainers in tests, using a root token only to seed fixtures and **never** running business services under a root token. For AWS/Azure/GCP, use test accounts/projects/subscriptions and keep assertion contents out of reports.

## 10. Troubleshooting 403s in Spring Vault

When a request from Java fails, follow this order:

1. **Identify the failing phase.** Did the exception occur while fetching cloud identity, calling `auth/.../login`, or calling `secret/...`/`transit/...`/`pki/...`? Preserve correlation IDs to match Vault logs.
2. **Check runtime identity.** Is the actual AWS/Azure/GCP principal the intended workload? Are initial credentials valid and authorized to **create proof** for the auth method?
3. **Check the Vault auth role.** Do mount path, role, audience/claims, principal/instance/project/subscription bindings, and verifier permissions align?
4. **Check the issued token.** Does the token hold the expected policies, is its TTL valid, and is the Java client actually using that verified token?
5. **Check paths and capabilities.** Match the Spring Vault operation to the real API path; KV v2 needs `data` or `metadata` as appropriate. For Transit/PKI, verify method and specific role/key.
6. **Fix at the failing layer and re-verify.** IAM role changes require verifying the new principal; Vault role/policy changes require testing login/token and minimal operations. Never grant broad admin rights and leave them in place.

Example of a valid investigation conclusion:

> `orders-service` on AWS is currently using the right `orders-vault-login` role, STS returns the expected principal, and Vault login succeeds. The token carries policy `orders-kv-reader`, yet the actual call was `POST /v1/transit/encrypt/orders`. Vault denied it because the policy lacks the `update` capability on `transit/encrypt/orders`. If the design requires encryption, add permission **in the Vault policy** for that path, then re-test with the application token.

## 11. Self-Assessment

**Scenario A.** A GCP service account has Cloud Storage read permissions and obtains an identity, yet calling Vault `transit/encrypt/orders` returns `403` after login. Should you add `storage.objects.get`? **No.** Since login succeeded, inspect the Vault token policy, path `transit/encrypt/orders`, and capability `update`.

**Scenario B.** The actual runtime AWS role ARN differs from the role ARN constrained in the Vault IAM auth role. Should you add `read` for `secret/data/apps/orders`? **Not yet.** The problem is Vault login being blocked by identity binding; verify the IAM principal and Vault auth role configuration first.

**Scenario C.** An Azure managed identity has `Contributor` on a subscription, yet the app cannot read KV v2 from Vault. Does Azure `Contributor` help? **Not directly.** Prove the Managed Identity can log in to Vault, then inspect Vault policies and the KV mount/path.

**Scenario D.** The Vault token has `read` on `secret/data/apps/orders`, yet Java calling `opsForKeyValue("secret", KV_2).get("apps/orders")` returns `null`. Is it definitely missing a Vault ACL? **No.** Check the KV v2 mount, logical path, whether data exists, and version state; `null` can indicate no secret exists at that path.

By consistently checking **cloud identity/proof-creation permissions**, **Vault auth roles**, and **Vault token ACLs** separately, Spring Vault teams can diagnose errors accurately, enforce least privilege, and prove actual access to KV, Transit, and PKI without unnecessarily widening IAM or Vault policies.
