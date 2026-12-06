# Integrated Practice: Encrypting Data with Transit and Performing Rewrap in Spring Vault

## 1. Goals and Real-World Problem

In a Java application using **SPRING_VAULT**, you need to protect sensitive order fields before writing them to a database. Encryption keys must be managed centrally in HashiCorp Vault, with the application authenticating by workload identity and receiving only the ACL permissions it truly needs. Over time, the security team wants to **rotate the Transit key** and upgrade stored ciphertexts to the new key version **without returning plaintext to the application**.

This practice combines four operations while keeping responsibilities clearly separated:

1. **Enable Transit and create the key**: an operator setup step, not a default privilege of business services.
2. **Encrypt**: the application sends Base64-encoded plaintext over TLS to Vault Transit and receives ciphertext in the form `vault:vN:...`.
3. **Rotate**: an operator creates a new key version; existing ciphertexts do not change automatically.
4. **Rewrap**: an application or separately authorized job sends old ciphertext to `transit/rewrap/:name` and receives ciphertext encrypted under the latest key version without ever receiving plaintext.

Expected outcome: the application stores the new ciphertext, updates records using conditional optimistic locking, avoids granting `decrypt` permission to the rewrap job, keeps tokens/secrets out of logs, and includes integration tests proving data integrity is preserved.

> **Scope:** all commands and data are for an isolated lab. Never create/rotate keys, edit policies, or run bulk rewraps on production Vault without change control, backups, and impact analysis.

## 2. Understanding Transit, Key Versions, and Rewrap

The **Transit secrets engine** provides cryptographic capabilities such as encrypt, decrypt, signing, and key version management. For standard symmetric encryption use cases, Vault keeps key material server-side; the application submits data via API, receives ciphertext, and stores that ciphertext in an external database.

| Concept | Example | Meaning |
| --- | --- | --- |
| Transit mount | `transit/` | Path where the engine is mounted |
| Key name | `orders-key` | Managed key name under the mount |
| Encrypt endpoint | `transit/encrypt/orders-key` | Produces ciphertext from Base64-encoded plaintext |
| Rotate endpoint | `transit/keys/orders-key/rotate` | Creates a new key version for subsequent encryptions |
| Rewrap endpoint | `transit/rewrap/orders-key` | Upgrades existing ciphertext to the latest encryption key version |
| Ciphertext | `vault:v1:...`, `vault:v2:...` | Version-tagged Transit output; not plaintext |

### 2.1. How Does Rewrap Differ from Rotate?

Suppose a Transit key's latest version is **v1**:

1. Encrypt record A → receive `vault:v1:...`.
2. Operator rotates → key's latest version becomes **v2**.
3. Encrypt record B after rotation → normally receives `vault:v2:...`.
4. **Record A still holds v1 ciphertext** in the database until processed.
5. Rewrap record A using the **same key** → Vault uses the matching key version to decrypt **inside Vault**, re-encrypts with the latest version, and returns a v2 ciphertext to the client.

**Rewrap is not rotate** and **does not automatically update your application's database**. It only produces new ciphertext; the client or job must write the result back to storage after validation.

Rewrap **does not migrate to a different key name**. Changing keys completely requires a dedicated migration design aligned with engine capabilities and limits. Standard rewrap operates on the **same Transit key name**, upgrading the **version of that key**.

### 2.2. Data Boundaries

```mermaid
sequenceDiagram
    autonumber
    participant App as Orders Service
    participant DB as Application Database
    participant Vault as Vault Transit
    participant Ops as Operator
    App->>Vault: POST transit/encrypt/orders-key (Base64 plaintext)
    Vault-->>App: ciphertext vault:v1:...
    App->>DB: INSERT ciphertext v1
    Ops->>Vault: POST transit/keys/orders-key/rotate
    Vault-->>Ops: Latest key version v2
    App->>DB: SELECT ciphertext v1
    DB-->>App: ciphertext vault:v1:...
    App->>Vault: POST transit/rewrap/orders-key (ciphertext v1)
    Note over Vault: Decrypt and re-encrypt internally
    Vault-->>App: ciphertext vault:v2:...
    App->>DB: UPDATE with optimistic lock
```

