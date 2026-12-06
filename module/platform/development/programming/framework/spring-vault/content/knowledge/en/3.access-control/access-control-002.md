# `create`, `read`, `update`, `delete`, `list` and Special Capabilities in Spring Vault

When a Java application calls **HashiCorp Vault** via **Spring Vault** (`VaultTemplate`), having a valid login token does not mean every operation is allowed. Vault uses **ACL policies** to evaluate whether a token is permitted to perform a specific operation on an API path. Understanding the exact meaning of each *capability* lets the application read KV secrets, encrypt with Transit, request certificates from PKI, and manage tokens/leases without receiving permissions beyond its responsibilities.

This lesson belongs to the **Access Control** chapter, diving into the five common capabilities `create`, `read`, `update`, `delete`, `list`, while also explaining the special capabilities `patch`, `sudo`, `deny` and additional policy constraints. The focus is on how to deduce the right Vault capability from a Java operation, how to avoid confusion when using **KV v2**, and how to verify permissions using the actual workload identity.

## 1. Vault's Decision Model

The basic flow consists of four steps:

```mermaid
flowchart LR
    A[Java Workload] -->|Logs in via auth method| B[Vault Token]
    B -->|Carries policy set| C[ACL Check]
    A -->|Calls API with token| C
    C -->|Path and operation allowed| D[KV / Transit / PKI]
    C -->|Insufficient permissions| E[403 permission denied]
```

- **Authentication** verifies who the workload is: for example, a Kubernetes ServiceAccount, AppRole, or a method suited to the environment.
- **Authorization** decides what permissions the token has on a **specific API path** through policies. This is what `capabilities` control.
- **Secrets engine** executes the final operation after the ACL allows it. A request that passes ACL checks can still fail due to an invalid payload, missing secret, PKI role domain restrictions, or an unsatisfied CAS requirement.

Policies are expressed in HCL:

```hcl
# KV v2 mounted at "secret"; grant read-only permission on a single key.
path "secret/data/billing-api/runtime" {
  capabilities = ["read"]
}
```

In `path`, **do not write** the `/v1/` prefix. Vault evaluates API paths such as `secret/data/billing-api/runtime`, while `capabilities` specifies the operations granted at that path. If no matching capability is present, access is denied by default.

## 2. The Five Core Capabilities: Understood by API Behavior

| Capability | Expressed permission | Common HTTP/API | Example |
| --- | --- | --- | --- |
| `create` | Create a new resource/value | POST or PUT depending on endpoint and creation semantics | Creating a KV secret that does not yet exist |
| `read` | Retrieve existing data | GET | Reading a secret, reading allowed metadata |
| `update` | Modify or perform a write-style API operation | POST/PUT depending on endpoint | Updating a secret; calling Transit encrypt; PKI issue |
| `delete` | Delete a resource per endpoint semantics | DELETE | Soft-deleting the latest KV v2 version |
| `list` | List child item names | LIST, or the client's equivalent representation | Listing secret names under a prefix |

**Do not deduce capabilities solely from Java method names or business verbs.** For example, an `encrypt()` method "only encrypts", yet the Transit API uses a write request and therefore typically needs `update`; listing keys requires `list` on the KV v2 **metadata** path rather than `read` on `data/`.

### `create`: Allow Creation Only When Necessary

```hcl
path "secret/data/billing-api/new-config" {
  capabilities = ["create"]
}
```

With KV v2, `create` may be sufficient for workflows creating a new secret if the backend treats it as a creation operation. However, `create` **does not substitute for `update`** when the workflow needs to modify an existing value. Some endpoints use POST to execute an action, rather than following a simple "POST is always create" rule. Always check the endpoint documentation and test with a token carrying the actual permissions.

### `read`: Read Content, Does Not Imply Listing

```hcl
path "secret/data/billing-api/runtime" {
  capabilities = ["read"]
}
```

This capability fits a service that only fetches a precisely named secret known in advance. It does not implicitly grant access to view other secrets and does not grant `list` on the parent directory. Also do not confuse metadata returned alongside a read value with `read` permission on the **separate metadata endpoint**.

### `update`: Update Data *or* Execute an Operation

