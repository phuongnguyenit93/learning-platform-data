# Accessing Typed Data via SecretAccessor

## 1. The Problem: When a Secret Changes, Java Data Must Change Too

In **SPRING_VAULT**, Java applications use HashiCorp Vault to fetch database login credentials, read KV secrets, request Transit encryption, or issue PKI certificates. With **dynamic secrets** (such as database credentials), Vault can generate a new `username` and `password` after a lease lifecycle. If the application only reads a `Map<String, Object>` at startup and keeps those values forever, components like connection pools will keep using old credentials after rotation.

Starting with **Spring Vault 4.1**, `ManagedSecret` supports declaring managed secrets and receiving a callback when new data is issued. The callback receives **`ManagedSecret.SecretAccessor`** to access secret fields with explicit data types. As a result, key reading, value validation, and consumer updates stay close together instead of scattering `Map` casts across the application.

After this lesson, you will know how to:

- Identify exactly which API `SecretAccessor` belongs to, when the callback is invoked, and how it connects to `ManagedSecret`/`SecretLeaseContainer`.
- Read `String`, `int`, `long`, and optional types; choose required vs. default-value methods based on the data contract.
- Convert `SecretAccessor` into domain types such as `UsernamePassword` or a custom Java `record`.
- Update secret-consuming components on initial issuance or rotation, while handling errors, readiness, and lease management.
- Test mapping, rotation, auth tokens, policies, and credential protection when logging.

> Version scope: `ManagedSecret` along with `ManagedSecret.SecretAccessor` are **Spring Vault 4.1+** APIs. In older versions, use `SecretLeaseContainer`/lease events or an equivalent mechanism; do not assume every Spring Cloud Vault project already includes `ManagedSecret`.

## 2. Where Does `SecretAccessor` Fit in the Rotation Architecture?

`ManagedSecret.SecretAccessor` is a **nested interface inside `org.springframework.vault.core.lease.ManagedSecret`**. It is not Spring Data Vault's `SecretDocumentAccessor`, nor is it a `VaultTemplate` for calling Vault APIs directly. Its role is to **read the data of a newly received secret** inside a `ManagedSecret` callback.

```mermaid
flowchart TD
    A[Vault database secrets engine] -->|Credentials + lease| B[SecretLeaseContainer]
    B -->|Secret created / rotated| C[SecretsRegistry / ManagedSecret]
    C -->|Callback with SecretAccessor| D[Extract and type-check]
    D --> E[UsernamePassword or domain record]
    E --> F[Credential consumer / connection pool]
    G[SessionManager / workload authentication] -->|Vault token| B
```

| Component | Responsibility | What Not to Confuse It With |
| --- | --- | --- |
| `VaultTemplate` / `VaultOperations` | Sends requests with a Vault token to read secrets, call Transit/PKI, or other APIs. | Does not automatically update every Java object that previously received a secret. |
| `SecretLeaseContainer` | Requests secrets, tracks leases, schedules renewals, and emits events when secrets are issued/rotated/expired. | Renewing a lease **does not** mean creating new credentials. |
| `SecretsRegistry` | Accepts secret registrations and coordinates with lease-management infrastructure. | Not a password store for business logic to query arbitrarily. |
| `ManagedSecret` | Declares a secret path and callback delivering new data to consumers. | Merely creating the bean does not guarantee the callback runs unless registered and started by a registry/container. |
| `ManagedSecret.SecretAccessor` | Provides methods to read values inside callbacks by key/type. | Not an object for calling Vault or renewing leases. |
| `ManagedSecret.UsernamePassword` | Specialized type extracting username/password via `SecretAccessor`. | Does not automatically replace a datasource or close old connections. |

A `ManagedSecret` is a `SecretRegistrar`. Once registered with an active registry, it observes events and invokes the **secrets consumer** when receiving initial data and when a secret is re-issued due to rotation. **Successful renewals that do not change values** primarily extend the current secret's lease; do not treat each renewal as a callback carrying a new password.

