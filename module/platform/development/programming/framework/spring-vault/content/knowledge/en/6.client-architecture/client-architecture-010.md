# PropertySource and Repositories Built on Core APIs

In **Spring Vault**, the same secret stored in **HashiCorp Vault** can be consumed in two very different ways. First, an application can load configuration values into Spring's `Environment` to read via `@Value`, `Environment.getProperty(...)`, or property binding. Second, it can access Vault as a key/value store through a repository with explicit read, write, and delete contracts. These two directions correspond to **`VaultPropertySource`** and **repositories built on `VaultOperations`/Spring Data Vault**.

This lesson belongs to the **Client Architecture** chapter of the **SPRING_VAULT** module: Java applications accessing Vault via `VaultTemplate`, authenticating by workload, scoping access with policies, and operating KV secrets, tokens/leases, Transit, PKI, monitoring, and testing. The focus is on **composing core APIs into a configuration layer or data access layer**, avoiding confusion between startup secret loading and runtime data reads.

After this lesson, you can:

- Distinguish `PropertySource`, custom repository adapters, and **Spring Data Vault Repositories**.
- Use `@VaultPropertySource` or register `VaultPropertySource` directly in `Environment`.
- Understand property precedence, initialization timing, JSON flattening, and KV v2 paths.
- Recognize `LeaseAwareVaultPropertySource`, `SecretLeaseContainer`, renew/rotate modes, and the limits of dynamic property updates.
- Build a strongly typed repository on `VaultKeyValueOperations` and handle missing-secret, authorization, and network errors.
- Use `@Secret`, `@Id`, `@Version`, `CrudRepository`, and `@EnableVaultRepositories` when a Spring Data repository fits.
- Choose policies, observability, integration tests, and lifecycle strategies for each approach.

> Examples target **Spring Vault 4.1.x** and compatible Spring Data versions. Many types and contracts existed in earlier versions, yet auto-configuration changes across Spring Boot/Spring Cloud releases. Verify your project's dependencies/BOM before copying code.

## 1. One Vault core, three access patterns

`VaultOperations` is the synchronous Vault operations contract; `VaultTemplate` is the standard implementation. Layers above can consume data differently depending on purpose:

```mermaid
flowchart TB
    APP["Java / Spring application"]
    APP --> CONFIG["Application configuration"]
    APP --> BIZ["Business services"]
    CONFIG --> PROPS["VaultPropertySource / @VaultPropertySource"]
    CONFIG --> LEASE["LeaseAwareVaultPropertySource"]
    BIZ --> CUSTOM["Custom repository adapter"]
    BIZ --> DATA["Spring Data Vault Repository"]
    PROPS --> CORE["VaultOperations / VaultTemplate"]
    LEASE --> SLC["SecretLeaseContainer"]
    SLC --> CORE
    CUSTOM --> KV["VaultKeyValueOperations / Versioned KV"]
    KV --> CORE
    DATA --> KVT["VaultKeyValueTemplate / VaultKeyValueAdapter"]
    KVT --> CORE
    CORE --> SESSION["SessionManager + ClientAuthentication"]
    CORE --> HTTP["HTTP transport + TLS"]
    HTTP --> VAULT["HashiCorp Vault"]
```

| Option | Target consumer | Best suited for | What must be controlled |
|---|---|---|---|
| `VaultPropertySource` | Spring `Environment` | Configuration needed at startup | Bootstrap order, precedence, missing secrets |
| `LeaseAwareVaultPropertySource` | `Environment` with mutable map | Properties backed by leased secrets | Renew/rotate, consumer updates, expiration events |
| Custom repository adapter | DTO/`Optional`/domain types | Secrets with custom contracts and error handling | KV v1/v2, permissions, TTL/caching, schema |
| Spring Data Vault Repository | Entities and `CrudRepository` API | CRUD on KV objects by ID with automatic mapping | Query limits, list performance, version/CAS |

One `VaultTemplate` instance can be shared across adapters within **the same workload identity and access boundary**. However, being able to invoke multiple API groups in Java does not mean the token is authorized for all of them: Vault evaluates **policies on the actual path** of every request.

## 2. VaultPropertySource brings secrets into Spring Environment