```hcl
# Writer needing to update an existing secret.
path "secret/data/billing-api/runtime" {
  capabilities = ["update"]
}

# Encrypt using a Transit key; does not allow key management.
path "transit/encrypt/billing-pii" {
  capabilities = ["update"]
}

# Request a certificate from an allowed PKI role; does not allow modifying the PKI role.
path "pki_int/issue/billing-client" {
  capabilities = ["update"]
}
```

This is an important distinction: `update` in Vault does not merely mean "overwrite a record". Many APIs accept POST to produce a business output such as ciphertext or a new certificate. Granting `update` on `transit/encrypt/billing-pii` does **not** equate to permission to alter the configuration of `transit/keys/billing-pii`.

### `delete`: Define What "Delete" Means

```hcl
path "secret/data/billing-api/temp" {
  capabilities = ["delete"]
}
```

This example allows DELETE at the KV v2 `data/` path, which typically soft-deletes the latest version. It does **not** automatically permit permanently destroying all versions. Delete permissions must be scoped to the exact endpoint and version-retention model.

### `list`: Sees Only Names, Yet Names Are Information

```hcl
# List items under the billing-api prefix.
path "secret/metadata/billing-api" {
  capabilities = ["list"]
}
```

With KV v2, listing is normally performed via `secret/metadata/<prefix>`. A token with `list` only sees the returned path names and cannot necessarily read the value of each secret. Even so, key names like `prod-payment-credentials` can reveal infrastructure or business structure, so `list` still requires clear justification. Having `read` on a secret does not imply permission to list its directory.

## 3. How Do `create` and `update` Differ in Practice?

A common misconception is saying "an application that writes secrets needs `write`". Standard Vault ACL policies **do not use a generic capability named `write`**; instead, they distinguish `create`, `update`, and on supported versions/endpoints, `patch`.

| Scenario | Capability to consider | Notes |
| --- | --- | --- |
| Initializing a KV v2 secret at a key with no data yet | `create` | Verify how the endpoint handles initial creation |
| Changing the value of an existing KV v2 secret | `update` | Do not assume `create` permits modification |
| A job that must handle both creation and updates | `create`, `update` | Grants **both capabilities**, but only on the managed key |
| Only reading config at runtime | `read` | No write capabilities needed |
| Calling Transit encrypt/decrypt, PKI issue | Typically `update` on the action endpoint | Do not grant administrative permissions on the secrets engine |

Example of a job updating an application's configuration that must work both on initial deployment and subsequent runs:

```hcl
# Job managing a single key only, with no read/list/delete permissions.
path "secret/data/billing-api/runtime" {
  capabilities = ["create", "update"]
}
```

Why not add `read` as well? If the job receives the new value from a trusted source and only needs to write it, reading back the old data may not be required. If the deployment job relies on comparing versions or more complex orchestration, evaluate and add only the resulting required permissions; do not expand permissions out of habit.

## 4. KV v2: Same Secret Name, Different Permission Paths

Spring Vault provides `VaultKeyValueOperations` to work with KV v2 using concise key names. However, Vault evaluates permissions against the **HTTP path after the SDK maps the call**. If the KV v2 mount is `secret` and the key is `billing-api/runtime`, operations typically take this form:

| Requirement | API path (`/v1/` omitted) | Common HTTP method | Capability |
| --- | --- | --- | --- |
| Fetch value/version | `secret/data/billing-api/runtime` | GET | `read` |
| Create or update content | `secret/data/billing-api/runtime` | POST | `create`/`update` per operation semantics |
| Soft-delete latest version | `secret/data/billing-api/runtime` | DELETE | `delete` |
| View key metadata | `secret/metadata/billing-api/runtime` | GET | `read` |
| List keys under prefix | `secret/metadata/billing-api` | LIST | `list` |
| Soft-delete specified versions | `secret/delete/billing-api/runtime` | POST | `update` |
| Undelete soft-deleted versions | `secret/undelete/billing-api/runtime` | POST | `update` |
| Permanently destroy specified versions | `secret/destroy/billing-api/runtime` | POST | `update` |
| Delete metadata and all versions of a key | `secret/metadata/billing-api/runtime` | DELETE | `delete` |

Note: `delete` on **`data/`** and `update` on **`destroy/`** are two distinct permissions, even though both endpoints relate to deletion. Protect `destroy/` and metadata deletion operations especially strictly because they can lead to irreversible data loss.

### Read-Only Policy, Without Listing or Modifying

```hcl
# billing-api-read.hcl
path "secret/data/billing-api/runtime" {
  capabilities = ["read"]
}
```

