# saveAll, Input Collections, and Returned Objects

## 1. What Contracts Does a Multi-Object Save Call Carry?

In a product import screen, an application might create several objects and call:

```java
Iterable<Product> saved = products.saveAll(input);
```

This short statement often leads to unverified assumptions:

- The result is definitely the exact same input collection.
- Each returned object is always the exact same instance that was passed in.
- The result definitely preserves order for index-based pairing.
- As many elements as there are, the database inserts that many new rows.
- Saving multiple objects means a single bulk statement.
- Once the method returns, all changes are already committed.

The Commons contract does not make all of those guarantees.

In the **SPRING_DATA_COMMONS** module, you need to understand the shared CRUD interface, then compare how it is carried out against the concrete store module, mapping, and transaction setup. This lesson focuses on `saveAll` inputs, returned objects, and how to use the result without depending on assumptions outside the contract.

## 2. Standard Signatures and Generic Meaning

### 2.1. CrudRepository

The contract of `CrudRepository<T, ID>` has the method:

```java
<S extends T> Iterable<S> saveAll(Iterable<S> entities);
```

| Element | Meaning |
| --- | --- |
| `T` | The domain type managed by the repository |
| `S extends T` | The concrete object type passed in the call |
| `Iterable<S> entities` | The source of elements to save |
| Returned `Iterable<S>` | The objects after being saved according to the store's mechanism |

`saveAll` belongs to the write-operations group. It is not a derived query parsed from the method name like `findBySku`.

The generic `S` preserves the type relationship between input and result at the Java level. It does not automatically make every subtype of the domain type supported by store mapping. If domain inheritance is used, appropriate mapping is required.

### 2.2. ListCrudRepository

In versions that include `ListCrudRepository<T, ID>`, the contract variant that returns a list is:

```java
<S extends T> java.util.List<S> saveAll(
        Iterable<S> entities
);
```

The input is still `Iterable`. The difference lies in the returned collection type.

A store-specific repository may also expose a list return type through its inheritance hierarchy. When writing code, inspect the exact interface and version in use rather than guessing from the method name.

Even when the result has type `List`, do not infer a position-by-position pairing contract with the input. A list having indexed access does not mean those positions are guaranteed by Commons to correspond to positions in the source collection.

## 3. Guarantees to Know Up Front

At the shared CRUD contract level:

| Item | How to interpret |
| --- | --- |
| `entities` argument | Must not be null |
| Elements inside the argument | Must not contain null elements |
| Successful result | Returns a result; does not use null to express "nothing was saved" |
| Result element count | Equal to the input element count per the contract |
| Result collection | Must not be assumed to be the input collection itself |
| Element instances | Must not be assumed to always be the input instances themselves |
| Corresponding order | Do not rely on a general ordering guarantee that the contract does not state |
| Statement count or transactions | Check the implementation, configuration, and store |

The "successful result" condition is important. If the operation throws an exception, you do not receive a normal result collection from which to deduce which parts succeeded.

Equal element count also does not mean the number of inserted records. The input can contain new objects, objects needing updates, or multiple representations referring to the same identifier.

## 4. Iterable Does Not Mean List

### 4.1. Common Inputs

```java
List<Product> productsToSave = ...;
Set<Product> distinctProducts = ...;
Iterable<Product> source = ...;
```

Both `List` and `Set` are `Iterable`. A custom source can also implement `Iterable` without being a `Collection`.

| Input | What to watch out for |
| --- | --- |
| ArrayList | Has list iteration order; still does not guarantee matching order on output |
| Structurally unmodifiable List | Does not need adding or removing elements merely to iterate and save |
| HashSet | Has no guaranteed iteration order; may already have deduplicated elements by equals/hashCode |
| LinkedHashSet | Has its own iteration order, but adds no promise from saveAll |
| Custom Iterable | Requires understanding how many times it can be iterated, its cost, and source lifecycle |
| Very large source | Requires evaluating memory, batch size, and transactions |

You cannot call `size()` on a variable typed as `Iterable` just because the underlying data is usually a `List`. The `Iterable` interface does not have that method.

### 4.2. A Structurally Unmodifiable List Can Still Hold Mutable Objects