Spring Framework resolves configuration from `PropertySource` objects stored in `ConfigurableEnvironment`'s `MutablePropertySources`. `org.springframework.vault.core.env.VaultPropertySource` is an `EnumerablePropertySource<VaultOperations>`: it **reads a property map from Vault upon initialization** and exposes keys to `Environment`.

Suppose KV v2 is mounted at `secret`, and the logical secret at `payments/application` contains:

```json
{
  "jdbc": {
    "url": "jdbc:postgresql://db.internal/payments",
    "username": "payments_reader",
    "password": "<redacted>"
  },
  "feature": {
    "reconciliation": true
  }
}
```

When exposed as properties, nested maps can be **flattened** into keys like `jdbc.url`, `jdbc.username`, `jdbc.password`, and `feature.reconciliation`. These are the logical secret values, not the raw KV v2 JSON envelope containing `data.data` and version metadata.

### 2.1. Registering directly in Java

With a configured `VaultOperations`, you can register the property source into `Environment`:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.env.VaultPropertySource;

public final class PaymentVaultEnvironment {

    public static void register(
            ConfigurableEnvironment environment,
            VaultOperations vaultOperations) {

        VaultPropertySource source = new VaultPropertySource(
            "payments-vault",
            vaultOperations,
            "secret/payments/application"
        );

        // Place ahead of other sources when Vault should take precedence.
        environment.getPropertySources().addFirst(source);
    }
}
```

This is a **registration helper**; call it during bootstrap **before beans depending on those properties are created**. The `VaultPropertySource` constructor loads properties immediately, so `vaultOperations`, token acquisition, and TLS must already work at that point. Do not run it after singletons are bound and expect `@Value` or `@ConfigurationProperties` on them to update automatically.

Reading values:

```java
String jdbcUrl =
    environment.getProperty("jdbc.url");

Boolean enabled =
    environment.getProperty("feature.reconciliation", Boolean.class);
```

`environment` and beans reading it are Spring-managed components; examples never print passwords to stdout, logs, or HTTP responses.

### 2.2. Property source precedence

With `MutablePropertySources`, `addFirst(...)` places `VaultPropertySource` **ahead** of lower-priority sources; `addLast(...)` places it after them. If `jdbc.url` exists in both Vault and another source, **this ordering determines which value wins**.

```text
Spring Environment
  1. payments-vault           (added via addFirst)
  2. other configuration source
  3. default configuration
       |
       +-- getProperty("jdbc.url")
                |
             first matching value
```

Change precedence deliberately. Putting Vault at the top can override local values needed in tests; putting it at the bottom can let an insecure setting from another source beat a Vault-managed secret. When deployment relies strictly on precedence, choose centralized configuration and test actual ordering rather than depending on unpredictable `@Configuration` scanning order.

## 3. @VaultPropertySource: declarative registration

The `org.springframework.vault.annotation.VaultPropertySource` annotation connects Vault to `Environment` on a `@Configuration` class. It is a **different annotation** from the `org.springframework.vault.core.env.VaultPropertySource` class above, despite sharing the same simple name.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
    value = "secret/payments/application",
    propertyNamePrefix = "payments.",
    ignoreSecretNotFound = false
)
public class PaymentVaultPropertyConfiguration {
}
```

With this prefix, keys are exposed as:

```text
payments.jdbc.url
payments.jdbc.username
payments.jdbc.password
payments.feature.reconciliation
```