```mermaid
sequenceDiagram
    participant App as Java application
    participant Registry as ManagedSecret / Registry
    participant Lease as SecretLeaseContainer
    participant Vault as Vault + DB engine
    participant Pool as Credential consumer

    App->>Registry: Register ManagedSecret.rotating(path, callback)
    Registry->>Lease: Register secret path
    Lease->>Vault: GET /v1/database/creds/payments-readonly
    Vault-->>Lease: data.username/password, lease metadata
    Lease-->>Registry: New secret created
    Registry->>Pool: Callback SecretAccessor → Java type
    Note over Lease,Vault: Renew extends current lease while eligible
    Lease->>Vault: Fetch new secret on rotation
    Vault-->>Lease: Credentials B + lease B
    Lease-->>Registry: New secret event
    Registry->>Pool: Callback with Credentials B
```

## 3. From Vault JSON to `SecretAccessor`

Example `payments-readonly` role of the database secrets engine, mounted at `database/`:

```http
GET /v1/database/creds/payments-readonly HTTP/1.1
X-Vault-Token: <workload-token>
```

Abbreviated response showing structure:

```json
{
  "lease_id": "database/creds/payments-readonly/example-lease",
  "lease_duration": 1200,
  "renewable": true,
  "data": {
    "username": "v-payments-42",
    "password": "<redacted>"
  }
}
```

The callback `ManagedSecret.rotating("database/creds/payments-readonly", secrets -> ...)` reads the **`username`** and **`password`** keys inside the secret's data. `SecretAccessor` gives access to those keys; lifecycle metadata like `lease_id` and `lease_duration` in the outer response envelope should not be assumed to be readable directly via `getString("lease_id")`.

| Vault Structure | Appropriate Java API | Meaning |
| --- | --- | --- |
| `data.username` | `secrets.getRequiredString("username")` | Required field; fails if missing/null. |
| `data.password` | `secrets.getRequiredString("password")` or `secrets.as(UsernamePassword::from)` | Secret field requiring protection. |
| `data.port` if engine returns a number | `secrets.getInt("port")` / `getInt("port", 5432)` | Choose required or default based on contract. |
| Response `lease_duration` | `SecretLeaseContainer`/lease metadata | Renewal and rotation schedule, not arbitrary business data. |
| Response `lease_id` | Spring Vault lease-management infrastructure | Used for renew/revoke per granted permissions; keep internal. |

If the data comes from KV v2, the HTTP structure is `data.data` and includes versions/metadata. For static KV, you typically use `opsForKeyValue(mount, KV_2)` or an appropriate mapping. **`SecretAccessor` in `ManagedSecret` was introduced for lifecycle-managed secrets**, especially dynamic credential rotation; it does not replace all KV v2, Transit, or PKI read APIs.

## 4. Table of Typed Data Access Methods

Spring Vault 4.1 Javadoc describes the methods on `ManagedSecret.SecretAccessor`:

| Method | Return Type / Behavior | When to Use |
| --- | --- | --- |
| `get("key")` | `Object` or `null` | When you need to inspect the actual runtime type before handling. |
| `get("key", Class<T>)` | `T` or `null` | Accessing a specific type, e.g., `String.class`; still check for `null`. |
| `getRequired("key", Class<T>)` | `T`, throws if missing/null | Required schema field; never silently skip. |
| `getString("key")` | `String` or `null` | Optional text value. |
| `getRequiredString("key")` | `String`, throws if missing/null | Required `username`, `password`. |
| `getString("key", defaultValue)` | `String` with fallback | Optional property, such as a default schema name. |
| `getString("key", Supplier<String>)` | `String`; computes default when missing | Fallback computed lazily at use time. |
| `getInt("key")`, `getLong("key")` | Required `int` / `long` | Extra TTL or numeric value actually present in the secret. |
| `getInt("key", defaultValue)`, `getLong("key", defaultValue)` | Number with fallback | Optional field in the data contract. |
| `as(Function<SecretAccessor, P>)` | `P` returned by mapper | Converts all secret data into a custom object/domain type. |

Overloads taking `IntSupplier` and `LongSupplier` also exist for lazily computed numeric defaults. For **required** methods, `NoSuchElementException` is thrown when the key is missing or has a `null` value. For typed retrieval methods, if the actual value type is incompatible, handle the conversion error rather than expecting the API to coerce every string into a number. Providing a `defaultValue` applies only when the value is absent/null; do not use fallbacks to mask misconfigurations or wrong types.

