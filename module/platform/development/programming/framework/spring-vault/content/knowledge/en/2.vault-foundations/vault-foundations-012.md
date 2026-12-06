# Reading Vault response structures: `data`, `auth`, `metadata`, and lease details

When a Java application calls HashiCorp Vault via Spring Vault, the result is not simply a `Map` containing username and password. Vault returns a **response envelope** that can hold business data, authentication results, version information, and **lease** details. Understanding these layers helps applications read secrets accurately, avoid confusing token lifetimes with secret lifetimes, and handle renewal/revocation properly.

Within the scope of Spring Vault, we will look at how responses appear when calling `VaultTemplate`, accessing KV secrets, authenticating workloads (such as AppRole or Kubernetes), and working with dynamic secrets. The JSON examples below are trimmed and use dummy values; actual endpoints, mounts, and policies may vary.

## 1. Overview: Vault responses have multiple layers

A successful Vault HTTP response typically resembles the shape below. **Not every endpoint returns all fields**:

```json
{
  "request_id": "8d7e...",
  "lease_id": "database/creds/reporting/abc...",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-reporting-abc",
    "password": "<REDACTED>"
  },
  "auth": null,
  "warnings": null,
  "wrap_info": null
}
```

| Field | Meaning | What to watch |
| --- | --- | --- |
| `data` | Operation payload, such as secret, ciphertext, certificate, or token lookup info. | Inner structure depends on the secrets engine/API; KV v2 has another `data` layer nested inside. |
| `auth` | Login details and newly issued token in an authentication response. | May be `null` when simply reading a secret. The token is typically at `auth.client_token`. |
| `lease_id` | Lease identifier for the issued dynamic secret. | An empty string or absence means there is no lease to manage under that identifier. |
| `lease_duration` | Lease duration at response time, in **seconds**. | Not synonymous with the token TTL inside `auth`. |
| `renewable` | Lease is marked as eligible to request renewal. | Does not guarantee every renewal request succeeds; still depends on limits and policies. |
| `request_id` | ID to correlate the request when investigating incidents. | Useful for observability; contains no secret content. |
| `warnings` | Warnings from Vault, if any. | A successful response may still include warnings. |
| `wrap_info` | Response wrapping information, if requested. | The wrapped token is sensitive; the original payload is not yet directly inside `data`. |

Some Vault versions also return fields such as `mount_type`; never assume every version or engine returns the exact same set of fields. The `metadata` field **is not a mandatory top-level block**: it commonly appears inside `data.metadata` for KV v2, or inside `auth.metadata` for login responses, with different meanings.

You can picture the layers like this:

```text
Vault HTTP response (envelope)
├── request_id
├── data                → operation result
│   ├── ...             → KV v1 / database / Transit / PKI ...
│   └── {data, metadata}→ specific to KV v2 secret read structure
├── auth                → token + auth attributes (when logging in)
├── lease_id            → dynamic secret lease (if any)
├── lease_duration      → outer lease TTL (seconds)
└── renewable           → outer lease renewability
```

## 2. `data`: reading the payload properly by secrets engine

### 2.1. KV v1: `data` holds key–value pairs directly

Suppose mount `secret/` is enabled as **KV v1**; reading logical path `secret/payments` may return:

```json
{
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "api_key": "<REDACTED>",
    "region": "ap-southeast-1"
  },
  "auth": null
}
```

The path to the value is `data.api_key`. KV v1 stores static data; `lease_duration: 0` here does not mean the value expires after 0 seconds. To change or revoke the value, update the secret, rotate credentials in the target system, and adjust access permissions accordingly.

### 2.2. KV v2: `data.data` holds values, `data.metadata` holds version info

With mount `secret/` on **KV v2**, direct reads use path `secret/data/payments`. The structure adds an extra layer:

```json
{
  "request_id": "a1b2...",
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "data": {
      "api_key": "<REDACTED>",
      "region": "ap-southeast-1"
    },
    "metadata": {
      "created_time": "2026-11-20T09:00:00Z",
      "deletion_time": "",
      "destroyed": false,
      "version": 3
    }
  },
  "auth": null
}
```

Reading via HTTP or `VaultTemplate.read(...)` using the raw API path:

- `data.data.api_key`: actual secret value.
- `data.metadata.version`: version number of the returned data (e.g., `3`).
- `data.metadata.created_time`: timestamp when that version was created.
- `data.metadata.deletion_time` and `destroyed`: deletion/destruction status metadata for that version.

