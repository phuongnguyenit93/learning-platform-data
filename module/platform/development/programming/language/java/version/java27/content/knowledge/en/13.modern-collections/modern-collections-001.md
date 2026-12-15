# Collection, List, Set, Queue, Deque, and Map

## 1. Overview of the Java Collections Framework

The **Java Collections Framework (JCF)** is a set of interfaces, implementation classes, and algorithms for storing, traversing, and manipulating groups of objects. In Java 27, the most important contracts for everyday needs include **Collection**, **List**, **Set**, **Queue**, **Deque**, and **Map**.

The core principle is to **choose the interface based on the meaning of the data**, and only then choose the implementation based on access patterns, ordering, and performance. Not every piece of data that "contains multiple elements" should be stored in an ArrayList.

- **List**: an ordered sequence of elements by position; allows duplicate elements.
- **Set**: a collection of unique elements according to equality rules.
- **Queue**: a queue that processes elements according to a specific policy, usually—but not necessarily—FIFO.
- **Deque**: a double-ended queue; can act as a FIFO queue or a LIFO stack.
- **Map**: a key → value mapping; each key appears at most once.
- **Collection**: the general contract for most element-storing structures, **excluding** Map.

Simplified interface inheritance diagram:

~~~mermaid
flowchart TD
    I["Iterable<E>"] --> C["Collection<E>"]
    C --> SC["SequencedCollection<E>"]
    C --> S["Set<E>"]
    C --> Q["Queue<E>"]
    SC --> L["List<E>"]
    SC --> SS["SequencedSet<E>"]
    S --> SS
    Q --> D["Deque<E>"]
    SC --> D
    S --> SoS["SortedSet<E>"]
    SS --> SoS
    M["Map<K,V>"] --> SM["SequencedMap<K,V>"]
    SM --> SoM["SortedMap<K,V>"]
~~~

**SequencedCollection**, **SequencedSet**, and **SequencedMap** were standardized in Java 21 (JEP 431), so they are official APIs in Java 27, not preview features. They express traversal order and head/tail operations consistently. The **SortedSet** and **SortedMap** interfaces also belong to their respective sequenced branches.

**Map does not extend Collection** because it stores key/value pairs rather than just individual elements `E`. Even so, Map is an essential part of the Collections Framework and provides views such as **keySet()**, **values()**, and **entrySet()**.

## 2. Interfaces are contracts; implementations determine characteristics

The same interface can have multiple different implementations:

| Interface | Common Implementation | Key Characteristics |
|---|---|---|
| **List** | **ArrayList** | Indexed access; fast positional lookup, suited for general lists |
| **List**, **Deque** | **LinkedList** | Doubly linked list; supports operations at both ends |
| **Set** | **HashSet** | No guaranteed iteration order; efficient membership lookup in typical cases |
| **SequencedSet** | **LinkedHashSet** | Preserves encounter order, usually insertion order |
| **SortedSet** | **TreeSet** | Iterates in natural order or by Comparator |
| **Queue** | **PriorityQueue** | Retrieves elements by priority, not FIFO |
| **Deque** | **ArrayDeque** | Double-ended queue/stack; does not accept null |
| **Map** | **HashMap** | Key/value mapping, no guaranteed order |
| **SequencedMap** | **LinkedHashMap** | Map with encounter order and head/tail operations |
| **SortedMap** | **TreeMap** | Map sorted by key |
| **Concurrent Map** | **ConcurrentHashMap** | Supports concurrent access with specific guarantees |

Declare variables using the most appropriate interface when the code does not depend on implementation details:

~~~java
List<String> names = new ArrayList<>();
Set<String> codes = new HashSet<>();
Queue<String> pending = new ArrayDeque<>();
Deque<String> history = new ArrayDeque<>();
Map<String, Integer> stock = new HashMap<>();
~~~

If business logic requires a specific order, express that requirement with an explicit type or contract. For example, use **SequencedMap** and **LinkedHashMap** when you want to operate on the first/last entries of an ordered map, rather than relying on the arbitrary order of a HashMap.

## 3. Collection: the common contract for element groups

**Collection<E>** describes a group of elements of type `E`. Commonly used operations:

| Method | Meaning |
|---|---|
| **size()**, **isEmpty()** | Count elements, check if empty |
| **contains(value)** | Check whether an element is in the collection |
| **add(value)** | Attempt to add an element; optional operation depending on implementation |
| **remove(value)** | Remove an element by equality |
| **addAll(other)** | Add elements from another collection |
| **containsAll(other)** | Check whether all elements of another collection are contained |
| **removeIf(predicate)** | Remove elements matching a condition if supported |
| **iterator()**, **forEach(...)** | Traverse elements |
| **stream()** | Create a stream for pipeline processing |
| **toArray(...)** | Export data to an array |

