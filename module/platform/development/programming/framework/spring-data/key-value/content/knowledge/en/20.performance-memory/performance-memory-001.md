# ID Lookup Cost vs. Property-Based Data Scanning

When using Spring Data KeyValue, how you query directly affects processing time and memory usage. Looking up by ID can usually go straight to the key in the keyspace. Querying by a property such as email or status often needs to inspect many entities if the adapter does not have a corresponding secondary index.

This difference is especially clear with `MapKeyValueAdapter`: each keyspace is organized using an in-memory Map structure. ID lookup can leverage the Map's key lookup capability; property-based queries typically have to iterate over the values and evaluate conditions. However, exact complexity depends on the data structure, adapter, and query engine. The `KeyValueAdapter` contract does not guarantee that every backend has the same performance.

This article focuses on how to choose queries, estimate costs, recognize memory pressure, and measure performance in real workloads.

## 1. Two Ways to Find an Entity

Suppose the application stores `Customer` in the `customers` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String status;
    private String name;

    protected Customer() {
    }

    public Customer(String id, String email, String status, String name) {
        this.id = id;
        this.email = email;
        this.status = status;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getStatus() {
        return status;
    }

    public String getName() {
        return name;
    }
}
```

The repository declares property-based queries:

```java
import java.util.List;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByEmail(String email);

    List<Customer> findByStatus(String status);
}
```

The entity has the keyspace `customers`, ID `id`, and properties that can be used as search criteria.

**ID lookup** uses a known identifier:

```java
Customer customer =
        operations.findById("cus-001", Customer.class);
```

Or using the repository:

```java
Optional<Customer> customer =
        customerRepository.findById("cus-001");
```

**Property lookup** uses a non-ID value, such as email:

```java
List<Customer> customers =
        customerRepository.findByEmail("an@example.com");
```

These two approaches have different meanings. An ID directly identifies an entity within a keyspace; an email is a data property and may appear in multiple entities if the model does not enforce a uniqueness constraint.

## 2. Cost of ID Lookup

With a hash-map-based adapter, key lookup typically has an average time complexity close to O(1). Adapters using other structures may have different complexities, such as O(log n) for tree structures. Therefore, this is a characteristic of the specific storage structure, not a universal guarantee of every `KeyValueAdapter`.

If the Map adapter uses a suitable Map to map IDs to entities, the general lookup flow is:

1. Determine the keyspace from `Customer` metadata.
2. Retrieve the Map corresponding to the keyspace.
3. Look up the entry by ID.
4. Return the entity if present.

Expected complexity:

\[
T_{\text{ID}}(n) \approx O(1)
\]

with a hash map structure and reasonably distributed hashes. Here `n` is the number of entities in the keyspace. In practice, execution time is still affected by hash computation, key comparison, CPU cache, object size, and concurrent load.

ID lookup is appropriate when:

- The client already has the ID from a URL or the result of a previous operation.
- Another entity stores a reference to the ID.
- You need to check the existence of a specific record.
- Handling a command targeting a specific entity.
- You need to update or delete an entity whose ID is already known.

Service example:

```java
public Customer getRequiredCustomer(String id) {
    return customerRepository.findById(id)
            .orElseThrow(() ->
                    new CustomerNotFoundException(id)
            );
}
```

The ID-based path usually avoids having to inspect every entity in the keyspace.

## 3. Cost of Property-Based Scanning

When searching by `email`, `status`, or `name`, the query engine needs to determine which entities satisfy the condition. If the adapter does not provide an index for that property, the common approach is to iterate over entities in the keyspace and evaluate the predicate.

Example:

```java
List<Customer> findByEmail(String email);
List<Customer> findByStatus(String status);
```

Or using `KeyValueTemplate` with a SpEL query:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("status == 'ACTIVE'");

Iterable<Customer> activeCustomers =
        operations.find(query, Customer.class);
```

With a sequential scan, if there are `n` entities, the query engine may need to check up to `n` entities:

\[
T_{\text{scan}}(n) \approx O(n)
\]

If each predicate evaluation has cost `C`, the total cost can be described as O(n × C). The more complex the predicate and the more expensive the property access, the longer the execution time.

When the result has `m` entities, the cost also depends on creating the result collection, data conversion, and subsequent processing. If the results need to be sorted, an additional cost of around O(m log m) or higher may be incurred depending on how the query engine implements it and the dataset being sorted.

