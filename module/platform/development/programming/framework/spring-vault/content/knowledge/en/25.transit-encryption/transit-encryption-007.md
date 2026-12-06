# Context, Derived Keys, and Usage Requirements

## 1. Why Does Transit Need Context?

In **Spring Vault**, Java applications commonly call HashiCorp Vault via `VaultTemplate` / `VaultOperations` to encrypt data using the **Transit secrets engine**. Vault holds and manages keys; the application sends plaintext on encryption, receives ciphertext to store in a database, and sends ciphertext back when decryption is needed. Transit does not store business data on the application's behalf.

Consider a service managing customer information across multiple tenants. There are two common ways to organize keys:

- **One named key per tenant**: `tenant-a-pii`, `tenant-b-pii`, ... This provides clear administrative separation but can create a very large number of keys to manage.
- **One named key with key derivation**: `customer-pii` created with `derived=true`. On each encryption, the application passes a `context` identifying the tenant or usage purpose. Vault uses the context to derive an appropriate key from the managed root key.

This lesson explains exactly how context works, how to design and store it, key-creation preconditions, how to invoke it from Spring Vault, and the security limits you must understand before adopting it.

> **Target outcome:** Be able to create a Transit key supporting derivation, encrypt/decrypt with matching context via CLI and Java, explain why a mismatched context cannot decrypt, and design appropriate storage schemas and Vault policies.

## 2. How Context and Derived Keys Work

### 2.1. Context Is Input Data for Key Derivation

In Transit, `context` is a client-supplied **byte** sequence. When a named key is configured with `derived=true`, Vault combines the root key (along with the key version) and the context during derivation to use the corresponding encryption key. Different contexts produce different derived key material, even under the same named key.

Conceptually:

```text
Named key: customer-pii (version 1, derived=true)
                  |
                  +-- context = "app:pii:v1:tenant-A" --> derived key A
                  |                                   --> Encrypt/Decrypt A
                  |
                  +-- context = "app:pii:v1:tenant-B" --> derived key B
                                                      --> Encrypt/Decrypt B
```

The diagram shows usage relationships, **not a cryptographic formula** to implement yourself. Vault performs derivation and encryption internally; the application never receives the root key or derived keys.

With an authenticated symmetric encryption key such as `aes256-gcm96`:

1. On **encrypt**, Vault derives the key from the context, encrypts plaintext, and returns ciphertext, e.g., `vault:v1:...`.
2. On **decrypt**, Vault reads the key version from the ciphertext and must receive the **exact context** used during encrypt to reconstruct the matching derived key.
3. If the context is wrong, missing, or altered, decryption fails (typically a ciphertext authentication error with AEAD). There is no mechanism to infer context from ciphertext.

**Context is not a password, Vault token, key name, or authorization mechanism.** It is an input to the cryptographic operation. A client authorized by Vault ACLs to call `transit/decrypt/customer-pii` can still try different contexts; therefore, the application must still authenticate callers and verify tenant record ownership.

### 2.2. Distinguishing Commonly Confused Concepts

| Component | Purpose | Must Be Reused on Decrypt? |
| --- | --- | --- |
| **Named key**, e.g. `customer-pii` | Identifies the key and keyring managed by Vault | Yes, must use the exact named key |
| **`context`** | Key derivation input when `derived=true` | Yes, must match **byte for byte** |
| **`plaintext`** | Actual data to be encrypted | Only needed during encrypt |
| **`ciphertext`** | Encryption output stored by the application | Yes, sent back during decrypt/rewrap |
| **Key version** `vault:vN:...` | Identifies the version in the keyring for Vault to decrypt | Already embedded in ciphertext |
| **Nonce/IV** | Encryption mode parameter, not context | Normally managed by Vault; exceptions exist for legacy convergent keys |
| **AAD / `associated_data`** | Authenticated associated data in AAD-capable AEAD modes | If AAD is used, the exact AAD must be supplied per API requirements; does not replace context |
| **Vault token and ACL** | Workload authentication and endpoint authorization | Yes, requires appropriate permissions at call time |

In Vault's HTTP API, both `plaintext` and `context` are represented in **Base64** because they can contain arbitrary bytes. Base64 is merely a way to transport bytes over JSON, **not security encryption**.

### 2.3. Context Is Not Stored Inside Ciphertext

