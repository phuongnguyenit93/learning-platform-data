# Signing and Verifying by Key Type Capability in Vault Transit

## 1. Problem Statement and Objectives

When a Java application emits a business message such as a payment instruction, approval request, or integration event, the receiving system needs to determine **whether the content was altered** and **whether the signature was created with a trusted key**. HashiCorp Vault provides the **Transit secrets engine** to sign and verify messages inside Vault, allowing applications to use keys according to policy without bringing private keys into application memory.

With **Spring Vault**, an application can call Transit via `VaultOperations`/`VaultTemplate`, using a workload-appropriate authentication method (such as Kubernetes, AppRole) and least-privilege Vault permissions. This lesson focuses on `transit/sign` and `transit/verify`, especially how **signing support depends on key type**. This is a distinct part of Transit alongside encryption/decryption, key version management, tokens/leases, PKI, monitoring, and integration testing.

After this lesson, you will be able to:

- Choose the right Transit key type for digital signatures, distinguishing asymmetric signatures from encryption or HMAC.
- Sign and verify the same byte sequence, handling Base64 and key-versioned signature strings properly.
- Call Transit from Java using Spring Vault, distinguishing invalid signatures from Vault invocation errors.
- Design access permissions, key rotation, and tests for signing/verification flows.

## 2. Signing and Verification Flow

```mermaid
sequenceDiagram
    participant Producer as Publisher App (Java)
    participant Vault as Vault Transit
    participant Consumer as Receiving System
    Producer->>Producer: Canonicalize content into byte[]
    Producer->>Vault: POST transit/sign/orders-signing<br/>input = Base64(byte[])
    Vault-->>Producer: signature = vault:vN:...
    Producer->>Consumer: Content + signature + purpose metadata
    Consumer->>Vault: POST transit/verify/orders-signing<br/>input + signature
    Vault-->>Consumer: valid = true / false
    Consumer->>Consumer: Check signature and business rules
```

Key points:

1. `input` is the **Base64 encoding of the data to be signed**; Vault does not accept raw JSON/text in this field.
2. `transit/sign/<key>` uses the key's signing capability and returns a signature formatted `vault:vN:...`, where `vN` indicates the key version.
3. `transit/verify/<key>` takes the **exact signed bytes** plus the signature; the response field `valid` is a boolean.
4. Vault returning `valid: true` proves the signature is valid under the corresponding key in Vault. The application still must verify whether the sender is authorized for the business action, and whether the message is expired or replayed.

> Transit supports many cryptographic operations, yet **not every Transit key can sign**. You must choose the right `type` when creating the key.

## 3. Key Type Determines Signing Capability

| Common Transit Key Type | Sign/Verify Signatures | Appropriate Usage |
| --- | --- | --- |
| `rsa-2048`, `rsa-3072`, `rsa-4096` | Yes | RSA signatures; must align signature scheme and hash algorithm with verifiers. |
| `ecdsa-p256`, `ecdsa-p384`, `ecdsa-p521` | Yes | ECDSA signatures on the corresponding curve; note signature encoding when verifying outside Vault. |
| `ed25519` | Yes | Ed25519 signatures; RSA-specific parameters do not apply. |
| `aes128-gcm96`, `aes256-gcm96`, `chacha20-poly1305` | No | Authenticated symmetric encryption/decryption, not asymmetric signing keys. |

Actual capabilities also depend on **Vault version and key configuration**. Before using a key, inspect its metadata and the `supports_signing` capability if returned:

```bash
vault read transit/keys/orders-signing
```

**Distinguish three concepts:**

- **Asymmetric digital signatures:** use a private key to sign and the corresponding public key to verify. RSA, ECDSA, and Ed25519 serve this model.
- **HMAC:** generates and verifies authentication tags using a symmetric secret. Transit has a separate HMAC API; HMAC does **not** provide public verification via a public key.
- **Authenticated encryption:** AES-GCM/ChaCha20-Poly1305 detects tampered ciphertext, but does not substitute for digital signatures on messages sent to third parties.

If the goal is **encrypting stored data**, use `transit/encrypt`/`transit/decrypt` endpoints with an appropriate key type. If the goal is **signing a message for another party to verify**, choose a key that supports signing; do not try calling `transit/sign` on an AES key.

## 4. Hands-on with Vault CLI

Assume Transit is mounted at the default `transit/` path and the current account has appropriate permissions.

### 4.1. Creating a Key for Signing

```bash
# Run once during initialization by an identity with key-admin permissions.
vault write transit/keys/orders-signing type=ecdsa-p256

# Inspect key type, version, and capabilities published by Vault.
vault read transit/keys/orders-signing
```

In production, create/provision keys via controlled provisioning workflows. Routine signing tasks do not need permission to create, delete, or reconfigure keys.

### 4.2. Signing Data