Importantly, limiting the number of returned results does not necessarily reduce the number of entities that must be inspected. A query requesting the first 10 results may still have to scan most or all of the keyspace if there is no index and it cannot safely stop early.

## 4. Complexity Comparison

Suppose a keyspace has `n` entities and a property-based query returns `m` entities:

| Criterion | ID Lookup | Property-Based Scan |
|---|---|---|
| Condition | Known ID | Known property value |
| Typical backing structure | Map from ID to entity | Iterate over entity set and evaluate predicate |
| Typical complexity | O(1) average with hash map | O(n) if no index exists |
| Dependence on entity count n | Lower with hash lookup | Scales linearly with n |
| Result | At most one entity | Can have 0 to n entities |
| Temporary memory | Usually small | May grow with result count and how the query engine processes |
| Best suited for | Reading a record with a known key | Searching by property, filtering datasets |

The complexities above are analytical models for common storage structures. `KeyValueAdapter` is an abstraction and does not mandate that all implementations use a hash map or scan with the same algorithm. Measure your actual adapter before making latency commitments.

## 5. Why Properties Are Not Automatically Indexed

The `@Id` annotation identifies the identifier property that the adapter uses to access records. Other properties such as `email`, `status`, and `name` do not automatically become indexed just because the repository has a `findByEmail()` method.

Query derivation helps Spring Data generate query criteria from method names. It does not mean the module automatically builds a physical index structure for each property.

With the Map adapter, querying by property usually requires the query engine to evaluate conditions over the data in the keyspace. If your workload requires lookups by email at scale, consider:

- Using a backend with appropriate secondary indexes.
- Building a secondary index in the application or a custom adapter.
- Changing the model to use IDs directly when it fits the business logic.
- Using a data store designed for those query predicates.

Do not assume that adding a `findByEmail()` method will make the query O(1).

## 6. Building a Secondary Index Only When Needed

A secondary index maps property values to sets of IDs. For example:

```text
email -> {cus-001, cus-014, cus-027}
status -> {cus-001, cus-003, cus-014, ...}
```

When searching by email, the system looks up the index to get matching IDs, then reads each entity by ID.

An illustrative structure:

```java
Map<String, Set<String>> customerIdsByEmail =
        new HashMap<>();
```

When writing a `Customer`, the application needs to update both the entity store and the index:

```java
void addToEmailIndex(Customer customer) {
    customerIdsByEmail
            .computeIfAbsent(
                    customer.getEmail(),
                    ignored -> new HashSet<>()
            )
            .add(customer.getId());
}
```

When the email changes, you must remove the ID from the old email group and add it to the new email group. When deleting a `Customer`, you must remove the ID from all related indexes. If any of these steps are skipped, the index will point to nonexistent entities or fail to find valid ones.

For indexes with duplicate values, a single property may map to multiple IDs. Do not use `Map<String, String>` if `email` is not guaranteed to be unique.

A secondary index reduces read cost for frequent property lookups, but increases:

- Memory used to store the index and ID sets.
- Write and update cost.
- Complexity when deleting or changing properties.
- Risk of the index and entities becoming out of sync.
- Work to rebuild the index after a restart if the data is persisted.

A secondary index is only worthwhile if the read workload saves more than the cost of updating and maintaining it.

## 7. Keeping the Index Consistent with Data

If entities and indexes are updated via two independent operations, an inconsistent intermediate state can occur:

1. The entity is written successfully.
2. The index update fails.
3. Property-based lookups fail to find the newly written entity.

Or the reverse:

1. The index is updated.
2. Writing the entity fails.
3. The index contains an ID with no corresponding record.

Some ways to handle this:

- Use transactions if the backend supports transactions spanning both updates.
- Use a single atomic operation if the backend provides a suitable primitive.
- Design the index so it can be rebuilt from entities.
- Use background reconciliation to detect and repair drift.
- Encapsulate entity and index updates in the same component to reduce the chance of forgetting an update.

The Map adapter does not automatically provide durable transactions or atomicity across multiple Maps just because those Maps live in the same JVM. If you build secondary indexes on top of Maps, define the behavior when multiple threads write concurrently and when the process stops between two operations.

## 8. Impact of Result Count on Memory

ID lookups usually return only one entity. Property-based queries can return thousands or millions of entities if the condition is broad.

If the query engine creates a result collection, temporary memory can grow with `m`, the number of matching entities. The entities themselves already reside in the Map; the result collection may hold additional references to them. Some execution paths also allocate temporary objects when evaluating expressions, converting, or sorting.

