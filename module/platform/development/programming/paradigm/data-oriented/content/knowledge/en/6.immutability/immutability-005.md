# How Do Unmodifiable Collections Differ from Immutable Snapshots?

## Learning Objectives

After this lesson, you will be able to:

- Distinguish an **unmodifiable collection** from an **immutable snapshot** by whether changes to the source data can be observed.
- Explain why a collection that disallows calling mutating operations can still change its contents over time.
- Recognize the difference between **structural unmodifiability of a collection** and **immutability of the elements inside it**.
- Use Java APIs such as **Collections.unmodifiableList**, **List.copyOf**, and **List.of** with accurate semantics.
- Choose ways to protect data at function or module boundaries to reduce mutable state, separate data from processing, and weigh memory costs.

This lesson uses Java 17 and above for illustration because Java's collection APIs make this distinction clear. The principles of ownership, aliasing, snapshots, and shallow copying apply to many other languages as well.

## 1. Scenario: Both "Disallow Editing," Yet the Data Still Changes

Suppose a service maintains a list of product names and provides that list for other components to read. We want recipients not to add, delete, or modify the list directly. There are two different expectations:

1. **Read only the current data:** the recipient sees the list always reflecting the latest state updated by the service, but cannot update it through its own reference.
2. **Preserve the data at a point in time:** the recipient sees the list as it was when provided, even if the service later changes the source list.

The first expectation is usually met by an **unmodifiable view**. The second expectation requires a **snapshot** whose structure cannot be modified through the returned reference.

Both options may reject add or remove operations, yet differ on something more important: **whether that same reference can observe changing contents later on**.

### The decisive example

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.set(0, "C");
source.add("D");

System.out.println(view);     // [C, B, D]
System.out.println(snapshot); // [A, B]

// Both calls below throw UnsupportedOperationException:
// view.add("E");
// snapshot.add("E");
~~~

The key takeaway: **having mutating method calls blocked on both lists is not enough to conclude the data is immutable**. The **view** list still exposes changes from **source**; the **snapshot** list preserves the set of elements and order at the moment the copy was taken.

## 2. Three Concepts to Separate Clearly

### 2.1. Unmodifiable collection: restricting operations through one access path

An unmodifiable collection rejects mutating operations through its own API, such as adding, removing, replacing elements, or clearing everything. In Java, these operations typically throw **UnsupportedOperationException**.

If it is a **view**, it merely wraps a backing collection. The backing collection can continue to be modified through another reference. When that happens, the view reflects those changes.

~~~java
List<Integer> numbers = new ArrayList<>(List.of(10, 20));
List<Integer> readOnlyView = Collections.unmodifiableList(numbers);

numbers.set(0, 99);

System.out.println(readOnlyView.get(0)); // 99
~~~

The wrapper protects **operation permissions through the view reference**, not locking the underlying collection. If the caller or another part of the system still holds **numbers**, the view's contents are not guaranteed to remain unchanged.

### 2.2. Immutable snapshot: preserving structure at capture time

In the context of this lesson, an **immutable snapshot** is a collection that:

- Captures the elements and order (for a list) at the time the copy is created.
- Does not allow the recipient to modify the structure of the result.
- Does not reflect structural changes made later to the source collection.

Java provides **List.copyOf**, **Set.copyOf**, and **Map.copyOf** to create unmodifiable collections from input contents. For example:

~~~java
List<String> names = new ArrayList<>(List.of("Lan", "Minh"));
List<String> saved = List.copyOf(names);

names.clear();
System.out.println(saved); // [Lan, Minh]
~~~

At the **list structure** level, the contents of **saved** are stable. However, note: the API does not necessarily allocate a new object in every case. For example, when the input is already an appropriate unmodifiable collection, reusing the structure can be valid. What we rely on is **snapshot semantics**, not a promise of a new memory address.

### 2.3. Deep immutability: nested elements also do not change

A list copy usually only copies **the structure holding references to elements**. It does not automatically create independent copies of each element object.

~~~java
List<StringBuilder> source = new ArrayList<>();
source.add(new StringBuilder("new"));

List<StringBuilder> snapshot = List.copyOf(source);

source.get(0).append(" updated");
System.out.println(snapshot.get(0)); // new updated
~~~

