# Mapping `VaultTemplate` Requests to the Vault HTTP API

## 1. Goal and Scope

When using **Spring Vault**, Java applications typically call `VaultTemplate` (or the `VaultOperations` interface) to read secrets, encrypt data, or request certificates. However, access control, paths, submitted payloads, and final outcomes are all governed by the **HashiCorp Vault HTTP API**. Understanding this mapping answers practical questions: which endpoint a Java call hits, which payload gets sent, which policy Vault evaluates, and why the same logical path behaves differently between KV v1 and KV v2.

After this lesson, you will be able to:

- Map `VaultTemplate` methods to their corresponding HTTP methods, API paths, and request/response formats.
- Distinguish the **secrets engine mount path**, the **logical secret path**, and the HTTP API `/v1/` prefix.
- Explain how workload authentication, Vault tokens, ACL policies, token renewal, and secret leases affect a request.
- Trace KV, Transit, and PKI operations and diagnose errors from Java down to the Vault API.

> **Scope:** Focuses on how Spring Vault calls Vault over HTTP; it does not replace configuration docs for specific Spring Vault/Vault versions. Illustrative mount, role, policy, and endpoint names below must be adapted to your actual Vault setup.

## 2. From Java Call to HTTP Request

`VaultTemplate` implements `VaultOperations`. It coordinates Spring's HTTP client layer, endpoint details, and authentication mechanism (e.g., AppRole or Kubernetes authentication). When the application invokes an operation, the HTTP request carries appropriate credentials, Vault checks permissions on the **actual API path**, and the secrets engine processes the call and returns JSON or an HTTP status code.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant VT as VaultTemplate / VaultOperations
    participant Auth as SessionManager / ClientAuthentication
    participant API as Vault HTTP API
    participant Engine as Secrets engine + ACL

    App->>VT: opsForKeyValue("secret", KV_2).get("payments/db")
    VT->>Auth: Obtain valid token
    Auth-->>VT: Workload token
    VT->>API: GET /v1/secret/data/payments/db
    Note over VT,API: X-Vault-Token header, TLS
    API->>Engine: Check policy + read KV v2
    Engine-->>API: Secret and metadata
    API-->>VT: HTTP 200 + JSON data.data
    VT-->>App: VaultResponse (mapped data)
```

Distinguish three path layers:

| Layer | Example | Meaning |
| --- | --- | --- |
| HTTP URL | `https://vault.example.internal:8200/v1/secret/data/payments/db` | Server address, `/v1/` API version, and engine path. |
| Vault API path | `secret/data/payments/db` | Path evaluated against policies; does **not** include `/v1/`. |
| Logical path for KV v2 | mount `secret`, key `payments/db` | Human-readable arguments to `opsForKeyValue`; the KV v2 layer inserts `data/` or `metadata/` per operation. |

With low-level calls like `vaultTemplate.read("secret/data/payments/db")`, the argument passed is the API path. Do not prepend `https://.../v1/`, and do not assume `read("secret/payments/db")` will be treated as KV v2.

## 3. Mapping Table: `VaultTemplate` vs. HTTP API

| Java Need | Spring Vault Call | Corresponding HTTP API | Points to Note |
| --- | --- | --- | --- |
| Read data at a specific path | `vault.read(path)` | `GET /v1/{path}` | `path` must match the engine; returned data typically resides in `data`. |
| Write data at a specific path | `vault.write(path, body)` | `POST /v1/{path}` | Caller constructs HTTP payload; does not auto-wrap `data` for KV v2. |
| Delete at a specific path | `vault.delete(path)` | `DELETE /v1/{path}` | What deletion means depends on the engine and API path. |
| List key names | `vault.list(path)` | `LIST /v1/{path}` or compatible `GET /v1/{path}?list=true` | Requires `list` permission on the listed path. |
| Read/write KV v1 | `vault.opsForKeyValue(mount, KV_1)` | `/v1/{mount}/{key}` | Response `data` typically contains secret fields directly. |
| Read/write KV v2 | `vault.opsForKeyValue(mount, KV_2)` | `/v1/{mount}/data/{key}` | Writes require JSON `{"data":{...}}`; reads contain `data.data` and `data.metadata`. |
| Manage KV v2 versions | `vault.opsForVersionedKeyValue(mount)` | `/v1/{mount}/data/{key}`, `/delete/`, `/undelete/`, `/destroy/` | Version and deletion-state operations carry distinct meanings. |
| Encrypt/decrypt with Transit | `vault.opsForTransit()` | `/v1/transit/encrypt/{key}`, `/decrypt/{key}` | `plaintext` is a base64 string; `ciphertext` follows Vault's format. |
| Issue certificates via PKI | `vault.opsForPki(mount)` | `/v1/{mount}/issue/{role}` or `/sign/{role}` | PKI role and `update` permission on the endpoint determine allowed actions. |
| Manage tokens/leases | Appropriate token, session, and lease operations | `/v1/auth/token/...`, `/v1/sys/leases/...` | **Application tokens** and **dynamic secret leases** have separate lifecycles. |

