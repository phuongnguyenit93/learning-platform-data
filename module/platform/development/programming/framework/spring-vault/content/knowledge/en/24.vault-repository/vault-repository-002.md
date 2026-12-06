# Spring Data Commons and Spring Data KeyValue Dependencies in Vault Repository

## 1. The Problem: Spring Vault Is Present, So Why Doesn't Repository Work Yet?

**Spring Vault** provides `VaultTemplate` and `VaultOperations` for Java applications to interact with HashiCorp Vault: reading KV secrets, working with tokens/leases, Transit encryption, and PKI. However, when you want to operate on KV data in Spring Data style like `CrudRepository<Settings, String>`, you need to add **the Spring Data libraries**.

For example, a service managing test configuration documents under the KV secrets engine might want to call:

```java
OrdersSettings settings = repository.findById("orders-dev")
    .orElseThrow();
repository.save(settings);
repository.deleteById("orders-dev");
```

The design question is not merely "which annotation should I use," but rather:

- Why does `spring-vault-core` not guarantee full Spring Data repository infrastructure on its own?
- What does `spring-data-commons` provide, and what does `spring-data-keyvalue` provide?
- How do you add dependencies in Maven/Gradle without mixing Spring Data versions?
- Once it compiles, what additional configuration, Vault policies, and secrets engines does the application need to run for real?
- Where do query limitations, KV v2, optimistic locking, and differences from `VaultTemplate` lie?

This lesson belongs to the **Vault Repository** chapter of the **SPRING_VAULT** module and focuses on dependency architecture, declarations, classpath verification, and connecting the abstraction layers to a real Vault. The examples use **Vault KV v2** for test data and do not implicitly apply repositories to every engine (Transit, PKI, Database dynamic secrets).

## 2. Three Layers of Vault Repository

The structure can be visualized as follows:

```mermaid
flowchart TD
    App["OrdersSettingsService"] --> Repo["OrdersSettingsRepository<br/>CrudRepository"]
    Repo --> Commons["Spring Data Commons<br/>Repository contracts + mapping metadata"]
    Repo --> KV["Spring Data KeyValue<br/>KeyValueOperations + repository infrastructure"]
    KV --> Adapter["Spring Vault Repository adapter<br/>VaultKeyValueTemplate + converter"]
    Adapter --> Core["Spring Vault core<br/>VaultTemplate / VaultOperations"]
    Core --> Auth["SessionManager + Vault token"]
    Auth --> Vault["HashiCorp Vault KV v1/v2"]
```

This diagram illustrates **conceptual roles**, not a fixed bytecode call order: Spring Vault implements the repository adapter/mapping, Spring Data Commons and KeyValue provide the foundation, and actual HTTP requests to Vault travel through the relevant Vault client components.

| Artifact | Primary Role | Example APIs |
| --- | --- | --- |
| `org.springframework.vault:spring-vault-core` | Vault client, `VaultTemplate`, auth/session, Vault-specific repository integration | `@Secret`, `@EnableVaultRepositories`, `VaultKeyValueTemplate` |
| `org.springframework.data:spring-data-commons` | Shared contracts for repositories, entity IDs, version, paging/sorting, metadata, and query results | `CrudRepository`, `@Id`, `@Version`, `Pageable` |
| `org.springframework.data:spring-data-keyvalue` | Abstraction for key/value stores: keyspaces, mapping, `KeyValueOperations`, `KeyValueTemplate`, and key-value repository infrastructure | `KeyValueTemplate`, `KeySpace`, `KeyValueOperations` |
| `org.springframework.data:spring-data-bom` | **Version management**, not a repository implementation | Aligns Spring Data module versions during builds |
| Compatible Jackson implementation | JSON serialization/deserialization between Vault and Java objects | Map/JSON data and DTOs/entities |

**Both Spring Data Commons and Spring Data KeyValue must be present on the runtime classpath.** However, `spring-data-keyvalue` normally declares a **transitive** dependency on `spring-data-commons`, so with proper dependency management, a single direct dependency on `spring-data-keyvalue` usually pulls in both.

If an organization enforces a policy of declaring every directly used dependency explicitly, you can also declare `spring-data-commons` directly, **without assigning a separate version that diverges from the BOM**.

### 2.1. Repositories are unnecessary for a few simple KV reads

A simple read:

```java
VaultResponse response = vaultOperations.read("secret/data/orders");
```

does not require Spring Data Commons/KeyValue just to call `read`. They become necessary when the application **chooses the repository abstraction** (`CrudRepository`, domain entity mapping, Spring Data queries).

This also explains why many Spring Vault core projects run fine, but fail during build or Spring context startup with missing `org.springframework.data...` types as soon as a repository interface is added.

## 3. What Exactly Does Spring Data Commons Contribute?

`spring-data-commons` contains abstractions shared across Spring Data JPA, MongoDB, Redis, JDBC, KeyValue, and other stores.

