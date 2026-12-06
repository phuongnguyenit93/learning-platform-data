# Encrypting and Decrypting a Value with Spring Vault Transit

## 1. Objectives and Context

HashiCorp Vault's **Transit Secrets Engine** provides cryptographic services via API: the application sends data to be encrypted to Vault, receives ciphertext back, and can request Vault to decrypt it when authorized. The encryption key is managed inside Vault, allowing a Java application to use keys without reading, storing, or rotating raw keys itself.

In Spring Vault, the **VaultTransitOperations** API, obtained from **VaultOperations.opsForTransit()** or **VaultTemplate.opsForTransit()**, lets you interact with Transit without manually assembling HTTP requests or manually Base64-encoding for standard string encryption calls.

After this lesson, you will be able to:

- Prepare a Transit key and a policy permitting only encryption/decryption with that key.
- Use Spring Vault to encrypt a string and receive Vault-managed formatted ciphertext.
- Decrypt ciphertext back to the original string, distinguishing data the application must store from data Vault manages.
- Handle wrong keys, missing permissions, expired tokens, Vault unavailability, and verify the encrypt–decrypt round trip.

The running example uses a Transit key named **customer-data** and illustrative data **"Mã đơn hàng: DH-2026-001"**. This value is only meant to illustrate a Unicode string; never use real confidential data in logs, commits, or tests.

## 2. What Happens During Encryption and Decryption?

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant Vault as Vault Transit
    participant Store as Database
    App->>Vault: encrypt(customer-data, plaintext)
    Note over App,Vault: Sent over TLS; token must have encrypt permission
    Vault-->>App: ciphertext = vault:v1:...
    App->>Store: Save ciphertext
    App->>Store: Read ciphertext when needed
    Store-->>App: vault:v1:...
    App->>Vault: decrypt(customer-data, ciphertext)
    Note over App,Vault: Token must have decrypt permission
    Vault-->>App: original plaintext
~~~

In standard Transit usage:

1. The application holds plaintext before encryption. Vault receives plaintext over a TLS-protected connection and encrypts it using the appropriate Transit key version.
2. Vault returns a ciphertext string, such as **vault:v1:...**. The prefix indicates Vault's ciphertext format and key version, not the cryptographic key itself.
3. The application **stores the ciphertext itself** in a database or storage system. Transit does not automatically store individual plaintext/ciphertext records on the application's behalf.
4. When reading data is needed, the application sends the ciphertext and key name to Vault for decryption. Vault uses the corresponding key material and returns the plaintext if the policy, key version, and data are valid.

**Distinguishing encryption from Base64:** The Transit HTTP API requires the **plaintext** field to be Base64-encoded before sending. Base64 is only a byte representation for JSON transport; it does not secure data. With Spring Vault's string encrypt/decrypt API, the library handles the necessary encoding conversion; the application should pass the original string and handle the returned ciphertext.

**Scope of protection:** Transit keeps keys inside Vault, yet plaintext still appears in application memory before encryption and after decryption, and travels over the wire to Vault. Therefore, you must use TLS, protect in-memory data where appropriate, and never log plaintext. Transit also does not replace data access controls, backups, data classification, or end-user authentication.

## 3. Preparing the Transit Key and Access Policy

The commands below are for a test environment where the Vault CLI is logged in with an **admin identity permitted to configure secrets engines**. Never use a root token in a Java application.

~~~bash
# Example: an admin enables Transit at mount path "transit".
vault secrets enable -path=transit transit

# Create a key with the identifier the application will use.
vault write -f transit/keys/customer-data

# Inspect key metadata (not secret key material).
vault read transit/keys/customer-data
~~~

Only run **secrets enable** if the mount path does not exist yet; if Transit is already enabled, use the existing mount. By default, keys are held and managed by Vault rather than exported into application source code.

Minimal HCL policy for a service that **both encrypts and decrypts**:

~~~hcl
path "transit/encrypt/customer-data" {
  capabilities = ["update"]
}

path "transit/decrypt/customer-data" {
  capabilities = ["update"]
}
~~~

An administrator saves the policy above into an appropriate HCL file, such as **transit-customer.hcl**, and loads it with:

~~~bash
vault policy write transit-customer transit-customer.hcl
~~~

Attach this policy to the workload authentication method in use, such as Kubernetes authentication or AppRole, so Spring Vault receives a token with the corresponding permissions. The **customer-data** name in Java must match the created key name. In a separated architecture, a write-only service may only need **transit/encrypt/customer-data**; decryption permission should be granted separately to services that genuinely need to read data.

If Transit is mounted at a different path, adjust the policy paths and Transit operations configuration accordingly. The examples below assume the standard **transit** mount path.

## 4. Encrypting and Decrypting with VaultTemplate

