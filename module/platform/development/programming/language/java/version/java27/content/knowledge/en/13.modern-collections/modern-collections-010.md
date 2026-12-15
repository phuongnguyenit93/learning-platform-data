# Complexity, Capacity, and Practical Collection Selection

In Java 27, choosing the right collection is not simply remembering that `ArrayList` is faster than `LinkedList` or that `HashMap` looks up keys faster than `TreeMap`. A solid choice must align **frequently executed operations**, **data scale**, **ordering guarantees**, **memory usage**, **mutability**, **concurrency model**, and **API contracts**.

This lesson belongs to the **Modern Collections** chapter of the **Java 27 and Related Knowledge** module. Content focuses on current Java SE 27 APIs, including `SequencedCollection` / `SequencedMap`, expected-size map/set factory methods, structurally unmodifiable collections, and concurrent collections. Legacy classes such as `Vector`, `Stack`, or `Hashtable` are not recommended as defaults for new code.

## 1. Understanding complexity before comparing

### 1.1. Big-O describes cost growth

Let `n` be the number of elements currently stored and `k` be the number of elements added, removed, or copied in an operation. Big-O notation indicates how cost grows as scale changes, rather than giving exact millisecond timings.

| Notation | Interpretation | Common Examples |
|---|---|---|
| `O(1)` | Cost does not grow with `n` in the analyzed model | Indexed access in `ArrayList`, `peek` on `PriorityQueue` |
| `O(log n)` | Grows slowly with element count | Key lookup in `TreeMap`, `TreeSet` |
| `O(n)` | Grows linearly with element count | `contains` on a list without a dedicated index |
| `O(n log n)` | Typical for comparison-based sorting | General list sorting by comparator |
| `O(n²)` | Can arise from scanning all data inside an outer loop | Duplicate checking by calling `List.contains` for every input item |

Two operations with the same Big-O can still have vastly different speeds due to memory locality, object allocation, CPU branching, boxing, GC, and the cost of `equals`, `hashCode`, or `Comparator`.

### 1.2. Distinguishing worst-case, expected, and amortized

Three concepts that are easily conflated:

- **Worst-case**: upper bound on cost in the most unfavorable case of an operation.
- **Expected/average under assumptions**: expected cost when a hash function distributes reasonably or inputs satisfy structural assumptions.
- **Amortized**: an individual operation may be costly, yet total cost across a sequence of operations averages out.

For example, appending to `ArrayList.add(e)` is usually cheap. When the backing array is full, a single append must allocate a larger array and copy elements, costing `O(n)`; across a sequence of consecutive appends, the per-add cost is **amortized `O(1)`**, not a worst-case `O(1)` guarantee.

For `HashMap.get(k)` or `put(k,v)`, the accurate phrasing is **expected `O(1)` when hashes distribute well**, not `O(1)` regardless of data and hash functions. Collisions, resizes, and key-handling costs can have a major impact.

### 1.3. Distinguishing single-operation cost from whole-algorithm cost

Suppose you need to check how many elements of list A appear in list B:

~~~java
static <T> long countMatches(List<T> a, List<T> b) {
    return a.stream().filter(b::contains).count();
}
~~~

If `b` is an `ArrayList` of length `m`, each `contains` call can scan `O(m)` elements. With `a` having `n` elements, total cost can reach `O(n × m)`.

If the goal is purely membership checking and the data supports hashing:

~~~java
static <T> long countMatchesFast(List<T> a, List<T> b) {
    Set<T> lookup = new HashSet<>(b);
    return a.stream().filter(lookup::contains).count();
}
~~~

Building the set has expected `O(m)` cost, and checking `n` elements has expected `O(n)` cost. Overall cost is typically `O(n + m)`. In trade-off, the second approach uses `O(m)` extra memory and requires consistent `equals` / `hashCode`.

**Evaluating the overall algorithm** matters more than looking only at a collection's name.

## 2. Quick-reference table of primary collections

The values below represent typical characteristics or documented guarantees of the mentioned implementations. An asterisk `*` denotes expected/amortized cost or assumption-dependent behavior, not an absolute worst-case bound. Costs of comparators, callbacks, element objects, or external synchronization are excluded.

| Collection | Read / Lookup | Insert | Remove | Order | Notes |
|---|---|---|---|---|---|
| `ArrayList<E>` | `get(i) O(1)`; `contains O(n)` | End `O(1)*`; front/middle `O(n)` | End `O(1)`; front/middle `O(n)` | Indexed | Good default for lists |
| `LinkedList<E>` | `get(i) O(n)`; `contains O(n)` | Both ends `O(1)` | Both ends `O(1)`; search `O(n)` | Node position | Node overhead and poor locality |
| `ArrayDeque<E>` | Peek both ends `O(1)*`; search `O(n)` | Both ends `O(1)*` | Both ends `O(1)*` | FIFO/LIFO by API | Suited for single-threaded queues and stacks |
| `HashSet<E>` | `contains O(1)*` | `O(1)*` | `O(1)*` | None guaranteed | Membership checks |
| `LinkedHashSet<E>` | `contains O(1)*` | `O(1)*` | `O(1)*` | Explicit encounter order | Deduplicate while keeping order |
| `TreeSet<E>` | `contains O(log n)` | `O(log n)` | `O(log n)` | Sorted | Range-based lookups |
| `HashMap<K,V>` | `get O(1)*` | `put O(1)*` | `remove O(1)*` | None guaranteed | Key lookup |
| `LinkedHashMap<K,V>` | `get O(1)*` | `put O(1)*` | `remove O(1)*` | Insertion/access order | Map with encounter order |
| `TreeMap<K,V>` | `get O(log n)` | `put O(log n)` | `remove O(log n)` | Sorted by key | `floorKey`, `ceilingKey`, range queries |
| `PriorityQueue<E>` | `peek O(1)`; `contains O(n)` | `offer O(log n)` | `poll O(log n)` | Priority at head | Does not iterate in priority order |
| `EnumSet<E>` | Set ops typically very efficient | Cheap for enum sets | Cheap for enum sets | Enum declaration order | Only for enum elements |
| `EnumMap<K,V>` | Map ops typically very efficient | Cheap for enum keys | Cheap for enum keys | Enum declaration order | Only for enum keys |

