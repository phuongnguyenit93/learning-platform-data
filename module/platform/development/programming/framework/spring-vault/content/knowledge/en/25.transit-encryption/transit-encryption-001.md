# Transit Secrets Engine and the Encryption-as-a-Service Model

## 1. Objectives and Context

When a Java application needs to store sensitive information such as customer identification numbers, profile data, or transaction identifiers, the application must protect the data even if the database or a backup is compromised. The usual approach is to manage encryption keys directly inside the application. This approach creates additional problems: where are keys stored, who is allowed to decrypt, how are keys rotated, and how are key usages audited?

**HashiCorp Vault Transit secrets engine** solves an important part of that problem through the *Encryption as a Service* (EaaS) model. The application sends data to be encrypted to Vault over a protected connection; Vault uses the key it manages and returns the encrypted result to the application. The application keeps the ciphertext to store in its own system, while Vault holds and administers the key.

Within **Spring Vault**, a Java application uses `VaultTemplate` or the `VaultOperations` interface to call Transit APIs; at the same time, it must authenticate by workload identity, use policies with only the necessary permissions, handle errors, and operate the token lifecycle. This lesson focuses on the Transit mechanism, security boundaries, and how to integrate it into a Java service.

After this lesson, you will be able to:

- Distinguish Transit from the KV secrets engine, application-level encryption, and database storage encryption.
- Explain the `encrypt`, `decrypt`, and `rewrap` flows and the key version rotation process.
- Create keys, least-privilege policies, and invoke Transit from Spring Vault.
- Identify the limits of EaaS, and design error handling, monitoring, and integration tests.

## 2. What Transit Does and Does Not Do

Transit is a **secrets engine that performs cryptographic operations**. With the default symmetric key, Vault receives plaintext, encrypts it using the active key, and returns ciphertext containing key version information. On decryption, Vault receives ciphertext, locates the corresponding key version, and returns the plaintext if the caller is authorized.

**Transit does not store business plaintext or ciphertext on behalf of the application.** Vault stores configuration and key material; the application's database, object storage, or messaging system remains responsible for storing encrypted data. For example, a service stores an `email_encrypted` field in PostgreSQL and only calls Transit when it needs to read or update the email value.

| Solution | Managed Component | Primary Use | Limitations to Remember |
| --- | --- | --- | --- |
| Vault KV | Secret values, versions, and metadata | Providing sensitive configuration such as API keys or passwords | Not an API for encrypting arbitrary application data |
| Vault Transit | Cryptographic keys and operations on keys | Encryption, decryption, rewrap, and other cryptographic operations | Does not store business data; the service must call Vault |
| DB/disk encryption | Keys and encryption at the storage infrastructure layer | Protecting media or backup files | Users with DB query permissions may still see plaintext |
| In-application encryption | Keys or DEKs used by the application | Controlling processing, enabling client-side encryption | Application must manage key lifecycle and key exposure points |

Transit separates **key management and usage** from business logic. However, it does not eliminate plaintext everywhere: the Java service still holds plaintext before encryption and after decryption; Vault also processes plaintext while performing the operation. Therefore, TLS, memory security, data access policies, and log controls remain mandatory.

### 2.1. The EaaS Model in a Java System

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant App as Spring Boot API
    participant Vault as Vault Transit
    participant DB as Database

    Client->>App: Send data to be protected
    App->>Vault: encrypt(key, Base64(UTF-8(plaintext)))
    Note over App,Vault: TLS + workload-scoped Vault token
    Vault-->>App: ciphertext = vault:v1:...
    App->>DB: Save ciphertext
    DB-->>App: Success
    App-->>Client: Business result

    Client->>App: Request authorized data read
    App->>DB: Read ciphertext
    DB-->>App: vault:v1:...
    App->>Vault: decrypt(key, ciphertext)
    Vault-->>App: Base64(UTF-8(plaintext))
    App-->>Client: Data per client authorization
~~~

The key point of the diagram is **two independent authorization layers**. The application determines whether the end user is allowed to view the data; Vault determines whether the application workload is allowed to call the operation on a key. Having a token that allows `decrypt` does not mean any HTTP user may view the plaintext.

