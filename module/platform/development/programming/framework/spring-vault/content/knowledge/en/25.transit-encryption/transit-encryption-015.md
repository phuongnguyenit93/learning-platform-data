# Testing Wrong Context, Wrong Key, and Invalid Data in Vault Transit

When a Java application uses **Spring Vault** and `VaultTemplate` to call **HashiCorp Vault Transit**, passing tests for `encrypt`/`decrypt` only verify the happy path. The system must also prove that ciphertext **cannot be decrypted with a different context, a different key, or corrupted input**. These are critical negative tests when data is partitioned by tenant, service, or business purpose.

This lesson in the **Transit Encryption** chapter focuses on building an isolated test environment, defining expected outcomes, testing with the Vault CLI and JUnit 5/Spring Vault, and classifying errors so applications do not mishandle security failures.

## 1. Understanding the Three Input Dimensions to Test

Transit is a cryptographic service: the application sends Base64-encoded plaintext to `transit/encrypt/:name`, receives ciphertext such as `vault:v1:...`, and stores the ciphertext itself. When decrypting, the application sends ciphertext to `transit/decrypt/:name` and receives Base64-encoded plaintext.

These operations involve three distinct dimensions:

| Input | Meaning | What Must Be Verified |
| --- | --- | --- |
| `context` | Base64 value used for **key derivation** when the key has `derived=true` | Ciphertext created with context A must not decrypt with context B. |
| Key name `:name` | Identifies the logical key inside the Transit secrets engine | Ciphertext from key A must not decrypt using key B with different key material. |
| `plaintext` / `ciphertext` | Input plaintext must be valid Base64; input ciphertext must follow valid Transit format | Malformed inputs or tampered ciphertext must never return plausibly valid plaintext. |

With an **`aes256-gcm96` key configured with `derived=true`**, Transit derives a subkey from the root key material and `context`. Decrypting with a different context produces a different derived key, causing AES-GCM authentication to fail. If using a key **without `derived` enabled**, changing context proves nothing about tenant isolation; inspect the key mode carefully.

`context` **is not an authorization mechanism**: knowing or guessing the right context must never replace workload authentication, application-level tenant checks, and Vault ACLs. Likewise, the `vault:v1:` prefix is only a format and version marker, not proof that ciphertext is authentic.

```mermaid
flowchart TD
    A["Java app sends decrypt"] --> B{"Key name and context match?"}
    B -->|"Match, ciphertext intact"| C["Transit authenticates and decrypts"]
    B -->|"Wrong context or wrong key material"| D["Crypto failure: no plaintext returned"]
    A --> E{"Valid ciphertext format?"}
    E -->|"No"| F["Input validation error"]
    C --> G["App uses plaintext after business checks"]
    D --> H["Handle failure safely; never brute-force contexts"]
    F --> H
```

**Distinction to keep clear:** wrong context, wrong key, and forged ciphertext can all manifest as decryption/authentication errors. Do not rely on error message text to determine with certainty which failure occurred, especially across different Vault versions or policy setups.

## 2. Test Matrix Before Writing Code

Use two independent keys `orders-a` and `orders-b`, both with `derived=true` and type `aes256-gcm96`. Use synthetic contexts `tenant-A` and `tenant-B`, avoiding real customer identifiers.

| Case | Decrypt Key | Decrypt Context | Input Ciphertext | Expectation |
| --- | --- | --- | --- | --- |
| T01 – Happy path | `orders-a` | A | Encrypted with `orders-a`, context A | Succeeds, plaintext matches |
| T02 – Wrong context | `orders-a` | B | Valid ciphertext from T01 | Rejected; no plaintext returned |
| T03 – Missing context | `orders-a` | Omitted | Valid ciphertext from T01 | Rejected for `derived=true` key |
| T04 – Wrong key | `orders-b` | A | Ciphertext created by `orders-a` | Rejected; no plaintext returned |
| T05 – Invalid Base64 plaintext | `orders-a` (encrypt) | A | `plaintext="%%%"` | Encrypt rejected |
| T06 – Invalid Base64 context | `orders-a` (encrypt) | `%%%` | Valid Base64 plaintext | Encrypt rejected |
| T07 – Malformed ciphertext | `orders-a` | A | `not-a-vault-ciphertext` | Decrypt rejected |
| T08 – Truncated/tampered ciphertext | `orders-a` | A | Corrupted ciphertext | Decrypt rejected |
| T09 – Missing ACL | `orders-a` | A | Valid ciphertext | Rejected due to access permissions |
| T10 – Key B happy path | `orders-b` | A | Encrypted with `orders-b`, context A | Succeeds, proving B exists and is authorized |