Note: `ArrayDeque` uses a resizable array, so head/tail operations are more accurately described as *amortized constant time*. `LinkedList` has `O(1)` at both ends, yet if you must traverse to find a position first, total cost can still be `O(n)`.

This table does not replace API documentation or workload benchmarks. For example, a key with an expensive `hashCode` or comparator changes real-world cost.

## 3. ArrayList: the default List choice in many workloads

### 3.1. Dynamic array with fast random access

`ArrayList` maintains a resizable internal array, suited when:

- Reading elements via `get(index)` frequently.
- Traversing many elements sequentially.
- Appending elements mainly at the end.
- Needing contiguous ordered data without frequent head insertions/removals.

~~~java
List<String> names = new ArrayList<>();
names.add("An");
names.add("Binh");
names.add("Chi");

System.out.println(names.get(1)); // Binh
~~~

`get(i)` and `set(i,e)` cost `O(1)`. Traversing the entire list costs `O(n)` while generally enjoying better locality than linked lists.

### 3.2. Inserting/removing in the middle shifts elements

~~~java
List<Integer> numbers = new ArrayList<>(List.of(10, 20, 30));
numbers.add(0, 5);       // head insert: shifts elements
numbers.remove(1);       // middle remove: shifts remaining elements
~~~

Operations like `add(0, e)`, `remove(0)`, or `add(i, e)` can cost `O(n)` because they must shift many references in the array.

If an application repeatedly removes from the front, do not implement a queue with `ArrayList.remove(0)`: processing `n` elements that way can cost `O(n²)` total. Use `ArrayDeque` and `pollFirst()` instead.

### 3.3. When does LinkedList have an advantage?

`LinkedList` is a doubly linked list. It can add/remove at both ends in `O(1)` and modify nodes through an iterator at an already located position without shifting remaining elements.

However, `get(i)` must walk nodes, typically costing `O(n)`. Each element requires a node object and link references, increasing memory overhead and hurting cache locality.

In modern Java, **never choose LinkedList merely because inserts/removals happen often** unless those operations occur at already-held positions. Consider `ArrayList` for indexed lists and `ArrayDeque` for queues/deques. Choose `LinkedList` only when linked nodes genuinely fit the access pattern and real measurements.

## 4. Size vs. capacity: impact on performance and memory

### 4.1. Size is element count; capacity is reserved space

For `ArrayList`:

- `size()` is the number of elements currently in the list.
- **Capacity** is the size of the internal array holding elements.
- Capacity is always at least `size` and may exceed `size` to reduce reallocations.

~~~java
ArrayList<Integer> values = new ArrayList<>(10_000);
System.out.println(values.size()); // 0
~~~

Creating a list with initial capacity `10_000` **does not** create 10,000 elements. It only allocates storage space; elements must still be added with `add` or similar operations.

This matters when budgeting memory: 10,000 empty lists with overly large initial capacities can consume substantial memory.

### 4.2. Setting capacity when scale is known upfront

~~~java
int expectedCount = 50_000;

ArrayList<String> items = new ArrayList<>(expectedCount);

for (int i = 0; i < expectedCount; i++) {
    items.add("item-" + i);
}
~~~

When an approximate count is known upfront, a sensible initial capacity reduces array allocations and copies. If a list already exists, call `ensureCapacity(minCapacity)` before adding a large batch.

~~~java
ArrayList<String> items = new ArrayList<>();
items.ensureCapacity(30_000);
~~~

Conversely, setting capacity far above actual needs wastes memory. The Java API **promises no specific array growth factor**; never write logic relying on internal assumptions such as "always grows by 1.5x".

### 4.3. Is shrinking capacity always good?

`ArrayList.trimToSize()` requests reducing capacity to the current size. This can help after finishing construction of a large, rarely changing, long-lived list.

~~~java
ArrayList<String> items = new ArrayList<>(100_000);
items.add("one");
items.add("two");

items.trimToSize();
~~~

However, shrinking may require copying the array, and adding more elements later will force re-expansion. Therefore, **never** call `trimToSize` after every single element removal.

`clear()` removes elements logically without promising to shrink capacity down to a minimum. If you need to reclaim memory held by a huge backing array, drop references to the unused collection and create a right-sized new one; GC reclaims objects only once they are no longer reachable.

### 4.4. Distinguishing element object cost from backing array cost

~~~java
List<Integer> boxed = new ArrayList<>();
boxed.add(1000); // boxes int into Integer
~~~

`ArrayList<Integer>` stores **references** to `Integer` objects rather than storing raw primitive `int` bytes like an `int[]`. Beyond the backing array, wrapper objects incur memory and GC overhead. Do not quote a fixed byte count per element, as it depends on JVM, flags, reference size, and runtime optimizations.

