# Trade-offs Between Allocation, Copying, and Ease of Reasoning

## Learning Objectives

After this lesson, you will be able to:

- Explain why immutable data is usually easier to reason about yet can increase allocation and copying costs.
- Distinguish the costs of **object creation**, **reference copying**, **actual data copying**, and **maintaining multiple versions**.
- Choose among in-place mutation, creating copies, building temporarily then publishing, copy-on-write, and immutable data structures with structural sharing.
- Define data ownership boundaries so mutable memory can still be used internally while keeping output contracts stable.
- Relate immutability choices to memory locality, batch processing, ECS, and SIMD; plan appropriate performance measurements.

This lesson belongs to the **Immutability** section of **DATA_ORIENTED_PROGRAMMING**. Data-oriented programming aims for clear representation contracts, limiting hard-to-control mutable state, and separating processing from the data model. However, data clarity must be weighed against memory layout and execution cost. Therefore, the practical question is usually **at which boundaries is immutable data needed, at what times, and at what cost?**

Code snippets use Java 17 and familiar structures. These illustrate semantics and cost trends; concrete performance numbers must be measured on the target environment and actual workload.

## 1. One Problem with Two Sides

Imagine a billing service receiving a list of order lines, computing totals, and generating an invoice. If the list can be modified by another part of the program during calculation, results can diverge between two reads. If the service creates an unmodifiable copy before calculating, computation works against a more stable state.

However, if an order has 100,000 lines and the program makes a copy **after adding each line**, the cost will differ dramatically from building 100,000 lines in a private buffer and capturing the state **once**.

Two goals must be achieved simultaneously:

1. **Ease of reasoning:** identical inputs lead to identical outputs, reads do not unexpectedly see changing data, and write permissions and data lifetimes are clearly defined.
2. **Resource efficiency:** avoiding unnecessary allocations, excessive byte copying, garbage collector pressure, and poor-locality memory access.

These two goals are not mutually exclusive. Good design finds a sensible boundary between a data region that can change while owned by a single place and a locked state shared for others to read.

## 2. Foundational Terminology

### 2.1. What is allocation?

**Memory allocation** is requesting a region of memory to hold an object, array, or data structure. For example, creating a new **ArrayList** typically results in a list object and may require a backing array to store references to elements.

~~~java
List<String> first = new ArrayList<>();
List<String> second = new ArrayList<>(first);
~~~

The **second** variable is a structurally independent list. However, allocating a new list does not mean the element objects inside are also new.

Allocation cost depends on the number of allocations, size, object lifetime, and memory manager. Some memory managers allocate small objects very quickly; therefore, you cannot conclude every allocation is slow merely because it creates an object.

### 2.2. Copying has multiple levels

A **shallow copy** of a list containing objects usually creates a new container structure while keeping references to the old element objects.

~~~java
StringBuilder label = new StringBuilder("New");
List<StringBuilder> source = new ArrayList<>(List.of(label));
List<StringBuilder> shallowCopy = new ArrayList<>(source);

source.add(new StringBuilder("Other"));
label.append(" updated");

System.out.println(shallowCopy.size());   // 1
System.out.println(shallowCopy.get(0));   // New updated
~~~

The result shows:

- Adding an element to **source** does not increase the size of **shallowCopy**.
- Modifying **label** still affects the content observed through **shallowCopy** because both hold the same reference.

A **deep copy** also creates independent copies for nested objects according to a specific policy. The cost can be much higher, and not every kind of object has a useful notion of deep copying.

### 2.3. Immutability does not mean zero allocation

An immutable value does not allow its observable state to change after creation. An "update" operation typically creates a **new value** rather than mutating the old value.

~~~java
record Point(double x, double y) {}

Point before = new Point(2, 3);
Point after = new Point(before.x() + 1, before.y());

System.out.println(before); // Point[x=2.0, y=3.0]
System.out.println(after);  // Point[x=3.0, y=3.0]
~~~

In the example, the logic is clear: **before** keeps the old coordinates, and **after** has the new coordinates. However, the program now has an additional **Point** value. A compiler or virtual machine may optimize away some allocations when appropriate; source code should not depend on assuming every new value necessarily gets its own separate heap object.

### 2.4. Immutability does not mean copying

Two techniques are frequently confused:

- **Unmodifiable view:** disallows edits through the wrapped reference yet can still reflect changes to the source collection.
- **Immutable snapshot:** captures the collection structure at snapshot time and disallows structural edits to the result.

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("C");
System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