**T01 and T10 are essential preconditions.** If the Vault connection fails, key B does not exist, or the token lacks permission on B, seeing T04 fail does not prove Vault detected a wrong key. Verify positive controls and classify errors before concluding a negative test passed.

Regarding HTTP codes, malformed input is usually **400**, missing permission is usually **403**, and invalid paths can be **404**. Exact status codes and messages depend on endpoint/version/configuration. Connection errors, **429**, or **5xx** are infrastructure faults or rate limits, not valid cryptographic negative test results.

## 3. Setting Up an Isolated Transit Test Environment

Examples run on Bash/Linux with Vault started and authenticated. Use an isolated test Vault, short-lived test tokens, and a dedicated `transit-lab/` mount; never run tests against keys holding production data.

```bash
# Run once using test Vault administrative identity.
vault secrets enable -path=transit-lab transit

# Two distinct keys with the same algorithm and derived mode.
vault write transit-lab/keys/orders-a type=aes256-gcm96 derived=true
vault write transit-lab/keys/orders-b type=aes256-gcm96 derived=true

# Verify metadata before running negative tests.
vault read transit-lab/keys/orders-a
vault read transit-lab/keys/orders-b
```

In metadata, confirm `derived=true`, `type=aes256-gcm96`, and key existence. Keys must have independent key material; never point to the same key under two Java variable names to simulate "wrong key".

Example Vault policy for a **test client** permitted to call encrypt/decrypt on the test mount:

```hcl
# For the isolated test mount only; apply narrower least-privilege rules in production.
path "transit-lab/encrypt/*" {
  capabilities = ["update"]
}

path "transit-lab/decrypt/*" {
  capabilities = ["update"]
}
```

**Key creation** requires a separate admin/provisioning identity; applications using the policy above do not need `transit-lab/keys/*` permissions. In CI, separate the key-provisioning token from the test-execution token. Never write tokens into source code, handover docs, or test output.

### Canonicalizing Context and Plaintext

The `plaintext` and `context` parameters below use Base64 **of the raw UTF-8 bytes**. Canonicalize values before encoding, because `tenant-A`, `Tenant-A`, and `tenant-A ` are three different byte sequences.

```bash
# Synthetic test data containing no secrets.
CTX_A="$(printf '%s' 'tenant-A' | base64 | tr -d '\r\n')"
CTX_B="$(printf '%s' 'tenant-B' | base64 | tr -d '\r\n')"
PT_B64="$(printf '%s' 'order-demo-123' | base64 | tr -d '\r\n')"

CIPHER_A="$(vault write -field=ciphertext \
  transit-lab/encrypt/orders-a \
  plaintext="$PT_B64" context="$CTX_A")"

CIPHER_B="$(vault write -field=ciphertext \
  transit-lab/encrypt/orders-b \
  plaintext="$PT_B64" context="$CTX_A")"
```

In a freshly created test environment, ciphertexts look like `vault:v1:...`, though actual versions may be higher if keys were rotated. Do not hardcode tests to `v1`.

## 4. Test Happy Path First, Then Wrong Context

Verify both ciphertexts decrypt using the exact key and context used for encryption:

```bash
vault write -field=plaintext transit-lab/decrypt/orders-a \
  ciphertext="$CIPHER_A" context="$CTX_A" | base64 --decode
# Expected: order-demo-123

vault write -field=plaintext transit-lab/decrypt/orders-b \
  ciphertext="$CIPHER_B" context="$CTX_A" | base64 --decode
# Expected: order-demo-123
```

Test **T02 – wrong context** uses **the same ciphertext and same key name**, only changing `CTX_A` to `CTX_B`:

