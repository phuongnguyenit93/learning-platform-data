# KV v1, KV v2 Paths, and Abstraction Conventions

## 1. Why does the same secret have multiple path styles?

In **Spring Vault**, a Java application can read HashiCorp Vault secrets via `VaultTemplate`/`VaultOperations` or bring KV values into Spring `Environment` as configuration sources via **Spring Cloud Vault**. When combining multiple API layers, a very common mistake is inserting an extra `data/` segment or omitting a required `data/` segment in the path.

Consider an `order-service` application that needs to read configuration at logical key `apps/order-service` in a KV secrets engine mounted at `secret/`.

- For **KV v1**, the HTTP read path is `secret/apps/order-service`.
- For **KV v2**, the HTTP read path is `secret/data/apps/order-service`.
- For **Vault CLI `vault kv get`** and **Spring Vault `VaultKeyValueOperations`**, the application typically passes **mount** `secret` and **logical path** `apps/order-service`. The abstraction selects the appropriate HTTP path based on the engine version.
- For **Spring Cloud Vault Config Data/PropertySource**, the application configures the mount and *context* (by application name, profile, or explicit path). The configuration integration handles KV v1/v2 access before exposing keys to `Environment`.

**Establish the convention from the start:** `mount path`, `logical secret path`, `KV HTTP API path`, and `Spring configuration property name` are four distinct concepts. They may contain similar strings, yet they are not arbitrarily interchangeable.

### An overall picture

```mermaid
flowchart TB
    A["Vault mount: secret"] --> B["Logical path: apps/order-service"]
    B --> C{"Which API reads it?"}
    C --> D["Vault KV v1 HTTP API"]
    C --> E["Vault KV v2 HTTP API"]
    C --> F["VaultKeyValueOperations"]
    C --> G["Spring Cloud Vault Config Data"]
    D --> H["GET /v1/secret/apps/order-service"]
    E --> I["GET /v1/secret/data/apps/order-service"]
    F --> J["kv.get('apps/order-service')"]
    G --> K["Resolve context, read Vault, expose PropertySource"]
    J -. select KV_1 .-> H
    J -. select KV_2 .-> I
    K -. per backend version .-> H
    K -. per backend version .-> I
```

In the diagram, `/v1/` is the **Vault HTTP API version**, present in both KV v1 and KV v2. It **does not indicate that the secrets engine is running KV v1**. The difference in KV v2 lies in API routes such as `data/` and `metadata/` after the mount name.

## 2. Three path layers to remember

| Concept | Example | Used by |
| --- | --- | --- |
| **KV mount** | `secret`, `kv-v1`, `kv-v2` | Vault operator enables the secrets engine here; client selects the backend |
| **Logical secret path / context** | `apps/order-service`, `order-service/prod` | `vault kv` CLI, `VaultKeyValueOperations`, and context configuration |
| **HTTP API path** | `secret/data/apps/order-service` | Raw `VaultOperations.read` API or direct HTTP client |
| **Spring property key** | `payments.timeout`, `database.url` | `@Value`, `@ConfigurationProperties`, and `Environment` |

A mount can be named `secret` and still run **either KV v1 or KV v2**. You cannot infer the engine version from the mount name. Mount names may also differ completely between development and production; administrators decide them when enabling the engine.

Example to distinguish them:

```text
Vault server base URL: https://vault.example.internal:8200
KV mount:             secret
Logical path:         apps/order-service

KV v1 HTTP endpoint: GET /v1/secret/apps/order-service
KV v2 HTTP endpoint: GET /v1/secret/data/apps/order-service
Spring KV abstraction: vault.opsForKeyValue("secret", KV_2).get("apps/order-service")
```

With the KV abstraction API, **do not** write `.get("secret/data/apps/order-service")`, because the abstraction already prepends the mount and the engine version path segment. Passing a full HTTP path into a relative API can double the prefix into `secret/data/secret/data/...`.

## 3. Differences between KV v1 and KV v2

