# `@Encrypted`, `CryptoManager`, and the Encryption Key Lifecycle

## Objectives and Scope

In the **SPRING_DATA_COUCHBASE** module, a Spring Boot application uses Spring Data Couchbase to map JSON documents, operate `CouchbaseRepository` and `CouchbaseTemplate`, and run SQL++ queries on buckets/scopes/collections. Some business fields like `status` and `createdAt` must remain visible to the Query Service for filtering or indexing; yet `paymentReference`, internal secret codes, or personal identifiers may need to be **encrypted before being stored in Couchbase**.

**Field Level Encryption (FLE)** lets the Java SDK encrypt selected JSON fields inside the application process. In Spring Data Couchbase, the two core pieces are:

1. **`@Encrypted`** declares which fields are encrypted/decrypted along the integrated mapping path and, if needed, the encrypter alias or migration mode.
2. **`CryptoManager`** configures the **encrypter/decrypter**, algorithm provider, and how encryption keys are fetched from the **Keyring**. It determines whether legacy ciphertext stays readable after a key swap.

Having the annotation alone without a `CryptoManager`, or writing documents through a raw JSON path that skips the annotation, **provides no security guarantee**. Conversely, configuring `CryptoManager` without marking fields or calling an encryption-aware API does not automatically encrypt every string.

After completing this lesson, you will be able to:

- Place `@Encrypted` on entities and explain `encrypter`, `migration`, the default alias, and limitations with Jackson/`MappingCouchbaseConverter`.
- Distinguish **encrypter alias**, **`kid` (key ID)**, **algorithm `alg`**, **key material**, and **`CryptoManager` instance**.
- Configure Spring Data `AbstractCouchbaseConfiguration.cryptoManager()` or SDK `ClusterEnvironment.cryptoManager(...)` with a real keyring.
- Design **provision → activate → v1/v2 rotation → backfill → retire/revoke**, without losing data by deleting old keys too early.
- Identify write paths that can bypass FLE: KV `JsonObject`, sub-document mutations, SQL++ `UPDATE`, custom serialization, templates/projections, and reactive operations.
- Preserve TTL/CAS, tenant authorization, RBAC, and index/query controls when ciphertext replaces plaintext.
- Write tests proving **raw JSON is encrypted**, typed reads decrypt cleanly, negative tests catch wrong keys/tampered data, and key rotation works.

> **Technical Scope:** Couchbase Java SDK ≥ 3.0.5, `com.couchbase.client:couchbase-encryption` ≥ 3.0.0, and Spring Data Couchbase FLE integration since 5.0.0-RC1. These are **documented minimums**, not directives to deploy old releases. `@Encrypted.Migration` availability depends on the exact SDK version; check the API of your pinned dependency. The FLE library is **optional** and governed by the Couchbase Enterprise Subscription License; verify entitlement and compatibility matrices before production. Commands/fixtures using `training.commerce.orders` or bucket `it_fle_keys` are **strictly for learning/testing**, containing no real data.

## 1. Responsibility Diagram: Mapping, Crypto, Database, and KMS

```mermaid
flowchart LR
    USER["Authenticated principal + tenant policy"]
    ENTITY["Order Java entity with @Encrypted"]
    CONV["Spring Data converter / Jackson module"]
    CRYPTO["CryptoManager: encrypter + decrypter"]
    KEYRING["Keyring / approved KMS"]
    DOC["Couchbase raw JSON: encrypted$paymentReference"]
    USER --> ENTITY --> CONV --> CRYPTO
    CRYPTO <-->|"Fetch key for kid"| KEYRING
    CRYPTO -->|"Encrypt on write"| DOC
    DOC -->|"Ciphertext on read"| CRYPTO
    CRYPTO -->|"Decrypt"| CONV --> ENTITY
```

### 1.1. Protection Layers Are Independent

| Mechanism | What It Protects | What It **Does Not** Replace |
| --- | --- | --- |
| FLE | Sensitive fields before Couchbase receives the data | TLS, RBAC, API authorization, backup/host security |
| `couchbases://` / TLS | Bytes on the wire between SDK ↔ Server | Encrypting fields inside JSON that Server can query |
| Encryption at rest | Files/disks/backups per Server features and policy | Field-level FLE or limiting SDK user reads |
| RBAC | Operations per bucket/scope/collection | Row-level tenant ownership inside a shared collection |
| API authorization | Which user/tenant may read, modify, or decrypt fields | Key management, ciphertext protection, and log hygiene |

**Typical threat model:** An operator able to read raw documents yet **lacking the FLE key** sees only ciphertext on protected fields. Conversely, a backend with read access and the decryption key still sees plaintext in memory; it must enforce end-user permissions before returning DTOs, logging, or exporting.

FLE does not automatically encrypt document IDs, collection names, unmarked fields, `_class`, CAS, or TTL metadata. **Never** embed card numbers/PII inside document IDs or secondary plaintext fields expecting `@Encrypted` to hide them. For login passwords, use properly parameterized **password hashing**, never reversible encryption like FLE to verify passwords.

### 1.2. Sample Data and Query Contract

A document before FLE:

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "createdAt": "2026-11-01T10:00:00Z",
  "paymentReference": "LAB-PAY-REF-1001"
}
```

Once FLE is wired cleanly and persisted, illustrative raw JSON:

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "createdAt": "2026-11-01T10:00:00Z",
  "encrypted$paymentReference": {
    "alg": "AEAD_AES_256_CBC_HMAC_SHA512",
    "kid": "order-pii-v1",
    "ciphertext": "<base64-encoded-encrypted-payload>"
  }
}
```

`tenantId`, `status`, and `createdAt` can still participate in `WHERE`/`ORDER BY` per design policy. `paymentReference`, however, is no longer plaintext for the Query Service to match or index by original value. The `encrypted$...` envelope holds metadata and ciphertext; it is not a JSON object an app builds manually by renaming a field.

## 2. Understanding `@Encrypted` Accurately

Official annotation:

```java
import com.couchbase.client.java.encryption.annotation.Encrypted;
```

Spring Data Couchbase encrypts before write and decrypts after read along its integrated mapping path. The Java SDK processes the annotation via Jackson `EncryptionModule` and `CryptoManager`. **Having two serialization paths does not mean every KV/Query API runs the annotation automatically.**

### 2.1. Default, Alias, and Migration Syntax

```java
public class PaymentDetails {
    // Uses CryptoManager's default encrypter.
    @Encrypted
    private String paymentReference;

    // Uses a dedicated encrypter alias registered in CryptoManager.
    @Encrypted(encrypter = "orders-pii")
    private String internalMemo;

    // Use only during conversion of legacy PLAINTEXT fields to encrypted.
    @Encrypted(migration = Encrypted.Migration.FROM_UNENCRYPTED)
    private String legacyCustomerCode;
}
```

| Element | Meaning | Common Mistake |
| --- | --- | --- |
| `@Encrypted` | Uses **default encrypter** supplied by `CryptoManager` | Missing default encrypter or writer skipping FLE |
| `encrypter = "orders-pii"` | Selects a registered **encrypter alias** | Thinking `orders-pii` automatically names a key/algorithm |
| `migration = FROM_UNENCRYPTED` | Reads legacy plaintext during transition; rewrites encrypted | Leaving enabled forever, accidentally permitting plaintext downgrades |
| No `@Encrypted` | Mapper handles it as an ordinary field | Assuming every field gets encrypted just because `CryptoManager` exists |

The internal name of the default encrypter alias in the API is `__DEFAULT__`; you **do not** need to write that string in the annotation. `@Encrypted(encrypter = "orders-pii")` must point to a **real registered encrypter alias**, not the `kid` stamped into ciphertext, not the keystore name, and not `alg`. One alias can be configured to encrypt with `key-v1` at time A and `key-v2` at time B.

**Migration** is not meant for normal "rotate key `v1` to `v2`" flows: `v1` data is already valid ciphertext, so the requirement is keeping **`v1` accessible in keyring/decrypter**. `FROM_UNENCRYPTED` fits only when **previously unencrypted** data must convert to encrypted form.

### 2.2. Where Is the Annotation Placed?

Java SDK Jackson data binding allows `@Encrypted` on **fields** or matching getters/setters depending on serializer settings. Spring Data Couchbase inspects entity metadata per your version's mapping rules; the least ambiguous pattern is placing the annotation directly on the Java field and verifying in tests. With Java records, Lombok, immutable constructors, and custom `@Field` mappings, do not assume compatibility from plain JavaBean samples—verify with read/write integration tests.

**Never import the wrong package.** An `@Encrypted` annotation from another library will compile yet be ignored by Couchbase `CryptoManager`. Never assume an annotation on an HTTP DTO affects the persisted domain entity.

### 2.3. Minimal Entity with `@Encrypted`

```java
package example.orders;

import com.couchbase.client.java.encryption.annotation.Encrypted;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;
    private String tenantId;
    private String status;
    private String createdAt;

    @Encrypted
    private String paymentReference;

    protected Order() {}

    public Order(String id, String tenantId, String status,
                 String createdAt, String paymentReference) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
        this.createdAt = createdAt;
        this.paymentReference = paymentReference;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getCreatedAt() { return createdAt; }
    public String getPaymentReference() { return paymentReference; }
}
```

`@Scope("commerce")` and `@Collection("orders")` specify resource mapping; they **grant no DB privileges** and do not isolate tenants. In a shared collection, every `findById`/query must verify ownership before exposing decrypted `paymentReference` to the API.

### 2.4. Nested Fields, Nulls, and Versioning

Java SDK 3 supports FLE on deeper nested fields than SDK 2. For nested objects, test physical field names, serialization behavior, null/missing semantics, and schema migrations with raw JSON assertions. Never assume `null`/missing emits the same ciphertext behavior as non-null strings across versions; business policy must define missing-field behavior.