Nobody modified the structure of **snapshot**; the **StringBuilder** object referenced by both lists changed.

Therefore, we must distinguish:

- **Unmodifiable:** cannot modify the collection through the provided reference.
- **Structurally immutable copy:** cannot modify the returned collection, and later edits to the source do not change its element set or order.
- **Immutability of the entire data graph:** the collection and all data observable from its elements also stay unchanged; this requires immutable elements or an appropriate copying and encapsulation strategy.

In technical literature, the word "immutable" is sometimes used to mean structural immutability and sometimes deep immutability. State the level of guarantee explicitly rather than relying on the label alone.

## 3. Direct Comparison

| Criterion | Unmodifiable view | Structurally immutable copy |
|---|---|---|
| Can mutating calls be made directly via the result? | No | No |
| If the source collection changes later, does the result change? | Possibly, because it shares the backing collection | No, for the captured structure |
| Does it share references to elements? | Usually yes | Usually yes |
| Does it automatically make inner elements immutable? | No | No |
| Typical purpose | Provide a read-only window over live data | Pass fixed state to another processing step |
| Initial creation cost | Usually very small because it creates a wrapper | Usually proportional to the number of elements to copy |
| Primary risk | External changes alter observable results | Shallow copy leaves elements mutable; costs memory and time |

The costs listed above are typical tendencies, not guaranteed complexities for every library or every input. **List.copyOf** can reuse the input collection when allowed, while collections with special structures may have different costs.

One way to visualize the reference relationships:

~~~text
Initially:
  source -----> [ A | B ] <----- unmodifiable view
                      |
  snapshot --> [ A | B ]       (semantically separate structure)

After source adds C:
  source -----> [ A | B | C ] <----- unmodifiable view

  snapshot --> [ A | B ]       (does not receive C)

Note: A and B may still be the same objects referenced by both sides.
~~~

## 4. Why Is "Read-Only" Not Enough to Guarantee Immutability?

In programming, **aliases** are different references pointing to the same object. Side effects arise when one place modifies the object while another place is still reading it.

Suppose a function receives a view and performs two calculations:

~~~java
List<Integer> shared = new ArrayList<>(List.of(1, 2, 3));
List<Integer> view = Collections.unmodifiableList(shared);

int sizeBefore = view.size(); // 3
shared.add(4);
int sizeAfter = view.size();  // 4
~~~

The fact that **view** does not allow calling **add** does not mean every read of **view** within the same processing sequence will see the same state. Fundamentally, the view and the source observe the same mutating structure.

In concurrent execution flows, the problem is even harder: simply wrapping with **Collections.unmodifiableList** does not provide synchronization, consistency during a single iteration, or thread safety. Another thread can mutate the source while the current thread reads, leading to inconsistent results or exceptions during iteration, depending on the structure and access pattern.

**DOP** aims for explicit data representation and contracts, reducing uncontrolled mutable state and separating processing from the data model. A stable snapshot usually makes computation functions operating on the same input version easier to reason about. However, if the business logic genuinely needs to view continuously updated data, a view still has value when the contract clearly states its "live" nature.

## 5. Ways to Create Collections in Java and What Each Means

### 5.1. Collections.unmodifiableList: unmodifiable view

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> liveView = Collections.unmodifiableList(source);

source.add("beta");
System.out.println(liveView); // [alpha, beta]
~~~

**liveView** is a read-only window. Anyone holding a reference to **source** can still alter its contents.

### 5.2. new ArrayList: mutable copy

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> mutableCopy = new ArrayList<>(source);

source.add("beta");
mutableCopy.add("gamma");

System.out.println(source);      // [alpha, beta]
System.out.println(mutableCopy); // [alpha, gamma]
~~~

**mutableCopy** does not reflect later structural changes to **source**, yet it can itself be modified. "Copied" does not mean "immutable."

### 5.3. Collections.unmodifiableList(new ArrayList<>(...)): snapshot via wrapper

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> snapshot =
    Collections.unmodifiableList(new ArrayList<>(source));

source.add("beta");
System.out.println(snapshot); // [alpha]
~~~

This is also a way to create a snapshot that cannot be modified through the returned reference: the new backing list is kept private inside the wrapper. The condition is **not leaking any reference to the backing copy** elsewhere, and elements may still be shared objects.