The methods in the KV/Transit/PKI rows represent operation groups; sub-method names, return types, and exact support vary across Spring Vault versions. When troubleshooting an HTTP-layer error, always start from **the actual endpoint called** rather than inferring solely from Java method names.

## 4. Most Critical Case: KV v1 vs. KV v2

Suppose Vault has two mounts: `kv1/` using KV v1 and `secret/` using KV v2. For the same logical secret `payments/db`, the API paths differ.

| Operation | KV v1 (`kv1/`) | KV v2 (`secret/`) |
| --- | --- | --- |
| Read | `GET /v1/kv1/payments/db` | `GET /v1/secret/data/payments/db` |
| Write | `POST /v1/kv1/payments/db` | `POST /v1/secret/data/payments/db` |
| List keys in `payments/` | `LIST /v1/kv1/payments` | `LIST /v1/secret/metadata/payments` |
| Delete latest version | Deletes key via `DELETE /v1/kv1/payments/db` | `DELETE /v1/secret/data/payments/db` (soft-deletes current version) |
| Metadata/version | No KV v2 versioning mechanism | Has `/metadata/`, `/delete/`, `/undelete/`, `/destroy/` |

Example **HTTP request reading KV v2**:

```http
GET /v1/secret/data/payments/db HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: <workload-token>
Accept: application/json
```

Simplified response:

```json
{
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": {
    "data": {
      "username": "payments_service",
      "password": "example-only"
    },
    "metadata": {
      "version": 2,
      "destroyed": false,
      "deletion_time": ""
    }
  }
}
```

Here `data.data` contains the business fields; `data.metadata.version` indicates the secret version. `lease_duration: 0` in this KV example **does not mean** the application holds a dynamic lease to renew after each read.

**Equivalent Java code** when a `VaultOperations` bean is configured with secure authentication:

```java
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentSecretReader {
    private final VaultOperations vault;

    public PaymentSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public String databaseUser() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("payments/db");

        Map<String, Object> data = response == null ? null : response.getData();
        if (data == null || !(data.get("username") instanceof String username)) {
            throw new IllegalStateException("Secret payments/db does not exist or is missing username");
        }
        return username;
    }
}
```

The KV v2 layer translates `payments/db` into `secret/data/payments/db` and maps the data appropriately. To write through this layer, use:

```java
vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
     .put("payments/db", Map.of("username", "payments_service", "password", newPassword));
```

The corresponding HTTP payload is structured as:

```http
POST /v1/secret/data/payments/db HTTP/1.1
X-Vault-Token: <workload-token>
Content-Type: application/json

{"data":{"username":"payments_service","password":"<new-secret>"}}
```

If you call `vault.write("secret/data/payments/db", Map.of("username", ...))` directly, the request will lack the `data` wrapper required by KV v2. For concurrent writes, KV v2 also supports version control via `options.cas`—for example, `{"options":{"cas":2},"data":{...}}` succeeds only if the current version equals 2.

Distinguish KV v2 deletion operations clearly: `DELETE .../data/{key}` hides the current version; `POST .../delete/{key}` soft-deletes specified versions; `POST .../undelete/{key}` restores soft-deleted versions; `POST .../destroy/{key}` destroys specified version data; `DELETE .../metadata/{key}` deletes the entire key and metadata/version history. Never conflate these endpoints when designing permissions.

## 5. Mapping Non-KV Requests

### Transit: Application Requests Encryption, Vault Holds the Key

When encrypting a value, the application calls the Transit group instead of reading a secret key out of Vault. A matching encrypt/decrypt cycle:

```http
POST /v1/transit/encrypt/payment-key
Content-Type: application/json
X-Vault-Token: <workload-token>

{"plaintext":"aGVsbG8="}
```

