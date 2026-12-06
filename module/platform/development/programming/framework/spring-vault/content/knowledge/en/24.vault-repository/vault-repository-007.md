# Mount Selection and KV Version Detection

In **SPRING_VAULT**, Java applications can access HashiCorp Vault via `VaultTemplate` and manage key-value data through Spring Vault Repository. When a repository invokes `save(...)` or `findById(...)`, it must know **which secrets engine mount to target**, **what the entity's logical path is**, and **whether the mount runs KV v1 or KV v2**. Getting any of these three wrong can cause `403 permission denied`, `404`, data missing from the expected path, or malformed API writes.

This lesson belongs to the **Vault Repository** chapter and focuses on choosing mounts with `@Secret`, how Spring Vault detects KV versions at runtime, permissions needed for mount discovery, impacts on CRUD and optimistic locking, and testing against an isolated Vault instance. Other parts of the module—workload authentication, policies, token/lease lifecycles, Transit, PKI, error handling, and monitoring—are placed in their proper roles so repositories are never mistaken for tools that manage every secrets engine.

> **Scope:** Vault Repository uses the **KV secrets engine** to store document-style entities. Since version **2.4**, Spring Vault supports repositories on KV v2 with **runtime engine version detection**. Verify exact APIs, auto-configuration behavior, and details against the actual dependency versions in your application.

## 1. Three Parts of a Secret Address

In Vault, a **mount** is where a secrets engine is attached in the API path tree. A mount named `orders-kv/` may run KV v1 or KV v2. On the Spring Vault Repository side, the **keyspace** groups entities of the same type, while the **ID** identifies a single entity within that keyspace.

Example `OrdersSettings` entity configuration:

```java
@Secret(value = "profiles", backend = "orders-kv")
class OrdersSettings {

    @Id
    String id;
    String endpoint;
}
```

The logical address for an entity with `id = "payments"` looks like:

```text
Mount (secrets engine):  orders-kv
Keyspace (entity type):  profiles
Entity identifier:       payments

Logical secret path:     orders-kv/profiles/payments
```

However, the **actual HTTP path** Vault receives depends on the KV version:

| Mount | Logical Path | Version | Data Read API |
| --- | --- | --- | --- |
| `orders-kv` | `profiles/payments` | KV v1 | `GET /v1/orders-kv/profiles/payments` |
| `orders-kv` | `profiles/payments` | KV v2 | `GET /v1/orders-kv/data/profiles/payments` |

With KV v2, `data/` is **an API segment defined by Vault**, not a folder name the application manually adds to `@Secret.value`. Likewise, `metadata/` serves list/metadata operations under KV v2 rules.

### Mount is not keyspace

The following declarations are **not equivalent**:

```java
// A: Mount orders-kv, keyspace profiles
@Secret(value = "profiles", backend = "orders-kv")
class PaymentProfile { }

// B: Default mount secret, keyspace orders-kv/profiles
@Secret("orders-kv/profiles")
class OtherProfile { }
```

In B, omitting `backend` defaults the mount to `secret`. As a result, the repository attempts to look up data under `secret/...` instead of `orders-kv/...`. Never try to pack a mount into the keyspace string.

In newer Spring Vault versions that offer the `engine` alias on `@Secret`, you can still use `backend` for compatibility across version lines. Do not assume both attributes exist in every library version.

## 2. How Does Repository Differ from VaultTemplate?

**`VaultTemplate`** / `VaultOperations` is the direct Vault client. Repositories layer **Spring Data** on top for entity mapping and ID-based CRUD/queries.

```mermaid
flowchart TD
    A[Business service] --> B[Spring Data CrudRepository]
    B --> C[VaultKeyValueTemplate / VaultKeyValueAdapter]
    C --> D[VaultOperations / VaultTemplate]
    D --> E[SessionManager + Vault token]
    E --> F[Vault API]
    C --> G[Mapping: @Secret, @Id, @Version]
    G --> H[Mount + keyspace + ID]
    H --> I[Mount & KV version discovery]
    I --> F
```