Example:

~~~java
Collection<String> events = new ArrayList<>();

events.add("created");
events.add("paid");
events.add("created");

System.out.println(events.size());          // 3
System.out.println(events.contains("paid")); // true

events.removeIf("created"::equals);
System.out.println(events);                  // [paid]
~~~

In this example, the actual object is an ArrayList, so it allows duplicates and is ordered. However, **Collection** in general **does not promise** either property; only specific implementations or subinterfaces define them.

Modification operations on Collection may be **optional operations**. An unmodifiable collection is allowed to throw **UnsupportedOperationException** when asked to modify, even for operations that appear not to change the contents. Never assume every Collection is mutable.

## 4. Generics restrict element types

Java collections commonly use **generics** for compile-time type checking:

~~~java
List<String> cities = new ArrayList<>();

cities.add("Ha Noi");
cities.add("Da Nang");
// cities.add(42); // Compile error: Integer is not a String

String first = cities.getFirst();
~~~

Generics reduce the need for casts and make data contracts explicit. Avoid using **raw List** or **raw Map** in new code because it loses static type checking and easily leads to ClassCastException elsewhere.

The invariance of generic type parameters (*invariance*) is important:

~~~java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Invalid
~~~

If you only need to read elements as Number, you can use the wildcard **? extends Number**:

~~~java
static double sum(Collection<? extends Number> values) {
    double total = 0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total;
}
~~~

If an API primarily **writes** Integer values into a target, use **? super Integer** where appropriate:

~~~java
static void addDefaults(Collection<? super Integer> target) {
    target.add(10);
    target.add(20);
}
~~~

A common mnemonic rule: **PECS — Producer Extends, Consumer Super**. This is a guide for read/write capability in generic APIs, not a mandatory rule for every collection variable.

## 5. List: order and position carry meaning

**List<E>** is a sequence of elements ordered by zero-based index. It allows duplicates. Which element sits at which position is part of the data's meaning: steps in a workflow, rows in a table, event history, or a manually prioritized list.

~~~java
List<String> phases = new ArrayList<>(List.of("design", "test"));

phases.add("deploy");
phases.add(1, "implement");

System.out.println(phases);
// [design, implement, test, deploy]

System.out.println(phases.get(1));      // implement
System.out.println(phases.indexOf("test")); // 2
~~~

Important APIs:

- **get(index)**, **set(index, value)**: read/replace an element by position.
- **add(index, value)**, **remove(index)**: insert/remove at a position.
- **indexOf(value)**, **lastIndexOf(value)**: find position by equals rules.
- **subList(from, to)**: a view of a slice of the list; the upper bound **to** is exclusive.
- **sort(comparator)** and **replaceAll(operator)**: update contents if the List supports modification.
- **getFirst()**, **getLast()**, **addFirst()**, **addLast()**: unified APIs since Java 21 via SequencedCollection.

~~~java
List<String> pipeline = new ArrayList<>(List.of("build", "test"));
pipeline.addFirst("checkout");
pipeline.addLast("release");

System.out.println(pipeline.getFirst()); // checkout
System.out.println(pipeline.getLast());  // release
System.out.println(pipeline.reversed()); // [release, test, build, checkout]
~~~

**ArrayList** is usually a good default choice for a List needing indexed access. **LinkedList** can be used as both a List and a Deque, but for many ordinary list problems, ArrayList's array-backed structure is simpler and has better locality. Do not switch to LinkedList merely thinking all its insertions/removals are always fast: finding a position by index still requires traversing nodes.

## 6. Set: uniqueness instead of position

**Set<E>** contains no two elements considered equal under the **equals** contract. Adding an element that is already present does not increase the count:

~~~java
Set<String> permissions = new HashSet<>();

permissions.add("READ");
permissions.add("WRITE");
boolean addedAgain = permissions.add("READ");

System.out.println(permissions.size()); // 2
System.out.println(addedAgain);         // false
~~~

Do not rely on the display order of **HashSet**. If you need to iterate in insertion order, use **LinkedHashSet**; if you need sorting by a Comparator, use **TreeSet**.

~~~java
Set<String> unordered = new HashSet<>(List.of("beta", "alpha", "gamma"));
Set<String> insertionOrdered =
    new LinkedHashSet<>(List.of("beta", "alpha", "gamma"));
Set<String> sorted = new TreeSet<>(List.of("beta", "alpha", "gamma"));

