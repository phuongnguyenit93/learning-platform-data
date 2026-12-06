# Spring Data Dependencies When Using Repositories

In **SPRING_VAULT**, the most common way to access HashiCorp Vault is calling `VaultTemplate` to read KV secrets, authenticate by workload identity, and handle tokens/leases; Transit encryption and PKI operations also have their own domain APIs. When you need to store multiple structured objects under the **KV secrets engine**, Spring Vault also supports the **Spring Data repository** model: define an entity and a `CrudRepository` interface, and Spring generates the Vault read/write implementation.

**Chapter:** Versions and Dependencies. This lesson answers **when to add Spring Data, which artifacts must be added, and how they affect the way the application stores secrets**. Examples use KV v2, optimistic locking versions, and least-privilege permissions.

Upon completion, you will be able to:

- Distinguish plain `VaultTemplate` from `Vault repository`, Spring Cloud Vault Config Data, and other Spring Data repository types.
- Select compatible `spring-data-keyvalue`, `spring-data-commons`, and a Spring Data BOM aligned with `spring-vault-core`.
- Configure `@EnableVaultRepositories`, `@Secret`, `@Id`, `@Version`, and repository interfaces.
- Understand keyspaces, JSON mapping, ID-only query limitations, paging/sorting, and KV v2 CAS.
- Verify policies, mount discovery, runtime dependencies, mapping errors, and real integration tests.

> **Reference baseline: 2026-11-25.** Examples target **Spring Vault 4.1.2**, Java 17+, and a compatible Spring Framework 7.0 line; the Spring Vault 4.1 repository documentation uses **Spring Data release train 2026.0.0** as its BOM example. In projects with Spring Boot, prefer the Boot BOM to keep Spring Framework, Spring Data, JSON, and HTTP clients aligned. Always cross-check actual resolved versions via the dependency tree before release.

## 1. What Is a Vault Repository Used For?

With `VaultTemplate`, your code explicitly picks the mount and secret path:

```java
VaultResponse response = vaultOperations
    .opsForKeyValue("secret", KeyValueBackend.KV_2)
    .get("orders/config");
```

With a repository, your code defines **an entity stored as a secret** and Spring Data provides familiar operations:

```java
OrderConfigSecret settings = repository.findById("orders")
    .orElseThrow();

settings.setRetryLimit(5);
repository.save(settings);
```

These illustrative snippets assume `vaultOperations`, `repository`, and imports are already wired in the Spring context. The critical difference is that **repositories operate on the key/value secrets engine**—they do not turn Vault into an indexed SQL/NoSQL database with arbitrary field queries.

| Concern | `VaultTemplate` / `VaultOperations` | Spring Data Vault Repository |
| --- | --- | --- |
| Primary dependencies | `spring-vault-core` | `spring-vault-core` **plus** Spring Data Commons/KeyValue |
| Secret path | Code specifies mount and path | `@Secret` + `@Id` form keyspace/path |
| Mapping | `VaultResponse`, `Map`, DTO | `VaultConverter` and Spring Data mapping metadata |
| CRUD | Explicit `get`/`put`/`delete` calls | `save`, `findById`, `existsById`, `deleteById` |
| Querying | Manual KV list/read calls if needed | Query derivation **restricted to ID**; sorting/paging has client-side cost |
| KV v2 versions | `opsForVersionedKeyValue` | `@Version` uses CAS; `RevisionRepository` reads revisions |
| Transit, PKI, tokens, leases | Dedicated domain APIs | **Not the purpose** of KV repositories |
| Reactive | Has `ReactiveVaultTemplate` | Vault repository docs focus on **synchronous** interfaces; do not assume `ReactiveCrudRepository` is supported |

**Practical decision:** if an application only needs a few configuration secrets or calls Transit/PKI, `VaultTemplate` is usually simpler. Repositories fit when many KV objects share a stable schema and the team wants a uniform Spring Data aggregate/CRUD programming model.

## 2. Which Dependencies Are Required?

