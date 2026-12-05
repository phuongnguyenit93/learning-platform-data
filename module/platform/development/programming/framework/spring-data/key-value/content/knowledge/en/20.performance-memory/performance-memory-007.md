# Designing Secondary Indexes When Adapters Have Heavy Query Demand

When data is small, scanning all entities in a keyspace can be fast enough. As record counts grow, querying by email, status, or tenant can become a bottleneck. A secondary index maps property values to entity IDs to reduce how many records must be read.

In Spring Data KeyValue, `@Id` identifies the primary key within a keyspace. Other properties do not automatically become indexed just because a repository defines a `findByEmail` method. With the Map adapter, property queries generally need to iterate over values unless a dedicated index exists. `KeyValueAdapter` also does not provide a uniform secondary index model across all backends.

## 1. Primary Key and Secondary Index

A `Customer` entity can be mapped to the `customers` keyspace. The primary key is the ID; a secondary index maps another property to one or more IDs.

```text
Primary store:
customers
  cus-001 -> Customer(...)
  cus-002 -> Customer(...)

Secondary index:
email:
  an@example.com   -> cus-001
  binh@example.com -> cus-002

status:
  ACTIVE -> {cus-001}
  PENDING -> {cus-002}
```

The primary store holds full entities. The secondary index holds minimal information to locate candidate IDs. After obtaining the IDs, the query component reads entities from the primary store and re-verifies the conditions.

Do not confuse a secondary index with a keyspace. A keyspace groups entities logically; an ID identifies a record; a secondary index provides an additional lookup path by property.

## 2. Identifying Workload Before Creating Indexes

Do not create an index for every property. Every index consumes memory and increases write work. Before designing indexes, gather access patterns:

- Which properties are used frequently in filter predicates?
- Do queries need equality, range, prefix, or multi-condition matching?
- How many entities does a single value typically match?
- What is the read-to-write ratio?
- Does data frequently change indexed properties?
- Do queries require sorting or pagination?
- Is there a uniqueness requirement on the property?
- Is data partitioned by tenant?

An index is usually worth considering when property queries run frequently, the keyspace is large, scanning incurs significant latency/CPU, and index maintenance costs are lower than read savings.

| Query | Frequency | Matching Records | Design Direction |
|---|---:|---:|---|
| Find Customer by ID | Very high | 1 | Use primary key |
| Find by unique email | High | 1 | Unique index |
| Find by status | High | Many | Non-unique index |
| Find by age range | Medium | Many | Range index |
| Find by tenant and status | High | Partial | Composite index |
| Find by arbitrary name, rarely used | Low | Unknown | Scanning may suffice |

Selectivity matters. A status index with only two values (`ACTIVE` and `INACTIVE`) may return most of the dataset; it can still be useful when combined with tenant or another selective filter.

## 3. Types of Secondary Indexes

### 3.1. Equality Index

An equality index supports exact-match predicates such as `email = value` or `status = value`.

For non-unique properties, the structure is typically:

```text
Map<NormalizedValue, Set<EntityId>>
```

One value can map to multiple IDs. Lookups fetch the corresponding ID set and then read entities from the primary store.

### 3.2. Unique Index

A unique index maps one value to a single ID:

```text
Map<NormalizedEmail, EntityId>
```

For example, emails must be unique within a tenant. When adding a new entity, claiming the value must be atomic. If you merely check whether the value already exists before writing, two concurrent requests can both pass the check.

A unique index must define its uniqueness scope: system-wide, per tenant, or per keyspace. That scope must be reflected in the index key.

### 3.3. Range Index

A range index supports greater-than, less-than, or time-interval conditions:

- `age >= 18`
- `createdAt` from date A to date B
- `score` within an interval

Ordered structures such as `TreeMap` or `NavigableMap` can support retrieving a value range. Complexity is typically around O(log n + k) for locating the range and iterating over `k` results, depending on the structure and how duplicate values are handled.

A hash map preserves no ordering, so it cannot efficiently satisfy range queries on its own.

### 3.4. Composite Index

A composite index combines multiple properties, such as `tenantId` and `status`:

```text
(tenant-01, ACTIVE)  -> {cus-001, cus-008}
(tenant-01, PENDING) -> {cus-004}
(tenant-02, ACTIVE)  -> {cus-021, cus-022}
```

A composite index is helpful when queries frequently use the same group of conditions. With a tuple-keyed hash map, queries generally need values for the entire tuple. If prefix or range queries on the leading component are needed, choose an ordered structure and design an appropriate comparator.

Do not create every permutation of properties. Each additional index increases write cost, memory usage, and synchronization complexity.