Repositories work well for configuration documents or application secrets stored as entities. They are **not** a relational database, do **not** support SQL joins, and do not replace dynamic-secret lease managers. Derived query methods are largely restricted to predicates on **ID**; paging/sorting may have to list/fetch many entries, giving them different cost and policy profiles than `findById`.

| Need | Approach |
| --- | --- |
| CRUD for entities in KV | Vault Repository with `@Secret` and `CrudRepository` |
| Read a single KV v1/v2 secret via logical path | `VaultOperations.opsForKeyValue(mount, KV_1/KV_2)` |
| Read dynamic secrets with leases and rotation | `VaultOperations`/`SecretLeaseContainer` or an appropriate lease manager |
| Transit encrypt/decrypt/sign | Corresponding Transit operations |
| PKI issue/rotate certificates | PKI operations / certificate lifecycle |
| Inspect or administer mounts | System backend or Vault CLI with operator privileges |

The **repository's** KV version auto-detection does not mean raw `VaultTemplate.read("orders-kv/profiles/payments")` calls automatically insert `data/` and unwrap KV v2 responses. With raw APIs, callers must still handle exact paths and response envelopes themselves.

## 3. Selecting a Mount with @Secret(backend = ...)

In Spring Vault Repository, `org.springframework.vault.repository.mapping.Secret` marks the entity root. Its two main attributes are:

- **`value`**: entity keyspace/prefix, which may be left empty to use the default naming convention; setting an explicit value prevents path changes when renaming classes.
- **`backend`**: secrets engine mount path, defaulting to **`secret`**. This names the secrets mount the repository targets, not an authentication mount such as `auth/kubernetes`.

Example entity mapped to the `orders-kv` mount:

```java
package example.orders.vault;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "profiles", backend = "orders-kv")
public class OrdersSettings {

    @Id
    public String id;

    @Version
    public long version; // Used for KV v2 optimistic locking.

    public String endpoint;
    public boolean enabled;

    // Constructors/getters/setters matching the project's mapping style.
}
```

Here `@Id` is `String` as required by Vault Repository. On KV v2, a numeric `@Version` enables CAS updates. If the actual mount is KV v1, **do not expect optimistic locking or revision history** to exist.

### Avoid confusing identically named annotations

The `@Secret` above is the **Spring Vault Repository** annotation. `@Id` and `@Version` belong to Spring Data. They are distinct from `@VaultPropertySource` (which binds Vault key/values into Spring `Environment`) and from workload authentication configuration annotations. Importing the right packages is essential so the repository detects entities and versions properly.

### Why avoid using SpEL to switch backends arbitrarily?

`@Secret.value` and `@Secret.backend` may support SpEL expressions depending on the version. That does not mean you should interpolate tenant names or user inputs into mount paths on every request. Selecting mounts from untrusted data risks reading/writing the wrong secrets engine or breaking tenant isolation.

A sounder strategy maps approved mounts to explicit configuration and enforces policies per workload identity. Every mount requires its own ACL and KV version testing; never let HTTP requests pick arbitrary backend paths.

## 4. Enabling Vault Repository in Spring

Vault Repository integrates with Spring Data Commons and Spring Data KeyValue. Besides `spring-vault-core`, the `spring-data-keyvalue` dependency must be present, aligned by the project's BOM.

Repository definition:

```java
package example.orders.vault;

import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface OrdersSettingsRepository
        extends CrudRepository<OrdersSettings, String> {

    List<OrdersSettings> findByIdStartsWith(String prefix);
}
```

Configuration enabling repository scanning:

```java
package example.orders.vault;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration(proxyBeanMethods = false)
@EnableVaultRepositories(
    basePackageClasses = OrdersSettingsRepository.class,
    vaultTemplateRef = "vaultTemplate"
)
public class OrdersVaultRepositoryConfiguration {
}
```

