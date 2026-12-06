# Creating Keys, Choosing Key Types, and Management Permissions in Vault Transit

> **Context:** Spring Vault allows Java applications to call HashiCorp Vault via `VaultTemplate`. This lesson focuses on keys in the **Transit secrets engine**: choosing algorithms, creating keys, configuring them safely, assigning workload-scoped permissions, and preparing the key lifecycle.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish Transit keys from KV engine secrets; describe how the application stores ciphertext while Vault holds key material.
2. Choose the appropriate key type for encryption, digital signatures, or MACs.
3. Create keys, inspect metadata, and identify immutable settings versus updatable lifecycle configurations.
4. Write separate policies for encryption workloads, decryption workloads, and key administrators.
5. Use `VaultTemplate` to encrypt/decrypt through Transit in Java, test permissions, and handle real-world errors.

## 2. How Does Transit Manage Keys?

Transit is a service that performs cryptographic operations. The application sends plaintext (Base64-encoded) to the `transit/encrypt/<key>` endpoint; Vault uses the active key version and returns ciphertext formatted like `vault:v1:...`. The application stores the ciphertext in its database. When decryption is needed, the application sends the ciphertext to `transit/decrypt/<key>` and receives Base64-encoded plaintext, **if the token has permission**.

```mermaid
sequenceDiagram
    participant Java as Java / Spring Vault
    participant Vault as Vault Transit
    participant DB as Database
    Java->>Vault: encrypt/orders-pii (Base64 plaintext)
    Vault-->>Java: ciphertext vault:v1:...
    Java->>DB: Store ciphertext
    Java->>DB: Read ciphertext
    Java->>Vault: decrypt/orders-pii (ciphertext)
    Vault-->>Java: Base64 plaintext
```

Transit does **not** store application-generated ciphertexts by default. Vault holds keys and key versions, while the application decides how to store, back up, and delete ciphertexts. Plaintext still passes through the application and Vault during processing, so TLS, workload authentication, permission controls, and avoiding logging sensitive payloads are required.

Running example: `order-writer` encrypts order data, `order-reader` only decrypts when business logic authorizes it, and `order-key-admin` creates/rotates the `orders-pii` key. Three identities use three different policies.

## 3. Choosing a Key Type

Do not choose an algorithm based solely on key length. First, determine whether you need **decryptable encryption**, **signing/verifying digital signatures**, or **generating/verifying MACs**.

| `type` | Function | When to Use |
| --- | --- | --- |
| `aes256-gcm96` | AES-256-GCM, authenticated encryption/decryption (AEAD) | Default choice for sensitive data fields in Java |
| `aes128-gcm96` | AES-128-GCM, AEAD | When system standards permit AES-128 |
| `chacha20-poly1305` | AEAD encryption/decryption | When architecture requires ChaCha20-Poly1305 |
| `rsa-2048`, `rsa-3072`, `rsa-4096` | Asymmetric, supports encryption/decryption and signing/verification | Integrating with RSA/public-key systems; RSA-encrypted payloads must be small |
| `ecdsa-p256`, `ecdsa-p384`, `ecdsa-p521` | Signing and signature verification | Authenticating messages with digital signatures |
| `ed25519` | Signing and signature verification | When Ed25519 signatures are required |
| `hmac` | Generating and verifying HMACs | Checking integrity and authenticity with a shared key |

Other types (such as managed keys or newer algorithms) may depend on Vault version and edition. Always consult the API documentation for the exact deployed version. **HMAC and signatures are not encryption that can recover plaintext.** Base64 is also merely a byte representation format.

In this lesson we choose `aes256-gcm96` because order data needs to be decrypted later. Key names should reflect purpose (`orders-pii`, `billing-reference`) and environment, without containing sensitive identifying information.

## 4. Options to Decide When Creating a Key

| Parameter | Default | Meaning |
| --- | --- | --- |
| `type` | `aes256-gcm96` | Key type; cannot be arbitrarily changed via the config endpoint |
| `derived` | `false` | Derives a key using a Base64 `context`; corresponding operations must supply context |
| `convergent_encryption` | `false` | Convergent encryption, requires `derived=true`; can leak data equality |
| `exportable` | `false` | Allows exporting key material; once enabled it cannot be disabled |
| `allow_plaintext_backup` | `false` | Allows backing up the key in plaintext; once enabled it cannot be disabled |
| `auto_rotate_period` | `0` | Auto-rotation period, `0` disables it; minimum period is 1 hour |

