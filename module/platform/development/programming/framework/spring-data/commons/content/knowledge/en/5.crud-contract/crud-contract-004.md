# findAll, findAllById, and Ordering Guarantee Limits

`findAll()` reads entities within the repository's scope. `findAllById(ids)` reads the entities found for the requested set of IDs. Neither base CRUD method provides a business-meaningful ordering contract; in particular, `findAllById` also does not guarantee that results follow the input ID order.

A result typed as `List` has element positions, but that does not determine which position must correspond to which requested item. This distinction is essential to understand before pairing data, returning bulk lookup results, or building pagination.

In the **CRUD Contract** chapter of the `SPRING_DATA_COMMONS` module, this lesson focuses on the scope of guarantees for multi-element read methods, handling missing IDs, and adding an explicit ordering policy at the application layer.

## 1. Reading Both Method Contracts Accurately

With `CrudRepository<T, ID>`:

```java
Iterable<T> findAll();

Iterable<T> findAllById(Iterable<ID> ids);
```

Key points:

| Aspect | `findAll()` | `findAllById(ids)` |
| --- | --- | --- |
| Search scope | Entities managed by the repository in the execution context | Entities whose identifier is in the requested IDs |
| Input parameter | None | Valid `Iterable<ID>` |
| Return type | `Iterable<T>` | `Iterable<T>` |
| Ordering by property | Not specified in the signature | Not specified in the signature |
| Positional relation to input IDs | Not applicable | Not guaranteed |
| Missing IDs | Not applicable | No corresponding entity in the result |

`findAllById` requires a non-`null` argument containing no `null` elements. When some IDs do not exist, the result contains only the entities found; the element count can be smaller than the number of IDs passed. The Javadoc explicitly states that result order is not guaranteed. [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html)

Do not interpret the result as "each input ID has one slot in the return value." The base contract does not return an `Optional<T>` per position and does not insert `null` to fill missing slots.

## 2. Domain and Repository Example

Throughout the example, we use `Customer` with a `Long` ID. To provide a concrete mapping, the domain code below uses JPA; the service-side ordering logic is based on the Commons contract.

