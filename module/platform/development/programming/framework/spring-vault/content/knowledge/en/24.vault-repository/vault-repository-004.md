# `@Secret` and Domain Class Mapping in Spring Vault Repository

## 1. What Problem Does `@Secret` Solve?

In the **SPRING_VAULT** module, Java applications access HashiCorp Vault via `VaultTemplate` to read KV secrets, use tokens issued by workload authentication, work with Transit encryption, PKI, and leased secrets. Alongside the path-based direct API, **Spring Vault Repository** offers a Spring Data-like approach: declare a **domain class (domain object)** and a repository interface, then execute `save`, `findById`, and `deleteById` without manually assembling JSON/requests every time.

The focus of this lesson is the **`org.springframework.vault.repository.mapping.Secret`** annotation, written as `@Secret`. This annotation marks an **aggregate root stored in the KV secrets engine** and defines its *keyspace* and storage mount. Combined with Spring Data's `@Id`, the framework computes the physical path of each object in Vault.

Suppose the Orders service needs to store *internal configuration* per environment:

~~~text
Vault mount: secret/                 (KV v2)
Domain:      OrdersSettings          (@Secret)
Keyspace:    orders                  (@Secret("orders"))
Identifier:  checkout-dev            (@Id)
Logical key: secret/orders/checkout-dev
KV v2 API:   secret/data/orders/checkout-dev
~~~

When reading a record, the repository converts JSON into `OrdersSettings`. When writing a record, the repository serializes the object to JSON and stores it under a key. **`@Secret` does not imply a dynamic credential or authentication mechanism:** it is mapping metadata for *KV data*. Tokens and policies still determine whether keys can be read, written, listed, or deleted.

### When should you use a Repository?

| Scenario | Suitable Choice |
| --- | --- |
| A set of KV records keyed by `id`, clear Java structure, needing CRUD | `@Secret` + `CrudRepository`. |
| Reading a single key or managing specific versions/metadata | `VaultTemplate.opsForVersionedKeyValue(...)` can be more direct and explicit. |
| Secrets changing with a database lease lifecycle | `VaultTemplate` or `SecretLeaseContainer`; **do not** treat a repository as a lease manager. |
| Transit encrypt/decrypt, PKI issuance, dynamic database users | Use the corresponding secrets engine API, **not** a `@Secret` repository. |
| Application needs complex queries, joins, multi-field search | An appropriately indexed database/engine; Vault KV **is not a SQL database**. |

Goal: map `@Secret`/`@Id`, configure CRUD, versioning, and test Vault ACLs.

## 2. Annotations Determining Paths and Identifiers

### 2.1. Which package does `@Secret` belong to?

~~~java
import org.springframework.vault.repository.mapping.Secret;
import org.springframework.data.annotation.Id;

@Secret(value = "orders", backend = "secret")
public class OrdersSettings {
    @Id
    private String id;
    private String endpoint;
}
~~~

This is a **metadata illustration**; the complete class with constructor/getters follows in the next section. Key attributes:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `@Secret.value` | Keyspace: prefix distinguishing an entity group. Empty name uses a default derived from the entity type. | `"orders"` |
| `@Secret.backend` | **Secrets engine mount path**, not an auth method name. Defaults to `"secret"`. | `"secret"` |
| `@Secret.engine` | Alias for `backend` in **Spring Vault 4.1+**. | `"secret"` |
| `@Id` | Identifier used as the key segment beneath the keyspace; Vault Repository requires a `String` ID. | `"checkout-dev"` |
| `@Version` | Numeric KV v2 version for CAS/optimistic locking updates. | `Long version` |

Prefer `@Secret(value = "orders", backend = "secret")` when writing examples that target multiple Spring Vault versions; avoid `engine` if the project is still on 3.x/4.0. `@Secret` does not mount the KV engine automatically; mounts are configured by a Vault admin.

These attributes support **SpEL**, though you should never use an unvalidated tenant ID to compute arbitrary paths or mounts.

