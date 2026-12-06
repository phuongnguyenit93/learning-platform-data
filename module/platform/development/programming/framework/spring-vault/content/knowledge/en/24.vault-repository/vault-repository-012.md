# Testing Mapping and Avoiding Relational Database Assumptions

> **Scope:** Spring Vault — **Vault Repository** chapter. This lesson focuses on verifying how Java data is stored and read back via Vault Repository, while clarifying behaviors you **must not extrapolate** from Spring Data/JPA onto HashiCorp Vault. Examples target the KV secrets engine, especially KV v2.

## 1. Why Must Testing Differ from Relational Database Repositories?

Spring Vault provides **Vault Repository** built on familiar Spring Data abstractions such as `CrudRepository`. In code, you can call `save`, `findById`, `findAll`, `count`, `deleteById`, annotate entities with `@Secret` and `@Id`, and define derived query methods. That makes the interface look like a JPA Repository, yet the storage mechanics underneath are completely different:

- **Vault KV stores secrets by path.** A repository saves an object as key/value data under a path derived from its keyspace and ID, e.g., mount `secret`, keyspace `client-secrets`, ID `client-a`.
- **Object contents map to JSON documents**, not rows and columns of SQL tables. `VaultConverter` translates between Java types and `SecretDocument`.
- **Vault KV has no query engine over business attributes.** Vault Repository query derivation restricts search predicates to the ID property. Listing IDs, paging, and sorting may require fetching data and processing on the client side.
- **There are no table relationships, foreign keys, JOINs, or multi-entity ACID transactions** just because a repository extends `CrudRepository`. Every secret path is an independent data scope.
- **KV v2 has versions and CAS**, yet secret versioning does not turn Vault into a relational database. Deleting via a repository on KV v2 does not permanently destroy all secret versions.

Mental model when testing:

```mermaid
flowchart LR
    A["Java object"] --> B["VaultConverter"]
    B --> C["SecretDocument / JSON"]
    C --> D["Vault Repository"]
    D --> E["Vault KV mount + keyspace + ID"]
    E --> F["Vault KV v1/v2"]
    F --> G["Read JSON and map back"]
```

**Learning goal:** design Java → Vault → Java round-trip tests; verify nested fields, collections, paths, and versions; distinguish ID queries from SQL column queries; and catch "false-green" tests caused by mocks, overly broad Vault permissions, or test data leaking across environments.

## 2. The Actual Mapping Contract of Vault Repository

A minimal domain sample:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "client-secrets", backend = "secret")
public class ClientSecret {

    @Id
    public String id;
    public String owner;
    public List<String> scopes;
    public ConnectionInfo connection;

    public ClientSecret() {
    }
}

public class ConnectionInfo {
    public String region;
    public boolean tlsEnabled;

    public ConnectionInfo() {
    }
}

