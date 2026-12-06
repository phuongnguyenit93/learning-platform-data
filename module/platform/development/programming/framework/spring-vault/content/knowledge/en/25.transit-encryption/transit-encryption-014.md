# Storing Ciphertext in the Application and Separating Decryption Permissions

When a Java application needs to protect sensitive data such as identification numbers, customer details, or profile content, encryption is only part of the problem. Equally important is **where encrypted data is stored, who is permitted to request decryption, and at which layer that permission is enforced**.

With **HashiCorp Vault Transit secrets engine**, an application can send plaintext to Vault for encryption, receive ciphertext back, and persist the ciphertext in its own database. Vault manages encryption keys and performs cryptographic operations; Vault Transit **does not store the data records that the application sent to be encrypted**. **Spring Vault** provides `VaultTemplate`/`VaultOperations` and `VaultTransitOperations` to invoke these operations from Java.

This lesson belongs to the **Transit Encryption** chapter of the `SPRING_VAULT` module. The focus is designing a **write flow that has encrypt permission without decrypt permission**, while granting decrypt permission only to workloads that genuinely need to read the original information. Scope includes ciphertext storage, Vault ACLs, Java examples, key lifecycle, integration testing, and error handling.

## 1. Objectives and Security Boundaries

Suppose the system has two workloads:

- **`profile-ingest`**: receives user input, encrypts it, and saves it to the database. This workload sees *newly submitted plaintext at ingestion time*, but must not be able to use Transit to decrypt stored ciphertexts.
- **`profile-review`**: executes a business workflow authorized to read original data after verifying the user, tenant, and data record. This workload is permitted to call Transit decrypt.

A third Vault role, **`security-operator`**, manages keys and rotation. It should not share tokens with either application workload.

```mermaid
flowchart LR
    U["Data source"] -->|"plaintext in request"| W["profile-ingest<br/>encrypt-only"]
    W -->|"Transit encrypt"| V["Vault Transit<br/>key: customer-pii"]
    V -->|"vault:vN:..."| W
    W -->|"INSERT ciphertext"| DB[("Database<br/>ciphertext + metadata")]
    DB -->|"SELECT ciphertext"| R["profile-review<br/>decrypt-only"]
    R -->|"Transit decrypt"| V
    V -->|"decrypted plaintext"| R
    R -->|"Business use only<br/>after authorization"| C["Authorized read feature"]
```

**Two boundaries must be maintained simultaneously:**

1. **Key boundary:** the database does not hold the Transit key; the application does not read raw keys from Vault. If only a database backup is leaked, an attacker cannot decrypt using ciphertext alone.
2. **Permission boundary:** `profile-ingest`'s token/identity only has `transit/encrypt/...`; only `profile-review`'s token/identity has `transit/decrypt/...`. Permission to read ciphertext from the database **does not equate** to permission to decrypt at Vault.

This does **not** mean plaintext never appears in application memory. `profile-ingest` already received input plaintext and `profile-review` must receive output plaintext to complete business processing. Transit centralizes key usage permissions, yet cannot itself protect values present in request bodies, heap memory, logs, caches, replicas, or API responses.

## 2. What Exactly Needs to Be Stored?

### 2.1. Transit Ciphertext Format

After encrypting with a key named `customer-pii`, Vault returns a string of the form:

```text
vault:v1:<base64-encoded-encrypted-payload>
```

The example above illustrates **structure**, not a decryptable ciphertext. The `vault:` prefix identifies Transit encryption format, while `v1` is the **Transit key version used during encryption**. The remainder is encrypted data formatted for string transport/storage.

When the key is rotated, new ciphertexts may carry prefix `vault:v2:...`. Never remove `vault:vN:`, never slice out just the Base64 segment, and never manually rewrite `v1` to `v2`: Vault needs that version info to pick the right key when decrypting.

