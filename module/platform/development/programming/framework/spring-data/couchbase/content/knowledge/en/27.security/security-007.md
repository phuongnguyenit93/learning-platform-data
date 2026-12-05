# Field Level Encryption and Required Additional Dependencies

## Lesson Objectives

In a **Spring Data Couchbase** application, not every field in a JSON document has the same sensitivity. `status`, `createdAt`, and `total` often need filtering, sorting, or indexing; fields like `paymentReference`, personal identifiers, or private details may need to be **encrypted directly in the application before being stored in Couchbase**.

**Field Level Encryption (FLE)** is the capability to encrypt **selected JSON fields** on the application/SDK side. It **differs from TLS** (which protects transport) and **native encryption at rest** (which protects data stored on the Server). In Spring Data Couchbase, FLE requires the **separate `couchbase-encryption` dependency**, configuring a **`CryptoManager`**, a **keyring**, marking fields with `@Encrypted`, and key protection/rotation procedures. Merely adding `spring-boot-starter-data-couchbase` or adding the annotation alone is **not enough**.

This lesson belongs to the **Security** chapter of `SPRING_DATA_COUCHBASE`, connecting to document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, SQL++ queries, buckets/scopes/collections, TTL, CAS, transactions, and reactive APIs. After this lesson, you will be able to:

- Distinguish protection layers—**FLE, TLS, RBAC, encryption at rest**—and select which fields to encrypt.
- Verify Java SDK/Spring Data/crypto library versions, licenses, and **required additional dependencies**.
- Configure `Keyring`, `CryptoManager`, and `@Encrypted` in Spring Data or the Java SDK's `ClusterEnvironment`.
- Understand storage format `encrypted$<field>` with `alg`/`kid`/`ciphertext`; explain why SQL++ cannot automatically query plaintext.
- Choose safe legacy-data migration and key rotation paths without losing the ability to decrypt historical data.
- Test real encryption on **raw documents**, round-trips, and key errors, and prevent plaintext leaks via logs/exports.

> **Scope:** Official documentation specifies Java SDK **3.0.5+**, the Java Couchbase Encryption library **3.0.0+**, and Spring Data Couchbase FLE support starting in **5.0.0-RC1**. These are minimum baselines, not recommendations to run old releases in production. The `couchbase-encryption` library is **optional** and subject to Couchbase License/Enterprise Subscription terms; verify licensing and compatibility before adopting it. Examples use bucket `training`, scope `commerce`, and collection `orders` with synthetic data only.

## 1. What Problem Does FLE Solve?

An order document:

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "createdAt": "2026-11-01T09:00:00Z",
  "total": 250000,
  "paymentReference": "LAB-REF-5821"
}
```

Suppose the app only needs to filter/sort on `status`, `createdAt`, and `total`, while `paymentReference` should only be decrypted for a privileged endpoint. FLE lets you encrypt that specific field while leaving the others usable for SQL++ queries and indexes.

```mermaid
flowchart LR
    A["API: verify principal/tenant"]
    B["Entity with plaintext in process"]
    C["FLE: CryptoManager + Keyring"]
    D["JSON: encrypted$paymentReference"]
    TLS["TLS + Couchbase RBAC"]
    CB["Couchbase orders collection"]
    A --> B --> C --> D --> TLS --> CB
    CB -->|"Read ciphertext"| TLS
    TLS --> C
    C -->|"Decrypt if key and permissions exist"| B
```

**Trust boundary:** Couchbase stores the **ciphertext** of encrypted fields. FLE does not give the Query Service plaintext or encryption keys. However, a backend holding the keyring and DB access **can still decrypt in memory**; FLE does not replace API authorization, host/container hardening, or log redaction.

### 1.1. Comparing Protection Layers

| Mechanism | Protection Scope | What It Does Not Solve |
| --- | --- | --- |
| **TLS / `couchbases://`** | Network traffic SDK ↔ Server | Anyone reading documents after Server processes them; plaintext fields in DB |
| **Native encryption at rest** | Database/log/audit files depending on product/version policy | SQL++ inspecting server-visible data and unauthorized access paths |
| **FLE** | Values of **selected fields** encrypted client-side before write | Unannotated fields; document IDs/metadata, in-memory/logged plaintext |
| **RBAC** | Data/Query permissions per bucket/scope/collection | Per-tenant ownership within a shared collection |
| **API authorization** | Which objects an end user may view or edit | TLS, disk, or field encryption if unconfigured |

Couchbase Server 8.x and modern Capella Operational clusters offer native encryption at rest per edition/plan. That capability **does not automatically enable `@Encrypted`**. Nor does FLE replace disk encryption, backup encryption, or TLS. Choose layers based on your threat model—never drop RBAC or tenant verification because FLE is enabled.

### 1.2. Choosing Encrypted Fields vs. Controlled Plaintext Fields

| Field | Common Design | Trade-off to Evaluate |
| --- | --- | --- |
| `tenantId` | Kept as a field for tenant filtering and API enforcement | Can expose tenant metadata; consider collection/bucket isolation |
| `status`, `createdAt` | Left unencrypted if Server filtering/sorting/indexing is required | Can reveal transaction state or timing |
| `total` | Decide based on aggregation needs vs. risk | Encrypting prevents normal plaintext `SUM`/`ORDER BY` |
| `paymentReference` | Strong FLE candidate if decrypted only for approved flows | Cannot be queried directly by plaintext equality |
| `documentId` | FLE does not hide ID metadata | Never embed emails, card numbers, or sensitive PII in document keys |
| `_class`/metadata | Stored by the framework outside encrypted fields | Review potential exposure of entity type names |

**Never use FLE as a substitute for password hashing:** login passwords require proper password-hashing algorithms, not a reversible key stored just to compare inputs. Collecting less sensitive data remains the strongest protection.

## 2. Mandatory Dependency Matrix

| Component | Documented Minimum Requirement | What to Verify |
| --- | --- | --- |
| Couchbase Java SDK | `3.0.5+` | Actual version pulled in by the Spring Boot BOM |
| Java Couchbase Encryption | `3.0.0+`; artifact `com.couchbase.client:couchbase-encryption` | Explicitly declared, compatible version, license terms |
| Spring Data Couchbase | FLE integration since `5.0.0-RC1` | Ability to override `AbstractCouchbaseConfiguration.cryptoManager()` and mapping |
| Spring Boot | Includes `spring-boot-starter-data-couchbase` | **Starter does not pull in FLE automatically**; do not confuse auto-config with crypto config |
| Keyring | Valid keys with `kid` | Default encrypter/alias configured, plus decrypter for historical data |
| Key store/KMS | Protected, access-controlled, audited, rotatable | Never hardcode keys or keystore passwords in Git/images |
| Server/Capella | Appropriate bucket/scope/collection and RBAC | Server itself does not perform client-side FLE on the app's behalf |
| Queries & migration | Encrypted field schema differs from plaintext | Indexes/filters/analytics, legacy documents, rollback |
| Tests | Test cluster with synthetic secrets/fixtures | Assert both raw ciphertext and typed decrypted values |

**Important:** `couchbase-encryption` is **neither** `spring-boot-starter-data-couchbase` nor `spring-security-crypto`. The annotation comes from `com.couchbase.client.java.encryption.annotation.Encrypted`. Having the dependency without a `CryptoManager` will not encrypt, and having a `CryptoManager` while a writer bypasses encryption mapping still writes plaintext.

### 2.1. Gradle Declaration

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    // Optional module MUST be added explicitly.
    implementation 'com.couchbase.client:couchbase-encryption:<approved-version>'

    // Use only if adopting HashiCorp Vault Transit and after verifying
    // Spring Vault version compatibility with the Boot BOM:
    // implementation 'org.springframework.vault:spring-vault-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

`<approved-version>` is a **placeholder** for an approved version, not a runnable build config. Never blindly copy an outdated Spring Vault version from online snippets. For real deployments, pin and verify dependencies, licenses, SDK compatibility, and transitive Jackson/crypto providers.

### 2.2. Maven Declaration

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
  </dependency>
  <dependency>
    <groupId>com.couchbase.client</groupId>
    <artifactId>couchbase-encryption</artifactId>
    <version>${approved.couchbase.encryption.version}</version>
  </dependency>