public interface ClientSecretRepository
        extends CrudRepository<ClientSecret, String> {

    // Valid: predicate targets the ID property.
    List<ClientSecret> findByIdStartsWith(String prefix);

    // Pageable is handled per Vault Repository semantics.
    List<ClientSecret> findByIdStartsWith(String prefix, Pageable page);
}
```

In a real Java project, place these `public` types into **separate `.java` files**; they are grouped here solely to illustrate the mapping contract. `@Secret.value` selects the keyspace, `@Secret.backend` selects the Vault mount (e.g., `secret`), and `@Id` marks the entity key of type `String`. The logical path here is `secret/client-secrets/<id>`; for **KV v2**, Vault APIs use technical routes `/data/` and `/metadata/` inside the mount. Never add `data/` into `@Secret.value`.

A created document looks **illustratively** like this (additional technical metadata and exact layout can vary by converter/version):

```json
{
  "_class": "example.ClientSecret",
  "owner": "billing",
  "scopes": ["read:invoices", "write:invoices"],
  "connection": {
    "region": "ap-southeast-1",
    "tlsEnabled": true
  }
}
```

Key behaviors to verify:

1. **Path derived from ID.** ID is a `String` identifying the secret; never assume SQL-style auto-increment generation. Verify reading back the exact ID from the path. Restrict IDs to a single safe path segment (such as UUIDs or validated slugs), rejecting `/` or path-traversal sequences.
2. **Scalar fields and collections.** Strings, booleans, lists, and maps must restore their exact values, elements, and structure. Never stop at checking `findById().isPresent()`.
3. **Nested objects.** `ConnectionInfo` is stored as a nested document; there are no child tables, foreign keys, or implicit JOINs.
4. **Type metadata.** Default mapping may write a `_class` field to identify types on read, especially at root or polymorphic types. Treat package/class renames as data-compatibility changes; avoid brittle tests asserting internal JSON formatting details unless governed by an explicit contract.
5. **Unmapped fields.** `save` rewrites the whole document. Overwriting with an object missing fields that previously existed in the secret can drop those unmapped fields. This is not SQL `UPDATE table SET one_column=...`.
6. **Custom types.** If using domain types such as value objects, enums, dates/times, or custom formats, test real round-trips. When defaults fall short, configure `VaultCustomConversions` and test bidirectional conversion on real data.

**Principle:** assert both the restored Java values *and* structural storage compatibility. Avoid brittle full-JSON string comparisons sensitive to key order, or tests where a mocked repository merely returns the same object the test passed in.

## 3. Preparing an Integration Test Environment

Unit tests can verify repository-calling logic and object transformations, yet **cannot prove** mounts, ACLs, KV v1/v2 behavior, paths, `LIST`, CAS, or how Spring Vault communicates with a real Vault. For those contracts, run integration tests against a **test-only Vault**, such as a Vault dev container or isolated test Vault server.

### Pre-flight checklist

| Component | Preparation | What to Verify |
|---|---|---|
| Vault | Test instance, address, and matching TLS certificates | Container/instance is `unsealed` and ready to serve requests |
| KV mount | KV v1 or KV v2 mount per test; document exact version | Repository detects the mount and engine version accurately |
| Token/workload identity | Least-privilege test token or CI auth method | Token is valid and authorized on the exact paths |
| Test data | Dedicated keyspace, IDs prefixed with `it-` or UUID | Does not overwrite secrets from other tests |
| Libraries | `spring-vault-core`, `spring-data-commons`, `spring-data-keyvalue`, JUnit 5 | Spring Data version aligns with Spring Vault; repository scanning enabled |
| Test lifecycle | Controlled setup and cleanup | No leftover secrets post-test; never log tokens |

Example enabling repositories in a Spring context that already has a `VaultTemplate` bean:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(basePackageClasses = ClientSecretRepository.class)
class VaultRepositoryConfiguration {
    // VaultTemplate is configured in the application's Vault client configuration.
}
```

In Spring Boot projects, Vault connectivity and authentication live in the infrastructure configuration layer; the snippet above only enables repository scanning. If `VaultTemplate` does not exist yet, supply a valid Vault connection bean matching your Spring Vault version. **Never hardcode root tokens** in tests or source code.

To create a test KV v2 mount using the Vault CLI pointed at a **dev/test Vault**:

```bash
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN="<test-token>"

# Run once if the repo-it mount does not exist yet.
vault secrets enable -path=repo-it -version=2 kv
vault secrets list -detailed
```

Then set `backend = "repo-it"` on the test entity. If your dev instance already has a KV v2 `secret/` mount, you can use it with a test-only keyspace. Example commands are **strictly for test environments**; never run them against a Vault storing real secrets.

### Vault permissions directly impact test outcomes

On KV v2, data reads/writes and key listings use distinct ACL routes: `secret/data/...` and `secret/metadata/...`. Illustrative policy when mount is `repo-it` and keyspace is `client-secrets`:

```hcl
path "repo-it/data/client-secrets/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "repo-it/metadata/client-secrets" {
  capabilities = ["list"]
}

path "repo-it/metadata/client-secrets/*" {
  capabilities = ["read", "list"]
}

# Repositories discover mount info via this internal endpoint.
# Verify actual policies against your Vault version and mount layout.
path "sys/internal/ui/mounts/repo-it" {
  capabilities = ["read"]
}
```

This is a **reference template**, not a verified universal minimal policy for every topology. `findById` succeeding **does not** prove `findAll`, `count`, or ID queries will work: collection operations may need `list` on metadata. Always distinguish `403 permission denied` from `404` missing path/secret, KV version mismatches, and data conversion errors.

## 4. Round-Trip Testing: Java → Vault → Java