Transit ciphertext contains information for Vault to identify the key version, but **does not carry business context**. If you store only `vault:v1:...` and lose how to reconstruct the context, the data may become permanently undecryptable even though Vault still holds the key.

Therefore, treat the *context generation rules* and the *data required to reconstruct context* as part of the long-term storage contract, just like the choice of named key.

## 3. Key Configuration: Derived and Convergent

Common modes:

| Key Creation Configuration | How It Works | Encrypt/Decrypt Requirements | Behavior on Repeated Encryption |
| --- | --- | --- | --- |
| `derived=false`, `convergent_encryption=false` (default) | Does not use context to derive keys | Context not required | Same plaintext usually yields different ciphertext due to random nonce |
| `derived=true`, `convergent_encryption=false` | Derives keys from context | **Context required** across encrypt/decrypt and rewrap operations | Same plaintext and same context still usually yield different ciphertext |
| `derived=true`, `convergent_encryption=true` | Derives keys and uses deterministic encryption | Context required; nonce requirements depend on convergent key version | Same plaintext, context, and key version yield identical ciphertext |

Points to decide **before creating a named key**:

- `derived` defaults to `false`; to use context for derivation, declare `derived=true` at creation time.
- Convergent encryption **requires** `derived=true`. Do not enable it merely to use context, because it leaks equality comparisons between ciphertexts.
- Attributes fixed at key creation, including key type and derivation mode, cannot be arbitrarily toggled on an existing named key. If you need to change strategies, design a new named key and data migration plan.
- `aes256-gcm96` is Transit's default symmetric key type and supports derivation. Not every Transit key type supports encryption or derivation in the same way; check the key type before applying this pattern.

**Convergent case:** Modern Vault derives nonces automatically in eligible convergent key versions; keys created before Vault 0.6.1 used a legacy mechanism requiring clients to supply a 96-bit nonce. This mode has distinct security implications and requires specific evaluation before use on low-entropy domains like statuses, gender, or guessable codes. For general confidential data, prefer **`derived=true`, convergent disabled**.

## 4. Designing Stable Contexts for Applications

### 4.1. Choosing Context by Business Boundaries

Context should carry clear semantics, remain reproducible long-term, and separate usage purposes. Example:

```text
app:customer-pii:v1:tenant=tenant-123
app:customer-pii:v1:tenant=tenant-456
app:payment-token:v1:tenant=tenant-123
```

Components such as `app`, data scope, `v1`, and tenant ID act as *domain separation* at the application level. They are not mandatory Vault syntax. You can choose another format as long as there is a consistent convention that does not change unexpectedly.

| Principle | Reason |
| --- | --- |
| Use stable identifiers, e.g. immutable tenant ID | Renaming a tenant's display name will not break decryption |
| Include application prefix and usage purpose | Avoids accidentally sharing context across distinct data domains |
| Specify a fixed encoding, typically UTF-8 | Identical characters encoded with different bytes derive different keys |
| Version the **context format** | Keeps a path to preserve legacy context construction during app upgrades |
| Persist enough data to reconstruct context | Reusable during decrypt, rewrap, recovery, and data migration |
| Omit secrets, emails, or PII from context unless needed | Reduces identifier exposure in logs, metadata, and operational workflows |
| Standardize component boundaries | Prevents ambiguity from unescaped/undelimited string concatenation |

For example, if a tenant ID is user-supplied, specify validation, escaping, Unicode normalization, and length rules before assembling it; the application must not let these rules drift with locale or library updates. Using random context bytes **is possible** if the full context bytes are stored alongside the ciphertext, though it is not suitable when the goal is consistent tenant-level separation reconstructed from identifiers.

**Security note:** Using context does not mean tenants are automatically isolated by Vault authorization. If sharing one named key and one token permitted to encrypt/decrypt with that key, Vault ACLs only control the endpoint/key path—they do not check tenant ID ownership inside the context. Enforce tenant authorization in the application, or use separate named keys, mounts, namespaces (depending on Vault version/edition), and policies when stronger isolation is required.

### 4.2. Designing the Storage Record

A database record might contain:

```json
{
  "tenantId": "tenant-123",
  "keyName": "customer-pii",
  "contextFormatVersion": 1,
  "ciphertext": "vault:v1:<ciphertext-returned-by-vault>"
}
```

The ciphertext value above only illustrates structure, not a valid ciphertext for decryption. The application reconstructs the context from `tenantId` and `contextFormatVersion` following documented rules. If storing the context (or its Base64 form) directly, ensure that value remains bound to the record and protected under read authorization.

