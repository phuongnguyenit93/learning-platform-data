# @Id and How Storage Keys Are Formed

## 1. Why Does an Entity's Identifier Determine Where Secrets Are Stored?

In the **Vault Repository** chapter, we use **Spring Vault** to work with **HashiCorp Vault** in the **Spring Data Repository** style. Instead of manually calling `VaultTemplate.read(...)` or `VaultOperations.opsForKeyValue(...)` every time, the application defines a Java entity and a repository interface; Spring Vault translates `save`, `findById`, and `deleteById` into requests against the **KV secrets engine**.

Unlike relational databases, KV has no tables, primary keys, or arbitrary indexes. Each object is stored at **a Vault key/path**. Choosing the `@Id` field therefore does more than establish identity in Java memory: it directly shapes the **storage path**, readback behavior, access permissions, and update consistency.

The Spring Vault documentation states the core rule:

```text
@Secret(backend = "secret", value = "partner-credentials")
@Id String id = "gateway-a"

Vault secrets engine mount: secret
Repository keyspace:         partner-credentials
Entity identifier:           gateway-a
Logical key:                 partner-credentials/gateway-a
Logical location:            secret/partner-credentials/gateway-a
KV v2 HTTP data endpoint:    /v1/secret/data/partner-credentials/gateway-a
```

**Learning goal:** Accurately explain the roles of `@Id`, `@Secret`, mount, keyspace, and KV API paths; prevent key collisions; validate IDs safely; understand KV v1 vs. KV v2 differences; and test save/read/delete behavior by ID.

## 2. Components Involved in Forming the Key

| Component | Source | Example | Role |
|---|---|---|---|
| **Vault mount** | `@Secret(backend = "...")` | `secret` | Where the KV secrets engine is mounted |
| **Keyspace** | `@Secret(value = "...")` or derived from entity type | `partner-credentials` | Logical prefix grouping entities |
| **ID** | `@Id` property or a property named `id` without annotation | `gateway-a` | Final identifier segment of the key |
| **Logical key** | `keyspace + "/" + id` | `partner-credentials/gateway-a` | Relative path inside the KV mount |
| **KV v1 HTTP path** | Mount + logical key | `/v1/secret/partner-credentials/gateway-a` | HTTP read/write on KV v1 |
| **KV v2 HTTP data path** | Mount + `data/` + logical key | `/v1/secret/data/partner-credentials/gateway-a` | Versioned KV v2 read/write |
| **KV v2 metadata path** | Mount + `metadata/` + keyspace | `/v1/secret/metadata/partner-credentials` | Lists keys in keyspace; holds no plaintext data |

Mapping sequence inside the repository:

```mermaid
flowchart TB
    E["Entity PartnerCredential<br/>id=gateway-a"]
    A["@Secret<br/>backend=secret<br/>value=partner-credentials"]
    I["@Id<br/>String id"]
    K["Logical key<br/>partner-credentials/gateway-a"]
    V{"KV engine version?"}
    V1["KV v1<br/>secret/partner-credentials/gateway-a"]
    V2["KV v2<br/>secret/data/partner-credentials/gateway-a"]
    E --> A
    E --> I
    A --> K
    I --> K
    K --> V
    V --> V1
    V --> V2
```

**Never conflate the three path layers**: `@Secret.value` is the **keyspace**, `@Secret.backend` is the **mount**, and `data/` or `metadata/` is a **KV v2 HTTP API** detail. Because the repository detects the mount type, developers must not manually prepend `data/` inside `@Secret.value`.

## 3. Which Annotation Is `@Id` in Spring Vault Really?

On Repository entities, `@Id` is Spring Data's **`org.springframework.data.annotation.Id`**. `@Secret` belongs to **`org.springframework.vault.repository.mapping.Secret`**.

```java
import org.springframework.data.annotation.Id;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "partner-credentials", backend = "secret")
public class PartnerCredential {

    @Id
    private String id;

    private String provider;
    private String apiKey;

    public PartnerCredential() {
        // Allows mapping layer to instantiate entity when reading from Vault.
    }

    public PartnerCredential(String id, String provider, String apiKey) {
        this.id = id;
        this.provider = provider;
        this.apiKey = apiKey;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getProvider() { return provider; }
    public void setProvider(String provider) { this.provider = provider; }

    public String getApiKey() { return apiKey; }
    public void setApiKey(String apiKey) { this.apiKey = apiKey; }

    @Override
    public String toString() {
        return "PartnerCredential[id=" + id + ", apiKey=REDACTED]";
    }
}
```