</dependencies>
```

The Maven property must be defined in trusted build/dependency management. A green build **does not prove** data is encrypted; always inspect the **stored raw JSON**.

### 2.3. Non-Negotiable Prerequisites

1. **Keys** are generated securely and stored in a keyring with managed `kid` identifiers.
2. **`CryptoManager`** has both decrypter and encrypter wired into the exact serialization path.
3. Protected fields **are annotated or written through an encryption-aware API**.
4. **RBAC**, TLS, and API authorization exist independently.
5. **Query/index design** accounts for SQL++ not reading plaintext of encrypted fields.
6. **Rollout/migration**, key backup/restore, and rotation plans exist before production.

Source: [Java SDK — Encrypting Your Data](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html), [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html).

## 3. Ciphertext Storage Format

A Java field `paymentReference` annotated with `@Encrypted` typically serializes in raw JSON as:

```json
{
  "tenantId": "tenant-a",
  "status": "PAID",
  "total": 250000,
  "encrypted$paymentReference": {
    "alg": "AEAD_AES_256_CBC_HMAC_SHA512",
    "kid": "orders-field-key-v1",
    "ciphertext": "<base64-encoded-ciphertext>"
  }
}
```

`encrypted$` is the **default field-name prefix** in FLE SDK 3; `alg` is the algorithm used, `kid` is the **key identifier** (not a secret), and `ciphertext` is the encrypted payload. Never treat `ciphertext` as plaintext in `WHERE o.paymentReference = ...`. Reading a raw `JsonObject` normally shows the ciphertext envelope, while decryption happens only along **crypto-integrated read paths**.

The library provides the standard **`AEAD_AES_256_CBC_HMAC_SHA512`** provider, requiring a **64-byte key**: separate AES and HMAC key halves are managed together. **Never substitute a 32-byte AES key** or hand-roll CBC/HMAC where tag/nonce verification bugs are easy to introduce. Using algorithms built from FIPS-approved primitives **does not automatically certify an entire deployment as FIPS-compliant**; verify validated modules/providers and actual compliance requirements.

### 3.1. What Couchbase Can Still Observe

- Document ID and keyspace, encrypted field names, `alg`, `kid`, and approximate ciphertext length.
- **Unencrypted** fields, `_class`/CAS/expiry metadata, document counts, and query patterns.
- Any values the application puts into logs, search indexes, caches, or exports outside FLE serialization.

FLE **does not hide the whole document**, does not automatically encrypt document IDs, and does not stop a backend holding keys from decrypting a field after API authorization passes.

### 3.2. FLE Keys Are Not TLS Certificates

| Material | Purpose |
| --- | --- |
| FLE keyring / KMS data keys | Encrypt/decrypt `encrypted$...` fields |
| JVM truststore / CA PEM | SDK verifies Couchbase Server over TLS |
| Client certificate/private key | Only when using X.509 client authentication / mTLS |
| DB username/password | Couchbase authentication and RBAC |

Rotating a TLS certificate does not re-encrypt documents. Rotating an FLE key does not fix a SAN/hostname mismatch or DB password error.

## 4. Managing Keyrings and `CryptoManager`

```mermaid
flowchart TD
    SEC["Security/Platform Team"]
    STORE["KMS / Keyring / Keystore"]
    MAN["CryptoManager: Encrypter + Decrypter"]
    SDK["Spring Data / Java SDK"]
    DB["Couchbase: ciphertext + kid"]
    SEC -->|"Create, authorize, rotate"| STORE
    STORE -->|"Keys only for authorized workloads"| MAN
    MAN --> SDK
    SDK -->|"Encrypt before write"| DB
    DB -->|"Read ciphertext"| SDK
    SDK -->|"Decrypt by kid"| MAN
```

### 4.1. 64-Byte Keys Must Be Generated with a CSPRNG

Example **inside an isolated provisioning job**:

```java
import java.security.SecureRandom;
import java.util.Arrays;

byte[] keyBytes = new byte[64];
new SecureRandom().nextBytes(keyBytes);

try {
    // Organization-implemented helper: not built into the Java SDK.
    storeKeyMaterialSecurely("orders-field-key-v1", keyBytes);
} finally {
    Arrays.fill(keyBytes, (byte) 0);
}
```

This snippet illustrates key generation, **not a complete provisioning program**; `storeKeyMaterialSecurely` must use an approved vault/HSM/keystore API. Never paste base64 `keyBytes` into YAML, Git, logs, or tickets. Couchbase docs show `JCEKS` and `KeyStoreKeyring.setSecretKey(...)` for lab learning, whereas production also requires encryption at rest, access control, auditing, restore testing, and key lifecycle governance.

### 4.2. Configuring Encrypters and Decrypters

Following the official mechanism, provide a keyring, provider, and `CryptoManager`:

```java
// Illustrative snippet inside the project's FLE config component.
// Both helpers below MUST be implemented by the platform team.
KeyStore store = loadApprovedKeyStore();
Keyring keyring = new KeyStoreKeyring(
    store, keyName -> resolveEntryPasswordFromSecrets(keyName));

AeadAes256CbcHmacSha512Provider provider =
    AeadAes256CbcHmacSha512Provider.builder()
        .keyring(keyring)
        .build();

CryptoManager manager = DefaultCryptoManager.builder()
    .decrypter(provider.decrypter())
    .defaultEncrypter(provider.encrypterForKey("orders-field-key-v1"))
    .build();
```

`loadApprovedKeyStore()` and `resolveEntryPasswordFromSecrets(...)` are **not built-in Java SDK APIs**. Implement them against your project's secret manager/keystore using the types and password contract of your approved release. The remaining classes come from the FLE/SDK libraries. `defaultEncrypter` picks the key for **new writes**; `decrypter` must resolve `kid` values for **both current and historical data**. Never delete an old key while historical documents still require decryption.

### 4.3. Key Management Policies

- Never share encryption keys across **test/staging/production**.
- Scope KMS **encrypt/decrypt** permissions by service purpose, environment, and tenant if required.
- Maintain key IDs, versions, owners, creation/revocation dates, backup/recovery, and audit trails.
- Never place a **Vault root token** or CA signing key inside an application pod to fetch FLE keys.
- When keys are unavailable, **fail closed**: never return plaintext fallbacks or write unencrypted documents just to keep the service running.
- Design key rotation and a re-encryption job before storing live data, since losing a key can render data unrecoverable.

## 5. Spring Data Couchbase: Wiring `CryptoManager` into Mapping

Per official Spring Data Couchbase docs, one integration pattern is **overriding `cryptoManager()` in `AbstractCouchbaseConfiguration`**. The framework uses `CryptoManager` for mapping/repositories as well as direct Java SDK calls going through the Spring Data-managed `CouchbaseClientFactory`.

### 5.1. Separating Key Retrieval from Connection Configuration

An org-approved secret/keyring module can supply the `CryptoManager`:

```java
// Illustrative Bean inside separate config; PlatformKeyringProvider is a
// project-defined, tested abstraction, NOT a built-in SDK API.
@Configuration
class FleKeyConfiguration {
    @Bean
    CryptoManager ordersCryptoManager(PlatformKeyringProvider keys) {
        Keyring keyring = keys.loadFor("orders-service");
        var provider = AeadAes256CbcHmacSha512Provider.builder()
            .keyring(keyring)
            .build();
        return DefaultCryptoManager.builder()
            .decrypter(provider.decrypter())
            .defaultEncrypter(
                provider.encrypterForKey("orders-field-key-v1"))
            .build();
    }
}
```

**This is a design skeleton:** the project must supply `PlatformKeyringProvider` and exact FLE library imports/classpath, verifying key existence and secret store reachability. Never hardcode a production password string like illustrative SDK doc samples. If a project does not use Spring Boot auto-config, wire the same `CryptoManager` strategy into the active configuration class.

### 5.2. Creating an `AbstractCouchbaseConfiguration` with `CryptoManager`

Example with a Spring Data Couchbase version supporting `cryptoManager()`:

```java
package com.example.orders.config;

import com.couchbase.client.core.encryption.CryptoManager;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;

@Configuration
@EnableCouchbaseRepositories(
    basePackages = "com.example.orders.repository")