| Commons Component | Role in Vault Repository |
| --- | --- |
| `Repository<T, ID>` | Root marker interface for repositories |
| `CrudRepository<T, ID>` | `save`, `findById`, `findAll`, `deleteById`, `count`... |
| `PagingAndSortingRepository<T, ID>` | Pagination and sorting per Spring Data contracts |
| `org.springframework.data.annotation.Id` | Marks the domain object identifier |
| `org.springframework.data.annotation.Version` | Declares a version field for optimistic locking when supported by the backend |
| Query derivation framework | Parses method names such as `findByIdStartsWith(...)` |
| Repository factory support | Builds repository proxies from user-defined interfaces |
| Mapping infrastructure | Entity/property metadata so adapters can map to stored data |

**Commons has no knowledge of `/v1/secret/data/...` endpoints.** Nor does it open HTTP connections to Vault or evaluate Vault policies.

Example interface:

```java
import org.springframework.data.repository.CrudRepository;

public interface OrdersSettingsRepository
        extends CrudRepository<OrdersSettings, String> {

    // Inherits save, findById, findAll, deleteById, count...
}
```

When the code compiles, `CrudRepository` comes from Spring Data Commons. Yet the interface alone is not enough to run; it requires Spring Data KeyValue infrastructure, the Vault adapter, `VaultOperations`, and repository scanning configuration.

### 3.1. Why does `@Id` matter?

Vault Repository builds the storage path from the **keyspace** and **ID**. In Spring Vault, an entity annotated with `@Secret` and having a `String` field annotated with `@Id` maps to a keyspace/ID path. A field named `id` can also be recognized by convention, though declaring `@Id` explicitly documents intent and avoids ambiguity.

For example:

```text
Secrets engine mount: secret
Keyspace:             orders-settings
Entity ID:            orders-dev

Logical key:          secret/orders-settings/orders-dev
KV v2 data API:       /v1/secret/data/orders-settings/orders-dev
KV v2 metadata API:   /v1/secret/metadata/orders-settings/orders-dev
```

This is an illustrative **logical path** for an entity with keyspace `orders-settings` on mount `secret`; the adapter and actual KV version determine the final HTTP endpoint. Never pass `secret/data/...` as an entity ID.

## 4. What Does Spring Data KeyValue Contribute?

`spring-data-keyvalue` supports data stores built on the **key → value** model. It adds `KeyValueOperations`, `KeyValueTemplate`, keyspace metadata, and access mechanisms bridged through store-specific adapters.

In Vault Repository:

1. The Spring Data repository proxy translates `save/findById/delete` into KeyValue-layer operations.
2. `VaultKeyValueTemplate` is the Vault-specific implementation built on `KeyValueTemplate`.
3. Spring Vault's adapter/converter maps the entity to a secret structure and invokes Vault KV through the client.
4. Vault returns the data and the Vault converter maps it back to the entity.

```mermaid
sequenceDiagram
    participant Service as Orders service
    participant Repository as CrudRepository proxy
    participant KeyValue as VaultKeyValueTemplate
    participant VaultCore as Vault client
    participant Vault as Vault KV v2

    Service->>Repository: findById("orders-dev")
    Repository->>KeyValue: findById(ID, type)
    KeyValue->>VaultCore: Read keyspace / ID
    VaultCore->>Vault: GET /v1/secret/data/orders-settings/orders-dev
    Vault-->>VaultCore: JSON + KV v2 metadata
    VaultCore-->>KeyValue: SecretDocument / values
    KeyValue-->>Repository: OrdersSettings mapped
    Repository-->>Service: Optional<OrdersSettings>
```

**Spring Data KeyValue does not mean Redis.** KeyValue is a generic abstraction; the Vault adapter does not store data in Redis or in an in-memory Java `Map`. Data is stored in the **HashiCorp Vault KV secrets engine** with its own ACLs and lifecycle.

### 4.1. Keyspaces are paths, not relational tables

In JPA, repositories typically map entities to tables with columns and SQL. In Vault Repository, a keyspace is a path prefix for storing entities under a key; Vault itself has no SQL query engine.

This carries practical limitations:

- Query derivation is **primarily limited to predicates on ID**, not arbitrary filtering across JSON properties.
- Paging/sorting may require listing IDs and processing on the client side, rather than a SQL `LIMIT/OFFSET` executed inside Vault.
- `count`/`findAll` and listing queries typically require the corresponding `list` permission and can trigger multiple API calls.
- Do not turn Vault Repository into a transactional query database with large record counts, complex search conditions, or heavy concurrent updates.

Repositories are better suited for **managing configurations/secrets identified by key** when a team wants a consistent Spring Data API and accepts Vault's constraints.

## 5. Maven: Recommended Dependency Management

The official Spring Vault documentation shows pairing `spring-vault-core` with the Spring Data BOM and the `spring-data-keyvalue` dependency. The example below uses an illustrative version pair **Spring Vault 4.1.2 + Spring Data BOM 2026.0.3** from the 4.1 reference documentation, rather than claiming they are always the latest versions for every project.