### 2.2. Cryptographic Mechanism and Data Format

With symmetric keys of type `aes256-gcm96` commonly used in Transit, Vault performs authenticated encryption (AEAD). The result protects both confidentiality and allows detecting tampered ciphertext. In normal mode, encrypting the same plaintext multiple times can produce different ciphertexts because a nonce is used; you cannot rely on comparing ciphertexts to check whether two plaintext values are equal.

A Transit result typically has the form:

~~~text
vault:v1:...
~~~

`v1` is the **Transit key version** used, not an API version or a format that the application parses itself to decrypt. Store the **entire ciphertext string** intact. When calling the API, the `plaintext` field must be the **Base64 encoding of the plaintext bytes**; Base64 is merely a data representation over JSON, **not security encryption**.

## 3. Initializing Transit and Applying the Least-Privilege Principle

The commands in this section illustrate how to administer Vault using the CLI, assuming a TLS connection to Vault is established and an appropriate administrative login session is active. Do not grant administrative permissions from an application that handles user requests.

### 3.1. Enabling the Engine and Creating a Key

~~~bash
# Executed once by an admin role, if the mount does not exist yet.
vault secrets enable -path=transit transit

# Create a symmetric AES key for the orders service data.
vault write -f transit/keys/orders-pii

# Inspect key metadata, not business data plaintext.
vault read transit/keys/orders-pii
~~~

`transit` is the mount name in this example; other systems may name it `crypto` or a dedicated mount. When changing the mount, all API paths and policies must change accordingly. The key `orders-pii` is the identifier **inside the mount**. In a production design, clearly decide the key type, export permissions, backup permissions, environment isolation, and operational requirements before creating it.

### 3.2. Authorization by Operation

Example HCL policy for a service that needs to encrypt, decrypt, and transition ciphertext to a new key:

~~~hcl
# orders-transit.hcl
path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}

path "transit/decrypt/orders-pii" {
  capabilities = ["update"]
}

path "transit/rewrap/orders-pii" {
  capabilities = ["update"]
}
~~~

An administrator applies it with `vault policy write orders-transit orders-transit.hcl`. For APIs using the POST method, the `update` capability is the primary permission required. A service that only writes data should be granted **`encrypt`**, not `decrypt`. A migration job can be granted `rewrap` separately. Permissions to create keys, rotate keys, change configuration, or delete keys must reside with the corresponding administrative role, not in the application policy.

| Identity | Appropriate Permission | Purpose |
| --- | --- | --- |
| `orders-writer` | `transit/encrypt/orders-pii` | Writing new sensitive information |
| `orders-reader` | `transit/decrypt/orders-pii` | Reading data after business authorization checks |
| `orders-migrator` | `transit/rewrap/orders-pii` | Upgrading the encryption version of stored data |
| Vault administrator | Controlled key management endpoints | Creating, rotating, and changing policies/configurations |

Do not use a root token or a wildcard `transit/*` policy for applications. At the same time, remember that Vault policies only bind the *service identity*; the Java API layer must still enforce end-user authentication and authorization.

### 3.3. Workload Authentication

Production should bind Vault permissions to workload identity and issue time-limited tokens:

1. In Kubernetes, a Pod has its own ServiceAccount; Vault Kubernetes auth verifies the JWT and binds the ServiceAccount/namespace to a Vault role.
2. The Vault role grants the required policy to the workload, such as `orders-transit`, with an appropriate token TTL.
3. Spring Vault uses the appropriate `ClientAuthentication` mechanism and manages the login/token session; only valid calls are executed.
4. Configure monitoring for token expiration, renewal, and re-authentication according to the auth method's characteristics. Tokens or JWTs must never be hardcoded in source code, written to logs, or committed to Git.

For example, after an administrator has enabled and configured Kubernetes auth with the Kubernetes API, a role bound to the exact ServiceAccount and namespace can be created:

~~~bash
vault write auth/kubernetes/role/orders-api \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  token_policies=orders-transit \
  token_ttl=1h
~~~

