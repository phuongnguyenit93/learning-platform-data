# Impact of collections, boxing, and strings on heap size

A data structure may hold little business data yet consume far more heap than expected. An `ArrayList<Integer>` does not store `int` values contiguously like an integer array; it holds an array of references and typically references many wrapper objects. A `HashMap` adds a bucket table and nodes for every entry. A string can consist of a `String` object, a byte or char storage area, and other references in the object graph. When these structures are created per request or retained in a long-lived cache, the cost can grow substantially.

To manage heap effectively, examine both the logical data and how Java represents it. Collections affect object count, backing storage size, and excess capacity. Boxing turns primitives into wrapper objects and can generate heavy allocation. Immutable strings allow safe sharing, yet concatenation, splitting, and conversions can produce many temporary strings or arrays. Proper optimization must be grounded in object graph size, lifecycle, and measured metrics.

## 1. Understanding the heap footprint of a data structure

The heap holds objects and arrays allocated at runtime. An object typically has a JVM-managed header, object fields, and padding for alignment. An array has a header plus element storage. Actual sizes depend on the JVM, architecture, runtime flags, compressed references, alignment, and data types.

Therefore, do not memorize a fixed byte count for every Java object. Two machines running the same source code can have different layouts if their JVMs or configurations differ. When estimating, first identify the components making up the object graph; then measure on the exact JDK and production configuration.

### 1.1. Shallow size and retained size

Two concepts are commonly used when analyzing heap:

- **Shallow size:** the size of the object or array itself, excluding objects referenced from it.
- **Retained size:** the amount of heap that could be reclaimed if that object and objects kept alive solely through it were no longer reachable.

For example, an `ArrayList` has a relatively small shallow size, yet it references a backing array; elements in that array can in turn reference thousands of other objects. The retained size of the list can be much larger than its shallow size.

```text
ArrayList
   |
   v
Object[] backing array
   |       |       |
   v       v       v
  Item    Item    Item
   |               |
   v               v
 detail          detail
```

When investigating the heap, do not look only at the root object's size. Inspect reference paths, counts of objects of the same type, and which objects keep them alive.

### 1.2. Object count also matters

A million small objects can create more overhead than a few large arrays holding the same payload data. Each individual object carries a header, references, and management overhead. A high object count also forces GC to traverse and process more nodes in the object graph.

Conversely, cramming all data into one giant array is not always better. Large arrays can raise peak allocation, keep large memory regions alive longer, and make lifecycle separation harder. Balance object count, locality, mutability, and reclamation behavior.

## 2. How do collections store data?

Java collections typically store references to objects rather than embedding object payloads directly inside the collection structure. With generic collections like `List<E>` or `Map<K,V>`, elements are references to objects. This matters significantly when elements are wrappers, Strings, or business objects.

### 2.1. `ArrayList`: backing array and excess capacity

`ArrayList` manages a backing array holding references to elements. `size` is the current element count; `capacity` is the number of slots the backing array can hold before needing to grow.

```java
List<String> names = new ArrayList<>();
names.add("An");
names.add("Binh");
names.add("Chi");
```

With three elements, the list holds a backing array with at least three slots, though capacity can exceed size. Unused slots are normally `null`, still occupying space in the array because the array is allocated according to capacity.

When adding elements beyond capacity, the implementation must allocate a larger backing array and copy references to the new array. During resizing, the old and new arrays can coexist until the old array becomes unreachable and is reclaimed by GC. This creates peak memory and allocation traffic.

In common OpenJDK releases, `ArrayList` typically grows capacity by a growth factor, though growth details are an implementation detail and subject to change. Do not rely on a fixed ratio in application logic.

If the expected element count is known upfront, an appropriate initial capacity can be provided:

```java
int expectedItems = 500;
List<String> names = new ArrayList<>(expectedItems);
```

This reduces resizes and copies. However, giving an oversized capacity to a list that usually holds only a few items retains many unnecessary reference slots. Choose capacity based on the actual size distribution rather than rare maximums.