`@EnableVaultRepositories`, `@Secret`, and Vault-specific mapping/adapter classes **are already included in `spring-vault-core`**. However, the repository contracts, mapping metadata, and KeyValue infrastructure live in **Spring Data**; official docs require both:

| Artifact | Contents | When Required? |
| --- | --- | --- |
| `org.springframework.vault:spring-vault-core` | `VaultTemplate`, repository adapters, `@Secret`, `@EnableVaultRepositories`, `VaultConverter` | **Required** |
| `org.springframework.data:spring-data-keyvalue` | `KeyValueTemplate`, KeyValue repository factory, query derivation, and base mapping | **Required** when enabling Vault repositories |
| `org.springframework.data:spring-data-commons` | `CrudRepository`, `@Id`, `@Version`, `Pageable`, `RevisionRepository` | **Required on classpath**, usually pulled in transitively by `spring-data-keyvalue` |
| `tools.jackson.core:jackson-databind` on Framework 7 / Vault 4.x stack | Serializes/deserializes Vault JSON | Compatible mapper required; may already be supplied by app starter/BOM |
| Compatible HTTP client, TLS, `SessionManager` | Vault connectivity and token management | Runtime infrastructure must be configured even though repositories do not expose it directly |
| `spring-cloud-starter-vault-config` | Integrates Vault into Spring Environment / Config Data | **Optional**; not a mandatory dependency for Vault repositories |
| `spring-data-jpa`, `spring-data-redis`, `spring-data-mongodb` | Repositories for other data stores | **Not needed** just because you use Vault repositories |

**Do not look for a separate `spring-vault-repository` JAR:** repository support is already inside Core, while Spring Data dependencies may be marked optional; thus declaring Core alone will not create repository beans. If you only want plain KV operations via `VaultTemplate`, you **do not need Spring Data at all**.

### 2.1. Maven with Spring Boot Parent/BOM

Example for a project **already using the Spring Boot 4.1.3 parent** and Java 17:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
              https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.1.3</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>orders-vault-repository</artifactId>
  <version>1.0.0</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.vault</groupId>
      <artifactId>spring-vault-core</artifactId>
      <version>4.1.2</version>
    </dependency>
    <dependency>
      <groupId>org.springframework.data</groupId>
      <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
    <dependency>
      <groupId>tools.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
    </dependency>
  </dependencies>
</project>
```

`spring-data-commons` is normally pulled in transitively by `spring-data-keyvalue`; **verify it** after any `exclude` or override. Jackson 3 in this example is version-managed by Boot 4; without a Boot parent/BOM, declaring it without `<version>` fails to resolve. This POM illustrates dependencies only—it does not yet create a `VaultTemplate` bean or configure Vault auth/TLS.

**Do not tack on an arbitrary Spring Data BOM** if Boot already manages the matching Spring Data train: two BOMs from different generations can skew `spring-data-keyvalue` and `spring-data-commons`. When a specific patch is needed, upgrade the full release train and test.

### 2.2. Plain Spring Framework with Maven: Importing the Spring Data BOM

When a project has no Spring Boot BOM, import the Spring Data BOM as illustrated in the Vault 4.1 repository documentation:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.data</groupId>
      <artifactId>spring-data-bom</artifactId>
      <version>2026.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
    <version>4.1.2</version>
  </dependency>
  <dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
  </dependency>
</dependencies>
```

**This covers only Spring Data and Core management**, not a complete standalone POM: Spring Framework 7, the JSON mapper, HTTP transport, and build plugins still must be managed consistently. Verify the exact release train when changing versions. The Spring Data BOM does not add `spring-data-keyvalue` to the classpath unless you declare the dependency.

### 2.3. Gradle Kotlin DSL

Example using Gradle's native BOM to avoid picking individual Spring Data versions manually:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:4.1.3"))
    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    implementation("org.springframework.data:spring-data-keyvalue")
    implementation("tools.jackson.core:jackson-databind")

    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

