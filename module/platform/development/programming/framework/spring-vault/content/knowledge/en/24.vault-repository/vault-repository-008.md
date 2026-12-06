# Query Derivation Limitations Based on Identifier Properties

## 1. The Problem: Does Repository Mean Searching Any Property?

In **Spring Vault**, Java applications use `VaultTemplate` or `VaultOperations` to read, write, and delete secrets in HashiCorp Vault. When data is mapped to Java objects, **Vault Repository** brings part of the Spring Data Repository model into play: declaring entities, `@Id`, a `CrudRepository` interface, and query methods derived from method names.

A common misconception arises: if Spring Data JPA supports `findByOwnerTeam(String ownerTeam)` or `findByStatusAndRegion(...)`, then Vault Repository must support similar queries too. **That is false.** Vault KV is organized around **key/path → secret**, with no query engine or secondary indexes over JSON fields inside a secret. Vault Repository supports **derived queries with predicates restricted to the identifier property (ID)**, not filters over arbitrary business fields.

Suppose an entity contains:

- `id = "orders-prod-gateway"` — identifier mapping to the secret path.
- `ownerTeam = "payments"` — a data field in the body.
- `environment = "prod"` — a data field in the body.
- `clientSecret = "<redacted>"` — protected value.

`findByIdStartsWith("orders-prod-")` is a supported query form because **the filter predicate targets the ID**. Conversely, `findByOwnerTeam("payments")` is **not a supported derived query in Vault Repository**, even though `ownerTeam` exists on the entity.

A second caveat: **syntactically supported does not mean server-optimized**. For ID prefix or regex queries, the framework has to fetch Vault's key list and evaluate predicates on the client side. When a keyspace grows large, the cost and `list` permission requirements can become major constraints.

> Lesson scope: **Vault Repository** in Spring Vault over the KV secrets engine, ID-based query derivation, distinguishing filtering/sorting/paging, and performance and security constraints. This is not documentation for a SQL query engine, Elasticsearch, or a content-based secret search API.

## 2. Foundational Concepts

| Concept | Example | Role |
| --- | --- | --- |
| **Secrets engine mount** | `kv` | Where Vault mounts KV v1 or KV v2 |
| **Keyspace** | `integrations` | Prefix storing `IntegrationSecret` entities |
| **ID** | `orders-prod-gateway` | Final identifier segment of the secret; `String` type |
| **Logical secret path** | `integrations/orders-prod-gateway` | Logical path relative to the mount |
| **KV v2 raw data API** | `kv/data/integrations/orders-prod-gateway` | Actual HTTP API path to read/write the secret |
| **ID predicate** | `IdStartsWith("orders-")` | Condition Vault Repository can apply to the key list |
| **Payload property** | `ownerTeam`, `environment` | Field inside JSON secret; not auto-indexed for search |
| **Vault token policy** | `read`/`list` by path | Controls which workloads can read keys or view key lists |

An **entity ID** can be declared with Spring Data's `@Id`. A field named `id` can also be recognized as the identifier without annotation, though explicit `@Id` clarifies the mapping contract. In Vault Repository, the ID must be a `String`.

### Why can't Vault evaluate `WHERE ownerTeam = 'payments'`?

Vault KV protects secrets bound to paths. A read request logically asks "read a known key," and a list request asks "list key names under a context." Vault does not offer queries like "scan all JSON payloads, check `ownerTeam`, and return only matches" the way an indexed database does.

Consequently, Spring Vault Repository relies primarily on two strategies:

1. When **the exact ID is known**, access it directly by path.
2. When **filtering a set of IDs**, list keys under the keyspace, apply identifier predicates client-side, and optionally fetch matching secrets and sort them.

The second strategy can increase API calls, transferred data volume, and required Vault permissions. It must not be used to replace a business search system.

## 3. Minimal Entity and Repository

Example using a KV engine mounted at `kv` with keyspace `integrations`. Secret identifiers are managed by the application, such as `orders-prod-gateway`.

### 3.1. Entity declaration