Example:

```java
List<Product> input = List.of(firstProduct, secondProduct);
Iterable<Product> saved = products.saveAll(input);
```

The `List.of` example requires a Java version with that API. The collection does not allow adding, removing, or replacing elements through its structural operations.

That does not make `firstProduct` and `secondProduct` immutable. An implementation may assign an ID, version, or other values onto the objects according to the store's mechanism.

Distinguish between:

```text
Mutability of the collection
        versus
Mutability of the objects inside the collection
```

You do not need to convert every input into an `ArrayList` just because you think `saveAll` has to call `add` or `remove` on the source collection. However, a copy can be useful if the goal is to capture a snapshot of the list before processing.

### 4.3. Copying a List Is Not Copying the Objects

```java
List<Product> snapshot = new ArrayList<>(incoming);
```

If `incoming` is a `Collection`, this snippet creates a new container that still holds references to the same `Product` objects.

Modifying the structure of `incoming` afterward does not change the structure of `snapshot`. However, mutating a `Product` through one reference can still be observed through the reference in `snapshot`.

When you need to freeze the data of an import request, design an appropriate command or data copy. Do not treat copying a collection as a deep copy.

## 5. Null, Empty Inputs, and Single-Use Sources

### 5.1. Null Is Not an Empty List

```java
products.saveAll(null);
```

This violates the input precondition. The contract requires both the argument and each element to be non-null; an invalid argument error may be reported via `IllegalArgumentException`.

Similarly:

```java
List<Product> invalid = new ArrayList<>();
invalid.add(firstProduct);
invalid.add(null);

products.saveAll(invalid);
```

Do not use `null` as a way to say "skip this import row." Filter or reject invalid rows before saving according to application rules.

If using `List.of(firstProduct, null)`, the error can appear right at list creation time because `List.of` does not accept `null`. In that case, no repository call is made at all.

### 5.2. An Empty Input Is a Valid Case

```java
Iterable<Product> saved =
        products.saveAll(java.util.Collections.emptyList());
```

When the input has no elements, a successful result also has no elements under the count contract.

Do not infer from this that every implementation necessarily produces the same number of infrastructure operations or log lines. What the application level should rely on is that there are no result objects to process.

### 5.3. Do Not Assume `Iterable` Is Iterated Exactly Once

An implementation may need to inspect elements to choose a save strategy and then continue processing the source. The shared contract does not promise calling `iterator()` only once.

A wrapper built from a `Stream` can run into trouble:

```java
Iterable<Product> oneShot = stream::iterator;
```

A `Stream` is a single-use source. Wrapping it as an `Iterable` does not turn it into a source that can be traversed arbitrarily many times.

If you want to pass data from a finite `Stream`, consider collecting into a stable collection first while managing resources and data size appropriately.

Do not pass an infinite source to a multi-object save operation expecting the method to decide where to stop.

### 5.4. Materializing a Finite Source and Checking for Null Up Front

An application helper can lock down the input data:

```java
static <T> List<T> materialize(
        Iterable<? extends T> source
) {
    if (source == null) {
        throw new IllegalArgumentException(
                "Data source must not be null"
        );
    }

    List<T> result = new ArrayList<>();

    for (T item : source) {
        if (item == null) {
            throw new IllegalArgumentException(
                    "Element must not be null"
            );
        }
        result.add(item);
    }

    return result;
}
```

The helper reads the source once and builds a `List` that can be iterated again. In return, it requires memory proportional to the entire dataset.

Checking for null early helps avoid starting writes only to encounter a null element near the end of the source. It does not guarantee that all data conditions, database constraints, or concurrency conflicts have been handled.

## 6. Using the Objects Returned After Saving

### 6.1. Basic Usage

Suppose `Product` has a constructor taking SKU, name, and price along with corresponding getters. The store's mapping, identifier, and repository are already configured.

```java
List<Product> input = List.of(
        new Product(
                "KEY-001",
                "Mechanical keyboard",
                new BigDecimal("1200000")
        ),
        new Product(
                "MOU-001",
                "Wireless mouse",
                new BigDecimal("450000")
        )
);

Iterable<Product> saved = products.saveAll(input);

for (Product product : saved) {
    // Use the post-save object to build results or continue processing.
    handleSavedProduct(product);
}
```

