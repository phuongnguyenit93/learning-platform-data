# VaultTransitOperations and Its Corresponding Mount Path

## 1. Objectives and Context

In Spring Vault, `VaultTransitOperations` is the Java interface for cryptographic operations of the **Transit secrets engine** in HashiCorp Vault. The application sends data to be encrypted/decrypted to Vault through `VaultTemplate` or the general `VaultOperations` interface; Vault performs the operation using a key it manages and returns the result to the application. The encryption key never needs to leave Vault.

This lesson focuses on a configuration decision that easily causes errors: **a `VaultTransitOperations` instance is always bound to a specific mount path**. The mount path determines which Transit instance receives the request. The key name identifies the key *inside* that instance. The two values are not interchangeable.

After this lesson, you will be able to:

- Distinguish **engine type**, **mount path**, **key name**, HTTP API path, and Vault Namespace.
- Choose correctly between `vaultOperations.opsForTransit()` and `vaultOperations.opsForTransit(path)`.
- Connect a Spring application to a custom Transit mount, encrypt/decrypt UTF-8 strings, and store ciphertext.
- Write policies restricting access to the exact mount and exact key.
- Handle mismatched mounts, missing permissions, key version rotation, and integration testing.

**Scope of responsibility:** Transit handles cryptographic operations; it does not store business content for the application to query later. The application still must store ciphertext in a database or dedicated store; it must protect the transport to Vault with TLS, authenticate the workload, and manage the token lifecycle properly. The KV secrets engine is a secret storage service, not synonymous with Transit.

## 2. The Model: One Mount Path, Many Keys

Suppose the operations team enables Transit at the path `payments-transit/`, then creates the `customer-pii` key inside this engine:

~~~bash
# Administrative operation, performed once in the target environment.
vault secrets enable -path=payments-transit transit
vault write -f payments-transit/keys/customer-pii
vault secrets list
~~~

The first command enables the `transit` **secrets engine type** at the `payments-transit/` **mount path**. The second command creates the `customer-pii` **key name** inside that mount. If Transit is already enabled at that mount, do not run the enable command again.

| Component | Example | Meaning |
| --- | --- | --- |
| Engine type | `transit` | Type of Vault secrets engine used to perform cryptographic operations. |
| Mount path | `payments-transit` | Location where the engine is mounted in Vault; can be named differently from `transit`. |
| Key name | `customer-pii` | Logical key residing inside the engine at the chosen mount. |
| Encrypt endpoint | `payments-transit/encrypt/customer-pii` | Vault API executing the encryption operation with the corresponding key. |
| Decrypt endpoint | `payments-transit/decrypt/customer-pii` | Vault API decrypting ciphertext using the corresponding key. |
| Full HTTP API | `/v1/payments-transit/encrypt/customer-pii` | Server-side Vault URL; the `/v1/` prefix is handled by the HTTP API. |

Java calls ↔ corresponding endpoints:

~~~text
Spring Application                     Vault
───────────────────                    ──────────────────────────────────
VaultOperations                        mount: payments-transit/ (transit)
  .opsForTransit("payments-transit")       ├── keys/customer-pii
       │                                   ├── encrypt/customer-pii
       ├── encrypt("customer-pii", ...) ───▶│
       ├── decrypt("customer-pii", ...) ───▶├── decrypt/customer-pii
       └── rewrap("customer-pii", ...) ────▶└── rewrap/customer-pii
~~~

One Vault server can mount multiple Transit engines, such as `transit/` and `payments-transit/`, each with its own key namespace, configuration, and policies. **Two keys with the same name on two different mounts are not the same cryptographic key.** Ciphertext created with `payments-transit/customer-pii` cannot be automatically decrypted using a key named `customer-pii` on the `transit/` mount.

### 2.1. Two Ways to Obtain VaultTransitOperations

`VaultOperations` and `VaultTemplate` support two overloads:

~~~java
// Default mount: transit/
VaultTransitOperations defaultTransit = vaultOperations.opsForTransit();

// Custom mount: payments-transit/
VaultTransitOperations paymentTransit =
        vaultOperations.opsForTransit("payments-transit");
~~~

- `opsForTransit()` is equivalent to selecting the default `transit` mount.
- `opsForTransit("payments-transit")` routes all operations of this object to the `payments-transit` mount.
- The `path` argument is only the **mount path**: not the key name, `/v1/...` path, or `.../encrypt/...` endpoint.
- The key name is passed into each call such as `encrypt("customer-pii", ...)` or `decrypt("customer-pii", ...)`.

**Incorrect** examples:

~~~java
vaultOperations.opsForTransit("payments-transit/keys/customer-pii"); // Wrong: path too deep
vaultOperations.opsForTransit("v1/payments-transit");                  // Wrong: includes API prefix
vaultOperations.opsForTransit("customer-pii");                         // Wrong: uses key name as mount
~~~

Choose a mount value consistent with `vault secrets list` output and store that value in deployment environment configuration. When an organization uses **Vault Enterprise Namespace**, the namespace is a separate Vault access scope managed by connection/namespace header configuration; do not arbitrarily concatenate the namespace into the mount path parameter.

## 3. Encryption and Decryption Flow in Spring

The example assumes Spring has already initialized a `VaultOperations` bean with the Vault address and the workload authentication mechanism in use (such as Kubernetes auth or AppRole). That is the connection configuration responsibility of Spring Vault/Spring Cloud Vault; choosing the Transit mount is the next step.

Application configuration:

~~~yaml
app:
  transit:
    mount: payments-transit
    key: customer-pii
~~~

The following service uses the mount and key read from configuration. `Plaintext` and `Ciphertext` are Spring Vault value objects; use `StandardCharsets.UTF_8` so it does not depend on the JVM's default charset.

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Ciphertext;
import org.springframework.vault.support.Plaintext;

@Service
public class CustomerPiiCryptoService {

    private final VaultTransitOperations transit;
    private final String keyName;

    public CustomerPiiCryptoService(
            VaultOperations vaultOperations,
            @Value("${app.transit.mount}") String mountPath,
            @Value("${app.transit.key}") String keyName) {

        this.transit = vaultOperations.opsForTransit(mountPath);
        this.keyName = keyName;
    }

    /** Returns ciphertext for the application to store in the database. */
    public String encrypt(String input) {
        Plaintext inputBytes = Plaintext.of(input, StandardCharsets.UTF_8);
        Ciphertext encrypted = transit.encrypt(keyName, inputBytes);
        return encrypted.getCiphertext();
    }

    /** Decrypt only when the business logic is actually permitted to read plaintext. */
    public String decrypt(String storedCiphertext) {
        Ciphertext encrypted = Ciphertext.of(storedCiphertext);
        Plaintext decrypted = transit.decrypt(keyName, encrypted);
        return decrypted.asString(StandardCharsets.UTF_8);
    }
}
~~~

Example usage:

~~~java
String ciphertext = cryptoService.encrypt("Customer Nguyen Van A");
repository.saveCiphertext(ciphertext);  // Application store holds ciphertext.

String restored = cryptoService.decrypt(repository.loadCiphertext());
~~~

The `ciphertext` value usually has a prefix like `vault:v1:...`, where `v1` is the key version and the rest is the encrypted data. **Do not strip this prefix**, because Vault needs the key version information to decrypt old data after key rotation. Never write plaintext, sensitive ciphertext, or Vault tokens to logs, exception messages, traces, or metric labels.

For simple text data, Spring Vault also provides convenient overloads:

~~~java
String encrypted = transit.encrypt("customer-pii", "hello");
String decrypted = transit.decrypt("customer-pii", encrypted);
~~~

These two string overloads use the **default charset** to convert bytes, so for data requiring consistency across machines and environments, prefer the `Plaintext.of(value, UTF_8)` / `asString(UTF_8)` pair from the service example. For files, images, compressed data, or binary payloads, use `Plaintext.of(byte[])` and read `getPlaintext()` from the decrypted result to preserve raw bytes.

### 3.1. Who Is Responsible for Creating Keys?

`VaultTransitOperations` has methods such as `createKey`, `getKey`, `rotate`, `rewrap`, and `deleteKey`, but the existence of a Java API **does not mean** the runtime application should be granted key administration permissions. The usual model:

1. Operations/IaC teams create the Transit mount, create keys, set key policies, and configure permissions for workloads.
2. The runtime application obtains `VaultTransitOperations` for the configured mount and only calls endpoints allowed by policy.
3. When key rotation is needed, an administrator or dedicated operations job performs rotation; the application continues decrypting old ciphertexts while older versions remain allowed.

Some Vault configurations can auto-create a key on an encrypt call if the token is granted the `create` capability. To control the key lifecycle, grant the application only the `update` permission on the encrypt endpoint of a **pre-created** key, and do not grant `create` unless required.

## 4. Policies Bound to Mount and Key

Vault permissions are checked against the **actual path**. If the application uses `opsForTransit("payments-transit")`, a policy containing `transit/encrypt/customer-pii` will not match. Example policy allowing only encryption and decryption for one key:

~~~hcl
# policy: customer-pii-runtime.hcl
path "payments-transit/encrypt/customer-pii" {
  capabilities = ["update"]
}

path "payments-transit/decrypt/customer-pii" {
  capabilities = ["update"]
}
~~~