| Aspect | KV v1 | KV v2 |
| --- | --- | --- |
| Data | Key/value pairs with no KV engine version history | Multiple versions of a single logical secret |
| HTTP read | `GET /v1/<mount>/<path>` | `GET /v1/<mount>/data/<path>` |
| HTTP write | `POST /v1/<mount>/<path>` | `POST /v1/<mount>/data/<path>` |
| HTTP list | `LIST /v1/<mount>/<prefix>` | `LIST /v1/<mount>/metadata/<prefix>` |
| Read response shape | `data` field holds application values directly | `data.data` holds application values; `data.metadata` holds version metadata |
| Versioning / CAS | No equivalent versioned KV API | Supports versioning, compare-and-set, and permissioned metadata operations |
| Secret read policy | `<mount>/<path>` | `<mount>/data/<path>` |
| List/metadata policy | Same KV v1 path tree | Uses `<mount>/metadata/<prefix>` for the corresponding metadata API |

### 3.1. JSON response for KV v1

Suppose secret `apps/order-service` contains `feature.mode` and `db.host`. An illustrative HTTP response:

```json
{
  "data": {
    "feature.mode": "safe",
    "db.host": "database.example.internal"
  }
}
```

Application data sits directly under `data` in the response. KV v1 has no per-version secret metadata like KV v2.

### 3.2. JSON response for KV v2

For the same logical path and keys, Vault KV v2 returns an extra `data` wrapper:

```json
{
  "data": {
    "data": {
      "feature.mode": "safe",
      "db.host": "database.example.internal"
    },
    "metadata": {
      "version": 3,
      "destroyed": false,
      "deletion_time": "",
      "created_time": "2026-01-01T00:00:00Z"
    }
  }
}
```

Timestamps and version numbers are illustrative only. This is the **raw HTTP API** structure with common top-level response fields omitted. In Spring Vault, the higher-level `VaultKeyValueOperations.get(...)` API handles the KV v2 shape so callers read application keys from `VaultResponse.getData()` instead of manually unwrapping `data.data`.

When using a raw HTTP client, you must handle the nested data layer; however, **do not duplicate second-layer unwrapping logic into every service** once you have chosen `VaultKeyValueOperations` as your abstraction.

### 3.3. Notes on metadata and delete operations

KV v2 separates the `data` and `metadata` APIs. Permission to read data (`read` on `data/...`) and permission to list or manage metadata (`list`/other capabilities on `metadata/...`) can be granted independently. An application that only needs to read a single secret does not need `list` permission on the entire mount.

KV v2 also provides soft deletion of versions, undelete, and permanent version destruction. These have their own paths and permissions; do not confuse KV v1 delete behavior with the versioned KV v2 lifecycle.

## 4. Testing two independent mounts with the Vault CLI

In a **test** Vault, an operator can enable two different mounts for practice. The commands below require an identity with permissions to manage secrets engines; never put a root token in a Java application.

```bash
# Run once on a test Vault if the mounts do not already exist.
vault secrets enable -path=kv-v1 -version=1 kv
vault secrets enable -path=kv-v2 -version=2 kv

# Write the same logical path on both engines.
vault kv put -mount=kv-v1 apps/order-service feature.mode=safe db.host=db-v1.test
vault kv put -mount=kv-v2 apps/order-service feature.mode=safe db.host=db-v2.test

# High-level CLI commands select the right HTTP API per mount version.
vault kv get -mount=kv-v1 apps/order-service
vault kv get -mount=kv-v2 apps/order-service

# View metadata/versions as supported by KV v2.
vault kv metadata get -mount=kv-v2 apps/order-service
```

`vault kv put` and `vault kv get` accept a mount name and a logical path. With KV v2, the CLI automatically sends requests under `kv-v2/data/apps/order-service`. Do not include `data/` in the CLI logical path:

```bash
# WRONG when intending to store at logical key apps/order-service:
vault kv put -mount=kv-v2 data/apps/order-service feature.mode=safe

# RIGHT:
vault kv put -mount=kv-v2 apps/order-service feature.mode=safe
```