Here Gradle's `platform(...)` only imports Boot's dependency constraints; it **does not automatically boot a Spring Boot application**. If your project already uses the `org.springframework.boot` plugin or `io.spring.dependency-management`, keep BOM management uniform and check actual resolved versions.

Sources: [Spring Vault – Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html), [Spring Data – Dependencies](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/dependencies.html).

## 3. From `VaultTemplate` to Vault Repository: How the Layers Work

```text
Business service
   │
   └── OrderConfigRepository extends CrudRepository
            │  (Spring Data Commons)
            ▼
      VaultRepositoryFactory
            │  (Spring Data KeyValue)
            ▼
      VaultKeyValueTemplate
            ▼
      VaultKeyValueAdapter + VaultConverter
            │  entity ↔ SecretDocument ↔ JSON/Map
            ▼
      VaultOperations / VaultTemplate
            │  keyspace/id, KV mount/version
            ▼
      HTTPS → Vault Server: KV v1/v2
            ▲
       Vault token + ACL policy
```

| Class / Annotation | Layer | Responsibility |
| --- | --- | --- |
| `CrudRepository`, `RevisionRepository`, `@Id`, `@Version` | Spring Data Commons | Repository contracts, IDs, revisions, and optimistic locking |
| `KeyValueTemplate`, KeyValue repository support | Spring Data KeyValue | Repository infrastructure for key/value stores |
| `@Secret`, `VaultRepositoryFactory`, `VaultKeyValueTemplate` | Spring Vault Core | Defines mount/keyspace and connects Spring Data to Vault |
| `VaultConverter`, `SecretDocument`, `VaultMappingContext` | Spring Vault Core + Spring Data | Maps Java data to/from secret documents |
| `VaultTemplate`, `SessionManager` | Spring Vault Core | Vault HTTP communication and workload token handling |
| Vault auth mount/policy and KV v1/v2 | Vault Server | Authentication, authorization, versioning, and secret storage |

`VaultKeyValueTemplate` **is distinct from `VaultTemplate`**: the former is the Spring Data KeyValue adapter; the latter is the general Vault access API. When you see a missing `vaultKeyValueTemplate` bean error, inspect repository configuration and `spring-data-keyvalue` rather than assuming an HTTP client is missing.

## 4. Entities, Keyspaces, and Repository Interfaces

### 4.1. Defining an Entity Against a Specific KV Mount

Suppose service `orders-api` needs to store per-tenant settings. Each object uses identifier `id` and maps to a document under keyspace `order-settings` at KV mount `secret`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "order-settings", backend = "secret")
public class OrderSettings {
    @Id
    private String id;

    @Version
    private Long version;

    private String apiBaseUrl;
    private Integer retryLimit;

    public OrderSettings() {
    }