public class OrdersCouchbaseConfiguration
        extends AbstractCouchbaseConfiguration {

    private final CryptoManager manager;

    public OrdersCouchbaseConfiguration(CryptoManager manager) {
        this.manager = manager;
    }

    @Override
    public String getConnectionString() {
        return required("CB_CONNECTION_STRING");
    }

    @Override
    public String getUserName() {
        return required("CB_APP_USERNAME");
    }

    @Override
    public String getPassword() {
        return required("CB_APP_PASSWORD");
    }

    @Override
    public String getBucketName() {
        return required("CB_BUCKET_NAME");
    }

    @Override
    protected CryptoManager cryptoManager() {
        return manager;
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing config: " + key);
        }
        return value;
    }
}
```

**Distinction:** This is a **complete Spring Data configuration approach**, not a snippet to layer blindly atop an existing Spring Boot setup. If the project already has `AbstractCouchbaseConfiguration` or custom `Cluster` beans, **integrate into that single configuration path** instead of creating duplicate cluster factories/beans. Read your Boot/SDC version docs and verify repositories actually invoke this `CryptoManager`.

`System.getenv(...)` here is a simple runtime lookup; production can use a secret manager or secured Spring property injection. Never print retrieved values, especially `CB_APP_PASSWORD` and keystore passwords.

### 5.3. When Is Extra Jackson Configuration Needed?

In the Java SDK, `@Encrypted` integrates through the Jackson serializer's **`EncryptionModule`**. When the SDK uses a **custom `ObjectMapper`**, ensure the module is registered properly:

```java
// In an SDK program with custom serialization, not mandatory
// configuration for every Spring Data repository.
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JsonValueModule());
mapper.registerModule(new EncryptionModule(cryptoManager));

// When managing ClusterEnvironment directly:
ClusterEnvironment env = ClusterEnvironment.builder()
    .cryptoManager(cryptoManager)
    .jsonSerializer(JacksonJsonSerializer.create(mapper))
    .build();
```

**Do not confuse two serialization layers:** Spring Data Couchbase has `MappingCouchbaseConverter` and its own documented FLE integration; Java SDK `contentAs(MyPojo.class)` uses its Jackson serializer path. A **custom `ObjectMapper` used for Spring MVC HTTP JSON** does not automatically guarantee the Couchbase SDK or Spring Data mapping uses that same mapper/module. Test repositories, templates, and direct SDK paths before declaring FLE universally active.

Source: [Spring Data Couchbase — FLE Integration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html), [Java SDK — Custom ObjectMapper](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html).

## 6. Entity Mapping and `@Encrypted` in Repositories

### 6.1. Entity Keeping Business Fields Yet Encrypting on Persist

```java
package com.example.orders.domain;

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
    private long total;

    // This field is a String in the Java object, yet encrypted in the DB.
    @Encrypted
    private String paymentReference;

    protected Order() {}

    public Order(String id, String tenantId, String status,
                 long total, String paymentReference) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
        this.total = total;
        this.paymentReference = paymentReference;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public long getTotal() { return total; }
    public String getPaymentReference() { return paymentReference; }
}
```

**Distinguish two annotation families:** `@Document`, `@Scope`, and `@Collection` map to Couchbase; `@Encrypted` here comes from the **Couchbase Java SDK encryption library**. Do not accidentally import a different `@Encrypted` annotation from another package.

### 6.2. Repository

```java
package com.example.orders.repository;

import com.example.orders.domain.Order;
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {
    List<Order> findByTenantIdAndStatus(
        String tenantId, String status);
}
```

Reading/writing through a **properly FLE-configured** repository:

```java
// Illustrative only inside an integration test on a dedicated test bucket.
Order order = new Order(
    "order::fle-test-001",
    "tenant-a", "PAID", 250000, "LAB-REF-5821"
);
repository.save(order);

Order restored = repository.findById("order::fle-test-001")
    .orElseThrow();

// Java value is decrypted if CryptoManager/keyring are valid.
assert restored.getPaymentReference().equals("LAB-REF-5821");
```

**Crucial check:** Spring Data Couchbase docs confirm `@Encrypted` encrypts on **write** and decrypts on **read** when `CryptoManager` is configured properly. Yet a test asserting only Java value equality **is insufficient**: if FLE was never wired into the mapping path, saving and reading plaintext still looks like a passing round-trip. Always assert that **the real raw document lacks plaintext `paymentReference`** and contains `encrypted$paymentReference` as in Section 3.

### 6.3. Choosing an Encrypter Alias

You can specify:

```java
@Encrypted(encrypter = "orders-pii")
private String paymentReference;
```

**`orders-pii` is an encrypter alias registered in `CryptoManager`**, not an algorithm name, `kid`, or key material. Do not add that annotation unless `CryptoManager` **registers** that exact alias; it will not auto-create an `orders-pii` key. For minimal setups, `@Encrypted` without an alias uses the **default encrypter**, such as `defaultEncrypter(provider.encrypterForKey("orders-field-key-v1"))`.

### 6.4. Never Return Full Entities as HTTP Responses

Once read, an `Order` entity holds **plaintext `paymentReference` in memory**. Never return the raw entity directly from a REST controller. Map it to a response DTO containing **only fields the caller is authorized to see**, for example:

```java
public record OrderSummary(
    String id, String status, long total
) {}

public static OrderSummary toSummary(Order order) {
    return new OrderSummary(
        order.getId(), order.getStatus(), order.getTotal());
}
```

Privileged endpoints authorized to view `paymentReference` must verify principal/tenant and field permissions **before placing plaintext into responses**, while restricting logs/traces and auditing access. FLE does not replace `findById` ownership checks, nor does it enforce automatic "decryption authorization" per end user once the backend holds the key.

## 7. Java SDK: Two Distinct Encryption Paths

### 7.1. POJO Data Binding with `@Encrypted`

When the SDK uses a `ClusterEnvironment` configured with `cryptoManager` and an integrated JSON serializer:

```java
// Illustrative snippet inside an SDK app with configured Cluster/Collection.
var orders = cluster.bucket("training")
    .scope("commerce")
    .collection("orders");

// Order is the @Encrypted-annotated class from Section 6.
Order source = new Order(
    "order::fle-sdk-001", "tenant-a", "PAID", 250000, "LAB-SDK-KEY");

orders.insert("order::fle-sdk-001", source);

// Raw JsonObject does not auto-decrypt.
var raw = orders.get("order::fle-sdk-001").contentAsObject();

// POJO data binding with CryptoManager/EncryptionModule decrypts.
Order typed = orders.get("order::fle-sdk-001").contentAs(Order.class);
```

Never log `typed` or raw `ciphertext` in production; this example exists for test verification. **A raw `JsonObject` differs from an `@Encrypted` POJO**: the SDK does not guess which JSON strings are sensitive if you simply call `collection.upsert(key, JsonObject)` without `JsonObjectCrypto`.

### 7.2. `JsonObjectCrypto` When Working with JSON Trees

If working directly with `JsonObject`, the SDK provides a `JsonObjectCrypto` view:

```java
import com.couchbase.client.java.json.JsonObject;

var orders = cluster.bucket("training")
    .scope("commerce")
    .collection("orders");

JsonObject raw = JsonObject.create()
    .put("tenantId", "tenant-a")
    .put("status", "PAID");

// Only fields written through the crypto view are encrypted.
var crypto = raw.crypto(orders);
crypto.put("paymentReference", "LAB-VIEW-001");

orders.insert("order::fle-view-001", raw);

JsonObject stored = orders.get("order::fle-view-001")
    .contentAsObject();

// Read through the crypto view to decrypt encrypted fields.
String sensitiveValue = stored.crypto(orders)
    .getString("paymentReference");