## 4. Choosing Data Structures for Indexes

| Structure | Suitable Queries | Characteristics |
|---|---|---|
| `HashMap<K, ID>` | Equality, unique values | Average O(1) lookup, unordered |
| `HashMap<K, Set<ID>>` | Equality, duplicate values | One value maps to multiple entities |
| `TreeMap` / `NavigableMap` | Range and ordering | Maintains order, typically O(log n) for updates/lookups |
| Composite key map | Multi-condition equality | Exact tuple lookup |
| Inverted index | Tokens, tags, or keywords | One token maps to a set of IDs |
| Backend native index | Queries supported by the database | Backend manages indexes and query plans |

For multi-valued indexes, do not use `Map<String, String>` if a value can belong to multiple entities. Use a set of IDs or an equivalent structure.

## 5. Normalizing Values Before Indexing

Values used for indexing must be normalized identically on both writes and queries. For email, for example, you can trim whitespace and convert to lowercase:

```java
import java.util.Locale;

public final class IndexKeys {

    private IndexKeys() {
    }

    public static String normalizeEmail(String email) {
        if (email == null) {
            throw new IllegalArgumentException("email must not be null");
        }

        return email.trim().toLowerCase(Locale.ROOT);
    }
}
```

Normalization must reflect business semantics. Not all strings can be lowercased safely; for proper names or linguistic data, comparison rules may depend on locale and collation. Do not normalize data in a way that collapses two distinct business values into one.

When indexing by dates or numbers, preserve ordered types rather than converting arbitrarily to strings. When indexing by tenant, include the tenant in the index key to avoid mixing data across scopes.

## 6. Non-Unique Index Example Using ConcurrentHashMap

The example below illustrates a `status` index mapping to multiple `Customer` IDs. This is an application-managed index structure, not a feature automatically enabled in `MapKeyValueAdapter`.

```java
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class CustomerStatusIndex {

    private final ConcurrentMap<String, Set<String>> idsByStatus =
            new ConcurrentHashMap<>();

    public void add(String status, String customerId) {
        idsByStatus.compute(status, (key, current) -> {
            Set<String> updated =
                    current == null ? new HashSet<>() : new HashSet<>(current);

            updated.add(customerId);
            return Set.copyOf(updated);
        });
    }

    public void remove(String status, String customerId) {
        idsByStatus.computeIfPresent(status, (key, current) -> {
            Set<String> updated = new HashSet<>(current);
            updated.remove(customerId);

            return updated.isEmpty() ? null : Set.copyOf(updated);
        });
    }

    public Set<String> findIds(String status) {
        return idsByStatus.getOrDefault(status, Set.of());
    }
}
```

Update operations use `compute` to replace the snapshot of the ID set per status. Stored sets are immutable snapshots, so callers cannot mutate the index directly through returned result sets.

This is a simple example for an index within a single JVM. It does not solve atomicity between the index and primary store, failure recovery, or sharing the index across multiple instances. Those concerns must be addressed at the storage layer and in the update workflow.

If `status` can be null, define a dedicated bucket or skip indexing null values. `ConcurrentHashMap` does not accept null keys.

## 7. Unique Indexes and Key Claiming

A unique index for emails can be represented with `ConcurrentMap<String, String>`:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class CustomerEmailUniqueIndex {

    private final ConcurrentMap<String, String> customerIdByEmail =
            new ConcurrentHashMap<>();

    public boolean claim(String normalizedEmail, String customerId) {
        String existing =
                customerIdByEmail.putIfAbsent(normalizedEmail, customerId);

        return existing == null || existing.equals(customerId);
    }

    public void release(String normalizedEmail, String customerId) {
        customerIdByEmail.remove(normalizedEmail, customerId);
    }

    public String findCustomerId(String normalizedEmail) {
        return customerIdByEmail.get(normalizedEmail);
    }
}
```

`putIfAbsent` is an atomic operation on a single key in `ConcurrentMap`. It prevents two threads in the same JVM from claiming the same email for two different IDs through the same index instance.

However, this does not create a durable unique constraint across multiple instances. Each instance would have its own map. If the backend supports unique constraints or conditional writes, prefer the backend's primitives and let the backend act as the final source of truth.

When changing an email, claim the new email before releasing the old email, then coordinate with updating the primary record. If writing the entity fails, release the new reservation. This remains a multi-step sequence; stronger guarantees require transactions or suitable atomic primitives.

## 8. Integrating the Index into a Repository Fragment

An index only helps if the query path actually uses it. You can create a repository fragment for status queries:

```java
import java.util.List;