You can visualize total memory as:

\[
M_{\text{total}} =
M_{\text{entities}} +
M_{\text{keys/maps}} +
M_{\text{indexes}} +
M_{\text{query-temp}} +
M_{\text{application}}
\]

Where:

- `M_entities`: the object graph of entities and the data they reference.
- `M_keys/maps`: Map structures, entries, keys, and references.
- `M_indexes`: secondary indexes if built by the application.
- `M_query-temp`: result collections, sort buffers, and temporary objects.
- `M_application`: other components in the heap.

This is a conceptual model, not an exact measurement formula. Actual size depends on the JVM, object layout, adapter structure, number of fields, strings, nested collections, and how the query engine materializes results.

## 9. Broad Scans Can Increase GC Pressure

When a query scans many entities, it can allocate many temporary objects or result collections. Short-lived objects increase the allocation rate and can cause the garbage collector to run more frequently.

Some signs:

- Heap rises during large queries and drops after GC.
- Young GC frequency increases.
- Pause times increase when the heap is under pressure.
- Request latency fluctuates significantly with keyspace size.
- Multiple large collections remain referenced longer than expected.

Not every scan creates a full copy of the data. Allocation behavior depends on the query engine and adapter. Use a profiler or Java Flight Recorder to identify which objects are actually allocated and retained.

If a query produces large results, you can process them in batches at the application layer when the API/adapter allows. However, splitting results into batches does not automatically reduce overall scan cost if every batch still has to scan the entire keyspace.

## 10. Pagination Is Not an Index

Pagination limits the number of results sent to the client, but does not necessarily limit the number of entities that must be inspected.

Example requesting a page size of 20:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Page<Customer> findByStatus(String status, Pageable pageable);
}

// At the call site:
Pageable pageable = PageRequest.of(0, 20);

Page<Customer> page =
        customerRepository.findByStatus("ACTIVE", pageable);