Settings for key type, derivation, and convergent encryption must be designed before creating the key; they are not options you can toggle freely via `/config`. Newer Vault versions may provide APIs to transition algorithms between key versions, but that is a separate migration workflow with compatibility conditions.

For keys protecting typical application data, keep `exportable=false`, `allow_plaintext_backup=false`, `derived=false`, and `convergent_encryption=false`, unless there is an explicit design requirement. Enabling exportability or plaintext backup once can permanently alter the risk profile of the key.

### 4.1. When Is `derived` Needed?

A key with `derived=true` can derive subkeys from a context, such as one context per tenant. Both encrypt and decrypt must supply the same `context`; context is **not a tenant authorization mechanism**. The application must verify that the caller is authorized for the tenant before choosing the context.

```bash
vault write transit/keys/tenant-pii type=aes256-gcm96 derived=true

# Base64("hello") = aGVsbG8=
# Base64("tenant:alpha") = dGVuYW50OmFscGhh
vault write transit/encrypt/tenant-pii \
  plaintext=aGVsbG8= \
  context=dGVuYW50OmFscGhh
```

With a derived key, a decrypt request for the ciphertext above must supply the exact same context. Base64-encoding the context does not make the context secret information. Convergent encryption (`convergent_encryption=true`) is only for specific requirements with completed risk analysis; nonce rules depend on key version/format, so do not enable it just to make ciphertexts comparable.

## 5. Creating Keys and Reading Metadata with Vault CLI

The example assumes Vault is running, the CLI has a valid TLS connection, and the active identity has the necessary permissions. The default mount below is `transit/`; if your system uses another mount, replace paths consistently.

```bash
# Run only if the engine is not yet enabled (usually done by operations):
vault secrets enable -path=transit transit

# Prevent encrypt/<name> from auto-creating a new key when the key name does not exist:
vault write transit/config/keys disable_upsert=true
vault read transit/config/keys

# Create a key for order data:
vault write transit/keys/orders-pii \
  type=aes256-gcm96 \
  derived=false \
  exportable=false \
  allow_plaintext_backup=false

# Inspect metadata; output does NOT contain secret key material:
vault read transit/keys/orders-pii

# List key names (if the identity has list capability):
vault list transit/keys
```

Some commands can only be run with an engine-admin token, not an application token. In production, place key creation inside a controlled provisioning/IaC pipeline rather than running it on every application startup.

**Why disable upsert?** The `transit/encrypt/:name` endpoint supports the `create` capability: when a key does not exist yet, a token with `create` on that endpoint can cause Vault to create a default key. Enabling `disable_upsert=true` and granting only `update` on encrypt prevents typos in key names from silently creating unintended keys.

Equivalent HTTP API key creation:

```http
POST /v1/transit/keys/orders-pii
Content-Type: application/json
X-Vault-Token: <admin-token>

{
  "type": "aes256-gcm96",
  "derived": false,
  "exportable": false,
  "allow_plaintext_backup": false
}
```

Reading `GET /v1/transit/keys/orders-pii` typically returns fields such as `name`, `type`, `latest_version`, `keys`, `derived`, `deletion_allowed`, `min_decryption_version`, and `min_encryption_version`. Here `keys` is version/creation-time metadata, not raw key material. Key material cannot be exported without meeting both configuration and authorization requirements.

### 5.1. Smoke Testing encrypt/decrypt

```bash
# "hello" -> Base64: "aGVsbG8="
vault write transit/encrypt/orders-pii plaintext=aGVsbG8=

# Use the EXACT returned ciphertext for the next command:
vault write transit/decrypt/orders-pii ciphertext="vault:v1:<actual-ciphertext>"
```

Transit requires `plaintext` to be Base64 of **bytes**, not raw plaintext. The decrypt output is also Base64; decode on the client side to recover the original bytes/UTF-8 string. The `vault:vN:` prefix is part of the ciphertext format—do not strip or modify it.

Only use sample values in a lab terminal. In applications, never let tokens or personal data enter command history or logs.

## 6. Key Authorization: Separating Applications from Administration

Vault policies evaluate **paths** and **capabilities**. The encrypt/decrypt endpoints are HTTP POST and normally require `update` for existing keys. Granting `create` on encrypt can trigger upsert if that feature has not been disabled.

### 6.1. Policy for an Encrypt-Only Workload

Policy file `order-writer.hcl`:

```hcl
path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}
```

This workload can encrypt but cannot decrypt or access `transit/keys/orders-pii`. Scope policies to the **exact key name** and avoid broad wildcards like `transit/*`.

### 6.2. Policy for a Decrypt-Only Workload

Policy file `order-reader.hcl`:

```hcl
path "transit/decrypt/orders-pii" {
  capabilities = ["update"]
}
```

If a workload must both encrypt and decrypt, create a dedicated policy containing both paths. Do not share one full-access Transit token across multiple microservices merely for convenience.

### 6.3. Policy for a Key Administrator

Policy file `order-key-admin.hcl`:

```hcl
path "transit/keys/orders-pii" {
  capabilities = ["create", "update", "read"]
}

path "transit/keys/orders-pii/rotate" {
  capabilities = ["update"]
}

path "transit/keys/orders-pii/config" {
  capabilities = ["update"]
}
```

This is an **administrative policy scoped to a single key**. It does not grant permission to decrypt order data. Capabilities to `list` the entire mount, adjust `transit/config/keys`, export keys, back up keys, and delete keys must be evaluated separately.

Example policy registration via CLI:

```bash
vault policy write order-writer order-writer.hcl
vault policy write order-reader order-reader.hcl
vault policy write order-key-admin order-key-admin.hcl
```

Then map each policy to the actual identity/role in Kubernetes Auth, AppRole, or whichever auth method is in use. Spring Vault uses tokens generated from workload authentication; never hardcode root tokens or long-lived tokens in source code or Git config.

A key can only be deleted when **both** an ACL allows `delete` on the key path and the key has `deletion_allowed=true` enabled. The default is `false`. Never give business workloads key-deletion permission, as losing a key can render ciphertexts permanently undecryptable.

### 6.4. Sample Permission Matrix

| Task | `order-writer` | `order-reader` | `order-key-admin` |
| --- | :---: | :---: | :---: |
| Encrypt with `orders-pii` | Allow | Deny | Deny |
| Decrypt with `orders-pii` | Deny | Allow | Deny |
| Read key metadata | Deny | Deny | Allow |
| Rotate key | Deny | Deny | Allow |
| Modify key version config | Deny | Deny | Allow |
| Delete key | Deny | Deny | Deny |

This matrix applies when each identity carries only the policy designed above. Vault unions permissions from all other policies attached to a token/identity, so verify results using the **actual workload token**. Policy authorization does not replace end-user permission checks at the business layer.

## 7. Key Lifecycle: Rotate, Rewrap, and Version Thresholds

Each Transit key has versions. On rotation, Vault creates a new version; default encryption operations use the active version, while older ciphertexts still retain metadata of the version used.

```mermaid
flowchart LR
    A["orders-pii: v1"] --> B["Rotate creates v2"]
    B --> C["New encrypt: v2"]
    B --> D["Old ciphertext: v1"]
    D --> E["Rewrap to v2"]
    E --> F["Update DB record"]
    F --> G["Consider blocking v1 decrypt"]
```

```bash
# Create a new key version (expected: latest_version increments):
vault write -f transit/keys/orders-pii/rotate
vault read transit/keys/orders-pii

# Example ONLY after verifying latest_version = 2:
vault write transit/keys/orders-pii/config min_encryption_version=2

# Upgrade old ciphertext to the new version without returning plaintext to the client:
vault write transit/rewrap/orders-pii ciphertext="vault:v1:<actual-ciphertext>"
```

Rewrap returns new ciphertext; the application/migration job must persist the new ciphertext to storage. Grant `update` separately on `transit/rewrap/orders-pii` to a controlled migration identity rather than giving it to writers/readers by default.

- `min_encryption_version` is the lowest version allowed when creating new ciphertexts or equivalent key-type operations. `0` indicates using the latest version.
- `min_decryption_version` is the lowest version still allowed for decryption. Raising this threshold while old ciphertexts remain can cause the application to lose the ability to read data.
- `deletion_allowed` defaults to `false`; enable it only through an approved key-deletion workflow after confirming no dependent data remains.

```bash
# Run only after confirming all retained ciphertexts have been rewrapped:
vault write transit/keys/orders-pii/config min_decryption_version=2

# Example configuring auto-rotation on a 720-hour period:
vault write transit/keys/orders-pii/config auto_rotate_period=720h
```