For example, the string `hello` Base64-encoded is `aGVsbG8=`:

```bash
vault write transit/sign/orders-signing input=aGVsbG8=
```

The output has the form:

```text
Key          Value
---          -----
signature    vault:v1:<signature-portion-returned-by-Vault>
```

`vault:v1:...` above is a **format illustration**, not a real signature. In code, preserve the exact returned `signature` value rather than constructing strings manually.

### 4.3. Verifying Original vs. Modified Data

Replace `<ACTUAL_SIGNATURE>` with the real output from the previous step:

```bash
# Verify the original message "hello".
vault write transit/verify/orders-signing \
  input=aGVsbG8= \
  signature='<ACTUAL_SIGNATURE>'

# Verify a message altered to "hello!".
vault write transit/verify/orders-signing \
  input=aGVsbG8h \
  signature='<ACTUAL_SIGNATURE>'
```

With a valid signature for `hello`, the first call returns `valid: true`; the second returns `valid: false`. Do not confuse `valid: false` (signature mismatch) with HTTP 4xx/5xx errors (missing permission, malformed input, missing key, Vault unavailable, etc.).

## 5. Calling Sign and Verify from Spring Vault

The example below uses the general `VaultOperations.write` API to make Transit's request/response explicit, working with `VaultTemplate` when Spring Vault is appropriately configured. The application receives a `VaultOperations` bean configured with endpoint, TLS, and workload authentication; **never put static Vault tokens in source code**.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class TransitSignatureService {
    private static final String KEY = "orders-signing";
    private final VaultOperations vault;

    public TransitSignatureService(VaultOperations vault) {
        this.vault = vault;
    }

    public String sign(byte[] message) {
        String input = Base64.getEncoder().encodeToString(message);
        VaultResponse response = vault.write(
                "transit/sign/" + KEY,
                Map.of("input", input)
        );

        Object signature = requireData(response).get("signature");
        if (!(signature instanceof String) || ((String) signature).isBlank()) {
            throw new IllegalStateException("Vault did not return a valid signature");
        }
        return (String) signature; // Keep "vault:vN:..." intact
    }

    public boolean verify(byte[] message, String signature) {
        String input = Base64.getEncoder().encodeToString(message);
        VaultResponse response = vault.write(
                "transit/verify/" + KEY,
                Map.of("input", input, "signature", signature)
        );

        Object valid = requireData(response).get("valid");
        if (!(valid instanceof Boolean)) {
            throw new IllegalStateException("Vault did not return a valid boolean");
        }
        return (Boolean) valid;
    }

    private static Map<String, Object> requireData(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no data");
        }
        return response.getData();
    }
}
```

Business-layer usage example:

```java
byte[] message = "orderId=42;amount=100000"
        .getBytes(StandardCharsets.UTF_8);

String signature = transitSignatureService.sign(message);
boolean originalValid = transitSignatureService.verify(message, signature); // true

byte[] changed = "orderId=42;amount=900000"
        .getBytes(StandardCharsets.UTF_8);
boolean changedValid = transitSignatureService.verify(changed, signature); // false
```

This sample illustrates calling the API directly. If the application uses `VaultTransitOperations` via `opsForTransit()`, still cross-check payload and signature representations against the contract of the Spring Vault version in use. When Transit is mounted at a path other than `transit/`, update the path for both sign and verify operations.

### Preserving Exact Signed Data

Signatures apply to **bytes**, not to the "meaning" of a Java object. The two JSON strings below represent identical business data yet produce different byte sequences:

```json
{"orderId":"42","amount":100000}
```

```json
{"amount":100000,"orderId":"42"}
```

When signing JSON, agree on a canonicalization rule or pass immutable payload bytes on both signing and verifying sides. Standardize charset (usually UTF-8), line-ending rules, and schema version. For data at risk of replay attacks, include `purpose`, request identifier, expiration, and nonce inside **the actually signed payload**, and verify those fields at the business layer.

## 6. Parameters by Key Family

Additional options for `transit/sign` and `transit/verify` must **match the key type, Vault version, and verification method**:

| Key Family | What to Align | Common Implementation Bug |
| --- | --- | --- |
| RSA | Hash algorithm, Vault-supported signature mode (e.g., PSS or PKCS#1 v1.5), and related parameters. | Signer uses PSS while external verifier checks PKCS#1 v1.5. |
| ECDSA | Hash algorithm, curve, and signature encoding (e.g., ASN.1 or JWS format if supported by API). | Verifying a signature in one format with a library expecting another. |
| Ed25519 | Ed25519 signing rules per API capability, input bytes, and key version. | Applying RSA-specific hash/padding parameters to Ed25519 requests. |

Do not pick a single parameter set for all key types. When using fields such as `hash_algorithm`, `prehashed`, `signature_algorithm`, `marshaling_algorithm`, or `context`, read the API documentation for the **deployed Vault version**, set matching fields on both sign and verify steps, and test against a fixed message. `prehashed` in particular changes the input contract: the system must be explicit about **who hashes and with which algorithm**, avoiding double-hashing.

To integrate with a third party that lacks access to Vault, you can distribute the **public key** from the asymmetric key version's metadata and let the recipient verify using its own cryptographic library. In that case, explicitly publish the algorithm, signature representation, public key version, and payload canonicalization rules. Never export private keys just to enable verification.

## 7. Authorization and Key Lifecycle

Create a minimal policy for an application that needs to sign and verify with only the `orders-signing` key:

```hcl
path "transit/sign/orders-signing" {
  capabilities = ["update"]
}