**Two rules to avoid bugs:** Essential fields such as a database password must use `required` and check for blankness if the domain forbids it; only optional fields such as `schema` should consider defaults. `getString("password", "guest")` can cause an application to silently use an unintended credential when Vault returns a response without a password.

## 5. Reading Username/Password via the Built-in Type

Spring Vault provides `ManagedSecret.UsernamePassword` to wrap the common field pair. It has `getUsername()`, `getPassword()`, `applyTo(...)`, and the `from(SecretAccessor)` factory.

```java
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.UsernamePassword;

ManagedSecret managed = ManagedSecret.rotating(
    "database/creds/payments-readonly",
    secrets -> secrets.as(UsernamePassword::from)
        .applyTo((username, password) -> {
            // username: String; password: CharSequence
            // Deliver data to the component consuming the secret.
            credentialsConsumer.install(username, password);
        })
);
```

`UsernamePassword.from(...)` validates that both fields are present; if username or password is missing, it may throw `IllegalStateException`. `getPassword()` returns **`CharSequence`**, whereas `getUsername()` returns `String`. Only convert the password to `String` when the consuming library genuinely requires it; never print `toString()` of an object holding secrets to logs.

An alternative direct read when you do not need a wrapper:

```java
ManagedSecret managed = ManagedSecret.rotating(
    "database/creds/payments-readonly",
    secrets -> {
        String username = secrets.getRequiredString("username");
        String password = secrets.getRequiredString("password");
        credentialsConsumer.install(username, password);
    }
);
```

`credentialsConsumer` in both snippets is an **application-implemented interface**, not a default Spring Vault bean. It must ensure credentials are swapped for the database, HTTP client, or domain adapter in a manner suited to that component. To declare it as a Spring bean, you can write:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.UsernamePassword;

@Configuration
class DatabaseCredentialConfiguration {

    @Bean
    ManagedSecret paymentsCredentials(CredentialConsumer consumer) {
        return ManagedSecret.rotating(
            "database/creds/payments-readonly",
            secrets -> secrets.as(UsernamePassword::from)
                .applyTo(consumer::install)
        );
    }
}

interface CredentialConsumer {
    void install(String username, CharSequence password);
}
```

The `ManagedSecret` bean must be **registered with the `SecretsRegistry`/`SecretLeaseContainer` infrastructure** and receive events. When a configuration extends `AbstractVaultConfiguration`, `SecretRegistrar` beans can be registered before the container runs. With Spring Boot/Spring Cloud Vault, verify the actual auto-configuration of your version; do not create multiple containers rotating the same secret path. The bean example above focuses on typed data reading and does not implement a full connection pool itself.

## 6. Mapping to an Application-Defined Java Record

`UsernamePassword` fits basic database credentials. However, a secret might also carry `host`, `port`, `schema`, or backend-customized properties. You can map it into an **immutable object** to validate the data contract once at the secret ingestion boundary.

```java
import java.util.function.Consumer;
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.SecretAccessor;

record DatabaseCredential(
    String username,
    String password,
    String host,
    int port,
    String schema
) {
    static DatabaseCredential from(SecretAccessor s) {
        String username = s.getRequiredString("username");
        String password = s.getRequiredString("password");
        String host = s.getRequiredString("host");
        int port = s.getInt("port", 5432);
        String schema = s.getString("schema", "public");

        if (username.isBlank() || password.isBlank() || host.isBlank()) {
            throw new IllegalArgumentException("Secret contains blank required field");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Secret port is invalid");
        }
        return new DatabaseCredential(username, password, host, port, schema);
    }
}

Consumer<DatabaseCredential> onNewCredential = credential -> {
    // Verify connection and hand off credential to the application consumer.
};