### 5.1. Maven without a Spring Boot parent/BOM managing Spring Data

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.data</groupId>
      <artifactId>spring-data-bom</artifactId>
      <version>2026.0.3</version>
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
    <!-- Version inherited from spring-data-bom -->
  </dependency>

  <!-- Only declare directly if dependency policy requires it.
       KeyValue normally pulls Commons in as a transitive dependency. -->
  <!--
  <dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-commons</artifactId>
  </dependency>
  -->
</dependencies>
```

**Principles:**

- `dependencyManagement` **only defines/manages versions**; it does not add libraries to the classpath by itself.
- `dependencies` declares the actual artifacts to resolve.
- `spring-data-bom` aligns Spring Data libraries within the same release train.
- `spring-vault-core` supplies the Vault implementation and repository adapter.
- `spring-data-keyvalue` pulls in KeyValue and typically `spring-data-commons`.
- For the Spring Vault 4.x line, verify that a Jackson implementation compatible with your Spring Framework/Jackson version is present; Spring Vault does not always bring Jackson in transitively.

If you only declare `spring-data-bom` and omit `spring-data-keyvalue`, repository infrastructure will still be missing at runtime.

### 5.2. Maven with Spring Boot

If the project already uses **Spring Boot dependency management**, generally let Boot's BOM manage Spring Data. Example dependencies in `pom.xml`:

```xml
<dependencies>
  <!-- Project already uses a compatible Spring Boot parent/BOM. -->

  <dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
    <version>4.1.2</version>
    <!-- Omit version if managed by the Spring Cloud BOM -->
  </dependency>

  <dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
    <!-- Do not set a separate version: inherit from Boot's BOM -->
  </dependency>
</dependencies>
```

**Important condition:** Spring Vault 4.1 requires a compatible Spring Framework 7 line. Do not copy `spring-vault-core:4.1.2` into an older Spring Boot project running Spring Framework 6 without checking the compatibility matrix. Similarly, an older Boot BOM may manage Spring Data KeyValue/Commons versions incompatible with your Vault version.

When a project uses the Spring Cloud BOM to manage `spring-cloud-starter-vault-config`, check the Spring Cloud Vault ↔ Spring Vault ↔ Spring Boot version alignment; avoid overriding `spring-vault-core` manually to a version that diverges from the BOM.

### 5.3. When should both Commons and KeyValue be declared explicitly?

| Scenario | Recommendation |
| --- | --- |
| Project uses standard `spring-data-keyvalue` with intact transitive dependencies | A single direct KeyValue declaration is usually enough; verify the dependency tree |
| Organization requires every library referenced in source code to be declared directly | Declare both Commons and KeyValue using the BOM, with no custom versions |
| Dependency tree shows Commons was excluded or conflicted | Remove the erroneous exclusion; declare directly if needed and resolve version alignment |
| Using only `VaultTemplate` without repositories | Do not add Commons/KeyValue since there is no need for them |
| Wanting `CrudRepository` when `spring-data-jpa` is already present | Commons may already be present, **but KeyValue is still required** for Vault Repository |

Do not add `spring-data-redis`, `spring-data-jpa`, or `spring-boot-starter-data-jpa` just to obtain `CrudRepository`. Those modules carry their own storage logic and can cause repository auto-configuration ambiguity or trigger unnecessary database initialization.

## 6. Gradle: Adding Artifacts and Aligning Versions

For Gradle, the same principles apply as in Maven. When a Spring Boot project already manages Spring Data dependencies via an appropriate BOM, the `dependencies` block may look like:

```kotlin
dependencies {
    // This Spring Vault version is only an example; it must match Boot/Cloud BOM.
    implementation("org.springframework.vault:spring-vault-core:4.1.2")

    // KeyValue version is managed by the project's BOM.
    implementation("org.springframework.data:spring-data-keyvalue")

    // Commons is usually a transitive dependency of KeyValue.
    // Add directly if build policy requires:
    // implementation("org.springframework.data:spring-data-commons")
}
```

If this is a **plain Gradle project without a BOM imported**, you cannot omit the KeyValue version and expect Gradle to pick a matching release train automatically. Import `platform("org.springframework.data:spring-data-bom:...")` or declare aligned constraints cleanly:

```kotlin
dependencies {
    implementation(platform(
        "org.springframework.data:spring-data-bom:2026.0.3"
    ))

    implementation("org.springframework.vault:spring-vault-core:4.1.2")
    implementation("org.springframework.data:spring-data-keyvalue")
}
```

Do not mix multiple Spring Data BOMs from different release trains or combine a new `spring-data-keyvalue` with an older `spring-data-commons` forced by another library. The result may compile yet fail at runtime with `NoSuchMethodError` or `NoClassDefFoundError`.

### 6.1. Commands to inspect the dependency graph

Maven:

```bash
mvn dependency:tree \
  -Dincludes=org.springframework.vault:spring-vault-core,org.springframework.data:spring-data-keyvalue,org.springframework.data:spring-data-commons
