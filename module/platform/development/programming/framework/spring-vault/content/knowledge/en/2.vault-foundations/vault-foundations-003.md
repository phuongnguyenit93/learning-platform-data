# Logical paths, API prefixes, and relative paths in HashiCorp Vault

When a Java application accesses HashiCorp Vault, the same secret can appear in several path forms: the logical path named by the development team, the HTTP URL with `/v1/`, the path under a KV v2 mount with `data/` added, the path in an ACL policy, and the `get(...)` argument in Spring Vault. If these parts are combined incorrectly, the application may receive `404`, `403`, or call a different resource than intended.

This lesson belongs to the **Vault Foundations** section of **Spring Vault**. Its focus is clearly identifying **which part of a path belongs to the server, the API, the secrets engine, the secret, and the client library**. From there, you can use `VaultTemplate` accurately, configure least-privilege access for workloads, and prepare for upcoming topics on KV secrets, token/lease lifecycles, Transit encryption, PKI, and integration testing.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **Vault server URL**, **API prefix `/v1/`**, **mount path**, **engine operation path**, and **resource relative path**.
- Convert a secret path across Vault CLI syntax, HTTP API, ACL policy, and Spring Vault.
- Understand why KV v1 and KV v2 use different API paths even when the logical secret name is identical.
- Know when you must pass `data/` or `metadata/`, and when the library adds them automatically.
- Diagnose common errors caused by wrong prefix concatenation, overlapping mounts, namespace confusion, or missing permissions on the API path.

## 2. Anatomy of a Vault path

Suppose a system has Vault at `https://vault.example.internal:8200`, the **KV v2** secrets engine is mounted at `team/kv/`, and the secret for the Catalog application lives at `services/catalog`.

```text
Vault server URL:            https://vault.example.internal:8200
HTTP API version prefix:     /v1/
Secrets engine mount path:   team/kv/
KV v2 operation segment:     data/
Secret relative path:        services/catalog
                             -----------------------------------------
HTTP request path:           /v1/team/kv/data/services/catalog
Full request URL:            https://vault.example.internal:8200/v1/team/kv/data/services/catalog
```

Viewed layer by layer:

```mermaid
flowchart LR
    A["Vault server\nhttps://vault.example.internal:8200"] --> B["API prefix\n/v1/"]
    B --> C["Mount\nteam/kv/"]
    C --> D["KV v2 API\ndata/"]
    D --> E["Secret path\nservices/catalog"]
    E --> F["Read data version per token permissions"]
```

For KV v2 data reads, you can express the conceptual formula:

```text
HTTP URL = Vault server URL + /v1/ + mount path + data/ + secret relative path
```

**This formula does not apply verbatim to every secrets engine.** The `data/` segment belongs specifically to the KV v2 API. Transit has operations such as `encrypt/`, PKI has `issue/`, and other engines use different paths. Furthermore, the path itself does not grant access: Vault must also authenticate the token and evaluate policies.

### Terminology table

| Component | Example | Who decides? | Role |
|---|---|---|---|
| Vault server URL | `https://vault.example.internal:8200` | Infrastructure deployment | Host and port the client connects to |
| HTTP API prefix | `/v1/` | Vault's API interface | Prefix for HTTP endpoints |
| Mount path | `team/kv/` | Administrator when enabling the engine | Routes requests to the secrets engine instance |
| Engine API segment | `data/`, `metadata/` | Engine API, for KV v2 | Selects the operation type on the engine |
| Secret relative path | `services/catalog` | Secret-owning team | Resource name inside the mount |
| Full API path | `team/kv/data/services/catalog` | Mount + endpoint combined | Path Vault processes after the `/v1/` prefix |
| ACL policy path | `team/kv/data/services/catalog` | Policy declared by administrator | Path evaluated when checking capabilities |

In some Vault documentation, the term **logical path** can refer to *the entire logical path inside Vault* such as `team/kv/data/services/catalog`, i.e., everything after `/v1/`. In the context of the CLI or KV read APIs, learners often call `services/catalog` the *logical secret path* — the secret name relative to the mount. Because the terminology is used at multiple layers, this lesson explicitly writes **API path** or **secret relative path** whenever needed to avoid confusion.

## 3. The `/v1/` API prefix: present in HTTP URLs, never duplicated

HashiCorp Vault exposes an HTTP API with the `/v1/` prefix. Example KV v2 read request:

```http
GET /v1/team/kv/data/services/catalog
X-Vault-Token: <VAULT_TOKEN>
```

The server address is the part before `/v1/`; the `/v1/` prefix is used by the HTTP API. Typically, client configuration specifies only the base URL:

```text
https://vault.example.internal:8200
```

Then the client or Vault library takes responsibility for constructing the endpoint URL.

**Do not manually prepend `/v1/` to arguments of `VaultTemplate.read(...)` or `VaultTemplate.write(...)`.** These APIs expect the Vault path so the client can build the request; `VaultTemplate` already handles the HTTP API prefix. Passing `v1/team/kv/...` into the method can cause the client to mistakenly call `/v1/v1/team/kv/...`.

```java
// Correct with the low-level VaultTemplate API:
VaultResponse raw = vaultTemplate.read("team/kv/data/services/catalog");

// Wrong concatenation: /v1/ is an HTTP prefix managed by the Vault client.
// vaultTemplate.read("v1/team/kv/data/services/catalog");
```

Conversely, if you send an HTTP request manually with a tool like `curl`, you must include `/v1/` in the URL:

```bash
curl --silent --show-error \
  --header "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/team/kv/data/services/catalog"
```

In this command, `VAULT_ADDR` should look like `https://vault.example.internal:8200` and **have no trailing `/v1`**. The example uses an environment variable for illustration; do not print token values to logs or documentation.

## 4. Mount path and relative path: boundary of responsibility

The **mount path** identifies the secrets engine instance; the **relative path** identifies the resource or operation within that engine. For example, a single Vault instance can enable two separate KV v2 engines:

```text
catalog/kv/             (KV v2)
  └── apps/config

billing/kv/             (KV v2)
  └── apps/config
```

Both secrets share the relative path `apps/config`, yet their data and policies can be completely different because they belong to **two different mounts**. A relative path alone is **not enough** to identify a secret across Vault.

Example application-side configuration:

| Application | Mount path | Secret relative path | KV v2 HTTP read path |
|---|---|---|---|
| Catalog | `catalog/kv` | `apps/config` | `/v1/catalog/kv/data/apps/config` |
| Billing | `billing/kv` | `apps/config` | `/v1/billing/kv/data/apps/config` |

A mount path can contain multiple segments, such as `platform/prod/kv/`; slashes in a mount do not imply OS directories. When an administrator registers a mount, Vault uses that prefix for API routing.

### Do not rely on default names

Names like `secret/`, `kv/`, `transit/`, and `pki/` are merely configuration choices. There is no guarantee that KV v2 always lives at `secret/` or Transit always lives at `transit/`.

In a lab with appropriate permissions, inspect mounts with:

```bash
vault secrets list
vault secrets list -detailed
```

The output lets you verify the *mount path*, engine type, and, for KV, version settings. Even a path named `kv/` is not proof that it is KV v2 without checking the configuration.

## 5. KV v1 and KV v2: same secret name, different APIs

Suppose the secret relative path is `apps/catalog`. The two KV engines map the API differently.

### 5.1. KV v1: API goes straight to the secret

If KV **v1** is mounted at `legacy/`, the read API is:

```http
GET /v1/legacy/apps/catalog
```

Component breakdown:

```text
 /v1/  +  legacy/  +  apps/catalog
prefix    mount      relative path
```

### 5.2. KV v2: includes operation control segments

If KV **v2** is mounted at `team/kv/`, the data read API is:

```http
GET /v1/team/kv/data/apps/catalog
```

Common segments in the KV v2 API:

| Task | API path under mount `team/kv/` | Typical HTTP method |
|---|---|---|
| Read secret version | `team/kv/data/apps/catalog` | `GET` |
| Write new data version | `team/kv/data/apps/catalog` | `POST` or `PATCH` depending on capability/update mode |
| View secret metadata | `team/kv/metadata/apps/catalog` | `GET` |
| List secrets under `apps/` | `team/kv/metadata/apps` | `LIST` or `GET ?list=true` |
| Soft delete specific versions | `team/kv/delete/apps/catalog` | `POST` |
| Undelete non-destroyed versions | `team/kv/undelete/apps/catalog` | `POST` |
| Permanently destroy selected versions | `team/kv/destroy/apps/catalog` | `POST` |

In KV v2, `data/`, `metadata/`, `delete/`, `undelete/`, and `destroy/` are **segments defined by the engine's API**. They are not segments applications add to logical secret names.