### Dedicated Write Policy for a Configuration Job

```hcl
# billing-config-writer.hcl
path "secret/data/billing-api/runtime" {
  capabilities = ["create", "update"]
}
```

### Policy for Browsing Key Names in an Approved Area

```hcl
# Grant only if the program actually needs to browse key lists.
path "secret/metadata/billing-api" {
  capabilities = ["list"]
}

# Add for nested levels, if genuinely needed.
path "secret/metadata/billing-api/*" {
  capabilities = ["list"]
}
```

Do not bundle all three policies into every workload's token. The `billing-api` runtime may only need the read policy, while `billing-config-writer` is a job with its own identity and lifecycle. A service that only reads a fixed key does not even need any `metadata/` endpoint in its policy.

## 5. Special Capabilities: `patch`, `sudo`, `deny`

Beyond the five primary capabilities, Vault ACLs include capabilities and rules with special semantics. They are **not** assigned to Java applications by default.

### `patch`: Partial Update When Supported by the Endpoint

`patch` is for APIs that accept HTTP PATCH. For example, KV v2 offers a PATCH API to merge partial record contents instead of replacing the entire payload. Exact behavior depends on the Vault version, secrets engine, and client in use:

```hcl
# Only for workloads permitted to PATCH this secret.
path "secret/data/billing-api/runtime" {
  capabilities = ["patch"]
}
```

`patch` **does not imply `create` or `update`**, and granting `update` should not be assumed to allow PATCH on every endpoint. For controlled KV v2 updates, version constraints such as CAS must also be respected if required by the mount or request. When using Spring Vault methods, inspect the actual HTTP request sent by the SDK: a `put` operation replacing the entire value does not necessarily use PATCH.

### `sudo`: For Endpoints Requiring Elevated Privileges

Some Vault administrative APIs are marked **root-protected**. In those cases, in addition to the corresponding capability (`read`, `update`, `delete`, ...), the policy may also require `sudo`:

```hcl
# Illustrative example for an operations role; do not attach to runtime apps.
path "sys/mounts/*" {
  capabilities = ["read", "update", "sudo"]
}
```

This illustrates the rule-combination principle, **not a ready-to-use admin policy**: before deploying, determine the exact endpoints and capabilities the admin task requires, including base paths or subpaths. `sudo` **does not turn a token into a root token**, does not automatically grant all permissions, and does not replace operational capabilities. Because it opens access to sensitive endpoints, never place `sudo` in policies used by regular business `VaultTemplate` workloads.

### `deny`: Explicit Denial

```hcl
# Example: allow reading the reports branch, block the protected area.
path "secret/data/reports/*" {
  capabilities = ["read"]
}

path "secret/data/reports/protected/*" {
  capabilities = ["deny"]
}
```

`deny` is not a permission "to do something", but an access-prohibition rule. In an effective permission rule containing `deny`, `deny` overrides granted capabilities. When a token carries multiple policies—especially with overlapping path patterns or wildcards—verify **the rule selected by Vault's precedence logic** to avoid falsely assuming a broad `deny` automatically covers every specific exception.

Do not use `deny` as a substitute for designing a narrow policy from the start. The simpler approach is usually safer: grant `read` only on the exact permitted keys; only use explicit `deny` when expressing a prohibition boundary across layered policies.

### Is `root` Also a Capability?

**No.** `root` is a special state/policy associated with root tokens and Vault superuser privileges; it is **not** a regular capability added to the `capabilities` array. Never write `capabilities = ["root"]` expecting an application token to gain supreme permissions. Root tokens are reserved for initialization, recovery, and special administrative tasks, never as Java workload tokens.

## 6. Beyond Capabilities: Constraining Requests with Policy Parameters

`capabilities` governs which operations can run; some policies also support **parameter constraints** and **response wrapping** to restrict how calls are made. These are additional policy attributes, **not new capabilities**.

| Attribute | Purpose | When to consider |
| --- | --- | --- |
| `allowed_parameters` | Restrict parameters and/or values sent to an endpoint | Only allow payloads within an audited range |
| `denied_parameters` | Forbid specific parameters or values | Prevent a caller from altering sensitive options |
| `required_parameters` | Force requests to include specified parameters | Require callers to supply mandatory fields |
| `min_wrapping_ttl`, `max_wrapping_ttl` | Bound response wrapping TTL | Services transferring data via short-lived wrapping tokens |