### 5.4. List.copyOf: snapshot with a concise API

~~~java
List<String> source = new ArrayList<>(List.of("alpha"));
List<String> snapshot = List.copyOf(source);

source.add("beta");
System.out.println(snapshot); // [alpha]
~~~

**List.copyOf** clearly states the intent to produce an unmodifiable result and preserve structure at call time. It is often a concise choice for defensive copying at function boundaries when elements already have appropriate immutability semantics.

### 5.5. List.of: directly creating an unmodifiable collection

~~~java
List<String> statusCodes = List.of("NEW", "READY", "DONE");
~~~

**List.of** creates an unmodifiable collection from the passed values. It is suitable for fixed sets of values determined at creation time, rather than copying a source collection.

The factories **List.of**, **List.copyOf**, **Set.of**, **Set.copyOf**, **Map.of**, and **Map.copyOf** in Java do not allow **null** elements, keys, or values in their respective positions. Some collections wrapped with **Collections.unmodifiableList** can contain **null** if the backing list contains **null**. Therefore, switching APIs can also change the input validation contract.

## 6. Immutable Copies Are Usually Shallow Copies

Suppose a map stores user permissions. The value in the map is itself a mutable list of permissions.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> permissions = new ArrayList<>(List.of("read"));
Map<String, List<String>> source = new HashMap<>();
source.put("u-01", permissions);

Map<String, List<String>> outerCopy = Map.copyOf(source);

permissions.add("write");
System.out.println(outerCopy.get("u-01")); // [read, write]
~~~

**Map.copyOf** preserves the key set and key → value mappings at call time. However, the value for **u-01** still points to the same **permissions** list object; changes to that list are seen by both sides.

If every level in the model is a mutable structure, you must decide which levels need to be copied to uphold the contract. For example, to keep the structures of both the map and the permission lists separate:

~~~java
List<String> permissions = new ArrayList<>(List.of("read"));
Map<String, List<String>> source = new HashMap<>();
source.put("u-01", permissions);

Map<String, List<String>> temporary = new HashMap<>();
source.forEach((userId, rights) ->
    temporary.put(userId, List.copyOf(rights))
);

Map<String, List<String>> snapshot = Map.copyOf(temporary);

permissions.add("write");
System.out.println(snapshot.get("u-01")); // [read]
~~~

This example is safe at the stated levels because both keys and permission elements are **String**, which is immutable. If values are mutable objects, you must also design how to copy or convert those objects.

**Deep copying** does not simply mean calling another copy method. You must determine which parts of the data graph are shared, which are independent, how to handle reference cycles, and how to handle special objects such as connections or system resources. In many systems, choosing immutable element types from the outset is simpler and clearer than arbitrary deep copying.

## 7. Encapsulating Immutability at Data Boundaries

A common situation is passing a mutable list into an object and then returning it to other functions. Marking the field `final` alone does not prevent mutating operations on the list object itself.

### 7.1. A design that still leaks state

~~~java
final class UnsafeOrder {
    private final List<String> skuCodes;

    UnsafeOrder(List<String> skuCodes) {
        this.skuCodes = skuCodes; // retains alias to external list
    }

    List<String> skuCodes() {
        return Collections.unmodifiableList(skuCodes);
    }
}

List<String> input = new ArrayList<>(List.of("KB-01"));
UnsafeOrder order = new UnsafeOrder(input);

input.add("MS-02");
System.out.println(order.skuCodes()); // [KB-01, MS-02]
~~~

Readers of the result cannot call **add** directly, but the creator of the object can still mutate the data through **input**. The order's data contract is therefore not stable.

### 7.2. Capturing data when constructing a record

~~~java
import java.util.ArrayList;
import java.util.List;

record Line(String sku, int quantity, long unitPriceVnd) {
    Line {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid quantity/unit price");
        }
    }
}

record Order(String orderId, List<Line> lines) {
    Order {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        lines = List.copyOf(lines);
    }
}

List<Line> draft = new ArrayList<>(
    List.of(new Line("KB-01", 1, 450_000))
);
Order order = new Order("O-01", draft);

draft.clear();
System.out.println(order.lines().size()); // 1