This role only illustrates the identity mapping part; the workload must still configure the Kubernetes login mechanism in Spring Vault, and the `orders-transit` policy must be created beforehand. Other options include AppRole, JWT/OIDC, or infrastructure-specific authentication mechanisms depending on where it runs. **Do not equate token lifecycle with key lifecycle:** a token is used to *authorize calling Vault* and can expire/be renewed; a Transit key is used to *encrypt data* and has an independent version history. Transit ciphertext is not a dynamic secret with an auto-expiring lease.

## 4. Core APIs: encrypt, decrypt, rewrap

The endpoints below sit under `/v1/` of the Vault HTTP API; when using `VaultTemplate`, the path passed in usually **does not include `/v1/`**.

### 4.1. Encrypt: Plaintext to Ciphertext

~~~http
POST /v1/transit/encrypt/orders-pii
Content-Type: application/json
X-Vault-Token: <workload-token>

{
  "plaintext": "aGVsbG8="
}
~~~

In the example, `aGVsbG8=` is the Base64 encoding of the UTF-8 string `hello`. A condensed response:

~~~json
{
  "data": {
    "ciphertext": "vault:v1:...",
    "key_version": 1
  }
}
~~~

The application stores `data.ciphertext`. Do not store plaintext in database tables, business logs, or queues just because Vault returned ciphertext.

### 4.2. Decrypt: Ciphertext to Plaintext

~~~http
POST /v1/transit/decrypt/orders-pii
Content-Type: application/json
X-Vault-Token: <workload-token>

{
  "ciphertext": "vault:v1:..."
}
~~~

The response contains `data.plaintext` in Base64 format. The recipient decodes Base64 to raw bytes and then converts to UTF-8 if the plaintext is a text string. For binary data, keep it as `byte[]` and avoid converting through `String`.

Vault verifies the key version and the authenticity of the ciphertext. An invalid string, tampered ciphertext, or mismatched key can cause the operation to fail; the application must not silently return empty data or fallback plaintext as if decryption succeeded.

### 4.3. Rewrap: Updating the Encryption Version

When a new key version exists, old ciphertext can be passed to the `rewrap` API:

~~~http
POST /v1/transit/rewrap/orders-pii
Content-Type: application/json
X-Vault-Token: <workload-token>

{
  "ciphertext": "vault:v1:..."
}
~~~

Vault decrypts and re-encrypts **inside Vault**, returning ciphertext under the current key version, such as `vault:v2:...`. The application does not receive plaintext in the `rewrap` response. This makes it possible to design a migration job that only has `rewrap` permission and no `decrypt` permission.

| Operation | Primary Input | Primary Output | Does the service need decrypt permission? |
| --- | --- | --- | --- |
| `encrypt` | Base64 Plaintext | Ciphertext | No |
| `decrypt` | Ciphertext | Base64 Plaintext | Yes |
| `rewrap` | Old Ciphertext | Ciphertext with current key | No; only needs rewrap permission |

## 5. Calling Transit with Spring Vault

The following example uses `VaultOperations` — the interface that `VaultTemplate` implements — to directly illustrate Vault's request/response structure. The application needs to configure a `VaultOperations` bean with an HTTPS endpoint, TLS trust, and workload-scoped `ClientAuthentication`. If the system uses Spring Cloud Vault to auto-configure the client, verify the beans and initialization mechanism against the project's actual starter version. Do not hardcode test tokens into production beans.

If configuring Spring Vault manually, a bean can wire together an endpoint and authentication strategy configured elsewhere:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration
class VaultClientConfiguration {
    @Bean
    VaultOperations vaultOperations(VaultEndpoint endpoint,
                                    ClientAuthentication authentication) {
        return new VaultTemplate(endpoint, authentication);
    }
}
~~~

This is the *wiring* part: the project still must provide `VaultEndpoint` and `ClientAuthentication` beans according to actual TLS, Kubernetes auth/AppRole, and token lifecycle configuration. Do not declare duplicate beans if Spring Cloud Vault already creates the appropriate client.