**Distinction:** the version in `vault:v2:...` is the *Transit key version*. It is not a database row version or a KV secrets engine v2 version.

### 2.2. Recommended Storage Schema

PostgreSQL example:

```sql
CREATE TABLE protected_profiles (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    ciphertext TEXT NOT NULL,
    transit_key VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_protected_profiles_tenant
    ON protected_profiles (tenant_id);
```

| Column | Purpose | Notes |
|---|---|---|
| `id` | Business record ID | Contains no plaintext |
| `tenant_id` | Partitioning and access-scope checks | Derived from authenticated context; never blindly trust client-sent values |
| `ciphertext` | **Intact** `vault:vN:...` string | Do not alter encoding or strip prefixes |
| `transit_key` | Key name used, e.g. `customer-pii` | Choose only from an allowlisted set of keys; never forward arbitrary user-supplied paths to Vault |
| `created_at` | Operational metadata | Not the key version creation timestamp |

Typical applications **do not need** to store plaintext alongside, raw encryption keys, Vault tokens, Base64-encoded plaintext, or cached decrypted outputs. Base64 is merely representation encoding, not secret protection.

If searching on sensitive data is needed, do not query `WHERE ciphertext = ?` to infer matching plaintexts: Transit by default produces different ciphertexts for repeated encryptions of identical plaintext. Search designs may require a blind index using HMAC with an independent key and leakage analysis of query patterns. Do not enable deterministic/convergent encryption just for SQL convenience without analyzing duplicate-leakage risks.

### 2.3. Application-Layer Storage Rules

- Write **ciphertext** within the database transaction; return `id` instead of echoing plaintext back.
- Store the full `vault:vN:...` string in a sufficiently wide text column; do not treat it as plain Base64.
- Use TLS connections to Vault and the database; manage tokens separately from stored data.
- Never place plaintext in logs, URLs, trace attributes, message queues, dead-letter queues, error messages, or custom audit payloads.
- Decrypt only when the business flow needs it and authorization is verified. Afterward, avoid keeping plaintext in caches or unnecessary responses.
- Protect database replicas, backups, and exports commensurate with metadata sensitivity. Encryption does not replace data retention/deletion policies and database permissions.

## 3. Separating Permissions with Vault Policies

Transit is mounted at `transit/`, and key `customer-pii` is pre-created by an operator. Encryption and decryption APIs have **different** paths:

| Workload or Role | Required Endpoint | Vault Capability | Not Needed |
|---|---|---|---|
| `profile-ingest` | `transit/encrypt/customer-pii` | `update` | `decrypt`, `keys`, `export` |
| `profile-review` | `transit/decrypt/customer-pii` | `update` | `encrypt`, `keys`, `export` |
| `ciphertext-migrator` (if applicable) | `transit/rewrap/customer-pii` | `update` | `decrypt` |
| `security-operator` | Key-administration endpoints per task | Granted separately per ops workflow | Never use admin tokens in application runtime |

For Vault Transit, encrypt and decrypt operations are typically HTTP `POST`, so the required capability is **`update`**. Do not grant `read` expecting to read plaintext from `/decrypt/...`.

**`profile-ingest` policy (encrypt-only):**

```hcl
# profile-ingest.hcl
path "transit/encrypt/customer-pii" {
  capabilities = ["update"]
}
```

**`profile-review` policy (decrypt-only):**

```hcl
# profile-review.hcl
path "transit/decrypt/customer-pii" {
  capabilities = ["update"]
}
```

**Dedicated policy for upgrading ciphertexts when rotating keys:**

```hcl
# ciphertext-migrator.hcl
path "transit/rewrap/customer-pii" {
  capabilities = ["update"]
}
```

Both workloads must receive **independent Vault identities and tokens**, such as two Kubernetes ServiceAccounts bound to two Vault Kubernetes auth roles, or two separate AppRoles. Runtime tokens receive only their corresponding policy. If both Java classes run inside one deployment sharing a single `VaultTemplate` whose token has both `encrypt` and `decrypt`, the code separation is purely organizational; **Vault no longer stops the write workload from calling decrypt**.