**List.copyOf** creates an unmodifiable collection with semantics that preserve the element set and order at call time, yet it is still usually a shallow copy with respect to elements. In addition, the API may reuse a suitable input collection rather than forcibly creating a new physical copy.

## 3. Why Does Immutable Data Make Reasoning Easier?

### 3.1. Reducing mutations through other references

When two places hold references to the same mutable object, one place can affect the other. Multiple references pointing to the same object is called **aliasing**.

~~~java
List<Integer> shared = new ArrayList<>(List.of(1, 2));
List<Integer> observed = shared;

int countBefore = observed.size(); // 2
shared.add(3);
int countAfter = observed.size();  // 3
~~~

A function passed only **observed** may not know that another place holds **shared**. When data can change outside the function's scope, understanding the result requires also inspecting who has write access and when writes happen.

If the function receives a snapshot with an immutable structure and immutable elements as well, the scope of reasoning narrows: input data stays unchanged throughout the computation.

### 3.2. Separating data from processing

A pure function computing from stable-valued inputs and returning a result without mutating shared state is easier to test.

~~~java
record Line(String sku, int quantity, long unitPriceVnd) {}

static long totalVnd(List<Line> lines) {
    long total = 0;
    for (Line line : lines) {
        total += line.quantity() * line.unitPriceVnd();
    }
    return total;
}
~~~

If **lines** does not change during the call and each **Line** is genuinely immutable, the function is easy to test, easy to rerun on the same data, and easy to compose in other processing steps. A real system needs additional validation of quantities, unit prices, and overflow policy, but that is separate from who is allowed to mutate data.

The **totalVnd** function does not need to know whether the list came from JSON, a database, a cache, or an event snapshot. This is one advantage of a data-oriented approach: data contracts can be validated beforehand, while processing focuses purely on data transformation.

### 3.3. Benefits for testing, versioning, and concurrency

A stable snapshot can be:

- Passed into tests to reproduce a calculation.
- Retained as input for a report or audit step.
- Compared with a new version to detect changes.
- Shared across multiple read-only threads when its components meet concurrency requirements and are safely published.

However, immutability **does not automatically** make every program thread-safe. Capturing from a concurrently modified source may require locks or versioning; nested elements that remain mutable can still cause race conditions.

## 4. Cost Model: Do Not Count Only Objects

To analyze trade-offs, look at at least four quantities:

| Component | Question to ask | Common impact |
|---|---|---|
| Allocation count | How many objects/arrays are created per update? | Allocation cost, heap management, GC |
| Data copied | How many elements/bytes are copied per update? | CPU time, memory bandwidth |
| Retained memory | How many versions stay live simultaneously? | Heap capacity, garbage collection latency |
| Access pattern | Sequential scan or traversing many nodes/pointers? | Cache misses, locality, vectorization |

A qualitative model is:

**Total cost ≈ allocation + data copying + memory access + lifecycle management + change coordination.**

This is not an exact timing formula. It is a reminder that optimizing object count alone or copy count alone can miss the remaining costs.

### 4.1. Allocation and copying are two different operations

Creating one small object can require fewer operations than copying a long array. Conversely, copying a contiguous sequence can be well-optimized by libraries or the CPU, whereas allocating and linking many small nodes adds overhead and scatters data.

Therefore, replacing array copying with many immutable nodes is not guaranteed to be faster. Consider both the cost of each update **and** the cost of subsequent reads or scans.

### 4.2. Cost by element count and update count

Suppose a list has **n** elements:

- Appending once to an **ArrayList** can have amortized **O(1)** cost while capacity remains; resizing the backing array may require copying many elements.
- Copying the whole list to create a new version typically requires **O(n)** work and proportional new space.
- Performing **k** updates, each copying an entire list of size **n**, typically costs **O(k × n)** work for copying alone.
- If a list starts empty and elements are added one by one while copying the entire list after each addition, total copied references grow as **1 + 2 + ... + (n − 1)**, i.e. **O(n²)**.

These notations express growth trends. Actual cost also depends on element type, structure reuse capability, available memory, and library implementation.

### 4.3. Data lifetime matters too

If each version lives only briefly, the program can generate many temporary objects and put pressure on GC. If the system retains thousands of versions to support undo, audit, or concurrent reads, memory consumption can rise because those versions stay referenced.

Two programs creating the exact same number of snapshots can have very different memory behavior if one frees them quickly while the other keeps them alive long-term.

## 5. Example: Immutable Update After Every Step vs. Building Once

### 5.1. Easy to read, yet copies far too much