This configuration **assumes** Spring has already created a `vaultTemplate` bean with a valid endpoint, TLS config, and `ClientAuthentication`/`SessionManager`. `@EnableVaultRepositories` does not enable the KV engine in Vault or grant token capabilities. By default, it wires `vaultTemplate` and a repository `KeyValueOperations` bean; when customizing beans, check attributes such as `vaultTemplateRef` and `keyValueTemplateRef` for your version.

### CRUD invocation flow

```java
import org.springframework.stereotype.Service;

@Service
public class OrdersSettingsService {

    private final OrdersSettingsRepository repository;

    public OrdersSettingsService(OrdersSettingsRepository repository) {
        this.repository = repository;
    }

    public OrdersSettings requireSettings(String id) {
        return repository.findById(id)
            .orElseThrow(() -> new IllegalStateException(
                "Vault settings are missing for the requested ID"));
    }
}
```

Repository reads use the mount/keyspace mapped from `@Secret`. If configuration accidentally points to the wrong mount, `findById` may return empty even while a secret with the same ID exists under the intended mount. Always verify the mount before concluding a secret was deleted.

## 5. How Do the Two KV Versions Affect the API?

KV v1 and KV v2 can both serve a "document" to business code, yet their API semantics differ.

| Feature | KV v1 | KV v2 |
| --- | --- | --- |
| Data model | Single current value | Multiple versions of a key |
| Read API | `mount/keyspace/id` | `mount/data/keyspace/id` |
| Write API | `mount/keyspace/id` | `mount/data/keyspace/id` with `data` wrapper body |
| List keys API | `LIST mount/keyspace` | `LIST mount/metadata/keyspace` |
| Response payload | `data` holds key/value pairs | `data.data` and `data.metadata` |
| Optimistic locking | No KV v2 CAS/versioning | Supports CAS via `@Version` |
| Delete | Deletes current secret per v1 semantics | Deleting a version can be soft delete; history is not automatically destroyed |
| Revisions | No revision engine | Supports revision lookup if repository enables it |
| Repository support | Supported | Supported since Spring Vault 2.4; runtime version detection |

Example:

```text
Entity:  @Secret(value="profiles", backend="orders-kv")
ID:      payments

KV v1:
  GET /v1/orders-kv/profiles/payments
  LIST /v1/orders-kv/profiles

KV v2:
  GET /v1/orders-kv/data/profiles/payments
  LIST /v1/orders-kv/metadata/profiles
```

**Do not add `data` to `@Secret.value`** to "signal" KV v2. The repository detects the version to choose paths and payload formats automatically. Manually putting `data` into the keyspace produces unintended paths.

### Writes and deletes on KV v2

When `repository.save(entity)` writes to KV v2 with `@Version`, the repository supplies the engine's CAS/version format. If two threads read the same version, the second writer can receive `OptimisticLockingFailureException`; the application must re-read, resolve conflicts, and perform a bounded retry rather than blindly overwriting.

**`repository.delete(...)` on KV v2 does not destroy full history.** Spring Vault invokes KV v2 DELETE; prior versions and metadata can persist according to Vault's configuration. Permanent destruction is a separate sensitive operation requiring dedicated privileges and admin workflows.

## 6. How Spring Vault Detects Mounts and KV Versions at Runtime

This is the core mechanism of the lesson: Spring Vault Repository **discovers the mount path and KV version at runtime**, instead of guessing the version from a mount name like `orders-kv` or Java code.

Per Spring Vault documentation, repositories inspect metadata returned by Vault's internal endpoint:

```http
GET /v1/sys/internal/ui/mounts/<requested-secret-path>
```

For example, when handling `orders-kv/profiles/payments`, the framework can query mount information via `sys/internal/ui/mounts/...`. The response identifies **which mount covers the path** and its engine options, where KV v2 reports `options.version = "2"`.