Also separate database permissions: `profile-ingest` has write permissions needed for ingestion; `profile-review` has read permissions scoped to authorized records. Never grant one DB account full-table privileges across all workloads merely because data is encrypted.

### AuthN and AuthZ Across Two Layers

```mermaid
flowchart TD
    A["Request to read sensitive data"] --> B{"User authenticated<br/>and authorized for this record?"}
    B -->|"No"| X["Deny at application"]
    B -->|"Yes"| C["Read ciphertext<br/>for exact tenant and record"]
    C --> D{"Workload token allowed<br/>POST /transit/decrypt/key?"}
    D -->|"No"| Y["Vault returns permission denied"]
    D -->|"Yes"| E["Decrypt and use plaintext<br/>within business scope"]
```

Vault policies check **the identity of the workload calling Vault**—they do not know which end user may view record `id=...`. Spring Security, tenant isolation, and application data ACLs must enforce that decision before decrypting. A decrypt-only token can still decrypt any valid ciphertext under that key if a caller supplies it; control DB read paths and business APIs strictly.

## 4. Workflow Example and CLI Verification

Practice only on a test Vault using dummy data. When `transit/` is not mounted yet, an operator can create the mount and key:

```bash
# Operator only; skip enable if transit/ already exists.
vault secrets enable -path=transit transit
vault write -f transit/keys/customer-pii
```

By default, Transit uses a symmetric key suitable for encryption/decryption (usually `aes256-gcm96`). Keys should be provisioned beforehand in an admin workflow so application runtimes need no key-creation permissions.

### 4.1. Encrypting with the Writer Identity

The `plaintext` sent to the Transit API must be **Base64-encoded at the HTTP layer**. In this example, `aGVsbG8=` is the Base64 of the UTF-8 string `hello`:

```bash
# Terminal logged into Vault with the profile-ingest identity.
# Example returned value: vault:v1:...
CIPHERTEXT=$(vault write -field=ciphertext \
    transit/encrypt/customer-pii \
    plaintext=aGVsbG8=)

# Save only that ciphertext variable/value into the demo database.
# Never copy plaintext or tokens to output files.
```

Corresponding HTTP example:

```http
POST /v1/transit/encrypt/customer-pii
X-Vault-Token: <writer-token>
Content-Type: application/json

{"plaintext":"aGVsbG8="}
```

The response includes `data.ciphertext` formatted as `vault:vN:...`. **The writer cannot decrypt** that ciphertext itself because its policy does not grant `transit/decrypt/customer-pii`.

### 4.2. Reading Ciphertext and Decrypting with the Reader Identity

When reading from the database, the reader takes the exact stored ciphertext string and calls:

```http
POST /v1/transit/decrypt/customer-pii
X-Vault-Token: <reader-token>
Content-Type: application/json

{"ciphertext":"vault:v1:<actual-payload-returned-by-vault>"}
```

The `data.plaintext` response contains **Base64 of the original data**. The application then decodes Base64 into UTF-8 bytes or appropriate binary data.

In the test CLI, log in with the `profile-review` identity and replace `<existing-ciphertext>` with the actual stored ciphertext:

```bash
vault write -field=plaintext \
    transit/decrypt/customer-pii \
    'ciphertext=vault:v1:<existing-ciphertext>'
```

The `plaintext` output here is still Base64 (`aGVsbG8=` for `hello`). Decode only in a lab environment authorized to inspect original data. Never log decrypted output in production systems.

Attempting to **call decrypt with the writer token** must fail with `permission denied`. Conversely, attempting to call encrypt with the reader token must also be denied if the reader only holds the `decrypt` policy. These negative tests prove authorization is enforced at Vault rather than relying merely on whether a Java service lacks a particular method.