If the dataset truly consists of fixed primitives, an `int[]` or `long[]` can be much more memory-efficient. However, primitive arrays lack `List` utilities, so balance API ergonomics against operation costs.

## 5. HashMap, HashSet: fast expected lookup and capacity sizing

### 5.1. HashMap and HashSet serve two distinct purposes

- `HashMap<K,V>` maps keys to values.
- `HashSet<E>` stores unique elements, suited for membership checks and deduplication.

~~~java
Map<String, Integer> frequency = new HashMap<>();
frequency.merge("java", 1, Integer::sum);
frequency.merge("java", 1, Integer::sum);

System.out.println(frequency.get("java")); // 2

Set<String> seen = new HashSet<>();
System.out.println(seen.add("A")); // true
System.out.println(seen.add("A")); // false
~~~

With a well-distributed hash function and appropriate capacity, lookup/insert/remove operations typically achieve expected `O(1)`.

### 5.2. Collisions and the equals/hashCode contract

Two unequal objects can return the same `hashCode()`. This is a **hash collision**, not a Java bug. Hash-based collections must handle keys sharing a hash.

Mandatory rules for keys in `HashMap` and elements in `HashSet`:

- If `a.equals(b)` is `true`, both objects must produce the same `hashCode()`.
- Fields participating in `equals` / `hashCode` should remain stable while the object serves as a key or set element.
- Never rely on iteration order of `HashMap` / `HashSet` because the API guarantees none.

A mutable key can introduce subtle bugs:

~~~java
record UserKey(String country, long id) {
}

Map<UserKey, String> users = new HashMap<>();
UserKey key = new UserKey("VN", 42L);
users.put(key, "An");
~~~

A record with immutable components such as `String` and primitives makes a stable key. If replaced by a mutable object whose `equals`/`hashCode`-relevant content changes, lookups may stop working properly.

### 5.3. Initial capacity and load factor of HashMap

`HashMap` uses bucket capacity and a **load factor**. The default load factor is `0.75`, a common balance between memory and lookup cost. When a threshold related to capacity and load factor is exceeded, the map may resize and redistribute entries.

Points to remember:

- `map.size()` is the number of key-value pairs, not the bucket count.
- Initial capacity is the initial bucket count per the map's implementation, **not** "the exact number of entries you can insert without resizing".
- Too small a capacity causes frequent resizes as many keys are added.
- Too large a capacity wastes memory and can increase iteration cost.
- Choosing a very low load factor makes the map sparse and memory-heavy; too high hurts lookup efficiency.

### 5.4. Java 27: prefer newHashMap(expectedMappings)

Java provides `HashMap.newHashMap(int numMappings)` to create a map sized for the **expected** number of mappings, sparing callers from manually computing capacity from load factor.

~~~java
int expectedDistinctKeys = 25_000;

HashMap<String, Long> counts =
        HashMap.newHashMap(expectedDistinctKeys);

counts.merge("login", 1L, Long::sum);
counts.merge("purchase", 1L, Long::sum);
~~~

`newHashMap` does not pre-create 25,000 mappings; it prepares enough capacity so inserting that expected number of mappings under the default load factor typically avoids resizing. Sets have a matching API:

~~~java
HashSet<String> uniqueIds = HashSet.newHashSet(10_000);
~~~

`HashMap.newHashMap` and `HashSet.newHashSet` have been standard APIs since Java 19 and remain available in Java 27. When expected element count is unknown, the default constructor remains a sensible choice.

### 5.5. HashMap iteration is also affected by capacity

`HashMap` documentation specifies that iterating its collection views costs time proportional to **capacity plus size**, not just current entry count. Consequently, a map with few entries and a massive capacity can iterate inefficiently.

`LinkedHashMap` maintains an additional linked structure in encounter order; normal iteration scales with **size** rather than capacity in the same way. In exchange, it carries memory overhead to preserve order.

## 6. HashMap, LinkedHashMap, and TreeMap: choosing by ordering needs

### 6.1. When no ordering is needed

~~~java
Map<String, Integer> stock = new HashMap<>();
stock.put("banana", 10);
stock.put("apple", 20);
~~~

`HashMap` fits when the main goal is key lookup and **no** explicit ordering is required. Observing a seemingly consistent order over a few runs does not make it a contract.

### 6.2. When insertion order must be preserved

~~~java
Map<String, Integer> stock = new LinkedHashMap<>();
stock.put("banana", 10);
stock.put("apple", 20);
stock.put("orange", 5);

System.out.println(stock.keySet()); // [banana, apple, orange]
~~~

`LinkedHashMap` preserves **insertion order** by default. Re-assigning a value for an existing key does not move that entry to the end in insertion-order mode.

To preserve first-appearance order when deduplicating, use `LinkedHashSet`:

~~~java
List<String> input = List.of("A", "B", "A", "C", "B");
Set<String> orderedUnique = new LinkedHashSet<>(input);

System.out.println(orderedUnique); // [A, B, C]
~~~

### 6.3. When sorting by key and range queries are needed

~~~java
NavigableMap<Integer, String> priceBands = new TreeMap<>();
priceBands.put(100, "basic");
priceBands.put(300, "plus");
priceBands.put(500, "premium");

System.out.println(priceBands.floorKey(350));   // 300
System.out.println(priceBands.ceilingKey(350)); // 500
~~~