Suppose we need to build a list of 10,000 event IDs. The code below creates a new list on every loop iteration:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> eventIds = List.of();

for (int id = 0; id < 10_000; id++) {
    List<Integer> next = new ArrayList<>(eventIds);
    next.add(id);
    eventIds = List.copyOf(next);
}

System.out.println(eventIds.size()); // 10000
~~~

On each iteration, **new ArrayList<>(eventIds)** copies existing references. Then **List.copyOf(next)** also produces an unmodifiable result; given an **ArrayList** input, it may require additional copying work. Total work grows quadratically with the number of events, while many intermediate objects appear.

This style has an advantage: **eventIds** always points to an unmodifiable version after every step. Yet if the program only needs the final result, capturing every intermediate version is work that delivers no business value.

### 5.2. Build in an exclusively owned region, then capture once

~~~java
List<Integer> builder = new ArrayList<>();

for (int id = 0; id < 10_000; id++) {
    builder.add(id);
}

List<Integer> eventIds = List.copyOf(builder);

builder.clear();
System.out.println(eventIds.size()); // 10000
~~~

In this example:

- **builder** is modified only during the data construction phase and is never exposed outside.
- Appending to a dynamic array has low amortized average cost; total construction is typically **O(n)**.
- **List.copyOf** captures the structure at the publication boundary, also typically costing **O(n)**.
- Even though **builder** is cleared afterward, the snapshot still contains all 10,000 elements.

Because **Integer** has no mutable internal state, a shallow copy of these elements suits the example's requirements. For mutable element types, the required level of immutability must still be addressed.

**Principle:** Allowing local mutation during a construction phase does not forfeit the benefits of an immutable API, provided ownership is clear and no mutable references leak across the publication boundary.

### 5.3. When is a version after every update still needed?

If every event must produce a separately storable state to support rollback, a single-capture solution does not meet the requirement. In that case, consider:

- Immutable data structures with **structural sharing** across versions.
- An event log plus periodic snapshots to reconstruct needed states.
- Batch copying or per-changed-region copying, if the contract allows.

Do not discard intermediate versions solely to reduce allocations when they are a genuine business requirement.

## 6. Defensive Copying at Object Boundaries

An effective use of immutability is capturing data when it **crosses an ownership boundary**: external input is validated, normalized, and handed to internal computation.

~~~java
import java.util.ArrayList;
import java.util.List;

