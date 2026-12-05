# Collection, List, Iterable, and Iterator

## 1. The Return Type Is Part of the Repository Contract

A query method can find multiple records, but "multiple records" does not yet state what the caller is allowed to do with the result. Is positional access needed? Is knowing the size needed? Is keeping the result to iterate over it again needed? Is the data already loaded, or will iterating continue to access the data store?

`Collection<T>`, `List<T>`, `Iterable<T>`, and `Iterator<T>` answer different parts of those questions. They are Java types, not four equivalent query strategies. Choosing the right type helps repository users understand which operations are supported, while avoiding wrong inferences about ordering, laziness, memory, and resource lifecycle.

In Spring Data Commons, repository contracts are shared across multiple data store modules. However, the ability to return a result type directly from a query method, how it is mapped, and how it is executed still belong to the specific module. Especially with the option of returning `Iterator<T>` directly, verify the capabilities of the exact module and version instead of inferring support simply because it is a JDK type.

This lesson focuses on the Java contracts, how to use these types with repositories, and the guarantees that the return type does not provide. When true streaming or a cursor is needed, choose a mechanism supported by the data store and understand the responsibility for closing resources.

## 2. Relationships Among the Four Types

The type hierarchy can be visualized as follows:

```mermaid
flowchart TD
    A[Iterable T: provides an iterator] --> B[Collection T: adds size and collection operations]
    B --> C[List T: adds order and indexed access]
    A -. iterator .-> D[Iterator T: state of a single traversal]
```

In Java, `Collection<T>` extends `Iterable<T>`, and `List<T>` extends `Collection<T>`. The arrows in the diagram describe adding capabilities from top to bottom.

`Iterator<T>` is a different object: it holds the position of a single traversal. It is neither a supertype nor a subtype of the other three interfaces.

| Type | Primary capability | Has `size()`? | Has indexed access? | State of a single traversal? |
| --- | --- | --- | --- | --- |
| `Iterable<T>` | Provides `iterator()`, works with enhanced for | No | No | Not directly; provided by the iterator |
| `Collection<T>` | Traversal, querying size, element checks, set/collection operations | Yes | No | Not directly |
| `List<T>` | Ordered collection contract, indexed access | Yes | Yes | Not directly |
| `Iterator<T>` | `hasNext()`, `next()`, traversing remaining elements | No | No | Yes |

When reading the table, separate "having a method on the interface" from "every operation is allowed and cheap". For example, collection mutation operations may be unsupported; `size()` or `get(index)` also do not have the same complexity across all implementations.

### 2.1. Iterable Is a Source Providing a Traversal

```java
Iterable<Customer> customers = repository.findByActiveTrue();

for (Customer customer : customers) {
    handle(customer);
}
```

The enhanced for loop obtains an iterator and traverses the elements. The caller does not need to know whether the underlying data is held in a list, another collection, or a source with custom behavior.

This interface does not promise that data is read lazily, does not promise low memory usage, and does not promise that every traversal sees the same snapshot. For a result already materialized into a list, `Iterable` may simply be a narrower declared type for that list.

### 2.2. Iterator Is a Position Within a Single Traversal

```java
Iterator<Customer> iterator = customers.iterator();

while (iterator.hasNext()) {
    Customer customer = iterator.next();
    handle(customer);
}
```

After the loop, the iterator is at the end. Calling `next()` when no elements remain can throw `NoSuchElementException`; `null` should not be used as an end-of-stream signal.

An iterator does not reset to the beginning on its own. To traverse again, there must be a source that allows creating a new traversal or has stored the data. Having a variable of type `Iterator` does not provide that source on its own.

## 3. Illustrative Model and Query Methods

Suppose the application has the following domain type. In an actual implementation, entity mapping, identifier configuration, and repository setup must be added according to the chosen data store module.

```java
public class Customer {
    private final Long id;
    private final String email;
    private final String city;
    private final boolean active;

    public Customer(Long id, String email, String city, boolean active) {
        this.id = id;
        this.email = email;
        this.city = city;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getCity() {
        return city;
    }

    public boolean isActive() {
        return active;
    }
}
```