If an entity uses `@Version` for CAS/optimistic locking, that guards **concurrent update state**, not ciphertext integrity. Re-encrypting an unchanged plaintext produces different ciphertext bytes, so raw JSON diffing and CDC pipelines must account for this.

Source: [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html), [Java SDK — Encrypted API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/encryption/annotation/Encrypted.html).

## 3. Envelope, `alg`, `kid`, Alias, and Key Bytes

**Five distinct concepts:**

| Name | Example | Role |
| --- | --- | --- |
| **Logical property** | `paymentReference` | Field understood by the Java entity |
| **Encrypter alias** | `orders-pii` | Lookup name inside `CryptoManager` on **write** |
| **Key ID (`kid`)** | `order-pii-v1` | Key identifier stored in ciphertext for **reads** and audits |
| **Algorithm ID (`alg`)** | `AEAD_AES_256_CBC_HMAC_SHA512` | Tells the decrypter which algorithm to apply |
| **Key material** | 64 secret bytes | Actually used for encryption and integrity; never stored in JSON |

```mermaid
flowchart LR
    FIELD["@Encrypted(encrypter = orders-pii)"]
    ALIAS["CryptoManager alias: orders-pii"]
    KEY["Keyring: kid=order-pii-v1"]
    CIPHER["encrypted$paymentReference: alg / kid / ciphertext"]
    FIELD --> ALIAS
    ALIAS -->|"provider.encrypterForKey"| KEY
    KEY -->|"Encrypt"| CIPHER
    CIPHER -->|"Decrypter by alg + kid"| KEY
```

### 3.1. Standard Algorithm

The default provider is **`AEAD_AES_256_CBC_HMAC_SHA512`**, requiring a **64-byte** key (split across AES-256 and HMAC-SHA512). This is authenticated encryption implemented by the library; **never substitute raw AES-256-CBC** as equivalent. Never hand-roll "quick encryption" with `Cipher.getInstance("AES/CBC/...")` omitting integrity verification.

Couchbase docs state the standard provider's primitives can be FIPS-approved; this **does not automatically certify the whole application as FIPS-compliant**. Verify cryptographic modules/providers, operational modes, regulatory rules, and formal evidence required by your organization.

### 3.2. Common Misconceptions About `kid`

1. Naming an encrypter alias `orders-pii` does not mean `kid` will equal `orders-pii`. If that alias uses key `order-pii-v2`, ciphertext records that key ID.
2. **Never** hardcode that `kid` is always `v1`. The decrypter reads `kid` from the envelope and the keyring resolves the real key.
3. **Never** let HTTP clients pick arbitrary `kid`/encrypter aliases to try decrypting under another tenant's key.
4. `kid` is visible to accounts reading raw documents; it is **not** a secret, yet careless naming can leak tenant names or sensitive classifications. Design IDs without PII.
5. Editing `kid` inside JSON does not rotate keys; it breaks decryption or fails integrity checks.

### 3.3. Never Treat `encrypted$` as the Sole Check

Seeing a field named `encrypted$paymentReference` **does not prove** valid ciphertext. A buggy writer could copy plaintext or construct a bogus envelope. Verify all of:

- Plaintext `paymentReference` **is absent** from the raw document.
- The envelope has valid `alg`/`kid`/`ciphertext` structure and the expected key ID.
- Typed reads decrypt cleanly using the **exact provisioned keyring**, with zero plaintext fallback.
- Negative tests with wrong keys/tampering fail; positive tests stay isolated by tenant and environment.

Source: [Java SDK — FLE Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/encryption.html).

## 4. Dependencies, Licensing, and Runtime Configuration

### 4.1. One Dependency Is Not a Complete Setup

| Component | Purpose | How to Verify |
| --- | --- | --- |
| `spring-boot-starter-data-couchbase` | Spring Data mapping/repositories/templates | Dependency tree and context tests |
| `couchbase-encryption` | FLE implementation, providers/keyrings | Explicit declaration; check runtime classpath |
| `CryptoManager` | Selects encrypters/decrypters and field-mangling strategy | Path actually wired into Spring Data/SDK beans |
| `Keyring` | Resolves keys by `kid` | Read/write tests with `v1`, `v2`, and missing key |
| `@Encrypted` or `JsonObjectCrypto` | Marks fields and crypto-aware read/write APIs | Raw JSON inspection on test collection |
| DB connection/roles | KV/SQL++ collection access | Separate runtime user from provisioning/migration admin |
| KMS/secret store | Distributes keys/keystore passwords | ACLs, auditing, DR, rotation, env isolation |
| License/compatibility | Rights to use FLE and matching API versions | Pin versions, approvals, and regression tests |

In Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    // Version approved by the project's dependency management.
    implementation 'com.couchbase.client:couchbase-encryption:<approved-version>'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

`<approved-version>` is a placeholder **to replace**, not a resolvable version. Do not blindly copy every optional dependency from docs: for example, **Spring Vault** is needed only if adopting a `Vault Transit` integration and must match your Boot BOM. Equivalent Maven coordinates are `com.couchbase.client:couchbase-encryption` with an approved version.

**Never see code compile and assume FLE is enabled.** Core SDK/Boot starters do not enforce bundling this optional library. Verify runtime classpath, registered `CryptoManager`, active entity/serialization path, and physical ciphertext evidence.

### 4.2. Runtime Config Variables to Separate

```text
CB_CONNECTION_STRING=<cluster endpoint>
CB_APP_USERNAME=<runtime DB username>
CB_APP_PASSWORD=<DB secret>
CB_BUCKET_NAME=<environment bucket>

FLE_KEYSTORE_PATH=<read-only mounted keystore>
FLE_KEYSTORE_PASSWORD=<key store integrity password>
FLE_KEY_ENTRY_PASSWORD=<key entry protection password>
FLE_ACTIVE_KEY_ID=order-pii-v1
```

These lines are **variable names and placeholders**, not a `.env` file to commit. In production, prefer Vault/KMS/HSM over JCEKS. **DB password**, **FLE data key**, **keystore password**, **KMS token**, and **TLS private key** are distinct secrets—never reuse one value across types.

If `FLE_ACTIVE_KEY_ID` is runtime-configurable, validate it against an **allowlist of provisioned keyring versions**, never taking arbitrary key choices from client requests. Fail startup if config specifies `order-pii-v9` when the keyring only holds `v1`/`v2`.

## 5. Keyring: Provisioning, Storing, and Loading Keys

### 5.1. Key Lifecycle Model

```mermaid
stateDiagram-v2
    [*] --> PROVISIONED: Secure generation
    PROVISIONED --> ACTIVE: Selected for encrypting writes
    ACTIVE --> DECRYPT_ONLY: New key rolled out
    DECRYPT_ONLY --> RETIRED: Backfill/backups verified
    RETIRED --> [*]: Revoke/destroy per policy
    ACTIVE --> COMPROMISED: Suspected key exposure
    DECRYPT_ONLY --> COMPROMISED: Suspected key exposure
    COMPROMISED --> INCIDENT: Contain + rotate + notify
```

| State | Encrypts New Data? | Decrypts Old Data? | Conditions |
| --- | --- | --- | --- |
| **PROVISIONED** | Not yet | Tests only | Key has clear ID, ACLs, metadata, and owner |
| **ACTIVE** | Yes | Yes | Approved current write key |
| **DECRYPT_ONLY** | No on new writers | Yes | Historical data/backups still rely on key |
| **RETIRED** | No | Not for online apps | Only when no valid data/retention needs the key |
| **COMPROMISED** | No | Minimal per IR | Exposure assessment and emergency recovery required |

This is a **policy state machine** for system design; the library's `Keyring` API does not enforce an enum like this out of the box. Policy is enforced through encrypter config, key retrieval, KMS permissions, and provisioning workflows.

### 5.2. 64-Byte Keys with the Standard Provider

The **`AeadAes256CbcHmacSha512Provider`** requires **64 bytes of key material**. Never use `"123456"`, system timestamps, raw password hashes without a proper KDF, or tenant IDs as keys. Generate keys from an approved CSPRNG/HSM/KMS.

Example **for an isolated provisioning job only** to create a test JCEKS keyring:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

// KeyStoreKeyring: class from the couchbase-encryption library.
// Assumes FLE_KEYSTORE_PATH points to a NEW FILE in a test environment.
char[] storePassword =
    System.getenv("FLE_KEYSTORE_PASSWORD").toCharArray();
char[] entryPassword =
    System.getenv("FLE_KEY_ENTRY_PASSWORD").toCharArray();
byte[] key = new byte[64];
new SecureRandom().nextBytes(key);