```java
package com.example.vault;

import org.springframework.data.annotation.Id;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "integrations", backend = "kv")
public class IntegrationSecret {

    @Id
    private String id;

    private String ownerTeam;
    private String environment;
    private String clientSecret;

    public IntegrationSecret() {
        // Constructor for object mapping.
    }

    public IntegrationSecret(
            String id, String ownerTeam,
            String environment, String clientSecret) {
        this.id = id;
        this.ownerTeam = ownerTeam;
        this.environment = environment;
        this.clientSecret = clientSecret;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getOwnerTeam() { return ownerTeam; }
    public void setOwnerTeam(String ownerTeam) {
        this.ownerTeam = ownerTeam;
    }

    public String getEnvironment() { return environment; }
    public void setEnvironment(String environment) {
        this.environment = environment;
    }

    public String getClientSecret() { return clientSecret; }
    public void setClientSecret(String clientSecret) {
        this.clientSecret = clientSecret;
    }
}
```

The `@Secret` annotation marks the aggregate root and defines:

- `value = "integrations"`: **keyspace**; data lives at `integrations/<id>` inside the mount.
- `backend = "kv"`: Vault KV **mount** name, not `data/` or `metadata/`.
- `@Id String id`: identifier property mapping the Java object to the key.

**Never place `clientSecret` values into logs, `toString()`, exceptions, or HTTP responses**. Persistence entities may carry secrets; separate public DTOs from entities whenever a service exposes external APIs.

When the repository saves `IntegrationSecret("orders-prod-gateway", ...)`, the logical secret path is `integrations/orders-prod-gateway`. If the `kv` mount runs KV v2, Vault's HTTP data API path is `kv/data/integrations/orders-prod-gateway`. Spring Vault Repository detects the KV mount version and routes accordingly; never embed `data/` inside `@Secret.value` or `id`.

### 3.2. Repository declaration

```java
package com.example.vault;

import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface IntegrationSecretRepository
        extends CrudRepository<IntegrationSecret, String> {

    // Derived queries with predicates on the identifier property.
    List<IntegrationSecret> findByIdStartsWith(String prefix);

    List<IntegrationSecret> findByIdIn(List<String> ids);

    // Predicate remains on ID; sorting uses another field.
    List<IntegrationSecret>
            findTop5ByIdStartsWithOrderByEnvironmentAsc(String prefix);
}
```

`findById(...)`, `existsById(...)`, `save(...)`, and `deleteById(...)` are already inherited from `CrudRepository`; no need to redeclare them. In this example, `findByIdStartsWith(...)` and `findByIdIn(...)` are derived queries whose predicates operate on ID.

The method with `OrderByEnvironmentAsc` highlights a common point of confusion: **the restriction applies to query predicates**, while sorting can reference another property. That does **not** mean Vault sorts by `environment` server-side; Spring Vault performs the necessary processing on the client side.

### 3.3. Enabling repositories and dependencies

```java
package com.example.vault;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(
        basePackageClasses = IntegrationSecretRepository.class)
public class VaultRepositoryConfiguration {
    // Application config must supply VaultOperations/VaultTemplate
    // with the proper endpoint, auth, TLS, and session management.
}
```

Conceptual Gradle dependency setup:

```groovy
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    implementation("org.springframework.data:spring-data-keyvalue")
    // spring-data-commons is pulled in by Spring Data KeyValue.
}
```

Manage versions using a compatible Spring/Spring Data BOM and verify bean configuration mechanics for your **exact version**. `@EnableVaultRepositories` defaults to the `vaultTemplate` bean and matching KeyValue components; if Spring Cloud Vault auto-configuration is active, avoid creating competing session/client beans.

Spring Vault Repository is an **imperative** Spring Data abstraction. Do not assume a `ReactiveCrudRepository` works for Vault just because the project uses WebFlux. When non-blocking access is needed, evaluate `ReactiveVaultOperations` separately.

## 4. Permitted Derived Queries: Predicates on ID

The following method names express predicates on **the identifier property**, not searches inside the JSON payload.

