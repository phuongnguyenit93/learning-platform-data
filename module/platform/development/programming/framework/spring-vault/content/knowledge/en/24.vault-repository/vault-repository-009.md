# Paging, Sorting, and Key-Read Cost in Vault Repository

## 1. The Problem: Repository APIs Have Page, Yet Vault Is Not a Query Database

In the **Vault Repository** chapter of the **Spring Vault** module, Java applications can use Spring Data-style repositories to save and read objects in the HashiCorp Vault KV secrets engine. Compared to calling individual endpoints with `VaultTemplate`, repositories simplify CRUD, identifier-based queries, paging, and sorting.

However, an interface exposing `findAll(Pageable)` **does not mean Vault supports server-side `OFFSET/LIMIT/ORDER BY` queries like PostgreSQL**. Vault KV is optimized for fetching secrets by path, not searching across large sets of records. With repositories, paging and sorting can trigger multiple **LIST key-name** calls and **individual secret GETs**, followed by filtering, sorting, and slicing pages inside application memory.

Example: the `orders-api` service manages several configuration secrets via `AccountSecretRepository`. Internal users want "the first page of 20 records, sorted by `priority` descending." Even though the UI only displays 20 records, the application may need to inspect other records to identify the top 20 by `priority`. When a keyspace holds thousands of secrets, turning a repository into a general search API causes unwanted load and latency.

After this lesson, you will be able to:

1. Describe Vault KV's query limits: **LIST key names**, GET individual secrets, and no general server-side search/pagination/sorting.
2. Declare repositories supporting `PagingAndSortingRepository`, `Pageable`, and `Sort` properly.
3. Distinguish filtering by `@Id` from sorting by payload fields, and estimate the resulting cost.
4. Explain why `findAll(PageRequest.of(...))` does not necessarily reduce GET calls proportionally to page size.
5. Use appropriate identifiers, keyspaces, and external indexes to shrink listing scope.
6. Configure KV v2 ACLs, workload authentication, measure request counts, and write integration tests without exposing secrets.

## 2. Storage Mechanics of Vault Repository

Vault Repository uses the **key/value secrets engine** as its storage backend. A class annotated with `@Secret` and an `@Id` field maps to a path of the form:

```text
<kv-mount>/<keyspace>/<id>
        |        |     |
       kv-lab  accounts acct-001
```

With KV v2 mount `kv-lab/` and `@Secret(value="accounts", backend="kv-lab")`, the logical path is `kv-lab/accounts/acct-001`, while the HTTP API for reading data uses `kv-lab/data/accounts/acct-001`. Spring Vault Repository detects the mount version via the library's built-in mechanism without requiring the application to embed `data/` inside `@Secret`.

Example simple aggregate for the lab:

```java
import org.springframework.data.annotation.Id;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "accounts", backend = "kv-lab")
public class AccountSecret {

    @Id
    private String id;

    private String label;
    private int priority;

    public AccountSecret() {
        // Spring Data mapping
    }

    public AccountSecret(String id, String label, int priority) {
        this.id = id;
        this.label = label;
        this.priority = priority;
    }

    public String getId() {
        return id;
    }

    public String getLabel() {
        return label;
    }

    public int getPriority() {
        return priority;
    }
}
```

In a real application, the entity might hold usernames, passwords, or API credentials. **Never log or return the entire entity over HTTP**. The `label` and `priority` fields in this example exist solely to study sorting and carry no secrets.

A repository does not provide every JPA capability out of the box: there are no JOINs, aggregations, secondary indexes, or arbitrary server-side field queries. **Vault Repository** query methods are implemented by Spring Vault on top of KV primitives plus client-side processing.

## 3. LIST in KV v2: The Primary Input for Pagination

KV v2 exposes an endpoint that lists **key names** under a directory:

```http
LIST /v1/kv-lab/metadata/accounts
X-Vault-Token: <TOKEN>
```

Illustrative response:

```json
{
  "data": {
    "keys": [
      "acct-001",
      "acct-002",
      "acct-003",
      "archive/"
    ]
  }
}
```

Key points to remember:

- LIST returns **key names**, not full payloads such as `label`, `priority`, or passwords.
- On KV v2, LIST permission lives on the **`metadata/`** path, whereas data GET permission lives on **`data/`**.
- LIST operates at the **directory path** level and can return subdirectory names ending in `/`.
- Vault does not **filter returned key names per-key by ACL** during LIST. Never encode sensitive data (emails, ID numbers, tokens, tenant secrets, etc.) inside key names.
- There is no general SQL-style `page`, `size`, `sort` pagination/sorting API on the KV v2 LIST endpoint.

Consequently, when a repository queries `N` keys in a keyspace, the application may first have to process their list of names. If sorting by an attribute **not present in the key name**, it must read candidate entries to inspect that field's value.

### 3.1. Relationship between LIST and secret reads

```mermaid
sequenceDiagram
    participant App as Repository caller
    participant Repo as Spring Vault Repository
    participant KV as Vault KV v2
    App->>Repo: findAll(PageRequest.of(0, 20, Sort.by("priority")))
    Repo->>KV: LIST metadata/accounts
    KV-->>Repo: Set of key names in accounts
    Note over Repo,KV: Cannot sort by priority from key names alone
    loop Keys requiring evaluation
        Repo->>KV: GET data/accounts/{id}
        KV-->>Repo: Payload containing priority
    end
    Repo->>Repo: Filter/sort/slice page elements
    Repo-->>App: Page<AccountSecret>
```

This is a conceptual model. **Actual GET counts depend on the query, sort order, repository implementation, and library version**; do not treat the diagram as a guarantee of always issuing exactly `N` or exactly `pageSize` GETs. What is certain is that Vault cannot sort by `priority` from a LIST response containing only key names.

## 4. Declaring a Repository Supporting Paging and Sorting

Spring Vault integrates Spring Data repositories. In Spring Data 3.x/4.x, `PagingAndSortingRepository` is a **separate repository fragment** and no longer extends `CrudRepository` automatically. If you need both CRUD and pagination, declare both interfaces explicitly:

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface AccountSecretRepository
        extends CrudRepository<AccountSecret, String>,
                PagingAndSortingRepository<AccountSecret, String> {

    // Query based on Id accepting pagination parameter.
    List<AccountSecret> findByIdStartsWith(
            String prefix, Pageable pageable);

    // Sort by payload field priority.
    List<AccountSecret> findTop5ByIdStartsWithOrderByPriorityDesc(
            String prefix);
}
```

Repository scan configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(
        basePackageClasses = AccountSecretRepository.class)
public class VaultRepositoryConfiguration {
    // VaultTemplate, VaultEndpoint, SessionManager, TLS, and auth
    // are already configured per the application's Spring Vault setup.
}
```

You need `spring-vault-core` and Spring Data Commons/KeyValue with **compatible versions**. Secret paths are determined by `@Secret` and `@Id`. Workloads authenticate via AppRole, Kubernetes Auth, or cert auth; the token issued to the repository must have matching ACLs on the mount and keyspace.