### 2.2. `LinkedList`: node and reference overhead

`LinkedList` typically represents each element with a separate node. Each node holds a reference to the element, the previous node, and the next node. The list also holds references to the head and tail.

```text
LinkedList
  first ------------------------------+
                                      v
                                  Node A
                              item | prev | next
                                             |
                                             v
                                          Node B
                                      item | prev | next
                                                 |
                                                 v
                                              Node C
```

For each element, beyond the payload object there is a node and linking references. Many small scattered objects also yield poorer locality than a contiguous backing array. Traversing the list can trigger frequent pointer chasing and cache misses.

`LinkedList` can fit certain head/tail operations when a node position is already held, but do not choose it merely assuming insertion/deletion is always cheaper than `ArrayList`. Index-based lookup still requires node traversal; allocating a node per element also carries heap cost. For workloads focused on iteration and indexed access, array-based collections generally offer better locality.

### 2.3. `HashMap`: table, nodes, and load factor

A `HashMap` typically consists of a bucket table and entry nodes. Each entry must store the hash, key reference, value reference, and link to the next entry in the bucket on collision. Under high collision cases, implementations may convert a bucket into a tree structure.

```text
HashMap
  table
   |
   +--> bucket 0 --> Node(hash, key, value, next)
   +--> bucket 1 --> null
   +--> bucket 2 --> Node --> Node
   +--> bucket 3 --> null
   +--> ...
```

Therefore, one mapping costs more than just the key and value sizes. It also incurs entry node and table costs. If the key is a String and the value is an Integer, the object graph includes those corresponding objects as well.

`load factor` controls how full the table gets before resizing. A lower load factor creates more empty buckets while reducing collisions; a higher load factor reduces table size at the risk of higher collisions and lookup cost. On resize, a new table is allocated and entries are redistributed. During the transition, peak heap can exceed the steady-state level.

If the expected mapping count is known, picking a suitable initial capacity can reduce resizing. However, the constructor's input capacity does not necessarily equal the exact final bucket count because the implementation may round up to an internal table size. Use the API per JDK documentation and measure on the running version.

In common JDK implementations, `HashSet` uses an internal `HashMap` to store elements, so each element also incurs the map structure cost. This is an implementation detail, not a storage guarantee for every implementation. `LinkedHashMap` stores additional order links between entries. `TreeMap` uses tree nodes with parent/child and tree-balancing references. These structures carry different costs; choose based on access and ordering needs rather than just API names.

### 2.4. Comparing several collections

| Collection | Common storage layout | Notable heap costs |
| --- | --- | --- |
| `ArrayList<E>` | Array of references | Excess capacity, backing array, resizing, and copying |
| `LinkedList<E>` | Doubly linked nodes | A separate node per element and multiple references |
| `HashMap<K,V>` | Bucket table and entry nodes | Table, nodes, key/value objects, capacity, and resizing |
| `HashSet<E>` | Internal map to store elements | Entry nodes and table even when storing only a set of values |
| `LinkedHashMap<K,V>` | Hash table plus order links | Previous/next link references for every entry |
| `TreeMap<K,V>` | Balanced search tree | Tree nodes and link references |
| `ArrayDeque<E>` | Circular array of references | Excess capacity and resizing; avoids a node per element |

No single collection is the most memory-efficient for every workload. Consider element count, access pattern, insertion/deletion frequency, ordering requirements, and data lifecycle.

## 3. Boxing: when primitives become objects

Java has primitive types like `int`, `long`, `double` and corresponding wrapper types like `Integer`, `Long`, `Double`. Boxing converts a primitive into a wrapper object; unboxing extracts the primitive value from a wrapper.

```java
int count = 42;
Integer boxed = count; // boxing
int again = boxed;     // unboxing
```

Primitives can be stored directly in fields or primitive arrays. Wrappers are objects, so they have headers, value fields, and may require alignment. When using generic collections, primitives usually have to be boxed because generic type parameters do not accept primitives.

### 3.1. `int[]` and `Integer[]`

