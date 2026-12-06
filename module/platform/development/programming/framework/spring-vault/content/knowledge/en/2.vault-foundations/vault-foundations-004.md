# Tokens, policies, and granted permissions in HashiCorp Vault

A Java application using **Spring Vault** can log in to HashiCorp Vault successfully and still receive `403 permission denied` when reading a secret. Usually there is no contradiction here: the **token** proves Vault accepted the access session, while the **policy** determines which operations that token is allowed to perform on which API paths. To diagnose and design properly, you need to understand how tokens are issued, what capabilities policies offer, how Vault combines permissions, and how long a token remains valid.

This lesson belongs to the **Vault Foundations** chapter and focuses on **tokens, policies, and granted permissions**. This knowledge forms the basis for hands-on Spring Vault work with `VaultTemplate`, workload authentication (Kubernetes, AppRole, JWT), KV secrets, Transit encryption, PKI, token/lease lifecycles, monitoring, and integration testing.

## 1. Expected outcomes

After this lesson, you can:

1. Distinguish **Vault token**, **ACL policy**, **capability**, **auth role**, and **Vault Identity policy**.
2. Understand how Vault uses tokens and policies on every request to a secrets engine.
3. Write **least-privilege** policies for KV v2, Transit, and PKI.
4. Distinguish `read`, `list`, `create`, `update`, `patch`, `delete`, `sudo`, and `deny`.
5. Recognize token TTL, renewability, revocation, and basic differences among service tokens, batch tokens, and secret leases.
6. Use the Vault CLI and Spring Vault to verify permissions on the **actual API path**.

## 2. Three questions: who logs in, with what proof, and what can they do?

Imagine the `catalog-api` service running on Kubernetes needs to read `apps/kv/data/catalog/config`.

- **Auth method and auth role:** verify the Kubernetes ServiceAccount identity (or AppRole/JWT), define login conditions, and specify token issuance parameters.
- **Vault token:** the output of the authentication step, presented by the application to Vault in subsequent requests.
- **Policy and capability:** allow or deny a specific operation such as `read` on `apps/kv/data/catalog/config`.

```mermaid
sequenceDiagram
    participant App as Spring Vault / Workload
    participant Auth as Vault Auth Method
    participant ACL as Vault Policy Engine
    participant KV as KV v2
    App->>Auth: Login with workload credential + role
    Auth-->>App: Vault token + TTL + policy details
    App->>KV: GET /v1/apps/kv/data/catalog/config (with token)
    KV->>ACL: Check token and read capability on API path
    alt Token valid and permitted
        ACL-->>KV: Allow
        KV-->>App: Secret data
    else Token lacks permission
        ACL-->>KV: Deny
        KV-->>App: 403 permission denied
    end
```

**Key point:** a valid token does not mean an all-powerful token. A token may be allowed to read Catalog's configuration while being forbidden from reading Billing, writing KV, deleting secret versions, or using Transit keys.

## 3. What is a Vault token?

A Vault token is a **bearer credential**: anyone possessing the valid token string can perform the operations the token is permitted to perform, while the token remains valid and within any applicable constraints. Therefore, tokens must be protected like secrets.

In the HTTP API, tokens are typically sent via a header:

```http
GET /v1/apps/kv/data/catalog/config
X-Vault-Token: <VAULT_TOKEN>
```

`<VAULT_TOKEN>` is an illustrative placeholder, **not a real token**. Never print tokens to the console, logs, exceptions, URLs, source repositories, CI reports, or learning notes.

Tokens typically carry the following information:

| Field | Meaning |
|---|---|
| **Token ID** | Secret credential presented to the API |
| **Accessor** | Reference identifier used to manage/look up/revoke with appropriate privileges; cannot replace the token in API calls |
| **Token policies** | Policy names attached directly to the token |
| **Identity policies** | Policies from the entity and groups linked to the Vault identity (if any) |
| **TTL** | Remaining validity duration at inspection time |
| **Renewable** | Whether the token can be renewed under Vault's rules |
| **Type** | Token type such as service or batch, affecting lifecycle and features |
| **Entity ID** | Reference to a logical identity in Vault, if the token is linked to Identity |
| **Orphan/parent** | Relationship with a parent token, which can affect revocation |
| **Other constraints** | For example max TTL, usage count limit, or IP address restrictions, depending on issuance |

### Who issues tokens?

Workloads generally do not create arbitrary tokens themselves. They log in through a configured auth method:

```text
Kubernetes ServiceAccount JWT / AppRole / OIDC JWT / ...
                          |
                          v
               Vault auth method + role
                          |
                          v
                  Issued Vault token
                          |
                          v
            VaultTemplate calls secrets engine
```

An auth role typically configures fields such as `token_policies`, `token_ttl`, and `token_max_ttl`, depending on the auth method. A role is **not** an ACL policy: the role decides *who can receive a token and under what issuance conditions*; the policy decides *which capabilities the token has on which paths*. Some permissions may also come from Vault Identity in addition to token policies.

## 4. ACL policies: describing permissions with paths and capabilities

Vault ACL policies are typically written in **HCL**. Basic structure:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

Meaning: a token governed by this policy has the `read` capability on the **exact API path** `apps/kv/data/catalog/config`, unless other constraints or a `deny` policy apply. A policy **does not issue a token by itself**; a token must be issued with the corresponding policy or inherit it via Identity.

### Common capabilities

| Capability | General meaning | Typical scenario |
|---|---|---|
| `create` | Create a new resource/data per endpoint semantics | Writing a new secret in KV |
| `read` | Read data from an endpoint | `GET` KV secret, view metadata |
| `update` | Update or invoke a write operation on an endpoint | Write KV, call Transit encrypt, request PKI issue |
| `patch` | Partial update when the API supports PATCH | KV v2 patch |
| `delete` | Invoke a delete operation per endpoint | Deleting secret/metadata on the corresponding API |
| `list` | List resource names under a prefix | Listing KV v2 key names via `metadata/` |
| `sudo` | Special capability for root-protected endpoints | Certain Vault administrative operations |
| `deny` | Explicitly deny access | Blocking a sensitive path even if another policy grants access |

**Capabilities do not always match HTTP methods.** For example, Transit `POST /encrypt/<key>` typically requires `update`; KV v2 writes via `POST /data/<path>` may need `create` or `update` depending on whether data is being created or modified; KV v2 soft-deleting versions via the `delete/` endpoint uses semantics different from HTTP `DELETE`. Always check the engine's API contract rather than inferring permissions solely from HTTP verbs.

Vault ACLs have no generic capability named `write`. Instead of writing `capabilities = ["write"]`, you must grant the exact `create`, `update`, `patch`, or other capability required by the endpoint.

### Is anything not listed in a policy allowed by default?

**No.** Vault follows a **default-deny** model. For any given path and operation, if no policy grants the required capability, the request is denied. When multiple policies grant access, matching capabilities can be combined; **explicit `deny` overrides other granted permissions** on the matching path. Wildcard and specificity matching rules also participate in determining effective access.

Example:

```hcl
path "apps/kv/data/catalog/*" {
  capabilities = ["read"]
}

path "apps/kv/data/catalog/payments" {
  capabilities = ["deny"]
}
```