Do not confuse `contextFormatVersion=1` with `v1` in ciphertext: **one is the business convention version, the other is Vault's key version**. Key rotation does not require changing the context format.

## 5. Hands-on with Vault CLI and HTTP API

Assume Vault is running, the CLI is configured with `VAULT_ADDR`, and the workload has an appropriate token/policy. The following commands use **test data** and run in Bash or an equivalent shell.

### 5.1. Creating a Derived Named Key

```bash
# One-time administrative action if Transit is not mounted yet.
vault secrets enable transit

# Create a key supporting context.
vault write transit/keys/customer-pii \
  type=aes256-gcm96 \
  derived=true

# Inspect metadata and confirm derived=true.
vault read transit/keys/customer-pii
```

If `transit/` already exists, skip `vault secrets enable transit`. Key-creation commands should live in provisioning/admin workflows; applications should only be granted permission to use pre-created keys.

### 5.2. Encrypt and Decrypt with Matching Context

Illustrative HTTP request:

```http
POST /v1/transit/encrypt/customer-pii HTTP/1.1
X-Vault-Token: <token-with-encrypt-permission>
Content-Type: application/json

{
  "plaintext": "aGVsbG8=",
  "context": "dGVuYW50LTEyMw=="
}
```

Here `aGVsbG8=` is the Base64 of `hello`; `dGVuYW50LTEyMw==` is the Base64 of `tenant-123`. This example uses a short context for easy verification; production should use the clearly scoped format from section 4.

You can test right away via CLI:

```bash
# Vault returns ciphertext formatted as vault:vN:...
CIPHER=$(vault write -field=ciphertext transit/encrypt/customer-pii \
  plaintext=aGVsbG8= \
  context=dGVuYW50LTEyMw==)

# Decrypt must resend the context with the exact original bytes.
vault write -field=plaintext transit/decrypt/customer-pii \
  ciphertext="$CIPHER" \
  context=dGVuYW50LTEyMw== | base64 --decode
# Result: hello
```

The `plaintext` returned from the HTTP API/CLI is also Base64-encoded; Base64-decode it to get original bytes. When calling the Spring Vault library, the high-level API performs this encoding/decoding step at the transport layer.

### 5.3. Testing a Wrong Context

```bash
# Different context, Base64 of "tenant-456".
vault write -field=plaintext transit/decrypt/customer-pii \
  ciphertext="$CIPHER" \
  context=dGVuYW50LTQ1Ng==
```

With `aes256-gcm96` and ciphertext generated under context `tenant-123`, the operation fails because it cannot decrypt/authenticate the ciphertext with the corresponding derived key. Omitting the `context` field when the key has `derived=true` also causes Vault to reject the request. Never handle this by brute-forcing multiple tenant contexts or returning garbage data to users.

### 5.4. Rewrap Still Requires Context

When a key is rotated, old ciphertexts remain decryptable while old key versions are retained and not blocked by `min_decryption_version`. `rewrap` transitions ciphertext to the new version **without returning plaintext to the caller**:

```bash
# Admin or administrative workflow:
vault write -f transit/keys/customer-pii/rotate

# Migration workflow with rewrap permission:
NEW_CIPHER=$(vault write -field=ciphertext transit/rewrap/customer-pii \
  ciphertext="$CIPHER" \
  context=dGVuYW50LTEyMw==)
```

Update `NEW_CIPHER` in the database after the operation succeeds, preserving all fields needed to reconstruct the context. With a derived key, missing/wrong context also causes rewrap to fail.

## 6. Passing Context Properly from Spring Vault

Spring Vault provides `VaultOperations.opsForTransit()`, returning `VaultTransitOperations`. `VaultTransitContext.fromContext(byte[])` takes **raw context bytes**; the library Base64-encodes them when building JSON for Vault. **Do not Base64-encode manually and pass the bytes of the Base64 string** into `fromContext`, or the context on the wire will be double-encoded.

The following Java example preserves context throughout the record lifecycle and guards format versions:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.VaultTransitContext;

public final class CustomerPiiTransitService {

    private static final String KEY_NAME = "customer-pii";
    private final VaultTransitOperations transit;

    public CustomerPiiTransitService(VaultOperations vaultOperations) {
        this.transit = vaultOperations.opsForTransit();
    }