`TreeMap` uses keys' natural ordering or a caller-supplied `Comparator`. It supports operations like `firstEntry`, `lastEntry`, `lowerKey`, `floorKey`, `ceilingKey`, `higherKey`, and `subMap` with sorted-tree costs.

`get`, `put`, `remove`, and `containsKey` have API-guaranteed `O(log n)` cost. `TreeSet` applies the same concept to element sets.

### 6.4. Comparator decides when keys are considered duplicates

In `TreeMap` / `TreeSet`, two keys occupy the same logical slot if the comparator returns `0`. This can differ from `equals`.

~~~java
Set<String> names =
        new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

names.add("Java");
names.add("java");

System.out.println(names.size()); // 1
~~~

A comparator should be consistent with `equals` if standard `Set` / `Map` contracts are desired. If an inconsistent comparison is chosen deliberately, document and understand the altered duplicate semantics.

**Do not use TreeMap solely for stable iteration order**: if insertion order is what you want, `LinkedHashMap` usually fits better without paying key-sorting overhead.

## 7. SequencedCollection and SequencedMap in modern Java

### 7.1. Unified head/tail access

Since Java 21, `SequencedCollection`, `SequencedSet`, and `SequencedMap` provide contracts for encounter order and head/tail operations. They remain part of Java 27.

~~~java
SequencedCollection<String> tasks = new ArrayList<>();

tasks.addFirst("urgent");
tasks.addLast("routine");

System.out.println(tasks.getFirst()); // urgent
System.out.println(tasks.getLast());  // routine
~~~

Cost depends on the **implementation**, not merely the interface: `addFirst` on `ArrayList` shifts `O(n)` elements, whereas prepending to `ArrayDeque` is amortized `O(1)`.

### 7.2. reversed() is a reverse-ordered view

~~~java
List<String> names = new ArrayList<>(List.of("A", "B", "C"));
List<String> reversed = names.reversed();

System.out.println(reversed); // [C, B, A]

names.add("D");
System.out.println(reversed.getFirst()); // D
~~~

`reversed()` returns a **view** with reversed encounter order rather than copying all elements by default. Valid modifications on the backing collection may show in the view, and vice versa depending on supported operations.

When an independent snapshot is needed:

~~~java
List<String> snapshot = List.copyOf(names.reversed());
~~~

`snapshot` forbids structural modifications via mutator methods. Copying is **shallow** with respect to element objects; it does not make nested mutable objects immutable.

### 7.3. LinkedHashMap provides APIs for explicit ordering

~~~java
SequencedMap<String, Integer> stages = new LinkedHashMap<>();

stages.putLast("build", 1);
stages.putLast("test", 2);
stages.putFirst("validate", 0);

System.out.println(stages.firstEntry().getKey()); // validate
System.out.println(stages.lastEntry().getKey());  // test
~~~

`putFirst` / `putLast` clearly express placing entries at either end of encounter order. On `HashMap`, such order is not part of the contract; on `TreeMap`, placement is governed by the comparator and arbitrary positioning is unsupported.

## 8. Queue, Deque, and PriorityQueue: differing retrieval order

### 8.1. FIFO: use ArrayDeque for single-threaded queues

~~~java
Deque<String> queue = new ArrayDeque<>();

queue.offerLast("task-A");
queue.offerLast("task-B");

System.out.println(queue.pollFirst()); // task-A
System.out.println(queue.pollFirst()); // task-B
System.out.println(queue.pollFirst()); // null (empty)
~~~

`ArrayDeque` fits double-ended queues or stacks, backed by a dynamically resizing array. It **rejects null** and is **not thread-safe** under concurrent unsynchronized edits.

Convenient API pairs:

| Purpose | Insert | Inspect | Retrieve and Remove |
|---|---|---|---|
| FIFO queue | `offerLast(e)` | `peekFirst()` | `pollFirst()` |
| LIFO stack | `push(e)` | `peek()` | `pop()` |
| Both ends | `offerFirst/offerLast` | `peekFirst/peekLast` | `pollFirst/pollLast` |

`poll` returns `null` when empty, while methods like `remove` / `pop` throw exceptions if no element is present. Pick the API form matching business semantics.

### 8.2. PriorityQueue is not a sorted list

~~~java
PriorityQueue<Integer> priorities = new PriorityQueue<>();
priorities.offer(20);
priorities.offer(5);
priorities.offer(10);

System.out.println(priorities.peek()); // 5
System.out.println(priorities.poll()); // 5
System.out.println(priorities.poll()); // 10
~~~

`PriorityQueue` keeps the highest-priority element **smallest-first** under the default comparator/natural ordering. You can invert order with a comparator. `offer` / `poll` are typically `O(log n)`, `peek` is `O(1)`, and `contains(Object)` / `remove(Object)` are `O(n)`.

**Iterating a PriorityQueue does not guarantee priority order**. To emit elements in order, repeatedly `poll` (draining the queue) or copy before draining.

### 8.3. Top-K problem with a min-heap

When retaining the **k highest-scoring elements** from a stream of `n` elements, sorting everything is unnecessary. Use a min-heap of at most `k` elements:

~~~java
record Score(String name, int points) {
}