Reading a specific version uses a query parameter:

```http
GET /v1/team/kv/data/apps/catalog?version=2
```

Here, `version=2` is the **KV content version** of the key, not `/v1/` in the HTTP API prefix. Even for KV v2, Vault's HTTP endpoints still live under `/v1/`. Keep these two version numbers from different concepts separate.

### 5.3. Why does the CLI look shorter than the HTTP API?

The Vault CLI provides task-level `vault kv` commands:

```bash
vault kv put -mount=team/kv apps/catalog username=demo
vault kv get -mount=team/kv apps/catalog
vault kv metadata get -mount=team/kv apps/catalog
vault kv list -mount=team/kv apps
```

In these commands:

- `team/kv` is the mount path.
- `apps/catalog` or `apps` is the **relative** path specified inside the mount.
- The CLI checks the KV backend type/version to invoke the right endpoint, including `data/` and `metadata/` in the underlying KV v2 API.

Do not copy the raw string `apps/catalog` from a CLI command and append it directly after `/v1/team/kv/` when calling the KV v2 HTTP API. Conversely, when calling a high-level API that already understands KV v2, do not manually insert `data/` into the secret name.

## 6. Comparing the same operation across five interfaces

With KV v2 at `team/kv/` and secret `apps/catalog`, the **data read** operation is written as follows:

| Interface | Syntax | Has `/v1/`? | Who adds `data/`? |
|---|---|---|---|
| HTTP API | `GET /v1/team/kv/data/apps/catalog` | Yes | HTTP API caller |
| Vault CLI | `vault kv get -mount=team/kv apps/catalog` | Not shown | CLI |
| ACL policy | `path "team/kv/data/apps/catalog"` | No | Policy author |
| `VaultTemplate.read(...)` | `read("team/kv/data/apps/catalog")` | No | Developer |
| `VaultTemplate.opsForKeyValue(..., KV_2)` | `get("apps/catalog")` with mount `team/kv` | No | Spring Vault |

**Practical rule:** Before using a path, determine **whether the API expects a mount path or a relative path**, and **whether the `data/` operation segment is already handled by the library**. There is no universal “just add `data/`” rule for all APIs.

## 7. Spring Vault: which method takes which kind of path?

`VaultTemplate` is the central Spring Vault client. The same secret can be accessed via the low-level API or via KV-specialized operations.

### 7.1. `VaultTemplate.read(...)`: expects the internal Vault API path

With `read(String path)`, the client constructs the HTTP request from the path you provide. The path passed in **has no host, port, or `/v1/` prefix**:

```java
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class RawKvReader {

    private final VaultTemplate vaultTemplate;

    public RawKvReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public VaultResponse readRaw() {
        return vaultTemplate.read("team/kv/data/apps/catalog");
    }
}
```

For KV v2, the HTTP response has a `data` layer containing *secret data* and *version metadata*. Simplified response example:

```json
{
  "data": {
    "data": {
      "username": "demo"
    },
    "metadata": {
      "version": 1
    }
  }
}
```

When reading at the low level, `VaultResponse.getData()` gives you the outer `data` map; the nested `data` field inside it holds the secret's key/value pairs. For regular KV data, handling this wrapper layer manually is error-prone.

### 7.2. `opsForKeyValue(..., KV_2)`: uses the secret relative path

Spring Vault provides a dedicated KV API and supports distinguishing backend versions:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class CatalogCredentialReader {

    private final VaultKeyValueOperations kv;

    public CatalogCredentialReader(VaultTemplate vaultTemplate) {
        // KV v2 mount path, without /v1/ or /data/.
        this.kv = vaultTemplate.opsForKeyValue("team/kv", KeyValueBackend.KV_2);
    }

    public String readUsername() {
        // Relative path inside the mount, without the mount name.
        VaultResponse response = kv.get("apps/catalog");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret apps/catalog not found");
        }

        Object username = response.getData().get("username");
        if (!(username instanceof String)) {
            throw new IllegalStateException("Secret does not contain a valid username");
        }
        return (String) username;
    }
}
```

Key points of the example:

1. `opsForKeyValue("team/kv", KeyValueBackend.KV_2)` identifies the **mount** and **KV API type**.
2. `kv.get("apps/catalog")` accepts the **secret relative path**.
3. Spring Vault constructs the corresponding KV v2 endpoint, calls the Vault API, and returns a `VaultResponse` whose key/value data has already been unwrapped by the specialized operations.

Do not call `kv.get("team/kv/data/apps/catalog")`: doing so puts both the mount and API segment where only a relative path belongs. That can make the client query the wrong secret or fail.

For KV v1:

```java
VaultKeyValueOperations legacy =
        vaultTemplate.opsForKeyValue("legacy", KeyValueBackend.KV_1);