The encrypt/decrypt endpoints use HTTP POST, so the usual capability is `update`. `read` permission on `payments-transit/keys/customer-pii` is not required for those two operations. If a workload is only allowed to write encrypted data, omit the decrypt rule to reduce plaintext exposure scope.

Only add necessary permissions when there is a corresponding business need:

| Need | Policy Path | Common Capability |
| --- | --- | --- |
| Encrypt | `payments-transit/encrypt/customer-pii` | `update` |
| Decrypt | `payments-transit/decrypt/customer-pii` | `update` |
| Rewrap ciphertext | `payments-transit/rewrap/customer-pii` | `update` |
| Read key metadata | `payments-transit/keys/customer-pii` | `read` |
| Rotate key | `payments-transit/keys/customer-pii/rotate` | `update`, reserved for operations roles |
| Create/delete/configure/export key | Admin endpoints under `payments-transit/keys/...` | Grant only per dedicated admin task |

Decrypt permission is sensitive: anyone holding a token with `update` on the decrypt endpoint can ask Vault to return plaintext. Do not give this permission to every service simply because services share a mount. Use one or more separate keys aligned with data boundaries and access responsibilities; scope strictly to specific keys instead of wildcarding the entire mount.

Vault tokens must be issued by a workload authentication method, have appropriate TTL/renewal, and be revoked when the workload stops operating. All of the above policies only take effect if the application actually sends requests using an identity/token attached to the corresponding policy.

## 5. When There Are Multiple Transit Mounts

A service may need to use multiple security domains. For example:

~~~java
VaultTransitOperations paymentTransit =
        vaultOperations.opsForTransit("payments-transit");

VaultTransitOperations auditTransit =
        vaultOperations.opsForTransit("audit-transit");

String paymentCiphertext =
        paymentTransit.encrypt("customer-pii", "payment data");

String auditCiphertext =
        auditTransit.encrypt("audit-record", "audit event");
~~~

Distinctions to keep clear:

- `payments-transit` and `audit-transit` are two **mount paths**; their configurations and keys are independent.
- `customer-pii` and `audit-record` are two **key names** within their respective mounts.
- Policies must reference the exact mount–key pair; permission on one pair does not automatically grant permission on the other.
- Do not decrypt ciphertext under a different mount even if a key happens to share the same name.
- If changing the mount when deploying to another environment, define how to preserve/migrate keys and encrypted data. Simply changing a configuration string does not move key material between mounts.

Mount names should be configured via environment variables or deployment-specific configuration, checked at startup to catch empty/wrong mount names, and have clear key ownership defined. If an organization wants to separate operational control, multiple mounts are one tool; you do not always need one mount per microservice. Separating keys and policies within the same mount can satisfy authorization requirements more simply.

## 6. Key Version Rotation and Rewrap

A key in Transit can have multiple **versions**. `rotate(keyName)` creates a new key version; subsequent encryptions use the new version. Old ciphertexts usually remain decryptable while old versions still exist and are allowed by policy/configuration. `rewrap` takes old ciphertext and returns ciphertext using the new version, **without returning plaintext to the caller**.

~~~java
VaultTransitOperations adminTransit =
        vaultOperations.opsForTransit("payments-transit");

// Run by an operations role with rotate permission; not the default runtime token.
adminTransit.rotate("customer-pii");

// Migration job with rewrap permission reads ciphertext from application storage
// and saves the result back. Does not need to call decrypt() in the application.
String upgradedCiphertext =
        adminTransit.rewrap("customer-pii", oldCiphertext);
~~~

The typical operational sequence is: rotate → continue encrypting with the new key version → rewrap old data in batches as needed → verify data readability before applying a `min_decryption_version` threshold. Rewrap changes the ciphertext value, so database updates must be performed safely and idempotently. Raising the decryption threshold too early can render un-rewrapped ciphertexts unreadable.

For **derived** keys or convergent encryption, encrypt/decrypt/rewrap may require the same `VaultTransitContext`; `Plaintext` and `Ciphertext` support attaching context. This is a specialized cryptographic configuration requiring consistent context data design and separate testing. Do not casually enable convergent encryption just to produce deterministic ciphertexts, because leaking equality relationships between plaintexts can compromise privacy.