ManagedSecret managed = ManagedSecret.rotating(
    "database/creds/custom-role",
    secrets -> onNewCredential.accept(secrets.as(DatabaseCredential::from))
);
```

This snippet illustrates an **operator-defined secret structure**; the default database secrets engine typically returns only `username` and `password`, so `host`/`port` might not exist and must come from another trusted configuration source. Do not call `getRequiredString("host")` on a standard dynamic database response if the backend does not actually emit that field.

A `record` auto-generates a `toString()` containing all fields; **never log a record containing a password**, pass it as a metric label, or cache it beyond the lease lifetime. In production code, you can separate types holding `CharSequence` or a password wrapper to reduce copying; even so, JDBC drivers usually require strings and there is no guaranteed way to wipe all copies from JVM memory.

A dedicated conversion pattern unifies **schema validation**: if `port` is a string `"5432"` in some backend while code expects `int`, define an explicit parser/validator or fix the data source rather than expecting `getInt` to coerce strings across all versions.

## 7. Using `SecretAccessor` When Rotation Occurs

For a lease with `lease_duration=1200` and `renewable=true`, three distinct things can happen:

| Event | Credential Data | Role of the `ManagedSecret` Callback |
| --- | --- | --- |
| Secret issued initially | Receives `username/password` A | Delivers A to the consumer once data arrives. |
| Lease A renewal succeeds | Still uses the same A, only extends lease duration | No need to change password; the callback for **new secrets** must not be interpreted as running on every renewal. |
| Lease A cannot be renewed / rotates | Vault issues credentials B with a new lease | Callback runs again with `SecretAccessor` containing B to update the consumer. |

`ManagedSecret.rotating(...)` uses `SecretLeaseContainer`'s rotation mechanism. Spring Vault has an expiry threshold and a task schedule; the new secret may be fetched **after the old lease expires/is considered expired**. If the application requires pre-deadline cutover with zero-disruption guarantees, you need a mechanism to pre-fetch credentials B and switch resources to B before A expires. Never infer that the callback automatically performs zero-downtime cutover simply because it is named `rotating`.

A connection pool is a classic example: calling `dataSource.setUsername(...)` and `setPassword(...)` does not necessarily change credentials on already-open connections or force all future connections to use the new values depending on pool internals. A clearer approach for high-availability systems is:

1. Receive B via the callback or an intentional prefetch workflow, validating fields via `SecretAccessor`.
2. Create and health-check pool B using B; mark B ready only when a new connection actually succeeds.
3. Route new connection acquisitions to pool B; wait for transactions currently using A to finish within a bounded timeout.
4. Close pool A and revoke lease A when safe, per application policy.

Diagram for an early-cutover pool strategy:

```mermaid
flowchart LR
    A[Secret A + lease A] --> P[Pool A serving traffic]
    B[Secret B + lease B] --> Q[Pool B created and health-checked]
    P --> C{Is B ready?}
    Q --> C
    C -- Yes --> D[Switch datasource for new requests]
    D --> E[Drain and close pool A]
    E --> F[Revoke lease A when safe]
    C -- No --> G[Alert, bounded retry before deadline]