| Example | Meaning on ID | Notes |
| --- | --- | --- |
| `findByIdStartsWith("orders-")` | ID starts with `"orders-"` | Consider keyspace listing cost |
| `findByIdEndsWith("-prod")` | ID ends with `"-prod"` | Client-side ID filtering |
| `findByIdContaining("-gateway-")` | ID contains substring | Does not search inside payload fields |
| `findByIdBetween("a", "m")` | ID lies in lexicographical range | ID is a string, not a numeric comparison |
| `findByIdGreaterThan("orders-m")` | ID is greater than threshold string | Not a secret timestamp comparison |
| `findByIdIn(List.of("a", "b"))` | ID belongs to provided set | Do not assume a single indexed request |
| `findByIdNot("old")` | ID differs from provided string | May have to inspect many keys |
| `findByIdRegex(Pattern)` | ID matches regex | Bound regex complexity and key count |
| `findByIdStartsWithAndIdEndsWith(...)` | Combined conditions on ID | Both predicates must still target ID |

Keywords such as `In`, `Between`, `Regex`, or `Not` depend on the Spring Vault version. Verify the supported keyword list and method signatures in your version's official documentation and test against a real Vault. Crucially, **syntax parsed by Spring Data PartTree does not guarantee a corresponding server-side query engine**.

### 4.1. Example workload-structured IDs

Suppose an application follows this ID convention:

```text
integrations/
  orders-dev-gateway
  orders-prod-gateway
  orders-prod-billing
  inventory-prod-gateway
```

With entity keyspace `integrations`:

```java
List<IntegrationSecret> ordersSecrets =
        repository.findByIdStartsWith("orders-");

List<IntegrationSecret> productionOrders =
        repository.findByIdStartsWith("orders-prod-");
```

Results filter by the ID string; they do **not** verify that the `environment` payload field equals `prod`. If the ID and payload disagree (ID contains `prod` while payload has `environment=dev`), the derived query still matches based on the ID.

Structured IDs make certain lookups expressible. Nevertheless, put only **non-sensitive metadata** in IDs; secret or partner names can be exposed to anyone holding `list` permission. Never embed passwords, access tokens, personal emails, or confidential data in paths.

### 4.2. Unsupported query cases

The following methods illustrate **what must not be placed in a Vault repository** as derived queries:

```java
// DO NOT declare these methods in a real Vault Repository.
// Invalid examples assuming backend payload querying:
List<IntegrationSecret> findByOwnerTeam(String ownerTeam);
List<IntegrationSecret> findByEnvironmentAndOwnerTeam(
        String environment, String ownerTeam);
List<IntegrationSecret> findByClientSecretContaining(String substring);
```

Even though those method names look valid in Spring Data JPA, **Vault Repository does not support predicates on those fields**. Depending on version and query parsing timing, the application can fail at repository initialization or at invocation time. Never assume **Java compilation success** means Vault can search payload contents.

Furthermore, **never rely on naming similarity to trick queries**: `findByEnvironment(...)` is still a predicate on the `environment` field even if environment names appear inside IDs.

### 4.3. Direct ID lookup vs. prefix query

`repository.findById("orders-prod-gateway")` accesses that exact secret directly. In contrast, `findByIdStartsWith("orders-prod-")` must **list IDs** in the keyspace before filtering.

Similarly, `findByIdIn(ids)` expresses an ID predicate via repository query derivation, yet should not be assumed to behave identically to a simple batch of known-key `findById` calls. If you already hold a small set of IDs, consider controlled direct lookups (checking concurrency requirements) rather than scanning the keyspace.

## 5. How Does the Repository Execute Derived Queries?

Logical flow of an ID-based query:

```mermaid
sequenceDiagram
    autonumber
    participant S as Java Service
    participant R as Vault Repository
    participant V as Vault KV engine
    participant Q as Client query processor

    S->>R: findByIdStartsWith("orders-")
    R->>V: LIST keyspace / context
    V-->>R: List of secret IDs
    R->>Q: Filter predicate on ID
    Q-->>R: Matching IDs
    loop For each ID to materialize
        R->>V: GET secret by key
        V-->>R: JSON secret data
    end
    R-->>S: List of Java entities
```

This diagram illustrates the general flow. Exact ordering among filtering, sorting, offset/limit, and body fetching **depends on the query**: for example, sorting by a payload field requires loading enough data to sort.

**Vault Repository never generates a Vault request like** `GET /query?ownerTeam=payments`. If a feature needs searching by `ownerTeam`, writing a SQL-looking repository method name will not magically add indexes to Vault.