KV v2 also has a separate metadata API at `secret/metadata/<path>` for managing versions, configuration, and history; its response shape differs from `secret/data/<path>`. Do not confuse `data.metadata` from a KV v2 secret read with `auth.metadata` from login, or with application-defined metadata stored as a field inside the secret.

**Common pitfall:** calling the raw API and reading `response.getData().get("api_key")` on KV v2 returns `null`, because `response.getData()` here is a `Map` containing two keys: `data` and `metadata`. When using Spring Vault's dedicated KV v2 API, the library unwraps this nested structure to return the secret data conveniently.

### 2.3. `data` can also hold Transit or PKI results

There is no rule that `data` is always username/password:

| Operation | Example `data` properties | Interpretation |
| --- | --- | --- |
| `transit/encrypt/orders` | `ciphertext`, `key_version` | Ciphertext and key version used for encryption; no plaintext in the encrypt result. |
| `transit/decrypt/orders` | `plaintext` | Usually Base64-encoded decrypted data; decode and protect before use. |
| `pki/issue/backend-role` | `certificate`, `issuing_ca`, `private_key`, `serial_number` | Certificate material; if a private key is returned by the engine, protect it as a secret. |
| `database/creds/readonly` | `username`, `password` | Dynamic account accompanied by a lease for lifecycle handling. |

Therefore, always identify **endpoint + secrets engine + version** before mapping `data` to a Java class.

## 3. `auth`: reading the token issued on login

When an application performs workload authentication, such as calling `auth/approle/login` or `auth/kubernetes/login`, Vault can return an `auth` object:

```json
{
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": null,
  "auth": {
    "client_token": "<REDACTED>",
    "accessor": "<REDACTED>",
    "policies": ["default", "payments-read"],
    "metadata": {"role": "payments-service"},
    "lease_duration": 3600,
    "renewable": true,
    "token_type": "service"
  }
}
```

Meaning of key fields:

| Field inside `auth` | Meaning |
| --- | --- |
| `client_token` | Token used to call subsequent Vault APIs under granted permissions. |
| `accessor` | Identifier supporting privileged token lookup/management operations; also protect it. |
| `policies` | Policies attached to the token; govern read, write, create, renew, or revoke rights on specific paths. |
| `metadata` | Attributes attached to the identity/role by the auth method; not KV v2 version metadata. |
| `lease_duration` | TTL of the issued token, in seconds. |
| `renewable` | Whether the token is marked as eligible for renewal. |
| `token_type` | Token type, e.g., `service` or `batch`; lifecycles and renewability differ. |

In the example above, `auth.lease_duration = 3600` means **the token lives for 3,600 seconds**, whereas `lease_duration = 0` at the root does **not** mean the token is expired. Those are two separate lifecycle objects. In regular KV or Transit reads, `auth` is `null`; that is normal because those endpoints do not issue new tokens.

Spring Vault provides `ClientAuthentication` to log in and `SessionManager` implementations to supply tokens for subsequent calls. For workloads whose tokens expire or need renewal, use an appropriate session manager (such as `LifecycleAwareSessionManager`) rather than manually extracting `auth.client_token` and pinning it forever in config or global variables. Actual renewability depends on token type, auth method, policies, and Vault-side TTL limits.

## 4. Leases: understanding duration and renewability

A **lease** grants usage of a resource/secret for a Vault-managed duration. Dynamic secrets such as database credentials typically carry their own lease. Example:

```json
{
  "lease_id": "database/creds/readonly/6h3Q...",
  "lease_duration": 1800,
  "renewable": true,
  "data": {
    "username": "v-readonly-6h3Q",
    "password": "<REDACTED>"
  },
  "auth": null
}
```

Read the three outer fields accurately:

1. `lease_id` identifies the lease so Vault can recognize it on renew/revoke.
2. `lease_duration: 1800` means **30 minutes from issuance/response**; applications should not treat this as a fixed absolute clock deadline due to network latency, processing time, and upcoming renewals.
3. `renewable: true` indicates renewal can be **requested**, not a promise that Vault will renew indefinitely; max TTL, policies, the secrets engine, and token state can still cause renewal to be rejected.

Fields to keep distinct:

| Scenario | Which TTL should you read? | What should manage it? |
| --- | --- | --- |
| Token issued after login | `auth.lease_duration` | Session/token lifecycle in Spring Vault. |
| Dynamic Database credentials | Root `lease_duration`, with `lease_id` | Track lease renewal/revocation and rotate credentials on expiration. |
| Static KV v1/KV v2 | Normally no dynamic lease (empty `lease_id`; TTL 0). | Secret rotation strategy, value updates, and application caching. |
| Certificate from PKI | Check lease if issued by the endpoint, and always inspect `not_after`/cert validity. | Manage both lease (if present) and cert expiration; do not equate the two. |