## 5. Spring Vault: Writing Ciphertext and Controlled Reading

Spring Vault provides the `VaultTransitOperations` interface via `VaultOperations.opsForTransit("transit")`. This API accepts `Plaintext` and returns `Ciphertext`, well suited when explicit UTF-8 is required.

The sample below shows **two classes deployed in two separate workloads**, each configuring Spring Vault authentication independently according to section 3 policies. `JdbcTemplate` merely illustrates PostgreSQL writes/queries; DB connections are also authorized separately.

### 5.1. Workload `profile-ingest` — Encrypt and Store Only

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Ciphertext;
import org.springframework.vault.support.Plaintext;

@Service
public class ProtectedProfileWriter {

    private static final String KEY = "customer-pii";

    private final VaultTransitOperations transit;
    private final JdbcTemplate database;

    // This deployment's VaultOperations uses an encrypt-only token.
    public ProtectedProfileWriter(
            VaultOperations vault,
            JdbcTemplate database) {
        this.transit = vault.opsForTransit("transit");
        this.database = database;
    }

    public UUID save(String authorizedTenantId, String sensitiveText) {
        Objects.requireNonNull(authorizedTenantId);
        Objects.requireNonNull(sensitiveText);

        // Encrypt before DB write; specify charset explicitly.
        Plaintext bytes = Plaintext.of(sensitiveText, StandardCharsets.UTF_8);
        Ciphertext encrypted = transit.encrypt(KEY, bytes);

        UUID id = UUID.randomUUID();
        database.update(
            """
            INSERT INTO protected_profiles
                (id, tenant_id, ciphertext, transit_key)
            VALUES (?, ?, ?, ?)
            """,
            id,
            authorizedTenantId,
            encrypted.getCiphertext(),
            KEY
        );
        return id;
    }
}
```

`authorizedTenantId` must be derived server-side from authenticated identity and authorized business context—never accept a raw request value allowing arbitrary writes into another tenant.

**Critical invariant:** The `ciphertext` column receives only `encrypted.getCiphertext()`, while `sensitiveText` never enters the database. `transit.encrypt(...)` may fail before the INSERT; in that case never write the sensitive record in plaintext to "salvage" the request.

### 5.2. Workload `profile-review` — Authorize Then Decrypt

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Ciphertext;
import org.springframework.vault.support.Plaintext;

@Service
public class ProtectedProfileReader {

    private static final String KEY = "customer-pii";

    private final VaultTransitOperations transit;
    private final JdbcTemplate database;
    private final ProfileAccessGuard accessGuard;

    // This deployment's VaultOperations uses a decrypt-only token.
    public ProtectedProfileReader(
            VaultOperations vault,
            JdbcTemplate database,
            ProfileAccessGuard accessGuard) {
        this.transit = vault.opsForTransit("transit");
        this.database = database;
        this.accessGuard = accessGuard;
    }

    public String readForAuthorizedPurpose(
            UUID recordId, String authenticatedUserId) {

        Objects.requireNonNull(recordId);
        Objects.requireNonNull(authenticatedUserId);

        // 1. Application must verify user/tenant permission on the record itself.
        String authorizedTenantId =
                accessGuard.requireTenantForRead(authenticatedUserId, recordId);

        // 2. Read the exact ciphertext within the verified tenant.
        String ciphertext = database.queryForObject(
            """
            SELECT ciphertext
            FROM protected_profiles
            WHERE id = ? AND tenant_id = ? AND transit_key = ?
            """,
            String.class,
            recordId,
            authorizedTenantId,
            KEY
        );

        // 3. Only this workload holds a decrypt-only Vault token.
        Plaintext decrypted = transit.decrypt(KEY, Ciphertext.of(ciphertext));
        return decrypted.asString(StandardCharsets.UTF_8);
    }
}

// Business authorization contract; implementation belongs to the application.
interface ProfileAccessGuard {
    // Throws an exception if the user lacks permission to read this record/tenant.
    String requireTenantForRead(String userId, UUID recordId);
}
```