### 5.1. LIST vs. GET

- **GET/read:** accesses a known secret path; requires Vault `read` capability.
- **LIST:** discovers key names under a context; requires `list` capability on the proper KV metadata/list path.
- **Metadata listing:** for KV v2, listing endpoints target the `metadata` path, separate from the `data` path used to read secret values.
- **Repository mount detection:** the framework may call `sys/internal/ui/mounts/...` to detect KV mounts/versions; policies and configs must permit the required mount lookup.

This produces a very common real-world scenario: **`findById` reads secrets cleanly, while `findByIdStartsWith` fails due to missing `list` permission**. Do not fix this by granting `read` across the whole mount; identify the exact required permissions and verify whether ID enumeration is justified by the business case.

### 5.2. Filtering is not authorization

Suppose an internal API receives `tenantId` and calls:

```java
List<IntegrationSecret> matches =
        repository.findByIdStartsWith(tenantId + "-");
```

**Never treat a prefix filter as a tenant security boundary.** The query may have to list the entire keyspace; the active Vault token decides which IDs are visible and which secrets can be read. If a service shares an overly broad token, prefix filtering in code does not guarantee tenant isolation across all failure paths.

Combine these safeguards:

1. Scope workload identities with Vault role/token policies covering only authorized paths.
2. Authenticate and authorize tenants at the API layer; never let callers supply arbitrary paths.
3. Normalize and validate IDs/prefixes against an allowlist; reject inputs containing `../`, slashes, or invalid characters.
4. Separate keyspaces/mounts or tokens/policies per tenant or workload group whenever strong boundaries are needed.
5. Verify that `list` cannot expose another tenant's secret names.

## 6. Sorting and Paging: Supported but Costly

A distinctive behavior of Spring Vault Repository:

**Predicates are supported only on ID; sorting can reference other properties.** Example:

```java
List<IntegrationSecret> firstFive =
        repository.findTop5ByIdStartsWithOrderByEnvironmentAsc("orders-");
```

This line does not mean Vault runs `ORDER BY environment LIMIT 5` on the server. The repository may have to list IDs, fetch matching secrets, and sort Java objects in the application. For paging/sorting, Spring Vault docs note retrieving ID lists and processing them to ensure stable results even if Vault's LIST order shifts; loading and sorting data can incur significant cost.

| Operation | Common Misconception | Actual Behavior to Account For |
| --- | --- | --- |
| `findByIdStartsWith(prefix)` | Vault searches prefixes via an index | Query processor filters the ID list |
| `findTop5ByIdStartsWith(...)` | Vault reads at most 5 keys | Check how IDs are fetched and where limits apply client-side |
| `OrderByEnvironmentAsc` | Vault server sorts payload fields | Field sorting may require loading secrets and sorting in memory |
| `Pageable` | Database-like server cursor/offset | Offset/limit operates over fetched keys/IDs; not a cursor query engine |
| `count()`/`findAll()` | Cheap lookup needing no list | Can list the context; weigh key count and permissions |
| `findByIdRegex(...)` | Full-text search engine | Regex applies to ID strings, not JSON contents |

**Consequence:** `Top5` and `Pageable.ofSize(5)` do not guarantee O(5) cost for every query. With 50,000 keys, building the first page sorted by a payload field can still be very expensive. Never back large listing dashboards with repository queries without strict data caps and measurements.

### 6.1. Paging and consistency

Vault KV does not provide a transactional snapshot across "LIST all keys → filter → GET each secret." While a query executes, another process can write or delete secrets:

- An ID appears in LIST, yet the subsequent GET returns missing.
- A secret updates between reads, so sorted results do not reflect a single consistent point in time.
- Pages fetched at different times can duplicate or skip items when the keyset changes.
- Offset-based pagination cannot guarantee exactly-once processing under frequent mutations.

If you need consistent lists and rich queries, use a data store built for indexing/search; let Vault continue **protecting and serving secrets** rather than acting as the application's primary database.

### 6.2. Never return secret-bearing entities just to render a list