// order.lines().add(new Line("MS-02", 1, 180_000));
// The call above will throw UnsupportedOperationException.
~~~

The example uses a Java **record** to describe data. In the compact constructor, the assignment **lines = List.copyOf(lines)** normalizes the input before storing it in the record's field. As a result:

- Callers cannot modify the order's lines through the returned list.
- Later structural changes to **draft** do not affect **order**.
- **Line** contains only **String** and primitive integer values, so in this example each line itself has no mutable child state.
- Input validation makes the contract for quantity, unit price, and order ID clearer.

A **record** type does not automatically make nested data immutable. It is the **List.copyOf** step combined with the choice of element type that achieves the desired property in this example.

### 7.3. Updating by creating a new version

When adding an order line is needed, we can build new data and construct a new record:

~~~java
List<Line> revisedLines = new ArrayList<>(order.lines());
revisedLines.add(new Line("MS-02", 1, 180_000));

Order revisedOrder = new Order(order.orderId(), revisedLines);

System.out.println(order.lines().size());        // 1
System.out.println(revisedOrder.lines().size()); // 2
~~~

The **revisedLines** variable is allowed to be modified within the scope of constructing data; when crossing the boundary to create **Order**, the state is captured and encapsulated. This is a pragmatic way to reduce the number of places that can alter shared data while still making data construction convenient.

External processing functions can accept **Order**, read the lines, and return a result without needing to know who else holds the source list or when that list is updated.

## 8. When Should You Choose a View, Snapshot, or Persistent Immutable Structure?

### 8.1. Choose an unmodifiable view when you need live data

For example, a UI component that is only allowed to read a task list owned by a single controller. If the goal is to display the latest changes and update rights belong exclusively to the controller, a view can be suitable.

The contract must clearly state that the result can change over time; consumers must not assume the state read at one moment will match another moment. When accessed by multiple threads, appropriate synchronization is required.

### 8.2. Choose a snapshot when you need stable inputs

For example, a function calculating totals, generating reports, or sending data to a background job needs to work on an explicit version. A snapshot prevents the source list from having items added or removed while the function processes or after the job is scheduled.

A snapshot is only stable for parts of the data that are genuinely immutable. If it contains mutable objects, ownership and element immutability must also be addressed.

### 8.3. Choose an immutable structure with structural sharing when there are many versions

If a program frequently creates new versions of a large dataset, copying the entire list each time can cost time and memory. Persistent data structures can reuse unchanged parts across versions while ensuring old versions stay intact.

This is a different technique from a standard unmodifiable view. Depending on the library and structure type, an update can produce a new version with **structural sharing** instead of copying everything. Evaluate allocation, access, and memory costs on actual workloads; no single structure is always fastest.

## 9. Cost, Memory Locality, and Batch Processing

In Data-Oriented Programming, immutability makes contracts and data transformation flows clear. However, continuous copying also has costs:

- An unmodifiable view is usually very fast to create because it only wraps a reference to the backing collection.
- A snapshot of **n** elements usually must traverse and store **n** references, except where the implementation can reuse the structure.
- Deep copying can require even more allocations, depending on the shape of the data graph.
- Repeatedly creating per-element snapshots inside a large processing loop can put pressure on the allocator and garbage collector.

When processing millions of data samples in batches, creating snapshots only at boundaries requiring consistency can be more sensible than copying on every loop iteration. For high-throughput requirements, it is sometimes necessary to lay out data in contiguous homogeneous arrays instead of many nested objects and lists, to improve locality or support vectorization/SIMD.

The choice of **data mutation permissions** and the choice of **in-memory data layout** are two orthogonal design axes. An unmodifiable list can still contain objects scattered across memory; an array optimized for SIMD can still be updated in a controlled manner during a processing phase. Therefore, immutability by itself should not be mistaken for a performance guarantee.

A useful pattern in batch processing is:

1. Receive and validate input data.
2. Lock in the version or data ownership for the processing phase.
3. Run transformations on data with clear contracts.
4. Publish the result as a new version at an appropriate boundary.

In ECS (Entity-Component-System), systems can read components of one phase and then output updated components for the next phase. Depending on memory and performance requirements, this process can use double buffering, controlled updates, or immutable structures. Designing ownership and mutation timing matters more than merely wrapping a list in an unmodifiable view.