The strength of rewrap is that **plaintext is never returned to the rewrap client**. That does not remove the duty to protect ciphertext, key controls, TLS, database permissions, and audit trails. During encryption, initial plaintext still travels from the application to Vault over the network; for ultra-sensitive data, evaluate your threat model and extra safeguards.

## 3. Preparing the Practice Environment

Assumptions:

- A dev/test Vault is running and reachable at a configured `VAULT_ADDR`, with environment-appropriate TLS.
- An operator holds rights to enable secrets engines, create/rotate keys, and manage policies.
- A Java 17+ app with Spring Vault and a `VaultTemplate` configured with endpoint, TLS, and workload authentication (e.g., AppRole or Kubernetes auth).
- A test database storing ciphertext alongside record ID and row version to exercise optimistic locking.
- Tests use dummy data. **Never use root or operator tokens inside business applications.**

Inspect Vault and current mounts:

```bash
vault status
vault secrets list
```

If Transit is **not yet** mounted at `transit/`, an operator can enable it in the test environment:

```bash
vault secrets enable -path=transit transit
```

Do not re-run enable if the mount already exists. If your organization mounts Transit at `crypto/`, change all endpoints, policies, and Java paths in this guide from `transit/...` to `crypto/...`.

### 3.1. Creating a Key for the Lab

```bash
# Operator only, on a test Vault.
vault write -f transit/keys/orders-key

# Inspect key metadata; does not export key material.
vault read transit/keys/orders-key
```

When created, Transit normally defaults to a symmetric key type suited for encrypt/decrypt, such as AES-256-GCM. In the lab you may specify the type explicitly:

```bash
# Use only if orders-key does NOT already exist.
vault write transit/keys/orders-key type=aes256-gcm96
```

These two key-creation commands are **alternatives**, not sequential steps. Pick one matching your test Vault setup. For an existing key, do not expect calling create again to change its type; key types and constraints are often immutable after creation.

## 4. Separating Vault Permissions by Workload

A core principle of this integrated practice is that **encrypt does not imply decrypt**. The rewrap job can be granted the rewrap endpoint **without needing `decrypt`**.

### 4.1. Policy for an Encrypt-Only Service

```hcl
# orders-encrypt.hcl
path "transit/encrypt/orders-key" {
  capabilities = ["update"]
}
```

### 4.2. Policy for a Rewrap-Only Job

```hcl
# orders-rewrap.hcl
path "transit/rewrap/orders-key" {
  capabilities = ["update"]
}
```

### 4.3. Policy for Operators Managing Key Versions

```hcl
# orders-key-operator.hcl
path "transit/keys/orders-key" {
  capabilities = ["read"]
}

path "transit/keys/orders-key/rotate" {
  capabilities = ["update"]
}
```

If key creation is needed, operators require separate rights on the creation endpoint per API contract and provisioning workflow. **Never open `transit/keys/*`, `transit/decrypt/*`, or `sys/*` to all applications** just to make one example pass.

Operator commands to load policies in the test Vault:

```bash
vault policy write orders-encrypt orders-encrypt.hcl
vault policy write orders-rewrap orders-rewrap.hcl
vault policy write orders-key-operator orders-key-operator.hcl
```

These HCL snippets show illustrative content; create and apply them in test infrastructure via your own process. Bind each policy to its **respective AppRole/Kubernetes role** to issue short-lived workload tokens. Never hand one token possessing encrypt, decrypt, rotate, and rewrap to every service.

**Decrypt test case:** you may attach a dedicated test policy for `transit/decrypt/orders-key` to verify plaintext stays identical; never give that token to a production rewrap job.

## 5. Trying Encrypt, Rotate, and Rewrap via Vault CLI

First encrypt a sample string *containing no real data*. Transit requires the `plaintext` field to be **Base64-encoded** before sending:

```bash
# Run in a lab shell; sample data is completely synthetic.
PLAINTEXT_B64="$(printf '%s' 'order-demo|100' | base64 | tr -d '\n')"
vault write -format=json transit/encrypt/orders-key \
  plaintext="$PLAINTEXT_B64"
```

From the response, note the **`data.ciphertext` field**, e.g. `vault:v1:<CIPHERTEXT_BYTES>`. Never hand-craft a string that looks like ciphertext to call real APIs; it must come from Vault.

Operator creates a new key version:

```bash
vault write -f transit/keys/orders-key/rotate
vault read transit/keys/orders-key
```