```bash
# Expect non-zero exit code; no valid plaintext returned.
vault write -field=plaintext transit-lab/decrypt/orders-a \
  ciphertext="$CIPHER_A" context="$CTX_B"
```

With a `derived=true` key, context B derives a different key and AES-GCM cannot authenticate context A's ciphertext. This is the expected security behavior.

Test **T03 – missing context**:

```bash
vault write -field=plaintext transit-lab/decrypt/orders-a \
  ciphertext="$CIPHER_A"
```

A decrypt request without `context` must be rejected for a key requiring context for derivation. Note that "passing an empty string" and "omitting the field" are two different input cases; application validation rules should cover both.

## 5. Testing Wrong Key and Invalid Ciphertext

For **T04 – wrong key**, keep the ciphertext created by `orders-a` and context A, but call `orders-b`'s endpoint:

```bash
vault write -field=plaintext transit-lab/decrypt/orders-b \
  ciphertext="$CIPHER_A" context="$CTX_A"
```

Two independent keys will not decrypt/authenticate each other's ciphertexts. If the command unexpectedly succeeds, immediately investigate how keys were created, which endpoint was called, and whether the test fixture actually used two distinct ciphertexts.

Next are invalid inputs:

```bash
# T05: plaintext is not valid Base64.
vault write transit-lab/encrypt/orders-a \
  plaintext="%%%" context="$CTX_A"

# T06: context is not valid Base64.
vault write transit-lab/encrypt/orders-a \
  plaintext="$PT_B64" context="%%%"

# T07: string does not match Transit ciphertext format.
vault write transit-lab/decrypt/orders-a \
  ciphertext="not-a-vault-ciphertext" context="$CTX_A"

# T08: ciphertext truncated, missing payload.
vault write transit-lab/decrypt/orders-a \
  ciphertext="vault:v1:" context="$CTX_A"
```

These commands are expected **to be rejected by Vault**, though each case may emit a different detailed message. In automated tests, verify **the request reached Vault and the response belongs to the input/cryptographic error class**, rather than merely checking that any arbitrary exception was thrown.

When flipping one byte at random inside a valid ciphertext payload, AES-GCM must reject authentication. This differs from T07: T07 may be caught during format parsing, whereas well-formed yet modified ciphertext may only be detected during cryptographic integrity verification.

**Do not assume every "empty value" is invalid.** For example, an empty string is syntactically valid Base64; an application may need its own business rule forbidding empty plaintext. Likewise, decrypted bytes are not guaranteed to be valid UTF-8: Vault operates on bytes, while validating text/JSON/phone numbers is the application's responsibility.

## 6. Testing with Spring Vault and JUnit 5

`VaultOperations` is the primary interface implemented by `VaultTemplate`. The following examples use `vault.write(...)` directly to expose Transit request/response structures without relying on custom DTOs. This is an **integration test**, requiring keys `orders-a` and `orders-b` pre-provisioned as in section 3.

In tests, supply `VAULT_ADDR` and `VAULT_TOKEN` via environment variables or CI secret stores. The token must have `update` permission on both `encrypt` and `decrypt` endpoints for both keys in the test mount.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

class TransitNegativeIntegrationTest {

    private static final String MOUNT = "transit-lab";
    private static final String KEY_A = "orders-a";
    private static final String KEY_B = "orders-b";
    private static VaultOperations vault;

    @BeforeAll
    static void connectToTestVault() {
        String address = requiredEnv("VAULT_ADDR");
        String token = requiredEnv("VAULT_TOKEN");
        vault = new VaultTemplate(
                VaultEndpoint.from(URI.create(address)),
                new TokenAuthentication(token));
    }

    @BeforeEach
    void verifyKeysAndTokenWork() {
        // Positive control per test: Vault, token, and both keys are operational.
        assertEquals("probe", decrypt(KEY_A, "tenant-A",
                encrypt(KEY_A, "tenant-A", "probe")));
        assertEquals("probe", decrypt(KEY_B, "tenant-A",
                encrypt(KEY_B, "tenant-A", "probe")));
    }

    @Test
    void correctContextAndKeyCanDecrypt() {
        String ciphertext = encrypt(KEY_A, "tenant-A", "order-demo-123");
        assertEquals("order-demo-123", decrypt(KEY_A, "tenant-A", ciphertext));
    }