    public OrderSettings(String id, String apiBaseUrl, Integer retryLimit) {
        this.id = id;
        this.apiBaseUrl = apiBaseUrl;
        this.retryLimit = retryLimit;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public String getApiBaseUrl() { return apiBaseUrl; }
    public void setApiBaseUrl(String apiBaseUrl) { this.apiBaseUrl = apiBaseUrl; }

    public Integer getRetryLimit() { return retryLimit; }
    public void setRetryLimit(Integer retryLimit) { this.retryLimit = retryLimit; }
}
```

**Metadata semantics:**

- `@Secret(value = "order-settings")` defines the **keyspace**; `backend = "secret"` specifies the **KV secrets engine mount**, not a full HTTP path.
- `@Id` requires a **`String`** identifier. With `id = "tenant-a"`, the logical key is `order-settings/tenant-a` under mount `secret`.
- `@Version Long version` enables optimistic locking when the mount is KV v2. The version belongs to KV metadata; do not assign an arbitrary version manually when creating a new secret.
- Starting in 4.1, `@Secret` adds an `engine` attribute as an alias for `backend`; this example keeps `backend` for compatibility with existing code.

**Never assemble `secret/data/order-settings/tenant-a` manually inside `id`:** the Spring Vault adapter routes by mount and detected version. Identifiers coming from user input must be constrained in characters, length, slashes, and suspicious segments; never let an ID turn into an arbitrary path.

### 4.2. Repository Interface and Scanning Setup

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface OrderSettingsRepository
        extends CrudRepository<OrderSettings, String> {

    List<OrderSettings> findByIdStartsWith(String prefix);
}
```

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration(proxyBeanMethods = false)
@EnableVaultRepositories(basePackageClasses = OrderSettingsRepository.class)
class VaultRepositoryConfig {
    // Must provide a VaultTemplate bean named "vaultTemplate" from infrastructure setup
    // along with an appropriate session manager / VaultEndpoint / TLS.
}
```

`@EnableVaultRepositories` selects packages containing repositories for Spring to proxy. In applications with multiple repository types, **do not scan overly broad packages** expecting Spring to sort every interface cleanly. Use `basePackageClasses`/`basePackages` explicitly; if multiple `VaultTemplate` beans exist, inspect `vaultTemplateRef`/`keyValueTemplateRef` in the Javadoc.

**Hidden prerequisite this snippet cannot skip:** the application must provide a `VaultTemplate` bean (named `vaultTemplate` by default). Adding dependencies and annotations alone does not create the endpoint, TLS, workload authentication, Vault role, or policies. Configure `VaultTemplate` manually or via the appropriate Spring Boot / Spring Cloud infrastructure.

### 4.3. Practical CRUD

```java
import java.util.Optional;

public final class OrderSettingsService {
    private final OrderSettingsRepository repository;

    public OrderSettingsService(OrderSettingsRepository repository) {
        this.repository = repository;
    }

    public OrderSettings createOrUpdate(String tenantId, String url, int retries) {
        OrderSettings value = repository.findById(tenantId)
            .orElseGet(() -> new OrderSettings(tenantId, url, retries));

        value.setApiBaseUrl(url);
        value.setRetryLimit(retries);
        return repository.save(value);
    }

    public Optional<OrderSettings> find(String tenantId) {
        return repository.findById(tenantId);
    }