Inspect key metadata to verify `latest_version`. If the new key started at version 1, after one successful rotation the latest version becomes 2.

Next, the job submits the ciphertext returned from the encrypt step:

```bash
# Replace placeholder with the actual ciphertext returned by Transit earlier.
vault write -format=json transit/rewrap/orders-key \
  ciphertext="<CIPHERTEXT_FROM_ENCRYPT>"
```

The rewrap response returns a new `data.ciphertext` field. Once rotation succeeded and no restrictions block it, the version prefix shifts from `vault:v1:...` to `vault:v2:...`. The payload bytes change even when plaintext is unchanged; **never compare ciphertexts to conclude two plaintexts differ**.

### 5.1. HTTP Contracts to Know

| Operation | Endpoint | Primary body | Useful response |
| --- | --- | --- | --- |
| Encrypt | POST `/v1/transit/encrypt/orders-key` | `{"plaintext":"<BASE64>"}` | `data.ciphertext` |
| Rotate key | POST `/v1/transit/keys/orders-key/rotate` | No plaintext needed | Inspect `latest_version` via key metadata read |
| Rewrap | POST `/v1/transit/rewrap/orders-key` | `{"ciphertext":"vault:v1:..."}` | `data.ciphertext` |
| Decrypt (authorized tests only) | POST `/v1/transit/decrypt/orders-key` | `{"ciphertext":"..."}` | Base64-encoded `data.plaintext` |

These are four **separate contracts**. Never send plaintext to rewrap, never send old ciphertext to encrypt, and never let a rewrap job call decrypt as an intermediate step.

## 6. Java Implementation Using VaultTemplate

Spring Vault includes dedicated Transit APIs, yet to clearly expose the `encrypt/rewrap` contract, this practice uses `VaultTemplate.write(path, body)`. It issues a POST to Vault using the configured token, SSL, and session.

Java 17+ example suitable for a Spring Boot application:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersTransitCrypto {

    private static final String ENCRYPT_PATH =
            "transit/encrypt/orders-key";
    private static final String REWRAP_PATH =
            "transit/rewrap/orders-key";

    private final VaultOperations vault;

    public OrdersTransitCrypto(VaultOperations vault) {
        this.vault = vault;
    }

    public String encrypt(String plaintext) {
        Objects.requireNonNull(plaintext, "plaintext");

        String encoded = Base64.getEncoder().encodeToString(
                plaintext.getBytes(StandardCharsets.UTF_8));
        VaultResponse response = vault.write(
                ENCRYPT_PATH,
                Map.of("plaintext", encoded));

        return extractCiphertext(response);
    }

    public String rewrap(String oldCiphertext) {
        if (oldCiphertext == null || oldCiphertext.isBlank()) {
            throw new IllegalArgumentException("Ciphertext is required");
        }

        VaultResponse response = vault.write(
                REWRAP_PATH,
                Map.of("ciphertext", oldCiphertext));

        return extractCiphertext(response);
    }

    private static String extractCiphertext(VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no ciphertext");
        }
        Object raw = response.getData().get("ciphertext");
        if (!(raw instanceof String ciphertext)
                || !ciphertext.startsWith("vault:v")) {
            throw new IllegalStateException("Invalid Transit response");
        }
        return ciphertext;
    }
}
```

Key points:

- `VaultOperations` enables mocking or swapping implementations in unit tests; `VaultTemplate` is typically the runtime bean.
- `encrypt` sends **Base64(UTF-8(plaintext))** per the Transit contract; the result is ciphertext, not JSON containing key material.
- `rewrap` sends only the old ciphertext, requiring no plaintext and never touching the decrypt endpoint.
- Both check `response.getData()`; Vault 403/400/5xx errors propagate from Spring Vault rather than silently turning into empty strings.
- This example uses `String` for clarity. With truly sensitive data, assess JVM heap retention of plaintext, logging, heap dumps, and byte array lifetime; never log raw request objects.

**Configuration security:** tokens must never be hardcoded in the class. For real workloads, configure Kubernetes auth, AppRole, or equivalent with narrow policies. Also verify the Vault endpoint, CA/TLS, and Enterprise namespace if used.

### 6.1. Using the Result in the Application

```java
String ciphertextV1 = ordersTransitCrypto.encrypt("order-demo|100");
// Store ciphertextV1 in the test DB's ciphertext column.