The first test ensures the entity travels through the converter, HTTP requests, and real KV engine. Assume `ClientSecretRepository` is injected from a test configuration pointing to a **test-only Vault**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ClientSecretRepositoryIT {

    @Autowired ClientSecretRepository repository;

    @Test
    void saveThenReadRestoresNestedFieldsAndList() {
        String id = "it-" + UUID.randomUUID();

        ClientSecret expected = new ClientSecret();
        expected.id = id;
        expected.owner = "billing";
        expected.scopes = List.of("read:invoices", "write:invoices");
        expected.connection = new ConnectionInfo();
        expected.connection.region = "ap-southeast-1";
        expected.connection.tlsEnabled = true;

        try {
            repository.save(expected);

            ClientSecret actual = repository.findById(id).orElseThrow();
            assertEquals(id, actual.id);
            assertEquals("billing", actual.owner);
            assertEquals(expected.scopes, actual.scopes);
            assertNotNull(actual.connection);
            assertEquals("ap-southeast-1", actual.connection.region);
            assertTrue(actual.connection.tlsEnabled);
        } finally {
            repository.deleteById(id);
        }
    }
}
```

This is a repository-level test in an application configured to reach Vault; project imports and bootstrap must match your actual Spring Boot/Spring Vault versions. Key traits that make this test valuable:

- **Random IDs** avoid collisions in parallel runs; a CI-dedicated keyspace/mount bounds cleanup scope.
- `findById` runs **after `save`** against real Vault; the test never accepts mocked results or unserialized Java instances.
- Compares **inner values** of nested objects and collections rather than merely checking counts or `assertNotNull`.
- `finally` cleans up only the created ID. If cleanup fails, investigate separately rather than polluting later tests; never run `deleteAll` on a shared keyspace.
- You can inspect secrets via the Vault CLI/API while debugging path or JSON discrepancies. Never print real passwords/tokens into test reports.

### Essential negative test cases to add

| Scenario | Action | What Must Be Proven |
|---|---|---|
| Non-existent ID | `findById("it-missing-...")` | Returns `Optional.empty()` when path has no secret; does not fabricate an object |
| ID violates path rules | Validate in service before calling repository | Rejects `/`, empty strings, or disallowed characters per system ID policy |
| Missing nested object | Read legacy record lacking `connection` | Domain handles null/defaults intentionally rather than assuming auto schema migration |
| Empty lists, nulls, newly added fields | Round-trip each case | Distinguishes "empty" vs. "absent" per the project's converter contract |
| Custom types | Save and read with `VaultCustomConversions` | Bidirectional conversion preserves values and reports errors clearly |
| Legacy record has unmapped fields | Read then `save`, inspect raw secret | Whole-document overwrite can drop unmapped fields |
| Expired token / insufficient permissions | Run with a restricted test identity | Surfaces auth/permission error; never collapses failure into "secret not found" |
| Wrong mount or wrong KV version | Point test at incompatible mount | Fails clearly instead of silently returning empty data |

Do not collapse all these tests into one suite running under an admin token. Separate **a positive functional suite** from **a permission-denial suite** using scoped identities.

## 5. Query Derivation: Where SQL Misconceptions Happen Most

Spring Data derives queries from method names. For Vault Repository, **supported predicates apply strictly to the ID property**:

```java
interface ClientSecretRepository
        extends CrudRepository<ClientSecret, String> {

    // Meaningful: filters IDs by prefix.
    List<ClientSecret> findByIdStartsWith(String prefix);

    // Must NOT be treated like SQL WHERE owner = ?.
    // List<ClientSecret> findByOwner(String owner);
}
```

Vault KV maintains no secondary indexes on `owner`, `region`, or `scopes` like a database. Query execution may have to `LIST` IDs under the context path, filter those IDs, and then load matching documents. Test with discriminating data:

1. Create `it-alpha-1` with `owner="billing"`.
2. Create `it-alpha-2` with `owner="shipping"`.
3. Create `it-beta-1` with `owner="billing"`.
4. Call `findByIdStartsWith("it-alpha-")` and assert the **ID set** returned matches the two alpha IDs exactly.
5. Verify `owner` is not a query criterion handled by Vault: if the application needs lookups by owner, build a dedicated index/query source (e.g., an appropriate database) or deliberately scan a small bounded set with accounted cost.
6. Delete the exact three test IDs without touching IDs outside the prefix.

For results from `LIST`, **never rely on Vault's natural ordering**. Assert ordering in tests only when the method explicitly declares sorting.

### Paging and sorting are not equivalent to SQL `LIMIT/OFFSET`

Query methods can accept `Pageable` and `Sort`, yet Spring Vault describes listing IDs and applying paging/sorting **client-side**. To return ordered pages accurately, the application may have to read more secrets than fit on a single page. This impacts:

- **I/O cost:** fetching a large listing can trigger many secret-read requests.
- **Latency:** sorting by payload attributes requires loading candidate objects.
- **Consistency:** concurrent writes or deletes between page reads can shift the dataset.
- **Security:** `LIST` permissions and secret-read permissions must be evaluated separately.

To test properly, seed at least 10 secrets with distinct IDs, request a small page size, and verify **result sets, totals, ordering under `Sort`, and behavior during concurrent updates/deletes**. Measure request counts or timings in the test environment. Never run a 2-record test and conclude the solution scales like an indexed database.

## 6. Common Misconceptions When Moving from JPA to Vault Repository

| Assumption from SQL/JPA | Reality in Vault Repository | Evidence to Gather via Tests |
|---|---|---|
| `save` works like updating a few columns | Repository rewrites the entire document; unmapped data risks being lost | Insert an unmapped field, re-save, and inspect raw stored data |
| `findByOwner` generates `WHERE owner = ?` | Query predicates support ID only; no secondary indexes on business fields | Test `findByIdStartsWith`; never assume method names search owner |
| `findAll` is an efficient SQL `SELECT` at any scale | Must list keys/read via Vault API; depends on `LIST` permissions | Run under scoped policies and observe request counts/latency |
| `Pageable` equals server-side `LIMIT` | Paging/sorting may happen in client memory | Compare timings and request counts on larger datasets |
| Nested objects imply relational tables | Nested data is JSON with no FKs, JOINs, or table cascades | Inspect raw JSON and verify nested payloads |
| `@Id` auto-generates numeric keys like a DB | `String` ID property maps directly into the secret path | Test explicit IDs and path-validation rules |
| `@Transactional` makes multi-secret writes atomic | Repositories provide no multi-record relational transactions | Simulate failure mid-write across two paths and test recovery |
| `deleteById` erases all traces of data | On KV v2, `DELETE` does not `destroy` full history | Inspect metadata/versions and retention/destruction policies |
| Concurrent writes are fine with "last write wins" | KV v2 provides `@Version` and CAS to detect conflicts | Test two independent copies updating the same secret |
| New entities automatically stay compatible with old data | JSON has no automatic JPA schema migration | Test legacy payloads with missing or renamed fields |
| Reading by ID means every query is authorized | Collection queries need `LIST` and mount discovery uses internal APIs | Test `findById`, `findAll`, `count`, and ID queries separately |

When reading stack traces showing `DataAccessException` or Spring Data exceptions, always inspect **the HTTP operation, Vault path, KV version, and policy**. Java abstraction names never turn the Vault API into SQL.

## 7. KV v2, `@Version`, and Concurrent Write Testing

KV v2 retains secret versions. Spring Vault supports optimistic locking through a numeric `@Version` property (such as `int` or `long`). On updates, the repository attaches the expected version to the CAS request. If another thread modified the secret in the meantime, the stale-version update fails instead of silently overwriting.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "versioned-secrets", backend = "repo-it")
public class VersionedSecret {
    @Id
    public String id;

    @Version
    public long version;

    public String value;

    public VersionedSecret() {
    }
}
```