System.out.println(insertionOrdered); // [beta, alpha, gamma]
System.out.println(sorted);           // [alpha, beta, gamma]
~~~

Two Sets containing the same elements are considered equal without needing the same iteration order. However, with **TreeSet**, uniqueness is based on the comparison result of the Comparator or natural ordering. Ensure the Comparator is consistent with equals when full adherence to the Set contract is needed across implementation substitutions.

**When to use Set?** Membership checks, deduplication, managing permissions, lists of unique identifiers. If order and occurrence counts matter, List is the right model.

## 7. Queue: the queue contract

**Queue<E>** is for elements waiting to be processed. The selection policy may be FIFO, priority, or another policy defined by the implementation.

Method pairs to distinguish:

| Purpose | Throws Exception on Failure | Returns Special Value |
|---|---|---|
| Insert element | **add(e)** | **offer(e)** |
| Retrieve and remove head | **remove()** | **poll()** |
| Inspect without removing head | **element()** | **peek()** |

For capacity-bounded queues, **offer(e)** may return **false** when it cannot accept more elements; **add(e)** may throw **IllegalStateException**. When the queue is empty, **poll()/peek()** return **null**, whereas **remove()/element()** throw **NoSuchElementException**.

~~~java
Queue<String> jobs = new ArrayDeque<>();

jobs.offer("job-1");
jobs.offer("job-2");

System.out.println(jobs.peek()); // job-1, not removed
System.out.println(jobs.poll()); // job-1, removed
System.out.println(jobs.poll()); // job-2
System.out.println(jobs.poll()); // null
~~~

The example above behaves as FIFO because **ArrayDeque** maintains appending at the tail and removing from the head. Not every Queue is FIFO: **PriorityQueue** selects elements by priority order.

~~~java
Queue<Integer> priorities = new PriorityQueue<>();

priorities.offer(30);
priorities.offer(10);
priorities.offer(20);

System.out.println(priorities.poll()); // 10
System.out.println(priorities.poll()); // 20
System.out.println(priorities.poll()); // 30
~~~

**PriorityQueue does not guarantee that its iterator traverses in priority order.** To process elements in order, retrieve them one by one with **poll()** or use a sorted structure suited to the purpose.

## 8. Deque: operations at both ends

**Deque<E>** (double-ended queue) supports adding, reading, and removing at both the head and tail. It can represent:

- **FIFO queue**: **addLast/offerLast** and **removeFirst/pollFirst**.
- **LIFO stack**: **push** and **pop**, or **addFirst** and **removeFirst**.
- **Double-ended queue**: adding and removing at both ends according to business rules.

~~~java
Deque<String> queue = new ArrayDeque<>();

queue.addLast("A");
queue.addLast("B");
queue.addFirst("URGENT");

System.out.println(queue.removeFirst()); // URGENT
System.out.println(queue.removeFirst()); // A
System.out.println(queue.removeFirst()); // B
~~~

Using a Deque as a stack:

~~~java
Deque<String> actions = new ArrayDeque<>();

actions.push("open");
actions.push("edit");

System.out.println(actions.pop());  // edit
System.out.println(actions.peek()); // open
~~~

In modern Java, **ArrayDeque** is the appropriate choice for most single-threaded stacks/queues. Do not choose the legacy **Stack** class for new stacks when Deque provides a clearer contract that fits modern collection design.

**ArrayDeque does not accept null**. This convention is important because many Deque operations return null to indicate an empty state. When reading values, use **pollFirst()** if empty is a normal case, or **removeFirst()** if empty violates an invariant.

## 9. Map: mapping keys to values

**Map<K,V>** stores key/value pairs. Each key appears only once; calling **put** with an existing key replaces the old value.

~~~java
Map<String, Integer> inventory = new HashMap<>();

inventory.put("PEN", 10);
inventory.put("BOOK", 5);
inventory.put("PEN", 12);

System.out.println(inventory.size());      // 2
System.out.println(inventory.get("PEN"));   // 12
System.out.println(inventory.get("MISSING")); // null
~~~

Commonly used APIs:

| Method | Meaning |
|---|---|
| **put(key, value)** | Insert or replace a mapping |
| **get(key)** | Retrieve the value; may return null |
| **containsKey(key)** | Check for key existence |
| **getOrDefault(key, fallback)** | Retrieve value or fallback when no mapping exists |
| **putIfAbsent(key, value)** | Insert if no suitable mapping exists yet |
| **computeIfAbsent(key, fn)** | Compute value when key does not yet have a non-null value |
| **merge(key, value, fn)** | Insert or combine with existing value |
| **remove(key)** | Remove mapping |
| **keySet()**, **values()**, **entrySet()** | View keys, values, or mapping pairs |