This is a Java model for reading the examples; it does not automatically become a valid entity for every data store. For instance, a module using JPA needs entity mapping and structure compatible with the project's JPA foundation.

In a module supporting the corresponding result types, a repository can expose methods such as:

```java
import java.util.Collection;
import java.util.List;
import org.springframework.data.repository.Repository;

public interface CustomerRepository extends Repository<Customer, Long> {
    Collection<Customer> findByCity(String city);

    List<Customer> findByCityOrderByIdAsc(String city);

    Iterable<Customer> findByActiveTrue();
}
```

The three methods above express three different contracts, not a way to overload the same method solely by return type. Java does not allow declaring two methods with the same name and parameters differing only in return type.

The example intentionally obtains `Iterator` via `Iterable.iterator()` on the caller side. If you want a repository to return `Iterator` directly, you must check the module's query return type contract. Do not change the signature to `Iterator` and assume the framework will open a matching cursor.

## 4. Collection: A Result Set with Collection Operations

`Collection<T>` is appropriate when the caller needs to know the element count or perform collection-level operations without wanting to promise positional access.

```java
Collection<Customer> customers = repository.findByCity("Da Nang");

if (customers.isEmpty()) {
    return;
}

int numberOfReturnedCustomers = customers.size();
for (Customer customer : customers) {
    handle(customer);
}
```

`size()` here is the number of elements in the returned collection. It does not inherently mean the total number of customers in the data store or the total number of elements matching the query if the result was limited.

Limitations to understand:

- The interface does not express a deduplication requirement. A `Collection` can very well be a `List` containing duplicate elements by business criteria.
- The interface does not define indexed access, so there is no `get(0)`.
- An implementation may have an iteration order, but looking only at the `Collection` type is not enough to infer a guaranteed query ordering.
- Operations such as `add`, `remove`, or `clear` are mutation operations that may not be supported by the implementation.

In a repository, changing `List<Customer>` to `Collection<Customer>` does not make the query automatically `distinct`. If distinct results are desired, the unit of distinctness and an appropriate query mechanism must be specified.

### 4.1. Mutating the Container Is Not a Save or Delete Command

Suppose the result is a modifiable list. Adding an object to the result list is not a `save` call. Removing an element from the result list is not a `deleteById` call.

Distinguish three things:

1. Changing the structure of the result container.
2. Changing the state of an entity object inside the container.
3. Calling a write operation supported by the repository or data store client.

In JPA, a managed entity may undergo dirty checking; a mapped relationship collection also has its own rules. Those things do not turn every query result list into an element-by-element data deletion API.

## 5. List: Ordered in Result, Not Necessarily Stable Query Order

`List<T>` provides an element ordering contract and indexed access:

```java
List<Customer> customers = repository.findByCityOrderByIdAsc("Da Nang");

if (!customers.isEmpty()) {
    Customer first = customers.get(0);
    handle(first);
}
```

In this example, ascending order by id comes from `OrderByIdAsc`, not from the `List` type alone.

If a repository simply returns `List<Customer>` from a query with no sort requirement, the list still has positions 0, 1, 2 when received. However, which customer sits at each position can change between executions. Do not rely on insertion order, identifiers, or the way a current DB happens to return rows.

When order is a product requirement, express it using `OrderBy`, `Sort`, `Pageable`, or a declared query supported by the module. If the primary criterion can tie, add a secondary key to establish a deterministic order by contract.

### 5.1. List Does Not Mean ArrayList

`List<Customer>` does not guarantee the runtime class is `ArrayList`. Do not cast just because the debugger shows that class during one run.

If an application-owned list is needed to mutate its structure, a copy can be created:

```java
List<Customer> editable = new ArrayList<>(customers);
editable.removeIf(customer -> !customer.isActive());
```

This snippet uses `java.util.ArrayList`. It is a shallow copy: the elements still reference the same `Customer` objects. Modifying a field of an entity through one reference can be visible through the other reference.

The copy also incurs memory overhead proportional to the number of elements. Do not create it just "to be safe" if the caller only needs to iterate over the data.

### 5.2. List Does Not Deduplicate or Permit Mutation by Itself