**Minimal KV v2 test** (using a repository for `VersionedSecret`):

1. Create a record and read it into **two independent instances**, A and B.
2. Modify `A.value` and call `save(A)`. Verify the update succeeds.
3. Modify `B.value` and call `save(B)` with the stale version.
4. Expect `OptimisticLockingFailureException`; read back from Vault to confirm A's value remains intact.
5. Clean up the exact created ID. Never reuse instance A as B, or you fail to simulate a stale copy.

A test asserting only "last write wins" does not test CAS behavior. On KV v1, **do not assume** the same version test applies, because v1 does not track versions like KV v2.

Calling `deleteById` on KV v2 follows the KV engine's delete semantics: access to the current version changes, yet historical data is not automatically **destroyed**. If compliance mandates permanent erasure, invoke dedicated, authorized administrative APIs/operations and verify them independently. Never write a test checking only `findById().isEmpty()` and claim every version was physically purged.

## 8. Designing a Strong, Cost-Effective Test Suite

Divide tests into three layers by **what they genuinely prove**:

| Layer | Purpose | Reliable Example Assertions |
|---|---|---|
| Domain/service unit tests | Verify ID rules, null handling, and service reaction to repository errors | ID containing `/` is rejected before touching Vault; service never leaks secrets into logs |
| Mapping tests | Verify converters/serializers with custom types, legacy JSON, nested structures | Java object → `SecretDocument` → object preserves all fields and custom conversions |
| Vault integration tests | Verify real paths, auth, ACLs, KV v2, CRUD, `LIST`, paging/sorting, CAS, delete semantics | Saves/reads exact secret; token lacking `list` fails intentionally; stale version is rejected |

Recommended scenario matrix for the **Vault Repository module**:

| Code | Test Case | Input Condition | Expected Outcome |
|---|---|---|---|
| M01 | Basic round-trip | String ID + 2 scalar fields | Exact fields and ID restored on read |
| M02 | Nested object/collection | Child object, List, Map | Values and structures preserved |
| M03 | Schema evolution | Raw secret missing new field | Reads cleanly or fails per explicit contract |
| M04 | Overwrite | Secret holds unmapped field | Demonstrates whole-document write drops unmapped fields |
| Q01 | ID query | 3 IDs, 2 sharing prefix | Returns exact two matching IDs |
| Q02 | Sorting/paging | Multiple IDs, varied payloads | Accurate ordering/page; client cost noted |
| Q03 | Limited ACL | Token has `read`, lacks `list` | `findById` succeeds; collection queries denied |
| V01 | KV v2 CAS | Two objects sharing initial version | Second save from stale object rejected |
| V02 | Delete/version history | KV v2 with multiple versions | Delete is not confused with destroying all versions |
| S01 | Mount discovery | Policy lacks mount-discovery permission | Repository error surfaced clearly; fixed with proper policy |
| E01 | Token expired/revoked | Expired test identity | Auth error surfaced; never returns null secret as success |

**Test data strategy:** use clear test mount/keyspace names and unique UUIDs per test. Avoid destructive tests in shared keyspaces. If full cleanup is needed, run it only on **fixtures wholly owned by the test**; never call `deleteAll` against a business mount.

### Preventing "false-green" CI runs

1. Never call `repository.save` on a mock and assert against the mocked return value to claim mapping works.
2. Never use a root token to test normal permissions: root bypasses limits real application policies must obey.
3. Never rely solely on single-record happy-path tests: include datasets distinguishing IDs/owners, nested objects, and unmapped fields.
4. Never mutate mount configs mid-run across parallel tests; CI should provision isolated containers/environments or dedicated test spaces.
5. When tests fail, log **HTTP status, operation, sanitized path, exception type, and request correlation ID**. Never write tokens, passwords, or raw secret payloads into logs.

## 9. Real-World Scenario: Secrets for a Payment Service

Suppose a Java service stores sensitive connection settings with `clientId`, `clientSecret`, `region`, and `allowedScopes`. The team wants to write:

```java
// SQL/JPA expectation, NOT a Vault query contract:
// List<ClientSecret> findByRegionAndOwner(String region, String owner);
```

The issue is not Java syntax; Vault KV simply provides no indexed query over `region` and `owner`. A well-grounded design:

- **Read secrets by known ID** from Vault, e.g., `findById("payment-client-001")`. Use Vault to protect credentials, handle rotation, and enforce access control.
- **Query by business attributes** (`region`, `owner`, product state) in a metadata store suited for queries, or maintain an external index with controlled consistency.
- **Test mapping** of sensitive fields, nested values, and legacy fallbacks; **test authorization** per workload.
- **Never expose raw secrets in APIs or logs** simply because Spring Data maps entities into POJOs.

If secrets rotate concurrently, add `@Version` on KV v2 and test CAS; design retry logic around **re-reading the latest version and recomputing changes**, never retrying blindly with a stale object.

### Self-check exercises

1. With 50,000 secrets, why can't `findByIdStartsWith("it-", PageRequest.of(0, 10))` be assumed to perform like SQL `LIMIT 10`? Name at least two costs.
2. `findById("client-001")` works while `count()` returns `403`. Which route and capability will you check first?
3. The Java domain adds a `region` field while legacy secrets lack it. What tests will you write to catch compatibility issues?
4. Two workers edit the same KV v2 secret while one holds an older version. Which test proves no silent lost update occurs?
5. After `deleteById`, `findById` returns empty. Does that prove the secret payload was permanently erased? Why or why not?

**Answer hints:** (1) `LIST`/fetch overhead plus client-side sorting/paging; (2) `list` on KV v2 metadata and mount-discovery permissions; (3) legacy fixtures, null/default mapping, and raw document checks; (4) stale-write/CAS test with `@Version`; (5) no, because KV v2 distinguishes soft delete from history destruction.

## 10. Official Reference Documentation

- [Spring Vault — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html): using `@Secret` and `CrudRepository`, JSON mapping, ID query limits, paging/sorting, `@Version`, Revision Repository, and delete semantics.
- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): `VaultOperations`/`VaultTemplate` API layer for direct Vault control.
- [Spring Vault Javadoc — `@Secret`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html): keyspace and mount semantics.
- [Spring Vault Javadoc — `@EnableVaultRepositories`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html): repository scanning and Vault bean references.

**Key review takeaway:** passing tests must prove the **Spring Vault Repository + Vault KV** contract—especially object mapping and version control—and never infer SQL/JPA semantics from `CrudRepository`'s interface shape alone.