```

Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-data-keyvalue \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-data-commons \
  --configuration runtimeClasspath
```

In Windows PowerShell, you can use `.\gradlew.bat` instead of `./gradlew`. These commands are **instructions for learners to run in their own projects**; this article does not execute builds or modify the current module's metadata.

**Expected outcome:** see `spring-vault-core`, `spring-data-keyvalue`, and `spring-data-commons` resolved consistently on the runtime configuration with no versions downgraded outside the BOM.

## 7. Domain Entity Example: `@Secret`, `@Id`, and Keyspace

The simplest example uses a Java class with a no-arg constructor and getters/setters so the mapping framework can read and write it.

```java
package com.example.orders.vault;

import org.springframework.data.annotation.Id;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "orders-settings", backend = "secret")
public class OrdersSettings {

    @Id
    private String id;

    private String endpoint;

    private String apiKey;

    public OrdersSettings() {
    }

    public OrdersSettings(String id, String endpoint, String apiKey) {
        this.id = id;
        this.endpoint = endpoint;
        this.apiKey = apiKey;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getEndpoint() {
        return endpoint;
    }

    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }
}
```

Here:

- `@Secret` comes from **Spring Vault**, marking the entity as stored in Vault and setting **keyspace = orders-settings**, mount `secret`.
- `@Id` comes from **Spring Data Commons**; the ID is a `String`.
- `@Secret.value` maps the keyspace, not the Vault URI or auth mount configuration.
- `@Secret.backend` (and the `engine` alias in some versions) specifies the secrets engine mount, **not** a Vault auth backend.
- The Spring Vault converter maps Java properties into JSON/Map for storage in KV.

Do not use JPA's `@Entity` expecting this repository to become a Vault repository; that annotation belongs to a different persistence model. Nor should `@Secret` be treated as a guarantee that credentials sit safely in JVM memory: the Java object still holds `apiKey` in the heap, logs, debuggers, or heap dumps.

### 7.1. Stored JSON and whole-entry overwrite warning

Spring Vault Repository mapping uses JSON and `VaultConverter`. Stored data may include a `_class` field to preserve type information alongside the entity fields:

```json
{
  "_class": "com.example.orders.vault.OrdersSettings",
  "endpoint": "https://orders-api.example.test",
  "apiKey": "<REDACTED_TEST_KEY>"
}
```

The ID is represented by the **key/path** (such as `orders-settings/orders-dev`) and does not necessarily appear as an `id` field in the JSON because the mapper knows the ID from the key. On the Vault side, KV v2 also wraps this payload inside `data` and `metadata` envelopes.

**Overwrite warning:** repository `save` can replace the entire secret entry contents with only the fields known to the mapper. If an operator manually stored an extra field that the Java entity does not map, the next `save` risks dropping that field. Separate keyspace/ownership clearly and avoid managing the same key concurrently with incompatible mappers.

## 8. Repository Interface and Spring Configuration

Interface from Spring Data Commons:

```java
package com.example.orders.vault;

import org.springframework.data.repository.CrudRepository;

public interface OrdersSettingsRepository
        extends CrudRepository<OrdersSettings, String> {
}
```

Java configuration to activate Vault repositories:

```java
package com.example.orders.vault;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(
    basePackageClasses = OrdersSettingsRepository.class)
public class VaultRepositoryConfiguration {
    // Requires a VaultOperations bean, named "vaultTemplate" by default.
    // Can come from AbstractVaultConfiguration / app setup.
}
```

`@EnableVaultRepositories` scans repository interfaces in the selected package and creates the corresponding beans/proxies. By default, the annotation references:

- `vaultTemplateRef = "vaultTemplate"`: name of the `VaultOperations` bean interacting with Vault.
- `keyValueTemplateRef = "vaultKeyValueTemplate"`: name of the `KeyValueOperations` bean used by repository proxies.

Avoid duplicate bean definitions, multiple `VaultTemplate` beans with differing namespaces/tokens, or misconfigured scan packages. If the application uses multiple Spring Data backends (JPA, Redis, MongoDB), place Vault repositories in a dedicated package and specify `basePackageClasses`/`basePackages` to reduce the risk of interfaces being picked up by the wrong store.

### 8.1. Where does Spring Vault core connect to Vault?

`@EnableVaultRepositories` does **not** automatically create a Vault token, TLS truststore, or permissions. The application still requires:

1. `VaultEndpoint`/Vault URL and trusted TLS configuration.
2. Workload-based `ClientAuthentication`, or an externally supplied test token.
3. `SessionManager` to reuse the Vault token and manage its lifecycle properly.
4. A `VaultOperations`/`VaultTemplate` bean so the repository adapter can send API requests.
5. An existing KV v1/v2 mount and a Vault policy granting the proper capabilities.

Minimal **test** configuration example using `AbstractVaultConfiguration`:

```java
package com.example.orders.vault;

import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class TestVaultClientConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        String uri = System.getenv("VAULT_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing VAULT_URI");
        }
        return VaultEndpoint.from(URI.create(uri));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = System.getenv("VAULT_TEST_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing VAULT_TEST_TOKEN");
        }
        return new TokenAuthentication(token);
    }
}
```