Example counting occurrences:

~~~java
Map<String, Integer> counts = new HashMap<>();

for (String word : List.of("java", "sql", "java", "java")) {
    counts.merge(word, 1, Integer::sum);
}

System.out.println(counts.get("java")); // 3
~~~

When you need to distinguish a **non-existent** key from a key that **exists with a null value**, use **containsKey**. Checking **get(key) == null** is not sufficient to distinguish those two cases in implementations that allow null, such as HashMap.

**Map has no general iteration order.** HashMap guarantees no order; LinkedHashMap has encounter order; TreeMap sorts by key. If order is part of the output contract, choose the right implementation from the start.

## 10. Iterating over a Map properly

Iterating key/value pairs via **entrySet()** is usually the most natural approach:

~~~java
Map<String, Integer> stock = new LinkedHashMap<>();
stock.put("PEN", 10);
stock.put("BOOK", 5);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

Or using **forEach**:

~~~java
stock.forEach((sku, quantity) ->
    System.out.println(sku + ": " + quantity)
);
~~~

The collections returned by **keySet()**, **values()**, and **entrySet()** are normally **views** of the underlying Map. Removing elements through supported views affects the Map. However, not every view supports all add/modify operations, and modifying the Map during iteration can cause unsupported behavior.

If you need an independent list of keys at the current point in time, make an explicit copy:

~~~java
List<String> snapshotKeys = List.copyOf(stock.keySet());
~~~

Note: **List.copyOf** preserves the encounter order of the input Collection when creating the list, but the order is only meaningful if the source collection has a defined order. **HashMap.keySet()** does not magically become a stably ordered list merely by being copied.

## 11. Sequenced Collections: head/tail APIs and reversal

Since Java 21, **SequencedCollection<E>** adds a contract for a collection with a defined **encounter order**. Operations include **getFirst**, **getLast**, **addFirst**, **addLast**, **removeFirst**, **removeLast**, and **reversed**. Modification operations are optional and may throw **UnsupportedOperationException** on unmodifiable collections.

**SequencedSet<E>** combines the uniqueness of a Set with encounter order. **SequencedMap<K,V>** adds operations related to the first/last entries and a reversed view for Map.

~~~java
SequencedSet<String> stages = new LinkedHashSet<>();

stages.add("compile");
stages.add("test");
stages.add("deploy");

System.out.println(stages.getFirst()); // compile
System.out.println(stages.getLast());  // deploy
System.out.println(stages.reversed()); // [deploy, test, compile]
~~~

With LinkedHashSet, **addFirst** or **addLast** can reposition an existing element in encounter order without introducing duplicates into the Set:

~~~java
stages.addFirst("deploy");
System.out.println(stages); // [deploy, compile, test]
~~~

With an ordered Map:

~~~java
SequencedMap<String, Integer> ranking = new LinkedHashMap<>();

ranking.put("alice", 10);
ranking.put("bob", 8);
ranking.put("carol", 6);

System.out.println(ranking.firstEntry()); // alice=10
System.out.println(ranking.lastEntry());  // carol=6

ranking.putFirst("carol", 12);
System.out.println(ranking.sequencedKeySet());
// [carol, alice, bob]
~~~

**reversed() returns a reverse-ordered view, not an independent copy.** Modifications through the view, if supported, may write back to the original collection. Do not use a reversed view as an immutable snapshot. If you need a point-in-time reversed copy, create a new collection from the view and choose an explicit mutability policy.

Additional note: **encounter** order is not necessarily **sorted** order. LinkedHashSet maintains insertion order or explicit repositioning; TreeSet maintains order according to a Comparator.

## 12. SortedSet and SortedMap: order determined by Comparator

**TreeSet** and **TreeMap** maintain a structured order based on natural ordering or a Comparator.

~~~java
NavigableSet<Integer> scores = new TreeSet<>();

scores.add(80);
scores.add(65);
scores.add(95);

System.out.println(scores.first());   // 65
System.out.println(scores.last());    // 95
System.out.println(scores.ceiling(81)); // 95
~~~

For Map keys:

~~~java
NavigableMap<String, Integer> ranks =
    new TreeMap<>(Comparator.reverseOrder());

ranks.put("alpha", 1);
ranks.put("beta", 2);

System.out.println(ranks.firstKey()); // beta
~~~

Sorted structures are especially useful when you need to find nearest elements, perform range queries, or output ordered data. In exchange, ordinary lookups/updates cost **O(log n)**, unlike the typical near-**O(1)** average cost of hash-based collections when hashing assumptions hold.