The example places a `ProfileAccessGuard` gate to emphasize that **a user's permission to read a record** is a distinct check from **the workload's `decrypt` permission**. In a real application, this guard must inspect the current principal provided by Spring Security (never trust a self-declared `authenticatedUserId` from a JSON/body), tenant, and record-level permissions before allowing plaintext access.

For non-text data, keep `byte[]` with `Plaintext.of(bytes)` and `decrypted.getPlaintext()`; never coerce binary data into a `String` using the default charset.

### Why Can't You Just Create Two Services in the Same JVM?

Suppose `ProtectedProfileWriter` and `ProtectedProfileReader` are packaged into the same Spring Boot process sharing one token granted both `encrypt` and `decrypt`. Any code inside that process can call `opsForTransit("transit").decrypt(...)` using that token. Class organization does not create a real security boundary.

To separate permissions via Vault ACLs, you need **two independent workload identities**: typically two deployments, two Kubernetes ServiceAccounts/AppRoles, and two corresponding Spring Vault sessions. If forced to run in one process, you would have to configure distinct clients/sessions while recognizing that a shared-JVM boundary is weaker than separate processes and tokens.

## 6. What Happens When Vault Fails?

Calling Transit is a **runtime dependency**: features requiring plaintext cannot operate if Vault is unreachable or the token is invalid. Error handling must ensure secrets do not accidentally leak when a request fails.

| Scenario | Possible Consequence | Handling Approach |
|---|---|---|
| `403 permission denied` | Writer token called decrypt, wrong policy, or mismatched role | Deny; emit authorization metric; inspect auth role/token policies |
| `400` due to invalid ciphertext/context | Truncated/tampered data, wrong key, or missing required context | Return no plaintext; investigate record integrity and format |
| `429` or `5xx` | Vault rate-limited or transient failure | Bounded retries, backoff, and timeouts; avoid request storms |
| Vault unreachable | Cannot encrypt/decrypt | Fail closed; never fall back to storing plaintext in DB |
| Record not found in DB | No ciphertext to decrypt | Return appropriate business status; do not fabricate data |
| DB INSERT fails after encrypt | Vault encrypted the data, but record was not persisted | Report storage error; retry with business idempotency without writing plaintext |
| Token expired/cannot renew | Transit requests fail | Re-run workload authentication; never fall back to a root token |

A fresh encryption can yield a different ciphertext for identical plaintext, so never use `ciphertext` as an idempotency key. Use a business-layer operation ID/record ID. When using queues, push only ciphertext into queues or use transport/staging designed securely; never push plaintext into a dead-letter queue for later processing.

### Logging and Monitoring

Record **operation, call count, latency, HTTP status, error code, standardized logical key name, and correlation ID**. Never log the body of `transit/encrypt` (contains Base64 plaintext), `transit/decrypt` response bodies (contains Base64 plaintext), or Vault tokens.

Vault audit devices aid visibility into operations and policy checks on the Vault side. Still, application logging/tracing/proxies must avoid recording raw requests/responses; audit capability alone does not make an integration safe. Configure alerts when an encrypt-only workload unexpectedly hits a decrypt endpoint or when decryption volume spikes anomalously.

## 7. Rotation, Rewrap, and Long-Lived Encrypted Data

Administrators can rotate a Transit key:

```bash
# Run only with an appropriately authorized operator identity.
vault write -f transit/keys/customer-pii/rotate
```

After rotation, new encryptions use the new key version (e.g., `vault:v2:...`). Existing `vault:v1:...` ciphertexts remain decryptable **if Vault retains the old key version and `min_decryption_version` permits it**. Never delete or disable old key versions while data still requires reading.

To upgrade old ciphertexts to the new key version **without bringing plaintext back to the application**, use the `rewrap` endpoint:

```http
POST /v1/transit/rewrap/customer-pii
X-Vault-Token: <migrator-token>
Content-Type: application/json

{"ciphertext":"vault:v1:<actual-payload>"}
```

Vault returns new ciphertext at the active version. The `ciphertext-migrator` workload overwrites the `ciphertext` column on that exact record; guard against concurrency so a newer update is not overwritten, e.g., `UPDATE ... WHERE ciphertext = <old-ciphertext>` alongside record ID, then check affected row count.

Spring Vault supports:

```java
VaultTransitOperations transit = vaultOperations.opsForTransit("transit");
String newCiphertext =
        transit.rewrap("customer-pii", oldCiphertext);
```

The migrator's token only needs `update` permission at `transit/rewrap/customer-pii`, not decrypt. **Rewrap differs from rotation**: rotation creates a new key version; rewrap updates existing ciphertexts to use the new version. The two steps can run on different schedules.

## 8. Context, Multi-Tenant Data, and Model Limits

Transit has a **derived key** mode that uses `context` for contextual key derivation. In this mode, both encrypt and decrypt must supply **the exact same matching context value**; the application must store or deterministically reconstruct context under stable rules. With Spring Vault, pass `VaultTransitContext` via `Plaintext.with(...)` or `Ciphertext.with(...)`.

However, context **does not replace authorization**. Attaching `tenant-123` to an encryption request does not itself prove the caller belongs to that tenant; a decrypt token permitted on that same Transit key can still pass another context if the application allows it. Enforce tenant checks server-side, separate DB permissions, and consider dedicated keys per domain/tenant when strong isolation is required.

Additionally:

- **Not synonymous with end-to-end encryption:** on decrypt, Vault returns plaintext to the authorized workload. If that workload or its token is compromised, data can be exposed.
- **Does not encrypt all fields automatically:** only values explicitly sent through Transit are protected by Transit. Surrounding columns like email, tenant, or status can leak information even when the payload is encrypted.
- **Not a plaintext search tool:** deterministic and convergent encryption trade off leaking duplicate patterns; adopt only after threat-model evaluation.
- **Not suited for very large streams sent as whole files:** for large data or high throughput, consider envelope encryption: encrypt data locally with a DEK, protect the DEK with Transit, and store the encrypted DEK with the ciphertext. That requires managing DEK lifecycle, memory, and separate decryption permissions.
- **Does not prevent plaintext exposure before/after Transit:** protect ingress, heap, responses, clipboards, screens, caches, and downstream systems.

## 9. Integration Testing Scenarios

The most important tests should run against a test Vault with **two genuinely independent tokens**, a test database, and a dedicated test Transit key.

| Scenario | Precondition | What to Verify |
|---|---|---|
| Writer saves data | Encrypt-only token, dummy plaintext | DB contains only `vault:vN:...`; no plaintext in columns or logs |
| Writer tries to decrypt | Encrypt-only token and valid ciphertext | Vault denies (typically `403`); app receives no plaintext |
| Reader decrypts | Decrypt-only token, authorized user | Recovers exact original bytes/UTF-8 |
| Reader tries to encrypt | Decrypt-only token | Vault denies; confirms no unintended encrypt permission |
| Wrong-tenant user | Workload token has decrypt, user lacks record permission | App rejects **before** calling Vault decrypt |
| Tampered ciphertext | DB string truncated/modified | Decryption fails; no original data returned or body logged |
| Expired token | Vault session no longer valid | Fails closed; no fallback to plaintext or admin token |
| Vault temporarily unreachable | Transit endpoint unavailable | Controlled error; no plaintext INSERT |
| Key rotation | Have `v1` ciphertext then rotate to `v2` | New ciphertexts carry new version; old ciphertexts still decrypt if policy permits |
| Rewrap | Migrator has `rewrap` but not `decrypt` | Ciphertext version increments; still decrypts via reader; migrator receives no plaintext |