Compare two ways of storing the same sequence of values:

```java
int[] primitiveValues = new int[1_000_000];
Integer[] boxedValues = new Integer[1_000_000];
```

`int[]` directly stores contiguous int values in the array region. `Integer[]` holds one million references. If slots are populated with distinct wrapper objects, the heap also contains the corresponding `Integer` objects.

| Storage approach | Main heap components | Characteristics |
| --- | --- | --- |
| `int[]` | One array holding primitive values | Contiguous data, no wrapper object per element |
| Empty `Integer[]` | One array holding references | Slots are initially `null` |
| Populated `Integer[]` | Reference array and referenced wrappers | More objects; may share some cached wrappers |
| `List<Integer>` | Collection, backing array, and wrapper objects | Adds collection and boxing overhead |

If an application stores millions of integers, the difference between a primitive array and a wrapper collection can be substantial. However, primitive arrays do not provide all collection features and cannot represent `null` as a distinct state. Choose based on data semantics.

### 3.2. Autoboxing can hide allocations

The compiler inserts boxing automatically in many expressions:

```java
List<Integer> values = new ArrayList<>();
for (int i = 0; i < 1_000_000; i++) {
    values.add(i); // int is boxed into Integer
}
```

The source code has no `new Integer` keyword, yet it can still allocate wrapper objects. The JIT sometimes eliminates allocations if objects do not escape scope or can be optimized via escape analysis, but do not assume all boxing is eliminated. When wrappers are stored in a collection or returned outward, the objects usually escape and must exist long enough.

### 3.3. Wrapper caches and their limits

Java caches certain wrapper values. For example, `Integer.valueOf()` guarantees caching values from -128 to 127; implementations may cache additional values. Some other wrappers also maintain caches according to their contracts or implementations.

Therefore, not every boxing operation definitely creates a new object. Yet one should not rely on the cache for heap sizing with large datasets or arbitrary values. Elements outside the cache can create individual wrappers, while cached elements share references to cached objects rather than creating new ones.

Do not compare wrappers with `==` to test value equality. `==` compares object identity; use `equals()` or unbox when semantics call for it.

### 3.4. Boxing in maps and arithmetic

A common pattern is frequency counting:

```java
Map<String, Integer> counts = new HashMap<>();
for (String word : words) {
    counts.put(word, counts.getOrDefault(word, 0) + 1);
}
```

On every update, the `int` value is unboxed from `Integer`, incremented by one, and boxed again for storage. With large datasets, wrapper allocation can generate churn. `getOrDefault` also returns an `Integer`, so boxing/unboxing happens in the expression as well.

For very large counting workloads, consider primitive-specialized maps from an appropriate library or a specialized storage design. Specialized libraries have their own APIs and trade-offs; evaluate dependencies, semantics, maintainability, and benchmarks before replacing standard collections.

### 3.5. Boxing in the Stream API

Pipelines using `Stream<Integer>` can create wrappers when converting from primitive streams:

```java
int total = values.stream()
        .mapToInt(Integer::intValue)
        .sum();
```

If the data source is primitive, use `IntStream`, `LongStream`, or `DoubleStream` to avoid unnecessary boxing:

```java
int total = IntStream.range(0, 1_000_000)
        .filter(value -> value % 2 == 0)
        .sum();
```

Operations like `mapToInt`, `mapToLong`, and `mapToDouble` convert to primitive streams. Conversely, `boxed()` creates a wrapper pipeline and can raise allocations if elements are materialized or escape.

## 4. String and heap footprint

`String` is an immutable object. In modern JDKs, a String usually holds metadata and a reference to a byte array backing storage; the exact storage representation depends on the JDK version. Prior to Java 9, common implementations used `char[]`. Since Java 9, Compact Strings can use one byte per character if the content fits Latin-1, or two bytes per UTF-16 code unit when required.

Do not estimate every String using a fixed byte count per character. Footprint also includes the object header, array header, alignment, coder/metadata, and content. Non-Latin-1 characters may need UTF-16 encoding; some Unicode characters are represented as surrogate pairs.