// After the operator rotates orders-key:
String ciphertextLatest = ordersTransitCrypto.rewrap(ciphertextV1);
// Write to DB only after ensuring the row has not changed since read.
```

**Never log plaintext, ciphertext, or token values** to management endpoints or routine traces. Ciphertext is not plaintext, yet it remains business data tied to record/tenant IDs and can be analyzed or probed against decrypt permissions.

## 7. Handling Derived Keys and Context Properly

In some multi-tenant designs, a Transit key is created with `derived=true`. Encrypt/decrypt/rewrap requests must then supply a **Base64-encoded `context`** matching the key's rules.

Illustrative snippet for a key **created and configured with derivation**:

```java
String context = Base64.getEncoder().encodeToString(
        "tenant-demo".getBytes(StandardCharsets.UTF_8));
String plaintext = Base64.getEncoder().encodeToString(
        "order-demo|100".getBytes(StandardCharsets.UTF_8));

VaultResponse encrypted = vault.write(
        "transit/encrypt/tenant-orders-key",
        Map.of("plaintext", plaintext, "context", context));

String ciphertext = (String) encrypted.getData().get("ciphertext");

VaultResponse rewrapped = vault.write(
        "transit/rewrap/tenant-orders-key",
        Map.of("ciphertext", ciphertext, "context", context));
```

This snippet assumes `tenant-orders-key` is configured for derived context. Include null/schema checks like the helper in section 6 in production code.

Rules:

1. **Use the exact same context for encrypt and rewrap**; a mismatched or missing context prevents Vault from decrypting the old ciphertext.
2. Persist a stable context or derive it deterministically per record/tenant. It must match **byte-for-byte**, not merely look similar in UI output.
3. Context is not a password; never rely on context as a tenant authentication mechanism. The application must **authorize the tenant** before calling Transit.
4. Never arbitrarily reuse key names or derived contexts to "move tenants." Changing the context makes older data unreadable and un-rewrappable.
5. For non-derived keys, send only fields required by that key's API contract. Never copy `context` from a multi-tenant snippet into unrelated requests without checking key settings.

## 8. Storing Ciphertext and Safely Performing Bulk Rewrap

The API call is only half the problem. Storing encrypted records in a DB requires designing the **record lifecycle**.

Example table:

```sql
CREATE TABLE protected_orders (
    id          BIGINT PRIMARY KEY,
    ciphertext  TEXT NOT NULL,
    row_version BIGINT NOT NULL DEFAULT 0
);
```

A rewrap job processes small batches:

1. Fetch `id`, `ciphertext`, and `row_version` from the database; never load all rows into memory.
2. Call `transit/rewrap/orders-key` with the read ciphertext.
3. Validate the response and confirm the key version satisfies the target.
4. Persist the new ciphertext using **optimistic locking** so concurrent edits are never overwritten.
5. If the update affects 0 rows, reload the record and handle it later; **never force-overwrite** with stale ciphertext.
6. Persist plaintext-free checkpoints/progress, aggregate metrics, and bounded retries.

Conditional SQL update example (parameters must be bound via JDBC/JPA, never concatenated):

```sql
UPDATE protected_orders
SET ciphertext = :new_ciphertext,
    row_version = row_version + 1
WHERE id = :id
  AND row_version = :old_row_version
  AND ciphertext = :old_ciphertext;