Each public type goes in its own file. It is assumed the project already has a storage module, repository scanning, connectivity, and appropriate transaction infrastructure.

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Customer() {
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Initial repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

Suppose the existing data is:

| ID | name |
| --- | --- |
| 10 | An |
| 20 | Binh |
| 30 | Chi |

The IDs in the table are only illustrative sample data for reading the example, not assumptions about ID generation order or output observed from a specific project.

## 3. `findAll()` Does Not Default to Sorting by ID

The call:

```java
Iterable<Customer> customers = repository.findAll();
```

specifies no criteria such as `id ASC`, `name ASC`, or creation timestamp.

Observing `[10, 20, 30]` multiple times does not let you conclude that it is a default contract. A different execution plan, index, storage layout, or infrastructure version can produce a different observed order.

In SQL, results without an explicit sort step have no ordering guarantee. PostgreSQL also states this rule clearly and requires selecting sorting to guarantee an output order. This is a database-layer example, not a rule that every Spring Data module generates SQL. [PostgreSQL — Sorting Rows](https://www.postgresql.org/docs/current/queries-order.html)

### 3.1. Orders You Should Not Infer

Do not assume `findAll()` returns in:

- Ascending ID order.
- Insertion order.
- The order in which entities were saved in a test fixture.
- The order of a previous read.
- The order of an existing index.

An association mapping or sorting configuration on a child collection also does not automatically establish ordering for every `findAll()` call on the repository.

### 3.2. `Iterable` Does Not Promise Streaming or Pagination

`Iterable` describes the ability to traverse results. It does not promise that data is loaded in fixed-memory chunks or automatically paginated.

Do not pick `findAll()` to process a very large dataset simply because its return type is not `List`. Evaluate the module's paging, scrolling, or streaming capabilities and their corresponding resource lifecycles.

### 3.3. "All" Still Has an Execution Context

`findAll()` operates according to the domain and mechanism of the configured repository. It is not a call that bypasses all mappings, module-level filters, or application data scoping.

When you need to understand why results are fewer than data visible directly in the database, check the domain, data source, and actual execution conditions.

## 4. `findAllById(ids)` Does Not Match Results by Position

Consider the request:

```java
java.util.List<Long> requestedIds =
        java.util.List.of(30L, 10L, 20L, 10L, 99L);

Iterable<Customer> found =
        repository.findAllById(requestedIds);
```

In the sample data, ID `99` does not exist and ID `10` appears twice in the input.

A result containing customers with IDs `[20, 10, 30]` is enough to show why you cannot pair by index. The contract does not require the returned list to keep `[30, 10, 20, 10, 99]`.

### 4.1. Mistake When "Zipping" Two Lists

Example to avoid:

```java
// Wrong under contract assumptions:
// requestedIds.get(i) is not guaranteed to match foundList.get(i).
for (int i = 0; i < foundList.size(); i++) {
    attachToRequest(requestedIds.get(i), foundList.get(i));
}
```

If the result is reordered, data can be attached to the wrong ID. If there are missing or repeated IDs, element count and positions cannot be inferred from the input at all.

To correlate results with requests, use each entity's own identifier.

### 4.2. Missing IDs Have No Placeholder

With request `[30, 99, 10]`, the result does not default to:

```text
[Customer(30), null, Customer(10)]
```

The repository returns the entities found. The application must explicitly decide whether to ignore missing IDs, raise an error, or return a per-ID status structure.

Having no result for ID `99` differs from an input containing `null`. `99` is a valid ID value to search for in the example; `null` violates the method's precondition.

### 4.3. Duplicate IDs Carry No Guarantee of Duplicating Results

Do not assume `[10, 10]` will produce exactly two elements with the same ID in the repository result. The contract does not promise one entity copy per occurrence of an ID.

Nor should you rely on a specific implementation always deduplicating. If the application needs deduplication or preserving occurrence counts, express that policy explicitly.

### 4.4. An Ordered Input Collection Is Not Enough

`List` and `LinkedHashSet` can preserve their input iteration order. When passed to the repository, that order does not become a sort clause for the query or result.

Switching `List` to `LinkedHashSet` only changes the input data structure. It does not make the database return rows in the set's order.

## 5. Does Switching to `ListCrudRepository` Change the Guarantees?

`ListCrudRepository<T, ID>` provides the corresponding signatures:

```java
java.util.List<T> findAll();

java.util.List<T> findAllById(Iterable<ID> ids);
```

You can replace the repository declaration with:

```java
import org.springframework.data.repository.ListCrudRepository;

public interface CustomerRepository
        extends ListCrudRepository<Customer, Long> {
}
```

This is an alternative to the interface in section 2, not a second declaration with the same name in one package.

The benefit is that calling code receives a `List` directly from those methods. However, `findAllById` on this variant still does not guarantee input order and still omits IDs that are not found. [ListCrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/ListCrudRepository.html)

Distinguish two ideas:

| Characteristic of `List` | What cannot be inferred |
| --- | --- |
| Has an element order in the current result | That order matches the requested ID list |
| Supports indexed access | Same index in request and response refers to the same ID |
| Has a definite element count | Element count equals input ID count |
| Can be iterated in list order | Subsequent calls have the same order |

Converting an `Iterable` to an `ArrayList` also only preserves the traversal order just observed. It adds no guarantee from the repository.

Additionally, do not assume the returned list can be modified in place. If you need to sort or mutate in memory, use an appropriate copy rather than depending on the mutability of a particular implementation.

## 6. Choosing an Ordering Policy by Business Requirement

There are at least three distinct requirements:

| Requirement | Example result by ID |
| --- | --- |
| Sort by ascending ID property | `[10, 20, 30]` |
| Keep first-occurrence order of found IDs | `[30, 10, 20]` |
| Keep input order and repeat counts, drop missing IDs | `[30, 10, 20, 10]` |
| Keep all positions, explicitly mark missing IDs | `[30:found, 10:found, 20:found, 10:found, 99:missing]` |

The table uses the same input `[30, 10, 20, 10, 99]`. These are different contracts; pick one before writing code.

Sorting by `id ASC` does not produce an arbitrary order like `[30, 10, 20]`. To preserve a user-submitted order, a general approach is to look up, index by ID in a map, and iterate through the original request again.

```mermaid
flowchart LR
    A["Input ID list"] --> B["Validate and snapshot the list"]
    B --> C["Deduplicate for lookup"]
    C --> D["findAllById"]
    D --> E["Map ID to found entity"]
    B --> F["Iterate again in exact input order"]
    E --> F
    F --> G["Apply missing and duplicate policy"]
```

The map is the structure for finding an entity by key. The output order comes from iterating over the request list again, not from the iteration order of the map.

## 7. Implementing Two Policies in the Service

This section uses Java 17 or later for `record`. With a JPA project that has transactions configured, the service can place a read boundary at the business layer.

Result declaration for the case that keeps all positions:

```java
import java.util.Optional;

public record CustomerLookup(
        Long requestedId,
        Optional<Customer> customer) {
}
```

Service using `CustomerRepository`, compatible with either the `CrudRepository` or `ListCrudRepository` variant from earlier sections:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CustomerBatchReader {

    private final CustomerRepository customers;

    public CustomerBatchReader(CustomerRepository customers) {
        this.customers = customers;
    }

    public List<Customer> findFoundInRequestedOrder(List<Long> ids) {
        List<Long> requested = validatedSnapshot(ids);

        if (requested.isEmpty()) {
            return List.of();
        }

        Map<Long, Customer> byId = loadById(requested);
        List<Customer> result = new ArrayList<>(requested.size());

        for (Long id : requested) {
            Customer customer = byId.get(id);
            if (customer != null) {
                result.add(customer);
            }
        }

        return result;
    }

    public List<CustomerLookup> findEachInRequestedOrder(
            List<Long> ids) {

        List<Long> requested = validatedSnapshot(ids);

        if (requested.isEmpty()) {
            return List.of();
        }

        Map<Long, Customer> byId = loadById(requested);
        List<CustomerLookup> result =
                new ArrayList<>(requested.size());

        for (Long id : requested) {
            result.add(new CustomerLookup(
                    id,
                    Optional.ofNullable(byId.get(id))));
        }

        return result;
    }

    private Map<Long, Customer> loadById(List<Long> requested) {
        Set<Long> uniqueIds = new LinkedHashSet<>(requested);
        Map<Long, Customer> byId = new HashMap<>();

        for (Customer customer : customers.findAllById(uniqueIds)) {
            byId.put(customer.getId(), customer);
        }

        return byId;
    }

    private static List<Long> validatedSnapshot(List<Long> ids) {
        if (ids == null) {
            throw new IllegalArgumentException(
                    "ID list must not be null");
        }

        List<Long> snapshot = new ArrayList<>(ids);

        for (Long id : snapshot) {
            if (id == null) {
                throw new IllegalArgumentException(
                        "ID list must not contain null");
            }
        }

        return snapshot;
    }
}
```

### 7.1. Policy: Drop Missing IDs and Keep Duplicate IDs

With `findFoundInRequestedOrder`:

```text
Request:            [30, 10, 20, 10, 99]
Repository returns: [20, 30, 10]
Service returns:    [30, 10, 20, 10]
```

The method iterates through `requested` again, preserving the order and occurrence counts of found IDs. ID `99` is dropped under the chosen policy.

The service result can contain more positions than the number of entities returned by the repository because the service intentionally reconstructs repeated positions. This is the service's own contract, not a new guarantee on `findAllById`.

Entries with the same ID reuse the entity found for that ID; repeating positions does not create another record or a new identity.

### 7.2. Policy: Keep All Positions and Represent Absence

With `findEachInRequestedOrder`:

```text
30 -> Optional[Customer(30)]
10 -> Optional[Customer(10)]
20 -> Optional[Customer(20)]
10 -> Optional[Customer(10)]
99 -> Optional.empty
```

The count of `CustomerLookup` entries equals the number of valid input IDs. This record is the service's result structure; the underlying repository still returns only found entities.

If the application needs a different response shape, you can map the service result to an appropriate DTO while preserving the positional policy.

### 7.3. Why Keep the Original List After Deduplicating?

`uniqueIds` serves the lookup, while `requested` preserves the request's meaning.

If you replace `requested` directly with the set, occurrence count information is lost. If you iterate over the map to build the response, request order is no longer the deciding source either.

`LinkedHashSet` in the helper preserves first-occurrence order when deduplicating, yet the algorithm does not need the repository to preserve that order.

### 7.4. If You Want to Deduplicate the Output

You can construct the output from the deduplicated list of IDs in first-occurrence order instead of the full `requested` list. With the example, the result would be `[30, 10, 20]` after dropping missing IDs.

Publish this policy explicitly. Do not let deduplication happen accidentally just because the implementation happens to use a query with set semantics.

## 8. When You Need Ordering by Property

If the requirement is "customers by ascending name," use the appropriate sorting capability.

Since Spring Data 3.0, the CRUD and sorting branches of Commons have been separated. You can replace the repository with:

```java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;

public interface CustomerRepository
        extends ListCrudRepository<Customer, Long>,
                ListPagingAndSortingRepository<Customer, Long> {
}
```

The call:

```java
import org.springframework.data.domain.Sort;

java.util.List<Customer> sorted = repository.findAll(
        Sort.by("name").ascending()
                .and(Sort.by("id").ascending()));
```

`id` acts as a tiebreaker so customers with identical names still have a deterministic order within the dataset under consideration. The paging/sorting branch exposes methods accepting `Sort` or `Pageable`; it does not automatically add a sorting overload to every CRUD method. [PagingAndSortingRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/PagingAndSortingRepository.html), [Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html)

### 8.1. `findAllById(ids, sort)` Is Not a Built-In CRUD Method

The two interfaces above do not provide out of the box:

```java
// This base overload does not exist merely from combining the two interfaces:
// repository.findAllById(ids, sort);
```

If you need to filter by a list of IDs and sort at the storage layer, you can declare a query method supported by the module. JPA example with `Customer`'s `id` property:

```java
java.util.List<Customer> findByIdIn(
        java.util.Collection<Long> ids,
        org.springframework.data.domain.Sort sort);
```

This is a method added to the interface, not a modification to the inherited `findAllById` signature.

Calling with `Sort.by("id")` requests ascending ID order. It does not request an arbitrary order matching the input list.

### 8.2. Sorting with Equal Values

If you sort only by `name`, entities with the same name do not yet have a unique relative order. Adding a suitable unique criterion such as ID makes the intent clearer.

For strings, ordering also depends on the data store's comparison rules, collation, and features supported by the module. Sorting in Java and sorting in a database are not equivalent by default across all rules.

### 8.3. Preserving Arbitrary Order Directly in the Query

A specialized query can use database mechanisms to order by requested ID position. That approach must be designed and tested for the specific technology; it is not a Commons guarantee.

If you need portability across multiple data-store types with moderate result sets, building a map and restoring order in the service makes the contract easier to state clearly.

## 9. Performance and Limits When Reading Many Elements

### 9.1. Do Not Use `findAll()` and Filter to Replace an ID Lookup

A common anti-pattern is loading every customer and then keeping those whose IDs appear in the request.

That can read far more data than required. Nor does it guarantee request order on its own.

When you need a set of IDs, start from an ID-set lookup operation or a dedicated query. When you need to traverse a large dataset, choose an appropriate chunking mechanism rather than implicitly loading everything.

### 9.2. One Repository Call Does Not Promise One Query

Do not interpret `findAllById` as "definitely a single SQL IN query."

For example, in `SimpleJpaRepository` as of 3.5.0, the branch handling composite IDs may iterate over each ID and use `findById`, whereas the single-key branch has an ID-set query path. That is a situational implementation difference, not a universal Commons contract. [SimpleJpaRepository 3.5.0](https://github.com/spring-projects/spring-data-jpa/blob/3.5.0/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/support/SimpleJpaRepository.java)

Caches, the persistence context, and module mechanisms can also affect how many times the data store is actually accessed. Evaluate with configuration and real observations when performance is a problem requirement.

### 9.3. Do Not Call `findById` for Each Element Just to Preserve Order

A loop over the request can produce the desired order, but it also makes many repository calls and can increase access overhead.

The service pattern in section 7 separates the two goals: fetch data by ID set first, restore order afterward. This does not promise a single network I/O round-trip, yet it avoids forcing the application to run separate lookups for each repeated position.

### 9.4. Large ID Lists May Need Chunking

Query parameter limits, request size, and memory depend on the database, driver, and module. Commons does not provide a single optimal batch size across all data stores.

If chunking is needed:

1. Keep the request list as the source of order.
2. Deduplicate IDs used for lookup.
3. Split lookup IDs into chunks according to the chosen limit.
4. Merge found results into a map by ID.
5. Reconstruct the output from the request list.

Simply concatenating the result lists of each chunk still does not guarantee the order within each chunk matches the request.

With `n` requested IDs and `m` found entities, building the map and restoring order has expected linear cost in `n + m` when using an appropriate hash map. Memory still grows with request and result sizes; this is not a constant-memory algorithm.

### 9.5. Composite Keys Need Proper Equality

If the ID is a composite key class instead of `Long`, maps and sets need consistent `equals` and `hashCode` over the key components.

Do not mutate a key's value while using it as a hash map key. The module's ID mapping and Java equality semantics must be designed compatibly.

## 10. Explicit Order Does Not Mean Data Comes from an Immutable Snapshot

Even when output is restored in exact request order, data can change while queries execute.

An entity may be deleted before the read, or a property used for sorting may change between page fetches. Splitting into multiple chunks also introduces multiple observation timestamps.

In the JPA example, `@Transactional(readOnly = true)` marks a read boundary and may enable infrastructure optimizations. It does not guarantee every isolation level produces the same snapshot for every call.

If business logic needs stronger consistency, define transaction requirements, isolation, or another store-specific mechanism. That is an additional requirement beyond element ordering.

### 10.1. Do Not Check Existence and Treat the Subsequent Result as Certain

Calling `existsById` first for each ID both increases operations and fails to prevent data from changing before the subsequent read.

Handle the read result directly under the published absence policy. If the requirement is "all IDs must be present," compare the found ID set against the request and report missing IDs according to the service contract.

### 10.2. Do Not Turn Access Errors into Not-Found Results

A valid empty list and a database error are two different outcomes.

Do not catch every exception from `findAllById` and return `List.of()` just to preserve the return type. Doing so loses whether the IDs genuinely had no data or the access attempt failed.

## 11. Scenarios to Verify When Applying

With sample data having IDs `10`, `20`, and `30`:

| Input | What to verify against the repository | Expectation for the position-preserving service |
| --- | --- | --- |
| `[]` | Result has no entities | Empty list |
| `[10]` | Contains customer 10 | One `found` entry |
| `[30, 10, 20]` | Contains found IDs; no input-order assertion | Positions 30, 10, 20 |
| `[30, 99, 10]` | No placeholder for 99 | 30:found, 99:missing, 10:found |
| `[10, 10]` | Do not enforce input repeat count on base contract | Two entries with requestedId 10 |
| `[99, 98]` | No matching entities | Two `missing` entries |
| List containing `null` | Invalid input | Rejected before lookup |
| `null` list argument | Invalid input | Rejected before lookup |

When testing the base repository, any order assertion must come from an explicitly requested sorting contract. With plain `findAllById`, verify membership and the appropriate missing-ID policy instead of forcing request order.

When testing the order-restoring service, have the dependency return different permutations, such as `[20, 30, 10]` and `[10, 20, 30]`. The service result must still obey the chosen policy.

A test that runs only with ascending IDs on a tiny database can hide positional-pairing bugs. Using requests with reversed order, missing IDs, and repeated IDs tests the actual requirement much better.

These scenarios are practical guidelines; they are not claims that the code in this lesson was executed in a specific project.

## 12. Reinforcement Exercises

### Scenario A: Results Look Already Sorted

A team observes `findAll()` always returning ascending IDs and removes all sorting from a screen.

**Explanation:** That observation does not create an ordering guarantee. The screen needs a concrete sort contract if order matters.

### Scenario B: Pairing Responses by Index

The request is `[30, 99, 10]`, and the repository returns entity 10 then entity 30. Application code attaches the first entity to ID 30.

**Fix:** Build a map keyed by each entity's ID and iterate through the request again. Never use response position to infer ID.

### Scenario C: Switching to `ListCrudRepository`

The development team hopes changing the return type to `List` will make `findAllById` preserve request order.

**Explanation:** That change only provides a `List` return type on the corresponding methods. Separate sorting or an order-restoration policy is still required per requirements.

### Scenario D: Client Requests Preserving Repeated IDs

The request is `[10, 20, 10]`. The screen needs three slots, where the first and last slots reference customer 10.

**Solution:** Keep the request list, optionally deduplicate for lookup, and reconstruct the output from the request. Do not rely on how many times entity 10 appears in the repository result.

### Scenario E: Need Name Order Instead of Request Order

The client sends `[30, 10, 20]` but wants the result table sorted by name and ID.

**Solution:** Declare an appropriate query to filter the ID set and request sorting, or sort the fetched result set according to an explicit policy. Reconstructing by request order would solve a different requirement.

When using `findAll` and `findAllById`, document three things in your design: the dataset to read, how missing or repeated IDs are handled, and what determines order. The Commons contract retrieves entities; additional guarantees must be expressed via sorting interfaces, module-specific queries, or appropriate service logic.