### 2.2. ID is part of the key, not an auto-increment sequence

Repositories use keys following the convention **`keyspace/id`**. For the entity above, `save` with ID `checkout-dev` writes to logical key `orders/checkout-dev` under mount `secret/`. Spring Vault also recognizes a field named `id` by convention without an annotation; however, **placing `@Id` explicitly** prevents accidental semantic shifts during refactoring.

IDs must be stable, valid `String` values; generate/validate them in the business layer rather than expecting automatic sequences. Block `/`, `..`, control characters, and PII to prevent path injection and data exposure in audit logs. `@Id` is neither a Vault login token nor a lease ID.

> Examples in this lesson use `secret/` as the mount name and `orders/` as the keyspace. In a real Vault instance, the mount might be named `kv/` or `config/`; check with `vault secrets list` before configuring.

## 3. Designing a Mappable Java Class

A domain object does not need to extend a Vault-specific base class. Spring Vault Repository uses **`VaultConverter`** to transform POJOs into JSON fields, including nested structures. Example for configuration containing no real passwords:

~~~java
package example.orders;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "orders", backend = "secret")
public class OrdersSettings {

    @Id
    private String id;

    @Version
    private Long version;

    private String endpoint;
    private RetryPolicy retryPolicy;
    private List<String> regions = new ArrayList<>();
    private Map<String, String> labels = Map.of();

    protected OrdersSettings() {
        // Constructor for object mapper.
    }