Spring Vault provides `SecretLeaseContainer` to request, renew, and publish lease lifecycle events for certain dynamic secrets. You can listen for expiration or renewal-failure events and replace active credentials and connections. This is especially critical for database connection pools: fetching a new secret is **not enough** if the pool keeps reusing old connections or cached credentials.

Common lifecycle flow:

```mermaid
flowchart LR
    A[App authenticates] --> B[Receives token and TTL]
    B --> C[Reads dynamic secret]
    C --> D[Receives data and lease_id]
    D --> E{Lease still valid?}
    E -->|Renewable| F[Request renew]
    F --> E
    E -->|Expired / renew failed| G[Fetch new credential]
    G --> H[Update client/pool]
    H --> C
```

For static KV secrets, the lease branch above does not apply as an automatic password-rotation mechanism. If `lease_id` is empty or `renewable: false`, never invent a `lease_id` or send speculative renew requests.

## 5. Reading responses in Java with Spring Vault

### 5.1. Dedicated KV v2 API: retrieving the application payload

When mount `secret` is configured as KV v2, prefer Spring Vault's KV API so the application avoids handling `data.data` manually:

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class PaymentSecretReader {
    private final VaultTemplate vaultTemplate;

    public PaymentSecretReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String loadApiKey() {
        VaultKeyValueOperations kv = vaultTemplate.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);

        // "payments" is the logical path inside mount "secret".
        VaultResponse response = kv.get("payments");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Secret payments not found");
        }

        Map<String, Object> secret = response.getData();
        Object apiKey = secret.get("api_key");
        if (!(apiKey instanceof String) || ((String) apiKey).isEmpty()) {
            throw new IllegalStateException("Missing valid api_key");
        }

        // Do not log apiKey and do not include its value in exceptions.
        return (String) apiKey;
    }
}
```

Here `kv.get("payments")` handles the KV v2 structure and `getData()` holds the application keys directly, such as `api_key` and `region`. If the mount is KV v1, choose `KeyValueBackend.KV_1`. Choosing the wrong backend type can query the wrong endpoint or fail in Vault.

### 5.2. `VaultTemplate.read(...)`: parsing KV v2 payload and metadata manually

When inspecting raw response structures or retrieving the version number from read metadata, call the exact KV v2 API path:

```java
import java.util.Map;