```

**This is an alternative approach**, not a reason to mix `@Encrypted` and `crypto.put` on the same field in one write. Applying both mechanisms without understanding serialization paths risks double encryption or schema mismatches.

**Scope:** `crypto view` sees only encrypted fields; reading unencrypted fields through the view is not the same as `raw.getString(...)`. To inspect raw storage, read `stored.getObject("encrypted$paymentReference")` and assert `ciphertext/kid/alg`.

### 7.3. Avoid Direct SDK Calls That Bypass Spring Data Conversion

Spring Data `repository.save(order)` and Java SDK `collection.upsert(id, jsonObject)` do not necessarily share the same mapping pipeline. If someone builds `JsonObject.create().put("paymentReference", plaintext)` and upserts it directly, **plaintext can be persisted** even though the Java entity declares `@Encrypted`.

Before mixing SDK, Template, reactive, or sub-document APIs, establish **one crypto-aware data-access contract** and test every write path. Never rely on annotations on a Java class that isn't actually used to serialize a given write.

Source: [Java SDK — Encrypting Your Data / JsonObjectCrypto](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html).

## 8. Queries, Indexes, and Performance Analysis on Ciphertext

### 8.1. SQL++ Does Not Auto-Decrypt Values

A query like:

```sql
SELECT META(o).id AS documentId, o.status, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT $limit;
```

still runs because `tenantId`, `status`, and `createdAt` are stored in controlled plaintext. However:

```sql
-- DO NOT expect to query the plaintext of an encrypted field.
SELECT META(o).id AS id
FROM `training`.`commerce`.`orders` AS o
WHERE o.paymentReference = $plaintextReference;
```

**will not find matches** when the physical field is `encrypted$paymentReference`. Even selecting the physical field `encrypted$paymentReference` directly returns **metadata/ciphertext**—the Query Service never decrypts fields on its own.

### 8.2. Which Query Patterns Are Affected?

| Need | Works on FLE-Encrypted Plaintext at Server? | Alternative Design to Review |
| --- | --- | --- |
| KV GET by known document ID | Yes, lookup by key, then client decrypts | Verify tenant/ownership before returning plaintext |
| `WHERE status = ...` / `ORDER BY createdAt` | Yes, when those fields stay unencrypted | Matching indexes, query limits, and RBAC |
| `WHERE paymentReference = ...` | **Not natively** by plaintext | Design a dedicated lookup token/blind index if justified and threat-reviewed |
| `LIKE`, full-text search on FLE field | **No** on plaintext | Search over other approved fields, or dedicated protected search design |
| `ORDER BY paymentReference` | **No** on plaintext | Change API sort contract or sort on another approved field |
| `SUM/AVG(total)` when `total` is encrypted | **No** plaintext arithmetic in Query Service | Client-side aggregation after bounded queries, or controlled materialized aggregates |
| Standard index on `encrypted$...` | Can index ciphertext structure, **not** searchable plaintext | Must justify purpose and metadata leakage |

**Never invent "deterministic AES" and call it searchable FLE.** Blind-index/HMAC equality tokens require separate keys, canonicalization, domain separation, rotation plans, and frequency/correlation leakage analysis; they are **not built into `@Encrypted`**. Especially for low-cardinality fields (gender, status, region codes), deterministic tokens leak frequencies—require a security review.

### 8.3. Two-Step Design When Sensitive Data Must Be Displayed

1. API verifies principal, tenant/ownership, and permission to view the sensitive field.
2. Run a **bounded** query using indexes on unencrypted fields, or look up authorized document IDs.
3. Read/decrypt **only the documents needing display**, never scanning and decrypting the whole collection.
4. Map into a DTO containing only authorized fields; never serialize raw entities into HTTP logs.
5. Cap page sizes, concurrency, and KMS calls; monitor latency/timeouts per policy.

If a query returns projections containing only `ciphertext`, Spring Data/SDK **may not deserialize** a complete entity; check field aliases, `_class` metadata, and JSON layout. Do not expect raw SQL++ `rowsAsObject()` to decrypt fields just because a Java entity carries annotations.

### 8.4. Indexes and Consistency Remain Independent Requirements

An illustrative index for tenant/status queries:

```sql
-- Run only with an authorized migration/provisioning credential.
CREATE INDEX idx_orders_tenant_status_created
ON `training`.`commerce`.`orders`
    (tenantId, status, createdAt DESC);
```

The runtime app needs only **Query Select** on the collection for SQL++, not `Query Manage Index`, to use FLE. Indexes update asynchronously; `REQUEST_PLUS` may be needed for read-your-own-write workflows, though it has nothing to do with decrypting fields. TTL, CAS, and transaction semantics are likewise independent of encryption algorithms.

## 9. Migrating Legacy Plaintext Fields to FLE

### 9.1. Why Can't You Just Add `@Encrypted` and Deploy?

Suppose Couchbase previously stored:

```json
{
  "tenantId": "tenant-a",
  "paymentReference": "LAB-REF-OLD-01"
}
```

Once the app adds `@Encrypted` and `CryptoManager`, the decrypter expects physical field `encrypted$paymentReference`. Old documents still holding plaintext need an **explicit migration plan**, or repository reads may fail or behave inconsistently.

Spring Data / Java SDK support:

```java
import com.couchbase.client.java.encryption.annotation.Encrypted;

// ONLY during a controlled migration phase.
@Encrypted(migration = Encrypted.Migration.FROM_UNENCRYPTED)
private String paymentReference;
```

`FROM_UNENCRYPTED` allows deserializing **both legacy plaintext fields and new ciphertext** and encrypts on write via the FLE mapping path. This is a **transition tool**, not a permanent setting: accepting **unauthenticated plaintext** weakens tamper/downgrade protections.

### 9.2. Gated Migration Workflow

```mermaid
flowchart LR
    A["Inventory legacy plaintext and schemas"]
    B["Provision keys, CryptoManager, test in staging"]
    C["Deploy temporary reader with FROM_UNENCRYPTED"]
    D["Backfill each doc through FLE write path"]
    E["Audit raw JSON: any plaintext left?"]
    F["Disable migration mode; accept ciphertext only"]
    A --> B --> C --> D --> E --> F
```

1. **Survey:** Identify which fields, document types, and collections still hold plaintext; purge plaintext copies from caches, exports, indexes, and backups per policy.
2. **Prepare schema & keys:** Provision `CryptoManager`/keyrings to **all readers/writers** touching the field, test ciphertext decryption, and design key-preserving rollbacks.
3. **Test in staging:** Write both legacy/plaintext and new/ciphertext docs; time-box `@Encrypted(migration = ...)`.
4. **Controlled backfill:** Read old docs, verify tenant/ownership, and re-write via **FLE-enabled mapping** using CAS/`@Version` or transactions to avoid overwriting concurrent updates.
5. **Track progress:** Count remaining plaintext docs, encrypted fields, errors, and Key IDs—never log plaintext values to dashboards/logs.
6. **Cut over:** Once all writers use FLE and **0** plaintext documents remain in protected scope, remove migration mode and add negative tests confirming plaintext is rejected as ciphertext.
7. **Backups/DR:** Review pre-migration backups, retention/legal holds, and restore workflows that could reintroduce plaintext.

**Never backfill with a SQL++ `UPDATE` that copies** `paymentReference` directly into `encrypted$paymentReference`. That merely copies a string without encrypting or producing valid authenticated ciphertext. The SQL++ Server holds no FLE keyring. Backfills must run through an **FLE-enabled client writer** or an audited encryption pipeline.

### 9.3. Legacy SDK 2 Is a Separate Problem

Couchbase docs note SDK 2 used the legacy `__crypt_` prefix while SDK 3 uses `encrypted$`; SDK 2 **cannot read** SDK 3-encrypted data. Legacy SDK 2 FLE algorithms are no longer used to encrypt new data and may require separately configured **legacy decrypters** to read during upgrades.

Therefore:

- Never blindly rolling-upgrade two writer generations sharing a collection without proving compatibility.
- Consider a **maintenance window** or **blue-green migration** with data-compatibility gates.
- Enable legacy decryption solely for datasets requiring conversion; never write new ciphertext using legacy algorithms.
- Plan for field/prefix renames and nested fields (SDK 3 supports nested fields better than SDK 2) if legacy formats remain.

Source: [Java SDK — Encryption Migration](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html), [Spring Data — FLE Migration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html).

## 10. Rotating Encryption Keys and Data Recovery

**Key rotation** is more than swapping an environment password. Each encrypted document stores `kid`; to read it, the decrypter must locate the matching key. Merely configuring a new encrypter for future writes leaves **existing documents encrypted under the old key** until rewritten via an encryption-aware path.

### 10.1. Key v1 → v2 Scenario

| Phase | Encrypter for New Writes | Keys Required for Reads | Actions |
| --- | --- | --- | --- |
| A — Pre-rotation | `orders-field-key-v1` | `v1` | Inventory documents and consumers |
| B — Canary v2 | `v2` on canary | `v1 + v2` | Test reading old/new in staging |
| C — Rollout | `v2` | `v1 + v2` | Update all API/batch clients, monitor |
| D — Re-encrypt history | `v2` | `v1 + v2` | Idempotent backfill per document with CAS |
| E — Verify | `v2` | `v1 + v2` within fallback window | Raw scan confirms zero `kid=v1` in scope |
| F — Retire v1 | `v2` | `v2`, once no valid dependencies remain | Revoke per policy; keep audit/DR plan |

```mermaid
flowchart TD
    OLD["Legacy data encrypted with kid=v1"]
    BOTH["Decrypter reads both v1 and v2"]
    NEW["New writers use kid=v2"]
    JOB["Backfill reads v1 → writes v2 with CAS"]
    VERIFY["Verify raw JSON + backups + consumers"]
    REVOKE["Retire v1 after approval"]
    OLD --> BOTH --> NEW --> JOB --> VERIFY --> REVOKE