`aGVsbG8=` is the base64 encoding of `hello`. Vault returns `data.ciphertext`, e.g., a string starting with `vault:v1:...`; to decrypt, the application sends `POST /v1/transit/decrypt/payment-key` with JSON `{"ciphertext":"vault:v1:..."}`. The returned `data.plaintext` is still base64 and must be decoded before use. Do not compare two ciphertexts to infer whether plaintexts are equal, because encryption can produce different ciphertexts across calls.

Spring Vault provides `opsForTransit()` to express this in Java; Vault enforces permissions on `transit/encrypt/payment-key` and `transit/decrypt/payment-key`. Permission to encrypt does not imply permission to decrypt. Transit key rotation is also a separate administrative operation (`POST /v1/transit/keys/{key}/rotate`), not triggered by `encrypt` calls.

### PKI: Requesting Certificate Issuance or Signing

With mount `pki/` and role `services`, two common flows are:

| Purpose | HTTP API | Core Input/Output |
| --- | --- | --- |
| Vault issues certificate and generates key | `POST /v1/pki/issue/services` | Sends `common_name`, `ttl`, and options; receives certificate, chain, and possibly private key. |
| Vault signs application-generated CSR | `POST /v1/pki/sign/services` | Sends CSR; receives signed certificate while the application retains its own private key. |
| Revoke certificate | `POST /v1/pki/revoke` | Sends serial number per API and granted permissions. |

`opsForPki("pki")` expresses PKI tasks from Java; the PKI role constrains domains, TTLs, and issuance policies. For `issue`, protect the private key in the response like a secret: never place it in logs or error reports.

### Dynamic Secrets: Reading Leased Results

A database secrets engine can issue temporary accounts when the application calls:

```http
GET /v1/database/creds/payments-readonly
X-Vault-Token: <workload-token>
```

The response includes `data.username` and `data.password` along with top-level `lease_id`, `lease_duration`, and `renewable`. This is a **leased** secret. When permitted, the lease can be renewed via `POST /v1/sys/leases/renew` with `lease_id`; when no longer needed, it can be revoked via `POST /v1/sys/leases/revoke`. `VaultTemplate.read(...)` is just a read call; to manage leased secret lifecycles automatically, configure components like `SecretLeaseContainer` and define how the application refreshes connection pools when credentials rotate.

## 6. Workload Authentication, ACLs, and Token Lifecycles

Spring Vault can log in using a workload identity, e.g., `POST /v1/auth/kubernetes/login` with a Kubernetes service-account JWT or `POST /v1/auth/approle/login` with AppRole credentials. Vault returns login details including a token for subsequent requests. Spring Vault's authentication/session components hold and supply the token per configuration; secret read requests typically carry the `X-Vault-Token` header. When Vault Enterprise namespaces are used, `X-Vault-Namespace` may also be required per environment settings.

Token renewal and secret lease renewal are **two separate concerns**:

| Subject | What Expires? | Typical API | Application Responsibility |
| --- | --- | --- | --- |
| Workload token | Ability to call policy-permitted APIs | `POST /v1/auth/token/renew-self`, `GET /v1/auth/token/lookup-self` | Use an appropriate session mechanism; handle non-renewable tokens or re-login. |
| Dynamic-secret lease | Right to use a temporarily issued secret, e.g., database credentials | `POST /v1/sys/leases/renew`, `/revoke` | Track TTL, renew/revoke or fetch new secrets and update dependent objects. |
| KV v2 secret version | Version and deletion status of static data | `GET /v1/secret/data/{key}?version=N` | Manage versions and data sync in the application; do not infer leases from versions. |

**Sample read-only KV v2 policy** for the `payments` workload:

```hcl
path "secret/data/payments/db" {
  capabilities = ["read"]
}

path "secret/metadata/payments" {
  capabilities = ["list"]
}
```

If the application only reads a single key, `list` permission may not be needed. To allow writes, the policy requires `create`/`update` matching the operation and key state; to call Transit encrypt/decrypt, grant `update` on the exact `transit/encrypt/...` or `transit/decrypt/...` endpoint. Never grant permissions on `secret/payments/db` expecting Vault to rewrite it to `secret/data/payments/db`: **ACLs evaluate the mapped API path**.

## 7. Tracing Java Errors Back to HTTP and Vault