import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class RawKv2Reader {
    public void inspect(VaultTemplate vaultTemplate) {
        VaultResponse response = vaultTemplate.read("secret/data/payments");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Unable to read KV v2 secret");
        }

        Map<String, Object> envelope = response.getData();
        Object payloadValue = envelope.get("data");
        Object metadataValue = envelope.get("metadata");
        if (!(payloadValue instanceof Map) || !(metadataValue instanceof Map)) {
            throw new IllegalStateException("Invalid KV v2 structure");
        }

        Map<?, ?> payload = (Map<?, ?>) payloadValue;
        Map<?, ?> metadata = (Map<?, ?>) metadataValue;

        Object apiKey = payload.get("api_key");
        Object version = metadata.get("version");

        // Use version only for observability; never log apiKey.
        if (version == null || !(apiKey instanceof String)) {
            throw new IllegalStateException("Missing version or api_key");
        }
    }
}
```

These two examples show **two different abstraction levels**:

- `VaultTemplate.read("secret/data/payments")`: calls the raw endpoint; `getData()` returns the KV v2 wrapper containing `data` and `metadata`.
- `vaultTemplate.opsForKeyValue("secret", KV_2).get("payments")`: uses the dedicated KV API; `getData()` returns the payload already unwrapped by Spring Vault.

In production applications, map type-checked data into a configuration DTO and handle missing keys, unexpected versions, or policy denials cleanly. Never perform nested casts without checking `null` and `instanceof Map` first.

### 5.3. Why `VaultResponse` does not represent every response

Spring Vault APIs return different types depending on the operation: standard reads return `VaultResponse`/`VaultResponseSupport<T>`, while authentication, Transit, PKI, and specialized APIs use their own models. Do not assume every call has a `getData()` method or structure identical to the KV example.

If you need to inspect HTTP-layer JSON for learning or debugging, check endpoint documentation and strip sensitive values before logging. Spring Vault's authentication methods normally extract the token and pass it to `SessionManager`, so business code rarely needs to touch `auth.client_token` directly.

## 6. Handling common confusions and real errors

| Symptom | Possible cause | How to check / handle |
| --- | --- | --- |
| `getData().get("api_key")` returns `null` | Raw KV v2 read forgot the nested `data` layer. | Read `data.data.api_key` or use `VaultKeyValueOperations` for KV v2. |
| `auth == null` even though secret read succeeded | Secret-reading endpoint does not issue a new token. | Use the active session token; inspect `auth` only in login flows. |
| `lease_duration == 0` when reading KV | Static KV does not issue dynamic leases. | Do not treat as an immediately expired password; apply rotation/caching separately. |
| Token nearing expiration while root `lease_duration == 0` | Confused root TTL with `auth.lease_duration`. | Track token TTL via auth/session mechanisms; do not infer from secret leases. |
| New password received, yet DB connections fail | Old lease expired while pool kept stale credentials. | Track leases and update credentials/pool accordingly. |
| HTTP `403` | Token lacks permissions for path/capability. | Check policy, token, and actual API path (KV v2 normally uses `/data/`). |
| HTTP `404` | Wrong mount/path, deleted version, or nonexistent secret. | Check engine version and path; distinguish missing data from missing permissions. |
| Received `wrap_info` instead of plaintext secret | Endpoint uses response wrapping. | Run an authorized unwrap flow; protect the wrapping token like a credential. |

**Safe observability rule:** you may log operation names, controlled logical paths, duration, `request_id`, error codes, and whether a lease is present. Never log full JSON bodies, `auth.client_token`, `auth.accessor`, `data.password`, `data.api_key`, Transit decrypted plaintext, or PKI private keys. Even exception messages and APM tools must be configured to avoid capturing these values.

When a request fails (403/404/5xx), the application may receive an exception instead of a successful JSON envelope; never assume error responses include `data`, `auth`, and lease fields. For transient failures, apply bounded retries with backoff where appropriate; never loop forever or overwrite secrets before identifying the root cause.

## 7. Response-reading practice exercise

For the following three scenarios, identify where each value lives and which lifecycle needs management:

**Scenario A — KV v2**

```json
{
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "data": {"jdbc_url": "jdbc:postgresql://db.internal:5432/app"},
    "metadata": {"version": 7, "destroyed": false}
  },
  "auth": null
}
```

**Scenario B — AppRole login**

```json
{
  "lease_duration": 0,
  "data": null,
  "auth": {
    "client_token": "<REDACTED>",
    "lease_duration": 900,
    "renewable": true,
    "policies": ["app-read"]
  }
}
```

**Scenario C — dynamic database secret**

```json
{
  "lease_id": "database/creds/app/xyz",
  "lease_duration": 1200,
  "renewable": true,
  "data": {"username": "v-app-xyz", "password": "<REDACTED>"},
  "auth": null
}
```

Self-check answers:

1. **A:** The JDBC URL is at `data.data.jdbc_url` and the version is at `data.metadata.version`; there is no dynamic lease to renew. With the dedicated KV v2 API, the value comes directly from the unwrapped payload.
2. **B:** The token is at `auth.client_token`; the token TTL is **900 seconds**, not the root TTL of 0. The session manager must manage the token lifecycle per auth and policy settings.
3. **C:** The credentials are at `data.username` and `data.password`; the lease has its own ID, a **1,200-second** TTL, and is renewable. If renewal fails or reaches its limit, the application must fetch new credentials and update components using the old ones.

## 8. Key takeaways for application design

- **Parse by endpoint type:** `data` holds the payload, yet its inner structure changes across KV v1, KV v2, Transit, PKI, and dynamic secrets.
- **Read metadata at the right layer:** KV v2's `data.metadata` describes secret versions; `auth.metadata` describes authentication attributes; never swap their meanings.
- **Separate tokens from secret leases:** `auth.lease_duration` is the newly issued token's TTL, whereas root `lease_duration` belongs to the corresponding result's lease.
- **Handle absent fields cleanly:** `auth: null`, `lease_id: ""`, and `lease_duration: 0` are completely normal for static secrets.
- **Use dedicated APIs when available:** `VaultKeyValueOperations` simplifies KV v2 reads; session managers and lease containers handle lifecycles.
- **Protect secrets end to end:** enforce least-privilege policies, never log sensitive payloads, and handle errors when tokens, leases, or data become invalid.

By clearly separating **payload**, **authentication details**, **metadata**, and **leases**, Java applications can both read Vault results accurately and maintain secure access throughout the workload's lifecycle.