The auto-rotation period must be valid (no less than 1 hour). Rotation does not automatically rewrite ciphertexts in the DB. Monitor version counts, un-rewrapped datasets, and failures reading old ciphertexts; overly frequent rotation also increases the number of versions managed by Vault.

Lowering `min_decryption_version` in an emergency can be considered if Vault still holds key material for those versions, but **do not** treat this as your sole rollback plan. Before changing thresholds, perform a data inventory, take safe backups, dry-run the migration, and test recovery.

## 8. Java: Encrypting/Decrypting with Spring Vault `VaultTemplate`

In Spring Vault, `VaultTemplate` invokes the HTTP API using the authentication mechanism configured for the workload. The example below only **uses a pre-provisioned key** and contains no key-creation calls in application runtime. The workload must have a policy for the corresponding paths.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrderTransitCryptoService {

    private static final String ENCRYPT_PATH = "transit/encrypt/orders-pii";
    private static final String DECRYPT_PATH = "transit/decrypt/orders-pii";

    private final VaultTemplate vaultTemplate;

    public OrderTransitCryptoService(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String encrypt(String plaintext) {
        String input = Base64.getEncoder().encodeToString(
                plaintext.getBytes(StandardCharsets.UTF_8));

        VaultResponse response = vaultTemplate.write(
                ENCRYPT_PATH,
                Map.of("plaintext", input)
        );
        return requireResponseField(response, "ciphertext");
    }

    public String decrypt(String ciphertext) {
        VaultResponse response = vaultTemplate.write(
                DECRYPT_PATH,
                Map.of("ciphertext", ciphertext)
        );
        String encoded = requireResponseField(response, "plaintext");

        return new String(
                Base64.getDecoder().decode(encoded),
                StandardCharsets.UTF_8
        );
    }

    private static String requireResponseField(
            VaultResponse response, String field) {

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Transit response has no data");
        }

        Object value = response.getData().get(field);
        if (!(value instanceof String)
                || ((String) value).isBlank()) {
            throw new IllegalStateException(
                    "Transit response missing field: " + field);
        }

        return (String) value;
    }
}
```

In the example above:

- `Base64.getEncoder()` converts UTF-8 bytes into the input format required by the Transit API. Base64 does **not** protect secrets.
- `vaultTemplate.write(...)` calls the corresponding endpoint; Vault checks the connection's token and returns data or an error.
- The `vault:vN:...` ciphertext string returned by Vault can be stored as-is. Do not parse it yourself to assume long-term version or format details.
- Only `decrypt` decodes `data.plaintext`; the `encrypt` endpoint returns `data.ciphertext`.

You can use Spring Vault's dedicated Transit API (`opsForTransit`) if the library version in use supports your project's needs. The generic call via `VaultTemplate.write` here makes explicit the exact paths and payloads controlled by ACLs.

### 8.1. Integrating Workload Authentication

In deployed environments, configure Spring Vault or Spring Cloud Vault to obtain tokens from **Kubernetes Auth, AppRole**, or another suitable mechanism. Do not commit static root tokens, and do not build custom unencrypted token caching on disk.

Tokens can expire, be renewed, or be revoked; therefore the authentication and connection layer must be monitored alongside Transit. When encountering a 403 error, inspect policies/roles and the current token instead of switching to a higher-privilege credential.

Neither plaintext nor tokens should appear in exception messages, request logs, traces, or metric labels. For systems storing many data fields, consider classifying sensitive fields to determine which ones must go through Transit, which are masked, and which must not be logged.

### 8.2. When Using a Derived Key in Java

A key created with `derived=true` requires consistent context in both encrypt and decrypt. Example payload:

```java
String tenantContext = Base64.getEncoder().encodeToString(
        "tenant:alpha".getBytes(StandardCharsets.UTF_8));

Map<String, Object> encryptBody = Map.of(
        "plaintext", Base64.getEncoder().encodeToString(
                "hello".getBytes(StandardCharsets.UTF_8)),
        "context", tenantContext
);

VaultResponse response = vaultTemplate.write(
        "transit/encrypt/tenant-pii", encryptBody);