VaultResponse data = legacy.get("apps/catalog");
```

The relative path is still `apps/catalog`, while KV v1 operations use the appropriate API without the `data/` segment.

### 7.3. Vault address and authentication are independent configurations

Suppose `VaultTemplate` is configured with a `VaultEndpoint` pointing to `https://vault.example.internal:8200` and a workload-appropriate `ClientAuthentication`. **The endpoint specifies the Vault server**; **authentication specifies how to obtain the token**; **`opsForKeyValue` specifies the engine mount**; and `get(...)` specifies the secret.

```text
VaultEndpoint           -> https://vault.example.internal:8200
ClientAuthentication    -> Kubernetes / AppRole / JWT / suitable method
Session/Token           -> token used for requests
KV operations mount     -> team/kv (KV v2)
get(relativePath)       -> apps/catalog
Vault HTTP request      -> GET /v1/team/kv/data/apps/catalog
```

Do not bake `/v1/`, `team/kv/`, or `data/` into the Vault server URL for “convenience.” Doing so mixes configuration layers and makes it hard to change mounts or switch between KV v1 and v2.

## 8. ACL policies check the API path, not the short CLI name

Vault ACL policies declare paths **without the `/v1/` prefix**. For the `team/kv/` KV v2 example:

```hcl
path "team/kv/data/apps/catalog" {
  capabilities = ["read"]
}
```

If the application also needs to list keys under `apps/`, the policy must add permission on the appropriate metadata endpoint:

```hcl
path "team/kv/metadata/apps" {
  capabilities = ["list"]
}
```

Because KV v2 separates data and metadata APIs, `read` permission on `team/kv/data/apps/catalog` **does not automatically grant** `list` permission on `team/kv/metadata/apps`.

Check capabilities for the workload's actual token:

```bash
vault token capabilities team/kv/data/apps/catalog
vault token capabilities team/kv/metadata/apps
```

Do not write KV v2 read policies like this:

```hcl
# Wrong for KV v2 data reads: missing data/.
# path "team/kv/apps/catalog" { capabilities = ["read"] }

# Wrong: /v1/ is not part of an ACL path.
# path "v1/team/kv/data/apps/catalog" { capabilities = ["read"] }
```

Even when a token logs in successfully via Kubernetes or AppRole, Vault still evaluates permissions on the actual endpoint requested. Code paths, API paths, and policies must match to enforce the principle of **least privilege**.

## 9. Auth methods, Transit, PKI: same `/v1/`, different operation paths

The concepts of server URL, `/v1/`, and mount also apply to other APIs. What comes **after the mount** is the contract of each engine or auth method:

| Component | Example mount path | Logical endpoint (no `/v1/`) | HTTP path |
|---|---|---|---|
| Kubernetes auth | `auth/k8s/` | `auth/k8s/login` | `/v1/auth/k8s/login` |
| AppRole auth | `auth/approle/` | `auth/approle/login` | `/v1/auth/approle/login` |
| Transit | `crypto/` | `crypto/encrypt/payment-key` | `/v1/crypto/encrypt/payment-key` |
| PKI | `certs/` | `certs/issue/service-role` | `/v1/certs/issue/service-role` |
| Database | `database/` | `database/creds/reporting` | `/v1/database/creds/reporting` |
| KV v2 | `team/kv/` | `team/kv/data/apps/catalog` | `/v1/team/kv/data/apps/catalog` |

An auth method is managed as an **auth mount**, typically under `auth/`, while secrets engines use separate mounts. In Vault, `auth/k8s/login` means **the path of a login endpoint**, not a secret named `login`.

### Transit example

Transit is mounted at `crypto/`, with a key named `payment-key`. The encryption API uses the endpoint:

```http
POST /v1/crypto/encrypt/payment-key
Content-Type: application/json
X-Vault-Token: <VAULT_TOKEN>

{
  "plaintext": "SGVsbG8="
}
```