The Comparator in TreeSet/TreeMap determines when two keys/elements are considered duplicates in comparison order (**compare(a,b) == 0**). If the Comparator is inconsistent with equals, behavior still follows the chosen ordering but may surprise callers when used as a Set/Map under standard equals contracts.

## 13. Choosing an implementation by practical performance

The table below describes **typical** characteristics, not absolute guarantees across every data distribution, size, or runtime environment.

| Implementation | Access / Lookup | Insert / Remove | When Appropriate |
|---|---|---|---|
| **ArrayList** | get(index) O(1) | Append amortized O(1); middle insert/remove O(n) | Lists primarily iterated and read by index |
| **LinkedList** | get(index) O(n) | Head/tail ops O(1) | Need List + Deque in one structure, with clear justification |
| **ArrayDeque** | Does not support get(index) | Head/tail add/remove amortized O(1) | Single-threaded stack or FIFO queue |
| **HashSet** | contains average near O(1) | add/remove average near O(1) | Unique elements, no order needed |
| **LinkedHashSet** | Similar to hash-based Set | Normal add/remove near O(1) | Unique set with encounter order |
| **TreeSet** | contains O(log n) | add/remove O(log n) | Ordered set and range queries |
| **HashMap** | get/containsKey average near O(1) | put/remove average near O(1) | Key lookup, no order needed |
| **LinkedHashMap** | Similar to hash-based Map | Normal put/remove near O(1) | Map needing encounter order |
| **TreeMap** | get O(log n) | put/remove O(log n) | Map sorted by keys |
| **PriorityQueue** | peek O(1) | offer/poll O(log n) | Priority-based processing |

**Do not deduce the optimal choice solely from Big-O.** Memory, locality, element count, traversal patterns, update frequency, and the cost of **hashCode/equals/Comparator** all matter. For example, ArrayList is often simpler and faster in many problems where LinkedList looks appealing on paper.

If a large expected element count is known upfront, you can pick a suitable capacity for certain structures such as **new ArrayList<>(expectedSize)** or **HashMap.newHashMap(expectedMappings)** (available since Java 19). Capacity is an allocation hint, not a hard cap on element count.

## 14. Mutable, unmodifiable, and immutable are not the same

A common API design issue is distinguishing **disallowing collection modification** from **completely immutable data**.

~~~java
List<String> fixed = List.of("A", "B");
// fixed.add("C"); // UnsupportedOperationException
~~~

The **List.of**, **Set.of**, and **Map.of** factories return unmodifiable collections/maps. They disallow null. **Set.of** rejects duplicate elements at creation; **Map.of** rejects duplicate keys. Iteration order of **Set.of** and **Map.of** is not guaranteed.

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));

List<String> snapshot = List.copyOf(source);
List<String> liveView = Collections.unmodifiableList(source);

source.add("C");

System.out.println(snapshot); // [A, B]
System.out.println(liveView); // [A, B, C]
~~~

**List.copyOf** gives an unmodifiable list that does not reflect subsequent structural changes to the source. **Collections.unmodifiableList** is a **view** that disallows modification through itself, yet still reflects changes from the backing list.

Unmodifiable collections can still contain **mutable objects**:

~~~java
record Ticket(String id, List<String> notes) {}

List<String> mutableNotes = new ArrayList<>();
List<Ticket> tickets = List.of(new Ticket("T1", mutableNotes));

mutableNotes.add("updated");

System.out.println(tickets.getFirst().notes()); // [updated]
~~~

To achieve deeper immutability, you must also control nested elements/components, usually via a record constructor that validates and creates appropriate copies. **List.copyOf** only snapshots the outer structure; it does not clone the elements.

## 15. Ordering guarantees, equality, and hashCode

A collection may **be ordered** or **guarantee no order**. This property affects JSON serialization, logging, checksum calculation, snapshot tests, and communication with other services.

- **List** compares equality by **order and element at each position**.
- **Set** compares based on **element membership**, not iteration order.
- **Map** compares based on **key/value mappings**, not iteration order.
- **HashSet/HashMap** promise no stable order across runs or structural changes.
- **LinkedHashSet/LinkedHashMap** have encounter order; TreeSet/TreeMap have sorted order.

If you use an object as an element in a HashSet or a key in a HashMap, **equals** and **hashCode** must obey a consistent contract. Do not mutate fields participating in equals/hashCode while the object is inside a hash-based Set/Map.

~~~java
record UserId(String value) {}