Rules to remember:

1. **IDs must map to `String`** in Vault Repository. The interface is typically `CrudRepository<PartnerCredential, String>`; do not use `Long`, `UUID`, or composite keys as the repository ID type expecting automatic JPA-style conversion.
2. **The field does not have to be named `id`.** For instance, `@Id private String integrationKey` still acts as the ID. Conversely, a property named `id` can be auto-detected without annotation, though declaring `@Id` explicitly is clearer.
3. **When both `@Id` and a field named `id` exist**, the `@Id`-annotated property takes precedence under Spring Vault's mapping rules. Avoid designing a class with two competing ID fields.
4. **`@Id` does not imply auto-generation.** In this setup, the application assigns a stable ID before saving; do not rely on the repository to auto-generate UUIDs or sequences like other databases.
5. **Do not confuse with JPA's `jakarta.persistence.Id` or `javax.persistence.Id`** for Vault Repository mapping. They belong to different repository modules with different identity and persistence semantics.

Spring Vault can reconstruct the ID property from **the Vault key used to locate the object**. With Spring Vault's default mapping, the JSON body stores regular attributes and `_class`; the ID serves as the path identifier and does not need to appear as an independent field inside the JSON body.

### Using an ID field not named `id`

```java
@Secret(value = "partner-credentials", backend = "secret")
class PartnerCredentialByCode {
    @Id
    String integrationCode;

    String apiKey;
}
```

With `integrationCode="gateway-a"`, the logical key is still `partner-credentials/gateway-a`. **The Java field name** determines which property acts as the identifier; **the field's value** determines the path suffix.

## 4. `@Secret` Defines the Keyspace and Mount

`@Secret` marks the aggregate root for Vault Repository. Two primary attributes:

| Attribute | Default | Custom Example |
|---|---|---|
| `backend` | `secret` | `backend="kv-app"` |
| `value` | Empty string, uses mapping keyspace convention | `value="partner-credentials"` |

When `value` is omitted, Spring Vault typically derives the keyspace from the entity type (e.g., `Credentials` becomes `credentials` in the official documentation). Avoid relying on the default class name for long-term storage if class or package renames are planned: **declaring the keyspace explicitly** keeps paths intact across refactors.

Example changing the mount while keeping the keyspace:

```java
@Secret(value = "partner-credentials", backend = "kv-app")
class PartnerCredential {
    @Id String id;
    String apiKey;
}
```

With `id="gateway-a"`, the logical location is `kv-app/partner-credentials/gateway-a`. If `kv-app` is KV v2, the Vault HTTP data endpoint is `kv-app/data/partner-credentials/gateway-a`.

**Never arbitrarily change `backend` or `value` once data exists**: changing either points the repository at a different set of keys. Existing secrets do not migrate automatically; migration requires a deliberate plan to read, write new paths, verify, switch consumers, and revoke/delete old paths.

The `@Secret` Javadoc allows using **SpEL** to compute the keyspace or mount per operation. While useful in specialized scenarios, dynamic paths are harder to govern with policies. For production workloads, prefer fixed mounts/keyspaces or values derived from trusted configuration; never concatenate raw user input into Vault paths.

## 5. End-to-End `save`, `findById`, and `deleteById` Example

Spring Vault repositories use the Spring Data API, so an interface is all you need:

```java
import org.springframework.data.repository.CrudRepository;

public interface PartnerCredentialRepository
        extends CrudRepository<PartnerCredential, String> {
}
```

Enable repository scanning on the target package:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(basePackageClasses =
        PartnerCredentialRepository.class)