In this example, `plaintext` is a base64-encoded sample string. Transit performs encryption using a key stored in Vault; the path `encrypt/payment-key` describes **operation + key name**, not a KV relative path. Policies typically require the `update` capability on `crypto/encrypt/payment-key`. Changing the mount from `crypto/` to `security/crypto/` changes the endpoint prefix and policy path accordingly.

### PKI example

PKI mounted at `certs/` can issue certificates for role `service-role` via `certs/issue/service-role`. This is a **certificate issuance API**; do not assume `issue/` is a folder containing KV secrets. Depending on the engine version and configuration, the role/endpoint also enforces rules on domain names, TTLs, and issuance policies.

## 10. Namespaces and context: same path may not mean same data

In Vault editions that support **namespaces**, clients can select a namespace via configuration or the `X-Vault-Namespace` header. The mount path is resolved **within the active namespace**, so two namespaces can share the same mount name and relative path while holding different data.

```text
Namespace: team-a/
  team/kv/data/apps/catalog  -> team-a's secret

Namespace: team-b/
  team/kv/data/apps/catalog  -> team-b's secret
```

A namespace is neither the `/v1/` API prefix nor the relative path `apps/catalog`. Do not “fix” a secret path by manually prepending the namespace to `kv.get(...)` when the client already configures the namespace. Before concluding “wrong secret read,” check the Vault server, namespace, mount path, and secret relative path together.

In multi-environment systems, also verify the **deployment profile** and token permissions. The same path can lead to different instances across dev, staging, and production.

## 11. Standardizing paths in a Java application

A maintainable design configures the mount path per environment and keeps relative secret names in business code or controlled configuration:

```yaml
# Example application configuration file; contains no tokens or passwords.
app:
  vault:
    kv-mount: team/kv
    catalog-secret: apps/catalog
```

When using Spring Vault directly, the application reads these two values to create KV operations for the verified backend. Define the configuration contract explicitly:

- `kv-mount` takes the **mount path**, e.g. `team/kv`; no `/v1/` or `data/`.
- `catalog-secret` takes the **relative path inside the mount**, e.g. `apps/catalog`; do not repeat `team/kv`.
- The KV backend version is specified by configuration/infrastructure, e.g. `KV_2`; do not infer it from the name `kv`.

### Rules to prevent path assembly bugs

1. **Do not build URLs manually** from multiple config strings when the library already provides operations for the engine. Let the library handle `/v1/` and API-specific segments.
2. **Choose a slash (`/`) convention** for mount and secret path configuration, such as no leading `/` and no trailing `/` for regular keys; validate inputs before use.
3. **Do not accept arbitrary end-user paths** to query Vault if the application is designed to read only a fixed set of secrets. Building paths from untrusted input can widen the range of queried resources.
4. **Do not decode or concatenate segments arbitrarily.** Special characters such as `?`, `#`, `%`, or spaces carry meaning in URLs. When encoding is needed, use the library/HTTP client's endpoint contract APIs rather than manual string manipulation.
5. **Check case sensitivity and actual key names.** Do not assume `Apps/Catalog` and `apps/catalog` are the same secret.
6. **Separate authentication config from data access config.** Auth mount `auth/k8s/` is used at login; KV mount `team/kv/` is used when reading data. Changing the auth method does not automatically change secret paths.

## 12. Diagnosing path errors by layer

| Symptom | Layer to check | Example cause | How to verify |
|---|---|---|---|
| `404` on HTTP call | Server/API prefix | URL contains `/v1/v1/` or is missing `/v1/` | Inspect the final URL sent by the HTTP client |
| `404` on KV v2 | Engine API path | Calling `team/kv/apps/catalog` instead of `team/kv/data/apps/catalog` | Compare against KV v2 API path; run `vault kv get -mount=...` |
| `404` or no data found | Mount/relative path | Repeating `team/kv` inside `kv.get(...)` or key placed in another mount | Check `vault secrets list -detailed` and configuration values |
| `403` permission denied | ACL policy/token | Policy specifies `team/kv/apps/catalog` instead of `team/kv/data/apps/catalog` | `vault token capabilities team/kv/data/apps/catalog` |
| Can read but cannot `list` | KV v2 metadata API | Token has `read` on `data/` but lacks `list` on `metadata/` | Check `team/kv/metadata/apps` |
| CLI reads it, Java does not | Client abstraction level | CLI handles KV v2 automatically, while `VaultTemplate.read(...)` needs the API path | Compare `vault kv get` and `opsForKeyValue(..., KV_2)` |
| Same path, different content | Environment or namespace | Wrong Vault server/namespace | Compare endpoint, namespace, mount, and token |
| `403` at login endpoint | Auth mount or role/identity | Calling wrong `auth/k8s/login`, role does not match JWT | `vault auth list -detailed`, inspect auth role and relevant audit logs |