Map<UserId, String> users = new HashMap<>();
users.put(new UserId("u-1"), "Lan");

System.out.println(users.get(new UserId("u-1"))); // Lan
~~~

Records are suitable as keys when the components participating in equality have stable values. However, a record containing a mutable List can still pose risks if that component is modified after the record is used as a key. Records do not automatically guarantee deep immutability.

## 16. Null and special return values

Null policies are **not identical** across implementations.

| Structure | Null |
|---|---|
| **ArrayList** | Can contain null |
| **HashSet** | Can contain one null |
| **HashMap** | Can have one null key and multiple null values |
| **ArrayDeque** | Disallows null |
| **PriorityQueue** | Disallows null |
| **ConcurrentHashMap** | Disallows null keys or null values |
| **List.of / Set.of / Map.of** | Disallow null |
| **TreeSet / TreeMap** | Depends on comparison rules, Comparator, and implementation; do not assume null support |

When using Queue, **poll()** returns null if empty; therefore, do not insert null as a data element into queue structures that disallow null. For Maps allowing null, **get() == null** could mean "missing key" or "key mapped to null"; check **containsKey** as well if you need to distinguish.

To represent "present or absent result", you can use Optional at method return boundaries where appropriate. There is no need to wrap every collection element in Optional just to work around an unclear null contract.

## 17. Iterating, removing during iteration, and collection views

Iterating with enhanced for:

~~~java
List<String> words =
    new ArrayList<>(List.of("alpha", "beta", "gamma"));

for (String word : words) {
    System.out.println(word);
}
~~~

If you need conditional removal, **removeIf** is usually clear:

~~~java
words.removeIf(word -> word.startsWith("b"));
System.out.println(words); // [alpha, gamma]
~~~

Or use an iterator and **iterator.remove()** itself when supported by the implementation:

~~~java
Iterator<String> it = words.iterator();

while (it.hasNext()) {
    if (it.next().equals("gamma")) {
        it.remove();
    }
}
~~~

Do not structurally modify an ArrayList using **list.remove(...)** while iterating with an enhanced for loop. Many iterators are **fail-fast** and may throw ConcurrentModificationException when detecting invalid modifications. This is a best-effort bug-detection mechanism, **not** a thread-safety guarantee.

For views such as **subList**, **reversed**, or **Map.keySet()**, read the documentation of each type to know which modifications are allowed and whether they propagate to the source. When you need an independent snapshot, use an appropriate copy factory.

## 18. Stream and Collection complement each other

**Collection** stores and manages elements; **Stream** describes a data-processing pipeline from a source. A Stream is not a collection and is not designed to be reused after a terminal operation.

~~~java
List<String> names = List.of("An", "Binh", "Anh", "Lan");

List<String> selected = names.stream()
    .filter(name -> name.startsWith("A"))
    .map(String::toUpperCase)
    .toList();

System.out.println(selected); // [AN, ANH]
~~~

**Stream.toList()** returns an unmodifiable List. If you need a mutable list for further additions/removals, create a copy:

~~~java
List<String> editable = new ArrayList<>(selected);
editable.add("ANNA");
~~~

Collecting into a Set:

~~~java
Set<String> unique = names.stream()
    .map(String::toLowerCase)
    .collect(java.util.stream.Collectors.toSet());
~~~

Do not rely on the iteration order of the Set created by **Collectors.toSet()**. If order is part of the contract, specify the target collection explicitly:

~~~java
Set<String> orderedUnique = names.stream()
    .collect(java.util.stream.Collectors.toCollection(LinkedHashSet::new));
~~~

For Map, collecting may encounter duplicate keys. When using **Collectors.toMap**, define a duplicate-key handling policy (such as a merger function) to avoid unexpected errors.

## 19. Collections and multithreading

**ArrayList**, **HashMap**, **HashSet**, **ArrayDeque**, and standard implementations are **not inherently safe** for concurrent modifying access from multiple threads. Putting **final** on the reference variable does not make the collection thread-safe either.

If you need to share data, the choice depends on the usage model:

- **Immutable/unmodifiable snapshot**: suitable for configuration data or unchanging lists shared across threads, provided the elements themselves are safe to share.
- **ConcurrentHashMap**: suitable for concurrent map access/updates; does not accept null.
- **BlockingQueue** such as **LinkedBlockingQueue** or **ArrayBlockingQueue**: suitable for producer/consumer communication with blocking capability when empty or full.
- **ConcurrentLinkedQueue**: lock-free queue for suitable multithreaded scenarios.
- **Collections.synchronizedList(...)**: synchronized wrapper for individual operations, though external locking is still required during iteration per the wrapper's contract.