A list can contain multiple elements with the same email or the same name; the return type does not enforce business uniqueness rules. Nor does it promise that mutation operations are supported.

If the caller needs read-only data, that policy can be expressed at the application layer. However, an unmodifiable list wrapper still does not automatically make the contained entities immutable or safe to share across multiple threads.

## 6. Iterable in Common CRUD Interfaces

Spring Data Commons' `CrudRepository<T, ID>` exposes several operations using `Iterable`, such as:

```java
Iterable<T> findAll();
Iterable<T> findAllById(Iterable<ID> ids);
<S extends T> Iterable<S> saveAll(Iterable<S> entities);
```

These signatures allow multiple modules to provide results without forcing callers to depend on a specific list type. They do not require every implementation to read data element by element from the server.

With a repository extending `CrudRepository`, use the contract as declared:

```java
Iterable<Customer> customers = repository.findAll();
for (Customer customer : customers) {
    handle(customer);
}
```

Do not cast by default:

```java
// Not guaranteed by the CrudRepository.findAll() contract.
List<Customer> customers = (List<Customer>) repository.findAll();
```

Casting may work in one implementation and break when switching modules, wrappers, or custom implementations.

### 6.1. When You Want a List Contract Directly from the Repository

In versions that provide `ListCrudRepository`, this interface expresses the corresponding CRUD operations with `List` results:

```java
import org.springframework.data.repository.ListCrudRepository;

public interface CustomerCrudRepository
        extends ListCrudRepository<Customer, Long> {
}
```

When this type is supported by the version and integration module, callers can receive `List<Customer>` from `findAll()` without casting an `Iterable` result.

This choice changes the container contract; it does not automatically add pagination, sorting, immutability, streaming, or optimized batching for `saveAll`.

### 6.2. FindAllById Does Not Promise One-to-One Matching in Input Order

Do not assume the result of `findAllById` always has the same element count or the same order as the supplied id set. A nonexistent id may have no corresponding element; the CRUD contract does not guarantee result order matching the input list.

If you need to pair each id with a result, look up by identifier and maintain an explicit policy for missing cases. Do not zip two iterators by position and assume the first element belongs to the first id.

## 7. Iterator: Consuming a Single Traversal Properly

### 7.1. Keep One Iterator for One Traversal

The standard pattern is to obtain the iterator once:

```java
Iterator<Customer> iterator = customers.iterator();
while (iterator.hasNext()) {
    Customer customer = iterator.next();
    handle(customer);
}
```

Do not write:

```java
// Incorrect traversal management.
while (customers.iterator().hasNext()) {
    Customer customer = customers.iterator().next();
    handle(customer);
}
```

If the source is a non-empty list and each call creates a new iterator, the incorrect snippet repeatedly jumps back to the start of the list. It may process the first element forever instead of advancing.

For sources with different behavior, repeatedly requesting a new iterator can also create extra work or allocate resources. Enhanced for is usually the clearest choice when direct iterator management is unnecessary.

### 7.2. Traversing the Remaining Elements

```java
Iterator<Customer> iterator = customers.iterator();

if (iterator.hasNext()) {
    handleFirst(iterator.next());
}

iterator.forEachRemaining(customer -> handleRemaining(customer));
```

`forEachRemaining` processes from the current position and does not revisit already-read elements. If an iterator is used first to count and then reused to export data, the export step only sees the unconsumed portion.

Do not pass the same iterator to two consumers that both expect to receive the full result. Either switch to an appropriate container or design traversal ownership explicitly.

### 7.3. Iterator Is Not Iterable

Java does not natively allow enhanced for over a variable whose type is only `Iterator<Customer>`. Callers can use `while`, `forEachRemaining`, or a suitably designed data source abstraction.

Wrapping the same iterator in multiple wrappers also does not create multiple independent traversals. All of them can still share a single mutating position.

### 7.4. Remove Is an Optional Operation

`Iterator.remove()` is not supported by every implementation. Nor is it a command to delete an entity from the data store.

If data deletion is needed, use the appropriate repository operation or write API with corresponding transactions and business rules. If only filtering display results is needed, keep clear whether it is in-memory filtering or a query condition.