An endpoint like `GET /integrations` might only need IDs and descriptive metadata, yet a repository query loads whole entities—including `clientSecret`. Returning entities directly over REST or logging collections during debugging creates severe secret-exposure risk.

Separate response DTOs, restrict token privileges, cap result sizes, and avoid public listing endpoints unless strictly necessary.

## 7. ID Design Conventions When Lookup by ID Is Needed

Because predicates center on ID, structured IDs let you express needed lookups without adding secondary indexes.

Illustrative convention:

```text
<service>-<environment>-<resource>
orders-prod-gateway
orders-prod-billing
orders-dev-gateway
inventory-prod-gateway
```

**Pros:** you can call `findByIdStartsWith("orders-prod-")` when the keyset is small and `list` is permitted.

**Cons:** data is not indexed just by naming IDs; queries still incur list overhead, IDs reveal metadata, environment changes can force path migrations, and there are no multi-key atomic updates. Packing every business attribute into an ID creates brittle maintenance constraints.

### Design options and trade-offs

| Design | When It Fits | Risks |
| --- | --- | --- |
| Opaque random IDs without metadata | Direct lookup by known ID | Cannot filter by business attributes |
| Workload-prefixed IDs | Small keyspaces needing ID grouping | Increases metadata leakage via LIST |
| Separate keyspaces by service/env | Narrowing scope and authorization | More paths/roles and migrations to manage |
| External metadata mapping | Need search by `ownerTeam`/`status`/`region` | Must keep index synchronized and secured |
| Dedicated database/search engine | Complex query/paging/sort at scale | Adds another datastore and Vault reference sync |

**Note:** if partitioning paths per tenant, Vault policies must align accordingly; path conventions in code alone do not enforce authorization boundaries. If you do not want `tenantId` exposed in Vault IDs, use opaque IDs and keep safe mappings in a separate metadata store.

## 8. When Searching by Non-ID Fields Is Required

A requirement like "find every integration owned by `ownerTeam=payments`" cannot be solved purely with Vault Repository derived queries. Options include:

### 8.1. ID known in the business layer: use direct lookup

When a request already supplies `integrationId`, prefer:

```java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public final class IntegrationLookupService {

    private final IntegrationSecretRepository repository;

    public IntegrationLookupService(IntegrationSecretRepository repository) {
        this.repository = repository;
    }

    public Optional<String> findClientSecret(String integrationId) {
        if (integrationId == null
                || !integrationId.matches("[a-z0-9-]{1,80}")) {
            throw new IllegalArgumentException("Invalid integration ID");
        }

        // Caller must authenticate/authorize access to this ID;
        // regex validates format, not authorization.
        return repository.findById(integrationId)
                .map(IntegrationSecret::getClientSecret);
    }
}
```

This illustrates an internal API. In production applications, **never return client secrets directly over REST**; consume secrets strictly inside authorized execution components. Consider having the service avoid returning raw secrets at all, calling external endpoints or signing requests directly inside the integration layer.

This is a direct lookup rather than a field-scanning derived query. Restrict path inputs and enforce real access rights via Vault policies.

### 8.2. External metadata index — store only non-sensitive references

If querying by `ownerTeam` is a core workflow, store **safe metadata** and the Vault secret ID in a searchable database:

```mermaid
flowchart LR
    API["API: find by ownerTeam"] --> DB["Metadata store / search index<br/>ownerTeam, environment, vaultSecretId"]
    DB --> IDs["Authorized IDs"]
    IDs --> VAULT["Vault KV<br/>GET per ID"]
    VAULT --> SV["Service processes secret internally"]
```

Principles:

1. The database/index stores **reference IDs** and genuinely non-sensitive metadata; never replicate `clientSecret`, tokens, SecretIDs, or private keys.
2. After receiving IDs from the index, the service must still **enforce business-layer and Vault authorization** before reading each secret.
3. Maintain a sync strategy for creations, updates, and deletions: outbox/saga, reconciliation jobs, version/checkpoints, or cleanup workflows.
4. Accept **eventual consistency** between the metadata store and Vault. The index may point to deleted keys or lag behind newly written keys.
5. Cap how many secrets can be fetched per request; use concurrency caps, timeouts, and observability.
6. Verify compliance rules: **even IDs, `ownerTeam`, and paths** can constitute sensitive metadata in some systems.