public interface CustomerIndexedSearch {
    List<Customer> findByStatusUsingIndex(String status);
}
```

The concrete repository combines the fragment:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String>,
                CustomerIndexedSearch {
}
```

The fragment implementation fetches candidate IDs from the index and then reads entities by ID:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerIndexedSearchImpl
        implements CustomerIndexedSearch {

    private final KeyValueOperations operations;
    private final CustomerStatusIndex statusIndex;

    public CustomerIndexedSearchImpl(
            KeyValueOperations operations,
            CustomerStatusIndex statusIndex) {
        this.operations = operations;
        this.statusIndex = statusIndex;
    }

    @Override
    public List<Customer> findByStatusUsingIndex(String status) {
        return statusIndex.findIds(status).stream()
                .map(id -> operations.findById(id, Customer.class))
                .filter(Objects::nonNull)
                .filter(customer -> Objects.equals(status, customer.getStatus()))
                .collect(Collectors.toList());
    }
}
```

Re-checking `status` after hydration avoids returning entities that no longer match if the index became stale during an update. Depending on requirements, you can remove nonexistent IDs from the index as a self-healing step.

The fragment implementation name must follow Spring Data's discovery rules and configured postfix in the project. The example uses the common `Impl` suffix. Verify that the repository infrastructure actually composes this fragment into the proxy.

## 9. Updating the Index on Entity Creation, Modification, and Deletion

The index must be maintained across the entire entity lifecycle. For the status index, the rules are:

- Create: add the ID to the new status bucket.
- Update status: remove the ID from the old bucket, add it to the new bucket.
- Delete: remove the ID from the corresponding bucket.
- Rebuild: scan the primary store and reconstruct the index when needed.

Example update logic:

```java
public Customer updateStatus(Customer oldCustomer, Customer updatedCustomer) {

    Customer saved = customerRepository.save(updatedCustomer);

    if (!Objects.equals(oldCustomer.getStatus(), saved.getStatus())) {
        statusIndex.remove(oldCustomer.getStatus(), saved.getId());
        statusIndex.add(saved.getStatus(), saved.getId());
    }

    return saved;
}
```

This snippet shows the order of operations, but does not provide atomicity. If `save` succeeds and the index update fails, the index can miss the ID. If the index updates first and `save` fails, the index can hold entries for data that does not exist. Choose an appropriate consistency strategy instead of treating this snippet as a transaction.

If an update modifies multiple indexed properties, update all affected indexes. Centralize this logic in a single write service or component so other write paths do not forget to maintain indexes.

## 10. Keeping the Primary Store and Indexes Consistent

There are three common strategies:

### Synchronous Within the Same Transaction

If the backend supports transactions spanning both the primary record and indexes, write both inside the same transaction. When one part fails, the transaction rolls back completely.

Not every `KeyValueAdapter` supports transactions. The Map adapter does not automatically provide durable transactions just because multiple Maps exist in the same JVM.

### Write Primary Store Then Emit a Change Event

You can write the entity first, then publish an event for a worker to update the index. This introduces eventual consistency lag. During that window, index queries may miss candidates or include stale ones.

If events cannot be lost, you need a durable mechanism such as a transactional outbox or change log. In-memory `ApplicationEvent` instances do not guarantee events survive process termination.

### Periodic Rebuild or Reconciliation

If the index can be reconstructed from the primary store, run a task to check and repair discrepancies. This is useful for recoverable secondary indexes, though it does not replace transactions when immediate consistency is required.

| Strategy | Consistency | Complexity | Best Suited For |
|---|---|---|---|
| Shared transaction | Strong if backend supports it | Depends on transaction manager/store | Data requiring synchronous updates |
| Event/outbox | Usually eventual consistency | Requires consumer, retries, deduplication | Write-heavy workloads tolerant of lag |
| Rebuild/reconcile | Window of drift exists | Requires jobs and recovery procedures | Rebuildable indexes |

## 11. Rebuilding Indexes and Handling Existing Data

When an application adds a new index or changes key normalization rules, existing indexes may be incomplete or incorrect. A rebuild procedure is needed:

1. Select a new schema/index version.
2. Create the new index structure in a separate space.
3. Scan the primary store in batches if the API supports it.
4. Recompute index keys from current entities.
5. Write candidate IDs into the new index.
6. Verify counts and sample data.
7. Switch the query path to the new index.
8. Monitor errors and keep the ability to roll back to the old index during transition.

If writes continue during the rebuild, ensure new changes are not missed. Use a change log/watermark, pause writes briefly, or perform controlled dual-writes and reconcile before switching.

Do not delete the old index immediately upon finishing the new build without verifying completeness and consistency.

## 12. Choosing Indexes for Multiple Conditions

Suppose a query needs to find `Customer` by `tenantId` and `status`. There are two options:

- Use two separate indexes, retrieve both ID sets, and intersect them.
- Use a composite index mapping the `(tenantId, status)` tuple to an ID set.

With two separate indexes:

```text
tenantIndex[tenant-01] = {cus-001, cus-002, cus-004}
statusIndex[ACTIVE]   = {cus-001, cus-003, cus-004}