Beans can query `Environment`:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class PaymentConnectionSettings {
    private final Environment environment;

    public PaymentConnectionSettings(Environment environment) {
        this.environment = environment;
    }

    public String jdbcUrl() {
        return environment.getRequiredProperty("payments.jdbc.url");
    }
}
```

Here `getRequiredProperty(...)` fails explicitly if a required key is absent; never read or expose `payments.jdbc.password` just to verify connectivity. In production, validate schemas and restrict which components may access passwords. For dynamically changing data, design direct consumer updates rather than relying on a singleton bound once.

### 3.1. Important annotation attributes

| Attribute | Meaning | Default |
|---|---|---|
| `value` | One or more Vault paths to load | Required |
| `propertyNamePrefix` | Prefix prepended to every property key | Empty string |
| `ignoreSecretNotFound` | Ignore missing-secret errors when the source is truly optional | `true` |
| `vaultTemplateRef` | Bean name of `VaultTemplate` used to access Vault | `"vaultTemplate"` |
| `renewal` | Renewal/rotation policy for leased secrets | `Renewal.OFF` |

**Default warning:** `ignoreSecretNotFound = true` fits optional sources, whereas mandatory database credentials should usually set `false` or enforce fail-fast validation. Never turn TLS errors, `403`, or wrong paths into unsafe “default values”.

The annotation accepts multiple paths, creating sources in declaration order. Placeholders in paths are resolved from **already-registered property sources**:

```java
@VaultPropertySource(
    value = "secret/payments/${spring.profiles.active:default}",
    propertyNamePrefix = "payments."
)
class ProfileVaultConfiguration {
}
```

`spring.profiles.active` in this example must already be resolved when the annotation is processed; circular dependencies like “must read Vault to discover the endpoint/token needed to read Vault” will not resolve themselves.

### 3.2. KV v2: do not add data/ manually

When KV v2 is mounted at `secret`, the annotation normally receives:

```text
@VaultPropertySource("secret/payments/application")
                              ↑
               mount + logical path
```

**Do not put `secret/data/payments/application` in the annotation simply because the KV v2 HTTP API uses `data/`.** Spring Vault detects the KV mount version and applies the corresponding endpoint rules for this abstraction. Conversely, when using low-level `VaultOperations.read(...)`, `secret/data/payments/application` is the exact KV v2 API path you must write.

**Authorization note:** Spring Vault may query `sys/internal/ui/mounts/...` to detect mounts and KV versions; policies must permit mount discovery in real deployments alongside `read` capability on `secret/data/...`. Do not assume `read` on the data path alone suffices for every abstraction.

## 4. Does PropertySource auto-update when secrets change?

A standard `VaultPropertySource` **loads data at initialization**, not over a live streaming connection to Vault. Once an administrator writes a new KV v2 version, existing `VaultPropertySource` instances and already-initialized beans will not see the new value immediately.

Separate three concepts:

1. **Fetching/refreshing at the source:** querying Vault for the new secret version.
2. **Updating `Environment`:** whether the `PropertySource` backing map actually updates.
3. **Updating consumers:** whether `DataSource` beans, HTTP clients, or objects injected with `@Value` reconfigure themselves and active connections.

Even when a `PropertySource` receives fresh data, already-bound beans generally **do not rebind automatically**. Changing a password in a property source does not close existing pool connections or re-authenticate them. Configuration refresh requires a dedicated pipeline.

When using Spring Cloud Vault for **startup configuration**, you can integrate via Spring Boot Config Data:

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.service.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: payments-api
```

This is a **Spring Cloud Vault** approach, distinct from pure Spring Vault annotations. It requires dependencies, auth methods, bootstrap settings, and properties matching your Spring Cloud/Boot version. `spring.config.import` does not guarantee all beans hot-reload when secrets change.

## 5. LeaseAwareVaultPropertySource and leased secrets

For dynamic secrets like `database/creds/reporting`, Vault can return `lease_id`, `lease_duration`, and `renewable`. Spring Vault provides `org.springframework.vault.core.env.LeaseAwareVaultPropertySource` to obtain secrets via `SecretLeaseContainer` and update properties on **renew/rotate events**.

Example creating a source tracking a rotating secret, assuming a Spring-managed `SecretLeaseContainer`:

```java
import org.springframework.vault.core.env.LeaseAwareVaultPropertySource;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;

RequestedSecret requested =
    RequestedSecret.rotating("database/creds/reporting");

LeaseAwareVaultPropertySource source =
    new LeaseAwareVaultPropertySource(
        "reporting-dynamic-credentials",
        secretLeaseContainer,
        requested
    );
```

`secretLeaseContainer` is a bean with an established lifecycle/scheduler; this snippet only shows wiring the source, not a complete application. `LeaseAwareVaultPropertySource` receives updates via container events into a map updated from background threads; when a lease expires or is revoked, associated properties may be **removed from the map**.