### A Minimal Authorization Test

1. Operator provisions key `customer-pii` and applies the exact two policies from section 3.
2. Writer encrypts a test string and stores the full ciphertext in DB.
3. With the **writer token**, try `transit/decrypt/customer-pii` and verify rejection.
4. With the **reader token**, read ciphertext from DB, decrypt, and compare with the original value.
5. With the reader token, try `transit/encrypt/customer-pii` and verify rejection.
6. From an unauthorized client, call the API to read another tenant's record; verify no Vault decrypt request is made.
7. Rotate and rewrap under proper roles, then verify old data remains recoverable.

Never treat tests as passing if both services still share a broad-permission token. Inspect **effective policies** of the running token, including default/attached policies, because merely authoring two separate HCL files does not prove runtime permissions are actually separated.

## 10. Common Design Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Storing `plaintext` beside `ciphertext` for fast lookup | Negates most of the value of DB encryption | Store ciphertext only; design metadata/independent indexes |
| Granting writer both `encrypt` and `decrypt` | Compromised writer can decrypt historical data if it obtains ciphertexts | Separate workload identities and Vault policies |
| Sharing one Vault root/admin token | Every service gets excessive admin and read privileges | Workload-based auth, least-privilege policies, clear token lifecycle |
| Storing `tenant_id` in DB but skipping user checks | Reader could decrypt records belonging to the wrong tenant | Enforce principal + record AuthZ before calling Vault decrypt |
| Stripping `vault:vN:` when storing | Breaks Transit ciphertext format | Store the exact string returned by Vault |
| Letting clients specify arbitrary Transit key names | Can target wrong keys or cross domain boundaries | Use configured, server-side allowlisted keys only |
| Logging raw Vault requests/responses | May expose Base64-encoded plaintext | Log only status, latency, operation, and correlation ID |
| Deleting old key immediately on rotate | Old ciphertexts become permanently undecryptable | Rewrap, verify coverage, then raise min version policy |
| Writing plaintext on Vault outage for later processing | Creates an obvious leak path during incidents | Fail closed and apply controlled retries |

## 11. Self-Check Questions

1. If only a database backup containing `vault:v1:...` leaks without Transit decrypt permission, what additional barrier faces an attacker? Which plaintext sources outside the DB must still be considered?
2. Why does the presence of `transit.decrypt(...)` in the Java library not prove the workload is permitted to call decrypt?
3. Which endpoint needs `update` in a write-only workload's policy? Should `read` on `transit/keys/...` be granted?
4. Why must user and tenant permissions be checked before calling Vault even when the reader workload's token already has decrypt permission?
5. After key rotation, what conditions keep a `vault:v1:...` ciphertext decryptable?
6. Does a migrator workload using `rewrap` need to receive plaintext? Which race condition must be avoided when updating the DB?
7. If an application needs plaintext search, why is directly comparing two default ciphertexts unreliable?

**Key takeaway:** Ciphertext persistence is the application's responsibility, while keys and cryptographic operations are Vault Transit's responsibility. Limiting who can decrypt relies on **workload-identity Vault policies** combined with **user, tenant, and record authorization** inside the application.

## Official References

- [HashiCorp Vault — Transit secrets engine](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [HashiCorp Vault — Encrypt data in transit](https://developer.hashicorp.com/vault/tutorials/encryption-as-a-service/eaas-transit)
- [HashiCorp Vault — Rewrapping data after key rotation](https://developer.hashicorp.com/vault/tutorials/encryption-as-a-service/eaas-transit-rewrap)
- [HashiCorp Vault — Envelope encryption](https://developer.hashicorp.com/vault/docs/secrets/transit/envelope-encryption)
- [Spring Vault — Vault secrets engines / Transit](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultTransitOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html)
- [Spring Vault — Plaintext and Ciphertext value objects](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Plaintext.html)