The wrong command creates a secret whose logical path starts with `data/`; this causes the application to read the wrong key even though the command technically succeeded. Do not only check HTTP status; verify the **correct logical path**.

## 5. Conventions when using VaultTemplate and VaultOperations

### 5.1. Raw API: the caller owns the HTTP path

`VaultOperations.read(String path)` reads Vault by **API path** and does not automatically know whether you are targeting KV v1 or KV v2:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class RawVaultReader {

    private final VaultOperations vault;

    public RawVaultReader(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse readKv1() {
        return vault.read("kv-v1/apps/order-service");
    }

    public VaultResponse readKv2() {
        return vault.read("kv-v2/data/apps/order-service");
    }
}
```

When reading KV v2 with the raw API, `VaultResponse.getData()` may carry both the nested `data` and `metadata` objects inside. Response handling must match the backend JSON structure. If business code only wants application keys, prefer the dedicated KV API.

### 5.2. VaultKeyValueOperations: paths relative to the mount

`VaultKeyValueOperations` is designed to hide operation path differences between KV v1 and v2. The developer chooses the mount and backend type, then passes a **logical secret path relative to the mount**:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class VersionAwareVaultReader {

    private final VaultKeyValueOperations v1;
    private final VaultKeyValueOperations v2;

    public VersionAwareVaultReader(VaultOperations vault) {
        this.v1 = vault.opsForKeyValue("kv-v1", KeyValueBackend.KV_1);
        this.v2 = vault.opsForKeyValue("kv-v2", KeyValueBackend.KV_2);
    }

    public String v1Host() {
        return requiredString(v1.get("apps/order-service"), "db.host");
    }

    public String v2Host() {
        return requiredString(v2.get("apps/order-service"), "db.host");
    }

    private static String requiredString(VaultResponse response, String key) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required Vault configuration is missing");
        }
        Object value = response.getData().get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Required Vault property is invalid");
        }
        return text;
    }
}
```

Points to remember:

- `"kv-v1"`/`"kv-v2"` is the **mount name**, passed once to `opsForKeyValue`.
- `"apps/order-service"` is the **logical path**, excluding both mount and `data/`.
- `KeyValueBackend.KV_1` or `KV_2` must match the mount's **actual version**.
- Reading `response.getData().get("db.host")` operates on **application values**, not raw HTTP JSON unwrapping.
- If a secret is missing or a key has the wrong type, the code fails cleanly; never put secrets into exceptions or logs.

Some Spring Vault versions support `opsForKeyValue(mount)`, auto-detecting the version via mount inspection. That may require access to system mount metadata APIs. When the application already knows the exact version and policies disallow mount inspection, choosing the `opsForKeyValue(mount, KV_1/KV_2)` overload expresses a clearer contract.

### 5.3. When CAS or reading a specific version is needed

KV v2 provides version history and compare-and-set (CAS) to reduce the risk of concurrent overwrites. The general `VaultKeyValueOperations` API focuses on basic operations; for workflows relying on version numbers, CAS, or metadata, use Spring Vault's `VaultVersionedKeyValueOperations`:

```java
// Select the versioned backend of the same mount (illustrative Java).
VaultVersionedKeyValueOperations versioned =
        vault.opsForVersionedKeyValue("kv-v2");

// Then use the versioned API matching your library version
// to read versions, write with CAS, and operate on metadata.
```

The snippet above illustrates **choosing the abstraction** rather than a complete business method; imports require `org.springframework.vault.core.VaultVersionedKeyValueOperations` and `vault` must be a configured `VaultOperations`. When writing real CAS logic, consult the exact signature/version docs and handle conflicts explicitly.

## 6. Spring Cloud Vault: KV becomes a configuration source

**Spring Cloud Vault** serves a different role from a service manually calling `VaultOperations`. It can read KV contexts at startup and place key/value pairs into Spring `Environment` as one or more `PropertySource` entries.

For example, `order-service` runs Spring Boot with a KV v2 mount named `secret`, and Vault stores `service.region=ap-southeast-1` at logical path `order-service`.

In an application using Spring Cloud Vault Config Data, an illustrative configuration is:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: ${VAULT_URI}
      authentication: KUBERNETES
      kubernetes:
        role: order-service
      kv:
        enabled: true
        backend: secret
        backend-version: 2
        default-context: application
        profile-separator: "/"

# The value of service.region will be fetched from the loaded Vault context.
```

When running with `spring.profiles.active=prod`, the application typically considers the following **logical contexts**, per default rules or configured values:

```text
secret/order-service/prod
secret/order-service
secret/application/prod
secret/application
```

These are **logical contexts** describing configuration sources. Because the `secret` mount is KV v2, actual HTTP access to context `order-service/prod` uses `secret/data/order-service/prod`. **Do not** declare `backend: secret/data` and **do not** name a context `data/order-service/prod` to "fix" the URL.

Actual precedence when multiple contexts share the same property also depends on Config Data imports, profiles, `PropertySource` ordering, and library version; inspect `Environment` at runtime rather than treating the listed order in an example as an immutable guarantee.

### 6.1. Backend-version and engine detection

Spring Cloud Vault supports both KV v1 and KV v2. `spring.cloud.vault.kv.backend-version` specifies the version in versions supporting this property. Spring Cloud Vault versions also include mount-inspection mechanisms to map to the right endpoint. When deploying, cross-check your library version and official documentation; **do not use the wrong version to force a path**.

Example:

```yaml
spring:
  cloud:
    vault:
      kv:
        backend: kv-v1
        backend-version: 1
```

If Vault actually runs KV v2 at `kv-v1` (even though it is named `kv-v1`), the configuration has conflicting semantics. Fix the version to match the real mount; a mount name is not proof of its version.

### 6.2. Property keys vs. logical secret paths

Suppose KV v2 holds a secret at `secret/order-service/prod` with keys:

```json
{
  "service.region": "ap-southeast-1",
  "service.feature-enabled": "true",
  "database.pool-size": "12"
}
```

After configuration sources load, Spring can supply those values via `@Value` or `@ConfigurationProperties`:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class ServiceRegion {

    private final String region;

    public ServiceRegion(@Value("${service.region}") String region) {
        this.region = region;
    }

    public String getRegion() {
        return region;
    }
}
```

`service.region` is a **property key** in `Environment`, not a path for calling Vault. By default, Spring Cloud Vault exposes properties under the exact key names stored in KV unless another prefix/PropertySource configuration is applied. Do not confuse `service.region` with logical context `order-service/prod` or HTTP path `secret/data/order-service/prod`.

### 6.3. Profile-based contexts and default-context

Spring Cloud Vault can combine application name, active profiles, and default context (`application` in typical configs). This allows keeping shared configuration at `secret/application` and service-specific values at `secret/order-service` or `secret/order-service/prod`.

Example:

| Logical context | Suggested contents | Applies to |
| --- | --- | --- |
| `application` | Shared non-sensitive feature flags | Multiple applications |
| `application/prod` | Shared values for the production environment | Apps with profile `prod` |
| `order-service` | Service-specific configuration | `order-service` in all environments |
| `order-service/prod` | Production-specific configuration for `order-service` | `order-service` with profile `prod` |

Path organization must align with Vault policies. For instance, an application should only read its own contexts and selected shared contexts; never grant `read` on `secret/data/*` unless required.

### 6.4. Config Data contextual locations

Besides `spring.config.import: "vault://"` which loads default enabled sources, Spring Cloud Vault can support **explicit contextual paths**, such as `vault:///my/context/path`. This lets an application control which contexts are read:

```yaml
spring:
  config:
    import: "vault:///teams/orders/runtime"
```

When choosing contextual locations, check the exact meaning of **context path** for your Spring Cloud Vault version and configured backend, as well as the import's effect on `PropertySource` precedence. Avoid putting raw `data/` HTTP paths into imports if the integration already handles KV versioning. If multiple contexts are needed, configure each explicitly and check for key collisions.

## 7. Using Vault CLI, HTTP API, and Spring abstractions side by side

A concrete mapping table helps identify the right path in every tool. Suppose:

- **KV mount** is named `secret`.
- **Logical secret path** is `orders/runtime`.
- **Property key** inside the secret is `order.timeout`.

| Environment / tool | KV v1 | KV v2 |
| --- | --- | --- |
| Vault CLI | `vault kv get -mount=secret orders/runtime` | Same command; CLI adds the API path automatically |
| HTTP GET | `/v1/secret/orders/runtime` | `/v1/secret/data/orders/runtime` |
| Spring `VaultOperations.read` | `read("secret/orders/runtime")` | `read("secret/data/orders/runtime")` |
| Spring `VaultKeyValueOperations.get` | `opsForKeyValue("secret", KV_1).get("orders/runtime")` | `opsForKeyValue("secret", KV_2).get("orders/runtime")` |
| Spring Cloud Vault (custom context) | Logical context `orders/runtime` | Logical context `orders/runtime`; HTTP API mapped by integration |
| Vault read-only data policy | `path "secret/orders/runtime"` | `path "secret/data/orders/runtime"` |

Common mistake example:

```text
Intended: KV v2, mount secret, logical key orders/runtime

WRONG in VaultKeyValueOperations:
  kv.get("secret/data/orders/runtime")
  kv.get("data/orders/runtime")
  kv.get("secret/orders/runtime")

RIGHT:
  kv = vault.opsForKeyValue("secret", KV_2)
  kv.get("orders/runtime")

RIGHT when using raw VaultOperations:
  vault.read("secret/data/orders/runtime")
```

An abstraction may target the right endpoint yet still fail with `403` because the token lacks policy permissions. **Wrong paths** and **wrong permissions** must be checked together rather than masked with wildcard policies.

## 8. Policies for KV v1 and KV v2

### 8.1. KV v1: direct data path

HCL policy granting read-only access to secret `orders/runtime` on KV v1 mount `legacy`:

```hcl
path "legacy/orders/runtime" {
  capabilities = ["read"]
}
```

### 8.2. KV v2: separate data path

HCL policy granting read-only access to the same logical path on KV v2 mount `secret`:

```hcl
path "secret/data/orders/runtime" {
  capabilities = ["read"]
}
```

If an application needs to list logical paths under `orders` via the KV v2 API, it may need `list` on the metadata path:

```hcl
path "secret/metadata/orders/*" {
  capabilities = ["list"]
}
```

Only add metadata permissions if the workload genuinely needs them. Reading a single key `orders/runtime` does not require listing all of `orders/*`. Version management, delete, destroy, and undelete operations have separate contracts and must be evaluated individually.

**Permission scope note:** Spring Cloud Vault may read multiple application contexts and the default context. Policies must therefore cover the exact contexts the integration actually loads, not just one path. If a context has no data, how the integration handles `404`/`403` can vary by version and bootstrap mode; test against the intended policy rather than widening permissions indiscriminately.

## 9. PropertySource ordering, refresh, and stable configuration

Not every secret read should go through Spring `Environment`. Separate the two usage patterns:

| Need | Suitable API | How data updates |
| --- | --- | --- |
| Application config needed at bootstrap | Spring Cloud Vault Config Data/PropertySource | Loaded into `Environment` via Config Data mechanics |
| Active secret reads at runtime | `VaultOperations`/`VaultKeyValueOperations` | Each API call reads directly unless app caches it |
| KV v2 version/CAS management | `VaultVersionedKeyValueOperations` | Read/write versions via the versioned API |
| Dynamic credentials with TTL/lease | Appropriate lease management/secret integration | Follows lease lifecycle; do not use KV context as a substitute |
| Transit encryption / PKI | Corresponding specialized operations | Follows each backend's own policies and lifecycle |

**Spring Cloud Vault does not automatically push KV updates into `@Value` fields held by singleton beans.** Configuration sources are typically loaded at startup; dynamic refresh requires a supported mechanism that is explicitly configured and tested. If an application requires immediate updates after secret rotation, define clear re-read, refresh, and secret-consumer replacement strategies.

Likewise, when multiple `PropertySource` entries contain `order.timeout`, the effective value depends on precedence in `Environment`. Avoid accidental duplicate secret/property names across `application`, `order-service`, profiles, and environment variables. Organize keys clearly or use prefixes on contextual locations where supported.

### Example of safely inspecting property sources

In test environments, you can verify **existing source names and order** without logging secret values:

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

public final class VaultPropertyInspector {

    private final ConfigurableEnvironment environment;

    public VaultPropertyInspector(ConfigurableEnvironment environment) {
        this.environment = environment;
    }

    public void printPropertySourcesOnly() {
        for (PropertySource<?> source : environment.getPropertySources()) {
            // Only print approved source names;
            // DO NOT print source.getProperty(...) or dump Environment.
            System.out.println(source.getName());
        }
    }
}
```

In production, even source names containing paths can reveal architecture. Use authorized loggers and redaction as needed. Never expose Actuator `env`/`configprops` endpoints returning secret values to unauthorized users.

## 10. Common incidents: which layer is at fault?

| Symptom | Common cause | How to diagnose |
| --- | --- | --- |
| `404` when reading KV v2 with raw API | Missing `data/` or wrong mount/logical key | Compare raw API path against `vault kv get -mount=...` |
| `404` when using `VaultKeyValueOperations` | Manually added `data/` to logical path or passed wrong mount | Log non-sensitive mount/path names and inspect generated API path |
| `403` when raw KV v2 path is already right | Policy granted `secret/orders/runtime` instead of `secret/data/orders/runtime` | Compare Vault policy with HTTP API path; never hide errors with root token |
| `403` when listing KV v2 | Missing `list` on `metadata/...` | Check exact metadata prefix and required capabilities |
| Config Data finds no properties | Missing `spring.config.import`, missing starter, disabled backend, or wrong context | Check configuration, app name, active profiles, and property sources |
| Production accidentally loads dev values | Default context/profile or duplicate keys across sources | Check active profiles, loaded contexts, and precedence |
| Readable via CLI KV but fails in Spring | CLI uses different token/namespace/mount than app | Compare identity, Vault URI, namespace, and role policies |
| Spring raw KV v2 returns nested `data` layer | Response schema differs between v1 and v2 | Use `VaultKeyValueOperations` or unwrap `data.data` in raw clients |
| `ClassNotFoundException` / bean errors | Missing or incompatible Spring Vault/Cloud Vault dependency | Check dependency tree, BOM, and exact version APIs |
| Secret updated in Vault but bean stays unchanged | `@Value` captured bootstrap value with no refresh | Design refresh/restart or active Vault reads |
| KV v2 reports CAS/version conflict | Write used stale version or CAS is enforced by policy | Use versioned API and handle optimistic concurrency |

Start by **verifying mount/version/logical path**, then check **HTTP path**, **policy**, **auth namespace**, and finally **PropertySource loading**. Granting broader token permissions cannot fix code querying the wrong key or targeting the wrong engine version.

## 11. Integration lab

The goal is to read the same logical secret through both the synchronous operations API and Spring Cloud Vault while observing the HTTP-level difference.

### 11.1. Preparing the test Vault environment

1. Start an isolated test Vault; enable `kv-v1` with KV v1 and `kv-v2` with KV v2.
2. Write a secret at logical path `apps/order-service` on both mounts using `vault kv put -mount=...`.
3. Create two read-only policies for the exact keys: `kv-v1/apps/order-service` for KV v1 and `kv-v2/data/apps/order-service` for KV v2.
4. Configure an auth method with a role dedicated to the test application; never use a root token in Spring.
5. Verify via the Vault CLI that both logical keys are readable with the expected permissions.

### 11.2. Testing Spring Vault operations

- Use `opsForKeyValue("kv-v1", KV_1)` and `opsForKeyValue("kv-v2", KV_2)`, calling `get("apps/order-service")` on both.
- Compare `VaultResponse.getData()`: both expose the application fields at the same abstraction level.
- Use raw `read("kv-v1/apps/order-service")` and `read("kv-v2/data/apps/order-service")`; observe the difference in response shape.
- Intentionally pass `data/apps/order-service` to `get(...)` to reproduce the path error; then restore the proper logical path.
- Revoke `read` permission on `kv-v2/data/...` and confirm `403` cannot be overcome by infinite retries.

### 11.3. Testing Spring Cloud Vault Config Data

- Set up `order-service` with profile `prod` and KV v2 mount `secret`.
- Write a dummy property like `service.region` to context `order-service/prod` and a shared value to `application`.
- Configure `spring.config.import: "vault://"`, auth role, KV mount, and matching version.
- Verify the application loads the sources cleanly and reads the property via `Environment` without logging secret contents.
- Switch to an independent KV v1 mount and adjust backend/version configuration accordingly.
- Update the KV value after startup to observe whether existing beans refresh, and verify your chosen refresh/restart strategy.

### 11.4. Test layers

**Unit tests:** mock `VaultKeyValueOperations` to verify missing or malformed data handling. This proves only Java logic, not that mount/version/policy are right.

**Integration tests:** use a real Vault instance in tests (such as Testcontainers) to verify KV v1/v2 HTTP routes, Vault policies, auth tokens, and Spring Config Data loading. Use dummy secrets and never put production data in tests.

**Configuration tests:** verify profiles, default context, application name, KV mount, backend version, precedence, and namespace (if used). Do not mark a test passing merely because bootstrap throws no exception; assert the expected key actually came from the intended context.

**Security tests:** verify the token can access only the required contexts, cannot list metadata unnecessarily, cannot read other applications' keys, and leaves no secrets in logs or Actuator endpoints.

## 12. KV path design checklist

- Know the exact **mount name and KV engine version** from Vault; never guess from the name `secret` or folder paths.
- Distinguish **logical path**, **HTTP API path**, **configuration source context**, and **Spring property key**.
- For KV v2, `data/` belongs to the read/write HTTP API; `vault kv`, `VaultKeyValueOperations`, and Spring Cloud Vault abstractions handle this per version.
- When using raw `VaultOperations.read`, write `<mount>/data/<logical-path>` for KV v2 and `<mount>/<logical-path>` for KV v1.
- When using `VaultKeyValueOperations`, pass mount to `opsForKeyValue` and logical path to `get/put/delete`; confirm `KV_1`/`KV_2`.
- When KV v2 CAS/versioning is required, use the appropriate versioned API and handle conflicts cleanly.
- With Spring Cloud Vault, verify `spring.config.import`, application name, profiles, default context, KV backend, and version; check precedence when keys overlap.
- KV v2 read policies require `read` at `<mount>/data/<path>`; list/metadata permissions use separate API paths when needed.
- Never assume Spring `Environment` sources auto-refresh; define an explicit strategy for updating secrets and their consumers.
- Never log secrets, tokens, or the full `Environment`; use TLS, workload authentication, and least privilege.
- Test KV v1/v2 against a real Vault in tests, covering wrong paths, missing permissions, active profiles, and overlapping config sources.

**Key takeaway:** KV v1 and KV v2 differ in **HTTP routes, response shapes, and versioned/metadata APIs**, yet `VaultKeyValueOperations` and Spring Cloud Vault let applications work with **mount + logical path/context**. Respecting abstraction boundaries prevents double `data/` bugs, mis-scoped policies, and accidental property mix-ups across profiles.

## References

- Spring Vault — Vault secrets engines and `VaultKeyValueOperations`: https://docs.spring.io/spring-vault/reference/4.0/vault/vault-secret-engines.html
- Spring Cloud Vault — Secret Backends / KV contexts: https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html
- Spring Cloud Vault — Config Data import: https://docs.spring.io/spring-cloud-vault/reference/config-data.html