```

**Note:** Re-saving a field via **FLE-enabled mapping** can re-encrypt with the active default encrypter, yet verify in tests and preserve CAS/expiry; never assume changing `defaultEncrypter` re-encrypts data on disk automatically. If a job fails to decrypt a `v1` key, **never** overwrite the field with `null`, blank, or plaintext.

### 10.2. Re-Encryption and CAS

In a migration job:

1. Read raw metadata to inspect `kid`, or read typed entities using a `CryptoManager` holding all old keys.
2. Verify tenant, resource ID, schema version, and retention policy.
3. Decrypt inside the protected process and re-encrypt with the new encrypter.
4. Replace the document using CAS/optimistic locking to avoid clobbering concurrent updates.
5. On CAS mismatch, **re-read and re-check** rather than blindly retrying replaces, ensuring sensitive fields never revert to plaintext.
6. Log progress using approved document references and `oldKid/newKid`, **never logging plaintext or ciphertext values**.

If any service or older SDK version still writes with `v1`, backfill will continually encounter old keys again. **Roll out all writers to `v2` before considering `v1` retirement safe.**

### 10.3. Key Unavailable, Deleted, or Compromised

- **Lost key:** Decryption fails; requires tested backup/recovery. **Never return default plaintext** or silently ignore errors.
- **Temporary key unavailability (KMS outage):** Design startup/readiness checks, bounded retries, circuit breakers, and degraded modes. Never fall back to a hardcoded key in the API.
- **Compromised key:** Trigger incident response, revoke permissions/keys per policy, issue `v2`, assess historical decryption exposure; execute emergency re-encryption and review exposure windows.
- **Compromised DB password:** Rotate Couchbase credentials; review independent FLE keys, though they do not automatically need rotation if unaccessed. Risk escalates if an attacker reached both DB and KMS keys.
- **Backup/restore:** Backups containing ciphertext are safer than plaintext under many threat models, yet **encrypted backups are unrecoverable if the matching `kid` key is lost**; align key lifecycles with backup retention.

### 10.4. Multi-Tenancy and Key Isolation

FLE operates at the **field** level and does not verify document owners. In a shared collection, one `CryptoManager` can decrypt fields across **multiple tenants** if it holds all their keys. When strict isolation is needed:

- Verify tenant from the principal **before reading/decrypting and returning results**; never rely on raw client headers.
- Consider per-tenant/security-domain keys and scoped KMS decrypt roles, weighing tenant count, key caching, and cost.
- Bind key aliases/`kid` to an approved keyring; never let callers pick arbitrary `kid`/encrypter aliases to bypass policy.
- During tenant offboarding, evaluate key destruction/crypto-shredding **with extreme caution**: a key might still cover records under legal hold or backups, and deleting it makes data unrecoverable.

**Never treat "per-tenant keys" as a replacement for RBAC and tenant predicates.** A service holding a global keyring can still decrypt cross-tenant if access control fails. Back the choice with explicit threat modeling and key-management cost measurements.

## 11. TTL, CAS, Sub-Document, and Transactions with FLE

### 11.1. TTL / Expiry

TTL/expiry applies to the **document**, independent of `@Encrypted` fields. Expired documents must still align with retention policies, while unexpired documents remain readable to any backend holding permissions and decryption keys.

When migrations re-save documents, **preserve existing TTL/expiry** per your SDK/Spring Data semantics: a replace/upsert can reset expiry unless preserve-expiry is configured. Test against short-TTL fixtures before running backfills; never treat `@Encrypted` as proof of retention enforcement.

### 11.2. CAS / Optimistic Locking

The crypto layer does not prevent lost updates. In Spring Data, `@Version` can leverage CAS for optimistic locking per your model; in the Java SDK, `replace` takes `ReplaceOptions.cas(...)`. If a process decrypts an old field and re-encrypts while the document changed concurrently, **handle the CAS conflict**—never skip version checks.

Ciphertext changes upon re-encryption even when business plaintext is identical; auditing/CDC/diffing should compare **approved semantic state** rather than assuming raw ciphertext changes mean users altered field values.

### 11.3. Sub-Document Mutations and SQL++ DML Can Bypass FLE

**Specific hazard:** Java SDK code like:

```java
// DO NOT DO THIS on a field designed for FLE:
collection.mutateIn(
    id,
    java.util.List.of(
        com.couchbase.client.java.kv.MutateInSpec
            .upsert("paymentReference", plaintextFromRequest)
    )
);
```

Sending plaintext into `mutateIn` or SQL++ `UPDATE ... SET paymentReference = $value` does not trigger the **FLE field serializer**. It can write a plaintext field alongside `encrypted$paymentReference`, causing data leaks and schema drift.

**Right approach:** Use a verified FLE write path, or encrypt payloads/fields beforehand using a reviewed specialized API before sub-doc operations; always inspect raw JSON and concurrency. Never craft fake ciphertext objects bypassing HMAC/CryptoManager.

### 11.4. Transactions: Atomicity Is Not Confidentiality

Multi-document transactions may span orders and payments. They guarantee commit/rollback per SDK/Server semantics, **yet never verify that all fields are encrypted**. Before each write in a transaction:

- Verify tenant and ownership for **all documents**.
- Ensure serialization enables FLE across every writer (KV/Query mode).
- Never introduce raw plaintext `query UPDATE` statements just because transactions ensure atomicity.
- Check Keyring/KMS availability and transaction retries; decryption errors must abort rather than writing partial documents.
- Review permissions on the **transaction metadata/ATR collection** and Query roles, which differ from KV Data roles.

Inside retried transaction callbacks, avoid non-idempotent external side effects when fetching keys; if KMS calls/caches are not retry-safe, design key access and failure semantics explicitly.

### 11.5. Reactive APIs and Thread/Context Handling

Reactive `Mono`/`Flux` do not change FLE policies. Verify `CryptoManager` runs inside the serialization path of `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, and reactive SDK calls; avoid blocking Reactor event loops with slow synchronous KMS I/O. Measure throughput/backpressure, retries, timeouts, and scrub secrets from logs.

When requests carry a tenant context, pass it explicitly or via **Reactor Context / Spring Security context**—never rely on mutable static key aliases or arbitrary `ThreadLocal`s. Async publishers switch schedulers and must never leak keys or tenants across requests.

## 12. Custom Converters and Serialization Boundaries

Spring Data Couchbase offers **custom conversions** (`ReadingConverter`/`WritingConverter`) for domain types. This is **distinct** from built-in `@Encrypted` FLE. Avoid writing a global `String -> String` converter to encrypt all strings and assuming sensitive fields are safe:

- Native-to-native converters can be **ambiguous** between read and write directions; Spring Data Commons requires `@ReadingConverter`/`@WritingConverter` distinctions where needed.
- Converters must be **explicitly registered**; `@Component` alone does not activate them.
- Broad converters can accidentally encrypt `tenantId`/`status`, breaking queries/metadata or causing double encryption.
- If building a custom converter for a strong type like `SensitiveReference`, define key/version contracts, failure handling, and test **every write path**—rather than treating ad-hoc converters as a replacement for Couchbase `CryptoManager`.

**Preference:** Use official FLE for supported fields in your Spring Data/SDK version. Build custom crypto/transcoders only for distinct requirements with security review, and never invent custom cryptography.

Source: [Spring Data — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html), [Spring Data — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html).

## 13. Integration Tests: Proving Real Encryption

### 13.1. Why Round-Trip Equality Alone Is Not Enough

A test like:

```java
repository.save(order);
assertEquals(value, repository.findById(id)
    .orElseThrow().getPaymentReference());
```

can PASS even when **the field was stored as plaintext** if both writer and reader skipped FLE. A valid integration test checks **both sides**:

1. **Raw document:** plaintext `paymentReference` **is absent**, and `encrypted$paymentReference` holds `alg`, `kid`, and `ciphertext`.
2. **Typed entity:** `repository.findById` decrypts back to the original value when the keyring is valid.

Also add negative tests for missing keys, tampered ciphertext, data migration, and preventing raw JSON writes of plaintext.

### 13.2. Test Setup and Secret Boundaries

Provision a **dedicated test cluster/bucket**, e.g. `it_fle`, scope `commerce`, collection `orders`. Grant runtime Data Reader/Writer permissions, a **test-only** `CryptoManager` keyring with key `orders-field-key-it-v1`, and point test config's `defaultEncrypter` to that key—never production keys.

Example environment variables from a CI test secret store:

```text
CB_CONNECTION_STRING=<test cluster endpoint>
CB_APP_USERNAME=<FLE test runtime user>
CB_APP_PASSWORD=<test secret>
CB_BUCKET_NAME=it_fle
FLE_KEYSTORE_PATH=<test keyring mount path>
FLE_KEYSTORE_PASSWORD=<separate test secret>
```

**Never commit a `.env` file containing real values** or use production secrets in tests. Tests write/delete data, so **never run against production or shared training buckets**; beyond profile bucket-name guards, isolate networks and credentials.

### 13.3. JUnit Checking Raw Ciphertext + Typed Decrypt