path "transit/verify/orders-signing" {
  capabilities = ["update"]
}
```

When a receiver **only needs to verify**, grant `update` solely on `transit/verify/orders-signing` and omit `sign`. Creating keys, updating configuration, rotating keys, and deleting keys belong in separate administrative policies. Application identities should obtain short-lived tokens through workload authentication; Spring Vault can manage using and renewing credentials per its configuration.

Signatures carry a version prefix such as `vault:v1:...`. When rotating keys, new signatures use the current key version, while old signatures can still be verified if **the old key version is retained and still permitted by policy/configuration for verification**. Example rotation command:

```bash
# Execute only with an authorized administrative identity.
vault write -f transit/keys/orders-signing/rotate
```

Before deleting versions or raising the minimum allowed version for older usages, establish signature retention periods and audit needs. Persist records containing **payload (or immutable payload reference), signature, key name, and issuance timestamp** for later verification; do not write tokens or unnecessary secrets to logs.

## 8. Error Handling, Observability, and Testing

| Symptom | Meaning and Resolution |
| --- | --- |
| `valid: true` | Signature matches the requested data and key; proceed to check business authorization, expiration, and replay protection. |
| `valid: false` | Signature mismatch; reject the message per business policy—never auto-resign to "fix" the error. |
| HTTP 400 | Invalid input/Base64, signature, cryptographic parameters, or key type; check the API contract. |
| HTTP 403 | Token not allowed to call `sign`/`verify`; inspect policies, auth role, and token TTL. |
| HTTP 404 | Wrong mount, key name, or endpoint; check paths and environment configuration. |
| HTTP 429/5xx, timeout | Load throttling or Vault/network outage; apply category-bounded retries, monitoring, and safe business handling. |

In Java, **only** use the `valid` field to conclude whether a signature is valid when Vault returns a valid response. Never convert every exception from `VaultOperations.write` into `false`: infrastructure failures or missing permissions must be recorded, alerted on, and handled separately. For signing, retrying after a timeout may produce a new signature; business logic should use request IDs for idempotency instead of assuming signature strings are always identical.

For integration testing, spin up a test Vault (e.g., Vault dev/Testcontainers), mount Transit, create a test key, and attach a test-scoped policy. Scenarios to include:

1. Signing-capable ECDSA/RSA/Ed25519 key: `sign` followed by `verify` on the same bytes returns `true`.
2. Modifying one byte or passing a mismatched signature: returns `false` or a clearly classified input error.
3. Calling `sign` with an encryption-only key: Vault must reject the operation.
4. `verify`-only token: verification works while `sign` requests are rejected.
5. Key rotation: signatures before and after rotation behave according to configured version policies.
6. Vault disconnection, expired token, or response missing `valid`: application reports a technical error and never treats the signature as valid.

In operations, monitor `sign`/`verify` call counts, latency, error status groups, auth errors, and anomalous `valid: false` rates. Enable audit devices per organizational standards with proper retention policies; never log raw tokens, private keys, or full sensitive messages in application logs. Avoid using signature equality as a test assertion, because some algorithms can yield different signatures for identical inputs.

## 9. Adoption Checklist

- [ ] Determined the need: asymmetric signature, HMAC, or authenticated encryption.
- [ ] Selected a signing-capable key type and verified metadata/key version in the actual Vault.
- [ ] Aligned input bytes, Base64 handling, and cryptographic parameters across signing/verifying.
- [ ] Kept `vault:vN:...` signatures intact; planned verification of old signatures across key rotation.
- [ ] Separated `sign`, `verify`, and admin permissions; used Spring Vault workload authentication.
- [ ] Distinguished `valid: false` from API errors, enforced business checks and replay protection.
- [ ] Tested valid flows, invalid signatures, wrong key types, missing permissions, and Vault unavailability.

**Conclusion:** With Spring Vault and Transit, successful digital signing depends first on **a key type that supports signing**, followed by consistent byte/algorithm/signature-format contracts and access permissions. When these conditions are maintained consistently, a Java application can sign and verify messages while keeping private keys safely inside Vault.