### 4.1. Many identical strings

If an application creates many Strings with identical content, each String object adds overhead. Depending on how they are created and the JDK, backing storage may be shared or copied; do not assume identical strings automatically share all storage.

Example:

```java
List<String> statuses = new ArrayList<>();
for (int i = 0; i < 100_000; i++) {
    statuses.add(new String("ACTIVE"));
}
```

This pattern intentionally creates many String objects with identical content and should not be used when distinct identity is unnecessary. In application code, avoid creating new objects merely to represent a literal that can already be reused. However, do not automatically intern every input string either: user-supplied strings with high cardinality can increase lookup overhead and the number of canonical strings referenced by the application. Interned strings can still be reclaimed when no strong references remain in compliant JVM implementations; do not treat the pool as permanent storage.

### 4.2. `substring()` and backing storage

Older JDKs used a `substring()` implementation that shared the original String's character array. This could let a tiny substring keep a huge original array alive long-term. Starting in Java 7 update 6, standard implementations switched to copying the substring's content; modern JDKs continue with byte-array and Compact Strings implementations.

Importantly, do not infer substring memory behavior from very old JDKs. Check your actual runtime version. For large datasets, creating many substrings can still allocate many String objects and separate backing arrays, causing allocation and retained heap if held.

### 4.3. String concatenation in loops

Strings are immutable: each concatenation semantically creates a new result. The following pattern can create many intermediate Strings and copy content repeatedly:

```java
String result = "";
for (String part : parts) {
    result += part;
}
```

If the element count is large, total copied characters can grow quadratically beyond the final result length. The compiler may optimize concatenation expressions in some contexts, yet you should not rely on optimizing repeated `+=` inside a loop.

Use `StringBuilder` to accumulate content:

```java
StringBuilder builder = new StringBuilder();
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

`StringBuilder` holds a resizable buffer. When full, it allocates a larger buffer and copies data. If the result size can be estimated, picking an appropriate initial capacity reduces resizing. However, an overly large capacity retains excess memory throughout the builder's lifetime.

For simple concatenation expressions, compilers can typically use appropriate JDK optimizations. The main concern is repeated concatenation inside loops or pipelines creating many temporary strings; measure allocations rather than mechanically replacing every `+`.

### 4.4. `split`, `format`, and data conversions

Convenience APIs can allocate many objects:

- `String.split()` uses regular expressions and returns a String array; compiling/applying regexes also carries cost.
- `String.format()` creates formatters and intermediate objects for formatting.
- Converting objects to Strings can create new strings and temporary buffers.
- Repeated parsing and serializing can generate many Strings even when logical data has not changed.

When processing large volumes of data, consider span-based parsers, reusable tokenizers, or operating directly on buffers. This approach is more complex and requires ensuring views into reused buffers are not retained.

### 4.5. String pool, `intern()`, and String deduplication

String literals are managed by the JVM via the string pool. `String.intern()` returns the canonical reference for a string's content per pool semantics. This can cut duplicate content copies in workloads with many repeated values.

However, calling `intern()` on arbitrary strings is not free. Pool lookups have cost; high-cardinality strings still need management and can cause memory pressure. Consider interning only when data has a relatively small set of repeated values and both lifecycle and benefits have been measured.

Some collectors, such as G1, support String deduplication to share backing storage between equal Strings. This feature does not merge all String objects into a single object; it targets reducing duplicate backing arrays. It carries CPU overhead and collector/JDK-dependent behavior, so benchmark and observe before enabling it.

## 5. When collections, boxing, and Strings combine

Costs often show up across the complete object graph rather than inside a single class.

For example, a `Map<String, Integer>` may contain:

- The `HashMap` table array.
- An entry node per mapping.
- String objects for keys and their backing storage.
- Integer wrappers for values when not hitting the shared wrapper cache.
- Domain objects or strings retained by keys/values.

If the map holds 500,000 mappings, total object count can far exceed 500,000. If each key comes from request parsing and stays in a long-lived cache, retained heap rises. If values are updated continuously via boxing, allocation rate can also climb even when mapping count stays constant.

### 5.1. Example: counting words in text

```java
Map<String, Integer> counts = new HashMap<>();