```

If 0 rows were updated, another business transaction updated the record or another job rewrapped it concurrently. Never retry the update against the old snapshot, or you will **overwrite valid new business ciphertext**.

### 8.1. Should You Compare Ciphertext Strings After Rewrap?

Do not use `oldCiphertext.equals(newCiphertext)` to prove whether plaintext changed or stayed the same. Modern encryption uses random nonces; two distinct ciphertexts can represent identical plaintext.

You may cautiously inspect the version prefix (e.g., `vault:v2:...`) to **track migration progress**, but **never fabricate or edit prefixes** and never treat prefix parsing as a replacement for API checks, key policies, or authorized decryption tests. Ciphertext content is opaque: store and transmit it verbatim.

### 8.2. State Management After Rotation

Rotation increments `latest_version` on the key and affects new encryptions; it **does not automatically upgrade stored ciphertexts**. During migration, `vault:v1:...` and `vault:v2:...` records can coexist as long as the key still permits decrypting older versions.

Before raising `min_decryption_version` or disabling older key versions, verify all required ciphertexts have been rewrapped/migrated and tested. If Vault no longer permits decrypting the old ciphertext's key version, **rewrap will fail too**. Rewrap cannot rescue records once an old key version is prematurely disabled.

Never delete a Transit key or lose backups/key material while ciphertexts still need decryption. Key administration must follow a separate lifecycle from application jobs.

## 9. Distinguishing Token TTL, Key Version, and Application Data

| Lifecycle | Subject | What happens on expiration/change? |
| --- | --- | --- |
| Token TTL | Token Spring Vault uses for API calls | Token expires/renews/re-logs in; encrypt/rewrap requests may be rejected |
| Transit key version | Key version Vault uses to encrypt | Rotate creates a new version; old ciphertexts retain old versions until rewrapped |
| Secret lease | Dynamic credentials such as DB | Has `lease_id`, `lease_duration`, renew/revoke per backend |
| Ciphertext in DB | Encrypted application data | Persists until updated/deleted by app; does not expire with token TTL |
| X.509 Certificate | Certificate issued by PKI | Expires per `notAfter`; unrelated directly to Transit key versions |

Never confuse rewrap with lease renewal. Transit ciphertext is not a dynamic secret lease; you cannot "renew a lease" to turn `vault:v1` into `vault:v2`. Conversely, rotating a Transit key does not grant new permissions to a workload's token.

## 10. Common Errors and Recovery Behavior

| Symptom | Likely cause | Handling |
| --- | --- | --- |
| HTTP 403 on encrypt | Invalid/expired token or missing `update` on encrypt path | Verify workload auth, TTL, and exact path ACL; never switch to root |
| HTTP 403 on rewrap | Job lacks `update` on `transit/rewrap/orders-key` | Grant exact endpoint policy to job without granting decrypt |
| HTTP 403/400 on rotate | Identity lacks key admin permissions or malformed request | Separate operator role; verify endpoint/key |
| HTTP 400 on plaintext | Not Base64 or malformed body | Base64-encode UTF-8 bytes; check serializer |
| Rewrap fails after key rotation | Wrong key name/context or old key version disallowed for decrypt | Check matching key/context, `min_decryption_version`, and key metadata |
| DB still holds old ciphertext after job | Update skipped or optimistic lock failed | Check affected row counts/checkpoints; re-run safely |
| Vault 429/5xx, timeouts | Rate limits, Vault/network fault, or overloaded client | Bounded retry, backoff/jitter, circuit breaker |
| Ciphertext changed, test plaintext unchanged | Expected behavior of rewrap | Verify version and run authorized decrypt test |
| Ciphertext stays v1 | Rotation not run, wrong mount/key, or DB write failed | Verify `latest_version`, response, and updated DB rows |

**Never blindly retry every POST**: encrypt and rewrap produce different ciphertexts across invocations, and a timeout after Vault processed the request leaves the client unsure whether it completed. In DB jobs, drive retries from current DB row state and conditional updates. For 403 ACL denials, retries will never fix missing policy permissions.

### 10.1. Spring Vault Connections and Sessions

The application must handle connect/read timeouts, TLS trust, workload auth, and token lifecycles. Token/lease expiration or policy changes mid-job can cause partial batch failures. Jobs should maintain checkpoints, report errors cleanly, and resume from durable state without holding plaintext in long-lived queues.

Never log `VaultResponse.getData()`, encrypt request bodies, Vault tokens, JWTs, AppRole SecretIDs, plaintext, key material, or raw ciphertexts to dashboards. Instead, log operation group, HTTP status bucket, processed record count, target version, and duration.

## 11. Unit Testing Java Code

With JUnit 5 and Mockito, mock `VaultOperations` to verify **endpoints, Base64 encoding, and ciphertext responses** without a running Vault.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

class OrdersTransitCryptoTest {

    private final VaultOperations vault = mock(VaultOperations.class);
    private final OrdersTransitCrypto crypto = new OrdersTransitCrypto(vault);

    private static VaultResponse response(String ciphertext) {
        VaultResponse result = new VaultResponse();
        result.setData(Map.of("ciphertext", ciphertext));
        return result;
    }

    @Test
    void encryptSendsBase64Utf8Plaintext() {
        when(vault.write(eq("transit/encrypt/orders-key"), any()))
                .thenReturn(response("vault:v1:fake-test-ciphertext"));

        String result = crypto.encrypt("order-demo-sample");
        assertEquals("vault:v1:fake-test-ciphertext", result);

        @SuppressWarnings("unchecked")
        ArgumentCaptor<Map<String, Object>> captor =
                ArgumentCaptor.forClass(Map.class);
        verify(vault).write(eq("transit/encrypt/orders-key"), captor.capture());

        String encoded = (String) captor.getValue().get("plaintext");
        String decoded = new String(
                Base64.getDecoder().decode(encoded), StandardCharsets.UTF_8);
        assertEquals("order-demo-sample", decoded);
    }

    @Test
    void rewrapNeverCallsDecrypt() {
        when(vault.write(eq("transit/rewrap/orders-key"), any()))
                .thenReturn(response("vault:v2:fake-test-ciphertext"));

        String result = crypto.rewrap("vault:v1:old-test-value");
        assertEquals("vault:v2:fake-test-ciphertext", result);

        verify(vault).write(
                eq("transit/rewrap/orders-key"),
                eq(Map.of("ciphertext", "vault:v1:old-test-value")));
        verify(vault, never()).write(eq("transit/decrypt/orders-key"), any());
    }
}
```