Example using the `Order` entity, repository, and `CryptoManager` configured in Sections 5–6:

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.example.orders.domain.Order;
import com.example.orders.repository.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class FieldEncryptionIT {

    @Autowired OrderRepository repository;
    @Autowired Cluster cluster;

    @Test
    void repositoryEncryptsBeforePersistAndDecryptsOnRead() {
        String bucketName = System.getenv("CB_BUCKET_NAME");
        assertEquals("it_fle", bucketName,
            "This mutation test requires the isolated test bucket");

        String id = "order::it-fle-" + UUID.randomUUID();
        String secret = "LAB-FLE-REF-5821";

        var collection = cluster.bucket(bucketName)
            .scope("commerce").collection("orders");

        try {
            repository.save(
                new Order(id, "tenant-a", "PAID", 250000, secret));

            // Raw JSON verifies physical schema on Server.
            JsonObject raw = collection.get(id).contentAsObject();
            assertFalse(raw.containsKey("paymentReference"),
                "Plaintext field must not be stored");

            JsonObject encrypted =
                raw.getObject("encrypted$paymentReference");
            assertNotNull(encrypted,
                "Encrypted field envelope is missing");
            assertNotNull(encrypted.getString("ciphertext"));
            assertNotNull(encrypted.getString("kid"));
            assertEquals("AEAD_AES_256_CBC_HMAC_SHA512",
                encrypted.getString("alg"));

            // Must pass through Spring Data FLE mapping to yield Java plaintext.
            Order read = repository.findById(id).orElseThrow();
            assertEquals(secret, read.getPaymentReference());
            assertEquals("tenant-a", read.getTenantId());
        } finally {
            // Cleanup only inside the guarded isolated test bucket above.
            repository.deleteById(id);
        }
    }
}
```

**Scope note:** This sample checks **bucket name via environment variable** because the example `AbstractCouchbaseConfiguration` reads `CB_BUCKET_NAME` directly. If your project uses Spring properties or Testcontainers, adapt the test while keeping the production guard. `repository.deleteById(id)` in `finally` can mask original test failures if cleanup also fails; production test suites should use cleanup helpers with logged suppression to preserve stack traces. This is an **illustrative** example, not yet executed against a live build or Couchbase cluster.

**Key observation:** `alg/kid/ciphertext` in raw JSON proves the writer emitted FLE format, yet **does not prove** full-system FIPS compliance or protection of every other field. Extend assertions across all sensitive fields in your schema.

### 13.4. Negative Schema and Key-Failure Tests

| Test | Condition | Expected |
| --- | --- | --- |
| P1 | Repository writer has CryptoManager v1 | Raw `encrypted$paymentReference` present, no `paymentReference` |
| P2 | Reader v1 has matching key | Typed `Order` returns exact plaintext |
| P3 | Reader lacks key for `kid` | **Decrypt failure**, never returns plaintext or fake null |
| N1 | Writer lacks CryptoManager | **Deployment/test FAIL**; plaintext must never count as FLE PASS |
| N2 | Direct `mutateIn` writes plaintext field | Test detects raw `paymentReference` → **FAIL** |
| N3 | Tampered ciphertext/envelope in test fixture | Decrypt/verify failure, no silent fallback |
| M1 | Legacy plaintext with temporary `FROM_UNENCRYPTED` | Readable per migration contract and **rewritten as ciphertext** |
| M2 | Post-migration strict `@Encrypted` | Legacy plaintext no longer accepted by protected path |
| R1 | Data v1, reader holds v1+v2 | Reads v1 cleanly, writes new docs under v2 |
| R2 | Post-backfill, reader holds v2 only | Reads full dataset cleanly; v1 retired with evidence |
| Q1 | Normal SQL++ query by status/tenant | Still works; sensitive field never exposed as plaintext |
| A1 | User lacks permission to view sensitive field | API DTO omits plaintext even though backend decrypted it |

**Never corrupt real ciphertext** or delete production KMS keys to observe errors. Run key/tamper tests only on an isolated test cluster. When testing missing keys, separate KMS network failures, wrong `kid`, license/dependency/config issues, and malformed ciphertext—never treat every exception as "security PASSED".

### 13.5. Combining Tenant Isolation and Encryption

An API test needs two tenants A/B in a shared collection. Even when both raw documents use FLE, Alice's endpoint must:

- Never read or return tenant B's `paymentReference`.
- Omit sensitive fields from tenant A's normal order listings if the user lacks that role.
- Never let `SELECT encrypted$...` or debug endpoints return raw ciphertext/metadata without authorization.
- Never treat "only returning ciphertext" as sufficient authorization: raw encrypted blobs can still leak unauthorized metadata.

FLE reduces risk if DB data is read through a credential **lacking KMS decrypt access**; however, if the API itself holds keys and gets tenant checks wrong, the result is still a plaintext leak.

## 14. Performance, Observability, and Operational Security

### 14.1. CPU, Payload, and KMS Overhead

FLE incurs:

- CPU/memory for encryption/decryption and authenticated envelopes.
- Larger document sizes due to `alg`, `kid`, `ciphertext`, and encoding overhead.
- Added latency, especially if every field decrypt calls a remote KMS/Vault Transit service.
- Loss of direct SQL++ filtering/sorting/aggregating on encrypted plaintext fields.
- Additional **KMS availability** risk and key caching/refresh complexity across replicas.

Benchmark under realistic workloads: field sizes/types, encrypted fields per doc, concurrent requests, bulk imports, repository reads, reactive flows, and KMS latency. Never promise "zero performance impact" just because the code looks concise.

### 14.2. What May Be Logged vs. What Must Never Be Logged

| Allowed After Review | Forbidden in Normal Logs |
| --- | --- |
| Template ID, operation type, latency, success/failure, approved key alias or `kid` | Raw plaintext fields, `keyBytes`, keystore passwords, Vault root tokens |
| `ENCRYPT_FAIL`, `DECRYPT_FAIL`, `KEY_UNAVAILABLE` counts | Full `Order.toString()` containing `paymentReference` |
| Documents migrated `kid=v1` → `kid=v2`, % progress | Full raw JSON/ciphertext, broadly accessible memory dumps |
| SDK/Spring FLE versions and container image version | KMS requests/responses carrying secrets or HTTP bodies with PII |

**Never log raw exception contexts indiscriminately:** serializers or SDK debug logs can carry field names, key IDs, documents, or related data. Keep dedicated audit logs tightly access-controlled with proper retention, and never paste full ciphertext into tickets as "proof".

### 14.3. Alerts and Control Points

- Fail startup if keyrings/encrypter config are absent or licenses/dependencies are missing.
- Readiness/canary checks can verify key-provider availability **without decrypting a production document on every probe**.
- Track rates of `encrypt/decrypt failures`, `unknown kid`, KMS latency/throttling, active key versions, and ciphertext migration ratios.
- Alert if any raw `paymentReference` field appears inside an FLE-mandatory scope.
- Cap field counts/depths, ciphertext sizes, and request rates to prevent overload.
- Monitor and document timezones, TTL, and backup retention because migrations/backfills can alter expiry or extend how long keys must be kept.

### 14.4. When FLE Keys or KMS Are Unavailable

**Fail closed** is the safe default. A service unable to retrieve keys must reject operations needing decrypt/encrypt (returning contract-compliant service errors with bounded retries). **Never** fall back to:

- Saving `paymentReference` in plaintext because "the encrypter is down".
- Defaulting `paymentReference = ""` or `null` and overwriting existing documents.
- Falling back to a hardcoded `test-key` when production KMS fails.
- Returning raw field ciphertext as a "placeholder" to end users.
- Turning off auditing or authorization to restore speed.

If a product offers a degraded mode, it must serve only features **not requiring sensitive fields**, pass security review, and avoid long-lived plaintext caches.

## 15. Troubleshooting Matrix

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `@Encrypted` present yet raw field is plaintext | Missing `couchbase-encryption`/`CryptoManager` or writer bypasses mapping | Check dependencies/config and inspect raw doc after `repository.save` |
| Encryption `NoClassDefFoundError` | Dependency missing from runtime artifact or version clash | Check dependency tree, BOM, and packaging |
| Spring Boot startup finds two `Cluster`/config beans | Mixing `AbstractCouchbaseConfiguration` with Boot auto-config | Pick one FLE config path and align lifecycle beans |
| Encrypt fails, key ID missing | `defaultEncrypter` points to unprovisioned `kid` | Fix keyring/key alias; never hardcode fallbacks |
| Decrypt fails for `kid=v1` after rotation | `v1` retired too early or decrypter missing it | Roll out dual-key decryption, check backfill, restore key per policy |
| Raw `encrypted$...` exists yet typed read fails | Wrong key/algorithm, class mapping, incomplete module | Inspect `CryptoManager`, `EncryptionModule`, and entity schema |
| Spring Data query returns docs yet `paymentReference` is null | Projection/mapping omits encrypted envelope or mixed data | Check raw doc, type metadata, and query projection |
| SQL++ `WHERE paymentReference = ...` returns 0 | Physical field is ciphertext; Server cannot decrypt | Redesign lookup without plaintext field or adjust API contract |
| `ORDER BY paymentReference` gives wrong order | No plaintext index/sort | Sort on an approved unencrypted field instead |
| SQL++ `UPDATE` introduces plaintext | Query DML bypassed FLE serialization | Fix writer, clean/migrate leaked docs per incident policy |
| `mutateIn` adds `paymentReference` next to `encrypted$paymentReference` | Subdoc write sent plaintext directly | Use FLE-aware writer, validate schema, avoid duplicate fields |
| Migration reads plaintext yet silently leaves plaintext | Forgot to rewrite via FLE mapping, migration mode left on too long | Backfill with raw validation, turn off `FROM_UNENCRYPTED` on schedule |
| Keyring works yet DB query returns 403 | Missing Query Select/RBAC, not a crypto error | Review user/resource/roles per collection |
| SQL++ works yet repository query returns empty | `_class` metadata/namespace or scan consistency | Check entity mapping, indexes, and generated query |
| High KMS latency slows reactive service | Synchronous crypto/KMS I/O on event loop | Design safe schedulers/caching, cap concurrency, benchmark |
| Key rotation alters document TTL | Backfill re-save did not preserve expiry | Set preserve-expiry write options; test before production |
| Round-trip test PASSES yet security review FAILS | Missing raw JSON assertion | Add assertions proving plaintext field absent and envelope valid |
| Logs leak secrets despite DB encryption | DTO/`toString`/tracing printed plaintext before encrypt or after decrypt | Redact, separate DTOs, restrict debug logging, trigger incident response if leaked |

**Diagnostic order:** dependencies and license → Keyring/CryptoManager → **exact writer/reader path** → raw schema/encrypted envelope → mapping/class/projection → KMS keys/rotation → RBAC/tenant/query/index → metrics. Never treat an FLE error as an excuse to grant Administrator or disable TLS.

## 16. Practice Exercises and Scenario Questions

### Exercise 1 — Is the Starter Enough for FLE?

A project adds `spring-boot-starter-data-couchbase` and `@Encrypted` on `paymentReference` without declaring `couchbase-encryption` or `CryptoManager`. The team claims data is encrypted. How do you evaluate this?

**Suggested answer:** Insufficient. You must declare a compatible `com.couchbase.client:couchbase-encryption` artifact, supply a keyring/`CryptoManager`, and wire it into Spring Data configuration. Verify raw `encrypted$paymentReference` in storage; annotations or naive round-trips alone do not prove encryption.

### Exercise 2 — Difference Between FLE and Encryption at Rest

Server enables native encryption at rest, while an app query returns plaintext `paymentReference` to a DB account holding Query Select. Is that abnormal, and what does FLE change?

**Suggested answer:** Native encryption at rest protects files stored on Server, while Server still processes clear values for authorized SQL++. Client-side FLE stores ciphertext in JSON before persistence, so the Query Service cannot read plaintext `paymentReference`. An app holding keys can still decrypt it, so API authorization remains mandatory.

### Exercise 3 — Key Length

Someone supplies 32 random bytes because the algorithm name says "AES-256". Will the standard FLE provider accept it?

**Suggested answer:** Couchbase SDK 3's default `AEAD_AES_256_CBC_HMAC_SHA512` algorithm requires **64 bytes** managing encryption and authentication components together. Supply keys matching the exact API/length; never truncate HMAC keys or swap unreviewed algorithms.

### Exercise 4 — Plaintext Data from `mutateIn`

An entity has `@Encrypted String paymentReference`. A developer calls `MutateInSpec.upsert("paymentReference", text)` for a quick single-field update. Raw JSON then contains both `paymentReference` and `encrypted$paymentReference`. What went wrong?

**Suggested answer:** Raw sub-document mutations bypass the FLE field serializer, exposing plaintext. Update the writer to use an FLE-aware path, validate raw schemas, preserve CAS/TTL, and clean up affected documents; never assume entity annotations automatically guard every SDK API.

### Exercise 5 — Can You Use `WHERE paymentReference = $value`?

An API wants to look up orders by `paymentReference`, which is encrypted as `encrypted$paymentReference`. Will binding `$value` via the Java SDK find matching rows?

**Suggested answer:** Not natively. Parameter binding prevents injection; it does not give the Query Service keys to decrypt ciphertext fields. Adjust the search contract to use IDs or approved non-sensitive fields, or design a lookup token/blind index after security review—never invent ad-hoc deterministic encryption.

### Exercise 6 — Keeping `@Encrypted(migration = FROM_UNENCRYPTED)` Forever

A service finished backfilling with 0 plaintext documents left, yet keeps migration mode indefinitely for "better compatibility". Should they?

**Suggested answer:** No. Migration mode can accept unauthenticated plaintext, weakening tamper/downgrade protections. Once all writers and backup/restore policies are aligned, turn off migration mode and test strict reads; keep migration bounded strictly to active legacy conversion windows.

### Exercise 7 — Rotating Keys by Config Change Alone

`defaultEncrypter` switches from `v1` to `v2`. With no re-encryption job, an operator deletes key `v1` right after deployment. What happens?

**Suggested answer:** Legacy documents still carry `kid=v1` and become undecryptable once `v1` is deleted. Maintain dual-key decryption during transition, move all writers to `v2`, backfill with CAS, verify zero reliance on the old key, and only then retire it per policy. Backups/DR may still require retaining keys per retention rules.

### Exercise 8 — Does Raw SQL++ `SELECT` Auto-Decrypt?

A developer runs `cluster.query("SELECT o.* ...")` and `rowsAsObject()`, seeing the `encrypted$paymentReference` envelope. They claim FLE is broken because `repository.findById` returns plaintext.

**Suggested answer:** Those are two different read paths. Raw SQL++/`JsonObject` reflects stored Server ciphertext; typed mapping with FLE-aware deserialization decrypts. Align DTOs/mappers/projections and permissions rather than treating the ciphertext envelope as corrupted data.

### Exercise 9 — Logging Leaks Data

The database stores only ciphertext, yet `Order.toString()` is logged after `repository.findById`, printing plaintext `paymentReference`. Does FLE prevent this?

**Suggested answer:** No. FLE protects stored fields in the database; after decryption, plaintext lives in process memory. Never log full entities or raw bodies; use response DTOs, redacted structured logging, and strict access/retention on audit logs.

### Exercise 10 — One KMS Key for All Tenants

An app serves 400 tenants in a shared collection using a single FLE key. Is that automatically right or wrong?

**Suggested answer:** It depends on your threat model. One key has a larger blast radius; per-tenant keys narrow exposure yet increase quotas, KMS overhead, and key-lifecycle complexity without replacing ownership checks. Weigh compliance rules, key caching, cost, tenant isolation, and backend KMS permissions.

### Exercise 11 — Transaction Writing Plaintext

A transaction enters query mode and runs `UPDATE ... SET paymentReference = $value`. Because transactions provide atomicity, the team claims the data is still protected by FLE. Is that true?

**Suggested answer:** False. Atomicity does not encrypt fields. Query-mode SQL++ runs on the Server without the client-side FLE keyring; use an encryption-aware write path, test raw storage, and verify Query DML permissions alongside tenant/metadata checks.

### Exercise 12 — Key Unavailable

During a KMS outage, a developer suggests temporarily writing the sensitive field in plaintext and flagging it to "encrypt later" to keep the service up. Should you allow this?

**Suggested answer:** Not by default. That creates an FLE bypass and hard-to-contain plaintext leaks. For mandatory encrypted fields, fail closed with bounded retries; offer a degraded mode only for features **not needing sensitive fields** after security review.

### Exercise 13 — Spring Converter Replacing Official FLE

A developer writes a global `Converter<String, String>` to encrypt every string without read/write separation or explicit registration; later `tenantId` gets encrypted too. What is the risk?

**Suggested answer:** Ambiguous native-to-native converters cause mapping bugs, double encryption, and broken SQL++ indexes/tenant filters. Prefer `@Encrypted` + `CryptoManager`; if custom conversions are truly needed, use `@ReadingConverter`/`@WritingConverter`, register them explicitly, and test all data paths.

### Exercise 14 — FIPS Compliance

Docs mention the algorithm uses FIPS-approved primitives. The team claims the whole app is FIPS 140-2 certified simply because it uses FLE. Is that accurate?

**Suggested answer:** No. Compliance requires evaluating validated cryptographic providers/modules, configurations, system boundaries, licensing, and formal evidence. Using algorithms built from approved primitives does not automatically certify a deployment.

## 17. Pre-Production GO/NO-GO Checklist

### Dependencies and Licensing

- [ ] Java SDK, Spring Data Couchbase, and encryption library match the **version matrix**; dependency lock/BOM reviewed.
- [ ] `com.couchbase.client:couchbase-encryption` is explicitly included in runtime artifacts; never assume the starter pulls it in.
- [ ] Couchbase Enterprise/licensing requirements for FLE are confirmed by the appropriate authority.
- [ ] `CryptoManager`/Keyring are wired into the **exact configuration path used by Spring Data/SDK**, with no duplicate beans/clusters bypassing mapping.
- [ ] Any custom Jackson modules or custom converters are tested on every serialization path.

### Keys and Crypto Policy

- [ ] Algorithm/encrypter provider, key length (64 bytes for the standard provider), `kid`, aliases, and default encrypter are verified.
- [ ] Key material is generated from a trusted CSPRNG and stored in a protected KMS/keyring/keystore; never hardcoded in Git/images/logs.
- [ ] Keystore passwords, KMS tokens, DB passwords, and TLS keys are **kept separate**, narrowly scoped, and audited.
- [ ] Decrypter supports legacy documents; dual-key rotation, CAS re-encryption, and retirement windows are defined.
- [ ] Key backup/restore and incident response are tested; lost keys fail closed rather than silently writing plaintext.
- [ ] If FIPS is required, validated providers/modules and compliance evidence are verified beyond algorithm names.

### Schema, SQL++, and Data Permissions

- [ ] Mandatory encrypted fields are approved by product/security; fields kept plaintext for queries/indexes are deliberately reviewed.
- [ ] Raw JSON stores only `encrypted$...` for protected fields; no coexisting plaintext field of the same name.
- [ ] Queries, sorts, indexes, analytics, and exports never assume the Server can read encrypted plaintext.
- [ ] All SDK `upsert`, `mutateIn`, SQL++ `UPDATE`, template, repository, and reactive writers are FLE-tested with zero bypasses.
- [ ] `tenantId`/ownership and collection RBAC are enforced independently; decryption never implies field access for all end users.
- [ ] Pagination, search, and reports have cost caps; no unbounded client-side decryption.

### Migration, Testing, and Operations

- [ ] Plaintext inventory, temporary `FROM_UNENCRYPTED` plan, raw validation, and migration cut-off date exist.
- [ ] Both round-trip **and raw ciphertext envelope** tests pass on an isolated non-production test cluster.
- [ ] Negative tests cover wrong/missing keys, tampered payloads, legacy plaintext, and write bypasses.
- [ ] `v1 → v2` key rotation has canary, dual decrypt, backfill, and rollback tested, verifying `kid` and TTL/CAS preservation.
- [ ] Logs, Actuator, and traces never record raw entities, key material, or decrypted plaintext; error/rate alerts are active.
- [ ] Runbooks for KMS outages, key compromise, backup/restore, and per-tenant offboarding have clear owners.
- [ ] Admin or production keys are never used in integration tests or while debugging encryption failures.

**GO:** Dependencies/licensing are verified; FLE `CryptoManager` is genuinely wired into Spring Data/SDK; raw JSON holds zero plaintext for protected fields; readers decrypt with valid keys; authorization/RBAC and key lifecycles are test-proven with operational runbooks. **NO-GO:** Missing `couchbase-encryption`, `@Encrypted` with writers bypassing encryption, plaintext appearing via `mutateIn`/SQL++ updates, keys in Git, or no plan to read legacy ciphertext after rotation.

## 18. Official Documentation for Further Study

1. [Couchbase Java SDK — Field Level Encryption concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/encryption.html) — principles, `encrypted$...` format, algorithms, keyrings, and integrity.
2. [Couchbase Java SDK — Encrypting Your Data](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html) — dependencies, `CryptoManager`, `@Encrypted`, `JsonObjectCrypto`, and migration.
3. [Couchbase — Java Couchbase Encryption library](https://github.com/couchbase/java-couchbase-encryption) — artifacts, compatibility, and configuration examples.
4. [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html) — `AbstractCouchbaseConfiguration.cryptoManager()`, repository mapping, and migration.
5. [Spring Data Couchbase — Mapping and Converters](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html) — entity mapping and converter lifecycle.
6. [Spring Data — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html) — `@ReadingConverter`/`@WritingConverter` and registration.
7. [Couchbase Server — Encryption Overview](https://docs.couchbase.com/server/current/learn/security/encryption-overview.html) — native encryption at rest vs. field encryption.
8. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html) — insert/get/replace/`JsonObject`.
9. [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html) — raw path operations needing FLE checks.
10. [Couchbase Java SDK — CAS & Concurrent Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html) — backfill/rotation preventing lost updates.
11. [Couchbase Java SDK — SQL++](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html) — parameter binding, Index Service, and query planning.
12. [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html) — transaction retries and metadata.
13. [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html) — permissions by bucket/scope/collection.
14. [Spring Boot — Couchbase Support](https://docs.spring.io/spring-boot/reference/data/nosql.html) — Boot dependencies and configuration.
15. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — environments, config trees, secret mounts.
16. [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — key management and encryption lifecycle principles.
17. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret distribution, rotation, and access control.

## Summary

**Field Level Encryption in Spring Data Couchbase** is valuable when **selected JSON fields** must be protected straight from the application tier. Using it properly requires **a compatible Java SDK + the extra `couchbase-encryption` library + a secure `CryptoManager`/keyring + `@Encrypted` or `JsonObjectCrypto` on every write path**, backed by raw-document assertions and `kid`/rotation management.

FLE reshapes **query and index design**: the Query Service does not decrypt ciphertext fields, so `WHERE paymentReference = $value` or `ORDER BY paymentReference` cannot work as on plaintext. Legacy data migrations and key rotations must preserve readability, block sub-document/SQL++ DML plaintext bypasses, and preserve CAS and TTL.

A system only meets this goal when **fields are genuinely encrypted at rest in documents**, no plaintext leaks via logs/APIs, old keys remain managed until dependencies end, and TLS/RBAC/tenant authorization continue operating independently. That lets `CouchbaseRepository`, `CouchbaseTemplate`, transactions, and reactive APIs handle sensitive data without trading operability for security.