    @Test
    void wrongContextMustFail() {
        String ciphertext = encrypt(KEY_A, "tenant-A", "order-demo-123");
        assertThrows(RuntimeException.class,
                () -> decrypt(KEY_A, "tenant-B", ciphertext));
    }

    @Test
    void missingContextMustFailForDerivedKey() {
        String ciphertext = encrypt(KEY_A, "tenant-A", "order-demo-123");
        assertThrows(RuntimeException.class, () -> {
            vault.write(MOUNT + "/decrypt/" + KEY_A,
                    Map.of("ciphertext", ciphertext));
        });
    }

    @Test
    void wrongKeyMustFail() {
        String fromA = encrypt(KEY_A, "tenant-A", "order-demo-123");
        assertThrows(RuntimeException.class,
                () -> decrypt(KEY_B, "tenant-A", fromA));
    }

    @Test
    void invalidBase64PlaintextMustFail() {
        assertThrows(RuntimeException.class, () ->
                vault.write(MOUNT + "/encrypt/" + KEY_A,
                        Map.of("plaintext", "%%%",
                               "context", b64("tenant-A"))));
    }

    @Test
    void invalidContextEncodingMustFail() {
        assertThrows(RuntimeException.class, () ->
                vault.write(MOUNT + "/encrypt/" + KEY_A,
                        Map.of("plaintext", b64("probe"),
                               "context", "%%%")));
    }

    @Test
    void invalidCiphertextFormatMustFail() {
        assertThrows(RuntimeException.class, () ->
                vault.write(MOUNT + "/decrypt/" + KEY_A,
                        Map.of("ciphertext", "not-a-vault-ciphertext",
                               "context", b64("tenant-A"))));
    }

    private static String encrypt(String key, String context, String plaintext) {
        VaultResponse response = vault.write(
                MOUNT + "/encrypt/" + key,
                Map.of("plaintext", b64(plaintext), "context", b64(context)));
        return requiredField(response, "ciphertext");
    }

    private static String decrypt(String key, String context, String ciphertext) {
        VaultResponse response = vault.write(
                MOUNT + "/decrypt/" + key,
                Map.of("ciphertext", ciphertext, "context", b64(context)));
        String encoded = requiredField(response, "plaintext");
        return new String(Base64.getDecoder().decode(encoded),
                StandardCharsets.UTF_8);
    }

    private static String b64(String raw) {
        return Base64.getEncoder().encodeToString(
                raw.getBytes(StandardCharsets.UTF_8));
    }