record Line(String sku, int quantity, long unitPriceVnd) {
    Line {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid quantity or unit price");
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

List<Line> draft = new ArrayList<>();
draft.add(new Line("KB-01", 2, 450_000));

Order issued = new Order("ORDER-01", draft);
draft.clear();

System.out.println(issued.lines().size()); // 1
~~~

**Order** has a stable structure because the constructor performs defensive copying. The creator of **draft** can continue modifying the original list without altering the structure of **issued.lines()**. The **Line** elements in the example consist of primitives and immutable strings, so there is no child data mutable by normal means.

Points to distinguish:

1. **final** or **record** by itself does not make all nested structures immutable; the **List.copyOf** step is essential.
2. **List.copyOf** copies only the collection structure. If **Line** contains a mutable list or object, that level must be handled too.
3. There may be a one-time copy cost at the order creation boundary, in exchange for downstream processing functions reading a more trustworthy contract.

Do not blindly copy in **every** function. If multiple internal functions all receive an already-locked **Order**, they can pass that same instance rather than making a copy at every step.

## 7. Three State Management Strategies and Typical Costs

| Strategy | Visible contract | Notable cost | What to watch out for |
|---|---|---|---|
| In-place mutation inside a private ownership region | One object evolves in a controlled way | Low copying, can reuse memory | Alias leaks, synchronization, and publication timing |
| Full copy on update | Each version has its own structure | Usually O(n) for one update on n elements | Allocations, memory bandwidth, and GC under frequent updates |
| Immutable structural sharing | Old versions remain intact, most nodes are reused | Creates only new nodes along the update path | Extra nodes/pointers, potentially less local access depending on structure |

These models can be combined. A pipeline can process a data block with a mutable buffer, publish a snapshot at batch end, and retain certain long-lived versions using an immutable structure with structural sharing.

### 7.1. What is structural sharing?

In certain persistent immutable data structures, an update creates a new path of nodes while unchanged branches are reused:

~~~text
Version V1:
          [root A]
          /      \
    [branch L] [branch R]

Version V2 (changing only part of branch R):
          [root B]
          /      \
    [branch L] [branch R']
                       \
                     [new leaf]

Branch L is shared by V1 and V2 because its contents did not change.
~~~

The safety condition is that shared nodes must genuinely not be modified after publication. Depending on structures such as balanced trees or tries, an update can allocate a number of nodes growing with depth (often around **O(log n)**) instead of copying every element.

In return, each element may need extra metadata or links, and access may have to traverse multiple nodes. For linear scans over a large numeric dataset, contiguous arrays can be more favorable for cache and SIMD capability.

### 7.2. Copy-on-write for read-heavy, write-rare workloads

**Copy-on-write (COW)** defers or limits copying until a write occurs. In Java, **CopyOnWriteArrayList** creates a copy of the backing array on modification and provides an iterator based on a snapshot of the array at iterator creation time.

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();

listeners.add("email");
listeners.add("audit");

for (String listener : listeners) {
    System.out.println(listener);
}
~~~

This structure suits small or medium lists with very frequent iterations and infrequent updates, such as lists of callbacks or listeners. It is **not** an immutable list: **add** and **remove** calls are still supported, though each write typically copies the backing array.

If used for millions of elements updated continuously, write cost can become excessive. COW helps by matching copy policy to the read/write pattern, not because "copy" is always cheap.

### 7.3. Event log and periodic snapshots

Another approach is storing the sequence of accepted events and reconstructing current state by folding (fold/reduce). Periodic snapshots can be stored to avoid replaying the entire history on every read.

The advantage is a clear, auditable, replayable history of changes. The trade-off is log storage cost, state-reconstruction time, and version contract complexity. Events also need stable schemas and deterministic application rules.

## 8. Do Not Confuse Copy Cost with Memory Access Cost

A program performing heavy computation over data is often governed not only by arithmetic operations, but also by how data is brought into CPU caches.

### 8.1. Array of Structures and Structure of Arrays

Consider a simulation system with millions of entities, each having **x**, **y**, **vx**, **vy**.

- **AoS (Array of Structures):** stores a sequence of entity records.
- **SoA (Structure of Arrays):** stores separate **x[]**, **y[]**, **vx[]**, **vy[]** arrays.

If a system updates only **x** using **vx**, SoA with contiguous numeric arrays can allow sequential access to needed data, avoid loading unused fields, and facilitate vectorization.

~~~java
float[] x = {1.0f, 2.0f, 3.0f};
float[] vx = {0.5f, 0.0f, -0.5f};
float deltaTime = 2.0f;

for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * deltaTime;
}
~~~

In this example, updating **x[i]** in place does not contradict Data-Oriented Programming if array **x** is owned by the update phase, is not read concurrently in violation of the contract, and results are published at a clear point.

If all arrays were copied on every single-element update, copy cost could erase the benefits of contiguous memory layout. Instead, a dedicated buffer can be maintained for a phase, then read access transferred or a version published upon completion.

### 8.2. Double buffering and phase-handoff rules

In **double buffering**, one buffer is the read source and the other is the write destination:

~~~text
Phase k:
  readBuffer  = A (stabilized for read phase)
  writeBuffer = B (permitted for writes in this phase)
  System reads A, computes results, and writes to B.

Phase boundary:
  Confirm writes are complete.
  Publish B for the next read phase.
  Reuse A only when no readers still need A.
~~~

This pattern often appears in simulation, signal processing, or frame-based pipelines. It avoids requiring copying **all** state whenever one element changes, while requiring careful management of ownership and lifecycles of both buffers. Simply swapping two variables is not enough to ensure safety if threads are still using the old buffer.

### 8.3. Connection to ECS, batch processing, and SIMD

In **Entity-Component-System (ECS)**, component data can be organized so each system processes only the exact group of components it needs. Separating data and processing helps establish read/write boundaries between systems, reducing dependence on complex object state.

**Batch processing** groups multiple elements of the same type into a single processing pass. **SIMD (Single Instruction, Multiple Data)** can perform the same operation across multiple numeric elements in one instruction when data, libraries, compiler, and hardware support it.

An immutable layer at the external API and mutable numeric buffers internally do not conflict:

- **External API:** describes data versions, fields, and invariants; disallows arbitrary edits.
- **Internal processing kernel:** owns arrays and performs batch updates under clear phase rules.
- **Publication boundary:** emits stable results for downstream components.

Do not assume immutable data is automatically cache-friendly, or that merely using SoA causes code to vectorize automatically. Locality and SIMD are properties of physical layout and processing methods, and must be measured and verified separately.

## 9. Some Hidden Costs When Choosing Immutability

### 9.1. Peak memory when multiple versions coexist

A new snapshot can coexist with an old snapshot while readers have not finished yet. With large data, keeping multiple full copies can substantially increase live memory and GC pressure.

Conversely, node-sharing structures can save memory for unchanged parts, yet retained old versions can keep alive nodes that the new version no longer uses. Both **version count** and **version lifetimes** must be evaluated.

### 9.2. Object allocation and garbage collection pressure

Many short-lived small values can be optimized by the runtime, yet transformation pipelines producing large numbers of objects/arrays can trigger frequent GC or high latency. If stable latency is the goal, inspect the response-time distribution, not just operations per second.

### 9.3. Deep copying can be very expensive and not always needed

If records contain only strings, integers, and other immutable types, copying references is usually sufficient for logical stability. Deep-copying every level of an object graph both consumes extra memory and may be unsuitable for resources like sockets, files, or shared state managers.

Designing the data domain with immutable value types usually yields clearer contracts than repeatedly running deep-copy functions over arbitrary object structures.

### 9.4. Consistency risks when capturing from a mutating source

**List.copyOf** is not a tool that automatically takes a consistent snapshot while another thread mutates the source concurrently. Version locking, locks, or ownership rules are needed before capturing.

Even a structurally immutable snapshot must be **safely published** across threads. Nested objects that remain mutable can still mutate unexpectedly. Contracts must cover publication and internal mutation permissions.

### 9.5. Creating many intermediate collections in a pipeline

A chain of transformations can allocate multiple intermediate lists:

~~~java
List<Integer> input = List.of(1, 2, 3, 4, 5);

List<Integer> doubled = input.stream()
    .map(value -> value * 2)
    .toList();

List<Integer> selected = doubled.stream()
    .filter(value -> value >= 6)
    .toList();
~~~

Here there are two result lists. If only the final result is needed, steps can be fused to avoid materializing the intermediate list:

~~~java
List<Integer> selected = input.stream()
    .map(value -> value * 2)
    .filter(value -> value >= 6)
    .toList();
~~~

In Java 17, **Stream.toList()** returns an unmodifiable list, with no guarantee on all physical allocation details. Fusing pipelines usually reduces observable intermediate structures in code; actual performance must still be measured. In high-performance primitive data loops, primitive arrays and direct operations can exhibit different memory characteristics compared to **List<Integer>** holding boxed elements.

## 10. Choosing a Strategy by Workload

| Scenario | Reasonable starting choice | Why |
|---|---|---|
| Small configuration, rarely changes | Immutable values or snapshots | Readable, low aliasing risk, small copy cost |
| Load a large batch then read-only | Exclusively owned builder, single snapshot | Avoids copying on every element addition |
| Rare updates, heavy reads and scans | COW or snapshots published per change | Readers get stable state; write cost acceptable if rare |
| Need undo and retaining many versions | Persistent data structure or event log + snapshots | Reuses unchanged parts or recovers from history |
| Continuous updates to millions of elements | Privately owned arrays, batch processing, phase boundaries | Reduces copying and optimizes locality |
| Multiple threads reading together | Safely published immutable snapshots | Reduces locking needs during read-only phases |

The table above is a starting point, not a rigid rule. An application may need to combine multiple strategies at different layers.

### 10.1. Questions to ask before deciding

1. **How often is data updated relative to how often it is read?** High update frequency makes copy-on-write less attractive.
2. **How much data changes per update?** Changing one field in a small record differs from modifying one element in a huge array.
3. **Do old versions need to be retained?** If so, memory cost and structural sharing matter greatly.
4. **How many places hold references together?** If data has one clear owner and is not exposed, local mutation can be safe.
5. **Can execution be split into read/write phases?** Phase boundaries create opportunities to lock state or transfer ownership.
6. **Are operations mostly lookups, random updates, or sequential scans?** Trees, hash maps, and contiguous arrays have different characteristics.
7. **Are peak latency and heap capacity constrained?** These metrics can matter more than average throughput.

### 10.2. How to measure an approach

When considering optimization, define a representative scenario:

- Input scale and read/update counts.
- Element size and nesting depth.
- Number of simultaneously retained versions and their lifetimes.
- Throughput, mean latency, and high-percentile latency (e.g. p95/p99).
- Bytes allocated, GC counts, peak heap size, and CPU time.

In Java, use appropriate measurement tools such as JMH for microbenchmarks, and profilers plus GC/heap metrics for integration workloads. Run enough warmup iterations for JIT to kick in, prevent the optimizer from eliminating the measured work, and compare on the same dataset. In particular, measure both **write cost** and **post-write read cost**, because reducing update allocations can slow down later scans.

## 11. Pitfalls to Avoid

### Copying at every layer because it feels "safer"

Once a snapshot already has an appropriate immutability contract, internal functions can reuse that exact version. Copying at every layer easily creates redundant work without increasing necessary guarantees.

### Wrapping only with an unmodifiable view and calling it a snapshot

A view can still see changes from the source. When a feature requires history or point-in-time reporting, use a snapshot and handle nested element state appropriately.

### Keeping references to mutable objects inside a copy

An unmodifiable collection protects only the outer structure. A **List<StringBuilder>** can still observe mutations on each **StringBuilder**.

### Optimizing with in-place mutation without defining ownership

In-place updates can allocate less, yet if multiple modules mutate data together, testing, synchronization, and debugging costs can outweigh the savings. Define who can write, when writes happen, and when state is published.

### Measuring only allocation counts

Fewer objects do not always mean faster. Pointer-heavy layouts can cause cache misses; copying a contiguous array can be cheaper than a chain of scattered accesses.

### Switching to a persistent collection thinking it automatically optimizes SIMD

Structural sharing helps keep multiple versions yet can add depth and pointers. For numeric computations over large datasets, homogeneous arrays are usually worth considering. These are two different optimization goals.

## 12. Practice Exercises

### Exercise 1. Compute the cost trend

A program starts with an empty list and adds **n** elements one by one. After each addition, it copies the entire list to create an unmodifiable version. Determine the growth order of total copied references. If only the final version is needed, how would you revise the design?

**Hint:** Total work is proportional to **1 + 2 + ... + (n − 1) = O(n²)**. Build in a privately owned list and capture once, typically reducing the whole process to **O(n)**.

### Exercise 2. Find the leaked alias

~~~java
record Catalog(List<StringBuilder> labels) {}

List<StringBuilder> input = new ArrayList<>();
input.add(new StringBuilder("A"));
Catalog catalog = new Catalog(List.copyOf(input));

input.get(0).append(" new");
~~~

After the last operation, does the value observed from **catalog.labels().get(0)** change? Why? Propose an element type or conversion to keep catalog labels stable.

**Hint:** Yes, because **List.copyOf** does not copy **StringBuilder**. Convert each label into an immutable **String** before creating the snapshot:

~~~java
List<String> stableLabels = input.stream()
    .map(StringBuilder::toString)
    .toList();
~~~

### Exercise 3. Choose strategies for two systems

System A maintains a list of a few dozen listeners, invoked thousands of times per second yet only added/removed a few times per day. System B processes positions of two million entities every frame while also providing completed state to a rendering thread.

Explain why using the same full-copy-after-every-edit strategy is unreasonable for both A and B.

**Hint:** A can suit copy-on-write because writes are very rare and reads are heavy. B should consider phased data arrays, ownership management, and double buffering or frame-boundary snapshots. Evaluate memory limits and synchronization with the rendering thread.

### Exercise 4. Design an invoicing API

A function accepts a mutable list of order lines, calculates totals, and persists the result. Design the input boundary so the function always computes on a stable version. Describe when a structural copy suffices and when nested elements must be copied/normalized.

**Hint:** Validate inputs, construct order-line records containing only immutable values, capture the list at the boundary, and pass locked data to a pure calculation function. If the source is updated concurrently, create the snapshot under appropriate synchronization.

### Exercise 5. Choose metrics

A team replaces a mutable list with an immutable structure using structural sharing. Bytes allocated per update drop, yet report generation time increases. Propose measurements and a plausible hypothesis.

**Hint:** Also measure traversal time, cache misses if tools support it, allocation counts, live retained memory, and GC. A hypothesis could be that traversing many scattered nodes makes sequential scans less efficient than a contiguous array.

## Summary

**Immutability narrows the scope of reasoning**, curbs aliasing effects, and clarifies data publication boundaries. **Allocation and copying** are costs paid in certain implementations, yet those costs depend heavily on element count, update frequency, version lifetimes, and physical data layout.

A data-oriented design usually achieves balance by **allowing controlled mutation inside a privately owned region, locking versions at necessary boundaries, and keeping processing grounded in clear data contracts**. When many versions must be stored, consider structural sharing; when processing large quantities, consider contiguous arrays, batch processing, ECS, and SIMD. Final decisions should rest on correctness requirements and measurements under real workloads.