This is a **test** example, not a recommendation to use static Vault tokens in production. In production, prefer the appropriate workload identity (AppRole/Kubernetes/Azure/cert auth), TLS/namespaces, and least-privilege policies.

## 9. Services Using Repositories: Do Not Authenticate Per Call

A service can inject the repository and perform CRUD:

```java
package com.example.orders.vault;

import org.springframework.stereotype.Service;

@Service
public class OrdersSettingsService {

    private final OrdersSettingsRepository repository;

    public OrdersSettingsService(OrdersSettingsRepository repository) {
        this.repository = repository;
    }

    public OrdersSettings load(String id) {
        return repository.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Settings not found"));
    }

    public void saveTestSettings() {
        OrdersSettings settings = new OrdersSettings(
            "orders-dev",
            "https://orders-api.example.test",
            "test-only-value"
        );
        repository.save(settings);
    }
}
```

Business code does not call `ClientAuthentication.login()` because the Spring Vault client/session is responsible for holding a valid token whenever the repository sends a request. Creating a fresh `VaultTemplate` and session manager on every HTTP request defeats token reuse.

**Do not use this example to expose `apiKey` over HTTP**. In production, keep secrets out of DTO `toString()` methods, never log whole entities, and enforce policies controlling where secrets are read and written.

## 10. Vault KV v2 and Policies: What Else Is Needed at Runtime Beyond the Classpath?

A project compiling cleanly **does not mean** the repository will work against Vault. The repository must know the backend mount, KV version, and access permissions.

Assume the `secret` mount is KV v2:

```bash
# Run only by an authorized operator/test fixture:
vault secrets enable -path=secret -version=2 kv

# Verify the mount is KV v2.
vault secrets list -detailed
```

If `secret` already exists, do not re-enable it; the command above assumes a test Vault instance without that mount yet.

From Spring Vault 2.4 onward, Spring Vault Repository supports KV v2 and **discovers the engine version at runtime**. Per the official documentation, the repository inspects the mount path through the Vault endpoint:

```text
sys/internal/ui/mounts/...
```

The Vault token/policy must allow access to the required mount lookup path. If direct KV reads via `VaultTemplate` succeed while the repository fails to set up backend mapping, inspect audit/logs for this endpoint and verify the token's policy/namespace. Never grant broad `sys/*` or a root token just to bypass mount discovery errors.

### 10.1. Sample policy for a test repository

```hcl
# KV v2: actual values are read/written via /data/.
path "secret/data/orders-settings/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# Certain listing/findAll/count operations require /metadata/ list.
path "secret/metadata/orders-settings" {
  capabilities = ["list"]
}

path "secret/metadata/orders-settings/*" {
  capabilities = ["list", "read"]
}

# Permissions on sys/internal/ui/mounts must follow your Vault
# version and mount lookup behavior; verify against real audit/policy.
# Do not grant broad sys/* or root permissions.
```

These paths illustrate capabilities for **KV v2**; depending on the exact operations, roles may require adjustment, and Vault distinguishes reading data, writing data, and listing metadata. Restrict `delete` if the workload only needs `read`; maintain separate roles/policies for administration and applications.

For **KV v1**, endpoints and policy paths differ (no separate `data/`/`metadata/` segments). Do not copy a KV v2 policy onto KV v1 and blame the library for failing.

### 10.2. Repository delete is not permanent destroy

On KV v2, repository `delete(...)` invokes Vault **DELETE**, which soft-deletes the relevant version rather than permanently destroying all secret history. Vault has separate `destroy` and `metadata delete` APIs with distinct policies/permissions.

This matters for sensitive data and compliance: an application calling `repository.deleteById(id)` makes the current version unreadable, yet older versions remain until handled by Vault policy and operators under retention rules.

## 11. Query Derivation Is Limited—It Is Not Spring Data JPA

Spring Vault supports certain derived query methods by method name, but **predicates are only supported on the identifier field**. For example:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface OrdersSettingsRepository
        extends CrudRepository<OrdersSettings, String> {

    List<OrdersSettings> findByIdStartsWith(String prefix);
}
```

This method can rely on listing IDs and applying the predicate before reading the matching entities. It does **not** turn Vault into a search engine.

Example **that should not be assumed to work**:

```java
// Not a query supported by Vault Repository like SQL:
// List<OrdersSettings> findByEndpointContaining(String substring);
```

Repository query methods targeting arbitrary fields other than ID may be rejected or fail to behave as expected. For application filtering/searching with complex indexes, use an appropriate database and keep Vault focused on secrets/trust boundaries.

### 11.1. Paging and sorting

Repository paging/sorting may need to **list IDs** and filter/sort on the client side. When the secret count grows large, network cost and HTTP request volume increase. If using `PagingAndSortingRepository` in newer Spring Data generations, note that it no longer necessarily extends `CrudRepository`, so declare both if you need CRUD **and** paging/sorting APIs.

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface PageableOrdersSettingsRepository
        extends CrudRepository<OrdersSettings, String>,
                PagingAndSortingRepository<OrdersSettings, String> {
}
```