Never grant broad Vault `list` permissions simply because an index handles searching. Separating search should never widen workload privileges.

### 8.3. Client-side filtering after findAll — consider only at tiny scale

Technically, an application could call `findAll()` and filter `ownerTeam` with Java Streams. However, that is **not a derived query by `ownerTeam`**, and it loads every secret into memory—exposing far more secrets than necessary.

Consider this only as a tightly controlled internal fallback when **the keyspace is tiny**, permissions are explicit, record counts are capped, no excess sensitive data is loaded, and performance is measured. For growing production workloads, prefer a metadata store or ID-based lookup design.

## 9. Vault Policies: Reading an ID Differs from Listing IDs

A test setup with KV v2 mount `kv` and keyspace `integrations` might use an HCL policy:

```hcl
# Permission to read secrets by known ID.
path "kv/data/integrations/*" {
  capabilities = ["read"]
}

# Only if derived queries truly need to list keys.
path "kv/metadata/integrations" {
  capabilities = ["list"]
}
```

This policy is **illustrative for a test Vault**. The wildcard `*` allows reading multiple integrations, which may be **too broad for production**. In real systems, scope capabilities per app/environment/tenant and grant `list` only when approved.

On KV v1, read/list paths lack KV v2's `data/metadata` segments. Spring Vault Repository detects the mount version based on library version and configuration; Spring Vault docs also note mount lookup via `sys/internal/ui/mounts/...`, so the workload must be permitted to perform **the required mount detection** when the backend expects it. Never assume adding KV `list` alone fixes all bootstrap issues.

### 9.1. Comparing two policies

| Workload Policy | `findById(id)` | `findByIdStartsWith(prefix)` |
| --- | --- | --- |
| `read` on exact secret path, no `list` | Can succeed | May fail at the listing step |
| `list` on keyspace, no `read` | May fail at the read step | May see IDs but fail to materialize entities |
| Sufficient `read` + `list` on required scope | Reads authorized secrets | Filters IDs and reads secrets within scope |
| Root/admin token | Can produce false-positive "passing tests" | Hides least-privilege bugs; **never use in app tests** |

Behavior also depends on KV mount detection, auth role, namespace, and exact paths. Always test with the workload token and policy intended for production rather than using a root token to claim repository queries work.

### 9.2. LIST can leak metadata

A token holding `list` on `kv/metadata/integrations` can discover **key names** even without `read` access to secret values. In many organizations, service names, customer names, or environment tags embedded in IDs are sensitive in their own right.

Evaluate ID-based query derivation as an **enumeration** capability: control who can list, maximum key counts, request frequency, and auditing.

## 10. KV v2, Versioning, and Delete Semantics

Vault Repository supports KV v2 in newer Spring Vault versions; Spring Vault documentation notes runtime engine version detection. Never manually add `/data/` to IDs or keyspaces to "enable KV v2."

Key reminders when persisting objects through repositories:

- KV v2 stores secret versions; use `@Version` for optimistic locking/CAS when appropriate.
- Repository `save(...)` writes the entity JSON produced by the mapper; if unmapped fields reside at the same path, saving can **replace the body** and drop those fields. Govern keyspace schemas carefully.
- `delete(...)` on KV v2 has different semantics from **permanently destroying all versions**. Never assume `CrudRepository.delete(...)` irrevocably erases all history.
- `RevisionRepository` (where supported in your version) retrieves revisions by **ID**, without adding query capabilities over JSON properties.

Example entity with optimistic locking:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "integrations", backend = "kv")
class VersionedIntegrationSecret {

