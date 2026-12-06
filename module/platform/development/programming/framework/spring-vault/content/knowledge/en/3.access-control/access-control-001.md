# Policies and the Principle of Least Privilege in Spring Vault

In a Java system using **Spring Vault** to call **HashiCorp Vault**, successful authentication only solves the question of *who the application is*. The next, equally important question is *what the application is allowed to do with which secret*. Vault answers this with a **policy**: a set of permission rules on API paths. Designing policies according to the **principle of least privilege** ensures that a workload only reads, writes, or uses the exact resources it needs, for the exact duration it needs them.

This lesson belongs to the **Access Control** chapter and focuses on policies and granting permissions based on practical needs. The examples connect access permissions with `VaultTemplate`, KV secrets, workload-based authentication, token/lease lifecycle, Transit encryption, and PKI; they also show how to test permission errors and monitor them in deployment environments.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish **authentication** (verifying a workload) from **authorization** (deciding allowed operations on Vault paths).
- Read and write ACL policies in HCL; choose the right `path` and `capabilities` according to usage requirements.
- Design separate policies for production runtime applications, secret rotation jobs, and administrative tasks.
- Explain why permissions for KV v2 must target `data/`, `metadata/`, and the appropriate version-management endpoints.
- Map Spring Vault operations to the Vault API to troubleshoot `403` and `404` errors and test authorization using the actual workload identity.
- Avoid granting administrative Transit, PKI, or token permissions just because an application needs to call a few business operations.

## 2. Where Do Policies Sit in the Access Flow?

A Java service can log in to Vault via Kubernetes authentication, AppRole, or a mechanism suited to the infrastructure. The authentication method verifies the workload's credentials/evidence and issues a token with the corresponding policies. Each subsequent request is evaluated by Vault against the effective policies before being forwarded to the secrets engine.

```mermaid
flowchart LR
    A[Java service / Spring Vault] -->|Kubernetes, AppRole, ...| B[Vault auth method]
    B -->|Token and policy set| C[Vault ACL]
    A -->|Request with token| C
    C -->|Allow path + operation| D[KV v2 / Transit / PKI]
    C -->|Insufficient permissions| E[403 Permission denied]
```

Distinguish three components:

| Component | Responsibility | Example |
| --- | --- | --- |
| **Auth method / role** | Verifies the workload and defines how tokens, policies, and TTL are issued | A Kubernetes role accepting only the `invoice-api` ServiceAccount in the `production` namespace |
| **Token and identity** | Carries the identity and effective permission set when calling the API | The `invoice-api` token has the `invoice-api-runtime` policy |
| **ACL policy** | Defines valid operations on each API path | Allowed to `read` `secret/data/invoice-api/runtime`, not allowed to `list` all of `secret/` |

**Default deny:** if there is no matching rule for a path and operation, Vault denies the request. Multiple policies can contribute permissions to a token; if a matching `deny` rule exists, `deny` takes precedence. Therefore, simply attaching a policy name to a token is not enough to guarantee a request will succeed: you must examine the **actual path**, the **HTTP operation**, and **all effective policies**.

> **Note:** Vault policies control API call permissions; they do not replace end-user authorization inside the Java application itself. If `GET /invoices/{id}` only allows the invoice owner to access it, the application must still enforce that business authorization check itself.

## 3. The ACL Policy Language: Paths and Capabilities

Vault ACLs are typically written in HCL, where each `path` block specifies a path relative to the `/v1/` API and the granted permissions:

```hcl
# Read only one specific secret in the KV v2 mount at "secret".
path "secret/data/invoice-api/runtime" {
  capabilities = ["read"]
}
```

Capabilities to know:

| Capability | Common meaning | Usage scenario |
| --- | --- | --- |
| `create` | Create a new resource | Writing a secret at a path that does not yet exist |
| `read` | Read content/metadata permitted by the endpoint | Reading a KV secret, viewing one's own token info |
| `update` | Modify a resource or invoke an operation via a write request | Calling `transit/encrypt/...`, requesting a certificate from PKI |
| `patch` | Perform a partial update on an endpoint supporting PATCH | Use only if the workload genuinely needs PATCH operations |
| `delete` | Delete according to endpoint semantics | Deleting secret versions as allowed by the API |
| `list` | List key names or sub-entries | Listing secret names under a prefix |
| `sudo` | Elevated permission for certain specially protected Vault endpoints | Separately controlled administrative tasks |
| `deny` | Explicit denial | Blocking a path that must be excluded even if another policy grants access |

`create`/`update` are not always equivalent to full write access: the endpoint and resource state determine which capability a request requires. Similarly, a business operation called "encrypt" still uses `update` because Transit receives data through a write request; it does not require key management permissions.

### Path Matching

- `path "secret/data/invoice-api/runtime"` matches **exact** single path.
- `path "secret/data/invoice-api/*"` matches a set of paths with that prefix; use when keys in scope genuinely vary dynamically.
- `+` can represent **a single path segment** in supported patterns, for example `secret/data/+/shared`.
- `*` and `+` are **not regular expressions**. Avoid relying on guesses about precedence among overlapping patterns; verify effective policies on every sensitive path.

Do not grant overly broad permissions like the following to a service that only needs a single secret:

```hcl
# ANTI-PATTERN: allows a wide range of operations across the entire mount.
path "secret/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

Besides having an overly broad scope, the pattern above obscures the KV v2 API structure. A policy should describe the exact requirement: **who**, **which endpoint**, **to do what**, **to what extent**.

## 4. Start from a Practical Operations Inventory

Suppose an invoicing system has three workloads: `invoice-api` handling user requests, `invoice-rotation-job` rotating configuration secrets, and `invoice-cert-job` issuing mTLS certificates. The operations team should not attach the same policy to all three.

| Workload | Mandatory requirement | Permissions to grant | Do not grant |
| --- | --- | --- | --- |
| `invoice-api` | Read secret configuration to connect to services | `read` only on `secret/data/invoice-api/runtime` | Write/delete secrets, `list` the entire mount |
| `invoice-api` | Encrypt sensitive data using Transit | `update` on `transit/encrypt/invoice-pii` | Create/delete/export Transit keys |
| `invoice-api` *(if decryption is truly needed)* | Decrypt data owned by the application | `update` on `transit/decrypt/invoice-pii` | `transit/decrypt/*` for all keys |
| `invoice-rotation-job` | Replace the contents of a secret | `create`/`update` on the exact `secret/data/...` path | Reading unrelated secrets, PKI permissions |
| `invoice-cert-job` | Request certificates using an approved PKI role | `update` on `pki_int/issue/invoice-client` | Create/modify PKI roles, replace CA, revoke all certificates |

The design workflow should follow this order: list the requests the workload actually calls → record the exact API path and method → create the narrowest policy → attach the policy to the workload identity → test both allowed requests and requests that must be blocked. When functionality changes, update this inventory before expanding permissions.

## 5. KV v2: Authorize by API Path, Not Display Secret Name

This is a common source of `403` errors. Suppose KV v2 is mounted at `secret/`. A developer runs:

```bash
vault kv get -mount=secret invoice-api/runtime
```

The Vault CLI and `VaultKeyValueOperations` can hide API details. At the HTTP layer, a KV v2 read operation accesses **`GET /v1/secret/data/invoice-api/runtime`**. Therefore, the policy needs `secret/data/invoice-api/runtime`, not just `secret/invoice-api/runtime`.

| KV v2 operation | Vault API path | Typical capability |
| --- | --- | --- |
| Read a secret's contents | `secret/data/<path>` | `read` |
| Create/update a secret's contents | `secret/data/<path>` | `create` or `update` depending on operation/state; often grant both for a writer that needs to create and edit |
| Soft-delete the latest version | `secret/data/<path>` via DELETE | `delete` |
| List secret names in a folder | `secret/metadata/<prefix>` via LIST | `list` |
| View a secret's metadata | `secret/metadata/<path>` via GET | `read` |
| Soft-delete specified versions | `secret/delete/<path>` | `update` |
| Undelete soft-deleted versions | `secret/undelete/<path>` | `update` |
| Permanently destroy specified versions | `secret/destroy/<path>` | `update` |

The `metadata/` path also supports metadata management and metadata deletion operations depending on the HTTP method. Do not grant permissions to it simply because an application needs to read secret values.

### Read-Only Policy for a Single Secret

```hcl
# invoice-api-kv-read.hcl
path "secret/data/invoice-api/runtime" {
  capabilities = ["read"]
}
```

This policy does not allow listing key names, editing, deleting, or reading other paths. It is the most appropriate choice when the code already knows the exact secret to read. If directory browsing is genuinely required, it can be **added separately**:

```hcl
# Use only when the application has secret-listing functionality.
path "secret/metadata/invoice-api" {
  capabilities = ["list"]
}

# Allow listing at child levels if required by the data design.
path "secret/metadata/invoice-api/*" {
  capabilities = ["list"]
}
```

`list` does not return secret values, but it still exposes secret **names**. Names can reveal projects, environments, or internal systems; therefore, listing must also be treated as a permission requiring approval.

### Separating Read and Rotation Permissions

```hcl
# invoice-rotation-job.hcl
path "secret/data/invoice-api/runtime" {
  capabilities = ["create", "update"]
}
```

A job whose sole responsibility is updating a secret does not inherently need `read`, `delete`, or `list`. If the rotation workflow genuinely must read the old value, grant `read` **for that exact key only** and re-examine the design. With KV v2, CAS (*check-and-set*) also helps reduce the risk of overwriting during concurrent updates; CAS is a version-control mechanism, not a substitute for policies.

**Distinction from leases:** KV v2 typically stores static secrets with **versions**; a KV v2 secret does not automatically become a dynamic credential with a lease just because the application fetches it from Vault. Login token TTL/renewal and dynamic secret leases are separate lifecycles.

## 6. Transit: Grant Operation Permissions, Not Key Management Permissions

Transit operates as encryption-as-a-service: the application sends data to be processed to Vault, while encryption keys remain inside Vault. Common business paths:

```hcl
# invoice-api-transit.hcl
path "transit/encrypt/invoice-pii" {
  capabilities = ["update"]
}

# Add this block only if the application needs to decrypt.
path "transit/decrypt/invoice-pii" {
  capabilities = ["update"]
}
```

Calling `POST /v1/transit/encrypt/invoice-pii` typically requires `update`, even though the application does not modify key configuration. Conversely, paths such as `transit/keys/`, `transit/export/`, `transit/backup/`, `transit/restore/`, or `transit/rewrap/` serve other purposes and must be reviewed **permission by permission**. In particular, key export and key management permissions do not belong in a normal invoicing processing policy.

A one-way design can be even narrower: if a service only encrypts data before sending it to another system, **do not grant `decrypt`**. Data must still be protected on the application side and in transit; Transit does not automatically verify record ownership or the business permissions of the Java API caller.

## 7. PKI: Allow Issuing Certificates Only Through Approved Roles

When an application or job needs to request an mTLS certificate, the appropriate endpoint might be `pki_int/issue/invoice-client`, where `pki_int` is the PKI mount name and `invoice-client` is a **PKI role** pre-configured by an administrator:

```hcl
# invoice-cert-job.hcl
path "pki_int/issue/invoice-client" {
  capabilities = ["update"]
}
```

The ACL policy only permits calling the endpoint; the **PKI role** further constrains issued attributes such as domain, SANs, and certificate TTL. These two layers of restriction complement each other. Being allowed to issue certificates does not imply permission to manage `pki_int/roles/*`, modify the CA, sign arbitrarily, or revoke another workload's certificates.

If the application must use automatic certificate issuance/renewal, carefully review the re-issuance workflow, private key storage, and certificate lifetime. Do not blindly equate **certificate TTL** with **Vault token TTL** or dynamic secret leases.

## 8. Combined Policy for a Spring Vault Workload

Suppose `invoice-api` needs to read a configuration secret, and encrypt and decrypt PII data. An independent policy attached solely to this workload might look like:

```hcl
# invoice-api-runtime.hcl

path "secret/data/invoice-api/runtime" {
  capabilities = ["read"]
}

path "transit/encrypt/invoice-pii" {
  capabilities = ["update"]
}

path "transit/decrypt/invoice-pii" {
  capabilities = ["update"]
}
```

If `invoice-api` does not need decryption, remove the `transit/decrypt/...` block immediately. PKI permissions for `invoice-cert-job` are kept in a separate policy and identity. That way, compromising a single workload only exposes the narrow set of endpoints tied to that workload's business function.

Some auth methods issue tokens with a default policy named `default`; this policy typically permits a few self-service operations such as looking up/renewing one's own token. Do not assume every deployment retains the `default` policy: roles or token issuance settings may disable it. If an application needs to manage its own token lifecycle without default permissions, grant **only the exact** self-service endpoints required, for example:

```hcl
# Add only when required by the application's token management mechanism.
path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

`renew-self` does not turn a non-renewable token into a renewable one and cannot exceed `max_ttl` or the rules of the auth method. The application must be ready to re-authenticate when a token expires or is revoked. For **dynamic secrets**, leases have their own TTL and can only be renewed when permitted by the backend/lease; do not grant a broad `auth/token/*` permission to try to solve all lease issues.

## 9. Bind Policies to Workload Identities, Never Hardcode Static Tokens

**With Kubernetes:** configure a Kubernetes auth role bound to a ServiceAccount, namespace (and audience when required by configuration), then attach `invoice-api-runtime` as a token policy. Only a Pod with the matching identity can log in using that role. **With AppRole:** distribute `role_id`/`secret_id` over a secure channel, restrict TTL/usage count where appropriate, and attach the token policy to the right AppRole. In both cases, policies take effect **after** the identity has been authenticated; a policy does not authenticate a Pod or job on its own.

Deployment principles:

1. Create **separate identities and policies per application, environment, and role**. For example, `invoice-api` in production must not reuse a token from a staging/test environment.
2. Use tokens with reasonable TTLs, maximum limits, and appropriate renew/re-login mechanisms. Never use a root token as application credentials.
3. Never store tokens, SecretIDs, or secret keys in Git, committed plaintext configs, or logs. Keep secrets scoped to the process that needs them and protect the TLS channel.
4. Separate **token-issuing** permissions (configuring auth roles) from **token-using** permissions (calling KV/Transit/PKI). Regular workloads do not need permissions to create roles or edit policies.
5. When a service needs elevated permissions for a rare operation, consider splitting that out into a dedicated job/service with its own identity and lifecycle.

In organizations with multiple teams, **Vault Identity** and policy templating can be used to avoid manually writing policies for every entity. For example, a policy that only reads secrets under the authenticated team's branch:

```hcl
# Use only when 'team' metadata is managed by a trusted administrator.
path "secret/data/teams/{{identity.entity.metadata.team}}/*" {
  capabilities = ["read"]
}
```

The `team` value must be assigned and protected by the identity management system; it should never come directly from user-supplied parameters. For smaller deployments, static-path policies are easier to inspect and are usually the safer starting choice.

## 10. Connecting to `VaultTemplate` in Java

The following Spring Vault example uses the KV v2 API. It assumes the application has configured `VaultTemplate` along with `ClientAuthentication`/session management appropriate for the workload.

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class InvoiceSecretService {

    private final VaultKeyValueOperations kv;

    public InvoiceSecretService(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Map<String, Object> loadRuntimeConfig() {
        VaultResponse response = kv.get("invoice-api/runtime");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Configuration invoice-api/runtime not found");
        }
        return response.getData();
    }
}
```

Here, `invoice-api/runtime` is the path **relative to the mount**. `VaultKeyValueOperations` knows the backend is `KV_2`, so it sends the request to `secret/data/invoice-api/runtime`. It does not escalate privileges on its own: if the token is not allowed to `read` that path, Vault will still reject it.

In real code, do not log `response.getData()`, do not return raw secret configuration in a REST response, and do not blindly turn every Vault error into "secret not found". For critical secrets, map to typed schemas and validate required fields before use.

### Permission Errors Are Not Necessarily Data Errors

| Symptom | Possibilities to check | How to resolve |
| --- | --- | --- |
| `403 permission denied` | Token lacks capability; policy targets `secret/...` instead of `secret/data/...`; role assigns wrong policy | Cross-check the actual API request, workload token, and effective policies |
| `404` or empty read result | Wrong mount/path; secret or version does not exist; version has been deleted | Check mount and path; do not broaden policies by guesswork |
| Works with root token but fails in application | Test environment uses an identity with broader permissions than the actual workload | Test using the workload's exact login mechanism and token |
| Reading a secret works, but `list` fails | `read` on `data/` does not include `list` on `metadata/` | Add `list` only if there is a business requirement to list keys |
| Transit command fails even though the key exists | Missing `update` on the exact `transit/encrypt/<key>` or `decrypt/<key>` path | Check the specific operation instead of granting `transit/*` |
| Service stops calling Vault after a while | Token reached TTL/max TTL, lease expired, or re-authentication failed | Check session management, TTL, renewal, and re-login path |

## 11. Testing Policies for Allowed and Denied Behavior

An administrator can load the policy after review:

```bash
# Administrative operation: use an identity with policy management permissions.
vault policy write invoice-api-runtime invoice-api-runtime.hcl

# Inspect stored content to catch mount/path mistakes.
vault policy read invoice-api-runtime
```

After attaching the policy to an auth role, log in using a **test identity equivalent to the workload** and check both the token and each path. `VAULT_TOKEN` below is a temporary test token; never put real values into repositories or CI logs:

```bash
export VAULT_TOKEN="REPLACE_WITH_TEST_WORKLOAD_TOKEN"

# Expected: read
vault token capabilities secret/data/invoice-api/runtime

# Expected: update
vault token capabilities transit/encrypt/invoice-pii

# Expected: deny when folder listing is not permitted.
vault token capabilities secret/metadata/invoice-api

# Expected: deny when attempting to modify/delete the secret.
vault token capabilities secret/delete/invoice-api/runtime

# Expected: deny for another workload's secret.
vault token capabilities secret/data/payroll/runtime
```

`vault token capabilities` checks effective capabilities, but a solid test suite also **makes real requests**. You can use `vault kv get -mount=secret invoice-api/runtime` to verify allowed reads, `vault kv list -mount=secret invoice-api` to verify listing is denied, and test write operations **on dedicated test data**. The test environment must prepare the corresponding mounts/secrets/keys and roles; a request failing because a resource does not exist does not prove the policy blocked it properly.

Suggested integration test matrix for Java:

| Scenario | Expected | What to assert |
| --- | --- | --- |
| `invoice-api` token reads `invoice-api/runtime` | Succeeds | Spring Vault accesses KV v2 using a token issued with the right policy |
| `invoice-api` token reads `payroll/runtime` | Denied | Does not cross workload boundaries |
| `invoice-api` token writes/deletes `invoice-api/runtime` | Denied | No unintended update or delete permissions from overly broad grants |
| `invoice-api` token encrypts using `invoice-pii` | Succeeds | Has exact `update` capability on the required Transit endpoint |
| `invoice-api` token manages/exports Transit key | Denied | Permission to use crypto operations does not grant key administration |
| `invoice-cert-job` token requests a certificate via approved role | Succeeds | ACL policy and PKI role constraints both take effect |
| Token expired/revoked | Application handles re-authentication or fails in a controlled manner | Does not log the token, does not retry infinitely, does not silently ignore errors |

If running Vault in an integration environment, create isolated test data, policies, and roles, use short-lived tokens, and revoke them after testing. Never run tests performing write/delete operations against production secrets.

## 12. Monitoring and Operating Access Permissions

Policies should be managed like configuration source code with reviews, change history, and tests. When a service hits `403`, instead of opening up `path "*"`, pinpoint: which token is calling, which auth role issued it, which API path was denied, and which operation is required.

- **Audit:** enable an appropriate audit device on Vault to trace activity. Logs/audit events must be protected, access-controlled, and retained appropriately; avoid logging request bodies containing secrets inside the application.
- **Operational metrics:** monitor authentication/authorization errors, Vault call latency, renew/re-login failures, tokens/leases nearing expiration, and unusual denial counts per workload.
- **Policy changes:** review HCL diffs, check the impact on active tokens, and test in an equivalent environment before rollout. Editing a policy can immediately change the effective permissions of running workloads.
- **Blast-radius reduction:** isolate tokens and policies across services/environments; have a plan to revoke identities/tokens and rotate secrets if leakage is suspected.
- **Periodic reviews:** remove endpoints no longer called, especially `list`, `delete`, `destroy`, token-issuing permissions, `sudo`, and PKI/Transit key management permissions.

### Common Mistakes

1. **Attaching an admin policy to every service to silence `403`:** hides misconfigurations and creates a large attack surface.
2. **Using the wrong KV v2 path:** granting `secret/foo` while the code actually calls `secret/data/foo`.
3. **Treating `list` as a harmless read permission:** secret names still leak sensitive context.
4. **Sharing one auth role across APIs, batch jobs, and CI:** makes it very hard to know which workload genuinely needs which permissions.
5. **Granting `transit/keys/*` to a service that only encrypts:** confuses operational usage with key management.
6. **Testing with a root token:** results do not reflect the behavior of the deployed application.
7. **Equating token TTL, dynamic-secret leases, and PKI certificate TTL:** leads to wrong renewal/recovery logic.

## 13. Self-Check Practice Exercises

**Exercise 1 – Read-only access to a single KV v2 secret.** The `report-api` service is allowed to read `secret/data/report-api/runtime`, but must not list keys or modify contents. Write the policy and identify two negative test requests.

<details>
<summary>Suggested answer</summary>

```hcl
path "secret/data/report-api/runtime" {
  capabilities = ["read"]
}
```

Negative tests: `LIST secret/metadata/report-api` and `POST secret/data/report-api/runtime` must be denied when using the `report-api` token.

</details>

**Exercise 2 – Separating Transit permissions.** A service only sends data to be encrypted using the `order-pii` key and never decrypts. Should `transit/decrypt/order-pii` or `transit/keys/order-pii` be granted?

<details>
<summary>Suggested answer</summary>

No. Grant only `update` on `transit/encrypt/order-pii`. Decryption and key management are independent capabilities requiring separate business justification.

</details>

**Exercise 3 – Diagnosing `403` with Spring Vault.** `vaultTemplate.opsForKeyValue("secret", KV_2).get("invoice-api/runtime")` fails, yet the current policy has `path "secret/invoice-api/*"`. What should be checked first?

<details>
<summary>Suggested answer</summary>

Verify the workload token and the `read` capability on **`secret/data/invoice-api/runtime`**. With KV v2, the path passed to the SDK/CLI maps to an API path containing the `data/` segment; the original policy does not target the right endpoint.

</details>

## 14. Policy Review Checklist

Before attaching a policy to a real workload, ask yourself: *Are the workload name and environment clear? Is every `path` tied to a real request? Does every capability have a business reason? Are administrative endpoints and listing permissions removed when unnecessary? Does KV v2 use `data/`/`metadata/` properly? Are token/lease lifecycles handled correctly? Have both allowed and denied cases been tested with the workload's own identity? Are auditing and post-deployment reviews in place?*

A good policy is narrow enough to limit damage if a Java workload is compromised, yet clear enough for the development team to understand why a `VaultTemplate` call is allowed or denied. That is the practical way to apply the **principle of least privilege** when integrating Spring Vault with HashiCorp Vault.