~~~java
package com.example.orders.security;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class TransitCryptoService {

    private static final String KEY_NAME = "orders-pii";
    private static final String MOUNT = "transit";

    private final VaultOperations vault;

    public TransitCryptoService(VaultOperations vault) {
        this.vault = vault;
    }

    public String encrypt(String plaintext) {
        Objects.requireNonNull(plaintext, "plaintext");

        String encoded = Base64.getEncoder().encodeToString(
                plaintext.getBytes(StandardCharsets.UTF_8));

        VaultResponse response = vault.write(
                MOUNT + "/encrypt/" + KEY_NAME,
                Map.of("plaintext", encoded));

        return requiredData(response, "ciphertext");
    }

    public String decrypt(String ciphertext) {
        Objects.requireNonNull(ciphertext, "ciphertext");

        VaultResponse response = vault.write(
                MOUNT + "/decrypt/" + KEY_NAME,
                Map.of("ciphertext", ciphertext));

        String encoded = requiredData(response, "plaintext");
        byte[] bytes = Base64.getDecoder().decode(encoded);
        return new String(bytes, StandardCharsets.UTF_8);
    }

    public String rewrap(String ciphertext) {
        Objects.requireNonNull(ciphertext, "ciphertext");

        VaultResponse response = vault.write(
                MOUNT + "/rewrap/" + KEY_NAME,
                Map.of("ciphertext", ciphertext));

        return requiredData(response, "ciphertext");
    }

    private static String requiredData(VaultResponse response, String field) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Transit response data");
        }

        Object value = response.getData().get(field);
        if (!(value instanceof String result) || result.isBlank()) {
            throw new IllegalStateException("Missing Transit field: " + field);
        }

        return result;
    }
}
~~~

**Design choices explained:**

- `VaultOperations` allows testing and swapping the client configuration without coupling the business service to how tokens are issued.
- `MOUNT` and `KEY_NAME` must match the Vault/policy configuration. In multi-environment systems, mount/key identifiers should be placed in controlled configuration rather than letting an HTTP controller decide the key name.
- `vault.write(...)` invokes a POST API and returns `VaultResponse`. HTTP error responses will result in client-layer exceptions; do not assume every request returns `data`.
- The example returns `String` for text data for ease of learning. For data requiring restricted plaintext residency on the heap, design the API to handle `byte[]` and clear temporary buffers appropriately; Java `String` cannot be guaranteed to be erased from memory immediately.
- Spring Vault also has specialized APIs per secrets engine. When using them, verify method signatures against the library version locked in the project; the Transit mechanisms and permissions remain the same.

### 5.1. Usage from the Business Layer

Suppose a customer record contains an `email_ciphertext` column:

~~~java
// When creating or updating a customer:
String ciphertext = transitCryptoService.encrypt(request.email());
customer.setEmailCiphertext(ciphertext);
customerRepository.save(customer);

// When a use case has verified permission to view the email:
String email = transitCryptoService.decrypt(
        customer.getEmailCiphertext());
~~~

Do not place `decrypt` by default in generic mappers, `toString()`, or JSON serialization mechanisms; those places can accidentally decrypt and return sensitive data to unauthorized callers. Only decrypt inside use cases that have verified authorization.

### 5.2. Data Format, Binary Payloads, and Context

With the Transit API, `plaintext` is the Base64 encoding of bytes. Unicode strings must be consistently UTF-8 encoded; binary data does not go through a UTF-8 step. Some derived-key usages require a Base64-encoded `context` supplied consistently across `encrypt`/`decrypt`/`rewrap`. Only enable derived keys, convergent encryption, or other cryptographic options after analyzing requirements, as they change API call preconditions and the security model.

To encrypt large amounts of data, **envelope encryption** can be chosen: Vault Transit generates or protects a data encryption key (DEK), and the application uses the DEK to encrypt payloads locally. In that case, the application must manage the lifecycle and clearing of the plaintext DEK in memory. Do not pass very large payloads through Transit byte by byte or use EaaS as a streaming service without load design.

## 6. Key Rotation and Ciphertext Update Strategies

A Transit key has multiple **key versions**. Rotation creates a new key version for subsequent encryptions; older ciphertexts still carry the old version prefix and can be decrypted if configuration permits.

~~~bash
# Admin role: create a new version.
vault write -f transit/keys/orders-pii/rotate