static List<Score> topK(List<Score> input, int k) {
    if (k < 0) {
        throw new IllegalArgumentException("k must be >= 0");
    }

    PriorityQueue<Score> heap = new PriorityQueue<>(
            Comparator.comparingInt(Score::points)
    );

    for (Score score : input) {
        if (heap.size() < k) {
            heap.offer(score);
        } else if (!heap.isEmpty()
                && score.points() > heap.peek().points()) {
            heap.poll();
            heap.offer(score);
        }
    }

    List<Score> result = new ArrayList<>(heap);
    result.sort(Comparator.comparingInt(Score::points).reversed());
    return result;
}
~~~

For `k > 0`, time complexity is approximately `O(n log k + k log k)` with `O(k)` auxiliary memory, excluding input data. When `k == 0`, the function returns an empty list without touching the heap; the implementation can also optimize that path early if measurements warrant.

If deterministic order on score ties is needed, add a secondary criterion (such as `name` or an ID) to the comparator. Do not rely on incidental heap order.

## 9. EnumSet, EnumMap, and specialized choices

### 9.1. EnumSet for a set of enum values

~~~java
enum Permission {
    READ, WRITE, DELETE
}

EnumSet<Permission> permissions =
        EnumSet.of(Permission.READ, Permission.WRITE);

System.out.println(permissions.contains(Permission.WRITE)); // true
~~~

`EnumSet` is tailored for enums with a compact representation, typically very efficient for flag sets. Iteration order follows **enum constant declaration order**.

~~~java
EnumSet<Permission> none = EnumSet.noneOf(Permission.class);
EnumSet<Permission> all = EnumSet.allOf(Permission.class);
~~~

Do not use `HashSet<String>` if the domain truly models a fixed enum set, unless extensibility outside enums is required.

### 9.2. EnumMap when keys are enums

~~~java
EnumMap<Permission, String> labels =
        new EnumMap<>(Permission.class);

labels.put(Permission.READ, "View");
labels.put(Permission.WRITE, "Edit");

System.out.println(labels.get(Permission.READ)); // View
~~~

`EnumMap` is optimized for fixed enum key sets and iterates in enum declaration order. It allows `null` values if needed, while forbidding `null` keys.

This differs from `Map.of`, which forbids both null keys and null values.

### 9.3. Use other specialized collections only when contracts demand them

Several specialized types:

- `IdentityHashMap` compares keys by reference identity (`==`) instead of `equals`. Useful for object-graph traversal algorithms; **not** a general replacement for `HashMap`.
- `WeakHashMap` holds keys by weak reference, useful for attaching auxiliary metadata to objects. GC can evict entries; **never** treat it as a reliable TTL or bounded cache.
- `ConcurrentSkipListMap` and `ConcurrentSkipListSet` fit when both sorted ordering and concurrent access are needed.
- `Collections.newSetFromMap(...)` has specialized uses, though `HashSet`, `LinkedHashSet`, or `ConcurrentHashMap.newKeySet()` are usually simpler for common tasks.

## 10. Unmodifiable, snapshot, and view are not synonymous

### 10.1. Structurally unmodifiable collection factories

~~~java
List<String> roles = List.of("reader", "writer");
Set<String> unique = Set.of("A", "B");
Map<String, Integer> weights = Map.of("low", 1, "high", 2);
~~~

Collections returned by `List.of`, `Set.of`, and `Map.of` are **unmodifiable**: calling `add`, `remove`, or `put` is unsupported. These factories also **reject null**; `Set.of` rejects duplicate elements, and `Map.of` rejects duplicate keys.

Iteration order of `Set.of` and `Map.of` is **not guaranteed**. If ordering is a contract, pick a collection with a defined encounter order.

### 10.2. List.copyOf differs from Collections.unmodifiableList

~~~java
List<String> original = new ArrayList<>(List.of("A"));

List<String> snapshot = List.copyOf(original);
List<String> readOnlyView = Collections.unmodifiableList(original);

original.add("B");

System.out.println(snapshot);     // [A]
System.out.println(readOnlyView); // [A, B]
~~~

- `List.copyOf` creates an unmodifiable list holding the elements at call time; if the source is already an eligible unmodifiable list, the implementation may reuse it. It does not guarantee deep copying of elements.
- `Collections.unmodifiableList` creates a **view** blocking edits through the view, yet edits on the backing list can appear through the view.

When data must remain unaffected by **structural** changes in the source, `List.copyOf` expresses intent more clearly.

### 10.3. Stream.toList and similar APIs

`Stream.toList()` returns an unmodifiable list without guaranteeing a specific implementation class. `Collectors.toList()` **guarantees neither** concrete type, mutability, serializability, nor thread safety of the returned list; never rely on whichever implementation a particular JDK happens to return.

~~~java
List<String> names = Stream.of("An", "Binh")
        .map(String::toUpperCase)
        .toList();
~~~

Remember to import `java.util.stream.Stream`. If an explicitly mutable collection is wanted, use an appropriate collector or create `new ArrayList<>(...)`.

### 10.4. Do not use subList as a snapshot

~~~java
List<String> source =
        new ArrayList<>(List.of("A", "B", "C", "D"));

List<String> view = source.subList(1, 3); // [B, C]
List<String> copy = List.copyOf(view);
~~~

`subList` is a view bound to the backing list, so structural edits outside the view can render behavior undefined per the contract. `copy` represents a structurally unmodifiable snapshot.

## 11. Concurrent access: choose collections by contention pattern

### 11.1. Standard collections are not inherently thread-safe

`ArrayList`, `HashMap`, `LinkedHashMap`, and `ArrayDeque` do not synchronize operations across multiple threads when modifications occur. Never conclude that because individual `get` or `put` calls "look safe", the overall workflow is safe.