At the annotation level, rotation can be requested with:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
    value = "database/creds/reporting",
    propertyNamePrefix = "reporting.",
    renewal = VaultPropertySource.Renewal.ROTATE,
    ignoreSecretNotFound = false
)
class ReportingDbCredentialsProperties {
}
```

`@VaultPropertySource`'s default renewal mode is `OFF`. With `RENEW`, the system tries to extend the current lease; with `ROTATE`, it can acquire a new secret when the current lease is no longer usable, subject to Vault rules and lease strategy. Do not interpret `ROTATE` as “create a new account on every property read”.

```mermaid
sequenceDiagram
    autonumber
    participant Vault as Vault Database engine
    participant Lease as SecretLeaseContainer
    participant Source as LeaseAwareVaultPropertySource
    participant Consumer as DataSource / connection pool
    Lease->>Vault: Read database/creds/reporting
    Vault-->>Lease: username/password + lease_id/TTL
    Lease->>Source: SecretLeaseCreatedEvent
    Note over Source: Updates property map
    Lease->>Vault: Renew when permitted
    Vault-->>Lease: New TTL or error
    alt Cannot renew / rotation needed
        Lease->>Vault: Request new credentials
        Vault-->>Lease: username/password + new lease
        Lease->>Source: SecretLeaseRotatedEvent
    end
    Note over Source,Consumer: Does not update connection pool automatically
    Source-->>Consumer: App must apply new credentials explicitly
```

**Key takeaway:** the property map may update while `DataSource` still holds the username/password from initial startup. For dynamic database credentials, use lease callbacks/events or a credential-managing adapter to validate new connections, swap pools, and drain old connections cleanly.

The **Vault token** TTL (managed by `SessionManager`) and **dynamic secret** TTL (managed by `SecretLeaseContainer`) are two separate lifecycles. Renewing a token does not renew a database lease; renewing a lease does not replace a session token; PKI certificates carry their own expiration timestamps.

## 6. Custom repository adapters on VaultOperations

When secrets must be read **at runtime** with explicit typed contracts, a custom repository adapter is often easier to control than `PropertySource`. Such a repository does not need Spring Data; it is simply a Java class depending on the `VaultOperations` interface.

Example with KV v2 mounted at `secret` and logical path `payments/db`. DTO with a no-arg constructor and getters/setters for Jackson mapping:

```java
public final class PaymentDatabaseSecret {
    private String jdbcUrl;
    private String username;
    private String password;

    public PaymentDatabaseSecret() {}

    public String getJdbcUrl() { return jdbcUrl; }
    public void setJdbcUrl(String jdbcUrl) { this.jdbcUrl = jdbcUrl; }

    public String getUsername() { return username; }
    public void setUsername(String username) { this.username = username; }

    public String getPassword() { return password; }
    public void setPassword(String password) { this.password = password; }

    // Do not auto-generate toString() that could print password.
}
```

Adapter:

```java
import java.util.Optional;

import org.springframework.stereotype.Repository;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

@Repository
public class PaymentSecretsRepository {

    private final VaultKeyValueOperations kv;