# Check metadata to find the latest version.
vault read transit/keys/orders-pii
~~~

If many older-version ciphertexts are already stored, there are two common approaches:

1. **Lazy rewrap**: whenever a record is processed, call `rewrap` and write back the new ciphertext within an appropriate update transaction.
2. **Batch migration**: a job with `rewrap` permission reads ciphertexts in batches, receives new-version ciphertexts, saves them using concurrency overwrite protection, and stores checkpoints to resume after failures.

For example, after all data to be retained has been transitioned to the new version, an administrator *can* set the minimum allowed decryption version:

~~~bash
# ONLY run after inventorying all v1 ciphertexts
# and verifying no old ciphertexts still require decryption.
vault write transit/keys/orders-pii/config min_decryption_version=2
~~~

Changing `min_decryption_version` too early can make older data or backups undecryptable under the current configuration. **Rotation does not automatically rewrap stored ciphertexts**; you must have a migration plan and test backup restoration. If key material is completely lost or a required version is intentionally destroyed, the ability to decrypt the associated ciphertexts is lost as well.

## 7. Trust Boundaries and Security Limits

Having Vault hold keys reduces the risk of key exposure if source code, container images, or the DB are accessed without authorization. However, EaaS still has boundaries:

| Scenario | How Does Transit Help? | Additional Controls |
| --- | --- | --- |
| DB backup is leaked | Sensitive data remains in ciphertext form | Protect keys, restrict decrypt permissions, avoid storing plaintext alongside |
| An encrypt-only token is leaked | The attacker has no decrypt permission via that token | Short TTL, token revocation, restrict access origin, auditing |
| A decrypt-capable token is leaked | Only protected within remaining permission limits; can be abused for decryption | Split permissions, anomaly detection, rapid revocation |
| JVM/service is compromised | The service can have plaintext read at the processing point | Runtime security, avoid sensitive debug/logging, enforce business permissions |
| Vault/network is unavailable | Cannot perform online encrypt/decrypt calls | HA, timeouts, bounded retries, recovery plan |
| Ciphertext is tampered with | Authenticated encryption mode can detect broken integrity | Do not ignore authentication errors, protect business integrity and data sources |

Three misconceptions to avoid:

1. **Base64 is not secure**: encoding a payload for transport over JSON is completely different from encryption.
2. **Having ciphertext does not mean you can search by plaintext value**: standard AEAD encryption does not allow equality comparisons using ciphertext. To search, design a separate index with information-leakage analysis rather than arbitrarily enabling convergent encryption.
3. **Key rotation does not equal immediate permission revocation**: token revocation/management affects who can use the API, while rotation creates a new key version. The two processes serve different purposes.

## 8. Error Handling and Resilient Operations

Transit calls are network calls. They can fail due to authentication, policy, invalid input, network latency, or Vault overload. The application should classify failures before deciding to retry.

| Symptom | Common Cause | Handling Approach |
| --- | --- | --- |
| `403` or permission error | Token lacks permission for the endpoint/key; wrong role/policy | Check auth role, mount, key, and policy; never grant root as a quick fix |
| `400` and input error | Malformed Base64, invalid ciphertext, missing `context`, or invalid parameters | Fix data/configuration; do not retry infinitely |
| `404` or non-existent path | Wrong mount, key, or endpoint | Verify mount/key names and provisioning process |
| `429`, `5xx`, timeout | Rate limit, Vault not ready, unstable network | Reasonable timeout; bounded retries with backoff/jitter and metrics |
| Decrypt fails on old ciphertext | Minimum version changed or key version missing | Check key history, batch migration, and backup policy |

Implementation principles:

- **Fail closed**: if decryption fails, return an appropriate business error; do not continue with empty data or fabricated plaintext.
- **Do not log sensitive data**: do not record `plaintext`, JWTs, tokens, or full Transit requests/responses. Vault audit logs and application logs must be configured with dedicated security policies.
- **Disciplined retries**: only retry transient errors; ensure DB writes after encryption do not create duplicate records when requests repeat. Ciphertexts from two encrypt calls can differ even for identical plaintext.
- **Timeouts and load limits**: limit concurrency, measure p50/p95/p99 latency for Transit operations, error rates by category, token login/renewal counts, and Vault HA status.
- **Separate administrative permissions**: automated service deployment systems should not have permissions to create/delete/rotate keys unless via a separate administrative workflow.
- **Recovery planning**: back up and restore Vault key material following supported procedures, test decrypting data from backups, and avoid depending on a single Vault instance.