    public OrdersSettings(String id, String endpoint, RetryPolicy retryPolicy) {
        this.id = id;
        this.endpoint = endpoint;
        this.retryPolicy = retryPolicy;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getEndpoint() { return endpoint; }
    public RetryPolicy getRetryPolicy() { return retryPolicy; }
    public List<String> getRegions() { return regions; }
    public Map<String, String> getLabels() { return labels; }
    public void setEndpoint(String endpoint) { this.endpoint = endpoint; }
    public void setRetryPolicy(RetryPolicy policy) { this.retryPolicy = policy; }
    public void setRegions(List<String> regions) { this.regions = regions; }
    public void setLabels(Map<String, String> labels) { this.labels = labels; }

    public static class RetryPolicy {
        private int attempts;
        private long backoffMillis;

        protected RetryPolicy() { }
        public RetryPolicy(int attempts, long backoffMillis) {
            this.attempts = attempts;
            this.backoffMillis = backoffMillis;
        }
        public int getAttempts() { return attempts; }
        public long getBackoffMillis() { return backoffMillis; }
    }
}
~~~

Modify only authorized business fields; Spring Vault manages the version, so do not increment `version` manually before `save`.

### Common data design pitfalls

- **Constructors:** ensure the mapper can instantiate the object; test records, final fields, and polymorphism thoroughly.
- **Logs:** never generate a `toString()` or debug dump that exposes secrets.
- **Data types:** write custom converters for complex types; Vault Repository is not JPA.

## 4. From Domain Object to Vault JSON

Suppose the application saves `OrdersSettings("checkout-dev", "https://orders.dev.example", new RetryPolicy(3, 250))`. The logical JSON body of the secret may resemble:

~~~json
{
  "_class": "example.orders.OrdersSettings",
  "endpoint": "https://orders.dev.example",
  "retryPolicy": {
    "attempts": 3,
    "backoffMillis": 250
  },
  "regions": ["ap-southeast-1"],
  "labels": {
    "owner": "orders-team"
  }
}
~~~

This is illustrative JSON. The mapper may write `_class` at the root or for abstract nested types; field order and metadata depend on converters. Because ID and version have dedicated roles, **do not assume JSON always contains `id` or `version`**.

| Property Type | Typical JSON Shape | What to Check |
| --- | --- | --- |
| `String`, `int`, `boolean` | Scalar string/number/boolean | Formatting and deserialized types. |
| Nested POJO `RetryPolicy` | JSON object `retryPolicy` | Constructor and nested conversion. |
| `List<String>` | JSON array | Element ordering and null values. |
| `Map<String,String>` | JSON object | Expected key/value types. |
| Custom complex types | May require `VaultCustomConversions` | Avoid accidentally serializing internal state or secrets. |
| Interface/abstract types | May include `_class` type hint | Control polymorphic types and package renames during refactoring. |

### Do not treat `save` as a PATCH operation

An important behavior: **saving an entity to Vault can replace the entire contents of the key**, rather than updating only a few fields while preserving old data. Suppose existing data contains `endpoint`, `apiKey`, and `region`, while the Java class only maps `endpoint`; calling `save` can erase the two unmapped fields.

Example:

~~~text
Initially at secret/orders/checkout-dev:
  endpoint = https://...
  region   = asia
  legacy   = "value written by another system"

Java maps only endpoint and calls repository.save(entity).

Possible result:
  endpoint = https://...
  (region and legacy have vanished from the new record)
~~~

Assign a clear data writer owner and test schema migrations. `@Version` detects conflicts, but it cannot rescue fields absent from the DTO.

### `VaultConverter` and `VaultCustomConversions`

`VaultConverter` converts between `SecretDocument` and POJOs; `VaultCustomConversions` registers property-level or document-level converters. Test round-trip read/write conversion in both directions.

Never hardcode decryption keys inside converters; Transit has its own policies.

## 5. Enabling Vault Repository and Practicing CRUD

### 5.1. Dependencies and configuration

Vault repositories use **Spring Data Commons** and **Spring Data KeyValue** alongside Spring Vault core. With Maven, select compatible Spring Vault/Spring Data versions (preferring the application's dependency management/BOM) and declare the required dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

`spring-data-commons` normally arrives via Spring Data KeyValue dependencies; avoid mixing incompatible major versions. The snippet above assumes a parent/BOM provides versions; in a plain Maven project without a BOM, declare versions explicitly.

~~~java
package example.orders;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(basePackageClasses = OrdersSettingsRepository.class)
public class OrdersRepositoryConfiguration {
    // VaultTemplate is configured as a bean in shared Vault configuration.
}
~~~

`VaultTemplate` requires an HTTPS endpoint, trusted CA, `SessionManager` or workload-appropriate `ClientAuthentication`, and a token with only the necessary permissions. **`@EnableVaultRepositories` activates the repository factory**; it does not replace authentication configuration. If the application defines multiple `VaultTemplate` beans, intentionally select the bean used by repositories and verify its namespace/mount.

### 5.2. Repository interface

~~~java
package example.orders;

import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface OrdersSettingsRepository
        extends CrudRepository<OrdersSettings, String> {

    List<OrdersSettings> findByIdStartsWith(String prefix);
}
~~~

`save`, `findById`, `existsById`, `findAll`, `count`, and `deleteById` are inherited from `CrudRepository`. `findByIdStartsWith` is derived **on the ID field**, sparing manual HTTP requests; however, do not infer that repositories support searching across arbitrary object fields.

### 5.3. Usage from a service

~~~java
package example.orders;

import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class OrdersSettingsService {

    private final OrdersSettingsRepository repository;

    public OrdersSettingsService(OrdersSettingsRepository repository) {
        this.repository = repository;
    }

    public OrdersSettings createDemo() {
        OrdersSettings entity = new OrdersSettings(
            "checkout-dev",
            "https://orders.dev.example",
            new OrdersSettings.RetryPolicy(3, 250));
        return repository.save(entity);
    }

    public Optional<OrdersSettings> find(String id) {
        return repository.findById(id);
    }

    public void remove(String id) {
        repository.deleteById(id);
    }
}
~~~

This example is solely for practice on a test Vault. Never place demo data creation in production startup logic, because `save` can overwrite live keys. Before calling `remove`, authenticate and authorize the **business caller**: just because the service's Vault token has delete rights does not mean every HTTP user of the service should be allowed to delete.

## 6. KV v1, KV v2, and Optimistic Locking

Spring Vault Repository runs on the **KV secrets engine**. Starting from Spring Vault 2.4, repositories also support KV v2 and detect the engine version at runtime; this affects ACLs, versioning, and delete semantics.

| Aspect | KV v1 | KV v2 |
| --- | --- | --- |
| API path | `secret/orders/checkout-dev` | `secret/data/orders/checkout-dev` |
| Versioning | No KV v2-style history/CAS | Has versions, metadata, CAS. |
| `@Version` optimistic locking | Does not use KV v2 CAS | Uses numeric version field to guard concurrent writes. |
| Deletion via `CrudRepository.delete(...)` | Deletes the KV v1 key | Typically **soft-deletes** the version rather than destroying all versions. |
| Listing keyspace | Lists under the data path | Lists via `secret/metadata/orders`. |

**Do not add `data/` into `@Secret.value`.** The repository detects KV v2 and adjusts the API path during interaction. With `@Secret(value="orders", backend="secret")` and ID `checkout-dev`, the keyspace remains `orders`, not `data/orders`.

### 6.1. Optimistic locking with `@Version`

`@Version` from `org.springframework.data.annotation.Version` in `OrdersSettings` tells Spring Vault which version was read. On KV v2, during `save`, the repository sends that version in **CAS** (check-and-set). Vault accepts the write only if the current version matches.

~~~text
Repo A reads checkout-dev at version N
Repo B reads checkout-dev at version N
Repo A modifies endpoint and saves -> version N+1
Repo B modifies retryPolicy and saves with version N
                                  |
                                  +--> OptimisticLockingFailureException
~~~

The application should not catch every `OptimisticLockingFailureException` and blindly overwrite with B's version. Instead: re-read the latest version, evaluate business intent, merge valid fields, and perform a **bounded** retry. `@Version` is only effective with KV v2 and sufficient read/write permissions; the version field must be a numeric type such as `int` or `long` (and matching wrapper types where supported by the API).

### 6.2. Revision history is not a database transaction

When you need to read prior KV v2 versions, Spring Vault supports `RevisionRepository<T, String, Integer>`:

~~~java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.history.RevisionRepository;

public interface OrdersRevisionRepository
        extends CrudRepository<OrdersSettings, String>,
                RevisionRepository<OrdersSettings, String, Integer> {
}
~~~

Retrieve revisions with `findRevisions(id)` or its paged overloads. This represents **the history of a single key**, not a multi-key ACID transaction. Versions that were **destroyed** or fall outside policy may no longer be readable. `CrudRepository.delete(...)` on KV v2 is not equivalent to `destroy` for all historical versions; permanent removal requires separate APIs and policies.

## 7. Vault Repository Queries Are Limited

The KV engine has no tables, SQL indexes, full-text search, or joins. Vault Repository query derivation only supports **predicates based on the ID property**. Example:

~~~java
public interface OrdersSettingsRepository
        extends CrudRepository<OrdersSettings, String> {

    List<OrdersSettings> findByIdStartsWith(String prefix);
    List<OrdersSettings> findByIdBetween(String from, String to);
}
~~~

A method like `findByEndpoint(String endpoint)` is **not** a supported way to query `endpoint` contents as in JPA. If you need lookups by endpoint, team, or status, design keys around lookup requirements (within safe bounds), or use a dedicated storage/query engine.

### How queries actually execute

~~~mermaid
flowchart TD
    A["Repository.findByIdStartsWith('checkout-')"] --> B["LIST orders/ keyspace"]
    B --> C["Filter IDs by predicate"]
    C --> D["Apply sorting/paging per implementation"]
    D --> E["READ matching secrets"]
    E --> F["VaultConverter -> OrdersSettings"]
~~~

Vault key listing typically returns only **names**. Repositories may filter IDs and fetch each entry individually, while sorting/paging can require listing every key and reading extra entries to sort accurately. Consequently:

- `findAll`, `count`, prefix searches, and pagination should not be treated as O(1) indexed queries.
- A token allowed to **read one key** does not automatically have permission to **list the entire keyspace**; `findById` may succeed while `findAll` returns 403.
- Key lists themselves can leak information. Do not grant broad `list` access merely for debugging convenience.
- For thousands/millions of keys or rich business sorting/filtering, a Vault KV repository is not an efficient data store.

In multi-tenant setups, a `tenant-x` prefix inside the ID **is not an authorization boundary**. Vault ACLs must isolate paths/mounts per tenant or workload rather than relying on services to filter IDs accurately everywhere.

## 8. Vault ACLs and Actual Server-Side Paths

`@Secret` only computes the storage path; Vault policies govern what a token can do there. For the KV v2 example on mount `secret/`, a policy for **lab CRUD in the orders keyspace** can be written as:

~~~hcl
path "secret/data/orders/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# Only to enable LIST/COUNT/FIND_ALL operations in this keyspace:
path "secret/metadata/orders" {
  capabilities = ["list"]
}

path "secret/metadata/orders/*" {
  capabilities = ["list", "read"]
}
~~~

Applying it:

~~~bash
# Run only with an administrative identity in a test environment.
vault policy write orders-repository orders-repository.hcl
vault token capabilities secret/data/orders/checkout-dev
~~~

In production, separate **read-only** and **writer** roles. A service needing only a specific key can use a tighter policy on `secret/data/orders/checkout-dev` with `read`, omitting `list` and `delete` unless required. Note that `metadata` and `data` are **two distinct KV v2 paths**, so a policy on `secret/data/orders/*` does not automatically grant `list` on `secret/metadata/orders`.

**Mount discovery:** Vault Repositories need to determine the engine mount/version via `sys/internal/ui/mounts/...`. If the application fails to detect the mount, check audit logs, 403 responses, access policies on this endpoint, and Vault configuration; do not assume every 403 is a key-read failure. Never grant broad `sys/*` access just to silence mount-discovery errors.

### Protecting credentials and sensitive data

Examples in this guide contain no real passwords. If an entity stores passwords or API keys, ensure: trusted TLS/CA; least-privilege workload tokens; no logging of `VaultResponse`/entities; no secret values in metrics, exceptions, snapshot tests, or HTTP responses; and TTL/rotation management tailored to the secret type.

The **`_class` type hint** can reveal package/class names and is a schema detail to watch when refactoring packages. Never accept untrusted user payloads to specify arbitrary classes in converters; strictly control data sources and mapping behavior.

## 9. Distinguishing Repositories from `VaultTemplate` and Other APIs

Three common approaches in Spring Vault:

| API | Unit of Operation | When to Prefer |
| --- | --- | --- |
| `CrudRepository<OrdersSettings,String>` | Entity by ID, KV keyspace | Storing/reading many same-type objects with CRUD. |
| `VaultTemplate.opsForKeyValue(...)` | Path + map/object in KV v1/v2 | Direct interaction, choosing backend version, or returning raw data maps. |
| `VaultTemplate.opsForVersionedKeyValue(...)` | KV v2 path, version, and metadata | Needing CAS, specific version reads, metadata, and explicit KV v2 semantics. |
| `SecretLeaseContainer` | Leased dynamic secrets | Continuous renewal/rotation of database credentials. |
| Transit/PKI operations | Crypto requests, certificate issuance | Not entity storage via `@Secret`. |

Example reading the same key using KV v2 operations:

~~~java
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

public class DirectKvReader {
    private final VaultOperations vault;

    public DirectKvReader(VaultOperations vault) {
        this.vault = vault;
    }

    public Versioned<Map<String, Object>> read(String id) {
        // Validate id with an allowlist before concatenating into the path.
        if (!id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid id");
        }
        return vault.opsForVersionedKeyValue("secret")
            .get("orders/" + id);
    }
}
~~~

Repositories and direct KV operations can share a mount/keyspace, yet **two different serializers/DTOs should never write to the same key**: whole-object saves can erase unmapped fields. Designate a single write owner and document a clear JSON contract if other systems read the key.

In the reactive model, `ReactiveVaultTemplate` provides reactive KV APIs and `ReactiveSessionManager`; the `CrudRepository` interface here follows the **synchronous imperative model** and does not automatically become a `ReactiveCrudRepository`. WebFlux applications must not call blocking repositories directly on the event loop. When end-to-end reactivity is needed, prefer `ReactiveVaultTemplate` APIs or isolate blocking calls onto a bounded worker scheduler.

## 10. Testing Mapping, CRUD, Versioning, and Security

### 10.1. Preparing a test Vault

In an isolated lab environment (dev Vault or securely configured Testcontainers), mount KV v2:

~~~bash
# Enable only if secret/ is not mounted yet.
vault secrets enable -path=secret -version=2 kv

# Inspect the key written by repo.save after running the app.
vault kv get -mount=secret orders/checkout-dev

# Test environment only; soft-delete the current version:
vault kv delete -mount=secret orders/checkout-dev
~~~

Run `get`/`delete` **after** the application writes the test record. Use a dedicated workload token, not root, when testing permissions.

### 10.2. Basic CRUD integration test

JUnit example running with a Spring test context that configures `OrdersSettingsRepository`, `VaultTemplate`, mount, and policies:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrdersSettingsRepositoryIT {

    @Autowired OrdersSettingsRepository repository;

    @Test
    void saveFindAndDeleteMappedObject() {
        String id = "checkout-test";
        OrdersSettings settings = new OrdersSettings(
            id, "https://orders.test.example",
            new OrdersSettings.RetryPolicy(2, 100));

        try {
            OrdersSettings saved = repository.save(settings);
            assertEquals(id, saved.getId());

            OrdersSettings loaded = repository.findById(id).orElseThrow();
            assertEquals("https://orders.test.example", loaded.getEndpoint());
            assertEquals(2, loaded.getRetryPolicy().getAttempts());
        } finally {
            repository.deleteById(id);
        }
    }
}
~~~

This test template assumes the test class is in the right package and entity/config classes are scanned. Use unique IDs for parallel test runs; never delete keys in shared environments. If a test fails during `save`, `deleteById` in `finally` may also hit permission or missing-key issues; perform cleanup via a separate test-admin identity.

### 10.3. Verification matrix

| Code | Test Case | Expected Result |
| --- | --- | --- |
| MAP-01 | Class with `@Secret("orders")` and `@Id String` | ID `checkout-dev` maps to key `orders/checkout-dev`. |
| MAP-02 | Nested POJO, list, and map | Readback restores exact values after `save`. |
| MAP-03 | Read JSON via CLI after `save` | Verify fields, `_class`, and absence of unintended sensitive fields. |
| KV-01 | Repo with KV v2 | Interacts with `data/` and `metadata/` APIs matching engine version. |
| CAS-01 | Two reads of same version, both modify and save | Second save throws `OptimisticLockingFailureException`. |
| QUERY-01 | `findByIdStartsWith("checkout-")` | Returns only matching IDs and mapped entities. |
| QUERY-02 | `findAll()` with token lacking `list` | Explicit permission error; no privilege escalation. |
| ACL-01 | Token with `read` only on a single key | Reading that key PASSES; save/delete on other keys DENIED 403. |
| DELETE-01 | Repo delete on KV v2 | Current version is soft-deleted; not confused with destroying all versions. |
| SCHEMA-01 | Java DTO omits a legacy field and saves | Detects dropped unmapped field and blocks incompatible schema rollout. |
| ID-01 | ID containing slash/`..`/unusual characters | Validation rejects it before touching the Vault API. |

Beyond CRUD tests, measure HTTP request counts during `findAll`, pagination, and sorting so a simple "list lookup" does not turn into hundreds or thousands of Vault requests. Integration tests should use dummy secrets, revoke tokens afterward where appropriate, and never commit logs containing real values.

## 11. Common Pitfalls, Checklist, and Self-Assessment

### Common pitfalls

| Symptom | Common Cause | Investigation Step |
| --- | --- | --- |
| Repository bean not created | Missing `@EnableVaultRepositories`, Spring Data dependency, or package scan | Check dependencies/BOM, component scan, and `VaultTemplate` bean. |
| `findById` returns empty | Wrong `backend`, keyspace, ID, or soft-deleted KV v2 version | Verify mount/key using Vault CLI and an authorized token. |
| `findById` PASSES but `findAll` returns 403 | Missing `list` capability on KV v2 metadata path | Inspect `secret/metadata/orders`. |
| `save` returns 403 | Token lacks `create`/`update` on KV v2 data path | Inspect auth role, policy, and target path. |
| Mount/version discovery error | Unauthorized access to `sys/internal/ui/mounts/...` or invalid mount | Inspect audit logs and mount configuration. |
| `OptimisticLockingFailureException` | Stale version, CAS mismatch | Re-read latest version, merge, and retry with a bound. |
| Fields disappear after `save` | Mapper writes full JSON, DTO lacks legacy fields | Manage schema/versioning and converters; avoid implicit patching. |
| Query by `endpoint` fails | Vault query derivation only filters ID predicates | Redesign keys/indexes or use another database. |
| Old versions still visible after delete | KV v2 delete does not destroy history | Distinguish soft-delete from destroy via dedicated APIs. |

### Implementation checklist

- [ ] `@Secret` imported from the right package; `value` is keyspace, `backend` is mount; never confuse `data/` with keyspace name.
- [ ] `@Id` uses `String`, never accepts unvalidated user paths, and IDs contain no PII.
- [ ] Domain object maps nested objects/lists/maps cleanly; check `_class` and converters during refactors.
- [ ] Schema evolution strategy exists since `save` can overwrite the entire key's JSON.
- [ ] `@Version`/CAS is used when multiple writers update the same KV v2 key; conflicts are handled explicitly.
- [ ] Workload Vault token has scoped permissions on `data`, `metadata`, and mount-discovery endpoints; no root token.
- [ ] Distinguish `delete` vs. `destroy` in KV v2; enforce history and retention per policy.
- [ ] Never use repositories in place of lease lifecycles, Transit, PKI, or query databases.
- [ ] Tests cover CRUD, mapping round-trips, ID queries, 403s, soft-delete, and concurrency.
- [ ] Secret values, tokens, and raw payloads never appear in logs, metrics, or HTTP responses.

### Self-assessment questions

1. What key do `@Secret(value = "orders", backend = "secret")` and `@Id String id` produce when the ID is `checkout-dev`?
2. What is the difference between logical key `secret/orders/checkout-dev` and API path `secret/data/orders/checkout-dev`?
3. Why does a class annotated solely with `@Secret` still require Vault token, policy, and `VaultTemplate` configuration?
4. Why can repository `save` erase a `legacy` field written to the same key by another system?
5. Is `findByEndpoint(...)` equivalent to a JPA query? Why or why not?
6. When two sessions modify KV v2 concurrently, how does `@Version` help detect conflicts?
7. Why can `findById` succeed while `findAll` fails with 403?
8. Does KV v2 `delete` make all versions vanish permanently? When is a different API needed?
9. When rotating database credentials or PKI certificates are needed, why is a `@Secret` repository the wrong tool?

## Official Documentation

- [Spring Vault — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
- [Spring Vault API — `@Secret`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html)
- [Spring Vault — KV v1 and KV v2 operations](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Data Commons — Repository interfaces](https://docs.spring.io/spring-data/commons/reference/repositories.html)
- [HashiCorp Vault — KV v2 secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)

**Conclusion:** `@Secret` turns a POJO into an entity with a well-defined keyspace/mount; `@Id String` selects the key, and `VaultConverter` handles JSON serialization. Repositories streamline CRUD on Vault KV while remaining bound by ID-only queries, KV v2 semantics, and Vault ACLs. Combine validation, versioning, schema discipline, and integration tests to avoid overwrites or sensitive data leaks.