    public void delete(String tenantId) {
        repository.deleteById(tenantId);
    }
}
```

This illustrates CRUD, yet **it is not a race-free upsert if concurrent threads create the same key**. With KV v2, `@Version` enforces CAS on updates, whereas two concurrent requests creating the same ID can race; test contention or design creation intentionally. Validate `tenantId`, URL, and retry limits before calling the repository, and never log entities carrying plaintext secrets.

## 5. Repositories Do Not Have a Database Query Engine

HashiCorp Vault KV has no SQL indexes or field-level search engine. Vault repository query derivation supports predicates only on **ID**. Valid examples:

```java
List<OrderSettings> findByIdStartsWith(String prefix);
List<OrderSettings> findByIdBetween(String from, String to);
```

Example **you should not expect Vault to execute as a field query**:

```java
// Not a field-indexed query executed by Vault.
List<OrderSettings> findByRetryLimitGreaterThan(int limit);
```

Methods such as `count()`, `findAll()`, ID queries, and sorting/paging may **list** keys and/or **fetch** multiple secrets; filtering, pagination, and sorting happen client-side. Consequently, cost scales with **the number of secrets in the keyspace**, not via a server-side index.

| Feature | Supported per Docs | Limitation |
| --- | --- | --- |
| `findById(String)` | Yes | Reads one specific path; depends on `read` capability |
| `findByIdStartsWith(...)`, `findByIdRegex(...)` | Yes, on `@Id` | Requires listing IDs/paths; not a search index |
| `findByRetryLimitGreaterThan(...)` | **Not** a supported Vault repository predicate | Vault KV does not index this field |
| `count()`, `findAll()` | Yes | Requires `list` capability and can generate many requests |
| Sorting / paging | Yes at the Spring Data layer | Executed client-side; no server-side `ORDER BY` in Vault |
| `@Version` | Yes with KV v2 | Uses KV CAS; not a multi-document transaction |

Since Spring Data 3.x, `PagingAndSortingRepository` **no longer extends `CrudRepository`**. If you want both CRUD and paging/sorting, extend both:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface PageableOrderSettingsRepository
    extends CrudRepository<OrderSettings, String>,
            PagingAndSortingRepository<OrderSettings, String> {
}
```

Assess data volume carefully. Repositories fit small keyspaces or ID-driven lookups; if you need field searches, joins, continuous filtering, or paging over large datasets, use a dedicated datastore and keep only that datastore's credentials/secrets in Vault.

Sources: [Spring Vault – Queries and Query Methods](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html), [Spring Data – Repository Interfaces](https://docs.spring.io/spring-data/keyvalue/reference/repositories/definition.html).

## 6. KV v2, `@Version`, and Concurrency Handling with CAS

KV v2 tracks versions of each secret. When an entity has `@Version`, Spring Vault passes the expected version in the **`cas` (check-and-set)** parameter on write. If the stored version has changed, Spring Data can raise `OptimisticLockingFailureException` instead of overwriting the earlier writer's change.

Suppose both A and B read `order-settings/tenant-a` at version 8:

```text
Reader A ─ read v8 ─ modify retryLimit=4 ─ save(CAS v8) ─ OK, creates v9
Reader B ─ read v8 ─ modify retryLimit=9 ─ save(CAS v8) ─ FAIL
                                            ↑
                          OptimisticLockingFailureException
```

**Business code example:**

```java
import org.springframework.dao.OptimisticLockingFailureException;

void updateRetryLimit(OrderSettingsRepository repository,
                      String id, int retryLimit) {

    OrderSettings original = repository.findById(id).orElseThrow();
    original.setRetryLimit(retryLimit);

    try {
        repository.save(original);
    } catch (OptimisticLockingFailureException conflict) {
        // Caller decides whether to re-read and merge or report conflict.
        // Never log the entire entity if it holds sensitive data.
        throw conflict;
    }
}
```

**Note:** CAS protects a single KV v2 secret—it does not provide multi-secret transactions. Never handle conflicts by re-reading and **blindly overwriting** in an infinite loop; bound retries, inspect field changes, and merge intentionally.

### Deleting on KV v2 Does Not Mean Destroying

Per the documentation, `CrudRepository.delete(...)` calls the versioned KV **DELETE** operation; values are logically deleted (soft-deleted), **not permanently destroyed**. They can be undeleted if the version has not been destroyed and policies allow it. Deleting by ID vs. deleting a versioned entity have different scopes; check the exact API semantics.

When you genuinely need metadata operations, specific-version deletion, undelete, or irreversible **destroy**, use the versioned KV API (such as `VaultVersionedKeyValueOperations`) under dedicated roles and policies. Never rely on repository `deleteById` as a "permanent data destruction" mechanism for retention or compliance mandates.

### `RevisionRepository`

Vault repositories can read KV v2 revisions via Spring Data `RevisionRepository`; the ID must be `String` and the revision type `Integer`:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.history.RevisionRepository;

public interface VersionedOrderSettingsRepository
    extends CrudRepository<OrderSettings, String>,
            RevisionRepository<OrderSettings, String, Integer> {
}
```

```java
var history = repository.findRevisions("tenant-a");
// Each revision holds version metadata and readable content.
// Call only when policy permits reading the corresponding version/metadata.
```

Revisions do not replace audit logs or event streams: secret versions can be deleted or destroyed, and Vault policy controls which versions are readable. Never expose plaintext secret history to end users.

## 7. JSON Mapping and `VaultCustomConversions`

The repository layer adds another conversion step:

```text
Java entity + @Secret/@Id/@Version
                 │
                 ▼
      VaultMappingContext / VaultConverter
                 │
       SecretDocument (Map / nested types)
                 │
                 ▼
       VaultResponse / Jackson JSON
                 │
                 ▼
         Vault KV v1/v2 HTTP
```

By default, `VaultConverter` converts simple types, nested objects, lists, and maps. Documents may include a **`_class`** field to identify domain types, especially for abstract or polymorphic types. `@Id` becomes the path key and must be `String`; other fields map into the data stored in Vault.

Condensed document example:

```json
{
  "_class": "com.example.orders.OrderSettings",
  "apiBaseUrl": "https://orders.internal.example",
  "retryLimit": 5
}
```

This JSON illustrates the **data payload** stored inside KV, not the full KV v2 HTTP envelope (which also carries metadata/version). The `_class` field can expose application package/type names; do not assume Vault data contains zero application metadata. Test mapping before renaming packages/classes or sharing secrets across multiple services.

**A critical risk:** as Spring Vault docs state, writing an entity through a repository can **replace the entire document**. Fields written manually by another application that are absent from the current entity can be lost on `save`. Therefore:

1. Each keyspace/secret should have one clear schema owner.
2. Maintain a migration contract when adding, removing, or renaming fields.
3. Never use a partial entity containing "just the one field I want to edit" to overwrite a secret holding unmanaged fields.
4. For special types like `LocalDate` or value objects, register custom converters via `VaultCustomConversions`; test both reads and writes.
5. Validate before saving; avoid persisting fields holding temporary tokens, private keys, or runtime-only objects.

**Spring Vault 4.x and Jackson:** Framework 7 JSON transport prefers Jackson 3 when present; Spring Data mapping uses `VaultConverter` over an intermediate document. Do not confuse custom Jackson serializers with `VaultCustomConversions`: they customize two different layers. When upgrading from Vault 3.x, verify Jackson 2/3 dependencies, converters, and real POJOs.

Sources: [Spring Vault – Object to Vault JSON Mapping](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html), [VaultCustomConversions Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/convert/VaultCustomConversions.html).

## 8. Vault Policies, Mount Discovery, and Access Control

Spring Vault repositories detect the mount type via `sys/internal/ui/mounts/...`, then perform KV operations according to the discovered version. Consequently, repository errors can happen **even when a manual `vault.read(...)` to an authorized path succeeds**.

Assume `@Secret(value = "order-settings", backend = "secret")` on KV v2. Illustrative policy for a service performing CRUD on documents in that keyspace:

```hcl
# KV v2 secret payload: read/create/update/delete per role
path "secret/data/order-settings/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# List keyspace IDs, needed for findAll/count/prefix queries.
path "secret/metadata/order-settings" {
  capabilities = ["list"]
}

# Listing/reading metadata under prefix may be needed depending on operations.
path "secret/metadata/order-settings/*" {
  capabilities = ["read", "list"]
}
```

This is an **illustrative policy** that must be narrowed further in practice; do not use it if a service only needs read access. Vault ACLs must also satisfy the mount-discovery endpoint called by Spring Vault; test with a **real workload token** rather than resorting to `sudo` or broad `sys/*` wildcards.

| Operation | Permission to Verify |
| --- | --- |
| `findById` | `read` on `secret/data/order-settings/{id}` |
| `save` | `create` or `update` depending on state; KV v2 uses CAS |
| `deleteById` | Delete capability on the current version at the matching endpoint |
| `count` / `findAll` / ID queries | `list` on `secret/metadata/order-settings` and `read` when loading entities |
| `findRevisions` | Permission to read metadata and matching versioned data |
| Detect KV mount | Access to `sys/internal/ui/mounts/...` for that mount; check the actual response |

On KV v1, API paths and policies differ from KV v2: never insert `data/` or `metadata/` for a v1 mount. Spring Vault repositories detect mount versions at runtime, which requires Vault to return the needed metadata and the token to hold matching permissions.

**On security:** repositories do not replace `SessionManager` or cloud/workload authentication. Kubernetes JWT, AWS IAM, GCP IAM, or AppRole only obtain a Vault token; **Vault policies** determine which keyspaces can be read, written, or listed. Token TTL/lease expiration and dynamic credential rotation must still be managed independently.

## 9. Limitations to Weigh Before Choosing Repositories

- **Performance:** `findAll`, prefix queries, and paging/sorting can trigger multiple requests or enumerate many IDs. Do not use KV repositories as a field-searchable store or for lists of millions of entities.
- **Consistency:** KV v2 CAS guards **one secret** per write, not multi-entity transactions.
- **Deletion:** KV v2 `delete` is a soft delete; lifecycle/delete/destroy policies must be designed explicitly.
- **Mapping:** a single `save` can replace the entire document; shared schemas require coordination.
- **Reactive:** traditional Vault repositories rely on synchronous Spring Data KeyValue. For non-blocking WebFlux apps, consider `ReactiveVaultOperations` for direct operations; never call blocking CRUD repositories on the event loop.
- **Scope:** repositories work only with **KV secrets**. Transit, PKI, and tokens/leases use Spring Vault Core's domain APIs.
- **Authorization:** listing an entire keyspace is a broader privilege than reading a single ID; grant permissions strictly as needed rather than loosening policies just to "make the repository work."

When an application only reads a few known keys at startup and can use Spring Boot Config Data, Spring Cloud Vault may fit better. When an application actively reads individual KV secrets or calls Transit/PKI, `VaultOperations` gives clearer control over paths and errors without pulling in Spring Data.

## 10. Inspecting the Dependency Tree and Debugging Initialization Errors

### Maven

```bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
```

In the output, verify `spring-vault-core`, `spring-data-keyvalue`, `spring-data-commons`, `spring-core`, `spring-context`, `spring-web`, and the JSON mapper. `mvn help:effective-pom` shows dependency management after BOM imports; always check **runtime** dependencies to spot overridden versions.

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-data-keyvalue
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-data-commons
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jackson-databind
```

On Windows, use `gradlew.bat`. If the app is on Spring Boot 3.x / Spring Framework 6.x, do not bump `spring-vault-core` alone to 4.1 just to use repositories; stay on the compatible generation and plan a coordinated BOM upgrade.

| Symptom | Layer to Check First | Resolution Direction |
| --- | --- | --- |
| `NoClassDefFoundError` for Spring Data KeyValue/Commons | Dependencies | Add `spring-data-keyvalue` and verify Commons transitively |
| `NoSuchMethodError` in Spring Data / Spring Core | BOM mismatch or override | Align Spring Data train with Framework/Boot/Vault |
| Repository bean not created | Config scanning / annotations | Check `@EnableVaultRepositories`, package scan, interface, and `vaultTemplate` bean |
| Missing `vaultKeyValueTemplate` bean | Spring Data Vault repository infrastructure | Check KeyValue dependency and template/adapter beans |
| `403` on `sys/internal/ui/mounts/...` | Mount discovery / policy | Ensure token can query that mount; never grant broad `sys/*` |
| `403` on `findAll` while `findById` succeeds | Metadata `list` permission | Grant **narrow** list permission for the specific keyspace |
| `404` or entity fails to load | KV v1/v2, keyspace/id, mount | Verify `@Secret`, ID, and the actual path written in Vault |
| `OptimisticLockingFailureException` | KV v2 CAS | Re-read, merge intentionally, or return conflict |
| `save` drops extra fields | Whole-document mapping | Coordinate schema; avoid saving partial entities |
| `deleteById` still leaves version in history | KV v2 soft delete | Distinguish delete, undelete, and destroy per policy |
| Query `findBySomeField` does not work | Query derivation limit | Query only on `@Id`, or use an indexed datastore |

## 11. Integration Testing: Verifying Dependencies and Semantics

An effective repository test runs against a **test Vault instance** with a KV v2 mount and production-like tokens/policies. Testcontainers Vault can spin up the environment when container infrastructure is available; keep `testcontainers-vault` strictly in **test scope**. Unit tests mocking the repository are useful for business logic, yet cannot verify KV mount discovery, ACLs, versioning, or real JSON mapping.

**Recommended test scenarios:**

1. Boot the Spring context and verify the `OrderSettingsRepository` bean is created by `@EnableVaultRepositories` with the right `VaultTemplate`.
2. `save` an entity, read it back via `findById`, and confirm the path/keyspace and mapped field values.
3. Read the same version twice and update sequentially; the second write must throw `OptimisticLockingFailureException` when using `@Version` on KV v2.
4. Run `findByIdStartsWith`, `count`, and `findAll` with a token holding `list`; also verify behavior when `list` is denied.
5. Call `deleteById`, verify soft delete and revision access per policy; never assert the data was permanently destroyed.
6. Test nested values and an unmodeled field to verify exact behavior when the repository re-saves the document.
7. Test workload login, token expiration/renewal, and `403` handling on out-of-scope paths.
8. Confirm logs, traces, and exceptions never contain plaintext secrets, passwords, or Vault tokens.

JUnit 5 snippet illustrating **only the assertion once a test fixture has set up the context and Vault**:

```java
@Test
void storesAndReadsEntity() {
    OrderSettings original =
        new OrderSettings("test-tenant", "https://api.test.example", 2);

    repository.save(original);

    OrderSettings loaded =
        repository.findById("test-tenant").orElseThrow();

    assertEquals("https://api.test.example", loaded.getApiBaseUrl());
    assertEquals(2, loaded.getRetryLimit());
}
```

Here `repository` is an injected bean, and `@Test` / `assertEquals` come from JUnit 5. Separate test setup is needed to start the Vault container, enable the KV v2 mount, configure roles/policies and `VaultTemplate`, and clean up data after tests. Never hard-code root tokens in committed fixtures; keep sensitive test credentials isolated with their own lifecycle.

## 12. Checklist When Adopting Spring Data Vault Repositories

- [ ] Confirmed the business case genuinely benefits from the repository abstraction rather than `VaultTemplate` or Spring Cloud Vault Config Data.
- [ ] `spring-vault-core` and `spring-data-keyvalue` are present; `spring-data-commons` and a JSON mapper exist on the runtime classpath.
- [ ] Spring Framework, Spring Data BOM, and Spring Vault belong to a **compatible generation** with no arbitrary overrides.
- [ ] Entities specify `@Secret` with the right mount/keyspace, a valid `@Id String`, and `@Version` when KV v2 CAS is needed.
- [ ] `@EnableVaultRepositories` scans the right packages, uses the right `VaultTemplate`, and does not collide with other repository types.
- [ ] Vault policies grant **read/write/list** strictly per feature, support mount discovery, and avoid overly broad permissions.
- [ ] Queries target ID only; paging/sorting cost is evaluated as keyspace size grows.
- [ ] Team understands `save` can replace the whole document, KV v2 `delete` is soft delete, and `destroy` uses separate APIs and policies.
- [ ] Integration tests cover mapping, CAS, ACL permissions, and expired-token errors.
- [ ] Entities holding secrets, tokens, JSON bodies, or sensitive data are never logged.

**Key takeaway:** `spring-vault-core` supplies the Vault adapters; **Spring Data KeyValue + Commons** supplies the repository framework; **Jackson** serializes JSON; **`VaultTemplate`/`SessionManager`** handles connections and tokens; **Vault Server + policies** enforce access and KV semantics. Repositories reduce CRUD boilerplate while retaining every real-world constraint of Vault KV.

### Official Documentation

1. [Spring Vault 4.1 – Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
2. [Spring Vault 4.1 – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
3. [Spring Vault – EnableVaultRepositories Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html)
4. [Spring Vault – Secret annotation Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html)
5. [Spring Vault – VaultKeyValueTemplate Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/core/VaultKeyValueTemplate.html)
6. [Spring Vault – VaultCustomConversions Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/convert/VaultCustomConversions.html)
7. [Spring Data KeyValue – Dependencies](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/dependencies.html)
8. [Spring Data KeyValue – Repository Interfaces](https://docs.spring.io/spring-data/keyvalue/reference/repositories/definition.html)
9. [Spring Data – Working with Repositories](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories.html)
10. [HashiCorp Vault – KV secrets engine v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2)