| Symptom | Possibility at Vault HTTP Layer | How to Check |
| --- | --- | --- |
| `403 permission denied` | Valid token, yet policy forbids path/method, or permissions in namespace do not match. | Verify exact workload token, policy, mount, `data/` vs `metadata/` path, and matching capability. |
| `404` or empty return value | Secret/key does not exist; wrong mount, wrong engine version, wrong path, or deleted version. | Check exact `/v1/...` URL, confirm KV v1/v2, and inspect version and metadata. |
| `400` when writing KV v2 | JSON missing `data` layer, invalid `cas` option, or payload violates API contract. | Compare actual body against endpoint schema and current CAS. |
| `401`/`403` token-related | Missing, expired, or revoked token, or workload login failed. | Check AppRole/Kubernetes flow, session/renewal, and permitted Vault logs. |
| `429`, `5xx`, timeout | Vault overloaded, rate-limited, standby/sealed, network/TLS issue, or service unavailable. | Check response code and matching health endpoint; inspect timeouts, CA certificates, and cluster state. |
| HTTP 200 yet Java reads wrong data | Misunderstood `data.data`, or used raw method for KV v2. | Inspect the **key structure** of a redacted sample JSON; use `opsForKeyValue(..., KV_2)` where appropriate. |

Vault can return `404` in many scenarios; Spring Vault may surface it as `null` or an exception depending on method and version. Thus, a sound error-handling strategy must distinguish **truly missing secrets**, **misconfiguration**, and **forbidden access**, rather than catching all exceptions and treating them as "no secret yet".

For useful observability that still protects data, log **operation type, display-approved mount/path, duration, HTTP status, request ID, and error category**. Never log `X-Vault-Token`, AppRole secret IDs, Kubernetes JWTs, private keys, sensitive ciphertext/plaintext, or secret values. Retry strictly with controls for transient errors; operations creating accounts, issuing certificates, or writing data require idempotency evaluation before retrying.

## 8. Hands-On Request Mapping and Integration Testing

**Scenario:** a Java application needs to read `payments/db` from KV v2 mount `secret/` using a workload token; afterward it is only permitted to encrypt with Transit key `payment-key`.

1. Identify the **logical operation**: `opsForKeyValue("secret", KV_2).get("payments/db")` and the Transit encrypt call.
2. Derive the **API request**: `GET /v1/secret/data/payments/db` and `POST /v1/transit/encrypt/payment-key`.
3. Match **policy**: `read` on `secret/data/payments/db`, `update` on `transit/encrypt/payment-key`; omit `decrypt` if the workload does not need it.
4. Match **payload/response**: KV v2 reads `data.data`; Transit sends base64 `plaintext` and receives `data.ciphertext`.
5. Verify **lifecycle**: workload token remains valid; static KV secrets are not confused with dynamic secret leases.

You can test HTTP independently using `curl` with a token obtained from your test environment's auth mechanism (without printing the token):

```bash
curl --fail-with-body --silent --show-error \
  --header "X-Vault-Token: ${VAULT_TOKEN}" \
  "${VAULT_ADDR}/v1/secret/data/payments/db"
```

For Java integration tests, use an isolated test Vault with KV v2 and Transit mounted, create least-privilege policies/tokens, and verify against the matrix:

| Scenario | Expectation |
| --- | --- |
| Read KV v2 via dedicated operation | Reads exact secret fields without an extra misunderstood `data` layer. |
| Read same key via wrong raw path `secret/payments/db` | Errors or returns no data; fixing to `secret/data/payments/db` succeeds. |
| Token has only KV `read`, attempts write | Rejected by policy (`403`). |
| List KV v2 with only `read` on `/data/` | No list permission; requires `list` on matching `/metadata/`. |
| Transit encrypt then decrypt with workload having both permissions | Decrypts back to exact original plaintext; ciphertext is not treated as a key. |
| Read dynamic database credentials | Receives lease metadata and manages TTL; test renew/revoke with dedicated lease tests. |
| Request with expired token or Vault unavailable | Application classifies auth errors, bounded transient retries, and fails fast appropriately. |

**Self-Check Question:** A Java call `vault.read("secret/payments/db")` returns `404` even though the key is visible in the Vault UI. What should you check first? Identify the engine version, the actual URL called, the required `data/` segment of KV v2, and the `secret/data/payments/db` policy; then decide whether `opsForKeyValue("secret", KV_2)` should be used to prevent repeating this mistake.

## 9. Guiding Principle

Always trace in order: **business requirement → Spring Vault operation → HTTP method + API path → ACL capability → request/response schema → token or lease lifecycle**. A path is valid only when it matches **the mounted secrets engine and version**, not merely when the key name looks reasonable. This mapping applies consistently across KV secrets, Transit encryption, PKI, workload authentication, as well as error handling, monitoring, and integration testing.