Transit supports other cryptographic functions such as HMAC, digital signatures, verification, and data key generation. HMAC/digital signatures serve a different purpose than content confidentiality via encrypt/decrypt; do not mistakenly substitute one type of operation for another.

## 9. Integration Testing with a Real Vault

You should not mock Vault's algorithm in unit tests to claim encryption is secure. Unit tests can verify how the business service handles errors and invokes interfaces; **integration tests** must connect to an isolated test Vault (such as Vault dev mode in an isolated test environment, or a container with explicit configuration and lifecycle).

A minimal integration scenario:

1. Initialize the Transit mount, test key, and test policy in the test Vault. Do not use production keys/tokens.
2. With input containing Vietnamese or Unicode, call `encrypt`, and verify the output is valid ciphertext and does not contain the raw input.
3. Call `decrypt` with the right key, and verify the UTF-8 bytes/string match the original.
4. Call `rewrap` after rotating the test key; verify data decrypts properly and the ciphertext carries the new version.
5. Try calling `decrypt` using a token with only `encrypt` permission, expecting Vault to reject it.
6. Test tampered ciphertext, expired token, wrong mount/key, and temporarily unavailable Vault; verify the application reports appropriate errors, does not log plaintext, and does not return wrong data.

A simple round-trip test, with `TransitCryptoService` configured to connect to the test Vault, might look like:

~~~java
@Test
void encryptThenDecryptReturnsOriginalUnicodeText() {
    String original = "Customer number 42";
    String ciphertext = transitCryptoService.encrypt(original);

    assertThat(ciphertext).startsWith("vault:v");
    assertThat(ciphertext).doesNotContain(original);
    assertThat(transitCryptoService.decrypt(ciphertext))
            .isEqualTo(original);
}
~~~

This is an outline of part of a JUnit/AssertJ test: fixtures, Vault connection configuration, and container lifecycle must be set up by the project. Testing must always include real authorization checks to avoid the case where encryption/decryption works only because the service was over-privileged.

## 10. Hands-on Exercise and Self-Check Questions

**Hands-on exercise: protecting customer information fields**

Design an `Orders API` using Spring Vault with the `orders-pii` key. The system has a data writer service, an authorized data reader service, and a migration worker.

- Create a Transit mount and key in a test Vault environment; set separate policies for the three workloads.
- Write a Java adapter based on `VaultOperations` to encrypt/decrypt/rewrap; store ciphertext in the database and control the plaintext flow.
- Rotate the key, rewrap all test records, and prove the data remains readable.
- Intentionally supply the writer token to the decrypt API to confirm the operation is rejected.
- Measure processing time before/after adding Transit calls; choose appropriate timeouts and backoff based on actual results.

**Self-check questions:**

1. Why does Transit not replace databases and the KV secrets engine?
2. Why should the `transit/decrypt/orders-pii` permission be separated from `transit/encrypt/orders-pii`?
3. Why does rotating a key not automatically upgrade the version of all stored ciphertexts?
4. How does `rewrap` reduce the plaintext exposure surface during migration?
5. If a Java service has already received plaintext from a client, is using Transit alone sufficient to guarantee the data never appears in logs or memory dumps?

## 11. Summary

Vault Transit implements the **Encryption as a Service** model: Vault manages keys and performs cryptographic operations according to policies; the Java application holds and uses ciphertext within business workflows. Spring Vault helps integrate API calls via `VaultTemplate`/`VaultOperations`, but security quality depends on workload identity, authorization, plaintext handling, token monitoring, and key version management processes.

For real systems, design all three flows upfront: **encrypt → store ciphertext**, **authorize → decrypt**, and **rotate → rewrap → verify data**. Together with integration testing and a recovery plan, these flows determine whether Transit usage is secure and maintainable in the long run.
