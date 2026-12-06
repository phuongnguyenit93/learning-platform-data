# Secrets engines and mount paths in HashiCorp Vault

In HashiCorp Vault, a **secrets engine** is the component that provides a group of secret-related capabilities: storing and reading data, issuing time-bound credentials, encrypting data, issuing certificates, and more. Each engine is **mounted** at its own path in Vault. That path is the **mount path**: the starting point that applications or CLI commands use to call the engine.

This is foundational knowledge when using **Spring Vault**: for `VaultTemplate` to read the right secret, the application must know which engine is enabled, where it is mounted, which API version is used, and what permissions the token has on the corresponding path.

## 1. Learning objectives

After this lesson, you can:

- Distinguish between **secrets engine type**, **mount path**, and **the resource path inside the engine**.
- List, enable, and use an engine at a mount path of your choice.
- Explain why KV v1 and KV v2 have different HTTP API paths even though both store key–value data.
- Relate mount paths to Vault policies and how Spring Vault calls `VaultTemplate`.
- Recognize common misunderstandings that lead to `403`, `404`, or reading from the wrong engine.

## 2. What is a secrets engine really?

Vault provides multiple secrets engines, each with its own API surface and lifecycle rules:

| Engine | Typical use case | Common resources |
|---|---|---|
| **KV (Key/Value)** | Store secrets supplied by applications or operators | Data paths, versions, metadata |
| **Database** | Issue dynamic database accounts by role | `creds/<role>`, credential lease |
| **Transit** | Encrypt/decrypt, sign, or verify signatures without returning encryption keys to the application | `keys/<key>`, `encrypt/<key>`, `decrypt/<key>` |
| **PKI** | Issue and manage X.509 certificates | `issue/<role>`, CA, CRL |
| **Cloud credentials** | Issue cloud provider credentials or access according to configuration | Roles, credentials, leases depending on the engine |

**A secrets engine is not just a flat file store.** It is a service with APIs and access control rules. KV mainly manages static data, whereas engines such as Database can **generate dynamic secrets** and issue leases to revoke them upon expiration.

A single Vault instance can enable **multiple instances of the same engine type**. For example, both `team-a/kv/` and `team-b/kv/` can be KV v2, while keeping the data and configuration of the two mounts separate.

### Secrets engine vs. authentication method

An authentication method (for example, AppRole, Kubernetes, JWT) helps a workload **log in and obtain a token**. A secrets engine uses that token to **perform operations on secrets**. Distinguish the two mount types:

| Mount type | Example path | Function |
|---|---|---|
| Auth method | `auth/kubernetes/`, `auth/approle/` | Authenticate workloads, issue tokens |
| Secrets engine | `team-a/kv/`, `crypto/`, `pki/` | Store, issue, or process secrets |

A token issued after authentication still needs a **policy allowing** access to each secrets engine API. Logging in successfully does not automatically allow reading all secrets.

## 3. Mount path: the API routing prefix

When enabling a secrets engine, Vault registers it under a **unique mount path**. For example:

```text
Mount path: team-a/kv/
Engine:     kv, version 2
Secret:     apps/catalog

Logical secret path = mount path + path inside engine
                    = team-a/kv/ + apps/catalog
```

A mount path is **not** an OS directory path and **not** the Vault server URL. It is a prefix within Vault's API space. The server address might be `https://vault.example.internal:8200`, while API paths typically begin with `/v1/`.

Vault identifies the engine from the mount path, then forwards the remaining path to the engine for handling:

```mermaid
flowchart LR
    A["Java Application / Vault CLI"] --> B["Vault HTTP API"]
    B --> C{"Mount path"}
    C -->|"team-a/kv/"| D["KV v2"]
    C -->|"crypto/"| E["Transit"]
    C -->|"certs/"| F["PKI"]
    D --> G["Data and versions"]
    E --> H["Encrypt / decrypt"]
    F --> I["Certificates"]
```

**Example:** `crypto/` is the Transit mount path, while `encrypt/payment-key` is the action and key inside the engine. Combined, they form `crypto/encrypt/payment-key`.

A few notes about mount paths:

1. Names such as `secret/`, `kv/`, and `crypto/` are only **conventions**, not mandatory names. Do not assume every environment has a `secret/` mount.
2. A mount path can have multiple segments, such as `apps/prod/kv/`; it must not overlap with an existing mount in a way that causes routing conflicts.
3. Renaming, disabling, or replacing a mount affects the API URLs, policies, and applications that depend on it; manage it as a risky infrastructure change.
4. In environments using Vault namespaces, the mount path is resolved **within the selected namespace**. Namespace and mount path are two distinct concepts.

## 4. Inspecting and enabling a secrets engine