Do not arbitrarily share an iterator across multiple threads. The interfaces in this lesson do not provide thread-safety guarantees on their own, and entities as well as data access contexts may have their own restrictions.

## 8. Iterable and Iterator Do Not Automatically Mean Streaming

This is a critical distinction when working with large datasets.

### 8.1. Same Type, Multiple Execution Paths

An `Iterable<Customer>` can wrap:

- A list already loaded completely before the repository returns.
- A result set already limited by the query.
- A custom source producing data during traversal.

An `Iterator<Customer>` can also simply be iterating over a list held entirely in memory. Not having `size()` does not prove that data has not been loaded yet.

Two distinct execution paths can be pictured:

```text
Query -> load full result -> List -> Iterator of List

Supported query/cursor -> read incrementally during traversal -> Iterator of cursor
```

Looking solely at the `Iterator` type cannot distinguish between these two paths. You must inspect the contract and implementation of the specific API.

### 8.2. Returning Iterable Does Not Automatically Reduce Memory

Changing a signature from `List<Customer>` to `Iterable<Customer>` while still using the same query mechanism that materializes the entire result may not reduce memory significantly. That is an API surface change, not necessarily a change in how data is fetched.

To process large volumes, identify:

- How many rows are actually read at a time.
- The pagination, scrolling, or cursor mechanism supported by the module.
- Transaction and connection hold duration.
- Consumer processing speed versus data read speed.
- How early termination and resource release work.

### 8.3. Having a List Does Not Mean All Related Data Is Loaded

In modules such as JPA, the list of entities may already be loaded while a lazy relationship inside each entity has not yet been fetched. A loop reading relationship properties can trigger additional queries or hit persistence context lifecycle boundaries.

Therefore, "having materialized the root list" and "having all required data" are two different things. Choose projections, fetch plans, or queries suited to the actual reading needs.

This is also why you cannot evaluate a loop's cost solely by the number of `next()` calls: work triggered while processing each entity can also hit the data store.

## 9. Resource Lifecycle When the Source Actually Uses a Cursor

Standard `Iterator<T>` does not provide a `close()` method and does not extend `AutoCloseable`. An object exposed solely under this type does not adequately express cursor-closing responsibility if the implementation holds resources.

If a specific API returns a closeable cursor, stream, or iterator, follow that exact contract. Some abstractions can express resource closing via a dedicated type, but do not assume that every repository returning such a type directly is supported.

Questions to answer before returning a live data source out of a repository or service:

1. Who opens the source and who owns the responsibility to close it?
2. Does the transaction need to remain active throughout the traversal?
3. If traversal stops after a few elements or a handler throws an exception, how are resources released?
4. Can the source be handed off to another thread or kept for later processing?
5. Does each call to `iterator()` open a new source?

Do not assume that exhausting the iterator closes all resources. One API may self-release upon exhaustion, while another still requires explicit closing. Early termination is a special case that must be handled.

For streams or cursors with a resource-closing contract, a usage scope and appropriate resource management mechanism such as try-with-resources are typically needed. The declared type and API must genuinely support it; you cannot simply put a plain `Iterator` in a try-with-resources block and consider lifecycle solved.

Creating an iterator inside a service and returning it after the transaction ends also does not extend the transaction. When data independent of the access context is needed, you can read a bounded amount of data and map it to DTOs before returning it outward.

## 10. Converting Between Types Has Cost and Semantics

### 10.1. Copying Iterable to List

When the caller genuinely needs indexed access or to hold an independent list, it can iterate and copy:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ResultCopies {
    private ResultCopies() {
    }

    public static <T> List<T> copyToList(Iterable<? extends T> source) {
        Objects.requireNonNull(source, "source");

        List<T> result = new ArrayList<>();
        for (T element : source) {
            result.add(element);
        }
        return result;
    }
}
```

This function has clear characteristics:

- Reads all elements provided by the source during that traversal.
- Creates a new container and consumes memory proportional to the number of elements.
- Preserves the order provided by the source traversal without applying business sorting.
- Keeps element references rather than deep-copying entities.
- Does not automatically close a source that has its own resource requirements.

If the source actually holds a cursor, the resource owner must establish an appropriate closing scope around the copy. A function taking a plain `Iterable` does not automatically know all of the source's responsibilities.

### 10.2. Draining Iterator to List

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public static <T> List<T> drainToList(Iterator<? extends T> iterator) {
    Objects.requireNonNull(iterator, "iterator");
    List<T> result = new ArrayList<>();
    iterator.forEachRemaining(result::add);
    return result;
}
```