Here `handleSavedProduct` represents the application's result-handling step, not a Spring Data method.

The key point is iterating over `saved`, rather than continuing to treat `input` as the sole source of post-save state.

### 6.2. Why Can the Instances Differ?

A store may:

- Populate an ID or version.
- Return a different representation after conversion.
- Return a managed object instead of the input object.
- Apply callbacks or auditing along the configured save path.

There is no Commons rule saying every case mutates the input object in place and returns that same reference.

In JPA, the difference can be seen when the implementation uses `merge`: the returned object is the managed instance, while the passed-in object does not automatically become the managed instance just because it was merged.

On the `persist` path for a new entity, you may often observe the input instance itself becoming managed and receiving an ID according to the identifier strategy. That is behavior of the JPA execution path, not a universal promise for every store.

### 6.3. An Easy Mistake to Make

```java
products.saveAll(input);

// Continue reading input and assume all post-save state
// has been updated directly on every original instance.
```

The code might appear to work in a creation scenario, then fail when moving to detached objects, a different mapping style, or another store.

The contract-safe approach is to keep the result and use the elements from that result:

```java
Iterable<Product> saved = products.saveAll(input);
```

If the next layer needs a `List`, collect explicitly:

```java
List<Product> savedList = new ArrayList<>();
saved.forEach(savedList::add);
```

Do not cast `Iterable<Product>` to `List<Product>` if the repository interface does not guarantee it.

### 6.4. Returned Objects Are Not Automatically an Immutable Snapshot

A returned `List` can contain mutable entities. Collecting into a new `List` only changes the container; it does not freeze the state of each entity.

If you need to return stable data for an API or a separate processing step, build DTOs from the needed state of the returned objects, respecting transaction boundaries and the store's data-loading rules.

Do not assume you can structurally modify the returned collection using `add` or `remove`. The `List` type expresses a list contract; it does not guarantee the implementation always supports every mutating operation.

## 7. Three Kinds of "Sameness" Must Be Kept Separate

| Question | Meaning |
| --- | --- |
| Do the two collections have the same number of elements? | Cardinality of input and result |
| Do two elements share the same business key or persistence ID? | Same data object by the chosen criterion |
| Do two references point to the exact same Java instance? | Object identity in memory |

A result can have the same number of elements while containing different instances. Two different instances can represent the same identifier. Two positions in a collection can also point to the same instance.

`saveAll` does not require the application to equate these three concepts.

Do not use the `==` operator to conclude that two objects do not represent the same record just because the store returned a different instance.

Conversely, the domain `equals` method must be designed for domain and mapping needs; the repository does not automatically fix an unsuitable `equals`/`hashCode` implementation.

## 8. Do Not Pair Input and Result by Index Without a Guarantee

### 8.1. A Fragile Pairing

```text
input[0] corresponds to saved[0]
input[1] corresponds to saved[1]
...
```

A concrete implementation might work by iterating through the input and appending results one by one into a `List`. That observed behavior does not turn into an ordering guarantee in the Commons contract.

Even an `ArrayList` input only defines the traversal order of the input. It adds no promise to the repository API.

If a store API or a specific method truly guarantees ordering, you may rely on it within that exact scope and document the dependency. Do not infer it merely from the result having type `List`.

### 8.2. Pairing by a Stable Key

Suppose a product import workflow has these rules:

- Each SKU appears at most once in a batch.
- SKUs are normalized before saving.
- SKUs are not altered by callbacks or converters during save.
- Storage enforces a suitable unique constraint on SKU.

Then you can pair by SKU instead of index:

```java
List<Product> input = materialize(source);
ensureUniqueSku(input);

Iterable<Product> saved = products.saveAll(input);

Map<String, Product> savedBySku = new HashMap<>();

for (Product product : saved) {
    savedBySku.put(product.getSku(), product);
}

Product savedKeyboard = savedBySku.get("KEY-001");
```

`source` is the finite input source, `materialize` is the helper from the previous section, and the SKU check helper can be:

```java
static void ensureUniqueSku(List<Product> input) {
    Set<String> seen = new HashSet<>();

    for (Product product : input) {
        String sku = product.getSku();

        if (sku == null || sku.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "SKU must not be blank"
            );
        }

        if (!seen.add(sku)) {
            throw new IllegalArgumentException(
                    "SKU appears multiple times in the batch"
            );
        }
    }
}
```

The example assumes SKUs are already normalized so String comparison in the helper matches business rules. If the database compares SKUs with different case sensitivity than the application, align those rules.

Checking duplicates within a batch does not replace a unique constraint in the data store. Another request may write the same SKU concurrently.

### 8.3. When There Is No Key Yet for Pairing

For new objects, all input IDs may currently be null. You cannot build a map keyed by null IDs to uniquely match each object.

You must design one of the appropriate mechanisms up front:

- A stable business key such as SKU.
- An identifier pre-assigned according to a store-supported strategy.
- A correlation token carried through the save path and retrievable by design.

An identifier that exists only in the request without passing through any storage or conversion mechanism will not magically appear in the result.

If business logic needs to return results in request order, you can keep the request's list of keys and assemble result DTOs according to that key list. That is an order intentionally constructed by the application, not an order assumed from `saveAll`.

## 9. Duplicate Elements and Multiple Objects with the Same ID

### 9.1. A List Can Contain the Same Reference Multiple Times

```java
List<Product> input = List.of(product, product);
```

The input has two elements in the sense of two positions. Yet both are the exact same Java instance.

You cannot infer that two separate products need to be created. The store may process the same object according to its state, and the result may contain duplicate references.

The cardinality of the result is neither the number of distinct entities nor the number of new records.

### 9.2. Two Instances Can Share the Same Persistence ID

If two input objects represent the same identifier, the outcome can depend on:

- How the store handles object state.
- The version used for optimistic locking, if any.
- Conflict rules inside the persistence context or equivalent mechanism.
- The order and manner in which the implementation performs write operations.

Do not use `saveAll` to implicitly pick "the last object wins." If a batch is only allowed one change per ID, check that before calling the repository.

### 9.3. `Set` Is Not an Automatic Data-Validation Tool

`HashSet` deduplicates elements according to Java's `equals`/`hashCode`. That does not necessarily match the business rules for unique SKUs or unique IDs.

For example, if `equals` treats two new objects with null IDs as equal, a `Set` can drop an import row before `saveAll` is even called.

If `hashCode` depends on an ID or version that changes during save, an object already placed in a `HashSet` may no longer be found properly in the hash structure after its property changes.

Use an input structure that reflects your real intent, then explicitly validate business keys. Do not swap `List` for `Set` just to hide an unexplained duplication bug.

## 10. `saveAll` Does Not Automatically Mean Bulk or Batch

### 10.1. Three Different Concepts

| Concept | Meaning |
| --- | --- |
| `saveAll` | API requesting multiple objects to be saved |
| Provider/driver batching | Grouping transmission or execution of multiple operations via a concrete mechanism |
| Store bulk operation | An API or command processing multiple records using the store's own model |

A `saveAll` implementation might iterate through objects and use the single-object save mechanism for each. The underlying provider or driver may group some operations, depending on configuration and mapping.

Another implementation might choose a multi-object write path when suitable conditions hold.

There is no universal formula:

```text
1 saveAll call = 1 SQL statement = 1 network round-trip
```

Nor is there a formula:

```text
N elements = N inserts
```

The input may include both creations and updates. New-entity detection, optimistic locking, callbacks, auditing, or mapping can all trigger additional operations.

### 10.2. Example with JPA

On the typical JPA path, the base implementation can process each entity through the appropriate save mechanism. A provider like Hibernate decides SQL generation and batching based on configuration and identifier strategy.

If you want to know whether `saveAll` reduced round-trips, observe at the appropriate provider/driver level. The element count of the returned `List` does not tell you the number of SQL statements or network calls.

Plain SQL logs alone do not always fully reflect how the driver batches statements either. Choose evidence suited to the performance question being measured.

### 10.3. Chunking Is an Application Decision

When data is large, you can split a finite source into batches of manageable size.