Example illustrating `required_parameters` when allowing PKI issuance:

```hcl
path "pki_int/issue/billing-client" {
  capabilities = ["update"]
  required_parameters = ["common_name"]
}
```

The rule above requires the payload to contain `common_name`; **it does not validate that the domain name is permitted to be issued**. Certificate issuance still depends on the **PKI role** and the domain/SAN/TTL limits configured in that role. If stricter value controls are needed, add appropriate constraints and test compatibility with the running endpoint.

Additionally, certain Vault Enterprise releases/features include approval mechanisms such as **control groups**. This is also an additional control layer and should not be equated with `sudo` or assumed to exist in every Vault installation.

## 7. Matching `path` and Merging Permissions Across Multiple Policies

Correct capabilities on the **wrong path** still result in denial. The following patterns have very different scopes:

```hcl
# Matches a single exact key.
path "secret/data/billing-api/runtime" {
  capabilities = ["read"]
}

# Expands to multiple keys under a prefix; requires separate review.
path "secret/data/billing-api/*" {
  capabilities = ["read"]
}

# The + sign represents a single path segment in supported patterns.
path "secret/data/+/public-config" {
  capabilities = ["read"]
}
```

Suffix `*` and segment `+` have specific rules in Vault ACLs; they are not regular expressions. When multiple patterns can match the same request, Vault applies precedence rules (exact matches, prefix specificity, wildcard position, etc.). For policies matching the same effective path pattern, capabilities are combined; a matching `deny` blocks access. To guarantee permission boundaries, always **check effective capabilities** on each target path rather than relying on intuition about wildcards.

Separate three things that are often confused:

1. **Assigning policies to an identity:** the Kubernetes/AppRole auth role or token configuration determines which policies a token receives.
2. **Matching the request path:** Vault compares the actual path against the token's ACLs, applying precedence rules.
3. **Validating the business request:** after ACL checks, the secrets engine still verifies resource state, payload schema, TTL, or engine-specific rules.

The mount path is part of the ACL. If mount `secret/` is renamed to `kv/`, a policy using `secret/data/...` does not automatically apply to `kv/data/...`. Likewise, in environments using **Vault namespaces**, permissions are evaluated within the namespace the workload is accessing.

## 8. Mapping Spring Vault Operations to Capabilities

The following Java code illustrates two common groups of KV v2 operations; it assumes `VaultTemplate` has been configured with client authentication using the workload's identity and mount `secret` has KV version 2 enabled.

```java
import java.util.List;
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class BillingConfigStore {

    private final VaultKeyValueOperations kv;

    public BillingConfigStore(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Map<String, Object> readRuntime() {
        VaultResponse response = kv.get("billing-api/runtime");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret billing-api/runtime not found");
        }
        return response.getData();
    }

    // Run only with the identity of a job granted create/update.
    public void replaceRuntime(Map<String, Object> values) {
        kv.put("billing-api/runtime", values);
    }

    // Use only when list permission is granted on the prefix metadata.
    public List<String> listBillingKeys() {
        return kv.list("billing-api");
    }

    // Separate task; does not belong to the runtime service reading config.
    public void deleteRuntimeLatestVersion() {
        kv.delete("billing-api/runtime");
    }
}
```

These methods are placed in one class to make the mapping clear; **it does not mean one workload should be granted all of these permissions**. In real designs, separate the read-only runtime service, the writer job, and the cleanup job into independent identities whenever their responsibilities differ.

| Spring Vault method | Corresponding KV v2 API path | Capabilities to consider |
| --- | --- | --- |
| `kv.get("billing-api/runtime")` | `secret/data/billing-api/runtime` | `read` |
| `kv.put("billing-api/runtime", ...)` | `secret/data/billing-api/runtime` | `create`, `update` depending on whether the key is new/existing |
| `kv.list("billing-api")` | `secret/metadata/billing-api` | `list` |
| `kv.delete("billing-api/runtime")` | `secret/data/billing-api/runtime` | `delete` |

When calling `VaultTemplate.read("...")` or `VaultTemplate.write("...")` directly, the developer must know the exact API path and backend payload structure. When using `VaultKeyValueOperations` with KV v2, Spring Vault handles the `data/` structure according to the selected backend type. Final authorization is still evaluated by Vault on the **actual HTTP request**.