When sharing mutable collections across threads, design proper synchronization or pick a concurrent collection with matching contracts.

### 11.2. ConcurrentHashMap for concurrently accessed maps

~~~java
ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<>();

counts.computeIfAbsent("request", key -> new LongAdder())
        .increment();

long current = counts.get("request").sum();
~~~

The example requires importing `java.util.concurrent.ConcurrentHashMap` and `java.util.concurrent.atomic.LongAdder`. `computeIfAbsent` avoids unsafe separate check-then-put races when multiple threads initialize values.

`ConcurrentHashMap` forbids `null` keys and values. Reads during concurrent updates do not produce a global transactional snapshot; iterators are **weakly consistent**, and multi-entry operations are not automatically atomic.

When counting vast numbers of keys, weigh the per-entry overhead of `LongAdder` and real data characteristics.

### 11.3. CopyOnWriteArrayList: read-heavy, write-rare

`CopyOnWriteArrayList` fits when a collection is read or traversed frequently while updated rarely, such as a small listener list.

~~~java
CopyOnWriteArrayList<Runnable> listeners =
        new CopyOnWriteArrayList<>();

listeners.add(() -> System.out.println("changed"));

for (Runnable listener : listeners) {
    listener.run();
}
~~~

On writes, the implementation copies the backing array, so updates cost proportional to element count. Iterators read from a **snapshot** captured when the iterator was created, thus never observing subsequent modifications during that pass.

If a list is continuously updated in bulk, `CopyOnWriteArrayList` is generally unsuitable.

### 11.4. Cross-thread queues and backpressure

When producers and consumers run on different threads, consider collections in `java.util.concurrent`:

| Collection | Characteristics | Suitable Case |
|---|---|---|
| `ConcurrentLinkedQueue` | Non-blocking, concurrent queue | Task handoff needing no queue-level capacity bound |
| `ArrayBlockingQueue` | Bounded blocking queue | Cap pending jobs and apply backpressure |
| `LinkedBlockingQueue` | Blocking queue, optionally bounded | Need blocking semantics and capacity options |
| `PriorityBlockingQueue` | Concurrent priority-ordered queue | Need priority retrieval, though unbounded in capacity |
| `ConcurrentHashMap.newKeySet()` | Concurrent set | Multithreaded membership/deduplication |

Do not blindly pick an unbounded queue for pipelines where producers can outpace consumers. Without bounding or load shedding, backlogs can grow until causing severe memory pressure.

### 11.5. Do not rely on size() for concurrent coordination

`ConcurrentLinkedQueue.size()` can require an `O(n)` traversal, and the result may already be stale immediately afterward as other threads continue operating. Likewise, `size()` on many concurrent collections is not a globally consistent snapshot read.

If capacity coordination or backpressure is needed, use a bounded `BlockingQueue` contract and its `offer` / `put` / `poll` / `take` methods rather than checking `size() < limit` and inserting in two separate steps.

## 12. Memory, GC, and "hidden costs" to account for

### 12.1. Per-element overhead

Node- or entry-object-based structures usually carry higher per-element overhead than contiguous reference arrays. Never assume a fixed bytes-per-element figure, as runtimes organize objects differently.

- `ArrayList` has a backing array holding references.
- `LinkedList` allocates nodes and doubly-linked pointers.
- `HashMap` needs bucket arrays and entry/node objects for key-value pairs.
- `LinkedHashMap` adds linking pointers to preserve order.
- `TreeMap` / `TreeSet` use tree nodes and child/parent links.
- `EnumSet` / `EnumMap` typically use compact representations thanks to fixed enum counts.

At very large element counts, small per-entry differences add up to substantial memory usage and increased GC work.

### 12.2. Live elements vs. allocated objects

Two workloads ending with the same element count may still allocate very different numbers of temporary objects.

For example, repeatedly creating `new HashSet<>(items)` per request is concise yet produces many short-lived structures and increases GC pressure. Reuse may be considered when lifecycle contracts permit, but never share unsynchronized mutable state merely to save allocations.

Distinguish:

- **Live set size**: reachable objects retained in memory.
- **Allocation rate**: rate of allocation during execution.
- **Peak memory**: highest memory footprint under heavy load.
- **GC pauses / CPU**: memory-management overhead.

### 12.3. Sizing capacity based on peak and lifecycle

Setting capacity right at peak reduces resizing yet increases baseline memory during low traffic. Conversely, starting tiny and growing repeatedly incurs allocation and copying costs.

When choosing sizes, know:

1. Typical scale and worst-case expected size.
2. Whether the collection lives for one request or many hours.
3. Whether multiple snapshots/caches exist concurrently.
4. Insertion/removal churn over time.
5. Whether the collection has a logical element limit.

For unboundedly growing data, picking a fast-lookup structure does not replace architectural requirements for **capacity bounds**, TTLs, eviction, or backpressure.

## 13. Practical examples: choosing collections by workload

### 13.1. Deduplicating while preserving first-appearance order

~~~java
static List<String> uniqueInOrder(List<String> input) {
    return List.copyOf(new LinkedHashSet<>(input));
}
~~~

Choosing `LinkedHashSet` captures both requirements: uniqueness and insertion order. Construction typically has expected `O(n)` time and `O(n)` extra memory. `List.copyOf` produces an unmodifiable output, though mutable element objects inside remain mutable.

### 13.2. Aggregating occurrence statistics