intersection = {cus-001, cus-004}
```

When intersecting multiple sets, starting with the smallest set usually minimizes checks. Once candidate IDs are obtained, read the entities and verify the full predicate.

A composite index avoids the intersection step when queries frequently use that exact combination of properties. However, it consumes extra memory and does not necessarily support queries filtering on only one component. Choose based on actual access patterns.

## 13. Indexes for Ranges and Sorting

If queries frequently filter by date ranges or scores, an ordered structure can fit:

```java
import java.time.Instant;
import java.util.NavigableMap;
import java.util.Set;
import java.util.concurrent.ConcurrentSkipListMap;

public final class CustomerCreatedAtIndex {

    private final NavigableMap<Instant, Set<String>> idsByCreatedAt =
            new ConcurrentSkipListMap<>();

    // Pseudocode: bucket updates must use proper synchronization
    // to avoid overwriting the ID set when multiple threads modify the same timestamp.
}
```

The snippet above only illustrates an ordered structure. For duplicate timestamps, each timestamp needs a set of IDs. Bucket updates must be synchronized properly; do not use a shared mutable `HashSet` without locking.

Range queries can retrieve `subMap`, `headMap`, or `tailMap` slices for the interval. However, sorting across multiple properties, null ordering, and tie-breakers must be explicitly defined. For stable pagination, include a secondary order by ID so two entities with identical timestamps do not swap positions unpredictably across pages.

## 14. Candidate Selection and Data Re-Verification

An indexed query path typically follows:

1. Select the index matching the predicate.
2. Retrieve the candidate ID set.
3. Combine ID sets if multiple conditions exist.
4. Read entities by ID from the primary store.
5. Ignore stale IDs or deleted entities.
6. Re-verify the predicate on the current entity.
7. Sort, paginate, and return results.

Re-verifying the predicate acts as a safeguard against stale indexes or mismatched normalization rules. It also lets the query component preserve exact semantics when the index only narrows candidates.

If an index returns a candidate set nearly as large as the entire keyspace, hydration and re-verification costs may be no better than scanning. Measure selectivity and total cost, not just index lookup time.

## 15. Memory and Write Costs

Each index stores extra keys and references to IDs. With multi-valued indexes, the same entity can appear in multiple buckets. Composite indexes can duplicate or multiply identifier storage.

A conceptual model:

```text
M_total =
    M_primary_entities
  + M_index_keys
  + M_index_buckets
  + M_id_references
  + M_query_candidates
```

Write costs also rise. A single `Customer` update may have to:

- Write the primary entity.
- Remove the ID from the old index.
- Add the ID to the new index.
- Update the unique index.
- Update the composite index.
- Emit a change event or write to an outbox.

If `q` indexes are affected, a single write may have to update O(q) structures in addition to the primary store. Indexes are not free; they shift part of the cost from reads to writes and memory.

## 16. When Is an Index Not Worth It?

Do not add an index if:

- The keyspace is small and scanning is already fast enough.
- The query runs rarely.
- The property changes continuously.
- The index has low cardinality and fails to shrink candidates meaningfully.
- Memory is a constrained resource.
- The backend already maintains suitable indexes.
- Consistency and rebuild costs exceed read benefits.

For write-heavy, read-light workloads, scanning can be simpler. For read-heavy workloads with selective filters, indexes can deliver clear gains. Benchmark on representative data to find the break-even point.

## 17. Integration Limits with Spring Data KeyValue

Spring Data KeyValue provides repositories, `KeyValueTemplate`, mapping metadata, a query engine, and `KeyValueAdapter`. However, an application-created Map structure is not automatically used by the query engine.

There are three common integration approaches:

1. **Repository fragment:** implement custom query methods that consult the index for candidate IDs and hydrate entities.
2. **Custom query component/query engine:** integrate the index into query planning and execution if supported by the version's extension points.
3. **Adapter/backend with native indexes:** leverage the backend's native indexing capabilities through the corresponding module or adapter.

`KeyValueAdapter` is a storage SPI; do not assume it offers a generic API to declare indexes for arbitrary properties. When implementing a custom adapter, clearly define how the adapter maintains indexes, handles atomic updates, executes range queries, and recovers data.

With `MapKeyValueAdapter`, secondary indexes are typically managed by the application or a custom adapter. Do not build a separate index Map while continuing to invoke the default query path where nothing reads that Map.

## 18. Testing Indexes

Indexes need correctness and consistency tests, not just fast-lookup tests.

Core cases:

| Case | Result to Verify |
|---|---|
| Create entity | ID appears in the right bucket |
| Two entities with same status | Both IDs are found |
| Change status | ID leaves the old bucket and enters the new bucket |
| Delete entity | ID is removed from all indexes |
| Duplicate unique email | Only one ID claims the value |
| Same ID across different tenants | No cross-tenant result leakage |
| Entity deleted while index keeps ID | Query skips stale ID and may repair index |
| Rebuild index | Pre- and post-rebuild results match |
| Concurrent writes | No lost IDs or invalid duplicates |
| Failure between primary write and index update | Reconciliation restores consistency |

Unit test example for the status index:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;

class CustomerStatusIndexTest {

    @Test
    void supportsMultipleIdsAndRemoval() {
        CustomerStatusIndex index = new CustomerStatusIndex();

        index.add("ACTIVE", "cus-001");
        index.add("ACTIVE", "cus-002");

        assertEquals(
                Set.of("cus-001", "cus-002"),
                index.findIds("ACTIVE")
        );

        index.remove("ACTIVE", "cus-001");

        assertEquals(
                Set.of("cus-002"),
                index.findIds("ACTIVE")
        );
    }
}
```