This is a utility method placed in an application class. It copies only the **remaining portion** of the iterator. If the iterator has already read three elements, the result does not re-include those three elements.

After the method finishes successfully, the iterator has been consumed to the end. This conversion also does not close resources that the source may own.

### 10.3. Do Not Convert If Only Traversal Is Needed

If the goal is solely to call `handle` for each customer, an enhanced for loop over `Iterable` is sufficient. Converting to a `List` only to immediately iterate over it can add allocations without providing any needed capability.

Conversely, if an algorithm needs random access multiple times, choose or build an appropriate structure instead of repeatedly re-traversing the source. Do not hide an algorithmic requirement behind an overly narrow API type.

## 11. Empty Results, Ordering, and Missing Elements

### 11.1. No Records Does Not Mean a Null Container

For methods returning collections or multi-element result sources supported by Spring Data, the contract uses an empty result to express that no data was found, rather than forcing callers to handle a `null` container.

Example:

```java
List<Customer> customers = repository.findByCityOrderByIdAsc("Unknown City");

if (customers.isEmpty()) {
    showNoCustomers();
}
```

With an empty `Iterable` source, the enhanced for loop executes zero times. With an empty iterator, `hasNext()` returns `false`.

A custom implementation must still honor the chosen contract. If you write a custom fragment and return `null` in the no-data branch, that bug is not fixed by callers adding `null` checks everywhere.

### 11.2. Empty Container vs. Empty Elements

A list with zero elements is different from a list containing elements with `null` fields. Scalar projections can also have their own `null` semantics depending on the query.

Do not infer that a non-`null` container ensures every property of every element has a value. Those guarantees belong to the data model and query contract.

### 11.3. Do Not Pair Results by Position If the Contract Does Not Promise Position

Suppose the input has ids `[20, 10, 99]`, where 99 does not exist. `findAllById` may return the two existing entities in an order different from the input.

If the response must match the exact requested order, you can build a map from id to entity and then iterate over the original id list again. Decide explicitly how to handle nonexistent ids and duplicate ids in the input.

An indexed `List` is still insufficient to guarantee positional pairing is correct. You need a contract governing the relationship between input and output.

## 12. Large Data: Bound the Query Instead of Just Changing the Interface

A `findAll()` method returning `Iterable` can still load a very large volume of data. A method returning `List` with an explicit limit can be more suitable for a task with bounded memory.

In modules supporting collection queries with `Pageable`, you can express:

```java
List<Customer> findByActiveTrue(Pageable pageable);
```

And call:

```java
Pageable request = PageRequest.of(0, 100, Sort.by("id"));
List<Customer> batch = repository.findByActiveTrue(request);
```

`Pageable`, `PageRequest`, and `Sort` belong to `org.springframework.data.domain`. A signature returning `List` provides the requested content; it does not automatically add total element count or page count like the `Page` contract does.

The example requires the module's mechanism for applying `Pageable`. With a custom fragment, the implementation must actually apply the limit and sort, rather than merely adding the parameter to the signature and ignoring it.

If multiple batches must be traversed, there must be a strategy to advance to the next batch. Repeatedly calling the same first-page request or the same `Top` query only re-reads the same data region. Under concurrent writes, offset pagination can also be affected by shifting data.

Depending on the data store, supported scrolling, keyset, or cursor approaches can be considered. These options change how data is retrieved; simply changing `List` to `Iterator` does not achieve them.

Before using a narrower return type to optimize, measure or determine:

- The number of elements read before the repository returns.
- The number of queries, including relationship queries triggered during processing.
- Peak memory and batch size.
- Hold duration of transactions, connections, or cursors.
- Behavior on early termination or when an exception occurs.

## 13. Choosing a Return Type Based on Usage Needs