However, splitting a `List` into chunks does not automatically:

- Create a separate transaction for each batch.
- Clear the persistence context.
- Guarantee each batch uses only a single physical write operation.
- Preserve atomicity across the entire import.

If you use JPA and need to flush/clear between chunks, you must manage entity state and returned results according to the lifecycle. That is store-specific design; do not hide it inside a generic helper and apply it to every data store.

## 11. Returned Result, Flush, and Commit Are Three Different Moments

### 11.1. Having a Result Does Not Mean Committed

A `saveAll` call can take place inside an open transaction. After receiving the result, the transaction still has other work to do and may fail before committing.

Therefore:

- Receiving an ID does not prove the record committed.
- Having a post-save instance does not mean all changes are durable.
- Constraint or data-synchronization exceptions may appear later, depending on the store and execution timing.

An assigned ID may also remain on the Java object after the transaction rolls back. Do not rely solely on a non-null ID to conclude that a previous import succeeded.

### 11.2. `saveAllAndFlush` Belongs to the JPA Branch

Some JPA repositories expose `saveAllAndFlush`. It combines saving with requesting a flush on the corresponding JPA execution path.

Flushing synchronizes changes to the database within the transaction; it does not mean commit.

Flushing a persistence context can also synchronize other pending changes in the context, not only the entities present in the `saveAll` argument.

Do not add this method to the shared Commons contract and assume every store has the same semantics.

### 11.3. Returned Objects Do Not Automatically Contain Every Database-Generated Value

IDs, versions, and auditing can be populated according to mapping and save path. However, a value produced by a database default or trigger is not guaranteed to be automatically reloaded in full onto the returned object.

If the next step needs such a field, check what returning, refresh, or re-read capabilities the store supports.

Do not use collecting an `Iterable` into a `List` as a refresh mechanism. Collecting only works with the result elements; it does not replace an explicitly designed re-read operation.

## 12. When One Element Causes an Error

### 12.1. No Atomicity Guarantee from the Signature Alone

One element can cause the operation to fail because:

- A data constraint is violated.
- Optimistic locking detects a conflict in a store that supports it.
- Mapping or data conversion is invalid.
- The data store or connection encounters an error.

The `saveAll` signature is not enough to conclude whether all earlier elements committed or all of them rolled back.

You must inspect the transaction boundary, store capabilities, and how the implementation executes the operation.

In a typical JPA configuration, the base method is transaction-integrated. If it joins an outer transaction, the final commit or rollback timing belongs to that transaction boundary.

With another store or configuration, do not carry conclusions directly over from JPA.

### 12.2. Early Validation Does Not Replace Transactions

The `materialize` helper can detect nulls before writing. The `ensureUniqueSku` helper can detect duplicate SKUs within the same batch before writing.

They cannot reliably detect all data-store constraints or concurrent updates. Two requests that both passed validation can still conflict during execution.

If the import workflow needs to be atomic, place the transaction boundary at the appropriate place and verify that the store supports the operations being covered.

### 12.3. Do Not Blindly Retry the Same Collection After an Error

After an exception, you need to know:

- Whether any portion of the data has already committed.
- Which IDs or versions the Java objects have already received.
- Whether the current transaction is still usable.
- Whether retrying will create duplicate records or repeat business side effects.

Catching the exception and immediately calling `saveAll` again on the same collection does not solve any of those issues.

If the workflow requires retries, design correlation keys, state checks, and idempotency mechanisms for the import requirements. Do not treat `saveAll` as an automatic deduplication API.

## 13. Putting Together a Service Method That Uses the Result Properly

Assumptions:

- `ProductRepository` is a repository for the configured store, with the corresponding save contract.
- The service is injected with the `products` field.
- The `materialize` and `ensureUniqueSku` helpers live in the service or a suitable utility.
- The rule of stable and unique SKUs per batch has been chosen.

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public List<Product> importProducts(
        Iterable<Product> source
) {
    List<Product> input = materialize(source);
    ensureUniqueSku(input);

    Iterable<Product> saved = products.saveAll(input);

    List<Product> result = new ArrayList<>();
    saved.forEach(result::add);

    return result;
}
```

This is a method inside a Spring service, not a standalone Java file.

The transaction boundary only works as intended when the method is invoked through Spring's transaction mechanism with an appropriate transaction manager. The annotation does not grant transaction capability to a store that lacks it.

The example performs three distinct steps:

1. Lock down and validate the finite source collection.
2. Ask the store to save the objects.
3. Return the objects received from the repository, via a `List` created by the service.

The result `List` does not promise the same order as the input. If the external API needs request order, build the result by a stable key as shown earlier.

The method also does not claim to include all trigger or database-default values. Required fields must be checked against the mapping and save path.

## 14. Practice Exercise with Reference Data

### 14.1. Preparing Three Products

| SKU | Name | Price VND |
| --- | --- | ---: |
| KEY-001 | Mechanical keyboard | 1.200.000 |
| MOU-001 | Wireless mouse | 450.000 |
| HUB-001 | USB hub | 450.000 |

Choose a concrete store, identifier mapping, and repository. In an isolated test environment, create three new objects and pass them via a `List` containing no nulls.

### 14.2. A Successful Save

After calling `saveAll`:

- Collect the result if the contract returns `Iterable`.
- Check that the result element count is 3.
- Match by SKU, not by index.
- Verify the corresponding names and prices.
- Check ID/version if the mapping and save path guarantee they are present at this point.
- Re-read in an appropriate way to verify persisted data, distinct from only inspecting instances still in memory.

In JPA, if the goal is to observe database state rather than only entities in the persistence context, intentionally design a flush/clear step or a read at an appropriate boundary.

Do not confuse re-reading inside the same transaction with proof that another transaction can already see committed data.

### 14.3. Input Variations

| Case | Outcome to understand |
| --- | --- |
| Empty List | Empty successful result |
| Collection is null | Argument contract violation |
| List containing one null element | Element contract violation; do not infer commit status from error alone |
| `List.of` with a null element | Error may occur immediately when creating the List |
| Same instance appearing twice | Two input elements do not mean two new records |
| Two instances with the same ID | Requires conflict rules and store mechanism; do not assume the later object wins |
| HashSet | Check element count after equals/hashCode before calling saveAll |
| Single-pass Iterable | Do not rely on the assumption that the implementation iterates only once |

### 14.4. Observing Results in JPA

If the environment is JPA, you can test a detached object to observe the difference between the input instance and the returned instance when the save path uses `merge`.

The goal is to see that sharing an identifier does not mean sharing a Java reference. Do not write business logic that requires the two references to be identical.

Inspect logs with a batch that both creates and updates to distinguish:

- Number of input elements.
- Number of returned elements.
- Number of distinct entities or records.
- Actual number of inserts, updates, and extra queries.

These four numbers answer different questions and do not have to match.

## 15. Self-Check Questions

**Does `saveAll` require the input to be a `List`?**

No. The contract accepts `Iterable`. `List`, `Set`, and suitable `Iterable` sources can all be passed, but you must consider nullity, finiteness, and traversability.

**Can you discard the result and always keep using the original collection?**

You should not assume that. Returned objects can be different instances from the originals and carry state needed after saving.

**Does a result with three elements mean three records were inserted?**

No. It expresses the number of result elements from a successful call, not an insert count report.

**If the result is a `List`, can you match by index?**

Only when the specific contract provides the required guarantee. Do not infer that guarantee merely from having type `List`.

**Does `saveAll` guarantee a single physical write or an atomic transaction?**

Not from the Commons contract alone. You must check the store, implementation, provider/driver, and transaction configuration.

**If an error occurs, can you assume everything rolled back?**

Do not jump to that conclusion. You must verify the transaction boundary, store capabilities, and actual commit state.

## 16. Takeaways for Applying Shared CRUD

Treat the input collection as the source of objects to save, and treat the returned result as the source of objects to process under the post-save contract.

Validate that the input is finite and non-null, keep generic relationships accurate, use a stable key when results need pairing, and verify mapping, batching, and transactions for your chosen store.

Using it this way keeps `saveAll` in its proper role within Spring Data Commons: a contract for saving multiple objects, with concrete execution handled by the corresponding data-access layers.