```

**`SecretAccessor` handles typed data; rotation orchestration is the responsibility of the application's resource-management component.** Conflating these two responsibilities without defining the pool lifecycle easily leads to wrong passwords, dropped connections, or resource leaks when Vault re-issues secrets.

## 8. Checking Bootstrap Conditions and When the Callback Runs

`ManagedSecret` depends on the **lifecycle** of `SecretLeaseContainer`. Spring may start the container only after beans are initialized. This creates a startup ordering problem: another component using credentials inside `@PostConstruct` or `InitializingBean.afterPropertiesSet()` may run **before** `ManagedSecret` receives the initial secret.

Therefore you must:

- Ensure the registry/container is created, receives registrations before startup, and listeners are attached in time.
- Order initialization between secret management and the datasource/client needing credentials. Verify the corresponding `AbstractVaultConfiguration` or Spring Cloud Vault setup.
- Design a readiness gate: do not allow the application to serve database-dependent requests before valid credentials exist and the pool has been verified.
- Handle cases where Vault is temporarily unavailable at startup, tokens fail, or policies lack `read` on `database/creds/payments-readonly`.
- When the application shuts down, stop fetching new secrets, release pools, and revoke per requirements/policy; not every application needs to be granted broad revoke permissions.

If the system runs multiple replicas, each replica should have its own credential mechanism or an approved distribution strategy. Do not assume a secret update on one instance triggers callbacks simultaneously on all instances. Workload tokens and per-session issued leases must be managed independently, especially when a session token expires or is revoked.

## 9. Error Handling for Callbacks and `ManagedSecret`

`ManagedSecret` has an overload accepting an **error callback**:

```java
ManagedSecret managed = ManagedSecret.rotating(
    "database/creds/payments-readonly",
    secrets -> {
        var credentials = secrets.as(UsernamePassword::from);
        credentials.applyTo(credentialsConsumer::install);
    },
    error -> {
        // Do not log errors together with sensitive credentials/payloads.
        rotationHealth.markFailed();
        metrics.incrementCredentialRotationFailure();
    }
);
```

`rotationHealth` and `metrics` are **application-defined** components; they are not Spring Vault classes. The error callback is where problems are surfaced to observability infrastructure; never swallow errors and continue treating new credentials as valid. If the consumer callback throws an exception halfway through, ensure the datasource state is not left half-updated (new username, old password). Design a complete credential object and swap atomically whenever possible.

| Scenario | What Can Happen | How to Handle |
| --- | --- | --- |
| Missing `password` field | `UsernamePassword.from` throws during mapping. | Block cutover, alert, and inspect response/role; never use a default password. |
| Wrong `port` type | `getInt` mismatches backend data. | Fix schema/parser, retain previous resource if still valid. |
| Vault returns `403` when issuing new secret | Token/ACL on `database/creds/<role>` invalid. | Check workload authentication, session token, and Vault policy. |
| Lease near max TTL | Renewal does not extend enough; rotation may arrive late. | Prefetch B early and reserve time for pool creation; measure actual timings. |
| Pool B fails to connect | Credentials match schema but database is unready. | Health-check B before cutover; bound retries, do not revoke A prematurely. |
| Secret rotated but token revoked | New lease may also be affected via token relationship. | Check session lifecycle, re-login, and request a new secret. |
| Callback or listener fails | Risk of application state remaining stale. | Set readiness/degraded state appropriately, record and alert without secrets. |

Never log passwords, Vault tokens, SecretIDs, JWTs, the full secret `Map`, or `DatabaseCredential.toString()`. Also restrict `lease_id`, accessors, and request bodies from traces/metrics. Keep only permitted role/path names, HTTP status, timestamps, and error categories; correlate via sanitized request IDs.

## 10. When to Use `SecretAccessor` vs. Other APIs

| Need | Appropriate Spring Vault API | Notes |
| --- | --- | --- |
| Dynamic database credentials with rotation callback | `ManagedSecret.rotating(...)` + `SecretAccessor` | Requires registry/container, schema mapping, and credential-swapping consumer. |
| Typed reading of username/password | `secrets.as(UsernamePassword::from)` | Use only if the secret genuinely contains `username` and `password` keys. |
| Secret with custom domain schema | `secrets.as(CustomCredential::from)` | Validate all fields/ranges before passing downstream. |
| Manual lease management or fine-grained event tracking | `SecretLeaseContainer`, `RequestedSecret`, lease listeners | Suitable when handling `SecretLeaseCreatedEvent`, `SecretLeaseRotatedEvent`, or special errors/expiries. |
| Single-request read of static KV v2 secret | `VaultTemplate.opsForKeyValue(mount, KV_2)` | KV v2 uses `data/` paths and metadata/versions; no managed rotation needed unless required. |
| Encrypt/decrypt with Transit | `opsForTransit()` | Base64 `plaintext`/ciphertext payloads, not a username/password pair. |
| Issue/sign PKI certificates | `opsForPki(mount)` or `CertificateContainer` | Rotate certificates by X.509 validity; do not infer DB leases from certificates. |
| Manage Vault client token | `SessionManager`/reactive session manager | Token renewal/re-login is distinct from secret lease renewal. |

From an authorization perspective, the workload needs appropriate capabilities on the actual path, such as `read` at `database/creds/payments-readonly`. It does not need cluster-wide admin privileges. Logging in via Kubernetes/AppRole/AWS IAM only returns a token; the **token's ACL** determines whether reading that credential is permitted. Token expiration can cause associated leases to be revoked; therefore rotation and session lifecycle must be tested together.

## 11. Integration Testing and Monitoring

Practice against an isolated test Vault with a test database, a short-TTL role, and a minimal policy. Test both **reading the right fields** and **data actually being applied to the secret-consuming component**:

| Scenario | Expected Result to Verify |
| --- | --- |
| Initial secret issuance | Callback receives `SecretAccessor`, `UsernamePassword.from` reads username/password, consumer works. |
| Secret missing username | Mapping throws error; pool is not updated with blank credentials. |
| Secret missing password | No default fallback; reports error and lowers readiness per policy. |
| Secret adds an optional field | `getString(key, defaultValue)` falls back only when field is missing/null; valid domain record produced. |
| Wrong field type | Mapper catches before applying; logs permitted details and controls failure. |
| Lease renewal succeeds | Does not treat lease renewal as rotation generating a new username/password. |
| Secret rotation | New callback fires with B; consumer uses B instead of A. |
| Connection pool swaps credentials | New connections genuinely authenticate as B; A connections drain/close on schedule. |
| Token/ACL failure | Rejected at Vault auth or secrets engine and classified clearly. |
| Secret arrives late after startup | Readiness blocks business traffic until the pool has valid credentials. |
| Vault unavailable during rotation | Bounded retries and early warning; does not use A past expiration. |

In unit tests isolated to the mapper, you can use a fake `SecretAccessor` implementation returning preset values; that tests `getRequiredString`, `getInt`, and `as` without needing a real Vault. For **integration tests**, use a real Vault/database container or suitable test environment to verify TTL, rotation, and real connectivity; mocking callbacks alone does not prove Vault issued new credentials.

Metrics should measure time to receive new secrets, callback error counts, pool preparation and health-check duration, connections still using old credentials, cutover duration, renew/rotate failures, and token re-login counts. Never put username/password or SecretIDs into metric labels.

## 12. Case Study and Self-Check Questions

Application `billing-api` uses `ManagedSecret.rotating("database/creds/billing-role", ...)`. Vault returns `username` and `password`; the initial lease is 15 minutes and renewable. The application updates `HikariDataSource.setUsername/setPassword` in the callback and assumes all subsequent queries automatically use the new credentials. After the lease reaches max TTL, Vault issues set B, yet some requests still fail authentication.

**Analysis:**

1. `SecretAccessor` fulfilled its role of reading B's keys properly. That **does not guarantee** every physical connection in the pool was replaced.
2. Lease renewal does not change the password. The callback with B only occurs when a new secret/rotation is triggered under the configured mechanism.
3. Pool A may still contain old connections or create connections using cached settings; inspect the specific datasource implementation, drain, and swap pools if necessary.
4. If uninterrupted service near max TTL is required, **issue B early, health-check B, switch traffic, and close A**; do not rely solely on a rotation event after the lease expires.
5. Inspect token/session and Vault policies if issuing B fails, rather than assuming a Java mapping bug.

**Question:** Is `secrets.getString("password", "default")` appropriate? **No** for required credentials: a missing password must be treated as an error rather than falling back to a value outside Vault.

**Question:** Does `secrets.as(UsernamePassword::from)` immediately open a JDBC connection? **No.** It only converts data into a typed access interface; opening, replacing, and closing connections are performed by the consumer.

**Question:** Can `SecretAccessor` be retained as a global password store? You should not. Use it inside the callback to read/validate and pass values to a lifecycle-managed credentials manager; do not retain secret objects beyond their valid lifetime/usage conditions.

## 13. References and Implementation Principles

- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, `ManagedSecret`, `SecretRegistrar`, events, and TTLs.
- [`ManagedSecret` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.html): `rotating(...)`, callbacks, and registration with `SecretsRegistry`.
- [`ManagedSecret.SecretAccessor` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.SecretAccessor.html): full set of typed key access methods.
- [`ManagedSecret.UsernamePassword` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.UsernamePassword.html): `from`, `getUsername`, `getPassword`, `applyTo`.
- [HashiCorp Vault — Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases): issuing, renewing, and revoking dynamic database credentials.

When using **SPRING_VAULT**, follow the chain **Vault issues secret → ManagedSecret invokes callback → SecretAccessor reads typed values → validate data → update consumer → verify new connection**. Typed reading catches missing or malformed secrets right at the boundary; managing leases, max TTLs, sessions, and resource cutover determines whether the application maintains secure access across the entire rotation lifecycle.