## 7. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Verify and Resolve |
| --- | --- | --- |
| HTTP 404 / endpoint does not exist | Wrong mount selected, engine not enabled, or wrong API path. | Compare `opsForTransit(path)` with `vault secrets list`; verify engine type is Transit. |
| HTTP 403 / permission denied | Token lacks policy on the exact `mount/operation/key` or does not belong to the expected namespace/identity. | Check the workload's permissions against the actual path, especially `encrypt/...` and `decrypt/...`; verify token/role. |
| Key not found, encrypt fails | Key not created yet, wrong key name called, or policy only has `update` and disallows upsert. | Create the key with an operations role; confirm exact key name and mount. |
| Decrypt fails on ciphertext valid elsewhere | Ciphertext belongs to a different key/mount, different context, or a disallowed key version. | Cross-check ciphertext source, mount–key pair, context, version, and `min_decryption_version` setting. |
| Vietnamese string has garbled characters | Mismatched charsets between creating and reading plaintext. | Use `Plaintext.of(input, UTF_8)` and `asString(UTF_8)`. |
| Timeout / 5xx / expired token errors | Vault or network outage; inappropriate Vault session/token lifecycle. | Inspect TLS connectivity, authentication, token renewal, audit logs, and Vault metrics; apply bounded retries where appropriate. |

Distinguish 403 and 404 using server logs and configuration state, as policies, namespaces, and Vault's permission handling can affect the observed response. Do not assume every 404 strictly means the key does not exist.

**Operational principle:** Only log operation names, observable mount/key names, error codes, response latency, correlation IDs, and check results; never log plaintext, full ciphertext, or Vault tokens. Only retry transient errors, configure sensible timeouts and circuit breakers, and avoid infinite retries on sensitive data read paths.

## 8. Hands-on Scenario and Integration Verification

Perform on an isolated development/test Vault with appropriate configuration and permissions:

1. Enable Transit at `payments-transit` and create key `customer-pii` via the admin CLI; verify `vault secrets list` shows the mount.
2. Attach a policy with `update` for encrypt/decrypt on this key to the test application's identity.
3. Configure `app.transit.mount=payments-transit`, `app.transit.key=customer-pii`, and connect Spring Vault via the workload auth mechanism.
4. Call `encrypt("Customer Nguyen Van A")` and store the ciphertext; verify the ciphertext differs from plaintext and typically starts with `vault:v...`.
5. Call `decrypt(ciphertext)` and compare strictly with the original string (including Vietnamese diacritics); call again from the persisted record to verify serialization.
6. Test removing decrypt permission from the policy with another test identity: encrypt still works, decrypt is denied. Test a wrong mount configuration on a test identity: verify the application reports controlled errors without leaking data.
7. Using a separate test admin role, rotate the key and encrypt new data; confirm both old and new ciphertexts decrypt while configuration allows. Verify rewrap can upgrade ciphertext version without returning plaintext to the caller.
8. Verify logs/metrics do not expose plaintext, tokens, or full ciphertexts; verify handling when Vault is unavailable.

Core assertions:

~~~java
String original = "Vietnamese encryption: Đặng, Nguyễn, Trần";
String encrypted = cryptoService.encrypt(original);

assertNotEquals(original, encrypted);
assertTrue(encrypted.startsWith("vault:"));
assertEquals(original, cryptoService.decrypt(encrypted));
~~~

This is an **integration test** when `cryptoService` calls a real Vault in the test environment; mocking `VaultTransitOperations` only verifies that code calls the right method, not that mount configuration, policies, algorithms, or key lifecycles work. When automating, isolate test data, create/clean up test keys with the fixture's admin permissions, and never use production tokens.

## 9. Key Takeaways and Self-Assessment Questions

- `opsForTransit()` targets the engine at `transit`; `opsForTransit("payments-transit")` targets the engine at `payments-transit`.
- The mount path locates the engine; the key name locates the key **inside** the engine; `/v1` and `encrypt`/`decrypt` are HTTP endpoint components, not the mount path.
- Ciphertext must be paired with the exact mount, key, and context (if used); the key version in ciphertext supports key rotation.
- Operational policies must match the exact `mount/operation/key` path and grant least privilege per workload.
- The application stores ciphertext, Vault holds keys; separate runtime roles from key administration roles.

Answer before moving to the next lesson:

1. If the CLI mounts Transit at `finance-crypto/`, which method must the Spring code call and where is the key name passed?
2. Why can changing `opsForTransit("finance-crypto")` to `opsForTransit()` cause decryption of old data to fail even when the key name is unchanged?
3. Does an encrypt-only workload need the `update` capability on `decrypt/...` or `keys/.../rotate`?
4. How does key version rotation differ from changing the mount path? When is `rewrap` needed?
5. What should be verified in an integration test to catch policy errors and charset bugs, beyond mocking API calls?

## References

- [Spring Vault — Vault secrets engines and Transit examples](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultOperations API, two opsForTransit overloads](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — VaultTransitOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html)
- [HashiCorp Vault — Transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — Transit HTTP API and endpoint permissions](https://developer.hashicorp.com/vault/api-docs/secret/transit)