    public PaymentSecretsRepository(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Optional<PaymentDatabaseSecret> findDatabaseConfig() {
        VaultResponseSupport<PaymentDatabaseSecret> response =
            kv.get("payments/db", PaymentDatabaseSecret.class);

        if (response == null || response.getData() == null) {
            return Optional.empty();
        }

        PaymentDatabaseSecret secret = response.getData();
        if (secret.getJdbcUrl() == null || secret.getUsername() == null
                || secret.getPassword() == null) {
            throw new IllegalStateException(
                "Vault secret payments/db is missing required fields");
        }

        return Optional.of(secret);
    }
}
```

Advantages:

- `PaymentSecretsRepository` does not build `/v1/secret/data/...` URLs. `opsForKeyValue("secret", KV_2)` knows the mount and KV v2 API.
- Business services receive `Optional<PaymentDatabaseSecret>` without knowing `VaultResponse` metadata details.
- `403`, timeout, and TLS errors still surface as access failures; only missing secrets map to `Optional.empty()` per the adapter contract.
- Validation, metrics, bounded TTL caching, and error control sit in one place.

**Avoid returning `Optional.empty()` for every exception.** A mandatory configuration secret rejected by policy must surface as an authorization/config error rather than pretending to be “not found”.

### 6.1. Reading specific versions and CAS

When workloads have KV v2 write permissions or multiple instances update the same secret, consider `VaultVersionedKeyValueOperations`:

```java
import java.util.Map;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Versioned;

VaultVersionedKeyValueOperations versioned =
    vaultOperations.opsForVersionedKeyValue("secret");

Versioned<Map<String, Object>> current =
    versioned.get("payments/db");

if (current != null) {
    // Inspect version and use the CAS-enabled write API
    // when concurrent lost updates must be prevented.
}
```

`vaultOperations` represents an injected bean. A plain `get → put` sequence is not a transaction; two instances can read the same version and overwrite each other. KV v2 supports CAS, so the repository must use the proper CAS API and expected version when safe concurrent updates are required.

## 7. Spring Data Vault Repository: from @Secret to CrudRepository

Spring Vault also supports **Spring Data repositories** for KV secrets engines via `VaultKeyValueTemplate`, `VaultKeyValueAdapter`, `VaultConverter`, and repository proxies. This is a **different abstraction** from the custom adapter above, even though both sit on `VaultOperations`.

```mermaid
flowchart TB
    SERVICE["Service"] --> REPO["PaymentSettingsRepository extends CrudRepository"]
    REPO --> PROXY["Spring Data repository proxy"]
    PROXY --> KVT["VaultKeyValueTemplate"]
    KVT --> ADAPTER["VaultKeyValueAdapter + VaultConverter"]
    ADAPTER --> VT["VaultOperations / VaultTemplate"]
    VT --> KV["Vault KV engine (v1 or v2)"]
```

Spring Data Vault repositories require Spring Data modules such as `spring-data-commons` and `spring-data-keyvalue` on the classpath, aligned with the Spring Vault/Spring Data BOM. They are **not** JPA repositories and have no server-side SQL query engine inside Vault.

### 7.1. Entities with @Secret and @Id

Example entity stored under mount `secret`, keyspace `payment-settings`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "payment-settings", backend = "secret")
public class PaymentSetting {

    @Id
    private String id;

    @Version
    private Long version;

    private String endpoint;

    public PaymentSetting() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public String getEndpoint() { return endpoint; }
    public void setEndpoint(String endpoint) { this.endpoint = endpoint; }
}
```

Here:

- `@Secret` marks an aggregate root persisted in Vault. `value` is the keyspace; `backend` is the mount path (typically defaulting to `secret`).
- `@Id` forms the path `keyspace/id`; Vault repositories require `String` identifiers.
- `@Version` is a numeric field enabling optimistic locking with KV v2 via CAS.
- Fields are serialized to JSON by `VaultConverter`. Do not confuse mapping metadata like `_class` with business secrets; evaluate type-mapping footprint and schema structure when sharing KV entries with non–Spring Data Vault applications.

### 7.2. Repository interface and repository scanning

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PaymentSettingsRepository
        extends CrudRepository<PaymentSetting, String> {

    List<PaymentSetting> findByIdStartsWith(String prefix);
}
```

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(
    basePackageClasses = PaymentSettingsRepository.class
)
public class VaultRepositoryConfiguration {
    // Requires a configured VaultOperations/VaultTemplate bean
    // along with compatible Spring Data dependencies.
}
```

Once configured, services can call:

```java
PaymentSetting setting = new PaymentSetting();
setting.setId("payments-gateway");
setting.setEndpoint("https://gateway.internal");

repository.save(setting);
PaymentSetting loaded = repository.findById("payments-gateway")
    .orElseThrow();

repository.deleteById("payments-gateway");
```

With KV mount `secret`, keyspace `payment-settings`, and ID `payments-gateway`, the entry corresponds to logical path `payment-settings/payments-gateway`. Spring Vault uses mount discovery to detect KV v1/v2 and map API paths accordingly.

**Permission note:** repositories require policies covering read/write/delete as well as **metadata listing** if queries, `findAll`, or `count` are used. They may also query `sys/internal/ui/mounts/...` for mount discovery. A token with only `read` on a single secret is usually insufficient for `findAll()`, ID-prefix queries, or `count()`.

## 8. Query limits and optimistic locking in repositories

Vault KV is **not an arbitrary query database**. Spring Data Vault translates query methods into **listing IDs under the keyspace**, filtering IDs, and potentially fetching secrets client-side for sorting or pagination. Supported predicates center on the `@Id` property; do not assume JPA-like method names create server-side indexes or filters.

Reasonable example:

```java
List<PaymentSetting> matching =
    repository.findByIdStartsWith("payments-");
```

This is not an SQL `WHERE id LIKE 'payments-%'` query executed on Vault. On large keyspaces, listing and reading costs can be substantial, especially when sorting or pagination pulls many entries into client memory.

| Need | Is a repository suitable? | Notes |
|---|---|---|
| Lookup by known ID | Yes | Use `findById` or a KV adapter |
| CRUD on small configuration objects | Yes | Verify policies, KV version, and mapping |
| Filtering by ID prefix | With limits | May require listing the keyspace; not a server-side index |
| Searching by arbitrary password/status fields | Not optimal | Vault has no general query engine |
| Large pagination and multi-field sorting | Evaluate carefully | May fetch many IDs/secrets to the client |
| Multi-aggregate transactions | No | Use an appropriate database when ACID is required |

### 8.1. @Version and CAS in KV v2

In KV v2, entities with `@Version` let Spring Data Vault send CAS on writes and reject updates if the stored version differs from the expected version.

```java
PaymentSetting first = repository.findById("payments-gateway")
    .orElseThrow();
PaymentSetting stale = repository.findById("payments-gateway")
    .orElseThrow();

first.setEndpoint("https://gateway-v2.internal");
repository.save(first);

stale.setEndpoint("https://gateway-stale.internal");
// May throw OptimisticLockingFailureException
// because stale holds an outdated version:
repository.save(stale);
```

The resolution is to re-read the latest version, reconcile changes, and apply bounded merge/retry per business rules. Never swallow optimistic locking failures and overwrite data with an unversioned write.

### 8.2. KV v2 delete does not mean destroying all versions

In KV v2, Spring Data Vault's delete uses the secrets engine's `DELETE` semantics, typically **soft-deleting the current version** rather than permanently erasing full version history. Destroying metadata or versions requires separate Vault APIs and elevated privileges; do not issue destroy operations inside ordinary CRUD repositories.

When mapping an entity and calling `save(...)`, Spring Data Vault may **rewrite the entire entry**. Unmapped fields added by external tools risk being lost on save. When secrets are shared across multiple systems, define explicit schema/versioning contracts to prevent data loss.

## 9. Comparing PropertySource and Repository in production

The primary difference is **when data is consumed**:

| Question | PropertySource | Repository |
|---|---|---|
| When is Vault called? | Typically at bootstrap/source initialization | When services invoke repository methods |
| Where do results live? | `Environment` and optionally bound into beans | DTOs/entities/`Optional` per method |
| Must it be configured before Spring beans? | Usually yes | Not necessarily |
| Version/CAS handling | Not a write API | Supports versioned KV or `@Version` |
| Query by ID | Not its primary purpose | Yes, within Vault KV limits |
| Lease/rotate | Uses `LeaseAwareVaultPropertySource` and container | Integrate lease lifecycle explicitly for dynamic data |
| Common pitfall | Bound beans do not auto-refresh when source changes | Entity overwrites, costly scans, overly broad list permissions |
| Best used for | Bootstrap secrets/config that change infrequently | Runtime data access with clear business contracts |

An effective design **combines them selectively**: Spring Cloud Vault/PropertySource loads minimal bootstrap config; repository adapters fetch runtime app secrets on demand; dedicated lease containers/consumers manage dynamic credentials. Never force every secret category through a single abstraction.

### Beware of bootstrap circular dependencies

If `VaultPropertySource` needs a TLS truststore, endpoint, or login credential **that lives inside the very secret it is trying to read**, the application hits a dependency cycle:

```mermaid
flowchart LR
    INIT["Create Vault client"] --> NEED["Needs endpoint, CA, workload identity"]
    NEED --> SECRET["Tries to read from Vault PropertySource"]
    SECRET --> INIT
```

Endpoints, CA bundles, workload identities, and bootstrap secrets must be supplied via a **trusted mechanism available before connecting to Vault** (e.g., infrastructure configuration, service accounts, securely mounted keystores). Only then can Vault supply application secrets.

## 10. Least privilege and error classification

A token reading KV v2 configuration `secret/payments/application` needs the capability on the **actual API path**:

```hcl
path "secret/data/payments/application" {
  capabilities = ["read"]
}
```

For CRUD repositories over `payment-settings/*`, tailor policies specifically to used operations: `read`, `create`/`update`/`delete`, or `list` on KV v2 metadata when needed. Never grant write permissions to read-only config consumers, and never use a root token “just to get it working”.

PropertySource/repository layers may query mounts via `sys/internal/ui/mounts/...`. Inspect Vault audit logs and version-specific policy requirements, granting discovery only for needed mounts; avoid opening all of `sys/*`.

| Situation | Detection layer | Recommended action |
|---|---|---|
| Secret does not exist | `VaultPropertySource` or KV read | If mandatory: fail startup/throw; if optional: handle intentional absence |
| `403` due to policy or token | Vault auth/authorization | Inspect workload identity, token TTL, path, namespace, capability |
| `404` due to wrong KV v1/v2 mount | HTTP/Vault operations | Check logical path, mount, and discovery; do not merely retry |
| TLS handshake or hostname error | HTTP transport | Fix truststore/certificate; never disable TLS verification |
| Timeout/`5xx` | Network/Vault | Bounded read retries; track latency and total deadline |
| KV v2 write CAS conflict | Repository/versioned KV | Re-read and handle contention; never overwrite blindly |
| Lease expired/rotated | Lease-aware property source/container | Update consumers; transition readiness and pools |

**Never log secret values**, even when debugging `PropertySource` or `VaultResponse`. Sensitive items include KV passwords, Kubernetes JWTs, AppRole secret IDs, `X-Vault-Token`, lease IDs, and PKI private keys. Emit metrics by operation group, status, latency, and retry/renew counts; avoid high-cardinality tags containing sensitive secret paths.

### Retries and consistency

A `findById` call is a read and can usually retry briefly on transient Vault failures. By contrast, `save`/`delete` or dynamic credential issuance have side effects: a timeout after sending the body **does not prove the server did not execute it**. Retry designs must account for CAS, idempotency, and indeterminate outcomes.

In multi-instance deployments, a property source loaded at startup on one instance may hold a different version than an instance started later. When uniform configuration versions are mandatory during rollouts, use version pinning or coordinated rollouts rather than assuming all instances update simultaneously.

## 11. Unit and integration testing

### 11.1. Unit testing custom adapters

Mock `VaultOperations` and `VaultKeyValueOperations` to verify the repository selects mount `secret`, backend `KV_2`, and logical path `payments/db`. Cases:

1. `get` returns valid DTO → `Optional` contains data.
2. `get` returns `null` → `Optional.empty()`.
3. DTO missing `jdbcUrl`/`username`/`password` → explicit schema error.
4. Vault denies access or times out → propagates error without converting to `Optional.empty()`.

These unit tests **do not** prove Vault's mount is KV v2 or that the token has real policies; integration tests verify those contracts.

### 11.2. Testing PropertySource precedence

Using `MockEnvironment`/`ConfigurableEnvironment`, register two property sources containing the same key at different positions and verify `getProperty(...)` returns the higher-precedence value. Never place real passwords in test fixtures or assertions.

Startup tests should also cover:

- Missing mandatory secret with `ignoreSecretNotFound=false`.
- Annotation with `propertyNamePrefix` flattening nested JSON to expected keys.
- Duplicate keys across sources respecting required precedence.
- Vault bootstrap not depending on secrets obtainable only after login.

### 11.3. Integration testing with dev/test Vault

Provision an isolated test Vault with KV v2 mounted at `secret`, dummy data, and least-privilege tokens:

| Scenario | Expectation |
|---|---|
| `@VaultPropertySource("secret/payments/application")` | Loads properties cleanly without adding `data/` |
| KV2 nested JSON | Flattens into `jdbc.url` or `payments.jdbc.url` per prefix |
| Insufficient mount discovery permissions | Clear error inspecting `sys/internal/ui/mounts/...`; never bypass with root token |
| Repository `save/findById` | Maps `@Secret`/`@Id` to the right logical path |
| `findByIdStartsWith` | Returns matching IDs; measure list/read request counts |
| Concurrent updates with `@Version` | Raises optimistic locking conflict |
| `deleteById` on KV v2 | Verifies soft delete rather than assuming all versions are destroyed |
| Wrong KV2 path vs. `403` policy | Both error categories distinguished cleanly |
| Dynamic `LeaseAwareVaultPropertySource` | Updates property map on lease rotation; consumer swaps credentials separately |
| Network/TLS/timeout failures | Logs no tokens/secrets; requests fail within bounded time |

Never use production databases or root tokens as workload identities in tests. For dynamic leases, use short TTLs in test Vault and wait on **bounded conditions** rather than arbitrary `Thread.sleep` calls. Clean up test secrets, tokens, and leases afterward.

## 12. Practice exercise: configuration and repositories for payments-api

**Scenario:** `payments-api` runs on Kubernetes. Vault is served over HTTPS with KV v2 mounted at `secret`. Two data groups exist:

- **Bootstrap configuration:** `secret/payments/application` holds `jdbc.url`, service name, and feature flags, loaded via PropertySource.
- **Business secrets:** `secret/payments/db` holds sensitive database credentials accessed through a `VaultKeyValueOperations` adapter. Another metadata config group is managed via a Spring Data Vault repository `PaymentSettingsRepository`.

### Implementation steps

1. Configure workload authentication using a Kubernetes service account or equivalent; ensure TLS CA and Vault endpoint are ready before loading PropertySource.
2. Add `@VaultPropertySource(value="secret/payments/application", propertyNamePrefix="payments.", ignoreSecretNotFound=false)`; verify `Environment.getRequiredProperty("payments.jdbc.url")`.
3. Implement `PaymentSecretsRepository` returning `Optional<PaymentDatabaseSecret>`; distinguish missing data from policy/TLS errors.
4. Declare a `@Secret` entity and `CrudRepository` for keyspace `payment-settings`, enabling `@EnableVaultRepositories` with compatible Spring Data dependencies. Test `findById` and `findByIdStartsWith`.
5. Perform two concurrent updates on the same KV v2 ID with `@Version` to observe optimistic locking.
6. Call `deleteById` and inspect version history/metadata on test Vault; explain why delete is not destroy.
7. If switching to dynamic database credentials, use `LeaseAwareVaultPropertySource`/`SecretLeaseContainer`; design a safe pool-update callback rather than assuming `@Value` auto-refreshes.
8. Verify policies for data paths, metadata/list, and mount discovery; monitor request counts/latency without logging secret contents.

### Self-check questions

1. Why must `VaultPropertySource` initialize before configuration-dependent beans, whereas a repository can call Vault at runtime?
2. With KV v2, why does `@VaultPropertySource("secret/payments/application")` omit `data/`?
3. Is `ignoreSecretNotFound=true` appropriate for a mandatory database password?
4. When `LeaseAwareVaultPropertySource` updates a password, why might an already-initialized `DataSource` keep using the old password?
5. Does Vault execute `findByIdStartsWith(...)` as an indexed query?
6. Why does `@Version` prevent concurrent overwrites in KV v2, while `CrudRepository.deleteById(...)` does not permanently destroy all versions?
7. Which APIs require policies beyond `secret/data/...` when Spring Vault performs mount discovery or repository listing?
8. When should you choose a custom repository adapter over a Spring Data Vault repository?

**Key takeaway:** `PropertySource` brings secrets into **Spring configuration**, whereas repositories express **data access contracts** over `VaultOperations`. `VaultPropertySource` fits bootstrap config; `LeaseAwareVaultPropertySource` integrates lease lifecycles without auto-updating beans or pools; KV adapters and Spring Data Vault fit runtime ID-based reads/writes. Pick the abstraction based on consumption timing, permissions, KV v1/v2 semantics, and update requirements.

## References

- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html).
- [Spring Vault — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html).
- [Spring Vault API — VaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/VaultPropertySource.html).
- [Spring Vault API — LeaseAwareVaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html).
- [Spring Vault API — @VaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.html).
- [Spring Vault API — @EnableVaultRepositories](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html).
- [Spring Vault API — VaultKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html).
- [Spring Vault API — VaultKeyValueTemplate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/core/VaultKeyValueTemplate.html).