The application requires the **org.springframework.vault:spring-vault-core** dependency, a **VaultOperations/VaultTemplate** configured with the proper Vault endpoint and authentication mechanism, and a token with the permissions from the previous section. In a Spring Boot project using Spring Cloud Vault, let the project's configuration and authentication setup create the **VaultOperations** bean; avoid creating hardcoded tokens in business classes.

Example service class:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;

@Service
public class CustomerDataCryptoService {

    private static final String KEY_NAME = "customer-data";

    private final VaultTransitOperations transit;

    public CustomerDataCryptoService(VaultOperations vaultOperations) {
        this.transit = vaultOperations.opsForTransit();
    }

    public String encrypt(String plaintext) {
        if (plaintext == null || plaintext.isEmpty()) {
            throw new IllegalArgumentException("plaintext must not be empty");
        }
        return transit.encrypt(KEY_NAME, plaintext);
    }

    public String decrypt(String ciphertext) {
        if (ciphertext == null || ciphertext.isEmpty()) {
            throw new IllegalArgumentException("ciphertext must not be empty");
        }
        return transit.decrypt(KEY_NAME, ciphertext);
    }
}
~~~

Component explanation:

| Component | Role |
| --- | --- |
| **VaultOperations** | Entry point for Vault operations configured with endpoint, authentication, and connections. |
| **opsForTransit()** | Returns the API for operating on the default Transit mount. |
| **encrypt(KEY_NAME, plaintext)** | Requests Vault to encrypt the value, returning a ciphertext string such as **vault:v1:...**. |
| **decrypt(KEY_NAME, ciphertext)** | Requests Vault to decrypt using the corresponding Transit key, returning plaintext. |
| **KEY_NAME** | Key name inside Transit, not a raw key and not a password. |

Using the service in application logic:

~~~java
String original = "Mã đơn hàng: DH-2026-001";

// When writing data: store ciphertext in the database.
String encryptedForStorage = customerDataCryptoService.encrypt(original);
// Example output format: vault:v1:...

// On an authorized business request: retrieve ciphertext and decrypt.
String restored = customerDataCryptoService.decrypt(encryptedForStorage);
// restored equals original exactly.
~~~

Do not extract only the portion after the colon to decrypt, do not alter the **vault:vN:** version prefix, and do not store encryption keys in `application.properties`. Store the **entire ciphertext**, including the prefix, as a string. An encrypted ciphertext string does not automatically become plaintext when loaded from the database; you must explicitly call Transit **decrypt** when actually needed.

### Why Not Base64-Encode Data Manually Before Calling Spring Vault?

Consider this example:

~~~java
String plaintext = "Xin chào Vault";

// Correct: pass the plaintext string to Spring Vault.
String ciphertext = transit.encrypt("customer-data", plaintext);
String restored = transit.decrypt("customer-data", ciphertext);
~~~

With the string calls above, Spring Vault handles encoding the data sent to Vault. If you Base64-encode the string yourself first and pass it into **encrypt**, you will encrypt that Base64 text itself; on decryption you will get back the Base64 string instead of **"Xin chào Vault"**. This is a common integration mistake when translating REST/CLI examples to the Java API.

## 5. Testing Directly with Vault CLI to Understand HTTP Inputs

Spring Vault abstracts away transport details. With the Vault CLI, you can clearly inspect the **plaintext** and **ciphertext** fields. The following example uses a Bash shell and **jq**; variables only hold sample values during the test session:

~~~bash
PLAIN_B64=$(printf '%s' 'Mã đơn hàng: DH-2026-001' | base64 | tr -d '\r\n')

CIPHER=$(vault write -format=json \
  transit/encrypt/customer-data \
  plaintext="$PLAIN_B64" | jq -r '.data.ciphertext')

printf '%s\n' "$CIPHER"
# Format: vault:v1:...

RESTORED_B64=$(vault write -format=json \
  transit/decrypt/customer-data \
  ciphertext="$CIPHER" | jq -r '.data.plaintext')

printf '%s' "$RESTORED_B64" | base64 --decode
# Mã đơn hàng: DH-2026-001
~~~

Here, the CLI accepts plaintext in Base64 and returns decrypted plaintext in Base64. Only **ciphertext** is data encrypted by Transit. Avoid enabling shell tracing or saving command history containing real secrets when testing with sensitive data.

Results from the CLI and Java must be compatible when using the same Vault, same Transit mount, same key name, and valid ciphertext type. In applications, never shell out to the CLI or spawn OS processes to perform encryption; use **VaultTransitOperations**.

## 6. Error Handling and Real-World Behavior

A Transit call can fail before Vault encrypts the data, or be rejected on decryption. Common scenarios:

| Scenario | Symptom | Resolution |
| --- | --- | --- |
| Token lacks encrypt/decrypt permission | Vault returns an authorization error, usually HTTP 403. | Check policies attached to the workload and paths **transit/encrypt/** or **transit/decrypt/**, granting only needed capabilities. |
| Wrong key name or Transit mount path | Vault reports non-existent path/key or invalid request. | Cross-check mount config, key name, and permissions; do not auto-create keys on every business request. |
| Truncated, modified, or malformed ciphertext | Vault cannot validly decrypt. | Inspect column type, stored data, and serialization; never attempt to manually edit ciphertext strings. |
| Wrong key or key version blocked from decryption | Decrypt fails even though ciphertext prefix looks valid. | Inspect key mapping and **min_decryption_version** policy when key lifecycle changes occur. |
| Expired token, connection, TLS, or Vault outage | Request to Vault fails. | Use Spring Vault authentication and session renewal suited to the workload; monitor health/latency and apply bounded retries at the service call layer when appropriate. |

Do not log plaintext, tokens, decrypt return values, or full ciphertexts in error messages. Record **operation type**, **non-sensitive key name**, **timestamp**, **error code**, and **correlation ID** for monitoring. Do not expose raw internal Vault error messages on public APIs if they can reveal system details.

Note on retries: distinguish transient errors (network/Vault outages) from 403 errors or invalid requests, as retrying a permission error will not help. When an encrypt call is retried after a timeout, it can produce a different ciphertext for the same plaintext; the application must not assume a retry produces the exact same ciphertext string as before.

## 7. Important Rules on the Ciphertext Lifecycle

**Encrypting the same value multiple times:** under standard Transit encryption settings, each encryption can generate a different ciphertext due to nonce usage; do not directly compare two ciphertexts to determine whether two plaintexts are equal. Convergent encryption is a specialized case and does not apply by default to this example.

**Key version:** the **vault:v1:** prefix indicates the key version used in the ciphertext. When an administrator rotates the key, new encryptions can receive a new version, while old ciphertexts can still be decrypted with key versions that remain permitted. Therefore, do not remove the prefix or enforce that ciphertexts may only contain **v1**.

**Decryption permissions:** if multiple services interact with the data, a write-only service should have encrypt permission separated from decrypt permission. A token permitted to encrypt is not automatically permitted to decrypt.

**Where decryption occurs:** only decrypt when plaintext is genuinely needed, within an authenticated and authorized processing scope. Do not place plaintext in shared caches, traces, exception messages, or logs for debugging convenience.

**Operational cost:** each encrypt/decrypt call typically requires a network request to Vault; encrypting thousands of fields individually can affect latency and throughput. For large datasets or application-side encryption requirements, study envelope encryption with Transit Data Keys; that is a different problem from encrypting a single value via the Transit API.

## 8. Integration Testing the Encrypt–Decrypt Round Trip

Meaningful testing must run against a test Vault with Transit enabled, the **customer-data** key created, and a test workload having encrypt/decrypt permissions. This is real integration testing, not merely mocking Vault's return values.

JUnit 5 example in a Spring Boot project configured with Vault connectivity for the test profile:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerDataCryptoServiceIT {

    @Autowired
    private CustomerDataCryptoService cryptoService;

    @Test
    void encryptThenDecryptRestoresUnicodeValue() {
        String original = "Mã đơn hàng: DH-2026-001 – tiếng Việt";

        String ciphertext = cryptoService.encrypt(original);
        String restored = cryptoService.decrypt(ciphertext);

        assertThat(ciphertext).startsWith("vault:v");
        assertThat(ciphertext).isNotEqualTo(original);
        assertThat(restored).isEqualTo(original);
    }
}
~~~

To test permission boundaries, run another test with an **encrypt-only** identity: encrypt must succeed and decrypt must be rejected by Vault. Testing modified ciphertext or passing a wrong key name should yield an observable error without leaking plaintext. Tests involving connection loss or expired tokens should use an isolated test Vault/setup with bounded wait times.

Do not write assertions requiring two encryptions of the same plaintext to produce **different** ciphertexts across all configurations, as nonce handling and key options can vary by Transit usage policy.

## 9. Hands-on Checklist

1. Confirm the Transit mount, **customer-data** key, and workload policy exist; runtime tokens have only required permissions.
2. Encrypt a string containing Vietnamese characters via **opsForTransit().encrypt(...)** and store the full **vault:vN:...** ciphertext.
3. Read back the ciphertext and call **opsForTransit().decrypt(...)** with the right key; compare the resulting bytes/string with the original data.
4. Test with a token lacking decrypt permission or invalid ciphertext, verifying the application fails safely.
5. Inspect logs/tracing to confirm no plaintext, tokens, or full ciphertexts appear; verify the Vault connection uses proper TLS.

Once completed, you have implemented the core operation of **Spring Vault Transit**: a Java application encrypting and decrypting a value via **VaultTemplate/VaultOperations** using a key managed by HashiCorp Vault, with clear operation-level authorization and repeatable integration testing.