When debugging, separate the questions one by one:

1. **Server:** which Vault instance is the client calling?
2. **Namespace:** which namespace does the request belong to (if namespaces are used)?
3. **Prefix:** does the HTTP client construct `/v1/` properly?
4. **Mount:** at what path and type is the engine or auth method mounted?
5. **API:** which segment does the engine endpoint require (`data/`, `metadata/`, `encrypt/`, ...)?
6. **Relative path:** does the resource inside the mount have the exact right name?
7. **Policy:** does the token have the required capabilities on the actual API path?

To avoid leaking secrets, when logging incidents record only request type, audit-compliant path, and status code; never put `X-Vault-Token`, secret plaintext, or full responses into application logs.

## 13. Practice: translating between CLI, HTTP, policy, and Spring Vault

Perform this only in a **Vault lab** with an appropriate token and permissions. You may use an existing KV v2 mount or create `lab/kv/` when permitted:

```bash
vault secrets enable -path=lab/kv -version=2 kv
vault kv put -mount=lab/kv apps/catalog username=lab-user
vault kv get -mount=lab/kv apps/catalog
vault kv metadata get -mount=lab/kv apps/catalog
```

If the `lab/kv/` mount already exists, **do not re-run the enable command**; instead verify its configuration/version before using it.

After writing sample data, determine each answer for yourself:

| Question | Expected answer |
|---|---|
| What is the secrets engine mount path? | `lab/kv` |
| What is the secret's relative path? | `apps/catalog` |
| What is the HTTP URL path to read KV v2? | `/v1/lab/kv/data/apps/catalog` |
| What is the policy path for read permission? | `lab/kv/data/apps/catalog` |
| What is the mount argument for Spring Vault KV v2? | `opsForKeyValue("lab/kv", KeyValueBackend.KV_2)` |
| What is the argument for `get(...)`? | `get("apps/catalog")` |
| What is the path if using `VaultTemplate.read(...)` directly? | `lab/kv/data/apps/catalog` |
| What is the path to list keys under `apps/` in KV v2? | `lab/kv/metadata/apps` with `list` capability |

Try checking capabilities on the exact paths:

```bash
vault token capabilities lab/kv/data/apps/catalog
vault token capabilities lab/kv/metadata/apps
```

Next, create a lab token with a read-only policy for `lab/kv/data/apps/catalog`, and verify that this token can read the secret via CLI or Spring Vault but cannot write or read an unauthorized secret. If testing `VaultTemplate.read(...)`, observe the nested `data` layer in the KV v2 response; if using `opsForKeyValue(..., KV_2)`, inspect the secret's data map.

### Quick self-check

1. **KV v2** at `secret/`, key `payment/api-key`: is `/v1/secret/payment/api-key` the right HTTP read endpoint? **No**. The endpoint is `/v1/secret/data/payment/api-key`.
2. In `opsForKeyValue("secret", KV_2)`, should you call `get("data/payment/api-key")` or `get("payment/api-key")`? **The second one**; Spring Vault handles the `data/` segment automatically.
3. Is a policy saying `path "v1/secret/data/payment/api-key"` accurate? **No**. Policies use `secret/data/payment/api-key`, without the HTTP API prefix.
4. Is `apps/config` in `catalog/kv/` and `billing/kv/` guaranteed to be the same secret? **No**. The mount path is part of the path identity.

## 14. Key takeaway

**Identify the path layer before writing code or policies: Vault server → `/v1/` HTTP API prefix → mount path → engine-specific endpoint → resource relative path.** `/v1/` belongs to the HTTP URL; `data/` belongs to the KV v2 API; `team/kv/` is the mount; `apps/catalog` is the secret relative path.

Spring Vault helps Java applications avoid path assembly bugs: `VaultTemplate.read(...)` takes an API path without `/v1/`, while `opsForKeyValue(..., KeyValueBackend.KV_2).get(...)` takes a secret relative path and handles the KV v2 endpoint automatically. ACL policies must grant capabilities on the **actual API path**. Keeping these layers separate is the basis for secure secret access, environment-specific configuration, and accurate Vault troubleshooting.