    @Id String id;
    @Version int version;
    String ownerTeam;
    String clientSecret;
}
```

If two processes edit the same secret starting from an old version, one write fails via CAS. This protects against **concurrent overwrites by ID**, not `findByOwnerTeam` filtering. When using `@Version`, verify numeric field types, KV v2 policies, and conflict handling for `OptimisticLockingFailureException`.

## 11. Performance, Observability, and Troubleshooting

### 11.1. Cost model

Suppose a keyspace holds `N` secret IDs, and `K` IDs match the predicate. A prefix ID query may have to retrieve many IDs before determining which `K` secrets to read. When sorting by a body field, the framework may materialize many or all candidate entities before sorting.

Actual cost depends on the engine, how Vault serves LIST, repository version, and sorting/paging mode; still, **there is no guarantee a prefix query costs proportional to final result size** like an indexed query.

For example, `Top10` caps **output**, not network call count. Measure Vault audit/HTTP metrics to observe actual LIST/GET counts instead of guessing from method names.

### 11.2. Metrics to monitor

- Execution duration of `findById`, `findByIdStartsWith`, `findAll`, and `count`.
- LIST and GET call counts against Vault per keyspace and workload group.
- Listed IDs vs. returned entities, especially for selective filters.
- Rates of `403` permission denials, `404` missing keys, `429`/`5xx`, and network timeouts.
- Heap memory/GC pressure when sorting or paging large sets.
- Key count growth over time and share of requests using broad predicates.
- `VaultSessionManager` login/renew/re-auth events, since expired tokens cause mid-query repository failures.

Never put `clientSecret`, Vault tokens, SecretIDs, ciphertexts, full entity JSON, or sensitive ID names into logs, metrics, or traces. If queries must be audited, log hashed/redacted IDs over a controlled internal channel.

### 11.3. Diagnostic table

| Symptom | Possible Cause | How to Diagnose |
| --- | --- | --- |
| Repository fails to initialize after adding `findByOwnerTeam` | Predicate does not target `@Id` | Switch to direct ID lookup or external metadata index |
| `findById` works while `findByIdStartsWith` returns `403` | Missing `list` on KV context | Inspect KV v2 `metadata` path, keyspace, and policy |
| Both `findById` and list queries fail | Auth role/path, KV mount/version, or mount detection permission | Inspect exact workload token and `sys/internal/ui/mounts` |
| `findByIdStartsWith` misses expected keys | ID violates naming convention, wrong keyspace, or concurrent change | Inspect logical paths and listed IDs in tests |
| `findTop10ByIdStartsWith` responds slowly | Repository lists many IDs or fetches/sorts entities | Measure LIST/GET counts, shrink keyspace, redesign queries |
| `findAll` loads too much data | Keyspace grew with an unbounded API | Do not expose endpoint; move to an indexed datastore |
| `deleteById` on KV v2 leaves old versions intact | Soft delete/versioning semantics | Distinguish delete, undelete, and destroy by permissions |
| `save` drops JSON fields outside the entity | Mapper rewrites full secret body | Govern schemas and avoid sharing paths across mismatched writers |
| Unit tests pass, production returns `403` | Tests used root token or mocks that skip policy checks | Run integration tests with real workload tokens/policies |

## 12. Practice: Demonstrating Derived Query Limits

Use an isolated test Vault and KV v2 mount `kv`. Never use production secrets or root tokens in test applications. Steps:

1. **Seed data:** save 4 `IntegrationSecret` entities with IDs `orders-dev-gateway`, `orders-prod-gateway`, `orders-prod-billing`, and `inventory-prod-gateway`; use dummy secrets such as `test-only-credential`.
2. **Verify direct lookup:** call `repository.findById("orders-prod-gateway")` and assert the returned object has the matching ID.
3. **Filter by ID:** call `findByIdStartsWith("orders-prod-")` and confirm only matching IDs return, independent of `ownerTeam`.
4. **Test non-ID field:** test declaring `findByOwnerTeam(...)` in a **separate test repository** and observe how your version rejects/fails it. Do not add broken methods to production repositories, as they can prevent the application context from starting.
5. **Test sorting:** call `findTop5ByIdStartsWithOrderByEnvironmentAsc("orders-")`; verify ordering and observe LIST/GET volume.
6. **Read-only policy:** create a test token with `read` on specific secrets and no `list`; run direct lookup vs. derived query to reproduce the missing capability error.
7. **Read+list policy:** grant `list` on the exact keyspace, verify the query works, and confirm the token cannot read outside its scope.
8. **Evaluate performance:** seed additional dummy IDs and compare latency/request counts; bound the dataset to avoid excessive load.
9. **Test concurrency:** delete or update a secret mid-list/GET; observe handling for missing or changing entries during a query.
10. **Inspect logs:** confirm no tokens, usernames/passwords, or full entities appear in exceptions, stdout, or traces.

### 12.1. Unit test for ID-based business logic

Example mocking the repository to verify the service reads only an authorized ID:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class IntegrationLookupServiceTest {

    @Test
    void looksUpByExactId() {
        IntegrationSecretRepository repository =
                Mockito.mock(IntegrationSecretRepository.class);

        IntegrationSecret secret = new IntegrationSecret(
                "orders-prod-gateway", "payments", "prod", "demo-only");
        when(repository.findById("orders-prod-gateway"))
                .thenReturn(Optional.of(secret));

        IntegrationLookupService service =
                new IntegrationLookupService(repository);

        assertEquals(Optional.of("demo-only"),
                service.findClientSecret("orders-prod-gateway"));
        verify(repository).findById("orders-prod-gateway");
    }
}
```