A service calling the repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class AccountSecretSearch {

    private final AccountSecretRepository repository;

    public AccountSecretSearch(AccountSecretRepository repository) {
        this.repository = repository;
    }

    public Page<AccountSecret> firstPageById() {
        return repository.findAll(
                PageRequest.of(0, 20, Sort.by("id").ascending()));
    }

    public Page<AccountSecret> firstPageByPriority() {
        return repository.findAll(
                PageRequest.of(0, 20, Sort.by("priority").descending()));
    }
}
```

**Page indexes start at 0**. `PageRequest.of(0, 20, ...)` requests the first page with `size=20`, not "start at key 1 in Vault" via a server-side parameter. When returning results over HTTP, map them to safe DTOs stripped of secret fields.

## 5. Filtering by `@Id` vs. Sorting by Other Fields Has Different Costs

Spring Vault supports **query derivation** only for predicates applied to `@Id`. Examples:

- `findByIdStartsWith("acct-")`: filters ID names by prefix.
- `findByIdBetween("acct-100", "acct-200")`: filters IDs within a lexicographical range.
- `findByIdIn(ids)`: filters against a predefined set of IDs.
- `findByIdRegex(pattern)`: filters IDs against a regular expression.

These predicates apply to **IDs**, not to querying Vault for secrets whose payload satisfies `priority > 5`. For example, `findByPriorityGreaterThan(5)` is **not a supported derived query in Vault Repository** simply because the class has a `priority` field.

Conversely, **sorting can specify fields other than ID**, such as `Sort.by("priority")` or `OrderByPriorityDesc`. In that case, however, the repository must obtain `priority` values from secret payloads to compare candidates, risking many GET requests.

| Request | Filtered/Sorted On | What Must Be Considered |
|---|---|---|
| `findById("acct-001")` | One known ID | Direct retrieval; avoids scanning keyspace |
| `findByIdStartsWith("acct-")` | ID string | Needs key list of the context; filtered client-side |
| `findAll(PageRequest.of(0,20, Sort.by("id")))` | ID | Requires listing IDs; data read optimization depends on implementation |
| `findAll(PageRequest.of(0,20, Sort.by("priority")))` | Payload field | May have to read many candidates before sorting |
| `findTop5ByIdStartsWithOrderByPriorityDesc("acct-")` | ID filter + payload sort | "Top 5" **does not guarantee only 5 GETs** |
| `findAll(Sort.by("label"))` | Payload sort across whole keyspace | Likely reads many secrets; unsuitable for large keyspaces |

**Pagination does not mean Vault only reads 20/`pageSize` keys**. If you sort by a secret field, the application cannot know which items rank highest without inspecting the data to compare them.

### 5.1. Avoid misinterpreting query method names

In an RDBMS, `WHERE priority >= 5 ORDER BY priority DESC LIMIT 5` is typically pushed down to the database, especially with an index. Vault KV **has no such query planner or index**. When using Spring Data Vault Repository, method names resemble Spring Data JPA, yet execution semantics remain bound by KV capabilities: predicates apply to IDs, while sorting and paging occur largely inside the repository layer.

## 6. Key-Read Cost: An Estimation Model

Let:

- `N`: number of keys in the keyspace that LIST may return.
- `M`: number of candidates remaining after applying the ID predicate.
- `P`: requested page size.
- `L`: actual number of LIST requests.
- `R`: actual number of secret data GET requests.
- `t_list`, `t_get`: typical latencies of LIST and GET.

An intuitive model:

```text
Request cost ≈ L + R
Data cost    ≈ list of N key names + combined payload of R secrets

If GETs run sequentially:
  approximate latency ≈ L * t_list + R * t_get + Java-side processing

If concurrent:
  wall-clock latency differs, yet R requests still consume Vault load.
```

This is an **estimation model**, not an implementation-binding formula. Other factors include TLS, authentication/token renewal, Vault storage latency, retries, and JSON conversion time.

Purely hypothetical illustration:

| Read Operation | `N` | `P` | Illustrative `R` | Meaning |
|---|---:|---:|---:|---|
| `findById("acct-001")` | No full list needed | 1 | 1 | Reads exact key |
| Page 1 by ID | 2,000 | 20 | Can be close to page size, depending on implementation | LIST still scans wide keyspace |
| Page 1 by `priority` | 2,000 | 20 | Up to all candidates needing comparison | Payload sorting adds GETs |
| `findAll(Sort.by("label"))` | 2,000 | Unbounded | Potentially around 2,000 | Avoid loading every secret just for a UI |

If each GET averages 15 ms and 2,000 GETs run sequentially, the GETs alone take **30 seconds**. That calculation is illustrative, **not a Vault benchmark**. Always measure actual request counts, latency, concurrency, and throughput on your target deployment.

### 6.1. Page, Slice, and counting

`Page<T>` typically carries total element counts to render page numbers; computing totals in KV may require scanning/listing context IDs. `Slice<T>` conceptually only checks whether a next page exists, though you must never assume returning `Slice` or `List` automatically lets Vault **skip LIST or GET calls**. Execution optimization depends on the repository implementation and exact query.

## 7. Design Techniques to Reduce Cost

### 7.1. Use direct lookup when the ID is known

When the business flow already knows the key, prefer:

```java
repository.findById("acct-001");
```

This avoids picking keys out of a large set. When accessing secrets by workload identifier, a KV store fits direct lookups far better than scanning every account.

### 7.2. Design narrow, purposeful keyspaces

Instead of dumping tens of thousands of keys into `accounts/`, partition by domain, environment, or owner:

```text
kv-lab/
  accounts/
    orders/
      acct-001
      acct-002
    reporting/
      acct-101
      acct-102
    billing/
      acct-201