class VaultRepositoryConfiguration {
    // Assumes VaultTemplate/VaultOperations bean,
    // authentication, TLS, and a valid SessionManager are already configured.
}
```

Key dependencies (versions governed by a compatible BOM/dependency management):

```xml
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
```

Spring Data Commons is a required component typically supplied via dependency management / Spring Data KeyValue. Spring Vault Repository does not work automatically just because Spring Cloud Vault Config Data is present; repository support, scan configuration, and a proper Vault client are required.

Service using the repository:

```java
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public final class PartnerCredentialService {
    private final PartnerCredentialRepository repository;

    public PartnerCredentialService(PartnerCredentialRepository repository) {
        this.repository = repository;
    }

    public void createDemo(String apiKey) {
        String id = "gateway-a"; // Application-supplied ID, not auto-generated.
        PartnerCredential record =
                new PartnerCredential(id, "gateway", apiKey);
        repository.save(record);
    }

    public Optional<PartnerCredential> findDemo() {
        return repository.findById("gateway-a");
    }

    public void deleteDemo() {
        repository.deleteById("gateway-a");
    }
}
```

Execution flow:

```mermaid
sequenceDiagram
    participant App as PartnerCredentialService
    participant Repo as Vault Repository
    participant Vault as Vault KV engine
    App->>Repo: save(entity id=gateway-a)
    Repo->>Vault: Write keyspace/id
    Vault-->>Repo: Write result
    App->>Repo: findById("gateway-a")
    Repo->>Vault: Read keyspace/id
    Vault-->>Repo: JSON body
    Repo-->>App: PartnerCredential
    App->>Repo: deleteById("gateway-a")
    Repo->>Vault: Delete keyspace/id
```

In a real application, `apiKey` is sensitive: never put real values in test logs, request paths, exceptions, or source code. Furthermore, `PartnerCredential` should normally be accessed through a narrow business interface rather than returned directly in HTTP responses.

### Inspecting via Vault CLI

If the mount is `secret` and the engine is **KV v2**, a lab operator can inspect it with:

```bash
# Use dedicated sandbox credentials; never print real secrets to a terminal.
# Inspect only metadata and versions when authorized.
vault kv metadata get -mount=secret \
  partner-credentials/gateway-a