    private static String requiredField(VaultResponse response, String field) {
        assertNotNull(response);
        assertNotNull(response.getData());
        Object value = response.getData().get(field);
        assertInstanceOf(String.class, value);
        return (String) value;
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing test environment: " + name);
        }
        return value;
    }
}
```

The example intentionally uses `assertThrows(RuntimeException.class, ...)` to stay independent of specific exception classes across Spring Vault versions. **In production test suites, also assert the cause and HTTP status** to accept only the expected Vault error (such as 400) and exclude 403, connection failures, timeouts, or misconfiguration from producing false-positive negative test passes. Never treat every `RuntimeException` as "attack blocked successfully".

A cleaner test structure separates two layers:

1. **Unit tests** for application functions canonicalizing tenant/context, Base64-encoding, validating inputs, and mapping responses. Mock `VaultOperations` to assert exact paths/keys/contexts are sent.
2. **Integration tests** calling a real Vault in an isolated environment to confirm cryptographic properties: wrong context, wrong key, and corrupted payloads never return plaintext; also check HTTP status/exception categories.

You cannot verify AES-GCM or key-derivation behavior with mocks alone: mocks only verify how the application constructs requests.

## 7. Assert Errors Against the API Contract, Avoiding False Positives

Suppose a test merely writes:

```java
assertThrows(Exception.class, () -> service.decrypt(ciphertext));
```

This test can "PASS" when the actual failure is a `NullPointerException` in the app, an expired Vault token, a DNS resolution failure, or Vault returning 500. That **does not prove** the context/key protection works.

A thorough negative test should prove all of the following together:

- The test Vault remains healthy and a **positive control** decrypts valid ciphertext.
- The negative request uses **the exact key and context defined for the test case**, changing only one target variable.
- The server actually rejects the operation; record HTTP/exception category without leaking data.
- The application returns no plaintext string, does not proceed with order processing, and does not silently retry another key or context.
- After the negative test, another positive control still succeeds to rule out a mid-run outage.

Name tests clearly for expected causes, such as `wrongContextMustFail` or `ciphertextTamperingMustFail`. In reports, never label wrong context as "403": **403 indicates missing permission**, whereas wrong context on a derived key is normally a Transit cryptographic/input processing error.

## 8. Distinguishing Data Errors, Permission Errors, and Infrastructure Errors

| Observed Error Group | Common Situation | Handling in Java |
| --- | --- | --- |
| HTTP 400 – invalid request | Bad Base64, malformed ciphertext, missing context, cryptographic verification failure | Reject operation; log safe error code; inspect input/context convention. Do not blindly retry. |
| HTTP 403 – unauthorized | Token not permitted to call `decrypt` or `encrypt` on path | Inspect workload authentication, Vault ACLs, and path; never escalate privileges. |
| HTTP 404 – missing endpoint/path | Wrong `transit-lab` mount, wrong route, engine not enabled | Inspect deployment config, path, and mount status. |
| HTTP 429 – rate limited | Too many requests to Vault | Bounded retry with backoff, preserving business idempotency. |
| HTTP 5xx / timeout | Vault, network, proxy, or cluster outage | Record infrastructure fault; bounded retry after safety and health evaluation. |
| Parse error after decrypt | Decrypted bytes do not match business UTF-8/JSON/schema | Keep error in the application layer; do not blame Vault context mismatch. |

Spring Vault may wrap HTTP errors in library exceptions. When configuring `VaultTemplate`/`VaultOperations`, ensure centralized error handling does not discard status codes or root causes. For workloads using AppRole, Kubernetes auth, or another suitable method, testing 403s and expired tokens are separate **authentication and token lifecycle** cases—do not mix them into invalid-ciphertext tests.

```mermaid
flowchart LR
    R["Transit request failed"] --> C{"Error category?"}
    C -->|"4xx input/crypto"| I["Reject, inspect input/context/key"]
    C -->|"403"| P["Inspect Vault ACL/workload"]
    C -->|"429, timeout, 5xx"| O["Backoff, bounded retry, observe system"]
    I --> S["Never expose plaintext, token, or ciphertext"]
    P --> S
    O --> S
```

## 9. Tenant Isolation Design and Safe Testing

A common pattern is sharing one logical `derived=true` key and building context from an authenticated `tenantId`. The following rules keep tests aligned with the real security model:

1. **Context must be derived from verified identity** (claims/tokens or server-controlled tenant scope), never by trusting a client-submitted `tenantId` field.
2. Identical canonicalization, charset, and Base64 rules must be applied across `encrypt`, `decrypt`, and `rewrap`. Changes in casing, encoding, or whitespace cause decryption failures.
3. **Never iterate through all contexts or all keys** to "recover" a failed operation. That both leaks data structure and breaks tenant access boundaries.
4. Never treat successful decryption as sufficient authorization to read a record. The application must still verify record ownership and access rights before exposing plaintext to business logic.
5. If stricter tenant separation is needed, consider dedicated per-scope keys with corresponding ACLs alongside business authorization checks; `context` does not generate dynamic Vault policies.
6. If supporting key migration or context-convention changes, build an inventory-backed migration workflow with readback checks and controlled rollback; never silently fall back to legacy rules in normal request paths.

Tests should use dummy data, CI-only keys, and a test Vault. Never run wrong-key tests against real customer secret ciphertexts. For multi-tenant tests, use at least two synthetic tenants and verify the invariant: every cross-tenant call fails while each tenant's valid operations succeed.

## 10. Application-Side Input Validation Before Calling Vault

Vault still performs ciphertext authentication and cryptographic checks itself, yet the application can catch obvious errors before sending requests:

| Field | Preliminary Java Check | Caution |
| --- | --- | --- |
| `keyName` | Select only from server-configured keys/paths | Never assemble Transit paths from untrusted client strings. |
| `context` | Non-null/non-blank per contract; canonicalize identifier then Base64-encode once | Never double-Base64-encode; avoid logging context if it holds identifying info. |
| `plaintext` | Enforce length limits and business schema before Base64 encoding | Empty bytes may be valid at the crypto layer yet invalid for business rules. |
| `ciphertext` | Non-null/non-blank; check size bounds and syntax prefix if appropriate | A valid prefix does not prove ciphertext is authentic or intact. |
| Decrypt response | Base64-decode and validate bytes/charset/schema before using | Never render unverified data in UI/logs. |

Example context canonicalization before encryption:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class TransitContext {
    private TransitContext() {}

    public static String fromVerifiedTenantId(String verifiedTenantId) {
        Objects.requireNonNull(verifiedTenantId, "verifiedTenantId");
        if (verifiedTenantId.isBlank()) {
            throw new IllegalArgumentException("Tenant scope is missing");
        }
        // Pass only verified identifiers in canonical format.
        byte[] bytes = verifiedTenantId.getBytes(StandardCharsets.UTF_8);
        return Base64.getEncoder().encodeToString(bytes);
    }
}
```