```

Support for `Page` and `Pageable` return types depends on the repository query implementation of the module and version in use. Verify supported method signatures before using this example in a project.

Even when the backend returns a page, a property query without an index may still have to scan a large amount of data to identify matching elements. Large offset pagination may also have to skip many results before retrieving the requested page.

If you need stable pagination at scale, consider:

- Indexes matching your filters and sorts.
- Cursor/keyset pagination if supported by the backend.
- Limiting page size.
- Avoiding very large offsets.
- Using a backend with an appropriate query planner and indexes.

With the Map adapter, do not assume pagination performs comparably to an indexed database.

## 11. Choosing Queries by Scenario

| Scenario | Approach |
|---|---|
| Reading a single Customer's details from an ID in a URL | `findById(id)` |
| An entity references another Customer by ID | ID lookup |
| Finding all Customers by status | Property query; evaluate scan cost |
| Frequently looking up email on a large dataset | Secondary index or indexed backend |
| Searching by multiple rarely used conditions | Scan query may be acceptable if data is small |
| Searching by a property with many duplicate values | Index mapping property to a set of IDs |
| Deleting by known ID | Delete by ID |
| Reporting that aggregates the entire keyspace | Batch/streaming or a suitable analytics system |

An index is not always necessary. If the keyspace is small, data changes infrequently, and property queries run rarely, linear scanning can be simple and fast enough. Indexes should only be added when metrics show that scan cost affects latency or CPU targets.

## 12. Optimizing Property Queries

Before changing backends, you can reduce query work:

1. Only query the necessary keyspace using the right entity type.
2. Avoid calling the same query multiple times within a single request.
3. Avoid predicates with unnecessary method calls or conversions.
4. Narrow conditions to reduce the number of results requiring further processing.
5. Limit the number of entities returned to the API layer.
6. Use existing IDs when business logic allows.
7. Cache results only when data characteristics and invalidation policies are appropriate.
8. Measure query cost separately from response serialization cost.

Adding filter conditions can reduce result count, but if the query engine still has to scan the entire keyspace, the number of inspected entities remains O(n). Do not confuse few results with little search work.

## 13. Measuring Performance Meaningfully

Do not draw conclusions from a single invocation or use `System.nanoTime()` around a single operation in a unit test and treat it as a reliable benchmark. The JVM needs warm-up; JIT compilation, GC, CPU caches, and background load can cause measurements to fluctuate.

When comparing `findById` and `findByEmail`, keep test conditions consistent:

- Use the same dataset and entity count.
- Separate setup time from measurement time.
- Warm up before recording results.
- Run multiple iterations and multiple forks if using JMH.
- Test hits, misses, and varying result ratios.
- Use realistic ID/email distributions.
- Measure throughput, p50, p95, and allocation rate.
- Document the JDK version, Spring Data version, adapter, and heap configuration.

JMH is a suitable choice for benchmarking JVM code. Java Flight Recorder or a profiler can help identify allocations, GC activity, and hotspots.

Example benchmark design (abbreviated code):

```java
import java.util.List;
import java.util.Optional;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class CustomerLookupBenchmark {

    @Param({"1000", "10000", "100000"})
    int size;

    private CustomerRepository repository;
    private String existingId;
    private String existingEmail;

    @Setup(Level.Trial)
    public void setup() {
        // Create repository and load dataset once before measuring.
        // Pick an existing ID/email in the dataset.
    }

    @Benchmark
    public Optional<Customer> lookupById() {
        return repository.findById(existingId);
    }

    @Benchmark
    public List<Customer> scanByEmail() {
        return repository.findByEmail(existingEmail);
    }
}
```

This is a benchmark skeleton that requires adding fixtures, JMH imports, and build configuration. Ensure setup is excluded from the measured section. If emails are unique, a scan may still have to inspect the entire dataset to find one match; if emails appear many times, also measure the cost of building the result list.

## 14. When Is the Map Adapter No Longer Suitable?

The Map adapter is useful for learning, prototyping, testing, and small regenerable datasets. As workload grows, evaluate:

- Total heap required for all entities and indexes.
- Scan time as entity count increases.
- Allocations and GC pauses.
- Need to share data across multiple instances.
- Persistence, backup, and recovery requirements.
- Need for secondary indexes and a query planner.
- Transaction or atomic update requirements.

The Map adapter holds data in the JVM process memory. Data is lost when the process terminates; multiple instances do not automatically share the same Map. Using `KeyValueRepository` or `KeyValueTemplate` does not turn a Map into a durable database.

If your application requires querying across many properties, large datasets, or persistent indexes, consider a dedicated backend and the corresponding Spring Data module. Choose a backend based on workload and operational requirements rather than just similar repository APIs.

## 15. Common Optimization Mistakes

| Practice | Issue | Solution |
|---|---|---|
| Using `findByEmail` and assuming an index exists | Query derivation does not automatically create secondary indexes | Measure the query and verify the adapter/backend |
| Scanning the keyspace multiple times in one request | Repeated O(n) work | Reuse results or consolidate queries |
| Increasing page size to reduce request count | Can sharply increase result collections and heap usage | Choose page size based on latency and memory |
| Adding indexes for every property | Increases memory and write overhead unnecessarily | Index only properties with suitable workloads |
| Using a secondary index without updating it on property changes | Stale index or missing records | Update synchronously, atomically, or with reconciliation |
| Using Map adapter for datasets exceeding heap | GC pressure or `OutOfMemoryError` | Limit data size or switch backends |
| Running benchmarks right after startup | JIT and warm-up skew measurements | Use JMH with warm-up and multiple iterations |
| Measuring only average time | Hides tail latency | Track p50/p95/p99 and allocations |
| Thinking pagination always reduces scan cost | May still scan the entire dataset | Use indexes or cursor/keyset pagination if supported |

## 16. Checklist for Choosing Between ID Lookup and Property Scan

1. Is the entity's ID already known? If yes, prefer ID lookup.
2. Can the property have duplicate values?
3. Does the adapter have a real secondary index for that property?
4. If there is no index, how many entities are in the keyspace?
5. How many results does each query return?
6. Does the query engine have to materialize collections or sort?
7. Is the same condition queried repeatedly within a single request?
8. Is a secondary index worth its write and memory costs?
9. Do you need pagination, cursors, or batch processing?
10. Are heap, allocation rate, and GC within budget?
11. Have you benchmarked the exact adapter, JDK, and workload?
12. Is the Map adapter still suitable for your data and durability requirements?

ID lookup generally has low cost because it can directly access an entry in the keyspace. Property-based queries typically require scanning O(n) entities if no index exists, while potentially allocating additional collections and temporary objects. Spring Data KeyValue provides a unified API for performing these operations, but complexity and memory limits are determined by the adapter, query engine, data structures, and workload. Choose queries based on available identifiers, verify actual indexes, and measure on representative data before optimizing.