Applications should not log full secret contents, tokens, sensitive ciphertexts, or PKI private key material when operations fail. Only log diagnostic details such as operation type, normalized endpoint, error code, appropriate correlation/request ID, and non-sensitive workload identity.

## 9. Transit, PKI, Tokens, and Leases: Commonly Misunderstood Capabilities

### Transit Encryption

```hcl
path "transit/encrypt/billing-pii" {
  capabilities = ["update"]
}

# Add only when the service genuinely must decrypt.
path "transit/decrypt/billing-pii" {
  capabilities = ["update"]
}
```

Encryption and decryption can be **independent** permissions. A producer that only encrypts data does not necessarily need decrypt. Key configuration (`transit/keys/...`), export, backup, or restore APIs are out of scope for a service that merely performs Transit operations.

### PKI Certificate Issuance

```hcl
path "pki_int/issue/billing-client" {
  capabilities = ["update"]
}
```

Permission to call `issue` does not imply permission to alter the PKI role, act as CA, or revoke arbitrary certificates. The PKI role defines certificate issuance constraints; the token ACL restricts which endpoint can be called. Both mechanisms must be managed together.

### Tokens and Leases

```hcl
# Add only when the workload needs these self-service operations,
# and the token does not already receive them via the default policy.
path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

Tokens typically have a **TTL**, may or may not be renewable, and are subject to max TTL/period limits configured on the auth method. `update` on `renew-self` only allows **requesting** a renewal; it does not guarantee Vault will extend it. **Dynamic secrets** have their own leases and renew/revoke mechanisms; versioned KV v2 secrets are a separate concept. Do not broadly grant `auth/token/*` or `sys/leases/*` just because an application hits expiration errors: identify the exact role of the session manager and the type of lease to be managed.

## 10. Verifying Permissions Before Going to Production

A syntactically valid HCL policy is not necessarily scoped correctly. Review against the request inventory, load the policy with an appropriate administrative identity, and test using a **workload token**:

```bash
# Administrative command; must use an identity with policy management rights.
vault policy write billing-api-read billing-api-read.hcl
vault policy read billing-api-read
```

After attaching the policy to an auth role, log in with an identity equivalent to the running service. Never use a root token to conclude an application policy is right:

```bash
# Perform only in a test environment and with a temporary token.
export VAULT_TOKEN="REPLACE_WITH_TEST_WORKLOAD_TOKEN"

# Expected: read.
vault token capabilities secret/data/billing-api/runtime

# Expected: deny with a minimal read-only policy.
vault token capabilities secret/metadata/billing-api
vault token capabilities secret/data/payroll-api/runtime
vault token capabilities secret/destroy/billing-api/runtime

# With the read-only token, try fetching a valid secret.
vault kv get -mount=secret billing-api/runtime
```

`vault token capabilities` reports the effective permissions at the given path. Note that this inspection command itself calls a Vault API and may require self-capability inspection permission (normally provided by the `default` policy); if the auth role intentionally omits the `default` policy, configure appropriate testing support permissions or use an admin-authorized evaluation method. After capability checks, proceed to execute **real requests** against existing test resources.

### Test Matrix for Two Workloads

| Scenario | Read-only runtime token (`read`) | Writer token (`create`, `update`) |
| --- | --- | --- |
| GET value of `billing-api/runtime` | Succeeds | Denied if `read` is not granted |
| Write value of `billing-api/runtime` | Denied | Succeeds with appropriate create/update |
| LIST `secret/metadata/billing-api` | Denied | Denied |
| GET `payroll-api/runtime` | Denied | Denied |
| DELETE `secret/data/billing-api/runtime` | Denied | Denied |
| POST `secret/destroy/billing-api/runtime` | Denied | Denied |

**Test preconditions:** The target secret must have a well-defined state (non-existent or existing), the backend mount must be properly configured as KV v2, and the actual token must carry the intended policy without extra broad policies. Use dedicated keys for write/delete tests. A `404`, CAS error, validation error, or PKI role error must not be mistaken for evidence of an ACL denial test.

### Troubleshooting Common Errors

| Symptom | Suspected cause to check | Resolution |
| --- | --- | --- |
| `403 permission denied` on `kv.get()` | `read` granted at `secret/billing-api/...` instead of `secret/data/...`; or token lacks policy | Log normalized path/operation in telemetry, re-verify auth role and ACL mapping |
| `403` on `kv.list()` even though `kv.get()` works | Has `read` on `data/` but lacks `list` on `metadata/` | Add `list` only if the use case genuinely needs it |
| First write succeeds, subsequent write fails with permission error | Writer only has `create` and lacks `update` | Re-evaluate the workflow and add `update` for that exact key if needed |
| Read works, but modify/delete is denied | Token only has `read` | Expected behavior if the runtime is not a writer/cleanup job |
| Transit encrypt `403` | Missing `update` on exact `transit/encrypt/<key>` | Fix path/capability; avoid granting `transit/*` |
| PKI issue `403` or validation error | Missing `update` on `issue/<role>` or violated PKI role rules | Distinguish ACL errors from domain/SAN/TTL constraints |
| Has permission yet request still fails | Wrong payload, expired token, missing version, CAS mismatch, expired lease | Inspect exact error code; do not broaden policies by guesswork |

## 11. Scenario Exercises

**Scenario A – Configuration-reading service.** `notification-api` must only read `secret/data/notification-api/smtp` and must never see other keys. Specify the required policy and two negative tests.

<details>
<summary>Reference solution</summary>

```hcl
path "secret/data/notification-api/smtp" {
  capabilities = ["read"]
}
```

Negative tests: LIST `secret/metadata/notification-api` and GET `secret/data/payroll-api/runtime` must be denied. A single successful read does not prove the token lacks excess permissions, so test prohibited requests as well.

</details>

**Scenario B – Configuration-writing job.** A job must create `secret/data/notification-api/smtp` in a new environment and update its contents during credential rotation, without needing to list or delete. Should `delete`, `list`, `read` be granted?

<details>
<summary>Reference solution</summary>

Only consider `create` and `update` on **that exact key**. Without a business requirement for `delete`/`list`/`read`, do not grant them. If the job needs to compare the current version via the metadata API, add that permission only after verifying the actual request.

</details>

**Scenario C – Deleting KV v2 versions.** An engineer grants `delete` on `secret/data/app/test` and expects to permanently destroy a version via `secret/destroy/app/test`. Why is this wrong?

<details>
<summary>Reference solution</summary>

In KV v2, DELETE `secret/data/app/test` relates to soft-deleting the latest version. Permanently destroying specific versions calls POST `secret/destroy/app/test`, which typically requires `update` **on the `destroy/` path itself**. Never deduce permissions from the word "delete" in business language.

</details>

**Scenario D – The `sudo` capability.** A Java service must encrypt PII using Transit. A colleague suggests adding `sudo` "just to be sure it works". How do you push back?

<details>
<summary>Reference solution</summary>

Encryption typically only needs `update` on `transit/encrypt/<key>`. `sudo` is for privileged administrative endpoints and does not fix wrong paths or missing Transit-specific capabilities. Test with the exact workload token and fix the specific denied endpoint.

</details>

## 12. Capability Review Checklist

Before putting a policy into operation, check:

1. **Exact path:** relative to `/v1/` with the right mount and the right `data/`/`metadata/` segment if using KV v2.
2. **Least privilege:** read-only runtime has no `create`/`update`/`delete`/`list`; separate jobs have only the permissions for their assigned tasks.
3. **Distinguish updates from operations:** Transit encrypt, PKI issue, and certain POST version-deletion endpoints typically require `update`.
4. **Verify special capabilities:** `patch` only when PATCH is actually used; `sudo` only when an admin endpoint requires it; `deny` verified against overlapping path patterns.
5. **Secrets engine constraints:** PKI roles, Transit key settings, KV CAS, secret versions, and TTL/leases are evaluated independently of ACLs.
6. **Workload identity:** token obtained from the intended auth role, with suitable TTL and renewal/re-authentication policy; never tested with a root token.
7. **Bidirectional testing:** verify required requests **succeed**, unnecessary requests are **denied**, and monitoring logs contain no secrets or tokens.

In **Spring Vault**, choosing the right Java method is only the first step; choosing the right **path and capability** is what makes Vault access secure. Once you distinguish `create`, `read`, `update`, `delete`, `list`, `patch`, `sudo`, and `deny`, your team can explain any `403` from the exact API call, tighten permissions per workload, and maintain control over secrets throughout the system lifecycle.