This checks **input validity and consistency**, not a replacement for Vault ACLs and AEAD authentication. Deciding whether `tenantId` belongs to the caller must happen at the application's authentication/authorization layer.

## 11. Observability, Error Reporting, and Protecting Data When Tests Fail

Monitor integration tests and production using useful signals without logging secret contents:

- `encrypt` and `decrypt` success/failure rates, HTTP status groups, latency, and retry counts.
- Negative test pass counts by category: wrong context, wrong key, invalid input, tampered ciphertext, and unauthorized.
- Error timestamps, non-sensitive correlation/request IDs, application version, and allowed mount/key aliases.
- Alerts when decryption failure rates spike unexpectedly after key rotation, context normalization changes, releases, or Vault policy updates.

Never write `VAULT_TOKEN`, the `X-Vault-Token` header, plaintext, real ciphertexts, or sensitive contexts to logs. When reproducing bugs, use synthetic test fixtures or diagnostic hashes/IDs generated under security policy.

At the user-facing API layer, avoid returning detailed messages distinguishing "tenant X context mismatch" from "key Y exists but data unreadable". Public errors can be generic data-processing errors while internal monitoring retains sanitized classification codes. Undecryptable data must remain in a controlled failure state—never return empty plaintext as a successful result.

## 12. Hands-on Exercise and Completion Criteria

Run an exercise with two `derived=true` keys in a test Vault:

1. Create two independent keys; successfully encrypt and decrypt with context A on **both** keys.
2. Using key A's ciphertext, try context B, missing context, and key B in turn; each operation must fail for the expected reason.
3. Send invalid Base64 plaintext, invalid Base64 context, malformed ciphertext, and truncated ciphertext; verify none return valid plaintext.
4. Use an encrypt-only token to call decrypt on valid ciphertext; verify access-permission errors are separated from cryptographic errors.
5. Temporarily simulate Vault unavailability or rate limiting in the test environment; confirm negative tests **do not count** 429/5xx/timeouts as cryptographic test passes.
6. Run the JUnit integration suite; check test reports do not leak tokens, real ciphertexts, or plaintexts.
7. Re-run positive controls after negative tests to prove both keys remain operational.

**Completion criteria:** the program returns plaintext only when given the right key, right context, and valid ciphertext; invalid inputs are rejected; permission errors follow policy while infrastructure faults are tracked separately; no logic brute-forces keys/contexts or skips business authorization checks.

## 13. Key Takeaways

- **Wrong context:** meaningful key-derivation tests require `derived=true`; context must stay identical from encrypt to decrypt.
- **Wrong key:** requires two independent keys and a positive control per key before asserting wrong-key access was blocked.
- **Invalid data:** distinguish bad Base64, malformed ciphertext, and tampered ciphertext; none may return successful plaintext.
- **Negative testing:** catching any generic exception is insufficient; separate Vault crypto errors from ACL and infrastructure errors to prevent false positives.
- **Spring Vault:** use `VaultOperations`/`VaultTemplate` to pass exact keys, contexts, and payloads while validating responses, workload authorization, and sensitive data protection.