Integration tests must wire up the repository fragment, primary store, and index using the same configuration as the application. Verify that queries actually route through the index; testing the index class alone does not prove the repository uses it.

## 19. Measuring Index Benefits

Compare at least two query paths on the same dataset:

- Scanning the entire keyspace.
- Looking up candidates via the index and hydrating entities.

Measure:

- p50/p95/p99 latency.
- Throughput.
- Number of entities inspected.
- Candidate set size.
- Allocation rate and GC.
- Write latency when indexes are updated.
- Index memory after dataset loading.
- Rebuild cost and recovery time.

JMH is well suited for benchmarking JVM code with warm-up and multiple iterations. For live applications, use a profiler/JFR and metrics to observe latency, heap, GC, and query ratios per access pattern.

Do not measure only the index Map lookup. The complete query path must still read entities by ID, verify predicates, sort, and paginate. An index whose lookup is blazingly fast yet returns too many candidates may yield negligible overall improvement.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Indexing every field | Inflated heap and write amplification | Choose based on access patterns |
| Mapping a non-unique value to a single ID | Overwrites or lost results | Map to `Set<ID>` |
| Normalizing differently on write vs. read | Data cannot be found | Share a single canonicalization function |
| Updating primary store without updating index | Stale index | Centralize write logic and add reconciliation |
| Assuming `ConcurrentHashMap` provides transactions | Primary and indexes can still drift | Use transactions/atomic backends or repair jobs |
| Omitting tenant from index keys | Cross-tenant data leaks or wrong candidates | Use composite keys including tenant |
| Not removing IDs from indexes | Buckets accumulate stale IDs | Update on deletes and clean stale entries |
| Using a hash index for range queries | No ordering to slice ranges efficiently | Use an ordered index or native backend |
| Testing only the index in isolation | Repository may not be using the index | Write integration tests for the query path |
| Adding indexes without benchmarking | Higher complexity without workload improvement | Measure before/after on representative data |

## 21. Secondary Index Design Workflow

1. Gather query patterns and measure current scan costs.
2. Determine whether queries need equality, unique, range, or composite indexes.
3. Estimate selectivity and expected candidate counts.
4. Choose suitable data structures.
5. Define normalization, null-handling, and tenant-scoping rules.
6. Design index updates for create, update, and delete.
7. Choose a consistency strategy: transactions, outbox/events, or rebuilds.
8. Integrate the index into a repository fragment, query engine, or native backend.
9. Hydrate entities by ID and re-verify predicates.
10. Write tests for correctness, concurrency, stale entries, and rebuilds.
11. Benchmark both the end-to-end read path and write amplification.
12. Monitor heap, GC, latency, and index drift in production.

Secondary indexes keep property queries from scanning the entire keyspace, in exchange for extra memory, write overhead, and consistency management. In Spring Data KeyValue, you must wire the index into the query path via a fragment, query engine, or backend support; simply adding another Map will not make repositories use it automatically. Start from real workloads, pick fitting structures, and design update and recovery workflows before shipping indexes to production.