    public StoredSecret encrypt(String tenantId, String sensitiveText) {
        VaultTransitContext context = contextFor(tenantId, 1);
        String ciphertext = transit.encrypt(
                KEY_NAME,
                sensitiveText.getBytes(StandardCharsets.UTF_8),
                context
        );
        return new StoredSecret(ciphertext, tenantId, 1);
    }

    public String decrypt(StoredSecret stored) {
        VaultTransitContext context =
                contextFor(stored.tenantId(), stored.contextFormatVersion());

        byte[] plaintext = transit.decrypt(
                KEY_NAME,
                stored.ciphertext(),
                context
        );
        return new String(plaintext, StandardCharsets.UTF_8);
    }

    private static VaultTransitContext contextFor(
            String tenantId, int formatVersion) {

        if (formatVersion != 1) {
            throw new IllegalArgumentException("Unsupported context format");
        }
        if (tenantId == null || !tenantId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }

        String value = "app:customer-pii:v1:tenant=" + tenantId;
        return VaultTransitContext.fromContext(
                value.getBytes(StandardCharsets.UTF_8));
    }

    public record StoredSecret(
            String ciphertext,
            String tenantId,
            int contextFormatVersion) {}
}
```

**Example assumptions:** `VaultOperations` has already been initialized by the application with the appropriate endpoint, TLS, and authentication mechanism; the named key `customer-pii` already exists with `derived=true`; Java supports `record` (Java 16+). If Transit is mounted at a custom path, use `opsForTransit("mount-name")`.

In production, `tenantId` must come from an **authenticated/authorized** access context, and decryption must verify that the record actually belongs to an authorized tenant. Never accept a client-supplied tenant ID to bypass authorization checks. The example returns `String` for readability; for binary payloads, keep `byte[]` and manage plaintext lifecycle appropriately.

Spring Vault has convenient `encrypt(String, String)` and `decrypt(String, String)` overloads when no context is used. **With a `derived=true` key, you must choose an overload accepting `VaultTransitContext`** (or `Plaintext`/`Ciphertext` objects carrying the equivalent context), otherwise requests sent to Vault will lack context.

## 7. Permission Policies and Security Boundaries

A policy allowing a workload only to encrypt/decrypt using a pre-created key can be written as:

```hcl
path "transit/encrypt/customer-pii" {
  capabilities = ["update"]
}