Here `fake-test-ciphertext` is strictly a **mock string for unit testing**, not a valid Transit ciphertext to send to Vault. The test verifies that Java invokes the expected API; it does not prove Vault can rewrap a ciphertext or that policies are configured properly. Those require integration tests.

## 12. Integration Testing with a Real Vault

Against an isolated test Vault (e.g., via Testcontainers), an integration test suite should execute:

1. Operator enables Transit mount and creates `orders-key` at version 1.
2. Service with `orders-encrypt` policy encrypts dummy plaintext; assert response returns valid ciphertext and no key material.
3. Token holding only `encrypt` tries calling `rewrap` or `decrypt`: must be rejected by Vault ACL.
4. Operator rotates key to version 2; assert `latest_version` metadata incremented.
5. Job with `orders-rewrap` policy rewraps v1 ciphertext; assert returned ciphertext carries the expected version and no plaintext field.
6. Use a **separate test identity holding decrypt permission** to decrypt both v1 and v2 ciphertexts, Base64-decode them, and assert identical plaintext bytes; never grant decrypt to production rewrap jobs.
7. Persist new ciphertext in the test DB using optimistic locking; simulate concurrent updates and verify newly modified business rows are never overwritten.
8. Test the same ciphertext with a wrong key name or context to confirm the system never falls back to an unsafe decryption path.
9. Simulate expired tokens, HTTP 403, 429, 5xx, and timeouts; verify bounded retries, checkpoints, and secret-free logs.
10. If raising `min_decryption_version`, do so **only after** all test records migrated to the new version; verify operations on older ciphertexts are blocked as expected.

Even when integration tests use dummy sensitive values, never dump requests/responses into CI logs. Tear down keys, mounts, policies, tokens, and test DBs inside the isolated environment without touching shared resources.

### 12.1. Permission Matrix to Test

| Identity | Encrypt | Rewrap | Decrypt | Rotate |
| --- | --- | --- | --- | --- |
| `orders-encrypt` | Allowed | Denied | Denied | Denied |
| `orders-rewrap` | Denied | Allowed | Denied | Denied |
| `orders-key-operator` | Separate policy if needed; not by default | Not by default | Not by default | Allowed |
| `orders-test-decrypt` | Per test policy | Per test policy | Allowed | Denied |

If tests run with a root token, negative ACL results are meaningless. Issue **role-restricted tokens** per group and run requests under those tokens. When Vault returns 403, distinguish expired tokens from ACL denials by verifying token validity and path capabilities.

## 13. Observability and Performance of Rewrap Jobs

A job rewrapping millions of records must run like a **checkpointed migration**, not an unbounded loop hammering Vault:

- **Batch size and concurrency:** start small and tune against latency, 429/5xx rates, Vault resources, and database limits. Do not assume server-side backpressure.
- **Progress:** track records scanned, rewrapped, skipped, conflicted, and failed by error type; avoid putting record IDs in metric labels.
- **DB-level idempotency:** jobs can resume safely without overwriting newer writes; version mismatches trigger reload/reconciliation.
- **Retries:** exponential backoff with jitter for transient errors; halt/alert on auth/policy failures; avoid generating redundant ciphertext versions unnecessarily.
- **Deadlines and rollback:** track target version progress, keep old decryption versions enabled during transition, and support clean pauses.
- **Security:** TLS, workload sessions, and never exposing tokens, sensitive contexts, raw ciphertexts, or plaintexts on admin endpoints.

Example **application-defined** aggregate metrics:

```text
vault_rewrap_records_total{outcome="updated",key_group="orders"} 4800
vault_rewrap_records_total{outcome="conflict",key_group="orders"} 16
vault_rewrap_records_total{outcome="failed",key_group="orders"} 4
```

Never attach `lease_id`, `token`, `ciphertext`, user IDs, or full paths as labels. To inspect failed records, use an access-controlled audit/job journal that stores no plaintext.

## 14. Extension Exercises

**Exercise 1 — Permissions:** Why does a rewrap job not need `decrypt` permission even though Vault must decrypt the ciphertext internally?

**Hint:** Transit decrypts and re-encrypts entirely inside Vault. The rewrap endpoint returns only new ciphertext to the caller. An ACL on `transit/rewrap/orders-key` authorizes that operation without granting `transit/decrypt/orders-key`.

**Exercise 2 — Key version:** The operator rotated the key from v1 to v2, yet the DB still holds v1 ciphertexts. Did rotation fail?

**Answer:** No. Rotation only creates a new key version. You must run rewrap and update DB records with concurrency control.

**Exercise 3 — Context:** Ciphertext was encrypted using tenant A's Base64 context, but the rewrap job passed tenant B's context. What should you inspect?

**Answer:** Context must match the original byte-for-byte on derived keys; a wrong context fails. Inspect tenant metadata and never use this error as an excuse to grant decrypt to the job.

**Exercise 4 — Concurrent writes:** While the rewrap job runs, a live request updates the same order's ciphertext. What should the job do?

**Answer:** Execute a conditional `UPDATE` checking `row_version` and the original ciphertext. On conflict, discard the stale write, reload the record, and handle its current state.

**Exercise 5 — Failure after disabling old version:** Before the job finished rewrapping all v1 records, an operator bumped `min_decryption_version` to 2. Why can the remaining records no longer migrate?

**Answer:** Vault refuses to use key version v1 to decrypt old ciphertexts, and rewrap must decrypt the old version inside Vault before re-encrypting. Always ensure migration finishes before retiring older decryption versions.

## 15. Pre-Production Checklist

- [ ] Transit mount/key and key type are accurate; `latest_version` and allowed decryption versions are known.
- [ ] Operator rotate, encrypt service, rewrap job, and test decrypt identities are separated; zero root tokens in workloads.
- [ ] Mount, path, TLS, namespace, and workload auth verified.
- [ ] Plaintext is Base64-encoded accurately from UTF-8 bytes; ciphertext stored opaque without tampering with prefixes.
- [ ] For derived keys, context is stored or reproduced consistently across encrypt and rewrap.
- [ ] DB backups, checkpoints, optimistic locking, and conflict handling are in place.
- [ ] `min_decryption_version` is never raised until all old ciphertexts have been inventoried and migrated.
- [ ] Integration tests ran with Vault, key rotation, rewrap, and plaintext verification under an isolated test identity.
- [ ] Retries and concurrency are bounded; pause/recovery procedures exist for migrations.
- [ ] Logs, metrics, admin endpoints, and CI reports never expose plaintext, tokens, or private keys.

## 16. Summary

In Spring Vault, **Transit encrypt** protects application data with Vault-managed keys; **rotate** creates a new key version; **rewrap** upgrades old ciphertexts to the new version **without returning plaintext to the job**. A complete solution requires more than API calls: least-privilege permissions, workload auth, concurrency-safe persistence, key version management, error handling, and integration testing.

Core principle: **keep plaintext strictly within authorized boundaries, never grant decrypt to rewrap-only jobs, and never disable older decryption versions before migration completes**.

### References

- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Transit Operations](https://docs.spring.io/spring-vault/reference/vault/vault-transit.html)
- [HashiCorp Vault — ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