Example safely updating a counter using ConcurrentHashMap:

~~~java
java.util.concurrent.ConcurrentMap<String, Integer> counts =
    new java.util.concurrent.ConcurrentHashMap<>();

counts.merge("request", 1, Integer::sum);
counts.merge("request", 1, Integer::sum);

System.out.println(counts.get("request")); // 2
~~~

Methods such as **merge** and **compute** on ConcurrentHashMap are atomic at the operation level per the implementation's contract. This does not automatically make a sequence of multiple operations across multiple keys transactional.

With regular Maps, a **get + put** sequence is not atomic. Even if each individual read/write looks simple, multiple threads can cause lost updates. Explicitly define the required level of synchronization rather than arbitrarily swapping ArrayList for a concurrent collection without reviewing the access contract.

## 20. Complete example: processing products, queues, and statistics

The following example combines several interfaces in a small task. Save it to **ModernCollectionsDemo.java** to run with JDK 27.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.SequencedMap;
import java.util.SequencedSet;

public class ModernCollectionsDemo {
    record Job(String id, int priority) {}

    public static void main(String[] args) {
        // List: ordered, allows duplicates
        List<String> products =
            new ArrayList<>(List.of("PEN", "BOOK", "PEN"));

        products.addLast("RULER");
        System.out.println("Products: " + products);
        System.out.println("Last product: " + products.getLast());

        // SequencedSet: iterates in encounter order, deduplicates
        SequencedSet<String> unique = new LinkedHashSet<>(products);
        System.out.println("Unique products: " + unique);
        System.out.println("Reverse unique: " + unique.reversed());

        // Deque: FIFO pending queue
        Deque<String> pending = new ArrayDeque<>(unique);
        System.out.println("Next: " + pending.pollFirst());
        System.out.println("Remaining: " + pending);

        // SequencedMap: counts occurrences and preserves key order
        SequencedMap<String, Integer> quantities = new LinkedHashMap<>();
        for (String product : products) {
            quantities.merge(product, 1, Integer::sum);
        }
        System.out.println("Quantities: " + quantities);
        System.out.println("First entry: " + quantities.firstEntry());

        // PriorityQueue: takes the highest-priority job first
        PriorityQueue<Job> jobs = new PriorityQueue<>(
            Comparator.comparingInt(Job::priority).reversed()
        );
        jobs.offer(new Job("prepare-shipment", 20));
        jobs.offer(new Job("security-check", 90));
        jobs.offer(new Job("notify-customer", 10));

        while (!jobs.isEmpty()) {
            System.out.println("Run: " + jobs.poll().id());
        }
    }
}
~~~

Compile and run:

~~~bash
javac ModernCollectionsDemo.java
java ModernCollectionsDemo
~~~

The output is predictable because wherever order is needed, structures with encounter order or an explicit Comparator were chosen:

~~~text
Products: [PEN, BOOK, PEN, RULER]
Last product: RULER
Unique products: [PEN, BOOK, RULER]
Reverse unique: [RULER, BOOK, PEN]
Next: PEN
Remaining: [BOOK, RULER]
Quantities: {PEN=2, BOOK=1, RULER=1}
First entry: PEN=2
Run: security-check
Run: prepare-shipment
Run: notify-customer
~~~

**Explanation of choices:**

1. List preserves the input data, including the product PEN appearing twice.
2. LinkedHashSet deduplicates while still maintaining first-appearance order.
3. ArrayDeque provides a FIFO queue without needing indexed access.
4. LinkedHashMap records occurrence counts while preserving the order keys were first inserted.
5. PriorityQueue retrieves the job with the higher priority number first thanks to the reversed Comparator.

If only HashSet and HashMap had been used, the iteration order of the results would no longer be guaranteed. This is an important design difference when writing tests or producing machine-readable output.