```

When using `@Secret`/repositories, pick keyspaces aligned with data context, and if deep hierarchies are needed, verify how paths map in your Spring Vault version. **Simply adding a prefix to IDs while still LISTing one giant keyspace may not reduce key names returned**, because Vault lists by folder path rather than evaluating server-side `startswith` filters.

### 7.3. Separate search indexes from Vault

If the application must search thousands of records by `priority`, `createdAt`, or multiple attributes:

1. Store **non-sensitive lookup metadata** (ID, group, status, rank) in a suitable database/index.
2. Use server-side indexes to filter, sort, and paginate IDs.
3. Read secrets from Vault only for **the IDs authorized for display or use**.
4. Ensure Vault ACLs still enforce real access boundaries; an index never grants secret-reading privileges.

Example:

```text
Client -> Search API -> Database index
                      -> 20 IDs for the page
                      -> Vault GET 20 keys by ID and ACL
                      -> Safe DTO
```

Plan synchronization when keys are deleted, rotated, or moved across namespaces; the index must never hold copies of passwords, tokens, or private keys. For views showing only metadata, you may **skip fetching secret payloads** during list rendering altogether.

### 7.4. Bound API inputs and never assume caching is free

- Set a `maxPageSize`, e.g., 20–50 aligned with your request budget, limiting call counts and concurrency.
- Validate `page >= 0`, `size > 0`, and restrict sorting to an allowlist of approved fields.
- Never let clients pass arbitrary `Sort` parameters that trigger scanning and reading all secrets by an unindexed field.
- Cache metadata/IDs when appropriate, yet **never cache full secrets indiscriminately**. Any cache requires TTLs, access control, and invalidation when secrets change or are revoked.

## 8. ACLs and Security When LIST + GET Are Needed

Policy to read a single key:

```hcl
path "kv-lab/data/accounts/acct-001" {
  capabilities = ["read"]
}
```

This policy is **insufficient** for queries that enumerate keys under `accounts/`. On **KV v2**, you need LIST permission on the metadata folder and read permission scoped to the actual data paths:

```hcl
# Use only if the workload is permitted to list keys under accounts.
path "kv-lab/metadata/accounts" {
  capabilities = ["list"]
}

# Grant read only to the authorized business scope.
path "kv-lab/data/accounts/*" {
  capabilities = ["read"]
}
```

This policy is **illustrative for an isolated environment**; in production, narrow the keyspace and identity tightly. Never add wildcards just to "get paging working" if a workload only needs one secret by ID.

Spring Vault Repository detects mounts via `sys/internal/ui/mounts/...`; ensure this lookup path works under your Vault config and active policy, or the repository may fail before reading data. When traversing subfolders, evaluate LIST permissions on child folders too.

**Vault warning:** LIST does not filter returned key names based on per-key policies. A token allowed to READ only certain keys while permitted to LIST a folder can still see the names of other keys. Therefore, avoid putting emails, ID numbers, financial details, or secrets in **key names**, and split folders along authorization boundaries.

### 8.1. Avoid leaking secrets in paged responses

`Page<AccountSecret>` holds entities read from Vault. If the real entity includes `password` or `apiKey`, returning `Page` straight from a REST controller risks leaking sensitive data. Expose only approved fields:

```java
public record AccountSummary(String id, String label) {}

public Page<AccountSummary> summaries(int page, int size) {
    int safeSize = Math.min(Math.max(size, 1), 20);
    return repository.findAll(
            PageRequest.of(page, safeSize, Sort.by("id")))
            .map(item -> new AccountSummary(
                    item.getId(), item.getLabel()));
}
```

This snippet illustrates transformation; **`Page.map(...)` does not reduce Vault requests already made**, since the repository has already executed the query by then. Move access checks and metadata listing **ahead** of secret GETs if you genuinely need to save I/O.

## 9. Hands-On with KV v2 in Dev/Test Vault

The commands below are strictly for an **isolated test Vault**. Enable the mount only if it does not exist, and never alter or delete production data.

```bash
# Once in a test environment without kv-lab yet.
vault secrets enable -path=kv-lab -version=2 kv