This policy illustrates allowing reads on a group of secrets while blocking the sensitive `payments` secret (under Vault's path-matching rules). In real deployments, verify capabilities on each endpoint after applying multiple policies and wildcards to ensure the effective result matches expectations.

## 5. Policy paths must match the secrets engine API

Paths in ACLs **do not include the `/v1/` HTTP prefix**. With KV v2 mounted at `apps/kv/` and logical secret `catalog/config`, the read endpoint is:

```http
GET /v1/apps/kv/data/catalog/config
```

Correct policy:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

Incorrect ways to write it:

```hcl
# Wrong: missing KV v2's /data/ segment.
# path "apps/kv/catalog/config" { capabilities = ["read"] }

# Wrong: /v1/ is an HTTP API prefix, not part of an ACL path.
# path "v1/apps/kv/data/catalog/config" { capabilities = ["read"] }
```

### Data and metadata in KV v2 require separate permissions

KV v2 separates endpoints that store data from endpoints that manage metadata:

| Goal | API path under mount `apps/kv/` | Sample capability |
|---|---|---|
| Read secret value | `apps/kv/data/catalog/config` | `read` |
| Write a new secret | `apps/kv/data/catalog/config` | `create` |
| Write a subsequent version | `apps/kv/data/catalog/config` | `update` |
| Read version/metadata info | `apps/kv/metadata/catalog/config` | `read` |
| List key names under `catalog/` | `apps/kv/metadata/catalog` | `list` |
| Soft-delete specified versions | `apps/kv/delete/catalog/config` | `update` |
| Undelete versions | `apps/kv/undelete/catalog/config` | `update` |
| Permanently destroy versions | `apps/kv/destroy/catalog/config` | `update` |

For deleting the current version via `DELETE /data/<path>` or deleting metadata via `DELETE /metadata/<path>`, the relevant capability is `delete` on the called endpoint. This differs from `POST /delete/<path>`, which uses `update`.

Example policy for an application that reads only **one** secret:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

If an administrative tool genuinely needs to list keys under `catalog/`, you can additionally grant:

```hcl
path "apps/kv/metadata/catalog" {
  capabilities = ["list"]
}
```

`list` permission does not grant permission to read secret values. However, listing can reveal **key names** that an application does not need to know. In KV, do not expect `list` results to automatically filter out key names that lack `read` permission; restrict listing scope as well.

## 6. Token policies, identity policies, and the `default` policy

A token can receive permissions from several sources:

1. **Token policies:** policies attached at token issuance, such as through an auth role's `token_policies`.
2. **Identity policies:** policies attached to a related Vault Identity entity or group, if Identity is configured.
3. **Additional controls:** for example namespaces and token constraints; depending on the environment, Sentinel/EGP/RGP or other governance mechanisms may also apply.

```mermaid
flowchart TD
    A["Workload logs in"] --> B["Vault token"]
    C["Auth role / token policies"] --> B
    D["Vault Identity entity / groups"] --> E["Identity policies"]
    B --> F["Evaluate permissions on API path"]
    E --> F
    F --> G{"Capabilities and constraints allow?"}
    G -->|Yes| H["Forward request to secrets engine"]
    G -->|No| I["403 / Permission denied"]
```

For example, a Kubernetes role may have `token_policies=["catalog-read"]`, while the workload's Vault Identity group has `identity_policies=["catalog-metrics"]`. Effective permissions must be analyzed across both the token and Identity, not by inspecting just one field on the role.

### Are `default` and `root` like ordinary policies?

- The **`default`** policy is usually attached to tokens upon creation unless issuance is configured to exclude it. It typically provides self-service endpoints appropriate for the session/token and **does not mean** every token can read all secrets.
- The **`root`** policy provides special administrative power far beyond normal workload needs. Never use a root token to run Spring Vault in production or to verify a least-privilege policy.
- A token with only `default` generally cannot read application secrets unless corresponding permissions are granted.

Policies can be updated during operations; authorization is evaluated against the current state of the token, Identity, and applicable policies. Thus, a token with remaining TTL can still lose access to a path if permission rules change.

## 7. Principle of least privilege through three examples

### 7.1. Read only Catalog's secret

```hcl
# catalog-read.hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

A token with this policy cannot by default:

- Read `apps/kv/data/billing/config`.
- List `apps/kv/metadata/catalog`.
- Write or delete Catalog's secret.
- Administer secrets engines or auth methods.

If Catalog needs multiple keys whose paths are known in advance, prefer explicit paths rather than opening `apps/kv/data/*` across the entire system.

### 7.2. Encrypt only with one Transit key

Suppose Transit is mounted at `crypto/` with a key named `payment-key`. Policy allowing only encryption operations:

```hcl
# encrypt-only.hcl
path "crypto/encrypt/payment-key" {
  capabilities = ["update"]
}
```

This grants access to the **Transit `encrypt/` endpoint**, without allowing calls to `crypto/decrypt/payment-key` or key management at `crypto/keys/payment-key`. The client sends base64-encoded plaintext per the Transit API, and Vault performs the operation using the key managed inside the engine.

### 7.3. Issue certificates only through one PKI role

Suppose PKI is mounted at `certs/`, with an issuance role named `service-client`:

```hcl
# pki-issue.hcl
path "certs/issue/service-client" {
  capabilities = ["update"]
}
```

The capability on `issue/` allows **requesting certificate issuance** within the PKI role's constraints; it does not grant CA configuration access or arbitrary domain issuance. Configure the PKI role to restrict SANs, domains, TTL, and other attributes according to system requirements.

**Distinguish “auth role” from “secrets role”:** a workload may log in via the Kubernetes auth role `catalog-api` and then use the token to call the PKI role `service-client`. These two roles serve different purposes; ACLs control permission to call the PKI endpoint.

## 8. Verifying policies and capabilities with the Vault CLI

The commands below are intended solely for a **Vault lab** with appropriate privileges. They create no real secrets and require no real credentials in documentation.

### 8.1. Upload a policy

Suppose you saved the HCL snippet from section 7.1 in `catalog-read.hcl`. An administrator authorized to manage policies can run:

```bash
vault policy write catalog-read catalog-read.hcl
vault policy read catalog-read
vault policy list
```

`vault policy write` creates or updates the policy named `catalog-read`. This is an administrative operation that can affect active tokens using that policy; in production, apply changes through an approved review and deployment process.

### 8.2. Check the current token's permissions

```bash
vault token lookup
vault token capabilities apps/kv/data/catalog/config
vault token capabilities apps/kv/data/billing/config
vault token capabilities apps/kv/metadata/catalog
```

`vault token lookup` displays TTL, token policies, identity policies (if any), and related attributes of the current session. `vault token capabilities <path>` answers the more important question: **what capabilities does this token have on that path?**

Expected output for a token granted only Catalog permissions:

```text
apps/kv/data/catalog/config   -> read
apps/kv/data/billing/config   -> deny
apps/kv/metadata/catalog      -> deny
```

This is the **expected result** if the token has no additional policies. Effective permissions are still influenced by `default`, Identity, and other policies/constraints. When testing, do not use a root token, because root's permissions do not reflect application access.

### 8.3. Create a test token (when permitted)

From an administrative session **in the lab** with permission to issue tokens:

```bash
vault token create -policy=catalog-read -ttl=30m -display-name=catalog-lab
```

This command **may print the new token to stdout**. Never capture or paste output containing a token into reports. Some token-issuance mechanisms automatically attach `default` and remain subject to permission limits, TTL bounds, or other settings. A token created from a parent token may carry a parent/child relationship unless created as an orphan.

When using this token for practice, enter or store it only via your test environment's secure mechanism; never place it in source code. At the end of the session, revoke the token according to standard procedures so test credentials do not remain active unintentionally.

## 9. Token lifecycle: TTL, renew, and revoke

**TTL (time to live)** limits how long a token can be used. Having a TTL does not mean every token can renew itself; renewability depends on token type and configuration.

```mermaid
stateDiagram-v2
    [*] --> Issued: Auth method issues token
    Issued --> Active: Valid token
    Active --> Active: Renew succeeds (if permitted)
    Active --> Expired: TTL expires
    Active --> Revoked: Revoked with permission
    Expired --> [*]
    Revoked --> [*]
```

| State/attribute | Meaning for the application |
|---|---|
| **Issued** | Receives token after login along with fields such as `lease_duration` and `renewable` |
| **Active** | Token can be used; each operation still goes through ACL policy evaluation |
| **Renewable** | Can invoke renewal subject to TTL/max TTL and permissions; infinite renewal is not guaranteed |
| **Expired** | Token can no longer be used to call the Vault API |
| **Revoked** | Vault invalidates the token early; may affect child tokens and associated leases |
| **Orphan token** | Not tied to a parent in the usual hierarchy; token-tree revocation behaves differently |

### Service tokens and batch tokens

| Characteristic | Service token | Batch token |
|---|---|---|
| Mechanism | Stateful token managed by Vault for session tracking | Lightweight token optimized for high-volume issuance |
| Renewal | Renewable if type/configuration permits | Not renewable |
| Per-token revocation | Supports standard individual revocation | Does not support revoking individual batch tokens the same way service tokens do |
| Lifetime | Configured TTL and bounds | Typically short-lived; expires naturally when TTL ends |
| Use case | Workloads needing session management and renewal | Short-lived jobs, high-volume auth workloads suited to batch token limits |

Do not pick batch tokens just to be “faster” when the application requires renewal lifecycles, lease management, or token features that batch tokens do not support.

### Token TTL vs. secret lease TTL

Suppose Catalog uses a token with a 30-minute TTL to request dynamic credentials from the Database secrets engine with a 10-minute lease TTL:

- **30-minute Token TTL** limits how long the token can still be used to call Vault APIs if not renewed.
- **10-minute Secret lease TTL** describes the validity window of the dynamic credential issued by the Database engine and how it is renewed or revoked.
- **KV v2 version** is a static data version number, not a token or lease lifetime.

Accordingly, an expired token **does not automatically rotate static passwords** already read from KV or erase secrets held in application memory. Conversely, revoking a token can affect leases tied to that token under Vault's mechanics, so expectations around dynamic credentials must be designed explicitly.

## 10. How does Spring Vault use tokens and policies?

Spring Vault provides components across distinct layers:

| Component | Responsibility |
|---|---|
| `ClientAuthentication` | Logs in using the configured method and credentials |
| Session manager | Supplies tokens for requests, and may handle refresh/renewal depending on implementation |
| `VaultTemplate` | Calls Vault APIs using the active session/token |
| `VaultKeyValueOperations` | Uses the appropriate KV v1/v2 API format and maps data |
| Vault server | Validates token, evaluates policies/capabilities, executes engine |

There is no “Spring Vault policy” mechanism that replaces Vault ACLs. `VaultTemplate` can only perform operations that the token is actually permitted to execute.

### Java example reading a KV v2 secret

Suppose the application has already configured `VaultTemplate` via workload authentication (appropriate Kubernetes/AppRole/JWT), has KV v2 mounted at `apps/kv/`, and the token carries policy `catalog-read`:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class CatalogConfigReader {

    private final VaultKeyValueOperations kv;

    public CatalogConfigReader(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("apps/kv", KeyValueBackend.KV_2);
    }

    public String readDatabaseUsername() {
        VaultResponse response = kv.get("catalog/config");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret catalog/config is missing");
        }
        Object value = response.getData().get("dbUsername");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Secret is missing a valid dbUsername");
        }
        return (String) value;
    }
}
```

The application does not append `/v1/` or `data/` to `kv.get(...)`: `opsForKeyValue("apps/kv", KeyValueBackend.KV_2)` already defines the mount and API version. However, the policy must grant `read` on **`apps/kv/data/catalog/config`**. If the token lacks permission, Java still receives an access error even though both mount and relative path are right.

This example shows only the data-reading logic; `VaultTemplate` configuration, TLS connectivity, and token lifecycle management must be implemented separately for the runtime platform. Never hardcode a root token or long-lived token to bypass `403` errors.

### Does automatic token management change permissions?

No. Using Spring Vault's session manager to acquire new tokens, cache sessions, or renew tokens helps the application maintain **session validity**, while Vault still governs authorization. If a newly issued token comes from a role with different policies, the application's effective permissions can also change. When deploying, test behavior after re-login/renewal as well as secret reads.

## 11. Diagnosing errors: authentication, authorization, or path?

| Symptom | Likely cause | Appropriate check |
|---|---|---|
| Login rejected | Wrong workload JWT/AppRole credential, role binding mismatch | Auth mount, auth role, issuer/audience, ServiceAccount/namespace |
| Token rejected as no longer valid | TTL expired, token revoked, token not renewable | `vault token lookup` while still valid, session manager logs, and re-login mechanism |
| Login succeeds, but KV returns `403` | Missing `read` on `apps/kv/data/catalog/config` | `vault token capabilities apps/kv/data/catalog/config` with the workload token |
| Value reads work, but `list` fails | Missing `list` on `apps/kv/metadata/catalog` | Separate data and metadata policies |
| KV returns `404` | Secret missing, wrong mount, or KV v1 URL used on KV v2 | `vault secrets list -detailed`, path/mount, data version |
| Transit encrypt returns `403` | Has KV read access, but lacks `update` on `crypto/encrypt/<key>` | Check Transit endpoint ACL |
| Token has unexpected permissions | Broad token policies or identity policies, loose wildcards/roles | `vault token lookup`, entity/group policies, capabilities per path |
| Root token works while workload token fails | Root has different privileges | Verify using the application's actual token; fix least-privilege policy/role |

Recommended diagnostic sequence:

1. **Verify login:** are the auth method, auth mount, and role correct?
2. **Verify token:** does the token still have TTL, remain unrevoked, and carry expected policy metadata?
3. **Verify API path:** are the mount, `data/` vs. `metadata/`, secret name, and namespace correct?
4. **Verify capabilities:** does the workload's token have the required capability on that endpoint?
5. **Inspect sanitized logs/audit records:** use HTTP status, request type, path, and non-sensitive identifiers to isolate the cause.

Do not assume every `403` means “wrong policy”: an expired session, an invalid login request, an access condition, or an authentication misconfiguration can also be rejected. Likewise, `404` may stem from path configuration or a nonexistent secret; verify with the right permissions and context.

## 12. Practice: grant minimal access and prove it with results

Practice on a **test** Vault instance with KV v2 enabled at `lab/kv/`, a valid administrative token, and **dummy** data. Do not run these commands on production or put real tokens/secrets into commands that may be saved in shell history.

### Step 1: create sample data

```bash
# Run only if lab/kv does not exist yet and you have permission to enable engines.
vault secrets enable -path=lab/kv -version=2 kv

vault kv put -mount=lab/kv catalog/config dbUsername=lab-user
vault kv get -mount=lab/kv catalog/config
```

If the mount already exists, skip the enable command and run `vault secrets list -detailed` to confirm it is KV v2.

### Step 2: define a read-only policy

Create `catalog-lab-read.hcl` **in the practice environment** with content:

```hcl
path "lab/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

From a lab admin session with policy permissions, load the configuration:

```bash
vault policy write catalog-lab-read catalog-lab-read.hcl
```

### Step 3: issue a test token with this policy

Use a token-issuance mechanism permitted by your lab environment, such as an admin session with appropriate rights:

```bash
vault token create -policy=catalog-lab-read -ttl=15m -display-name=catalog-lesson
```

**Do not share output containing the token.** Set the new token in a separate CLI session using your lab's secure credential handling; keep your admin token available for cleanup when finished.

### Step 4: verify both granted and denied permissions

With the **test token**:

```bash
vault token capabilities lab/kv/data/catalog/config
vault token capabilities lab/kv/data/other/config
vault token capabilities lab/kv/metadata/catalog
vault kv get -mount=lab/kv catalog/config
```

If the token has no extra policies, expect:

| Check | Result |
|---|---|
| `lab/kv/data/catalog/config` | Has `read` |
| `lab/kv/data/other/config` | `deny` |
| `lab/kv/metadata/catalog` | `deny` for `list` |
| `vault kv get` Catalog key | Reads the dummy data |
| Write/delete Catalog key or read other keys | Denied unless permitted by a policy |

To compare in Java, configure `VaultTemplate` to use the lab token via the established session mechanism and call:

```java
VaultResponse value = vaultTemplate
    .opsForKeyValue("lab/kv", KeyValueBackend.KV_2)
    .get("catalog/config");
```

Both the API and the policy reference the read endpoint `lab/kv/data/catalog/config`. A good test outcome confirms that `read` works while ungranted operations are denied.

### Step 5: finish the lab

Revoke the test token using the procedure approved by your lab administrator so test credentials do not stay valid afterward. Do not use secrets engine disable as a routine cleanup step because it can delete or block access to that mount's data.

### Self-check questions

1. **Token still has TTL, yet `GET` KV returns `403`; should you renew the token first or check capabilities?** Check capabilities on the exact API path and applicable policies; remaining TTL does not grant extra permissions.
2. **Why does a `read` policy on `lab/kv/data/catalog/config` not guarantee `vault kv list` works?** Because KV v2 lists keys via the `metadata/` endpoint, which requires `list`.
3. **Which capability does Transit `encrypt/` require?** Typically `update` on the key's exact Transit endpoint.
4. **Do two auth roles that share the `catalog-lab-read` policy necessarily share the same identity?** No. Roles, login conditions, and Identity mappings are independent; sharing a policy only means sharing part of their permissions.
5. **Does changing a KV version number affect the token TTL?** No; KV data versions and token lifecycles are separate concepts.

## 13. Principles to keep in real projects

- **Use workload authentication:** Kubernetes, JWT/OIDC, or AppRole depending on context; never distribute root tokens or hardcode Vault tokens.
- **Scope permissions to actual endpoints:** KV v2 policies must distinguish `data/`, `metadata/`, and delete/undelete endpoints.
- **Isolate permissions per service:** Catalog should not be able to read Billing unless serving an approved requirement.
- **Restrict wildcards and `list`:** wildcards can widen read scope, and `list` can expose key names.
- **Design the token lifecycle:** TTL, max TTL, renewability, re-login, and revocation must fit the workload's runtime duration.
- **Verify with the application token:** use `vault token capabilities` and test actual paths using a limited-privilege token.
- **Monitor without exposing secrets:** track auth failures, `403`s, renewal failures, and lease errors; protect audit logs, and never log tokens, plaintext, or full responses.
- **Make policy changes under change control:** editing policies/roles can change permissions for running tokens; review, roll out per environment, and run regression tests.

## 14. Key takeaway

**Tokens** prove an authenticated Vault session; **policies** define which **capabilities** that session holds on corresponding **API paths**. Auth method roles help determine how tokens are issued; Vault Identity can add entity/group policies. Even an unexpired token cannot perform operations beyond its granted permissions.

In Spring Vault, `ClientAuthentication` and the session manager obtain and maintain a valid token, `VaultTemplate` sends requests, and Vault decides **allow/deny**. To access KV v2 securely, grant `read` on the exact `<mount>/data/<secret>`, grant `list` on `metadata/` only when needed, and verify behavior with a real workload token. Clearly separating tokens, policies, roles, and TTLs is the foundation for operating KV, Transit, PKI, and dynamic secrets safely.