## 10. Common Misconceptions

**Misconception 1: "Collections.unmodifiableList makes data immutable."**

Not necessarily. It blocks mutating operations through the view, but changes to the backing list are still observed through the view.

**Misconception 2: "List.copyOf is a deep copy."**

No. It ensures the resulting collection structure does not change, but usually retains references to the elements. Mutable element objects can still change.

**Misconception 3: "Just declaring a list final is enough."**

**final** prevents reassigning the variable or field; it does not prevent adding or removing elements in the list object that the variable points to.

**Misconception 4: "Using a copy is automatically safe when multiple threads run concurrently."**

Copying from a source being mutated concurrently does not guarantee a consistent snapshot. Synchronization or a version-locking mechanism is required when taking the snapshot. Ensure data publication and element states match the system's memory model and threading contract.

**Misconception 5: "Unmodifiable is always the best performance choice."**

A snapshot can reduce shared-state bugs while increasing copy cost; a view can save memory while making consistency harder to maintain. Choose based on requirements, then measure actual costs.

**Misconception 6: "List.copyOf is just another way to write new ArrayList."**

**new ArrayList<>(source)** creates a new mutable list; **List.copyOf(source)** creates an unmodifiable list. The two options have different contracts with the recipient.

## 11. API Design Checklist

Before returning or storing a collection, answer:

1. Who **owns** the source data and who is allowed to modify it?
2. Does the recipient need a **continuously updated view** or a **point-in-time snapshot**?
3. Can the elements change their internal state?
4. Are there nested objects or aliases that could leak changes?
5. Will the data be accessed concurrently, and how is the snapshot captured consistently?
6. Do the rules for **null**, duplicates, ordering, and keys match the API producing the result?
7. Will collection size and copy frequency significantly impact performance?

A good contract can state explicitly: "Returns an unmodifiable list reflecting updates from the controller" or "Returns an ordered snapshot whose structure does not change after the call; elements are immutable values." These two descriptions lead to very different expectations.

## 12. Self-Check Exercises

### Exercise 1. Predict the output

~~~java
List<Integer> source = new ArrayList<>(List.of(1, 2));
List<Integer> a = Collections.unmodifiableList(source);
List<Integer> b = List.copyOf(source);
List<Integer> c = new ArrayList<>(source);

source.add(3);
c.add(4);
~~~

State the contents of **a**, **b**, and **c**. Which of the three results accepts a direct **add** call?

**Answer:** **a = [1, 2, 3]**, **b = [1, 2]**, **c = [1, 2, 4]**; only **c** accepts **add** directly.

### Exercise 2. Find the cause of unexpected state

A function creates **List.copyOf(customers)** and returns it to the reporting module. Later, the report still sees customer names changing. What do you suspect? Describe a design change that can guarantee stable name data in the report.

**Hint:** **Customer** elements may be mutable shared objects. Consider converting elements into immutable records containing the data needed for the report, or copying the required fields when creating the snapshot.

### Exercise 3. Design a cache contract

A system has a continuously changing list of job statuses. The UI needs to see the latest status; the report-export module must use the status at the moment the export starts. Propose a way to provide data to both components and explain when synchronization is needed.

**Hint:** The UI can read a view or a current-query API; the report needs a consistent snapshot. If the source is updated by multiple threads, you must synchronize or lock a version when reading/capturing.

### Exercise 4. Choose a solution by cost

A calculation runs every frame over many millions of elements. All source data is copied into a new list before every addition. Propose ways to reduce cost while maintaining clear data mutation permissions.

**Hint:** Define read/write phases or use versioned buffers, capturing data only at boundaries where needed; consider homogeneous arrays and measure performance. Avoid changing concurrency policies just to skip a single copy.

## Summary

An **unmodifiable collection** describes operations forbidden through one reference; an **unmodifiable view** can still reflect changes to the source. A **structurally immutable copy** preserves the collection state at capture time and rejects structural edits to the result. Neither concept automatically makes element objects immutable. In data-oriented design, choose based on consistency needs, ownership, update timing, and copy costs; use clear data types and contracts to separate transformations from shared state.