| Need | Type or approach to consider | What must not be assumed |
| --- | --- | --- |
| Only need traversal, accept minimal contract | `Iterable<T>` when supported by the module | Data is read lazily |
| Need size and collection operations | `Collection<T>` | Business ordering or automatic deduplication |
| Need positions, result ordering, and list utilities | `List<T>` | Having `OrderBy`, mutability, or `ArrayList` at runtime |
| Need to manage position within one traversal | `Iterator<T>` from an appropriate source | Re-traversable or backed by a true cursor |
| Need bounded results | Query with limit, `Pageable`, or equivalent mechanism | The container applies the limit on its own |
| Need information on whether a next page exists | `Slice` or an equivalent supported contract | A full-sized `List` guarantees more data remains |
| Need total element count or total pages | `Page` and a proper count mechanism | `Collection.size()` is the total for the entire query |
| Need continuous data processing from the server | Module's streaming/cursor API | A plain `Iterator` fully expresses the lifecycle |

Choose a type that matches how callers are permitted to use the data. Also document guarantees outside the type system, such as ordering, limits, re-traversability, and resource-closing responsibilities if applicable.

You do not need to pick the narrowest interface at all costs. If contract users need an ordered list and positional access, `List` conveys useful information. If only traversal is needed, `Iterable` can reduce coupling to a container structure without promising a specific execution optimization.

## 14. Verifying Contracts in Real Projects

When adding or changing a repository return type, the following verification groups can be used:

| Aspect to protect | Meaningful verification case |
| --- | --- |
| No data | Receives an empty result, not a `null` container |
| One or multiple elements | No elements dropped and filter conditions unchanged |
| Guaranteed ordering | Query has explicit sort; ties have an appropriate secondary key |
| No ordering promised | Compare sets of identifiers rather than locking onto accidental order |
| Iterator position | Partial read followed by `forEachRemaining` processes only the remainder |
| Missing elements | Do not pair `findAllById` with input ids by position |
| Query limit | Fetched data volume matches the limit, not just truncated after loading everything |
| Live resources | Early stop and exceptions still go through the contract's closing path |
| Mapping and lazy loading | Required data remains accessible within the designed scope |
| Portability | Code does not cast to an accidental runtime collection class |

For pure Java processing, a sample list can verify the algorithm. For query limits, streaming, mapping, or resources, integration verification matching the module and data store is required.

A mock repository returning `ArrayList` does not prove the real repository also returns `ArrayList`, nor does it prove real data is read in batches. Verify the exact property on which your design decision depends.

## 15. Self-Assessment Scenarios

### A. Changing List to Iterable to Reduce Memory

A query method loads all customers. The team changes the signature from `List<Customer>` to `Iterable<Customer>` and assumes they now have streaming.

Explain why that conclusion is unfounded. Identify what information needs to be observed and which data retrieval mechanisms can actually change memory usage.

### B. List Whose Result Order Changes

The UI takes `get(0)` as the latest customer, while the query returns an unsorted `List<Customer>`.

Distinguish the intrinsic index order of a received list from a guaranteed business order. State the change needed in the query and when a secondary key is required.

### C. Reusing an Iterator After Counting

A piece of code reads an iterator to the end to count elements, then passes that same iterator to a report exporter. The report has zero rows.

Explain the iterator's state, propose an appropriate source or container contract, and note the cost of materializing data if that route is chosen.

### D. Removing from a Result Collection

An author calls `customers.remove(customer)` on a result collection and expects the record to be deleted from the database.

Distinguish the container, managed entities, and repository write operations. Identify the API and transaction boundaries needed if the true intent is deleting data.

### E. Pairing findAllById by Position

The input has three ids, one of which does not exist. The program pairs the second result element with the second input id and updates the wrong person's data.

Point out the assumption not guaranteed by the contract. Propose a way to match by identifier, preserve input order, and handle missing cases.

### F. Returning a Cursor After a Service Ends

A custom implementation opens a live data source and returns it as `Iterator<Customer>`. The service ends the transaction before the caller begins iterating.

List the questions regarding lifecycle and resource ownership. Propose a clearer contract or a bounded way of returning data that does not depend on a closed source.