This unit test **does not prove Vault Repository has a query engine**; it only verifies the service calls `findById`. To verify query derivation and policies, you must run **integration tests against a real Vault**.

### 12.2. Why integration tests matter more for backend limits

In a test environment using Testcontainers Vault or an isolated Vault server:

- Enable a KV v2 mount and create the data path matching the keyspace.
- Run `@EnableVaultRepositories`, the Vault client, and workload auth with real dependencies.
- Confirm the framework detects the KV mount version; verify required policies on `sys/internal/ui/mounts/...`.
- Verify `findByIdStartsWith` returns expected results and missing `list` triggers Vault rejection.
- Verify rejection/failure of an `ownerTeam` filter method rather than relying on mock assumptions.
- Test sorting/paging and API call counts on a large enough dataset to expose costs.
- Verify IDs outside the role/policy scope cannot be read or listed; test multi-tenant boundaries.

Permission failures in repositories map to Java exceptions that can vary by version; avoid asserting a rigid exception subclass without observing runtime behavior first.

## 13. Pre-Deployment Checklist

- Clarify the goal: **lookup by ID** vs. **search by payload attributes**. Vault Repository only supports derived query predicates on `@Id`.
- Declare `@Secret` and `@Id String` explicitly, aligning mounts/keyspaces with your authorization design.
- Prefer `findById(id)` when the ID is known; never call `findAll()` just to find one key.
- Recognize that `findByIdStartsWith`, `findByIdIn`, and `findByIdRegex` may list IDs and apply predicates on the client.
- Never use `findByOwnerTeam`/`findByEnvironment` as a Vault derived query; move those to a metadata index or dedicated search backend.
- Sorting by non-ID fields may be syntactically valid, **yet is not pushed down to Vault**; paging/`TopN` does not guarantee low request or memory usage.
- Grant exact `read` and `list` capabilities on KV v1/v2 paths, and verify mount-detection permissions at repository startup.
- Treat `list` as permission to **see secret ID names**, never granting it automatically to every workload.
- Keep ID prefixes free of secret data; validate path inputs and **never treat prefix filtering as tenant authorization**.
- On KV v2, understand revisions, `@Version`/CAS, and delete/undelete/destroy; none of them create secondary indexes.
- Never store secret values in external indexes; if search is required, store only safe metadata with a consistent reconciliation mechanism.
- Monitor LIST/GET counts, latency, key counts, memory, policy denials, token/session lifecycles, and concurrency limits.
- Test against a real Vault with least-privilege tokens rather than mocks alone; keep secrets out of logs and REST responses.

**Remember:** Vault Repository uses the Spring Data model while remaining bound by HashiCorp Vault KV's architecture: **identifiers determine keys/paths, and JSON bodies have no search index**. Derived queries evaluate predicates only on `@Id`; sorting and paging run client-side and can be resource-intensive. Use direct ID lookups for secrets, grant `list` sparingly, and place business-field queries in a dedicated metadata store or search system.

## References

- Spring Vault — Vault Repositories, query derivation, paging/sorting, and KV v2: https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html
- Spring Vault — `VaultQuery` API (ID-only predicates): https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/query/VaultQuery.html
- Spring Vault — `@Secret` annotation: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html
- Spring Vault — `@EnableVaultRepositories`: https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html