~~~java
static Map<String, Long> frequencies(List<String> words) {
    Map<String, Long> counts = HashMap.newHashMap(words.size());

    for (String word : words) {
        counts.merge(word, 1L, Long::sum);
    }

    return counts;
}
~~~

`HashMap.newHashMap(words.size())` uses a rough upper bound for distinct keys. If most words repeat, this reservation may be excessive. If expected distinct keys are known, use that estimate instead of total word count.

If iteration in first-seen order is needed, use `LinkedHashMap`; if alphabetical order is needed, sort keys or use `TreeMap`.

### 13.3. Finding the nearest key in order

~~~java
NavigableMap<Integer, String> thresholds = new TreeMap<>();

thresholds.put(10, "low");
thresholds.put(50, "medium");
thresholds.put(100, "high");

Map.Entry<Integer, String> floor = thresholds.floorEntry(75);
System.out.println(floor.getValue()); // medium
~~~

`TreeMap` enables predecessor/successor and range queries. `HashMap` offers no equivalent ordered key lookups.

### 13.4. Single-threaded work queue

~~~java
Deque<String> jobs = new ArrayDeque<>();

jobs.offerLast("compile");
jobs.offerLast("test");

while (!jobs.isEmpty()) {
    System.out.println(jobs.pollFirst());
}
~~~

Use `ArrayDeque` for FIFO, not `ArrayList.remove(0)`. With multiple producer/consumer threads and bounded backlogs, consider `ArrayBlockingQueue` or an appropriate `BlockingQueue`.

### 13.5. Small LRU cache with LinkedHashMap

`LinkedHashMap` offers an **access-order** mode and a `removeEldestEntry` hook, fitting a single-threaded **entry-count-bounded** cache example:

~~~java
final class LruMap<K, V> extends LinkedHashMap<K, V> {
    private final int maxEntries;

    LruMap(int maxEntries) {
        super(16, 0.75f, true); // true = access-order

        if (maxEntries <= 0) {
            throw new IllegalArgumentException("maxEntries must be positive");
        }

        this.maxEntries = maxEntries;
    }

    @Override
    protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
        return size() > maxEntries;
    }
}
~~~

~~~java
LruMap<String, String> cache = new LruMap<>(2);

cache.put("A", "alpha");
cache.put("B", "beta");
cache.get("A");              // A becomes most recently accessed
cache.put("C", "gamma");  // B is the least recently accessed entry

System.out.println(cache.containsKey("A")); // true
System.out.println(cache.containsKey("B")); // false
~~~

This illustrates an **entry-count** LRU mechanism—with no TTL, no byte-size limit, no thread safety, and no sophisticated miss/eviction handling. `removeEldestEntry` is checked on new mapping insertion; it does not expire entries over time automatically. For large caches or multithreaded workloads, evaluate a dedicated caching solution with explicit contracts.

## 14. Quick decision table

| Practical Need | First Choice to Consider | Reason |
|---|---|---|
| Indexed list reads, mainly appending at end | `ArrayList` | `get O(1)`, good locality, amortized tail appends |
| Double-ended FIFO/LIFO, single thread | `ArrayDeque` | Amortized `O(1)` at both ends |
| Membership/deduplication, no order needed | `HashSet` | Expected `O(1)` lookup |
| Deduplicate while keeping encounter order | `LinkedHashSet` | Uniqueness and insertion order |
| Sorted set, range queries | `TreeSet` | `O(log n)` and neighbor lookups |
| Key-lookup map, no order needed | `HashMap` | Expected `O(1)` lookup |
| Map preserving insertion order | `LinkedHashMap` | Defined traversal order |
| Simple access-order/LRU map | Access-order `LinkedHashMap` | Access-based ordering policy |
| Map sorted/range-queried by key | `TreeMap` | `O(log n)` and navigable APIs |
| Take highest-priority element one at a time | `PriorityQueue` | Heap with `peek O(1)`, `poll O(log n)` |
| Set/map with enum keys | `EnumSet` / `EnumMap` | Compact, efficient specialized structures |
| No structural modification needed | `List.of` / `Set.of` / `Map.of` / `copyOf` | Explicit unmodifiable contract |
| Concurrently updated map | `ConcurrentHashMap` | Appropriate concurrency contract |
| Read-heavy, rarely written list with concurrent readers | `CopyOnWriteArrayList` | Snapshot iterator at the cost of expensive writes |
| Multiple producers/consumers with bounded backlog | `ArrayBlockingQueue` | Bounded blocking and backpressure |

**Pragmatic rule:** start with the simplest structure satisfying the contract, then measure on realistic sizes and access patterns. Never swap collections solely because a Big-O table favors an operation that rarely occurs.

## 15. Testing and benchmarking collection choices

### 15.1. Measure the operations that actually matter

A useful benchmark should model:

- Small, medium, and large element counts matching production.
- Realistic key distributions, duplicate ratios, and lookup hit/miss rates.
- Operation sequences: read-only, write-only, or interleaved.
- Whether ordering, sorting, or uniqueness is required.
- Costs of constructing, populating, using, and releasing the collection.
- Concurrency levels, key contention, throughput, and tail latency.

Do not benchmark `get` in a tight loop if the real application spends most of its time on `put`, key creation, or result serialization.

### 15.2. Avoid naive single-shot nanoTime benchmarks

JIT compilation, warm-up, dead-code elimination, GC, CPU frequency scaling, and data distribution easily distort a single timing measurement.