for (String word : text.split("\\s+")) {
    counts.merge(word, 1, Integer::sum);
}
```

This concise snippet can allocate:

1. Regex processing and the result array from `split()`.
2. A String object per token, depending on implementation and operations.
3. `HashMap` entry nodes and table capacity.
4. `Integer` wrappers for updated counts.
5. Temporary objects inside the processing pipeline.

For large text, allocations can be reduced with a range-based tokenizer, avoiding retaining unnecessary tokens, sizing capacity from expected unique words, and using a primitive-specialized counter map if profiling proves boxing is a bottleneck. Do not optimize before knowing which part consumes the most heap or CPU.

### 5.2. Example: caching request data

A `Map<String, List<Integer>>` cache can retain a graph of String keys, map entries, list objects, backing arrays, and many Integer wrappers. If each request adds a new list without eviction or bounds, retained heap grows over time.

For caches, monitor:

- Entry count and average elements per entry.
- Total capacity of backing arrays versus actual size.
- Duplicate key/value rate and payload sizes.
- Retained size via the dominator tree.
- TTL, eviction, and growth rate over time.

A high cache hit rate does not prove the cache is properly sized. A cache can boost hit rate by keeping almost everything while blowing through heap limits. Balance hit rate, memory budget, and data recomputation cost.

## 6. Estimating footprint with a component model

There is no single formula for every collection because object layout depends on the JVM and implementation. However, a component model helps identify what to measure.

For an `ArrayList<Integer>` with `N` elements, approximate footprint consists of:

\[
M \approx M_{list} + M_{referenceArray}(capacity) + M_{wrappers} + M_{otherGraph}
\]

Where:

- `M_list`: list object and management fields.
- `M_referenceArray`: backing array sized by capacity, not size.
- `M_wrappers`: actual Integer objects referenced and not shared.
- `M_otherGraph`: additional objects referenced by elements, if any.

For `HashMap<String,Integer>`:

\[
M \approx M_{map} + M_{table} + N \times M_{entry} + M_{keys} + M_{values} + M_{otherGraph}
\]

These formulas break down components rather than computing exact byte counts. If keys or values are shared, do not double-count the same object when estimating retained heap. When multiple objects are reachable from multiple roots, retained size must be analyzed via the heap graph rather than mechanically summing shallow sizes.

### 6.1. Qualitative comparison example

Suppose one million integers need to be stored:

| Storage approach | Main structures | Overhead sources |
| --- | --- | --- |
| `int[]` | One primitive array | Array header and alignment |
| `Integer[]` | One reference array and referenced wrappers | Reference slots and wrapper objects |
| `ArrayList<Integer>` | List object, backing reference array, and wrappers | All overhead of `Integer[]` plus list and excess capacity |
| Specialized primitive int list | List structure and primitive backing array | Excess capacity, but no wrapper per value |

In workloads that merely store and iterate over integers, `int[]` or primitive collections usually save heap and improve locality. If generic collection semantics, nullability, or API compatibility are required, wrapper collections may still be appropriate. Decisions should weigh conversion costs and code complexity.

## 7. Allocation churn differs from retained heap

A structure may not hold heap for long yet still generate massive allocation. For instance, string concatenation or boxing inside a loop can allocate temporary objects that become unreachable immediately. GC can reclaim them, yet still consumes CPU to handle allocations and collections.

Conversely, a cache or static collection might create objects only once while keeping them alive for a long time. That is a retained heap issue rather than necessarily a high allocation rate.

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| High allocation rate, stable post-GC heap | Many temporary objects from boxing, Strings, or collection resizing | Allocation profile and bytes/request |
| Steadily rising post-GC heap | Collections/caches retaining data long-term, unremoved references | Heap dump, dominator tree, and GC roots |
| Peak heap spikes during load bursts | Resizing backing arrays/tables or concurrent requests creating structures | Capacity, concurrency, and allocation timeline |
| Rising GC CPU with little change in live set | High churn from short-lived objects | JFR allocations, GC logs, and hot allocation sites |
| One collection holds most of the heap | Large cache or graph held by a root | Retained size, key/value cardinality, and eviction |

Do not conclude a "leak" merely because committed heap does not drop immediately after GC. The JVM may keep committed heap regions for reuse. Observe post-collection live set, reference paths, and trends across multiple cycles.

## 8. Measuring collection and object graph footprint

### 8.1. Java Object Layout (JOL)

JOL inspects object layout and footprint on a running JVM. It is useful for checking shallow sizes of classes, arrays, and graphs in a specific configuration.

Illustrative example:

```java
System.out.println(ClassLayout.parseInstance(new ArrayList<>()).toPrintable());
System.out.println(GraphLayout.parseInstance(values).toFootprint());
```

`ClassLayout` focuses on a single instance's layout; `GraphLayout` traverses the graph reachable from a root. Results depend on JDK, VM options, and the current object graph. When measuring collections, populate representative data and record size/capacity rather than measuring empty collections alone.

### 8.2. Heap dumps and Eclipse MAT

Heap dumps let you analyze the object graph after the application has run. In Eclipse Memory Analyzer Tool (MAT), you can use:

- Histogram to view counts and shallow heap by class.
- Dominator Tree to find objects holding large retained heap.
- Paths to GC Roots to find why objects remain reachable.
- Group by class/package to locate collections, wrappers, or Strings appearing frequently.

When seeing millions of `Integer`, `String`, `HashMap$Node`, or arrays, trace back to the collections or requests creating them. A high-count class is not automatically a problem if objects are short-lived and heap is stable; combine allocation and retained size.

### 8.3. Java Flight Recorder and GC logs

Java Flight Recorder (JFR) can record allocations by class and call site over an observation window. It helps locate which code drives boxing, String creation, array copies, or collection resizing.

GC logs show collection frequency, pauses, heap occupancy, and live data trends. Correlate GC events with throughput, request rates, and allocation profiles to determine whether collection/string churn drives up GC costs.

### 8.4. Measuring with realistic load and lifecycles

Measurements must use production-like data:

1. Representative element counts and key/value sizes.
2. Distribution of collection sizes, not only averages.
3. Duplicate data rate and distinct value count.
4. Concurrent requests and collections created per request.
5. How long collections remain on the heap.
6. Behavior when load rises and subsides.

Measure both steady-state and peak. An `ArrayList` with huge capacity may not be alarming if it exists only for a short bounded batch; the same structure stored in a static cache affects footprint long-term.

## 9. Techniques to reduce heap when using collections

### 9.1. Choose collections for actual operations

- Use `ArrayList` for data primarily iterated or accessed by index.
- Use `ArrayDeque` for queues/stacks needing both-end operations instead of allocating a node per element.
- Use `HashMap` when key lookup is needed without ordering requirements.
- Use `LinkedHashMap` when preserving order or implementing access-order caches, accounting for extra link costs.
- Use `TreeMap` when key ordering or range queries are needed, accepting tree node overhead.
- Use primitive collections for large numerical datasets when boxing is proven significant.

### 9.2. Pick sensible initial capacities

If expected element count is known, setting an appropriate capacity reduces resizing. With `HashMap`, compute capacity taking load factor and internal table rounding into account. Do not set initial capacity to an extreme maximum solely to avoid every resize if most instances are small.

With `ArrayList`, capacity should match common element counts. If the distribution is long-tailed, choose the common size and allow growth in rare cases.

### 9.3. Reduce unnecessary collection copies

Operations like `new ArrayList<>(source)`, `toList()`, or `toArray()` can create extra collections or arrays. The `new ArrayList<>(source)` constructor copies references rather than cloning element objects. Some APIs return views while others return copies; read semantics rather than guessing from names. For example, `subList()` returns a view of the original list; holding a small view can keep the large list and its backing array alive long-term. `Arrays.asList()` likewise creates a list view backed by the passed array.

Avoid creating an intermediate collection solely to pass data to the next method if an iterator, callback, or batch processing works instead. However, do not share a mutable collection across multiple components just to save one copy if doing so makes ownership and concurrency unsafe.

### 9.4. Bound collections that grow with load

Caches, queues, and result lists need bounds on element count or total bytes. An unbounded queue can keep requests, Strings, wrappers, and business objects alive when consumers slow down.

For caches, configure TTL, eviction, and maximum size. For queues, set capacity, deadlines, and full-queue policies. If payload sizes vary widely, bounding by element count alone may be insufficient; track total retained data bytes.

## 10. Techniques to reduce boxing

- Use primitive arrays when storing large volumes of numeric values without needing null.
- Use `IntStream`, `LongStream`, `DoubleStream` for primitive numeric pipelines.
- Avoid converting back and forth between primitives and wrappers inside hot loops.
- Inspect generic APIs that force boxing; consider primitive-specialized APIs if profiling proves a benefit.
- Avoid storing wrapper objects in maps/lists when suitable specialized structures exist.
- Use `equals()` instead of `==` when comparing wrapper values.
- Do not rely on wrapper caches to guarantee zero allocation.

Some APIs require wrappers to represent `null`, support generics, or match framework compatibility. Do not force everything to primitives if semantics require distinguishing "no value" from a default value. `OptionalInt`, `OptionalLong`, or appropriate domain types may be used, while also evaluating allocation and API ergonomics.

## 11. Techniques to reduce String allocations

- Avoid creating new Strings when existing literals or immutable data can be reused.
- Use `StringBuilder` for repeated concatenation in loops or when building multi-part results.
- Choose an appropriate initial capacity for builders when estimates are available.
- Avoid `split()` or `String.format()` on hot paths if simpler parsing works.
- Do not call `intern()` broadly on high-cardinality input strings.
- Enable String deduplication only after measuring benefits and costs on the target collector/JDK.
- Limit sizes and retention times of Strings in caches or request contexts.
- Avoid holding an entire text payload if only a slice is needed; process via streams or buffers where suitable.

String immutability aids safe sharing and reduces concurrency bugs. Optimizations should target unnecessary copies and temporary strings without hurting clarity or making manual buffer management overly complex.

## 12. Combined example: optimizing a numeric and text processing pipeline

Suppose a service reads lines of text, counts code occurrences, and returns the combined output. A straightforward implementation might use `split`, `HashMap<String,Integer>`, and repeated String concatenation:

```java
Map<String, Integer> counts = new HashMap<>();
String output = "";