Do not broaden `list` scope across all secrets in Vault merely to support a small search page. You can keep a repository restricted to `findById` on known keys to minimize permissions and overhead.

## 12. KV v2 Optimistic Locking with `@Version`

For KV v2, Vault supports versioning and check-and-set (**CAS**) to guard against concurrent overwrites. Spring Vault Repository supports mapping `@Version` to CAS on writes.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "orders-settings", backend = "secret")
public class VersionedOrdersSettings {

    @Id
    private String id;

    @Version
    private Integer version;

    private String endpoint;

    public VersionedOrdersSettings() {
    }

    // Standard JavaBean getters/setters for id, version, endpoint.
}
```

In practice:

1. Two threads/requests both read entity ID `orders-dev` at version 3.
2. Thread A updates the entity and calls `save`; Vault accepts CAS version 3 and writes version 4.
3. Thread B attempts to `save` its stale object still at version 3.
4. Vault rejects the CAS mismatch; Spring Vault raises the corresponding optimistic locking error.

`@Version` comes from **Spring Data Commons**, while mapping to **KV v2 CAS** is performed by the Spring Vault adapter. It does not apply identically on KV v1, does not guarantee multi-key transactions, and cannot prevent every lost update if another application writes to KV outside the repository without CAS.

For systems needing safe updates, re-read the latest version, reconcile conflicts, and perform controlled merges/retries. Do not retry indefinitely on `OptimisticLockingFailureException`.

## 13. Diagnosing Dependency and Runtime Errors Layer by Layer

| Symptom | Suspected Layer | How to Verify |
| --- | --- | --- |
| `package org.springframework.data.repository does not exist` | Missing Spring Data Commons on compile classpath | Dependency tree; add KeyValue/Commons via BOM |
| `ClassNotFoundException: KeyValueTemplate` | Missing Spring Data KeyValue on runtime classpath | Inspect `runtimeClasspath` and exclusions |
| `NoSuchMethodError` related to Spring Data | Version mismatch across Commons/KeyValue/Spring Framework | Inspect BOM, dependency mediation/constraints |
| `@EnableVaultRepositories` cannot be resolved | Missing `spring-vault-core` or incompatible version | Inspect Vault artifact and version |
| `NoSuchBeanDefinitionException` for repository | Scan not enabled, wrong package, context did not create repository | Inspect `@EnableVaultRepositories` and `basePackageClasses` |
| `NoSuchBeanDefinitionException` for `vaultTemplate` | Missing Vault client bean with expected name/type | Inspect `AbstractVaultConfiguration` or `vaultTemplateRef` |
| `NoSuchBeanDefinitionException` for `vaultKeyValueTemplate` | Repository adapter/infrastructure failed to initialize | Inspect KeyValue dependency and Vault repository wiring |
| Vault login 400/403 | Workload auth mount/role/token error | Inspect identity, Vault auth method, audit logs |
| KV `read`/`save` returns 403 | Vault ACL/policy | Verify `secret/data/...`, engine path, and capabilities |
| Repository fails during mount discovery | Mount metadata lookup forbidden or wrong namespace | Inspect `sys/internal/ui/mounts/...` and Vault audit logs |
| `findAll`/`count` fails while `findById` works | Missing `list` on metadata path or backend semantics | Check `secret/metadata/...` policy and key count |
| Error reading JSON entity | Incompatible field/constructor/mapping/Jackson | Inspect entity, converter, Jackson version; do not log secrets |
| `save` drops prior fields | Repository overwrites whole key from entity | Manage schema and ownership; avoid mismatched writers |
| `delete` leaves old versions in Vault | KV v2 soft-delete, not destroy | Inspect Vault KV version retention/destroy API |

### 13.1. Quick triage flow

```mermaid
flowchart TD
    A["Vault Repository not working"] --> B{"Does the build compile?"}
    B -->|No| C["Check Spring Data Commons/KeyValue"]
    B -->|Yes| D{"Is the repository bean created?"}
    D -->|No| E["Check @EnableVaultRepositories, scan, beans"]
    D -->|Yes| F{"Does Vault login succeed?"}
    F -->|No| G["Check TLS/auth/namespace/token"]
    F -->|Yes| H{"Does KV mount discovery succeed?"}
    H -->|No| I["Check sys/internal/ui/mounts and policy"]
    H -->|Yes| J{"Does CRUD by ID work?"}
    J -->|No| K["Check KV v1/v2, policy, entity mapping"]
    J -->|Yes| L["Check query/list/CAS as required"]