```

Do not confuse `partner-credentials/gateway-a` (logical key) with `secret/data/partner-credentials/gateway-a` (HTTP API path). In Java code, `@Secret` must not contain KV v2's `data/` segment.

## 6. How Vault Stores the JSON Body and the Role of `@Id`

Spring Vault repositories use `VaultConverter` and `SecretDocument` to map Java entities to JSON and back. For `PartnerCredential`, stored data looks similar to:

```json
{
  "_class": "com.example.vault.PartnerCredential",
  "provider": "gateway",
  "apiKey": "<REDACTED>"
}
```

This illustrates the **logical payload** under default mapping; exact contents depend on converters and class packages. In KV v2, Vault's REST API wraps this payload inside a `data` object alongside version `metadata`; that outer envelope is not a field declared by the entity.

Rules:

- Simple-typed fields are stored as JSON properties; nested objects become JSON objects; lists/maps map accordingly.
- `_class` is type metadata that the mapper can write at the root or for nested polymorphic types to instantiate the right class on readback. Do not treat `_class` as a secret or path identifier.
- `@Id` serves to construct the `keyspace/id` key. When data is read from that key, the repository knows the identifier to repopulate on the entity.
- **`save` rewrites the entire mapped payload**. Unknown properties already present in Vault that are not mapped by the converter can **be lost** on save. The repository does not perform JSON merge/patch by default.
- If an entity was saved under one ID and later **changes ID** before `save`, a separate key is created. The old-ID record does not disappear automatically; "renaming" requires an explicit migration and cleanup workflow.

Therefore `@Id` should be a **stable** identifier separated from mutable fields such as display names, partner brand labels, or certificate states.

## 7. KV v1 vs. KV v2: Same ID, Different HTTP Paths

Spring Vault Repository supports KV v1 and, starting in Spring Vault 2.4, also supports **KV v2** with runtime secrets-engine version detection.

| Operation | KV v1 | KV v2 |
|---|---|---|
| Save entity by ID | Path `secret/partner-credentials/gateway-a` | HTTP path `secret/data/partner-credentials/gateway-a` |
| Read entity | Reads KV path | Reads `data` and converts inner payload to entity |
| List IDs | Lists matching prefix in KV | Lists `secret/metadata/partner-credentials` |
| `deleteById` | Deletes key per KV v1 behavior | **Soft-deletes latest version**, does not destroy all versions |
| Versioning | No KV v2 version history | Has version metadata; supports `@Version` for optimistic locking |
| Vault policy | Paths under `secret/...` | Separate permissions for `data/...` and `metadata/...` |

**Security notice:** On KV v2, `CrudRepository.delete(...)` or `deleteById(...)` issues a versioned KV **DELETE**, not a `destroy` permanently wiping values from stored versions. If legal or security mandates permanent erasure, implement a dedicated, authorized KV v2 destroy/metadata workflow rather than treating `deleteById` as sufficient.

### Example KV v2 policy for Repositories

```hcl
# Read/write/delete data inside the designated keyspace.
path "secret/data/partner-credentials/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# Only when count/findAll/derived ID queries requiring LIST are used:
path "secret/metadata/partner-credentials" {
  capabilities = ["list"]
}
```

Depending on how metadata is listed or read, additional child metadata paths may need review in real environments, yet **never open up `secret/metadata/*` by default**. Repositories also call **`sys/internal/ui/mounts/...`** to detect mount paths/versions, so ensure tokens can reach this endpoint per Vault's behavior and your active policies.

KV authorization is enforced by Vault **policies**, not by Java `@Id`. Even if a repository writes only inside `partner-credentials`, a token granted broad `secret/data/*` permissions could still access other secrets via lower-level clients.

## 8. `@Id` and `@Version` Are Not the Same Field

With KV v2, a secret can accumulate multiple **revisions/versions** under **the same logical key**. `@Id` selects **which key**, whereas `@Version` controls **which version is being updated**.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "partner-credentials", backend = "secret")
public class VersionedPartnerCredential {
    @Id String id;
    @Version int version;
    String apiKey;
}
```

| Field | Type | Role |
|---|---|---|
| `id` | `String` | Builds key `partner-credentials/gateway-a` |
| `version` | `int` / `long` or supported numeric type | Binds to KV v2 version/CAS to prevent unintended overwrites |
| `apiKey` | `String` | Secret content; can change without changing the path |

For instance, two instances read the same key at version 3. Instance A changes `apiKey` and calls `save`, advancing Vault to version 4. Instance B still holds the version 3 object; when it calls `save` with `@Version`, Spring Vault sends compare-and-set and Vault rejects the mismatch; the application receives `OptimisticLockingFailureException`.

```text
Repository ID: partner-credentials/gateway-a

Thread A: read version=3 ------ save with CAS=3 ---> version=4
Thread B: read version=3 --------------------------> CAS=3 rejected

ID stays the same; version guards concurrent update conflicts.
```

Do not confuse `@Version` with dynamic-secret lease TTLs. It is optimistic locking for **KV v2 storage**, distinct from `lease_id`/`lease_duration` on Database/AWS dynamic secrets.

**Keep in mind:** On entities **without `@Version`**, two concurrent saves for the same ID can silently overwrite each other and lose updates. Whenever concurrency control or version protection matters, use `@Version`/CAS on KV v2 and test concurrent updates.

## 9. IDs and Query Derivation: Filtering Only by Identifier

Vault has no SQL-like query engine. Spring Vault repositories offer a simple set of query methods, yet **predicates are only supported on the ID property**; sorting, paging, and `count` rely on listing the keyspace via Vault APIs rather than running an indexed query inside Vault.

Example:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

interface PartnerCredentialRepository
        extends CrudRepository<PartnerCredential, String> {

    List<PartnerCredential> findByIdStartsWith(String prefix);
}
```

`findByIdStartsWith("gateway-")` lists IDs in the keyspace and filters by ID prefix. It does **not** execute SQL `LIKE` or index the `provider` field. Do not write `findByProvider(...)` assuming Spring Vault queries JSON payloads like a relational database.

| Method | High-Level Behavior | Notes |
|---|---|---|
| `findById("gateway-a")` | Reads one exact key | Usually the most efficient and easiest to authorize |
| `existsById("gateway-a")` | Checks if key exists | Still incurs a Vault request and depends on ACL |
| `findByIdStartsWith("gateway-")` | Lists/collects IDs and filters by prefix | Requires LIST; cost scales with ID count |
| `findAll()` | Retrieves entities across keyspace | Can trigger many network calls |
| `count()` | Counts IDs via Vault list | Not a database `COUNT(*)` |
| Sorting/paging | Selects/sorts across fetched data/IDs | Not server-side indexed Vault pagination |

**Operational consequence:** Never use Vault Repository as a high-scale transactional store or multi-field search tool. It fits a controlled number of secrets/config objects accessed via ID-based CRUD. For business data requiring multi-column or relational queries, use an appropriate database and store only protected secrets in Vault.

## 10. Designing Safe, Stable, Vault-Path-Friendly IDs

Because IDs form part of the path, characters inside an ID affect keyspace layout, ACLs, audit logs, and list operations. **Never** pass an arbitrary string straight from an HTTP request as the `@Id` of a sensitive entity.

Principles:

1. **Keep IDs stable** per business entity. Use `gateway-a` or a string surrogate UUID if display names can change.
2. **Enforce a single normalized segment**: forbid `/`, `..`, backslashes, query/control characters, or ambiguous URL-encoded forms. Do not rely solely on client-side validation to keep users off other paths.
3. **Never embed credentials in IDs**: tokens, API keys, passwords, or email/PII would leak into paths, audit logs, telemetry, and LIST responses.
4. **Separate namespaces via keyspace/mount and Vault policies** rather than relying solely on user-supplied ID prefixes.
5. **Never change an ID simply because a display name or partner label changed**, as that creates a new path and leaves stale secrets behind at the old path.
6. **Enforce length and uniqueness rules** in the application; do not assume Vault Repository has SQL unique constraints or multi-key transactions.

Example application-level ID validator enforcing a single well-defined ASCII segment:

```java
import java.util.Objects;
import java.util.regex.Pattern;

public final class VaultKeyIds {
    private static final Pattern SAFE =
            Pattern.compile("[a-z0-9][a-z0-9_-]{2,63}");

    private VaultKeyIds() {}

    public static String requireSafeId(String id) {
        Objects.requireNonNull(id, "id");
        if (!SAFE.matcher(id).matches()) {
            throw new IllegalArgumentException(
                "ID must be a valid single path segment");
        }
        return id;
    }
}
```

This is an **application ID policy**, not a built-in Spring Vault character restriction. It intentionally forbids `/` so an ID cannot alter the keyspace hierarchy. If you need composite identity like tenant+integration, generate a **surrogate key** or canonical ID with collision checks, and verify tenant authorization in the business layer.

### Multi-tenancy cannot rely solely on `@Id`

Suppose tenant A and tenant B both define an integration `gateway-a`. Storing both in the same keyspace with `id="gateway-a"` overwrites **the exact same logical key**. Solutions include:

- Issuing a globally unique, non-sensitive ID while storing the tenant+integration → ID mapping in an appropriate metadata store.
- Or partitioning via trusted keyspaces/mounts and per-tenant Vault policies, carefully verifying how repositories configure keyspaces, mounts, and auth roles.

**Never** concatenate `tenantId + "/" + integrationId` from a request as an ID and treat that as access control. `@Id` determines the key, **Vault policies enforce the access boundary**, and Java must authenticate/authorize tenants in the business layer.

## 11. Relationship with Workload Authentication, Tokens, and Leases

Repositories operate over the **KV secrets engine**. Once a workload authenticates via Kubernetes, cloud IAM, AppRole, or another supported method, `VaultTemplate` attaches the Vault token to KV requests governed by policy.

Do not confuse these concepts:

| Concept | Meaning | Impact on `@Id` |
|---|---|---|
| Workload identity | Proof allowing the app to log into Vault | Does not generate or alter IDs |
| Vault token/policies | Permissions to read/write/list a keyspace | Restricts accessible paths |
| KV v1/v2 key | Storage location of an entity | Built from mount + keyspace + ID |
| KV v2 version | Revision of the same logical key | Tracked via `@Version`; does not change ID |
| Dynamic lease | Lifecycle of a dynamic secret from Database/AWS | **Not** a lease per KV Repository read |
| Transit/PKI operations | Cryptographic APIs and certificate issuance | Never use Repository IDs in place of these APIs |

Revoking a token causes subsequent Repository calls to fail, yet **it does not delete stored KV values** or change `@Id`. If a client already cached `apiKey` in RAM, Vault cannot wipe that memory copy. Static secret rotation requires coordination with the issuer/partner, KV versioning, and separate Java cache/consumer refresh.

For the Database secrets engine, dynamic credentials carry leases and need `SecretLeaseContainer` or another lease-aware mechanism for renewal/rotation. Never use `CrudRepository<Credential, String>` as a substitute for lease management. For Transit encryption and PKI, use `VaultOperations` and their dedicated operations/clients.

## 12. Common Pitfalls When Keys Are Not Where Expected

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `findById` returns empty despite `save` | Different ID, changed keyspace, wrong mount, or mismatched KV v1/v2 storage | Compare `backend`, `value`, ID, and mount version |
| Vault 404 on `secret/data/...` | Wrong logical path/mount, mount version mismatch, or KV v2 version was soft-deleted | Check keyspace/id and metadata using authorized credentials |
| Vault 403 during repo init/list | Token lacks policy, `sys/internal/ui/mounts` mount detection blocked, or missing `list` on metadata | Separate auth, data read, metadata list, and mount discovery errors |
| Class rename breaks reading old entities | Relied on default class-derived keyspace | Pin `@Secret(value=...)` explicitly and plan migrations |
| Saving another object overwrites previous data | Two objects share the same ID/keyspace, or whole-JSON rewrite dropped fields | Validate uniqueness and use `@Version`/CAS where needed |
| Old versions remain in KV v2 after `deleteById` | DELETE only soft-deletes the latest version | Distinguish soft delete, destroy, and metadata deletion |
| Query by `provider` fails to behave like SQL | Vault query derivation only filters by ID | Redesign keys or use another database/index |
| Slow `count` or `findAll` | LIST plus fetching multiple keys with no server-side index | Keep keyspaces small and avoid full scans |
| ID exposes account/tenant names | Email/PII embedded in Vault paths | Use opaque/surrogate IDs and sanitize logs |
| Tests pass with root token, fail in prod ACL | Root bypasses restrictions and has metadata rights | Test with realistic least-privilege policy tokens |

When diagnosing, walk step by step: **authentication → mount discovery → backend/keyspace → ID → KV version/path → data/list policy → JSON mapping**. Avoid changing everything at once so the root cause stays clear.

## 13. Testing: Proving `@Id` Is Used Properly

### 13.1. Unit testing ID format rules

No real Vault instance is needed to verify application ID rules:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VaultKeyIdsTest {
    @Test
    void acceptsStableSingleSegment() {
        assertEquals("gateway-a", VaultKeyIds.requireSafeId("gateway-a"));
    }

    @Test
    void rejectsPathCharactersAndEmptyIds() {
        assertThrows(IllegalArgumentException.class,
                () -> VaultKeyIds.requireSafeId("../other"));
        assertThrows(IllegalArgumentException.class,
                () -> VaultKeyIds.requireSafeId("tenant/a"));
        assertThrows(IllegalArgumentException.class,
                () -> VaultKeyIds.requireSafeId(""));
    }
}
```

This is a unit test for **the ID selection policy**. It does not exercise Spring Vault mapping or HTTP paths.

### 13.2. Integration testing with KV v2

Use a Vault sandbox/Testcontainers setup or isolated test Vault with `secret` mounted as KV v2, configuring the Repository and a narrowly scoped Vault token.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PartnerCredentialRepositoryIT {

    @Autowired PartnerCredentialRepository repository;

    @Test
    void storesAndReadsByStringId() {
        String id = "it-" + UUID.randomUUID().toString();
        PartnerCredential item =
                new PartnerCredential(id, "demo", "test-only-secret");

        try {
            repository.save(item);

            PartnerCredential loaded =
                    repository.findById(id).orElseThrow();
            assertEquals(id, loaded.getId());
            assertEquals("demo", loaded.getProvider());

            repository.deleteById(id);
            assertTrue(repository.findById(id).isEmpty());
        } finally {
            // Cleanup scoped strictly to test; never target production paths.
            repository.deleteById(id);
        }
    }
}
```

The example assumes test bootstrap already configures auth, TLS, KV mount, repository scanning, and dependencies. The Java snippet itself does not spin up a Vault container/database. On KV v2, `deleteById` soft-deletes rather than destroying all history; the sandbox needs a separate test-admin process for version/metadata cleanup.

**Additional tests worth adding:**

1. **Exact path:** After `save`, a test operator verifies the key sits under `partner-credentials/<id>`, with KV v2 HTTP path `secret/data/partner-credentials/<id>`.
2. **Alternate ID field name:** A test entity with `@Id String integrationCode` still stores under the value of `integrationCode`.
3. **Different keyspace:** A separate entity `@Secret(value="other-space")` cannot read the same ID if data only lives in the original keyspace.
4. **Collision:** Two saves with the same ID overwrite the same key; verify `@Version` catches lost updates on KV v2.
5. **Prefix query:** `findByIdStartsWith(...)` returns only matching IDs and requires LIST permission; do not expect filtering by JSON fields.
6. **Negative permissions:** A `read`-only token cannot `save`; a token lacking `list` on metadata cannot execute full scan methods.
7. **Mount discovery:** Verify the test workload policy works with Repository calls to `sys/internal/ui/mounts/...`.
8. **Soft delete:** After `deleteById`, verify the latest version is deleted per KV v2 without mistaking it for destroying all versions.
9. **Security:** Confirm no tokens, passwords, raw JSON secrets, or PII appear in logs or test output.

### Acceptance criteria

| Assertion | What Must Be Proven |
|---|---|
| `repo.save(entity)` + `findById(id)` | Entity reads back under the **same keyspace/id** |
| `repo.findById(otherId)` | Never reads the wrong key |
| `@Secret.backend` changed | Entity lands in the new mount, not accidentally written to the old mount |
| ID query derivation | Produces accurate results, and LIST policy is verified |
| KV v2 + `@Version` | Stale-version update triggers an optimistic locking failure |
| Low-privilege token | Cannot bypass Vault ACLs via Repository calls |
| v2 Delete | Distinguishes soft delete from permanent destroy |

## 14. Practice Exercises

**Scenario A — Why can't the object be found?** An entity named `Credentials` was saved when `@Secret` had no `value`. Later, the team renamed the class to `PartnerCredential`. The repository can no longer find old objects using the same ID. Analyze the default keyspace behavior and design a safe migration.

**Scenario B — Collision between two tenants.** Tenant A and Tenant B both use `id="gateway-a"` in the same keyspace. Prove they point to the same logical key, explain Vault policy implications, and propose either surrogate IDs or keyspace partitioning.

**Scenario C — Read succeeds, list fails.** `findById` works while `findAll`/`count` fail with 403 on KV v2. Write the minimal policy for data reads and metadata listing, and check mount detection.

**Scenario D — Concurrent updates.** Two processes load the same entity at version 8 and both edit `apiKey`. Draw the CAS timeline with `@Version` and show how to handle `OptimisticLockingFailureException` without overwriting newer data.

**Scenario E — DELETE is not destroy.** Audits show `deleteById` succeeded, yet older versions remain in KV v2 metadata/history. Distinguish soft-delete, destroy, and data-removal responsibilities under security procedures.

**Scenario F — Picking the right tool.** An application needs to (1) store a few dozen integration credentials by ID, (2) issue dynamic database users, (3) encrypt fields with Transit, and (4) issue PKI certificates. Identify which requirements fit Vault Repository and which require `VaultOperations`/engine-specific APIs with token/lease management.

A complete answer must show **mount + keyspace + ID → logical key**, HTTP path permissions, ID stability, KV v1/v2 semantics, and testing strategy.

## 15. Official References

- [Spring Vault — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html): `@Id`, `@Secret`, keyspace/id, JSON mapping, KV v1/v2, query methods, and `@Version`.
- [Spring Vault — Secret annotation Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html): `value` (keyspace), `backend` (mount), SpEL.
- [Spring Vault — EnableVaultRepositories Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html): enabling repository scanning.
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/v2 API paths, mount detection, and versioning.
- [Spring Vault — SecretDocument Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/convert/SecretDocument.html): identifier, version, and JSON body.
- [Spring Data Commons — Repositories](https://docs.spring.io/spring-data/commons/reference/repositories.html): `CrudRepository`, query derivation, and repository configuration.
- [HashiCorp Vault — KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): `data`/`metadata` paths, soft-delete/destroy, and CAS.
- [HashiCorp Vault — Policy concepts](https://developer.hashicorp.com/vault/docs/concepts/policies): path-based ACLs and the principle of least privilege.