for (String line : lines) {
    for (String token : line.split(",")) {
        counts.put(token, counts.getOrDefault(token, 0) + 1);
        output += token;
    }
}
```

Under large workloads, this code can create many token Strings, arrays from `split`, Integer wrappers when updating counts, map entry nodes, and intermediate Strings when concatenating output.

An improved direction could be:

```java
String[] lines = {"A,B,A", "C,A"};
int expectedDistinctCodes = 3;
int initialCapacity = (int) Math.ceil(expectedDistinctCodes / 0.75d);
Map<String, Integer> counts = new HashMap<>(initialCapacity);
StringBuilder output = new StringBuilder();

for (String line : lines) {
    int start = 0;
    for (int i = 0; i <= line.length(); i++) {
        if (i == line.length() || line.charAt(i) == ',') {
            String token = line.substring(start, i);
            counts.merge(token, 1, Integer::sum);
            output.append(token);
            start = i + 1;
        }
    }
}
```

This version avoids the String array from `split()` and repeated `+` concatenation. It still creates String tokens, boxes counts, and needs map entries. If profiling shows those parts are significant, you can switch to a span-based tokenizer or primitive counter map.

In the example, `initialCapacity` is estimated from expected mappings and the default load factor of 0.75. `HashMap` may round the internal table size up appropriately; this reduces resize likelihood without guaranteeing the bucket count equals `initialCapacity`. For very large counts, check numeric bounds and memory limits before allocating.

Do not claim the second version is always faster or uses less heap for every input. `substring()` still creates results in modern implementations; if tokens are numerous and short, token allocation may remain significant. Benchmark with real data distributions and compare allocated bytes/request, peak heap, retained heap, CPU, and latency.

## 13. Workflow for investigating heap from collections, boxing, and Strings

When heap grows or GC runs heavily, investigate in this sequence:

1. **Identify symptoms:** post-GC heap rising, high allocation rate, rising peak heap, or p95/p99 impact.
2. **Gather data:** JFR allocation profile, GC logs, or heap dump under representative conditions.
3. **Spot prominent classes:** `Object[]`, `HashMap$Node`, wrapper classes, `String`, `byte[]`, or `char[]`.
4. **Find owners:** use the dominator tree and paths to GC roots to determine which collection/cache/request retains the objects.
5. **Check capacity and cardinality:** compare size vs. capacity, distinct key counts, wrapper counts, and duplicate string ratios.
6. **Inspect call sites:** find `add`, `put`, boxing, `split`, String concatenation, formatting, and collection copies causing allocations.
7. **Apply one targeted change:** primitive storage, suitable capacity, fewer copies, or bounded caches/queues.
8. **Re-measure under the same workload:** compare allocated bytes/request, retained heap, GC CPU/pauses, throughput, and p95/p99.

Distinguish why heap grows from where heap is retained. A loop may allocate millions of temporary objects, while a cache with few entries holds large payloads. Heap dumps tell which objects are alive; JFR allocation profiles show where objects are created. Both data sources complement each other.

## 14. Common misconceptions

| Misconception | Reality |
| --- | --- |
| `ArrayList` only uses memory for current elements | Backing array follows capacity, which can exceed size |
| `List<Integer>` is equivalent to `int[]` | List holds references and wrapper objects, plus collection overhead |
| Autoboxing is always eliminated by the JIT | Stored or escaping objects generally still need to exist |
| Every boxing creates a new object | Some wrapper values are cached; do not rely on the cache for sizing |
| `HashMap` stores only keys and values | Also includes table, entry nodes, links, and excess capacity |
| `LinkedList` is always cheaper for inserts/deletes | Every element needs a node and references; locality is often poor |
| A String only takes bytes equal to character length | Also includes object/array headers, coder, alignment, and encoding |
| Identical Strings automatically share the entire object | String objects can be distinct; deduplication only shares backing storage under supported conditions |
| `substring()` always retains the original string's array | Behavior changed after older JDKs; check your current runtime |
| Heap not shrinking after GC means a leak | JVM, allocators, and pools may retain regions; inspect live set and references |

## 15. Practical principles

- Estimate the object graph instead of looking only at logical data size.
- Distinguish shallow size, retained size, allocation rate, and peak heap.
- Choose collections based on operations, locality, size, and data lifecycle.
- Set sensible initial capacities to cut resizing while avoiding excessive unused capacity.
- Prefer primitive storage for large numeric datasets when semantics permit.
- Identify autoboxing in generic collections, map updates, and the Stream API.
- Use `StringBuilder` for repeated concatenation; avoid unnecessary intermediate arrays and strings.
- Manage caches and queues with size limits, TTLs, and eviction.
- Use JOL, heap dumps/MAT, JFR, and GC logs to measure on the exact JDK and configuration.
- After each optimization, rerun the same workload and compare heap, GC, throughput, and latency.

Collections, boxing, and Strings are familiar building blocks that can create object graphs far larger than the business data itself. Collections add backing storage and nodes; boxing adds wrapper objects and references; String operations can produce intermediate buffers or strings. Understanding representations, controlling capacities and lifecycles, and verifying via profiling helps reduce heap and GC while keeping APIs ergonomic, semantically correct, and maintainable.