```

For decrypt, pass the same Base64 `context` along with the stored `ciphertext`. **The application must verify the tenant from the caller's identity**; do not take an arbitrary tenant from the request and treat providing a matching context as sufficient data access authorization.

## 9. Error Handling and Safe Operations

| Symptom | Possible Cause | Verification Steps |
| --- | --- | --- |
| `permission denied` / HTTP 403 | Token lacks capability on the called path | Confirm identity/role, effective policies, mount, and key name |
| Encrypt reports key not found | Key not provisioned or wrong name; `disable_upsert=true` | Read metadata with an admin identity, fix key name/provision key |
| Missing `context` error | Key has `derived=true` enabled | Check Base64 context on both paths using identical derivation rules |
| Bad request / invalid Base64 | Raw plaintext sent, malformed Base64, or invalid payload | Encode bytes before calling, validate input ciphertext |
| Old ciphertext fails to decrypt | `min_decryption_version` blocked old version | Check rotation schedule, migration, backups, and version threshold |
| Old data still uses v1 after rotate | Rotation does not auto-update stored ciphertexts | Run rewrap, persist new ciphertexts, verify after migration |
| Timeout / Vault 5xx | Connectivity, load, or Vault health issue | Check health, TLS, timeouts, and bounded retries |
| Wrong endpoint for key type | E.g. calling `transit/encrypt` on a signing-only key | Compare `type`, key capabilities, and endpoint |

Do not use fallbacks like "if Vault fails, store plaintext"; doing so alters the security guarantees of the data. Distinguish errors that require **fixing configuration / no retry** (403, payload 400) from transient errors eligible for bounded retries (connectivity, certain 5xx errors). Do not retry indefinitely or log full payloads when investigating incidents.

Operational signals to monitor include: 2xx/4xx/5xx rates on Transit, latency, 403 counts after policy deployments, token renewal status, `latest_version`, number of records still using old ciphertexts, and rewrap progress. Audit logs must be designed with retention, protection, and sensitive-data masking policies.

## 10. Hands-on Exercise: Authorizing One Key Across Three Workloads

**Scenario:** An orders application needs to protect sensitive reference numbers; two workloads `order-writer` and `order-reader` have distinct responsibilities. The operations/admin team retains key-manipulation permissions.

1. **Choose the key:** explain why `aes256-gcm96` is chosen instead of `hmac`/`ed25519` when plaintext recovery is required. Create `orders-pii` with both key-export and plaintext-backup flags set to `false`.
2. **Block implicit key creation:** enable `disable_upsert=true`; try encrypting with a non-existent key name and confirm an error occurs. Do not fix it by granting wildcards to the workload.
3. **Attach policies:** apply `order-writer.hcl`, `order-reader.hcl`, and `order-key-admin.hcl` to three separate identities/roles.
4. **Test permitted operations:** writer encrypts Base64 of `hello`; reader decrypts ciphertext and decodes `hello`; admin reads metadata and rotates the key.
5. **Test denied operations:** writer cannot decrypt; reader cannot rotate; admin cannot decrypt without an additional policy.
6. **Verify lifecycle:** rotate from v1 to v2 in a lab environment, encrypt new data, rewrap an old ciphertext, and replace the ciphertext in test data.
7. **Test failures:** call with a wrong key name, malformed Base64, expired token, or unauthorized token; observe errors without writing plaintext or tokens to logs.

**Completion criteria:** data after encryption and decryption is unchanged under valid permissions; each identity's permissions match the matrix; old ciphertexts remain processable within allowed version thresholds; after rewrap the ciphertext is updated and the process does not expose plaintext.

For automated integration tests, run a Vault dev/test instance with isolated mounts and policies; set up key fixtures before tests, verify valid paths, and check 403 on unauthorized paths. Tests should verify safe behavior when Vault disconnects without falling back to writing plaintext to storage.

## 11. Production Readiness Design Checklist

- [ ] Key has an owner, usage purpose, and naming convention across DEV/STAGING/PROD.
- [ ] `type` matches encryption, signing, or MAC needs; irreversible/sensitive flags have been approved.
- [ ] Keys are created during provisioning; upsert settings and `encrypt` permissions are controlled.
- [ ] Workloads authenticate with distinct identities; encrypt/decrypt/rotate/config permissions are separated.
- [ ] Tokens have TTL, renewal/revocation; credentials are never embedded in source code.
- [ ] Plaintext, tokens, sensitive context, and response data never appear in logs.
- [ ] Tested procedures exist for backup, rotate, rewrap, recovery, and version limits.
- [ ] Monitoring covers Transit errors, 403s, 5xxs, timeouts, and un-rewrapped record counts.
- [ ] Verified **both allowed and denied permissions** using real tokens for each workload.

### Official Documentation

- [HashiCorp Vault — Transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [HashiCorp Vault — ACL policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