The following practice assumes you have the Vault CLI, a running test Vault instance, and a token with sufficient privileges to manage mounts. **Do not run engine enable/disable operations on shared or production environments without a change process.**

Check Vault status and existing engines:

```bash
vault status
vault secrets list
vault secrets list -detailed
```

`vault secrets list` shows the mount path and engine type, while `-detailed` provides additional configuration details. For KV, the configuration section may indicate `version=2`.

Enable a KV v2 engine at a mount path chosen by your team:

```bash
vault secrets enable -path=team-a/kv -version=2 kv
```

Here:

- The trailing `kv` is the **engine type**.
- `-path=team-a/kv` is the **mount path**, where Vault receives requests for this instance.
- `-version=2` selects KV **v2**, supporting versions/metadata as well as soft delete, undelete, and destroy operations.

You can enable an independent Transit instance:

```bash
vault secrets enable -path=crypto transit
```

At this point, `team-a/kv/` and `crypto/` are two different mounts serving different purposes. If a mount already exists, inspect its type and configuration before changing anything; do not re-enable at the same path.

The command `vault secrets disable <mount>` **disables the mount and can make data managed by the engine inaccessible**. Do not use this command as a routine cleanup step on environments containing data you need to keep.

## 5. KV v1 and KV v2 paths

This is one of the easiest points to confuse when a Java application accesses Vault.

### 5.1. KV v1

KV v1 provides simple read, write, and delete operations. If mounted at `legacy/` and the secret has logical path `apps/catalog`, the read API is:

```http
GET /v1/legacy/apps/catalog
```

KV v1 does not provide a mechanism for managing **secret versions** like KV v2 does.

### 5.2. KV v2

KV v2 adds an API layer to separate data, metadata, and version operations:

| Purpose | API path under mount `team-a/kv/` | Notes |
|---|---|---|
| Read/write data | `team-a/kv/data/apps/catalog` | API includes the `data/` segment |
| View metadata or list keys | `team-a/kv/metadata/apps/catalog` or corresponding prefix | Metadata permissions and data read permissions are independent |
| Soft delete version | `team-a/kv/delete/apps/catalog` | Can be recovered if not yet destroyed |
| Undelete version | `team-a/kv/undelete/apps/catalog` | Depends on the version still existing |
| Permanently delete version | `team-a/kv/destroy/apps/catalog` | Destroyed versions cannot be recovered |

For KV v2:

```http
GET /v1/team-a/kv/data/apps/catalog
```

For the KV v2 data read API, the response body has a `data` layer containing the secret data and a `metadata` layer describing the version:

```json
{
  "data": {
    "data": {
      "username": "demo-user",
      "password": "EXAMPLE_ONLY"
    },
    "metadata": {
      "version": 1
    }
  }
}
```

The snippet above only illustrates the relevant fields; actual responses include additional metadata and outer wrapper fields.

Use the Vault CLI with the logical path so the CLI handles calling the API according to the KV version:

```bash
vault kv put -mount=team-a/kv apps/catalog username=demo-user password=EXAMPLE_ONLY
vault kv get -mount=team-a/kv apps/catalog
vault kv metadata get -mount=team-a/kv apps/catalog
```

The value `EXAMPLE_ONLY` is dummy data for a test environment. Do not enter real secrets into commands that may be recorded in shell history or operation logs; for real data, use a secure secret-loading method approved by your organization.

**Distinguish the two ways of calling:** The CLI `vault kv get -mount=team-a/kv apps/catalog` takes the logical path `apps/catalog`. By contrast, the raw KV v2 HTTP API requires the `data/` segment in the URL. If you manually add `data/` when a library already handles KV v2, the request can read the **wrong secret name** or return `404`.

## 6. Mount paths relate directly to policies

Vault evaluates permissions on the **actual API path**, not just on the secret name seen in the CLI. Therefore, KV v2 requires policies tailored to `data/` and `metadata/`.

Example policy that only allows reading the Catalog application's secret:

```hcl
path "team-a/kv/data/apps/catalog" {
  capabilities = ["read"]
}
```

If you need to allow **listing** keys under `apps/`, grant separate permissions on the corresponding metadata API:

```hcl
path "team-a/kv/metadata/apps" {
  capabilities = ["list"]
}

path "team-a/kv/metadata/apps/*" {
  capabilities = ["list"]
}
```

Having `read` on `data/apps/catalog` does not imply `list` permission on other keys; likewise, `list` permission on metadata does not automatically allow reading secret values. On KV v2 paths, `put`, delete, undelete, and destroy operations require different capabilities: `create`/`update`, `delete`, or `update` depending on the specific API.

Check the capabilities the current token has on the required paths:

```bash
vault token capabilities team-a/kv/data/apps/catalog
vault token capabilities team-a/kv/metadata/apps
```