```mermaid
sequenceDiagram
    participant R as Vault Repository
    participant V as Vault Server
    participant M as VaultKeyValueAdapter
    R->>M: findById("payments")
    M->>V: Read mount info via sys/internal/ui/mounts/...
    V-->>M: Mount path, engine type, options/version
    alt KV v1
        M->>V: GET orders-kv/profiles/payments
    else KV v2
        M->>V: GET orders-kv/data/profiles/payments
    end
    V-->>M: Secret data / error
    M-->>R: Mapped entity / error
```

This diagram shows **logical flow**, not a promise that a mount lookup request fires on **every** repository call: implementations may cache or reuse mount metadata. Verify caching behavior and invalidation timing against your exact library version.

Key facts:

1. **Mounts are discovered via Vault metadata**, not by checking whether the mount name contains `v2`.
2. **Engine version differs from entity `@Version`.** `KV v2` (secrets engine version) is distinct from `version=7` (a secret's data revision).
3. **Inability to read mount metadata ≠ KV v1.** Errors from introspection must be surfaced as permission or configuration errors, never silently downgraded to KV v1.
4. **Data read permission and mount discovery permission are separate checks.** Granting `read` only on `orders-kv/data/profiles/*` may not suffice if the mount lookup endpoint is unreachable.
5. **Vault namespaces** (in Vault Enterprise) scope visible mounts. An `orders-kv` mount in another namespace is a different mount; ensure endpoints, tokens, and namespaces align.

### Detecting KV versions via Vault CLI for operators

To inspect actual mounts, an authorized operator can run:

```bash
vault secrets list -detailed
```

Sample output to look for:

```text
Path        Type    Options
orders-kv/  kv      map[version:2]
legacy-kv/  kv      map[version:1]
```

This output is **illustrative**; exact formatting varies by CLI version. On KV v1, the `version` option may not appear identically; rely on actual `type` and `options` rather than matching a rigid text pattern.

Operators can also read mount metadata from the `sys` backend as authorized. **Never grant `sys/mounts/*` admin permissions to every application** just to debug repositories; repositories only need the mount-discovery path compatible with your Vault version and policies.

## 7. Vault Policies: Authorizing Data, Metadata, and Mount Lookup

Suppose `orders-service` only needs to read `orders-kv/profiles/payments` from KV v2. A narrow policy may include:

```hcl
# Read permission for a single entity's contents
path "orders-kv/data/profiles/payments" {
  capabilities = ["read"]
}

# Mount information so Spring Vault can detect the KV engine.
# Verify exact paths queried by the repository and Vault's active ACL mechanics.
path "sys/internal/ui/mounts/orders-kv" {
  capabilities = ["read"]
}

path "sys/internal/ui/mounts/orders-kv/*" {
  capabilities = ["read"]
}
```

Some Vault versions evaluate `sys/internal/ui/mounts` with special rules based on access to the underlying target mount. Therefore **always run integration tests with the application's actual token**; never assume all ACL configurations behave identically or that adding this rule solves every case. Most importantly, **never ignore introspection errors** and never grant blanket `sys/*`.

If `CrudRepository.findAll()`, `count()`, or `findByIdStartsWith(...)` is needed, the repository must generally **list** keys in the keyspace. For KV v2:

```hcl
# List only the target keyspace directory, not the entire engine.
path "orders-kv/metadata/profiles" {
  capabilities = ["list"]
}

# If nested IDs must be traversed: scope to the matching path.
path "orders-kv/metadata/profiles/*" {
  capabilities = ["list"]
}
```

For `save(...)` to create or update entities, grant write capabilities on the exact **data path**, for example:

```hcl
path "orders-kv/data/profiles/*" {
  capabilities = ["create", "read", "update"]
}
```

This is an **illustrative policy for a writer role across profiles**; do not grant this wildcard to workloads that only read one profile. `delete` requires the `delete` capability; never grant `destroy` or metadata deletion unless the product genuinely mandates permanent erasure.

### KV v1 vs. KV v2 policies

| Operation | KV v1 (`legacy-kv` mount) | KV v2 (`orders-kv` mount) |
| --- | --- | --- |
| Read profile | `read` on `legacy-kv/profiles/payments` | `read` on `orders-kv/data/profiles/payments` |
| List profiles | `list` on `legacy-kv/profiles` | `list` on `orders-kv/metadata/profiles` |
| Create/update profile | `create/update` on `legacy-kv/profiles/*` | `create/update` on `orders-kv/data/profiles/*` |
| Delete profile | `delete` on KV v1 data path | `delete` on `orders-kv/data/profiles/*`, typically soft-deleting the version |

**Note on `list`:** `list` on a parent path exposes **key names** even when reading values on certain keys is restricted. Never grant engine-wide `list` to a service that only needs `findById("payments")`. Evaluate least-privilege policies for every repository method individually.

## 8. Practice: Creating Two Mounts and Observing the Same Entity

In an **isolated dev/test Vault environment** using an operator token strictly for setup:

```bash
# Create two distinct KV engines. Run only if the mounts do not already exist.
vault secrets enable -path=legacy-kv -version=1 kv
vault secrets enable -path=orders-kv -version=2 kv

# With the KV CLI, API version routing is handled per mount.
vault kv put legacy-kv/profiles/payments endpoint=https://legacy.test.invalid
vault kv put orders-kv/profiles/payments endpoint=https://modern.test.invalid

# Operator checks engine versions:
vault secrets list -detailed

# Read back via CLI:
vault kv get legacy-kv/profiles/payments
vault kv get orders-kv/profiles/payments
```

These URLs and values are dummy test data; never put production credentials in scripts or CLI logs. In a real application, two records with the same logical ID on two different mounts are **completely independent secrets**.

### Two entities with the same keyspace, different backends

```java
import org.springframework.data.annotation.Id;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "profiles", backend = "legacy-kv")
class LegacyProfile {
    @Id String id;
    String endpoint;
}

@Secret(value = "profiles", backend = "orders-kv")
class ModernProfile {
    @Id String id;
    String endpoint;
}
```

When the `LegacyProfile` repository reads `payments`, it targets KV v1 at `legacy-kv/profiles/payments`. When the `ModernProfile` repository reads the same ID, it detects `orders-kv` as KV v2 and uses `orders-kv/data/profiles/payments`.

Do not rely on default `@Secret` assuming Spring infers `orders-kv` from the class name `ModernProfile`; the default backend is `secret`.

### Cross-checking with dedicated VaultOperations

To bypass the repository abstraction while diagnosing issues, invoke the KV API with an **explicit** mount and version:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
class ProfilesDiagnosticService {

    private final VaultOperations vault;

    ProfilesDiagnosticService(VaultOperations vault) {
        this.vault = vault;
    }

    VaultResponse readModernProfile(String id) {
        if (!id.matches("[a-zA-Z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid profile identifier");
        }

        return vault
            .opsForKeyValue("orders-kv", KeyValueBackend.KV_2)
            .get("profiles/" + id);
    }
}
```

`opsForKeyValue("orders-kv", KV_2)` explicitly states the mount and engine version. However, that is **explicit caller selection**, not the repository's metadata-based runtime version discovery. If the repository fails while this direct API works, inspect mount introspection, `@Secret` mappings, client beans, `list` permissions, and repository configuration.

## 9. KV v2: @Version, CAS, and Revision History

KV v2 tracks version history at the secret level. Vault Repository builds several Spring Data features on top of it.

### Optimistic locking

Place `@Version` on a numeric property (e.g., `long`). When saving an entity that carries a version, the repository can use CAS to prevent overwriting concurrent updates from another process.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "profiles", backend = "orders-kv")
class VersionedProfile {
    @Id
    String id;

    @Version
    long version;

    String endpoint;
}
```

Suppose two requests read version 4. Request A modifies and saves, advancing the secret to version 5. Request B still holds version 4 and tries to save; Vault rejects the stale CAS, and Spring Data throws `OptimisticLockingFailureException`. The application must re-read, merge changes, and perform a bounded retry—never remove `@Version` just to "make errors go away."

**KV v2 (engine version) ≠ 4 or 5 (document version).** One describes how the mount implements the API; the other is the revision number of data stored inside that mount.

### RevisionRepository

With a `String` ID and `Integer` revision type, a repository can extend `RevisionRepository` to query earlier versions:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.history.RevisionRepository;

interface ProfileRevisionRepository
        extends CrudRepository<VersionedProfile, String>,
                RevisionRepository<VersionedProfile, String, Integer> {
}
```

Revision operations are meaningful only when the backend is genuinely KV v2, history has not been purged, and the token holds the necessary metadata/version read permissions. Never mistake `@Version` for a "database transaction"; KV v2 supports per-key CAS, not multi-key RDBMS transactions.

### Delete does not necessarily destroy

On KV v2, `CrudRepository.delete(...)` does not automatically wipe every version. Soft-deleted secrets can remain in metadata/history and be restored via the Vault API if authorized. If compliance mandates permanent deletion, build dedicated operations/policies for `destroy` or metadata deletion rather than relying on standard repository delete.

## 10. Common Issues When Mount or KV Version Detection Fails

| Symptom | Possible Cause | First Check |
| --- | --- | --- |
| Repository reads empty while CLI finds the secret | `@Secret.backend` defaulted to `secret`, wrong keyspace/id, or wrong namespace | Compare entity mount + keyspace + ID against CLI |
| `403` at `sys/internal/ui/mounts/...` | Token cannot inspect mount metadata or mount visibility is restricted | Test endpoint with the actual token; review ACLs/internal endpoint rules |
| `403` at `orders-kv/data/...` | Missing `read`/`create`/`update` on v2 data path | Inspect policy attached to post-login token |
| `403` on `count`/`findAll` | Missing `list` on v2 `metadata` path | Verify keyspace list rights, not just single-ID read |
| `404`/`unsupported path` | Wrong mount, KV v1/v2 mismatch, or `data` included in keyspace | Verify mount version and actual HTTP paths |
| Raw `VaultTemplate.read` gets unexpected shape | KV v2 wraps payload inside `data.data` | Use `opsForKeyValue(..., KV_2)` or unwrap properly |
| Save throws `OptimisticLockingFailureException` | Another process updated the document concurrently | Re-read version and resolve concurrent update |
| Data remains in history after repo delete | KV v2 DELETE only soft-deletes the version | Review metadata/undelete/destroy semantics |
| Repo breaks en masse after v1→v2 change | Missing migration, tests, metadata cache, or ACL updates | Re-verify mount options, stored data, policies, and client init |
| Valid Vault token yet repo fails | Successful auth still lacks data/metadata/introspection rights | Separate cloud/Kubernetes auth, Vault role, and Vault ACL checks |

Do not conclude every error means "Spring Vault failed to detect the version." A `403` on a Vault auth endpoint indicates authentication failed. A `403` on `secret/data/...` typically points to a policy/path mismatch; a `403` on `sys/internal/ui/mounts/...` points to mount discovery. Log **the request category and phase** rather than printing credentials, HTTP payloads, or JWTs.

## 11. Is Switching Mounts or Upgrading KV v1 to KV v2 Automatically Safe?

**No.** Runtime KV version detection helps Spring Vault Repository pick the right API path; it is **not** a tool to migrate data, translate policies, preserve leases, or switch mounts seamlessly.

For example, when migrating from `legacy-kv` v1 to `orders-kv` v2:

1. Inventory existing data and entity mappings: keyspaces/IDs, JSON fields, and owning applications.
2. Provision `orders-kv` v2 in staging, copy data via an approved operator workflow, and verify reads/writes on the new mount.
3. Grant separate Vault policies for `orders-kv/data/...`, `orders-kv/metadata/...`, and mount discovery per role/workload.
4. Run integration tests covering `CrudRepository`, list-dependent queries, `@Version`/CAS, and revision history if used.
5. Update `@Secret.backend`/configuration in a controlled release; avoid split-brain writes where some instances write to the old mount and others to the new mount without synchronization.
6. Monitor 403/404 rates, read/write latency, and discovery/list request counts, keeping an app and data rollback plan ready.
7. Once no legacy consumers remain, revoke old mount permissions per policy and dispose of residual data per security rules.

KV v2 retains revisions and supports CAS, yet data written to a v1 mount never appears automatically in a separate v2 mount. Similarly, upgrading an engine in place while keeping **the same mount name** is not a harmless "feature flag": review Vault's engine upgrade procedure, downtime/rollback steps, and impact on live clients.

## 12. Testing All Three Layers Properly: Discovery, CRUD, and ACL

To prove the repository picks the right mount and version, mocking `CrudRepository` in unit tests is insufficient. You need an isolated test Vault (dev/Testcontainers or managed test instance) with at least **two real mounts** (v1 and v2) and least-privilege test tokens.

### Test matrix

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Correct v1 mount | `legacy-kv` v1, entity backend `legacy-kv` | Repo reads/writes on v1 path |
| Correct v2 mount | `orders-kv` v2, entity backend `orders-kv` | Repo reads/writes on v2 data path |
| Wrong default mount | Entity omits `backend` while data sits in `orders-kv` | Does not silently read wrong data; surfaces misconfiguration |
| Missing mount discovery permission | Token blocked from `sys/internal/ui/mounts/...` in lab | Repo reports contextual error; does not fall back to v1 |
| Data `read` only | `findById` on permitted key | Read succeeds when mount metadata discovery is valid |
| Missing metadata `list` | Call `findAll` or prefix query | Explicit authorization failure without granting engine-wide list |
| Optimistic locking | Two copies at same version of a v2 secret | Second update fails with concurrency error |
| KV v2 delete | Call `deleteById` on a secret with history | Observe soft delete and metadata per v2 semantics |
| Wrong keyspace | Repo targets `profiles` while data sits under `settings` | Diagnose path mismatch, not auth failure |
| Different namespace | Token/request targets wrong Vault namespace | Never accidentally reads a same-named mount in another namespace |
| Invalid auth role | Bad test workload JWT/AppRole | Login fails before discovery; do not "fix" via data policies |
| Vault unavailable | Stop test proxy mid-lookup/CRUD | Bounded timeout/retry without logging credentials |

### Checking with the Vault CLI

The `vault kv` CLI is a convenient verification tool because it is mount-aware:

```bash
# Use valid operator credentials and dummy test data.
vault kv get orders-kv/profiles/payments
vault kv list orders-kv/profiles
vault kv metadata get orders-kv/profiles/payments
```

`vault kv metadata get` applies to KV v2. On KV v1, do not assume a secret is missing just because the metadata command fails: v1 engines lack v2's metadata API.

**Two separate test identities:** an operator token provisions fixtures, while the application token authenticates via Kubernetes/AppRole/cloud login with a least-privilege policy. Never run the application with a root token just to "make tests pass," as that hides workload discovery and ACL errors.

### Illustrative Spring Boot test

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class VaultRepositoryMountIntegrationTest {

    @Autowired
    OrdersSettingsRepository repository;

    @Test
    void readsFromDeclaredMount() {
        // Fixture: test Vault has orders-kv KV v2 enabled,
        // profiles/payments written, and read role granted.
        OrdersSettings entity = repository.findById("payments")
            .orElseThrow();

        assertThat(entity.endpoint).isNotBlank();
    }
}
```

This test assumes the Vault instance, mount, test data, and `vaultTemplate` bean are prepared before the Spring context creates the repository. `@SpringBootTest` alone does not start Vault, grant policies, or verify revisions. To verify **v1 vs. v2**, add a parallel test for `LegacyProfile` and inspect exact paths via CLI, server audit logs, or a test HTTP proxy.

## 13. Monitoring and Security During Repository Mount Discovery

Signals worth tracking:

- **Authentication:** failed login/re-login counts, Vault token TTLs, Kubernetes/AppRole/cloud identity errors.
- **Mount discovery:** `sys/internal/ui/mounts/...` frequency and latency, `403`/`404` counts, resolved mount, and detected engine version.
- **Repository CRUD:** errors by `read/write/list/delete` operation and **log-safe** mount name, avoiding paths containing tenant or personal IDs.
- **KV v2 CAS:** `OptimisticLockingFailureException` counts to spot concurrent update contention.
- **Availability:** timeouts, Vault HA routing, network/TLS errors, and readiness of Vault-dependent features.
- **Security:** verify tokens never hold `sudo`/root or engine-wide `list` simply because one repository reads a single ID.

Never log `X-Vault-Token`, `VaultResponse` bodies, `secret_id`, JWTs, entity values, full exception bodies, or raw property data. Even JSON mapped by Vault Repository can hold sensitive values: never call `entity.toString()` in request logs. Separate observable path/metadata names from secret contents.

Furthermore, a repository successfully reading a KV config document does **not** prove dynamic secret leases have renewed or PKI certificates remain valid. Token and lease/rotation lifecycles require dedicated management; `transit/` and `pki/` mounts are not KV and must never be put into `@Secret.backend`.

## 14. Pre-Production Checklist for Repositories

1. Does the entity's `@Secret(value=..., backend=...)` target the intended mount/namespace rather than accidentally falling back to `secret`?
2. Is the actual mount KV v1 or KV v2, confirmed via Vault mount metadata or operator CLI?
3. Is the application running a Spring Vault version with compatible KV v2 repository support and runtime discovery?
4. Does the workload token have both **data read access** and **mount visibility** at `sys/internal/ui/mounts/...`?
5. Do methods like `findAll`, `count`, or prefix ID queries have `list` on the appropriate data/metadata paths?
6. For KV v2, do policies separate `data`, `metadata`, `delete`, and `destroy` under least privilege?
7. If using `@Version`, have CAS and `OptimisticLockingFailureException` handling been tested?
8. Does repository `delete` satisfy business "deletion" semantics, or is a separate destroy workflow required?
9. Are there dedicated tests for v1 mounts, v2 mounts, wrong paths, under-privileged tokens, namespaces, and Vault unavailability?
10. When switching mounts or upgrading engines, are data/policy migrations and rollout/rollback plans in place?

**Conclusion:** With Vault Repository, **selecting a mount chooses the secrets engine location**, while **detecting the KV version chooses the right HTTP protocol for that engine**. `@Secret.backend` and `@Secret.value` define where entities live logically; since 2.4, Spring Vault Repository inspects mounts via `sys/internal/ui/mounts/...` to decide between KV v1 and KV v2 operations. Sound design pairs this with scoped Vault tokens/policies, clear understanding of `data`/`metadata` and CAS/versioning semantics, and testing under the application's real identity—never assuming a path string alone guarantees proper secret access.

### References

- [Spring Vault Reference — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
- [Spring Vault Reference — Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault API — Secret annotation](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html)
- [Spring Vault API — EnableVaultRepositories](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html)
- [Spring Vault API — VaultKeyValueAdapter](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/core/VaultKeyValueAdapter.html)
- [Spring Vault API — KeyValueDelegate](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/util/KeyValueDelegate.html)
- [HashiCorp Vault — KV Version 2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