```

**Do not replace everything with a root token to debug.** Distinguish classpath issues, bean wiring issues, auth issues, discovery issues, and ACL issues because they occur at different layers.

## 14. Testing Dependencies and Wiring Before Connecting to Real Vault

### 14.1. Build/classpath checks

- Maven: run `mvn dependency:tree` and inspect the three core artifacts; confirm BOM/version alignment.
- Gradle: run `dependencies` and `dependencyInsight` and inspect `runtimeClasspath`.
- Confirm a compatible Jackson implementation is present when required by your Spring Vault version.
- Ensure dependencies are not mistakenly placed in `test`/`testImplementation` scope if needed at runtime.
- For executable JARs, verify how dependencies are packaged and how the classloader behaves in the target deployment environment.

**Do not inspect only the compile classpath.** Classes may compile via IDE or test dependencies while the runtime artifact lacks a library due to exclusions or incorrect scopes.

### 14.2. Spring context tests

In a test context with a mocked `VaultTemplate` or Vault test fixture, assert that:

1. The repository interface is scanned and registered with the expected bean name/type.
2. `VaultOperations`/`vaultTemplate` is injected into repository infrastructure.
3. No two repository factory modules compete to claim the same interface.
4. `@Secret` entities declare valid backends and keyspaces.
5. Removing `spring-data-keyvalue` in an experimental test module triggers the expected failure, and restoring it makes wiring pass. Do not test this failure on production artifacts.

### 14.3. Vault KV v2 integration tests

A real Vault test should use an isolated namespace/mount and a least-privilege token rather than relying solely on repository mocks.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrdersSettingsRepositoryIntegrationTest {

    // Injected by the test context connected to the Vault sandbox.
    private final OrdersSettingsRepository repository;

    OrdersSettingsRepositoryIntegrationTest(
            OrdersSettingsRepository repository) {
        this.repository = repository;
    }

    @Test
    void savesReadsAndDeletesOneEntry() {
        String id = "test-orders-dev";

        OrdersSettings value = new OrdersSettings(
            id, "https://api.example.test", "test-only-key");

        try {
            repository.save(value);

            Optional<OrdersSettings> stored = repository.findById(id);
            assertTrue(stored.isPresent());
            assertEquals("https://api.example.test",
                stored.orElseThrow().getEndpoint());
        } finally {
            repository.deleteById(id);
        }
    }
}
```

This snippet illustrates **the core assertions** without `@SpringBootTest` or a Vault test fixture, so it cannot run standalone by copying a single class. In a real suite, the test class needs the appropriate annotations/config to inject the repository and Vault client, and cleanup must tolerate cases where `save` did not complete. Separate **test credentials** from production data.

Additional test cases:

| Case | What to Verify |
| --- | --- |
| Save/findById | Object is mapped accurately by keyspace/ID |
| Missing Spring Data KeyValue | Repository fails to wire even when Vault client is present |
| Auth role missing `read` | Vault denies reading the target path |
| Auth role missing `list` | `findById` may succeed while `count`/`findAll` fail |
| KV v2 enabled | Mount discovery and HTTP data/metadata paths work properly |
| KV v2 delete | Soft delete occurs, not confused with permanent destroy |
| `@Version` CAS | Two writers updating the same version → one encounters an optimistic locking error |
| Query by ID | `findByIdStartsWith` works within adapter limits |
| Query by non-ID | Rejected / no arbitrary search across JSON fields |
| Process restart | Repository mapping still reads Vault data written previously |

## 15. When to Choose Vault Repository vs. `VaultTemplate`?

| Need | Choice | Reason |
| --- | --- | --- |
| Read/write keyed KV entities with Spring Data-style CRUD | **Vault Repository** | Clear mapping and `CrudRepository` API |
| Read a single KV key for configuration | `VaultOperations.opsForKeyValue(...)` or `VaultTemplate` | Fewer dependencies and abstractions |
| Read dynamic database credentials and manage leases | `VaultTemplate`/`SecretLeaseContainer` | Requires lease renewal/rotation, not KV entities |
| Transit encrypt/decrypt/rewrap | `VaultOperations.opsForTransit(...)` | Dedicated Transit API, not a repository |
| PKI issue/revoke certificates | `VaultOperations.opsForPki(...)` and PKI lifecycle | Outside the KV entity CRUD model |
| KV v2 needing CAS/versioned entities | Vault Repository + `@Version` or version-aware KV API | Protects updates against concurrent writers |
| Deep multi-field search, multi-entity transactions | Appropriate database/search engine | Vault KV has no SQL/index engine like JPA |
| Injecting config automatically into Spring Boot `Environment` | Spring Cloud Vault ConfigData | Not the responsibility of Repositories |

Do not pull in the entire Spring Data stack simply because "a framework is always better." For a handful of configuration values and clear low-level API needs, a simple `VaultTemplate` can carry less risk and be easier to control.

## 16. Security and Operations

Repositories turn secrets into Java objects, but that does not make them any less sensitive:

- **Vault policies** still govern which paths can be read/written/deleted/listed. Repositories do not bypass ACLs.
- Do not log `OrdersSettings` entities or serialize them freely if they hold `apiKey`; watch out for Lombok `@Data`/`@ToString`.
- Use workload-based tokens and avoid static root tokens; manage `SessionManager` and TTLs.
- On KV v2, manage versions, retention, and soft deletes; do not rely on `delete` as a physical purge guarantee.
- Multiple writers updating the same entry need CAS/`@Version` or a controlled merge flow to avoid lost updates.
- Do not store dynamic Database/PKI secrets via a repository and assume CRUD handles lease renewal.
- Limit `paging`/`findAll` across thousands of keys; Vault enforces rate limits and key listings can reveal metadata.
- Monitor errors by category: auth, mount discovery, mapping, policy, CAS, and transport, without placing raw secrets into metric labels.

## 17. Self-Assessment Questions

1. Why is an application that only calls `VaultTemplate.read(...)` not required to declare `spring-data-keyvalue`?
2. Which key classes does `spring-data-commons` provide for Vault Repository?
3. What does `spring-data-keyvalue` contribute that Commons and the Vault client alone cannot replace?
4. Does declaring `spring-data-bom` in `dependencyManagement` automatically add repository implementations to the classpath?
5. Why does the `spring-data-keyvalue` dependency usually pull in `spring-data-commons` even when not declared directly?
6. When should you let the Spring Boot BOM manage versions instead of importing a second Spring Data BOM?
7. Why does using Spring Vault 4.1 with Spring Framework 6 risk incompatibility?
8. How does `@Secret(value = "orders-settings", backend = "secret")` differ from `@Id`?
9. Why are `@EnableVaultRepositories` and a `VaultTemplate` bean still required after the build resolves all libraries?
10. Why does a repository need lookup access to `sys/internal/ui/mounts/...` in addition to policies on KV data paths?
11. When `findById` works but `count` fails, why should you inspect `list` permissions on KV metadata?
12. Why should `findByEndpointContaining(...)` not be assumed to work like Spring Data JPA?
13. On KV v2, does `repository.deleteById` permanently destroy all versions?
14. What does `@Version` support when two threads update the same entity, and why is it not a multi-key transaction?
15. What signs help distinguish missing dependency errors from Vault role/policy errors?
16. When should you choose Vault Repository, and when is `VaultTemplate` or Spring Cloud Vault ConfigData the simpler option?

## 18. Pre-Use Checklist for Vault Repository

- [ ] Genuine need for entity CRUD on KV, not confused with Transit/PKI/dynamic secrets.
- [ ] `spring-vault-core` version matches the project's Spring Framework/Boot/Cloud versions.
- [ ] Both `spring-data-commons` **and** `spring-data-keyvalue` are present on the runtime classpath.
- [ ] Spring Data versions are managed by **one consistent BOM/release train**, without arbitrary per-module pins.
- [ ] Compatible JSON mapper/Jackson implementation is present and not excluded.
- [ ] `@Secret`, `@Id`, keyspace, and backend mount are clearly defined.
- [ ] `@EnableVaultRepositories` scans the right package, and the Vault client/`VaultTemplate` bean works.
- [ ] Vault auth/`SessionManager` and TLS/namespace are configured before the repository accesses Vault.
- [ ] KV mount is at the expected version; mount discovery is permitted within appropriate policy scope.
- [ ] Policies grant exact `read`/`create`/`update`/`delete`/`list` capabilities on actual data/metadata paths.
- [ ] Tested `findById`, `save`, `deleteById`, and any ID-derived queries.
- [ ] Verified KV v2 soft delete handling and CAS/`@Version` behavior with concurrent writers.
- [ ] Entities/secrets are never logged, and the repo is not treated as a search or relational database.
- [ ] Verified Maven/Gradle dependency graph output and ran sandbox Vault integration tests.
- [ ] Code cleanly separates Repository / application service / Vault auth layers without creating a new `VaultTemplate` per request.

## 19. Summary and References

**Spring Vault core** provides the Vault client and Vault Repository integration; **Spring Data Commons** provides repository contracts and metadata; **Spring Data KeyValue** provides the key/value infrastructure connecting repository proxies to the Vault adapter. Therefore, when choosing **Vault Repository**, both Commons and KeyValue must appear on the classpath. Use an aligned BOM, `@Secret` and `@Id`, enable `@EnableVaultRepositories`, configure `VaultTemplate` and accurate Vault ACLs, and then test CRUD. Keep in mind that Vault Repository is built solely for the **KV secrets engine** model, not as a general-purpose database with arbitrary queries.

Official documentation:

- [Spring Vault — Vault Repositories: dependencies, mapping, CRUD, queries, KV v2](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
- [Spring Vault — Dependencies and version alignment](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
- [Spring Vault API — @EnableVaultRepositories](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html)
- [Spring Vault API — @Secret mapping](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html)
- [Spring Vault API — VaultKeyValueTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/core/VaultKeyValueTemplate.html)
- [Spring Data Commons — Repository interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — KeyValueOperations and Keyspaces](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue.html)
- [Spring Data — Dependency Management with BOM and Spring Boot](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/dependencies.html)
- [HashiCorp Vault — KV Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