try {
    KeyStore keyStore = KeyStore.getInstance("JCEKS");
    keyStore.load(null, storePassword);
    KeyStoreKeyring.setSecretKey(
        keyStore, "order-pii-v1", key, entryPassword);

    Path target = Path.of(System.getenv("FLE_KEYSTORE_PATH"));
    try (var stream = Files.newOutputStream(
            target, StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        keyStore.store(stream, storePassword);
    }
} finally {
    Arrays.fill(key, (byte) 0);
    Arrays.fill(storePassword, '\0');
    Arrays.fill(entryPassword, '\0');
}
```

**How to read this code:** This is a **provisioning snippet** to place in a class/test utility importing `KeyStoreKeyring`, not an HTTP API or command to run inside production containers. Validate environment variables and filesystem permissions **before running**; `CREATE_NEW` avoids accidental overwrites yet does not replace key-provisioning governance. Never print bytes/passwords to stdout, shell history, logs, or Git. Java may retain copies inside providers/keystores; zeroing local arrays reduces lifetime, not every copy in the heap.

In production, KMS/HSM/Vault solutions offer stronger generation, export controls, and auditing. **Not every KMS allows exporting 64 raw symmetric key bytes**; select an API/keyring provider compatible with both FLE design and your provider's policies.

### 5.3. Loading JCEKS as a Keyring (Minimal)

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;

char[] storePassword =
    System.getenv("FLE_KEYSTORE_PASSWORD").toCharArray();

KeyStore store = KeyStore.getInstance("JCEKS");
try (var input = Files.newInputStream(
        Path.of(System.getenv("FLE_KEYSTORE_PATH")))) {
    store.load(input, storePassword);
} finally {
    Arrays.fill(storePassword, '\0');
}

Keyring keyring = new KeyStoreKeyring(
    store,
    keyName -> System.getenv("FLE_KEY_ENTRY_PASSWORD")
);
```

`KeyStoreKeyring` takes a **per-`keyName` entry-password lookup**; this lab example uses one entry password. Production may separate passwords/ACLs per key, secret version, and service. `System.getenv` returns in-memory `String`s, so do not claim it is perfect secret protection; if strong rotation is required, design loaders/providers per supported APIs and security review.

**Never mount a test keyring into production**, and never copy a `v1`-only keystore once `v2` is active if it breaks `v2` decryption. Verify read-only mounts, process identity, secret versions, and recovery after node loss.

### 5.4. `kid` Invariants

- `kid` must be stable and unique across your key registry; the same `kid` must never resolve to different bytes across hosts/pods.
- `v2` encryption must stamp `kid=v2` in envelopes, while `v1` decryption resolves the **exact `v1` bytes** from the keyring.
- Renaming a key alias in code does not rewrite `kid` on existing documents.
- Never embed usernames, ID numbers, or secrets in `kid`.
- Verify `v1` documents remain readable on **every replica** during rollouts, not just one pod with the right keystore.
- If a key is suspected compromised, trigger **incident response** rather than extending `v1` trust solely to avoid downtime.

Source: [Java SDK — Encrypting Your Data](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html), [Java Encryption Library](https://github.com/couchbase/java-couchbase-encryption).

## 6. Building `CryptoManager`: One Writer Key, Multiple Reader Keys

### 6.1. Minimal Factory

Once a `Keyring` is loaded from the secret store:

```java
// Inside the FLE config class; keyring comes from a lifecycle-managed
// provider rather than generating new keys on every startup.
static CryptoManager buildCryptoManager(
        Keyring keyring, String activeKeyId) {
    var provider = AeadAes256CbcHmacSha512Provider.builder()
        .keyring(keyring)
        .build();

    return DefaultCryptoManager.builder()
        .decrypter(provider.decrypter())
        .defaultEncrypter(provider.encrypterForKey(activeKeyId))
        .build();
}
```

`Keyring`, `AeadAes256CbcHmacSha512Provider`, and `DefaultCryptoManager` come from the FLE Java library; `CryptoManager` is the abstraction in `com.couchbase.client.core.encryption`. Exact imports and implementation packages follow your **pinned FLE release**; this intentionally shows a **factory method** for a config module rather than a standalone Java file.

**Breakdown:**

1. `provider.encrypterForKey(activeKeyId)` creates the encrypter writing new data with the chosen key ID, e.g., `order-pii-v2`.
2. `provider.decrypter()` uses envelope `alg` and `kid` to query the keyring, so it still decrypts `v1` **while `v1` remains in the keyring**.
3. `defaultEncrypter(...)` serves `@Encrypted` fields without an explicit alias.
4. When using `@Encrypted(encrypter = "orders-pii")`, **register that named encrypter alias** via your pinned FLE builder API; it is not inferred from `activeKeyId`.

Never accept `activeKeyId` from HTTP headers or request bodies. In production, key lifecycle config is owned by security/platform teams with clear canary, rollout, and rollback rules. Fail startup if `activeKeyId` is not provisioned.

### 6.2. Named Aliases: Purpose and Version Transitions

Suppose an entity has two fields:

```java
@Encrypted(encrypter = "orders-pii")
private String paymentReference;

@Encrypted(encrypter = "support-secret")
private String internalSupportNote;
```

These are **two stable aliases** grouped by data purpose. Management policy can map:

| Point in Time | Alias | Key ID for New Writes |
| --- | --- | --- |
| Pre-rotation | `orders-pii` | `order-pii-v1` |
| Post-canary rollout | `orders-pii` | `order-pii-v2` |
| Unchanged | `support-secret` | `support-note-v3` |

You do not edit annotations across entities when rotating `v1 → v2`; you update the encrypter mapping inside `CryptoManager`. The **decrypter** retains `kid=v1` support while historical records live. Aliases govern **write policy**; envelope key IDs govern **read key resolution**.

**Important:** Builder methods for registering aliases vary by version; Spring Data docs state only that the name is configured when **adding the encrypter to `CryptoManager`**. Before using `@Encrypted(encrypter = "...")` in production, inspect the exact Java API of your pinned version, test both default and named encrypters, and verify the stamped `kid` after writes. Never invent a method name like `registerEncrypter` if your builder exposes a different one.

### 6.3. Why Not Instantiate `CryptoManager` per Request?

`CryptoManager` encapsulates crypto policy and lifecycle-managed providers/keyrings; Java SDK `Cluster` is a **long-lived** client managing connection pools and bootstrap state. Creating `Cluster`/`CryptoManager`/`Keyring` inside HTTP handlers:

- Adds connection and keystore-load overhead, hurting latency and wasting resources.
- Makes consistent `v1`/`v2` key management across requests difficult.
- Undermines KMS audit/ACLs and clean resource disposal.
- Risks mismatched FLE configurations or key-missing read paths.

Instead, build one **crypto configuration per application instance** with a secure keyring, wire it into the Spring Data/SDK client, and use a tested rollout/refresh flow. If a key provider supports dynamic reloads, verify whether the SDK holds a live reference or startup snapshot and when client restarts are required.

## 7. Integrating `CryptoManager` with Spring Data Couchbase

### 7.1. `AbstractCouchbaseConfiguration.cryptoManager()`

Spring Data Couchbase documents integration via override:

```java
import com.couchbase.client.core.encryption.CryptoManager;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableCouchbaseRepositories(basePackages = "example.orders")
public class OrdersCouchbaseConfiguration
        extends AbstractCouchbaseConfiguration {

    private final CryptoManager manager;

    public OrdersCouchbaseConfiguration(CryptoManager manager) {
        this.manager = manager;
    }

    @Override
    public String getConnectionString() {
        return require("CB_CONNECTION_STRING");
    }
    @Override
    public String getUserName() {
        return require("CB_APP_USERNAME");
    }
    @Override
    public String getPassword() {
        return require("CB_APP_PASSWORD");
    }
    @Override
    public String getBucketName() {
        return require("CB_BUCKET_NAME");
    }

    @Override
    protected CryptoManager cryptoManager() {
        return manager;
    }

    private static String require(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing config: " + name);
        }
        return value;
    }
}
```

This illustrates **one complete Spring Data configuration path**. `CryptoManager manager` comes from a dedicated provisioning bean—never generate random `v1` keys on every app startup. If a project already extends `AbstractCouchbaseConfiguration`, **update that class** instead of adding a second one; if relying entirely on Spring Boot auto-configuration, verify how to supply the FLE manager **without duplicating `Cluster`/client factory beans**.

**Why isn't `@Component` on `CryptoManager` enough?** Having a bean in the `ApplicationContext` does not prove `MappingCouchbaseConverter` or `ClusterEnvironment` actually uses it. Verify via `repository.save` followed by a raw document inspection as in Section 14. Test `CouchbaseTemplate` and reactive repositories separately.

### 7.2. Distinguishing Spring Data Paths from Java SDK Paths

| Read/Write Path | Required FLE Mechanism | Example |
| --- | --- | --- |
| `CouchbaseRepository.save(Order)` | Spring Data converter with `@Encrypted` + `CryptoManager` | Typed entity |
| `CouchbaseTemplate` typed operations | Properly configured mapping converter | Verify in runtime version |
| SDK `collection.upsert(id, Order)` | Jackson `EncryptionModule` + SDK environment `CryptoManager` | POJO binding |
| SDK `collection.upsert(id, JsonObject)` | Does not read annotations on another entity class | Requires `JsonObjectCrypto` |
| SDK `collection.mutateIn(...)` | Does not apply FLE annotations to subdoc payloads | Dedicated crypto-aware path |
| SQL++ `UPDATE SET ...` | Query Service lacks client-side keyring | Never run raw plaintext DML on protected fields |
| SDK `cluster.query(...).rowsAsObject()` | Returns raw JSON query results, no entity decryption | Projections / raw ciphertext |

### 7.3. Avoiding Config Conflicts with the Spring Boot Starter

A project might combine:

- Boot `spring.couchbase.*` and `spring.data.couchbase.*` properties.
- A developer-authored `AbstractCouchbaseConfiguration`.
- A custom `Cluster` bean or `ClusterEnvironment` singleton.
- Integration tests using `@ServiceConnection`/Testcontainers connection overrides.

Never mix multiple mechanisms without checking **bean precedence**. If FLE is wired onto cluster A while repositories use cluster B, typed saves can write plaintext even though a `CryptoManager` bean exists. Use **startup checks**, bean-wiring tests, and raw-data tests. Never turn on debug logging containing keys/plaintext just to check wiring.

### 7.4. Custom Jackson `ObjectMapper` Directly on the SDK

Java SDK docs show registering modules when an app provides its own `ObjectMapper`:

```java
// In a self-configured Java SDK program, not mandatory
// for every Spring Data Couchbase repository.
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JsonValueModule());
mapper.registerModule(new EncryptionModule(cryptoManager));

ClusterEnvironment environment = ClusterEnvironment.builder()
    .cryptoManager(cryptoManager)
    .jsonSerializer(JacksonJsonSerializer.create(mapper))
    .build();
```

`JsonValueModule` handles SDK JSON types; `EncryptionModule` handles annotations in Jackson data binding. If you override the serializer and **omit `EncryptionModule`**, `@Encrypted` POJOs will not encrypt/decrypt as expected. Also never confuse Spring MVC's HTTP JSON `ObjectMapper` with the SDK serializer or Spring Data's `MappingCouchbaseConverter`.

### 7.5. Building `Cluster` with `CryptoManager` Outside Spring Data

```java
// Pure SDK program, never share alongside a Spring-managed Cluster.
Cluster cluster = Cluster.connect(
    System.getenv("CB_CONNECTION_STRING"),
    ClusterOptions.clusterOptions(
        System.getenv("CB_APP_USERNAME"),
        System.getenv("CB_APP_PASSWORD")
    ).environment(env -> env.cryptoManager(cryptoManager))
);
try {
    // Access collections via the long-lived cluster.
    var orders = cluster.bucket("training")
        .scope("commerce").collection("orders");
    // ... typed POJO / JsonObjectCrypto ops ...
} finally {
    cluster.disconnect();
}
```

Never call `cluster.disconnect()` inside HTTP requests when the cluster belongs to a shared Spring container. If managing a standalone `ClusterEnvironment` instead of environment customization, manage its shutdown lifecycle per your pinned SDK API. FLE **never requires** creating a new `Cluster` each time you select a key ID.

Source: [Spring Data — FLE Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html), [Java SDK — FLE Usage](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html).

## 8. Complete Key Lifecycle: From Provisioning to Retirement

For encrypted fields, **changing config affects only future writes**; existing ciphertext never switches keys by itself. Rotation strategies must cover **all writers, readers, backups, batch jobs, exports, and long-TTL records**.

### 8.1. Four Assets That Must Be Managed Independently

| Asset | Example | Owner | Impact When Changed |
| --- | --- | --- | --- |
| **Key material** | 64 bytes of `order-pii-v1` | Security/KMS team | Losing or overwriting bytes under the same ID breaks decryption |
| **Key ID** | `order-pii-v1`, `order-pii-v2` | Key registry | Stored in ciphertext; serves as lookup ID on read |
| **Encrypter alias** | `orders-pii` | App/security config | Picks key for new writes |
| **`CryptoManager` deployment config** | Default encrypter=`v2`; decrypter supports `v1+v2` | App/platform deployment | Skewed pod rollouts can fail reads |

**Never overwrite `v1`'s key bytes while keeping the name `order-pii-v1`** to rotate. That redefines an ID referenced by old ciphertext and breaks decryption. Proper rotation issues a **new key ID**.

### 8.2. `v1 → v2` Rotation Timeline

```mermaid
flowchart LR
    INV["0. Inventory documents & consumers"]
    ISSUE["1. Provision v2, keep v1"]
    DUAL["2. Roll out readers: read v1+v2"]
    CANARY["3. Canary writes with v2"]
    WRITERS["4. Roll out all writers -> v2"]
    REKEY["5. Re-encrypt old documents"]
    SCAN["6. Verify: no live kid=v1"]
    RETIRE["7. Retire v1 when DR/retention allows"]
    INV --> ISSUE --> DUAL --> CANARY --> WRITERS --> REKEY --> SCAN --> RETIRE
```

| Milestone | Writer Key | Reader Keys | Evidence to Proceed |
| --- | --- | --- | --- |
| T0 | `v1` | `v1` | Know every writer and reader of `v1` data |
| T1 | `v1` | `v1 + v2` | New keyring loaded on all nodes; typed tests still read `v1` |
| T2 | `v2` (canary) and `v1` (rest) | `v1 + v2` | Canary writes `v2` and all replicas read it |
| T3 | `v2` (all writers) | `v1 + v2` | Zero `v1` writers left across services/batches/jobs |
| T4 | `v2` | `v1 + v2` | Re-encryption completes with CAS, preserving TTL/tenant |
| T5 | `v2` | `v1 + v2` | Zero `v1` ciphertext in **live scope** and DR plan verified |
| T6 | `v2` | `v2` | Security approves retiring `v1`; rollback/backup policy permits |

**Why deploy readers before writers?** During rolling deployments, older pods may not yet know `v2`. If a new writer emits `v2` ciphertext before every reader can decrypt `v2`, old pods fail reads. Once T1 is reached, upgrading partial writers to `v2` will not break readers. You may need staged flags and pinned keyring versions rather than relying solely on Kubernetes `RollingUpdate` order.

### 8.3. What Must Canary Verify?

In staging and an authorized production canary:

1. Read a `v1` document from a new pod holding the `v1+v2` keyring.
2. Write a **new** document using `@Encrypted` via a `v2` writer.
3. Inspect raw JSON, verifying `kid=order-pii-v2` and absence of plaintext `paymentReference`.
4. Read the typed Java object using a **`v1+v2` reader on another replica**, verifying business fields and tenant.
5. Verify binary/config rollback while readers still support `v2`. Never roll back to a **`v1`-only binary** once `v2` ciphertext exists unless compatibility is handled.
6. Verify `CouchbaseTemplate`, `JsonObjectCrypto`, reactive/batch writers, and long-lived jobs.
7. Measure encryption/decryption latency, KMS errors, `unknown kid`, RBAC, and memory/connection pools.

A test run only on the same pod that wrote `v2` **does not prove** the whole fleet can read `v2`. Test across replicas, batch workers, and infrequent cronjobs.

### 8.4. When Can `kid=v1` Be Destroyed?

Only after proving:

- Zero **live documents** rely on `v1`.
- Zero valid backups, snapshots, or archived exports are expected to need `v1` decryption; otherwise key escrow must match retention.
- Zero offline devices, consumers, or jobs still write `v1` data.
- Deployment rollback does not require `v1`-only readers, or a tested reverse migration exists.
- No legal holds, audits, or compliance policies mandate retaining historical decryptability.
- Key deletion is formally approved with recorded evidence.

**Crypto-shredding** (destroying keys to make data unreadable) is **hard or impossible to reverse**. Never treat it as routine cleanup if data may still be needed for legal retention or disaster recovery.

### 8.5. If `v1` Is Suspected Compromised

Normal rotation keeps dual-key decryption across an overlap window. During a **key compromise**, keeping `v1` decrypt capability means keeping exposed key material live; follow **incident response**: isolate identities/keys, audit access history, issue new keys, prioritize re-encryption by risk, govern backups/restores, and notify per policy. Never follow T0–T6 rigidly when urgent revocation is required.

## 9. Migrating Unencrypted Data and Legacy SDKs

### 9.1. From Plaintext to Ciphertext with `FROM_UNENCRYPTED`

In a legacy system, documents may contain:

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "paymentReference": "LAB-OLD-PLAINTEXT-01"
}
```

When you first add `@Encrypted` and `CryptoManager`, existing data **is not automatically encrypted**. Spring Data and Java SDK provide the migration annotation:

```java
import com.couchbase.client.java.encryption.annotation.Encrypted;

// Only during a bounded migration phase with an end date.
@Encrypted(migration = Encrypted.Migration.FROM_UNENCRYPTED)
private String paymentReference;
```

This allows **reading both legacy plaintext and valid ciphertext**, while **writes via an FLE-enabled mapper** produce ciphertext. It is a transitional tool, **not** a permanent default. Accepting plaintext instead of an integrity-protected envelope opens downgrade/tampering risks if left on indefinitely.

### 9.2. Evidence-Driven Conversion Workflow

| Step | Goal | Acceptance Gate |
| --- | --- | --- |
| M0 — Inventory | Identify fields, namespaces, and plaintext doc counts | Baseline, owner, and backup/restore policy exist |
| M1 — Prepare | Provision `CryptoManager`, keyrings, readers/writers | Staging plaintext/ciphertext tests PASS |
| M2 — Temporary dual-read | Allow apps to read legacy data | `FROM_UNENCRYPTED` enabled only for approved phase |
| M3 — Backfill | Read → verify → write via FLE-aware path | CAS/TTL/tenant preserved; zero new plaintext written |
| M4 — Audit | Count ciphertext, plaintext, unknown `kid`, errors | Zero plaintext left in mandatory scope |
| M5 — Strict mode | Remove migration flag; accept encrypted fields only | Negative plaintext tests FAIL as expected |
| M6 — Cleanup/DR | Address old backups, caches, and raw exports | Valid retention and recovery plan exists |

**Never backfill with SQL++ `UPDATE SET o.paymentReference = ...`:** Server has no client-side `CryptoManager`/keyring. It merely copies or stores plaintext. A valid backfill job **must use FLE-aware serialization** or a separately audited encryption pipeline.

### 9.3. Distinguishing Plaintext Migration from Key Rotation

- **Plaintext migration:** no prior encryption envelope; needs temporary `FROM_UNENCRYPTED`.
- **Key rotation `v1 → v2`:** every document already has a `kid=v1`/`kid=v2` envelope; needs a keyring knowing both, never plaintext acceptance.
- **Legacy SDK 2 migration:** SDK 2 used prefix `__crypt_` and legacy algorithms; SDK 3 uses `encrypted$`. SDK 3 must configure legacy decrypters to read old fields; SDK 2 cannot read SDK 3 ciphertext.
- **Schema alias migration:** renaming fields/key mappings differs from rotating keys; verify nested fields and compatible indexes/queries/projections.

If SDK 2 and SDK 3 writers still overlap, plan staged upgrades or maintenance/blue-green windows rather than manually renaming field prefixes and hoping ciphertext stays compatible.

### 9.4. Scoped Legacy Data Support in `CryptoManager`

SDK 3 docs illustrate configuring legacy decrypters via `legacyAesDecrypters(...)` and `legacyRsaDecrypter(...)` to read SDK 2 records; legacy algorithms **must not be used for new encryption**. Define legacy signing/private keys and prefix mappings explicitly. Never enable legacy decrypters system-wide if only a small dataset needs conversion, and schedule removal once complete.

Source: [Java SDK — SDK 2 Migration](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html), [Spring Data — Migration Flag](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html).

## 10. Backfill / Re-Encryption with CAS and Retention-Safe Writes

### 10.1. Risk of Overwriting Concurrent Updates

A re-encryption job reads `order::123` at CAS `c1`, decrypts with `v1`, re-encrypts with `v2`, and replaces it. Meanwhile, another request updates `status`/`paymentReference`, advancing CAS to `c2`. If the backfill runs an unchecked `upsert(id, staleBody)`, it **clobbers the latest update**.

**Minimum safeguard:** fetch CAS via KV `get`, verify tenant/resource/retention, build the FLE payload, and call `replace` with the old CAS. On `CasMismatchException`, **re-read and recompute**, never blindly retrying the stale replace with the new CAS.

### 10.2. Business-Level Backfill Algorithm

```text
for each document key in APPROVED_SCOPE:
    if key already processed in current migration epoch:
        continue

    read current document (including CAS and expiry metadata)
    authorize resource/tenant for this migration job
    decrypt protected field with v1+v2 keyring
    verify schema and expected plaintext field semantics
    write through encryption-aware mapper using active v2 encrypter
    use original CAS and preserve expiry per SDK/version contract
    on CAS mismatch:
        re-read, re-check owner and key ID, retry boundedly
    on unknown key / corrupt ciphertext:
        quarantine + alert; NEVER write null or plaintext fallback
    record doc reference + oldKid + newKid, NOT sensitive values
```

This is **intentional pseudocode**, not a SQL++ command run on the Server. In practice you can use a Spring Data entity with `@Version` or SDK `ReplaceOptions.cas(...)`, provided **an FLE-aware writer and CAS** both apply to the actual write. If code drops down to raw `JsonObject` for `replace`, Java entity annotations will **not apply automatically**.

### 10.3. Preserving TTL and `@Version`

Expiry/TTL is **document-level** metadata, not an `@Encrypted` field. Re-saving/replacing can alter TTL depending on APIs and options. Test upfront:

- Does `replace` preserve original expiry? Is `preserveExpiry` required for your SDK version?
- Is there any risk of resetting TTL to infinite, retaining sensitive data too long?
- If a document expires mid-run, are `DocumentNotFound`/`CasMismatch` handled cleanly?
- Does Spring Data `@Version` map CAS as expected when the FLE converter serializes the entity?

SDK example **when the payload was encrypted via a verified path**:

```java
var current = collection.get(id);
long originalCas = current.cas();
// preparedEncryptedValue: object produced through an approved FLE serializer.
collection.replace(
    id,
    preparedEncryptedValue,
    com.couchbase.client.java.kv.ReplaceOptions.replaceOptions()
        .cas(originalCas)
        .preserveExpiry(true)
);
```

**Do not copy verbatim as a complete program:** `preparedEncryptedValue` must come from an FLE-aware writer; verify `preserveExpiry` support for your Server/SDK versions in live tests. CAS does not guarantee **tenant ownership**; verify tenant before mutating and on every retry.

### 10.4. Auditing Without Plaintext Leaks

A post-migration audit entry should log:

```text
event=fle_reencrypt
collection_ref=orders
document_ref=<approved-pseudonymous-id>
old_kid=order-pii-v1
new_kid=order-pii-v2
result=SUCCESS
request_id=<correlation-id>
```

Never log `Order.toString()`, raw `paymentReference`, raw/Base64 key bytes, passwords, or raw ciphertext in broadly accessible logs. While `kid` is not secret, it reveals architecture metadata; align with your logging policy.

## 11. Access Paths That Can Accidentally Bypass FLE

### 11.1. POJO Binding vs. `JsonObject`

With a Java SDK `Cluster` configured with `CryptoManager` and an integrated Jackson serializer:

```java
var orders = cluster.bucket("training")
    .scope("commerce").collection("orders");

Order typedOrder = new Order(
    "order::demo-fle-001",
    "tenant-a",
    "PAID",
    "2026-11-01T10:00:00Z",
    "LAB-FLE-REF-001"
);

// @Encrypted POJO must be processed by a crypto-aware serializer.
orders.insert("order::demo-fle-001", typedOrder);

// Raw JSON: inspect envelope; does not auto-decrypt.
var raw = orders.get("order::demo-fle-001").contentAsObject();

// Typed data binding: decrypts when CryptoManager/mapping are wired cleanly.
Order restored = orders.get("order::demo-fle-001")
    .contentAs(Order.class);
```

`contentAsObject()` returns stored raw JSON **without decrypting fields**. `contentAs(Order.class)` invokes POJO binding and `@Encrypted` when configured properly. These two read behaviors are intentional, not a Couchbase bug.

**Do not do this:**

```java
// This raw JSON writer does NOT read @Encrypted from Order.class.
var rawPayload = com.couchbase.client.java.json.JsonObject.create()
    .put("tenantId", "tenant-a")
    .put("paymentReference", "LAB-PLAINTEXT");
orders.upsert("order::unsafe-001", rawPayload);
```

That writes plaintext `paymentReference` into the DB. If an app has multiple writers, audit raw `JsonObject` paths, bulk loaders, migrations, custom template converters, subdoc calls, and query DML.

### 11.2. `JsonObjectCrypto` for JSON Trees

When intentionally working with `JsonObject`, use the official crypto view:

```java
var orders = cluster.bucket("training")
    .scope("commerce").collection("orders");

var doc = com.couchbase.client.java.json.JsonObject.create()
    .put("tenantId", "tenant-a")
    .put("status", "NEW");

var crypto = doc.crypto(orders);
crypto.put("paymentReference", "LAB-SECRET-001");
orders.insert("order::demo-json-001", doc);

var raw = orders.get("order::demo-json-001").contentAsObject();
String decrypted = crypto.withObject(raw)
    .getString("paymentReference");
```

`JsonObjectCrypto` handles fields accessed via `crypto.put`/`crypto.getString`; it **does not** automatically encrypt other fields in the object. If a named alias is needed, `withEncrypter("orders-pii")` must match an alias registered in `CryptoManager`. Never accept aliases from HTTP requests or use aliases inconsistently.

### 11.3. `CouchbaseTemplate` and `ReactiveCouchbaseRepository`

Spring Data `CouchbaseTemplate` and reactive repositories apply entity mapping on typed operations, yet **never assume** every raw operation goes through the same converter. A custom `@Query` returning raw `JsonObject` or projections containing only `encrypted$...` will not necessarily produce decrypted entities. Explicitly **type and sensitivity-tag every API** and test raw storage.

In reactive pipelines:

- Never build a new `CryptoManager`/keyring inside every `Mono`/`Flux` subscription.
- If a KMS connector uses blocking I/O, never run synchronous I/O on the event loop; isolate properly and test backpressure/timeouts.
- Never rely on `ThreadLocal` to carry tenant/key aliases across Reactor thread switches; pass context explicitly or use `Reactor Context`.
- Never use `doOnNext` to log entire entities after decryption.
- On retries, ensure writers never switch keys or tenant context mid-retry.

### 11.4. Sub-Document and SQL++ DML

Two anti-patterns:

```java
// DO NOT DO THIS on FLE-protected fields: bypasses POJO encryption.
orders.mutateIn("order::demo-fle-001", java.util.List.of(
    com.couchbase.client.java.kv.MutateInSpec.upsert(
        "paymentReference", "SENSITIVE-PLAINTEXT")));
```

```sql
-- DO NOT DO THIS: Query Service lacks the Java FLE keyring.
UPDATE `training`.`commerce`.`orders` AS o
USE KEYS "order::demo-fle-001"
SET o.paymentReference = "SENSITIVE-PLAINTEXT";
```

Both can write a **plaintext field alongside `encrypted$paymentReference`**. Never assume `@Encrypted` on an entity polices every SDK/API command. Use a tested FLE-aware writer or encrypt fields via the SDK encryption API prior to subdoc mutations under an approved design.

### 11.5. Transactions, CAS, and Access Control

A Couchbase transaction executes multiple writes atomically, yet **never injects encryption** into SQL++ `UPDATE`/`DELETE` or raw JSON mutations. If a workflow runs a transaction across `orders + payments`:

1. Verify principal/tenant and ownership before reading or writing.
2. Every protected field in every collection must use an FLE-aware write path.
3. Crypto failures must abort the transaction—never fall back to plaintext or null.
4. Transaction retries must be idempotent; never execute non-idempotent external side effects inside callbacks.
5. Verify Query roles when transactions enter query mode, plus permissions on the transaction metadata/ATR collection.
6. When re-encrypting with CAS outside transactions, preserve TTL as shown in Section 10.

**CAS protects optimistic concurrency, not keyrings or tenant permissions.** TLS protects transport, RBAC protects resources, and `@Encrypted` protects fields. None substitutes for another.

## 12. SQL++, Indexes, and Schemas After Encrypting Fields

### 12.1. SQL++ Has No Plaintext to Compare

Once encrypted, documents store only `encrypted$paymentReference`. Hence:

```sql
SELECT META(o).id AS id, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.paymentReference = $reference;
```

**does not** auto-decrypt envelopes. Binding `$reference` protects against SQL++ injection, yet gives the Query Service neither keys nor authority for FLE. Running `SELECT o.\`encrypted$paymentReference\`` returns the encrypted node, not plaintext; apps decrypt only through integrated mappers/APIs.

### 12.2. Query Decisions by Field Sensitivity

| Need | Does FLE Support Plaintext Querying in Query Service? | Guidance |
| --- | --- | --- |
| KV GET by ID | Look up by ID, then client decrypts | Verify ownership before returning field |
| `WHERE tenantId = ...` | Yes, if `tenantId` stays unencrypted by design | Bind verified tenant and enforce RBAC |
| `ORDER BY createdAt` | Yes, if `createdAt` stays plaintext | Matching index and deterministic tie-breaker |
| `WHERE paymentReference = ...` | **Not natively** | Use ID lookup or security-reviewed blind index |
| `LIKE`/full-text search on `paymentReference` | **No** on plaintext | Change search contract or use dedicated architecture |
| `SUM(total)` if `total` is FLE-encrypted | **No** plaintext arithmetic | Approved materialized aggregates or bounded client aggregation |
| `ORDER BY paymentReference` | **No** on plaintext | Pick another allowlisted sort field |

Never adopt **deterministic encryption** and claim it is "safely indexable". A **blind index/token** for equality lookups needs separate HMAC keys, canonicalization, domain separation, rotation, and frequency/correlation leakage analysis. It is **not an automatic feature** of `@Encrypted`.

### 12.3. Indexes Supporting Unencrypted Fields

Example index for listing orders:

```sql
-- Only the provisioning identity holds CREATE INDEX privileges.
CREATE INDEX idx_orders_tenant_status_created_desc
ON `training`.`commerce`.`orders`
    (tenantId, status, createdAt DESC);
```

Query:

```sql
SELECT META(o).id AS id, o.status, o.createdAt
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT $limit;
```

`$tenantId` must come from **verified tenant context**, never raw headers or HTTP query params. `$status` and `$limit` are parameter values bounded by business rules and cost caps. Never grant Query Manage Index to runtime just for FLE. Check `EXPLAIN`, scan consistency, index visibility, and performance: adding `META(o).id` as tie-breaker can affect plans; never promise an index on `createdAt` eliminates every sort.

### 12.4. Sensitive Data Outside the Primary Field

FLE does not hide:

- Document IDs containing emails/PII, scope/collection names, or `_class`/type metadata.
- Unencrypted fields like `tenantId`, timestamps, status, and counts; classify those too.
- Raw ciphertext/`kid`/`alg` exported via `SELECT o.*`, CSVs, backups, or HTTP debug views.
- Plaintext lingering in caches, old search indexes, audit/event/outbox streams, app heaps, or post-decrypt logs.

When moving a field to FLE, **inventory secondary stores, exports, and old indexes** and clean them up per retention policy. Changing an entity annotation while leaving plaintext copies in another collection leaves the threat model exposed.

## 13. Tenant Isolation and Decryption Authority

**FLE is not row-level ACL.** A backend holding a `CryptoManager` with many tenants' keys can decrypt any ciphertext its DB credential reads. If an API `findById(id)` skips tenant verification, **plaintext leaks straight into the API response** even though Couchbase stored valid ciphertext.

### 13.1. Scoping Keys to Security Boundaries

| Key Model | Pros | Risks / Costs |
| --- | --- | --- |
| Single shared key per service | Few keys, simple ops | Wide blast radius; one leaked key hits all tenants |
| Separate keys per field type | Isolates `paymentReference` vs. notes | More aliases, registry entries, and rotations |
| Key per tenant | Shrinks exposure if KMS policies isolate cleanly | Many keys, KMS throughput/cost, complex selection and migrations |
| Key per environment + field | Never shared across prod/staging; cuts cross-env risk | Still requires tenant ownership checks |

Never assume "per-tenant keys" make a system automatically secure. If one process holds KMS decrypt rights across all keys and lets requests choose tenant/key aliases, boundaries still break. Drive key selection from an **authorized tenant/resource registry**, never trusting client `kid` or raw `X-Tenant-Id`.

### 13.2. Never Let API Requests Swap Aliases or Keys

**Anti-pattern:**

```text
POST /decrypt?tenant=tenant-b&keyId=order-pii-tenant-b
```

Knowing a key ID is not authorization. If an API exposes decryption capabilities, the server must enforce user/tenant/object-level policies, field-level permissions, and resource mappings; never expose an arbitrary ciphertext decryption oracle backed by a shared `CryptoManager`.

### 13.3. Read Paths Must Restrict DTOs

```java
public record OrderListItem(
    String id, String status, String createdAt) {}

public static OrderListItem toListItem(Order order) {
    return new OrderListItem(
        order.getId(), order.getStatus(), order.getCreatedAt());
}
```

A decrypted `Order` holds `paymentReference` in memory, so never serialize `Order` directly into responses for callers lacking permission to view that field. Combine DTOs/authorization, rate limits, and controlled auditing. Never log full entities in `toString()`, exceptions, or traces.

## 14. Test Contract: Proving Encryption, Decryption, and Fail-Closed Behavior

### 14.1. Choosing an Isolated Test Environment

Create test bucket `it_fle_keys`, scope `commerce`, collection `orders`. Give the test runtime account only KV Reader/Writer on the test collection; **never** use production credentials or keystores. Load the test keyring with `order-pii-it-v1` and wire the matching default encrypter. Test profiles and network policies must be **incapable of writing to production**.

Illustrative environment variables:

```text
CB_CONNECTION_STRING=<test cluster endpoint>
CB_APP_USERNAME=<dedicated test user>
CB_APP_PASSWORD=<test secret from CI vault>
CB_BUCKET_NAME=it_fle_keys
FLE_KEYSTORE_PATH=<read-only test keystore>
FLE_KEYSTORE_PASSWORD=<test-only password>
FLE_KEY_ENTRY_PASSWORD=<test-only entry password>
FLE_ACTIVE_KEY_ID=order-pii-it-v1
```

**Never** commit real values in `.env` files, Gradle flags, GitHub Actions logs, or test reports. In `application-fle-it.yml`, keep placeholders only:

```yaml
spring:
  config:
    activate:
      on-profile: fle-it
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_APP_USERNAME}
    password: ${CB_APP_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

If tests use `AbstractCouchbaseConfiguration` reading env vars directly as in Section 7, it may ignore those properties; use **one consistent configuration path**, then verify bean wiring and target resources before mutating.

### 14.2. Repository Using the Annotated Entity

```java
package example.orders;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {
}
```

The `Order` entity from Section 2 carries `@Encrypted paymentReference`. Tests must exercise the **exact same Spring Data converter** used in production—never swap in a test-only serializer that masks production wiring bugs.

### 14.3. JUnit Verifying Raw JSON, `kid`, and Typed Reads

```java
package example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@ActiveProfiles("fle-it")
class EncryptedKeyLifecycleIT {

    @Autowired OrderRepository repository;
    @Autowired Cluster cluster;

    @Test
    void encryptedFieldHasEnvelopeAndRestoresOnlyViaTypedMapper() {
        String bucket = System.getenv("CB_BUCKET_NAME");
        assertEquals("it_fle_keys", bucket,
            "Refuse destructive test outside isolated FLE bucket");

        String id = "order::fle-it-" + UUID.randomUUID();
        String sensitive = "LAB-PAY-REF-1001";
        var collection = cluster.bucket(bucket)
            .scope("commerce").collection("orders");
        boolean inserted = false;

        try {
            repository.save(new Order(id, "tenant-a", "PAID",
                "2026-11-01T10:00:00Z", sensitive));
            inserted = true;

            JsonObject raw = collection.get(id).contentAsObject();
            assertFalse(raw.containsKey("paymentReference"),
                "Plaintext field must NOT exist in raw document");

            JsonObject envelope =
                raw.getObject("encrypted$paymentReference");
            assertNotNull(envelope, "FLE envelope missing");
            assertNotNull(envelope.getString("ciphertext"));
            assertEquals("order-pii-it-v1",
                envelope.getString("kid"));
            assertEquals("AEAD_AES_256_CBC_HMAC_SHA512",
                envelope.getString("alg"));

            Order restored = repository.findById(id).orElseThrow();
            assertEquals(sensitive, restored.getPaymentReference());
            assertEquals("tenant-a", restored.getTenantId());
        } finally {
            if (inserted) {
                repository.deleteById(id);
            }
        }
    }
}
```

**Why is this test mandatory?** A `save` → `findById` round-trip returning the matching Java string still passes if the writer encrypted nothing. Checking raw JSON proves the plaintext field is absent and the ciphertext envelope exists; typed reads prove the decrypter/keyring actually work.

**Snippet scope:** It assumes `CB_BUCKET_NAME` is configured consistently and `Cluster`/`OrderRepository` target the same bucket; the test guards bucket name, yet production safety still requires **network/credential isolation**. Cleanup in `finally` can mask original exceptions if `deleteById` also fails; production harnesses should preserve original failures/suppressed cleanup errors. This illustrative code has **not been executed against Gradle or a live cluster** here.

### 14.4. Required Negative Tests

| ID | Operation on Test Cluster | Expected |
| --- | --- | --- |
| K1 | Read `v1` ciphertext with **`v1`** keyring | Exact plaintext |
| K2 | Read `v1` ciphertext with keyring **missing `v1`** | **Decrypt failure**; never returns null/plaintext |
| K3 | Reader holds `v1+v2`, writer uses `v2` | Raw `kid=v2`; reads both `v1` and `v2` |
| K4 | Reader holding only `v1` reads `v2` doc | **Fail**; proves reader-first rollout is required |
| K5 | Tamper ciphertext/envelope in **test fixture** | Verify/decrypt failure; never silently accepted |
| W1 | `repository.save(Order)` | Zero raw plaintext `paymentReference` |
| W2 | `collection.upsert(JsonObject)` bypassing crypto | **Security test FAIL** if plaintext appears |
| W3 | `JsonObjectCrypto.put` | Valid raw envelope; typed/crypto view decrypts |
| W4 | Subdoc/SQL++ `UPDATE` raw protected field | Test catches bypass and blocks deploy |
| M1 | Legacy plaintext under approved migration mode | Reads legacy, rewrites as ciphertext |
| M2 | After removing migration flag, legacy plaintext | Rejected as encrypted |
| R1 | Both `v1+v2` keys coexist in keyring | Writes under `v2`, reads by exact `kid` |
| R2 | Backfill hits CAS mismatch | Bounded re-read/retry, never clobbers |
| R3 | Backfill document with TTL | TTL not extended beyond policy |
| T1 | Alice (tenant A) requests tenant B's field | API denies even though `CryptoManager` holds key |
| Q1 | `WHERE status` on plaintext field | Query uses index/filter cleanly |
| Q2 | Direct `WHERE paymentReference` | Not treated as searchable plaintext |

Negative tests tampering with ciphertext or simulating missing keys must use **isolated synthetic keyrings and collections**. Never destroy real production keys or corrupt live ciphertext to test. Distinguish missing-key failures from DB `DocumentNotFound`, RBAC denials, TLS failures, and Query Service indexing errors.

### 14.5. Testing `v1 → v2` Rotation

Design a 3-document fixture:

| ID | Initial State |
| --- | --- |
| `order::old-1` | `kid=order-pii-it-v1` |
| `order::old-2` | `kid=order-pii-it-v1` |
| `order::new-1` | Newly written under `v2` |

Test sequentially:

1. `v1`-only reader reads `old-1`/`old-2`; fails on `new-1`.
2. Dual-key reader reads all three.
3. Backfill each `old-*` via FLE `v2` and CAS; raw JSON shows `kid=v2`, typed value unchanged.
4. Once all records use `v2` and backup/restore policies allow, `v2`-only reader reads the whole set.
5. A negative check confirms **zero `v1` writers** remain anywhere in the app; deployments carry key-version evidence.

**Never write tests asserting two encryptions yield identical ciphertext bytes.** Authenticated encryption providers use random IVs/nonces; assert **decrypted values, key IDs, schemas, roles, and data integrity** instead of hardcoded ciphertext strings.

## 15. Observability, Error Handling, and Runbooks

### 15.1. Recommended Metrics and Audits

| Metric/Event | Purpose |
| --- | --- |
| `fle_encrypt_success/failure` by service/field class | Detect failing writers |
| `fle_decrypt_failure`, `unknown_kid` | Detect missing keys, tampering, or skewed rollouts |
| `fle_active_key_id` by deployment version | Track whether writers use `v1` or `v2` |
| `fle_keyring_version` per pod/worker | Catch replicas missing `v2` |
| `fle_backfill_progress` by collection and key version | Track migration without logging PII |
| `kms_latency_ms`, throttling/unavailable | Measure KMS impact on latency |
| `plaintext_field_detected` | Catch regressions when writers bypass encryption |
| `fle_retire_approval` and restore test result | Evidence prior to revoking keys |

Never expose key contents, passwords, KMS tokens, raw plaintext, full entities, or document bodies in metric labels or logs. Log `kid` only in audit channels permitted by security policy; key names are not secrets yet still reveal architecture/rotation state.

### 15.2. Quick Diagnostic Table

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `@Encrypted` present yet raw field is plaintext | Runtime lacks FLE dependency/manager or writer uses raw `JsonObject` | Inspect classpath, mapping, and raw tests; never drop annotation |
| Crypto `NoClassDefFoundError` | Missing `couchbase-encryption` artifact or version conflict | Inspect dependency tree/BOM/packaging; pin version |
| `CryptoManager` bean exists yet repository writes plaintext | Repository uses a different converter/client factory | Fix bean wiring, eliminate duplicate clusters, test real repository |
| Encrypt fails `unknown key` | Active key ID unprovisioned | Fail startup/writer; fix registry/secret mount |
| Decrypt `unknown kid=v1` after `v2` rollout | `v1` dropped from keyring too early | Restore `v1` read access per incident/policy; run dual-key |
| Tampered ciphertext / MAC validation error | Raw payload modified, wrong key, or corrupt data | Quarantine and audit; never return plaintext or null |
| Java typed read succeeds; SQL++ projection lacks plaintext | Query Service has no FLE key | Expected behavior; update data-access contract |
| `@Encrypted(encrypter="orders-pii")` errors | Alias not registered in `CryptoManager` | Check named-encrypter mapping for your exact version |
| `FROM_UNENCRYPTED` reads unexpected plaintext | Migration mode left on too long or legacy writer active | Check inventory/rollout and disable migration mode |
| `mutateIn`/SQL++ `UPDATE` creates extra raw plaintext | Writer bypasses FLE serialization | Fix writer, remediate leaked docs, add regression test |
| Backfill extends TTL and loses expiry | Replace/upsert missed `preserveExpiry` or CAS | Fix write options, CAS retries, and TTL tests |
| FLE works yet API leaks `paymentReference` | Service deserializes and returns/logs full entity | Fix authorization, DTOs, and log redaction; run incident response |
| KMS temporarily down; app tries writing plaintext | Unsafe fallback design | Fail closed; allow only degraded paths avoiding protected fields |
| Staging decrypts production ciphertext | Keys/secrets shared across environments | Isolate keyrings and identities per env; assess exposure |
| Status index query returns empty after save | Index lag or Spring Data `_class` metadata | Check scan consistency/mapping; never disable FLE |
| Rotated to `v2` yet 1 pod fails reads | Pod retains stale keyring version | Reader-first rollout, multi-replica canary |
| Restored backup data fails decryption | `v1` key destroyed before backup retention ended | DR incident; review key escrow/backup policy |

### 15.3. Ordered Troubleshooting Flow

```mermaid
flowchart TD
    A["FLE read/write error"]
    B{"Dependencies + manager wiring valid?"}
    C["Fix classpath/beans/serializer"]
    D{"Key ID / Keyring has v1/v2?"}
    E["Restore KMS/key access per policy"]
    F{"Raw field envelope valid?"}
    G["Quarantine corrupt/plaintext document"]
    H{"RBAC, tenant, index, query valid?"}
    I["Fix permissions/query structure and test"]
    OK["Read/write verified + audited"]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| OK
```

**Never "fix" crypto errors by** hardcoding keys, falling back to plaintext, granting Administrator to the app, disabling tenant authorization, dropping TLS, logging raw entities, or editing `kid` directly in the database. Those turn an availability issue into a data breach.

## 16. Exercises and Scenario Questions with Answers

### Exercise 1 — `@Encrypted` Alone

An entity places `@Encrypted` on `paymentReference`, while Gradle includes only `spring-boot-starter-data-couchbase`. A test calling `repository.save` then `findById` returns the expected string. Does this prove FLE works?

**Suggested answer:** No. You need explicit `couchbase-encryption`, a keyring, and `CryptoManager` wired into mapping; raw documents must hold the `encrypted$paymentReference` envelope and **no plaintext field**. A passing round-trip is necessary, not sufficient.

### Exercise 2 — Alias vs. `kid`

With `@Encrypted(encrypter = "orders-pii")`, `CryptoManager` maps the `orders-pii` alias to encrypt with key `order-pii-v2`. What `kid` will the raw envelope contain?

**Suggested answer:** The `kid` determined by the keyring/provider for the chosen **key ID**, here `order-pii-v2`, not by default the alias `orders-pii`. Aliases choose encrypters for new writes, while the decrypter uses `alg` and `kid` to look up keys.

### Exercise 3 — Same Key ID, Different Bytes

Pod A and Pod B both have `kid=order-pii-v1`, yet the secret manager accidentally gave them different `keyBytes`. A writes, and B fails decryption. Is disabling integrity checks a valid fix?

**Suggested answer:** No. Every `kid` must map to **identical key material** across all consumers. Fix the registry/secret version and handle mis-written data via incident/migration procedures; never disable authentication/integrity checks.

### Exercise 4 — Reader-First Rotation

A team enables `v2` writers on 10% of pods while 90% of readers still hold only `v1`. Why do users intermittently fail to read orders?

**Suggested answer:** Older readers lack `v2` and cannot decrypt `kid=v2` envelopes. Roll out **dual-key readers first**, verify across all replicas and batch jobs, and only then flip canary/full `v2` writers.

### Exercise 5 — Premature Key Retirement

After switching the default encrypter to `v2`, a DBA deletes `v1` to save KMS costs. Old raw documents still carry `kid=v1`. What happens?

**Suggested answer:** Those records become undecryptable. Keep `v1` in decrypt-only mode, backfill with CAS/TTL preservation, verify zero live or backup records still require `v1`, and obtain approval before retiring.

### Exercise 6 — Using the Migration Flag as Key Rotation

A team turns on `@Encrypted(migration = Encrypted.Migration.FROM_UNENCRYPTED)` to resolve missing `v1` keys after deploying `v2`. Is this valid?

**Suggested answer:** Wrong. That flag handles **legacy plaintext fields**; it cannot decrypt ciphertext whose key is missing from the keyring. Restore the `v1` key properly and roll out a `v1+v2` decrypter per policy.

### Exercise 7 — JCEKS vs. Encryption Key

A developer passes a 20-character keystore password as `keyBytes` to the standard FLE provider, thinking the password is strong enough. What is wrong?

**Suggested answer:** FLE requires **64 bytes of securely generated entropy/key material** for this provider. A keystore password protects the store/entry, not as a substitute for data keys. Never derive data keys by turning passwords straight into bytes.

### Exercise 8 — SQL++ Query on an Encrypted Field

After enabling FLE, `WHERE paymentReference = $value` returns zero rows while `repository.findById` decrypts cleanly. Is `CryptoManager` misconfigured?

**Suggested answer:** Not necessarily. SQL++ runs on the Server without FLE keys. The raw field is now `encrypted$paymentReference`; adjust the query contract rather than turning off FLE or inventing deterministic encryption.

### Exercise 9 — `JsonObject` vs. POJO

`collection.upsert(id, new Order(...))` creates a valid envelope, yet a batch job calling `collection.upsert(id, JsonObject.create().put("paymentReference", value))` writes plaintext. Why?

**Suggested answer:** The batch job bypassed POJO annotations and crypto-aware serialization. Route it through an FLE-aware write path like `JsonObjectCrypto` or tested typed mapping, and add raw-JSON regression tests for batch jobs.

### Exercise 10 — Backfill Without CAS

A job reads a `v1` `Order`, a user updates `status`, and the job calls `upsert` with its stale `v2`-encrypted body. Afterward, `status` reverts. How do you fix this?

**Suggested answer:** Capture CAS on read, call `replace` with CAS and `preserveExpiry` per API, and on mismatch re-read, re-verify, and retry boundedly. Never `upsert` stale objects, and never mistake encryption for optimistic concurrency control.

### Exercise 11 — Extended TTL

Documents had a one-day TTL, yet the re-encryption job made them live forever. Does FLE alter retention policies?

**Suggested answer:** FLE does not manage TTL itself; write APIs can reset expiry unless preservation is requested. Test `preserveExpiry`/retention semantics in your SDK so backfills never keep sensitive data past policy limits.

### Exercise 12 — Per-Tenant Keys and BOLA

A backend uses separate keys per tenant, yet mounts all KMS keys in one app and `findById` skips tenant checks. Alice supplies Bob's ID and receives decrypted `paymentReference`. Has FLE isolated tenants?

**Suggested answer:** Not yet. Per-tenant keys do not replace principal/membership/object-level authorization. Enforce ownership across every KV/SQL++/cache/export path before returning data, and restrict KMS/DB permissions if required by the threat model.

### Exercise 13 — KMS Outage

The keyring cannot fetch keys while writing an `Order`. Operations proposes temporarily storing `paymentReference` in plaintext and flagging it for overnight encryption. Should you do this?

**Suggested answer:** No for mandatory FLE-protected fields. Fail closed or use a security-reviewed degraded mode **that omits protected fields**. Any plaintext fallback creates leaked records and heavy cleanup/incident overhead.

### Exercise 14 — Exports and Logging

The DB holds only ciphertext, yet debug logging `Order.toString()` and CSV exports after `repository.findById` contain plaintext. Is FLE broken?

**Suggested answer:** FLE works at storage, yet post-decryption access control and logging are broken. Enforce field-scoped DTOs, audit access, redact logs, and govern exports/retention—never expose raw entities broadly.

### Exercise 15 — Editing `kid` via SQL++

An engineer proposes speeding up rotation by running SQL++ to rewrite `encrypted$paymentReference.kid` from `v1` to `v2` without re-encrypting. Is that valid?

**Suggested answer:** No. Key ID metadata must match the actual key that produced the ciphertext and MAC. Changing the string does not re-encrypt and breaks decryption. Decrypt with `v1`, re-encrypt with `v2` via an FLE-aware writer, and verify.

### Exercise 16 — Compliance

A team states that because `AEAD_AES_256_CBC_HMAC_SHA512` uses approved primitives, the whole system is FIPS certified. Is that accurate?

**Suggested answer:** No. Verify validated cryptographic providers/modules, FIPS mode configuration across the deployment, certification boundaries, and organizational policy; algorithm names alone do not confer compliance certification.

## 17. Acceptance and GO/NO-GO Checklist

### 17.1. Before First Deployment

- [ ] Verified compatible Java SDK, Spring Data Couchbase, and `couchbase-encryption` versions plus license/Enterprise subscription.
- [ ] `com.couchbase.client:couchbase-encryption` is present at **runtime**, not solely on the test classpath.
- [ ] Single clear Spring Data/SDK config path, with no duplicate `Cluster`/`CryptoManager` beans or mismatched serializers.
- [ ] `@Encrypted` uses the right package; default encrypter or named aliases are genuinely registered.
- [ ] Key IDs/material are provisioned via trusted CSPRNG/KMS with owners, secret ACLs, audits, and DR recovery.
- [ ] Zero data keys, KMS tokens, keystore passwords, or DB secrets in Git, Docker build layers, logs, Java constants, or public config.
- [ ] Separate keyrings for dev/test/staging/prod; startup fails on invalid key IDs.
- [ ] Threat model covers every protected field, especially SQL++ search/index/sort/aggregate constraints.

### 17.2. All Read/Write Paths

- [ ] `repository.save/findById` tested with both typed round-trips **and raw JSON**.
- [ ] Raw JSON omits plaintext `paymentReference` and contains `encrypted$paymentReference` envelope with expected `kid`.
- [ ] `CouchbaseTemplate`, custom Jackson serialization, reactive repositories, and direct Java SDK paths tested separately if used.
- [ ] `JsonObject` writers use `JsonObjectCrypto`/FLE-aware paths rather than relying on ignored entity annotations.
- [ ] Sub-document `mutateIn` and SQL++ `UPDATE` never write plaintext fields; negative regression tests exist.
- [ ] Projections/SQL++ `rowsAsObject` are not assumed to return decrypted entities automatically.
- [ ] API authorization verifies tenant/object/field permissions before returning plaintext; DTOs exclude unauthorized fields.
- [ ] TTL, CAS, `@Version`, transaction retries, and metadata permissions are verified separately.

### 17.3. Rotation and Migration

- [ ] Key inventory / `kid` registry tracks activation dates, owners, environments, and protected data scope.
- [ ] Dual-key readers roll out **before** `v2` writers; canary passes across multiple pods and batch jobs.
- [ ] Zero writers remain on `v1` after key switchover, or compatibility is governed across a bounded window.
- [ ] Backfills preserve CAS/expiry, bound retries, isolate unknown-key/corrupt data, and never fall back to plaintext.
- [ ] Raw scans/metrics confirm zero `v1` remains in live data, alongside backup and legal-hold plans.
- [ ] `FROM_UNENCRYPTED` is used solely for bounded plaintext conversion and turned off once complete.
- [ ] Any legacy SDK 2/`__crypt_` data is handled in a dedicated migration plan.
- [ ] Key retirement/revocation is approved by security, not triggered merely by editing an environment variable.
- [ ] Practiced backup restores and verified retention of keys needed to decrypt restored data.

### 17.4. Testing, Monitoring, and Incidents

- [ ] JUnit integration tests target an isolated bucket with bucket-name guards and network/credential isolation.
- [ ] Positive tests pass typed reads; negative tests catch missing keys, tampered payloads, and raw writer bypasses.
- [ ] Two-tenant security tests confirm FLE cannot bypass BOLA/IDOR.
- [ ] KMS outages fail closed without writing plaintext or returning raw secrets.
- [ ] Alerts fire on `unknown_kid`, encrypt/decrypt failures, KMS latency, and `plaintext_field_detected`.
- [ ] Zero plaintext in Actuator/logs, CSV exports, caches, traces, or uncontrolled search/analytics replicas.
- [ ] Runbooks for key compromise, rollback, backfill failures, KMS outages, and restores have clear owners.

**GO:** Mapping genuinely uses configured keys; raw fields store ciphertext; typed reads decrypt accurately; rotation/restore are verified; RBAC and tenant/field authorization remain intact. **NO-GO:** Annotation present without `CryptoManager`, raw writers still saving plaintext, `v1` key deleted while `v1` ciphertext remains, or services disabling integrity/authorization to operate.

## 18. Official Documentation and References

1. [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html) — `@Encrypted`, aliases/migration, `cryptoManager()`.
2. [Couchbase Java SDK — Encrypting Your Data](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html) — Java SDK, `CryptoManager`, keyrings, and migration from SDK 2.
3. [Couchbase Java SDK — Field Level Encryption Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/encryption.html) — algorithms, format, key IDs, and safeguards.
4. [Java Couchbase Encryption Library / README](https://github.com/couchbase/java-couchbase-encryption) — artifact, Enterprise Subscription License, and `KeyStoreKeyring`.
5. [Java SDK — `@Encrypted` Annotation API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/encryption/annotation/Encrypted.html) — default alias, migration behavior, and annotation targets.
6. [Java SDK — `JsonObjectCrypto` API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/json/JsonObjectCrypto.html) — JSON tree encryption/decryption.
7. [Java SDK — `CryptoManager` API](https://docs.couchbase.com/sdk-api/couchbase-core-io/com/couchbase/client/core/encryption/CryptoManager.html) — encrypt/decrypt, field mangling, default alias.
8. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html) — entity lifecycle and metadata.
9. [Spring Data Couchbase — Repository Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html) — repository entity reads/writes.
10. [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html) — typed/template operations.
11. [Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html) — `insert`, `replace`, and serialization.
12. [Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html) — raw field mutation caveats.
13. [Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html) — CAS and retries.
14. [Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html) — binding and Query Service limits.
15. [Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html) — transaction semantics/metadata.
16. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — secret mounts/profiles/overrides.
17. [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — key handling and storage.
18. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycle and rotation.

## Summary

**`@Encrypted` marks which fields need protection; `CryptoManager` supplies the encrypters/decrypters, and the Keyring/KMS governs ongoing readability by `kid`.** In Spring Data Couchbase, all three must connect into **the exact entity mapping path and active client**, verified via both raw-document and typed-read checks.

Key lifecycles must be designed **from key provisioning**, not when keys are about to expire: reader-first dual-key rollouts, `v2` encrypters, canaries, FLE-aware backfills preserving CAS/expiry, backup inventories, and evidence-backed `v1` retirement. `FROM_UNENCRYPTED` handles legacy plaintext migration, never missing `v1` decrypters.

Across Java SDK `JsonObject`, sub-document, SQL++ DML, reactive, and transaction paths, annotations offer zero protection if serialization is bypassed. Protecting sensitive data requires **FLE + TLS + RBAC + tenant/field authorization + key lifecycle and auditing** working together. Only once those conditions are proven can Spring Data Couchbase operate documents, repositories, and queries over sensitive fields while preserving operability and recoverability.