path "transit/decrypt/customer-pii" {
  capabilities = ["update"]
}
```

The POST Transit endpoints above use the `update` capability when the key already exists. Avoid granting unnecessary `create` to applications, since the encrypt endpoint can create a default key if the key does not exist and upsert is permitted. Only services or migration jobs needing `rewrap` should be granted:

```hcl
path "transit/rewrap/customer-pii" {
  capabilities = ["update"]
}
```

Permissions to create, modify, rotate, export, or delete keys must be restricted to the corresponding administrative group. Splitting by function is also helpful: one workload only needs `encrypt`, another gets `decrypt`, and a migration job only gets `rewrap` without ever receiving plaintext.

Context **cannot replace** Vault policies, workload authentication (Kubernetes auth, AppRole, or equivalent), and data authorization at the API/application layer. If each tenant needs an independent security boundary inside Vault itself, consider separate named keys, mounts, namespaces (depending on Vault version/product), or distinct tokens/policies rather than relying solely on `derived=true`.

## 8. Context in the Data Lifecycle and Key Lifecycle

A design that can decrypt reliably over time must preserve all of the following together:

1. **Key name and mount path** used for the data.
2. **Intact ciphertext**, including the Vault-generated version prefix.
3. **Exact byte-for-byte context**, or sufficient metadata and algorithm to reconstruct it.
4. **Necessary key versions** in Vault; do not raise `min_decryption_version` before old data is rewrapped or handled.
5. **Vault permissions and connectivity** for decrypt/rewrap at the time of use.

For example, changing `app:customer-pii:v1:tenant=tenant-123` to `app:customer-pii:v2:tenant=tenant-123` **does not automatically migrate** old ciphertexts to the v2 context. Do not simply overwrite the `contextFormatVersion` column in the database. Migrating context requires decrypting with the old context and re-encrypting with the new context (under appropriate permissions), verifying results, and transitioning data in a controlled manner. Normal `rewrap` updates the **key version**, not the application's context semantics.

Do not delete a named key or entire keyring merely because the application moved to another key: old data can become unrecoverable. Also never put context or plaintext into trace logs, error messages, metric labels, or application audit messages.

## 9. Error Handling During Implementation

| Symptom | Common Cause | Investigation Steps |
| --- | --- | --- |
| Encrypt/decrypt rejected for missing context | Key created with `derived=true`, caller used an API overload without context | Check key config and Spring Vault overload |
| Wrong context or ciphertext authentication error | Context bytes on decrypt differ from encrypt; wrong key, tampered ciphertext | Compare context generation logic, tenant ID, encoding, format version, and data integrity |
| `403 permission denied` | Token lacks capability on the target endpoint/key | Check auth method, policies, and mount path |
| Key not found or wrong mount | Wrong key name/path; key not provisioned | Inspect deployment and mount configuration; never auto-create keys in business flows |
| Old ciphertext fails to decrypt after version policy change | `min_decryption_version` blocks old version or keyring removed | Inspect key metadata and rotation/rewrap plan |
| Java produces different context than CLI despite similar-looking text | Double Base64-encoded, UTF-8/normalization differences, trailing newlines | Compare **raw bytes before Base64**, standardize context generation rules |
| Connection error, expired token, Vault temporarily unavailable | Network, TLS, session/token, or Vault service issues | Monitor Vault health and token lifecycle; apply bounded retries for transient errors |

Do not treat every decryption error as retryable. Missing permissions, wrong context, or corrupted ciphertext generally require fixing data/configuration. For network retries, use timeouts, backoff, and retry limits; avoid logging plaintext/ciphertext or tokens.

## 10. Self-Check Hands-on Exercise

In an isolated test Vault environment, use a `derived=true` named key and verify step by step:

1. Create `customer-pii` with `aes256-gcm96`, `derived=true`; confirm the flag in metadata.
2. Encrypt `hello` with context `tenant-123` twice. **Both** ciphertexts decrypt to `hello`, yet the ciphertext values usually differ due to random nonces.
3. Encrypt the same plaintext with context `tenant-456`; verify decrypt with `tenant-456` succeeds while cross-using `tenant-123` fails.
4. Call encrypt/decrypt without context; observe Vault rejecting requests when the key requires derivation.
5. Encrypt, rotate the key, then decrypt old ciphertext with the old context; next rewrap with the old context, verify the new ciphertext decrypts and the version prefix incremented.
6. In Java, test `VaultTransitContext.fromContext` with UTF-8 bytes, persist and reload `tenantId` plus `contextFormatVersion`. Restart the application and verify data still decrypts.
7. Use an `encrypt`-only token to call `decrypt`; expect `403`. Test a token with `rewrap` but no `decrypt` permission for a migration job.

For automated tests, use a dedicated Vault for integration testing (e.g., an isolated Vault dev environment or test container), creating test keys with explicit policies. Never use production keys or real data, and never run `rotate` on a production key just to practice a lesson.

## 11. Pre-Production Checklist

- [ ] Decided between separate named keys vs. derived keys per tenant isolation requirements.
- [ ] Key pre-created with `derived=true` and a supported algorithm.
- [ ] Context has a stable format, purpose separation, explicit UTF-8 encoding, and versioning.
- [ ] Every ciphertext is stored with sufficient metadata to reconstruct the **exact context**.
- [ ] Every encrypt/decrypt/rewrap on a derived key passes the matching context.
- [ ] Spring Vault passes raw context bytes; the HTTP API passes Base64 of those bytes.
- [ ] Tenant authorization enforced at the application layer; Vault tokens have least-privilege ACLs.
- [ ] Rotation, rewrap, and retention procedures for necessary old key versions are established.
- [ ] Tested wrong context, missing context, old key versions, denied permissions, and transient Vault failures.
- [ ] Plaintext, tokens, and sensitive context data are never logged; Vault connections use TLS and appropriate workload authentication.

## References

- HashiCorp, [Transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit) — how Transit handles encryption, key versions, rotation, rewrap, and convergent encryption.
- HashiCorp, [Transit secrets engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit) — `derived`, `context`, `convergent_encryption`, `associated_data` parameters, and endpoint permissions.
- Spring Vault, [`VaultTransitOperations` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html) — encrypt, decrypt, rewrap with context.
- Spring Vault, [`VaultTransitContext` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultTransitContext.html) — building context from bytes and configuring requests.