# Two dummy records. In production, avoid passing real secrets via shell args.
vault kv put -mount=kv-lab accounts/acct-001 \
  label="Test account A" priority=3

vault kv put -mount=kv-lab accounts/acct-002 \
  label="Test account B" priority=8

# LIST key names, not payloads.
vault kv list -mount=kv-lab accounts/

# GET individual payloads when needed.
vault kv get -mount=kv-lab accounts/acct-001
```

These `vault kv put` commands let you observe KV list/read independently of repository mapping; for full repository testing, you can **seed fixtures with `repository.save(...)`** managed by Spring Data Converter to guarantee the expected storage format.

If a Spring Vault Repository role seeds fixtures from code, the lab token needs `create`/`update` on `kv-lab/data/accounts/*`. In **read-only** production runtimes, omit those write permissions. Tests should include fixture cleanup matching KV v2 semantics: deleting the latest version is usually a soft delete; avoid indiscriminate `destroy`.

### 9.1. Observing request paths

In the test environment, measure:

- **LIST request count** to `kv-lab/metadata/accounts`.
- **GET request count** to `kv-lab/data/accounts/*`.
- Per-API response times and total duration of the repository call.
- Key count in the keyspace, `page`/`size`, and sort field (excluding secrets).
- Rates of 403/404 errors, timeouts, 5xx responses, token renewals, and retried requests.

Never log `X-Vault-Token`, raw `VaultResponse` objects, passwords/API keys, or repository entity payloads. Vault audit logs and HTTP client metrics must follow security policies; keep sensitive or high-cardinality identifiers out of metric labels.

## 10. Testing Actual Cost Instead of Guessing from Method Names

A functional test can verify ID-ordered pagination:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@SpringBootTest
class VaultRepositoryPagingIT {

    @Autowired
    AccountSecretRepository repository;

    @Test
    void readsFirstPageInDeterministicIdOrder() {
        // Fixtures created separately via repository.save(...)
        // in test Vault, including at least acct-001 and acct-002.
        Page<AccountSecret> page = repository.findAll(
                PageRequest.of(0, 2, Sort.by("id").ascending()));

        List<String> ids = page.getContent().stream()
                .map(AccountSecret::getId)
                .toList();

        assertEquals(2, ids.size());
        assertTrue(ids.contains("acct-001"));
        assertTrue(ids.contains("acct-002"));
    }
}
```

The test must run against an **isolated test keyspace** with no records from other workers. `@SpringBootTest` requires a context configured with `VaultTemplate`, auth, TLS, repositories, and matching KV v2 policies. This test verifies data correctness; **it does not prove low cost**.

To evaluate performance, build reproducible scenarios (e.g., 50, 500, then 2,000 dummy keys) and measure LIST/GET counts and latency across access patterns:

| Test | Query | What to Observe |
|---|---|---|
| T1 | `findById("acct-001")` | Direct GET without scanning the whole keyspace |
| T2 | `findAll(PageRequest.of(0, 20, Sort.by("id")))` | ID listing and actual GET count |
| T3 | `findAll(PageRequest.of(0, 20, Sort.by("priority")))` | Payload sort cost compared to ID sort |
| T4 | `findTop5ByIdStartsWithOrderByPriorityDesc("acct-")` | Whether `Top5` actually reduces GETs |
| T5 | `page=0` vs. `page=50` | Impact of large offsets |
| T6 | Adding/removing keys between two page requests | Stability of paged results |
| T7 | Token with GET only, no metadata LIST | Repository query fails properly per ACL |
| T8 | LIST allowed, READ on some IDs returns 403 | Never silently return a partial "successful" result |
| T9 | Vault timeout/5xx or expired token | Bounded retries; avoid LIST + GET storms |
| T10 | Logging/Actuator/controller | Never expose sensitive key names or secret payloads |

Use Vault audit/metrics and HTTP client instrumentation in the test environment, or a protected request-counting test proxy; **never rely solely on `Page.getSize()`** to assume only `pageSize` secrets were read.

## 11. Sort Order and Cross-Page Stability

### 11.1. Vault's natural order is not a paging contract

Vault LIST returns key names, yet applications must not assume its natural order is stable or suitable for paging. Spring Vault Repository applies client-side sorting/paging logic to reduce reliance on Vault's return order.

When sorting by a field with **duplicate values** like `priority`, add a unique tie-breaker such as ID for deterministic ordering when supported by your repository version and sort syntax:

```java
Sort order = Sort.by(
        Sort.Order.desc("priority"),
        Sort.Order.asc("id"));
```

Even with deterministic ordering, **offset paging is not a snapshot transaction**. If keys are added, deleted, or change `priority` between requests, items can shift across pages and UIs can show duplicates or gaps. For large, frequently changing stores, use an index supporting explicit cursors/snapshots or design direct ID lookups.

### 11.2. Do not confuse entity paging with revision paging

KV v2 stores **multiple versions of one key**. Spring Vault also supports `RevisionRepository` to fetch version history for **a single entity**. Paging `findRevisions(id, Pageable)` iterates revisions of **one ID**, distinct from `findAll(Pageable)` paging across **multiple entities/keys**. Both still require proper permissions and read budgets; never treat revision history as an index for searching entities by payload.

## 12. When to Use Vault Repository vs. When Not To?

| Need | Practical Decision |
|---|---|
| A handful of configs/credentials with stable IDs | Either Vault Repository or `VaultTemplate` works well |
| CRUD on KV objects needing convenient Java mapping | Vault Repository is a helpful abstraction |
| Search, multi-field payload filters, sorting by date/priority across thousands of keys | Use a database/search index for metadata; keep secrets in Vault |
| Only listing key names | Consider `VaultTemplate.list(...)` with LIST ACL instead of reading every secret |
| Public API returning `Page<Credentials>` | Unsafe when entities hold secrets; return controlled DTOs/metadata only |
| High-throughput WebFlux | Repository/VaultTemplate are synchronous APIs; avoid calling directly on event loops |
| Multiple tenants with distinct access rights | Separate keyspaces/namespaces, ACLs, and indexes per tenant; never rely solely on client-side ID filtering |

**Rule of thumb:** when the main goal is **fetching a specific secret given a known key**, Vault KV fits well. When the main goal is **querying many records with flexible filtering, sorting, and pagination**, let a query-oriented datastore handle indexing and keep Vault as the authorized source of secrets.

## 13. Self-Check Questions

**Question 1.** Why does `findAll(PageRequest.of(0, 20, Sort.by("priority")))` not guarantee only 20 GETs to Vault?

**Answer:** `priority` lives inside secret payloads, while LIST returns only key names. To find the top 20 items by priority, the repository may have to read many candidates before sorting.

**Question 2.** On KV v2, which ACL is needed for `LIST accounts/` and which for `GET acct-001`?

**Answer:** LIST uses `kv-lab/metadata/accounts` with capability `list`, while data GET uses `kv-lab/data/accounts/acct-001` with capability `read`.

**Question 3.** Can you write `findByPriorityGreaterThan(5)` and expect Vault to query server-side?

**Answer:** No. Spring Vault Repository query derivation supports predicates only on the ID field; Vault KV has no query engine for `priority`.

**Question 4.** In Spring Data 3.x, does `PagingAndSortingRepository` automatically extend `CrudRepository`?

**Answer:** No. If you need both CRUD and paging/sorting, declare both interfaces or the appropriate repository fragments for your Spring Data version.

**Question 5.** Can an ID-sorted page shift items if a new key is inserted between two page requests?

**Answer:** Yes. Deterministic sorting is not a transactional snapshot; offset paging is still affected by data changes between queries.

## 14. References

- [Spring Vault – Vault Repositories: Queries, Sorting and Paging](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
- [Spring Vault – @Secret annotation](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html)
- [Spring Data Commons – PagingAndSortingRepository](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/PagingAndSortingRepository.html)
- [HashiCorp Vault – KV v2 API: List secrets](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault – ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)

**Key takeaway:** Spring Vault Repository supports `Pageable` and `Sort` at the Spring Data layer, yet Vault KV provides only **LIST key names and path-based READs**. ID filtering, sorting, and paging can trigger multiple requests; in particular, sorting by payload fields may require reading many secrets just to return one small page. Measure LIST/GET counts, narrow keyspaces, prefer direct lookups by ID, and use an external index for large-scale queries.