When microbenchmarking is genuinely needed, use an appropriate tool like **JMH (Java Microbenchmark Harness)** with warm-up, multiple iterations, and meaningful inputs. JMH is a standalone benchmarking harness, not a collection in `java.util`.

If choosing a structure for a system, also run end-to-end benchmarks observing allocation rates, GC behavior, and latency under realistic load. A collection faster in a microbenchmark does not necessarily reduce end-to-end application latency.

### 15.3. Decide from measurements, not guessed thresholds

There are no absolute cutoffs like "use TreeMap above 10,000 elements" or "LinkedList beats ArrayList after N inserts". Break-even points depend on workload, JVM, hardware, and element types.

Only cite throughput figures, bytes per element, or crossover thresholds backed by reproducible measurements under documented test conditions.

## 16. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `O(1)` means constant nanoseconds always | Big-O ignores cache, GC, collisions, and hashing costs |
| `HashMap.get` is always worst-case `O(1)` | Typically expected `O(1)` with well-distributed hashes; not guaranteed in all cases |
| `ArrayList.add` is always worst-case `O(1)` | Amortized `O(1)` at end; resizes occasionally copy elements |
| `new ArrayList<>(10_000)` contains 10,000 elements | Constructor sets capacity; initial `size()` is 0 |
| `clear()` always shrinks ArrayList's array | `clear` removes logical elements; does not promise shrinking capacity |
| `LinkedList` is always faster for inserts/removals | Finding positions is typically `O(n)`; node overhead and locality also matter |
| `ArrayDeque` accepts `null` | `ArrayDeque` forbids null |
| `PriorityQueue` iterates in priority order | Only the head is priority-ordered; iterators are not sorted |
| `HashMap` iterates in insertion order | Order is unguaranteed; use `LinkedHashMap` if needed |
| `TreeMap` uses `equals` for key uniqueness | Uses comparator/natural ordering; comparison `0` defines key equivalence |
| `reversed()` always copies the collection | Sequenced APIs generally return a reverse-ordered view |
| `Collections.unmodifiableList` is a snapshot | It is a view; backing list changes can show through |
| `List.of` allows null | Unmodifiable factories forbid null |
| `ConcurrentHashMap` makes multi-step sequences transactional | Must use appropriate atomic APIs; no default multi-op transaction |
| `CopyOnWriteArrayList` suits write-heavy lists | Optimized for read-heavy, write-rare cases |
| Bigger capacity is always better | Wastes memory, increases iteration cost, and adds GC pressure |

## 17. Self-check questions

1. What is the difference between expected `O(1)` and amortized `O(1)`?
2. Why does appending an element to the end of an `ArrayList` occasionally take `O(n)`?
3. If roughly 50,000 elements are expected, how does setting initial capacity help? What is the downside of over-reserving?
4. Why can repeated `List.contains` calls on large lists perform worse than building a `HashSet`?
5. Contrast `HashMap`, `LinkedHashMap`, and `TreeMap` as encounter-order requirements change.
6. When is `TreeSet` a better fit than `HashSet`?
7. Why is `ArrayDeque` better than `ArrayList.remove(0)` for FIFO?
8. Why can't `PriorityQueue` be used as a sorted list simply by iterating over it?
9. Does `HashMap.newHashMap(10_000)` create 10,000 entries immediately upon invocation?
10. Why does `List.copyOf` differ from `Collections.unmodifiableList`?
11. When is `CopyOnWriteArrayList` worth considering, and what cost does it incur?
12. Why shouldn't `ConcurrentLinkedQueue.size()` be used to enforce bounded backpressure?
13. Besides picking `HashMap`, what must be addressed for a cache that could grow unboundedly?
14. If a collection holds enum values, why consider `EnumSet` or `EnumMap`?
15. Which workload parameters must be controlled when benchmarking two collections?

## 18. Official Java SE 27 sources

- [Java SE 27 API — Collection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html): general collection contract and optional operations.
- [Java SE 27 API — List and SequencedCollection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): indexed operations, `getFirst` / `getLast`, and `reversed`.
- [Java SE 27 API — ArrayList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayList.html): amortized cost, capacity, and `ensureCapacity` / `trimToSize`.
- [Java SE 27 API — LinkedList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LinkedList.html): doubly linked list and `Deque` operations.
- [Java SE 27 API — ArrayDeque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html): resizable-array deque, null handling, and amortized costs.
- [Java SE 27 API — HashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HashMap.html): load factor, capacity, iteration, and `newHashMap`.
- [Java SE 27 API — HashSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HashSet.html): uniqueness and `newHashSet`.
- [Java SE 27 API — LinkedHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LinkedHashMap.html): insertion-order, access-order, and `removeEldestEntry`.
- [Java SE 27 API — TreeMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/TreeMap.html): guaranteed logarithmic-time operations and `NavigableMap`.
- [Java SE 27 API — PriorityQueue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/PriorityQueue.html): costs of `offer`, `poll`, `peek`, and iterator limitations.
- [Java SE 27 API — EnumSet and EnumMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/EnumSet.html): specialized collections for enums.
- [Java SE 27 API — SequencedMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedMap.html): `putFirst`, `putLast`, and encounter-ordered views.
- [Java SE 27 API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent operations and atomic guarantees.
- [Java SE 27 API — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot iteration, read-heavy/write-rare.
- [Java SE 27 API — java.util.concurrent](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html): concurrent collections and blocking queues.