In practice, Spring Vault's token usually comes from a workload authentication mechanism such as Kubernetes or AppRole. A sound flow is:

1. The workload authenticates, and Vault issues a token with assigned policies.
2. `VaultTemplate` sends the token when calling the API at the mount path.
3. Vault checks the policy for the **exact endpoint** before letting the engine perform the operation.

Choose least-privilege permissions matching actual usage: a service that only reads configuration should not have `destroy`, `delete`, or `sys/mounts` administrative permissions.

## 7. Integrating mount paths with Spring Vault

**Spring Vault** is a Java library that provides `VaultTemplate` and operations for working with the Vault API. In the example below, Vault already has KV v2 at `team-a/kv/` and the logical secret `apps/catalog`.

### 7.1. Minimal client configuration for a test environment

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class DemoVaultConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(URI.create("http://127.0.0.1:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = System.getenv("VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing VAULT_TOKEN for the demo environment");
        }
        return new TokenAuthentication(token);
    }
}
```

The example uses a pre-existing token to make the relationship between client, policy, and mount path easy to observe. **In production**, the application should integrate workload-appropriate authentication with TLS, token/lease lifecycle management, and least-privilege policies; do not put tokens in source code or committed configuration files.

### 7.2. Reading KV v2 with dedicated operations

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class CatalogSecretReader {

    private final VaultKeyValueOperations kv;

    public CatalogSecretReader(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("team-a/kv", KeyValueBackend.KV_2);
    }

    public String readUsername() {
        VaultResponse response = kv.get("apps/catalog");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret apps/catalog not found");
        }

        Object username = response.getData().get("username");
        if (!(username instanceof String)) {
            throw new IllegalStateException("Secret is missing a valid username field");
        }
        return (String) username;
    }
}
```

Explanation of the three parts that must align:

| Component | Value in example | Meaning |
|---|---|---|
| Vault server | `http://127.0.0.1:8200` | Vault service address in the demo environment |
| Mount path | `team-a/kv` | Passed to `opsForKeyValue(...)` |
| Secret path | `apps/catalog` | Passed to `get(...)`, relative to the mount |

`KeyValueBackend.KV_2` tells Spring Vault to use the KV v2 API. This operations interface handles the `data/` segment and unwraps the corresponding response layer, so the application **does not** pass `team-a/kv/data/apps/catalog` to `kv.get(...)`.

For KV v1, use `KeyValueBackend.KV_1` and the corresponding mount. You cannot fix a KV v1/v2 mismatch simply by renaming the mount path.

### 7.3. When calling the API via `VaultTemplate.read(...)`

Low-level operations such as `VaultTemplate.read(String path)` work directly with the **API path** you supply. Therefore, if you read KV v2 using the low-level API, the path is:

```java
VaultResponse raw = vaultTemplate.read("team-a/kv/data/apps/catalog");
```

The low-level response has nested `data` layers matching the KV v2 HTTP API structure. For applications performing standard KV reads/writes, `opsForKeyValue` is a clearer choice and helps avoid constructing the wrong path manually.

**Distinguish Spring Vault from Spring Cloud Vault:** Spring Cloud Vault includes a mechanism to automatically load configuration into the Spring Environment. This lesson uses Spring Vault and `VaultTemplate` directly; configuring `spring.cloud.vault.*` alone does not automatically replace setting up a standalone Spring Vault client.

## 8. Mount paths for Transit, PKI, and dynamic secrets

Mount path rules also apply to other engines, though the path **after the mount** is defined by each engine.

| Mounted engine | Sample API (excluding `/v1/`) | Meaning |
|---|---|---|
| Transit at `crypto/` | `crypto/encrypt/payment-key` | Encrypt using the Vault-managed key `payment-key` |
| Transit at `crypto/` | `crypto/decrypt/payment-key` | Decrypt valid ciphertext for the key |
| PKI at `certs/` | `certs/issue/service-role` | Request certificate issuance by role |
| Database at `db/` | `db/creds/reporting` | Request dynamic credentials for role `reporting` |

For example, a policy that only allows an application to use the Transit encrypt operation:

```hcl
path "crypto/encrypt/payment-key" {
  capabilities = ["update"]
}
```

Permission to perform `encrypt` does not automatically imply permission to `decrypt`, manage keys, or issue certificates. With PKI and Database, the engine role defines what kind of certificate or account can be issued; policies still determine which APIs the client may call.

Engines that issue dynamic secrets typically also return a **lease ID**, a duration (**TTL**), and information on whether it can be renewed or revoked. Conversely, **a KV v2 secret does not automatically become a leased credential just because the token reading it has a TTL**. You must distinguish:

- **Token TTL:** the lifetime of the workload's authentication token.
- **Secret lease TTL:** the lifetime of a dynamic secret issued by an engine; it may need renewal or revocation.
- **KV version:** the content version of a key in KV v2; not a lease.

Making this distinction helps avoid design mistakes such as assuming that token expiration will automatically clear static passwords already read into application memory.

## 9. Organizing mount paths in a multi-service system

An illustrative layout:

```text
Selected Vault namespace / environment
├── platform/kv/         (KV v2: restricted shared secrets)
├── catalog/kv/          (KV v2: Catalog secret configuration)
├── billing/kv/          (KV v2: Billing secret configuration)
├── crypto/              (Transit: encryption keys via API)
├── certs/               (PKI: service certificates)
└── db/                  (Database: dynamic credentials)
```

An actual structure should follow the organization's ownership boundaries, environments, and policies. A few principles:

1. **Intentional mount names.** For example, `catalog/kv/` identifies the owning unit; applications should still obtain the mount path from deployment configuration rather than hardcoding it throughout source code.
2. **Isolate permissions by workload.** Catalog's token should not have permission to read Billing secrets just because they share a Vault server.
3. **Do not confuse namespace, mount, and secret key.** These are three different organizational layers; the same path in another namespace can point to different data.
4. **Control mount changes.** When migrating from `secret/` to `catalog/kv/`, coordinate updates to policies, application configuration, operational procedures, and tests.
5. **Monitor access without exposing secrets.** Audit logs, error metrics, and alerts should reflect API paths, response statuses, and appropriate identities; avoid logging tokens, plaintext, or full responses containing secrets.

## 10. Troubleshooting wrong mount paths and access permissions

| Symptom | Causes to check | Resolution |
|---|---|---|
| `404` when reading KV | Mount does not exist, wrong key name, using KV v1 API on KV v2, or version deleted | Run `vault secrets list -detailed`; check mount, version, and key; test `vault kv get -mount=...` |
| `403` permission denied | Token lacks capability on the actual API path | Check policy, `vault token capabilities`, and `data/`/`metadata/` paths |
| Can read secret but cannot list keys | Has `read` on `data/` but lacks `list` on `metadata/` | Grant `list` permission within the required scope |
| KV CLI command works, but `VaultTemplate.read(...)` does not return expected data | CLI automatically translates KV v2 paths, while the low-level API requires the full path | Use `opsForKeyValue` with the right backend, or include `/data/` when calling the low-level API |
| Same key returns different data across two environments | Wrong Vault server, namespace, or mount path | Check endpoint, namespace, and workload deployment configuration |
| Token is valid, but Transit/PKI calls fail | Policy only grants KV permissions or targets the wrong engine endpoint | Check permissions on `encrypt/`, `decrypt/`, `issue/`, etc., matching the actual API |

**Short diagnostic sequence:** (1) confirm Vault server and namespace, (2) confirm mount path and engine type/version, (3) confirm resource path, (4) check token capabilities on the API path, (5) confirm the library is using the right API type. Only after verifying those should you inspect logs or audit events (with sensitive data redacted) to investigate deeper causes.

## 11. Verified practice

In a **test** Vault instance with an appropriate token:

1. Run `vault secrets list -detailed`; choose an existing KV v2 mount or enable `lab/kv` with `vault secrets enable -path=lab/kv -version=2 kv`.
2. Write sample data: `vault kv put -mount=lab/kv demo/service username=lab-user`.
3. Read it back: `vault kv get -mount=lab/kv demo/service`. Verify the CLI displays the value `lab-user` and version metadata.
4. Predict the correct HTTP endpoint: `GET /v1/lab/kv/data/demo/service`. Explain why `GET /v1/lab/kv/demo/service` is not the KV v2 data read endpoint.
5. Create a read-only policy for `lab/kv/data/demo/service`, attach it to a restricted test token, and verify that reading succeeds while writing or reading other keys fails.
6. In Spring Vault, configure `opsForKeyValue("lab/kv", KeyValueBackend.KV_2)` and call `get("demo/service")`. Confirm the result matches step 3; try using the wrong backend in a **lab environment** to observe the path difference.

Success means you can accurately identify the **engine**, **mount path**, **secret path**, **API path**, and **capability** for each operation, and explain `VaultTemplate`'s role in calling the corresponding API.

## 12. Key takeaway

**The secrets engine determines which operations can be performed; the mount path determines which instance is called; the path after the mount identifies the specific resource or action.** Vault policies apply to API paths and the workload's token, while Spring Vault lets Java applications invoke APIs in the manner suited to each engine. With KV v2, always remember the difference between the **logical secret path** (`apps/catalog`) and the **API path** (`team-a/kv/data/apps/catalog`).