## 21. Common mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| HashSet/HashMap output order changes | Hash-based collections do not guarantee encounter order | Use LinkedHashSet/LinkedHashMap or a sorted variant |
| Set drops duplicate elements | Set models uniqueness | Use List if occurrence count has meaning |
| Queue yields elements in wrong order | PriorityQueue is not FIFO | Choose ArrayDeque if FIFO is needed |
| **poll()** returns null | Queue is empty | Handle empty state or use remove() when empty is an error |
| **getFirst()** throws NoSuchElementException | Sequenced collection is empty | Check isEmpty() or use a null-returning API if available |
| **UnsupportedOperationException** on add | Unmodifiable collection | Create a mutable ArrayList/HashSet/HashMap if modification is needed |
| **ConcurrentModificationException** during iteration | Direct structural modification while iterator is active | Use removeIf/Iterator.remove or appropriate synchronization rules |
| HashMap cannot find key after object mutation | Mutable key altered equals/hashCode | Use immutable keys |
| **get() == null** cannot distinguish states | Map allows null values | Use containsKey or change the data policy |
| **Collectors.toMap** fails on duplicate keys | Missing merge policy | Provide an explicit merger function |
| Using reversed view as a copy | reversed() is a view | Create a copy when a snapshot is needed |
| Using ArrayList as a stack removing from head repeatedly | remove(0) shifts elements | Use ArrayDeque |
| Race condition when modifying HashMap | Standard Map is not safe for multiple threads | Use ConcurrentHashMap or appropriate synchronization |

## 22. Practice exercises

**Exercise 1 — Choosing the right structure:** Receive a list of product codes that may contain duplicates. Produce three results: a List keeping everything, a Set keeping only unique values, and a unique list that preserves first-appearance order. Explain the chosen implementations.

**Exercise 2 — FIFO and priority:** Simulate a queue of 10 jobs using ArrayDeque, then simulate it again with PriorityQueue using `record Job(id, priority)`. Compare the order in which jobs are retrieved by `poll()`.

**Exercise 3 — Map and statistics:** Count visits by URL. Use **merge** to accumulate, **entrySet** to output a report, and **containsKey** to distinguish unseen keys.

**Exercise 4 — Sequenced Collections:** Create a LinkedHashSet of five statuses. Use `getFirst`, `getLast`, `addFirst`, and `reversed`, then verify that the reversed result is a view rather than a snapshot.

**Exercise 5 — Data safety:** Compare `List.copyOf(source)` and `Collections.unmodifiableList(source)` when modifying `source`. Then place a mutable element inside `List.copyOf` and describe the limits of immutability.

**Exercise 6 — Concurrent Map:** Use multiple threads to increment the same counter by key; compare updating with **get + put** on HashMap versus **merge** on ConcurrentHashMap. Do not rely on a lucky run of a program with a data race to conclude that it is safe.

## 23. Checklist for choosing collections in Java 27

- [ ] Determine whether the data needs **ordering**, **uniqueness**, **FIFO/LIFO**, **priority**, or **key lookup**.
- [ ] Declare variables with the appropriate interface; avoid implementation coupling when unnecessary.
- [ ] Prefer ArrayList for general lists and ArrayDeque for single-threaded queues/stacks.
- [ ] Use HashSet/HashMap only when iteration order is not required.
- [ ] Use LinkedHashSet/LinkedHashMap or Sequenced APIs when encounter order matters.
- [ ] Use TreeSet/TreeMap if sorting or range queries are needed.
- [ ] Do not treat PriorityQueue as FIFO or assume its iterator yields priority order.
- [ ] Explicitly decide policies for null, duplicates, mutability, and empty cases.
- [ ] Distinguish unmodifiable views from snapshots, and shallow copies from immutable object graphs.
- [ ] Design stable equals/hashCode for Set elements and Map keys.
- [ ] Avoid improper collection modification during iteration.
- [ ] Choose concurrent collections when concurrent access is actually needed.
- [ ] Evaluate memory and actual operation costs, not just Big-O on paper.
- [ ] Test empty sets, duplicate elements, null, iteration order, snapshots/views, and multithreaded access where relevant.

**Conclusion:** In Java 27, a good collection design is built from **data contracts**, not just class names. List preserves order and duplicates; Set protects uniqueness; Queue/Deque defines work retrieval order; Map handles key/value mappings. The **SequencedCollection**, **SequencedSet**, and **SequencedMap** interfaces add a unified API for encounter order, while concrete implementations determine cost, mutability, and concurrency guarantees. Choosing correctly from the start makes code clear, predictable, and maintainable.

## References

- [Java SE 27 — Collections Framework overview](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/doc-files/coll-overview.html): concepts and overall structure.
- [Java SE 27 — Collection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html): basic methods and optional operations.
- [Java SE 27 — List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): positional lists and SequencedCollection methods.
- [Java SE 27 — Set](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): uniqueness contract.
- [Java SE 27 — Queue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Queue.html): offer/add, poll/remove, peek/element.
- [Java SE 27 — Deque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html): double-ended queue.
- [Java SE 27 — Map](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): key/value mappings.
- [Java SE 27 — SequencedCollection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedCollection.html), [SequencedSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedSet.html), [SequencedMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedMap.html): encounter order, head/tail operations, and reversed views.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): design motivation and standardization scope since Java 21.
