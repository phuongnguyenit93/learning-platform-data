# Impact of Entity Count, Keyspaces, and Object Size

With Spring Data KeyValue using the Map adapter, data is kept in the JVM heap. Memory consumption depends not only on the number of entities, but also on the number of keyspaces, ID types, Map structure, the size of the object graph referenced by each entity, and temporary structures allocated during queries. One keyspace with many small entities has different memory characteristics from many keyspaces with only a few entities each, and both differ from a small number of entities where each holds a very large collection or byte array.

To predict and control memory, you need to look at all data retained from the store rather than just counting records. This lesson focuses on Spring Data KeyValue's Map-backed storage while also highlighting what needs to be re-measured when switching to another adapter.

## 1. Memory Model of the Map Adapter

`MapKeyValueAdapter` organizes data by keyspace. You can visualize the store as:

~~~text
Map<String, Map<Object, Object>>
    |
    +-- "products"  -> Map<ID, Product>
    |                    +-- "P-100" -> Product object
    |                    +-- "P-200" -> Product object
    |
    +-- "customers" -> Map<ID, Customer>
                         +-- "C-100" -> Customer object
                         +-- "C-200" -> Customer object
~~~

The outer Map maps keyspace names to inner Maps. Each inner Map maps IDs to objects. Thus, every record is located by a `(keyspace, id)` pair.

With the Map adapter, values are typically kept as object references in process memory. The adapter does not by default serialize entities into bytes and write them to disk. When the Map holds a reference to `Product`, the JVM must also keep any objects that `Product` references and that remain reachable from that root.

The total retained memory can be modeled as:

~~~text
Heap retained by Map store
  = adapter and store structures
  + Map structure for each keyspace
  + entry and ID key overhead
  + root object of each entity
  + object graph referenced by entities
  + auxiliary structures still referenced
~~~

This is a mental model, not an exact byte formula. Actual size depends on the JVM, version, object layout settings, Map type, ID type, and object graph structure.

## 2. How Does Entity Count Affect Memory?

Each stored entity adds at least one entry to the keyspace's Map. That entry must hold the ID key, a reference to the value, and internal Map management metadata. The entity itself and its object graph also occupy heap space.

As entity count increases:

- The number of entries in the Map increases.
- The number of retained ID keys and entity objects increases.
- Maps may have to resize their internal tables when load thresholds are exceeded.
- The Garbage Collector must track and scan a larger set of objects.
- Iteration, filtering, and sorting operations typically have to process more elements.

For example, 10,000 products with a simple structure can use less memory than 1,000 products if each product embeds thousands of images as `byte[]`. Entity count is only part of the equation.

### Lean Entity Example

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private String imageUrl;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price, String imageUrl) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.imageUrl = imageUrl;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public String getImageUrl() {
        return imageUrl;
    }
}
~~~

The entity above holds descriptive attributes and an image URL. If the application stores large binary image data directly inside each `Product`, memory grows with the size of the retained byte arrays, not just the product count.

### Same Entity Count, Different Memory Footprint

| Dataset | Entity Count | Content per Entity | Consequence |
|---|---:|---|---|
| A | 10,000 | ID, name, price, URL | Relatively small object graph |
| B | 10,000 | Added long description and many tags | Each entity holds more Strings and collections |
| C | 10,000 | Each entity holds a 500 KB binary image | Byte arrays cause footprint to grow sharply |
| D | 1,000 | Each entity holds a history of thousands of objects | Few root entities but large object graphs |

You cannot conclude how many MB each dataset uses from this table alone. Measure on the exact JDK, JVM configuration, and representative data.

## 3. Keyspace Overhead

A keyspace is a logical group of data. In the Map adapter, each keyspace has its own Map to hold the entries of that group. Therefore, beyond entity costs, each keyspace carries overhead for:

- The keyspace name and the `String` object representing it.
- The outer Map entry.
- The inner Map and its internal table structure.
- Metadata or wrappers used by the store implementation.

A keyspace with very few entities still carries fixed overhead for its Map and corresponding entry. When creating very many small keyspaces, structural overhead can become significant compared to the actual data.

Example:

~~~text
Design A: one keyspace for a dataset
products -> Map with 100,000 entities

Design B: one keyspace per small group
products-0001 -> Map with 10 entities
products-0002 -> Map with 10 entities
...
products-10000 -> Map with 10 entities
~~~

Both designs hold the same total number of entities, but Design B creates many additional Maps and keyspace-level entries. Do not create a keyspace per entity or per request without a clear partitioning reason.

Keyspaces also do not create independent heap regions. All Maps and objects still reside in the JVM heap. Splitting data into keyspaces provides logical grouping and addressing; it does not replace memory limits, process isolation, or quota enforcement.

### Keyspace Count and Entity Count Are Two Separate Variables

| Pattern | Keyspace Count | Total Entities | Characteristics |
|---|---:|---:|---|
| One large space | 1 | 50,000 | Few inner Maps, many entries in one Map |
| A few groups | 10 | 50,000 | Additional Map overhead, easy logical grouping |
| Many small groups | 5,000 | 50,000 | Many small Maps and many outer Map entries |
| Many empty spaces | 5,000 | 0 | May still retain overhead if keyspaces were created and stored |

A specific Map adapter or `KeySpaceStore` may create Maps lazily—only when a keyspace is first accessed. Therefore, the number of keyspaces declared in code does not necessarily equal the number of Maps currently allocated. Distinguish between defined keyspaces, accessed keyspaces, and keyspaces containing data.

## 4. Entity Size and Object Graphs

When assessing entity size, do not look only at directly declared fields. An entity can reference other objects, collections, arrays, or a multi-level object graph.

~~~text
Product
├── id: String
├── name: String
├── price: BigDecimal
├── tags: List<String>
│   ├── String
│   ├── String
│   └── ...
└── details: ProductDetails
    ├── description: String
    ├── specifications: Map<String, String>
    └── history: List<PriceChange>
        ├── PriceChange
        ├── PriceChange
        └── ...
~~~

When the Map holds `Product`, the object graph may include:

- The `Product` object.
- Referenced `String` objects.
- `BigDecimal` objects and their numeric components.
- Collection objects along with their backing arrays or internal nodes.
- Each element inside the collections.
- Nested objects and the objects they further reference.

Consequently, a `List<PriceChange>` field can consume far more memory than many scalar fields combined. A large collection also increases traversal and processing costs in addition to storage size.

### Large Arrays and Payloads

Do not keep large payloads such as images, videos, PDF files, or binary content inside every Map entity if the application only needs to look up metadata. Store payloads in object storage or a suitable storage system, and keep only an identifier or URI in the entity:

~~~java
public class Product {

    @Id
    private String id;

    private String name;
    private String imageObjectKey;
}
~~~

The entity only holds `imageObjectKey`; the service uses a separate storage component to load content when actually needed. This keeps descriptive data in the Map store smaller and avoids retaining large byte arrays in the heap.

## 5. Object References and Shared Data

Because the Map adapter holds object references, you cannot mechanically sum the object graph size of each entity if multiple entities reference the same object.

For example, two products may reference the same `Category` object:

~~~text
Map products
├── P-100 -> Product ──┐
└── P-200 -> Product ──┤
                      v
                  Category
                  "Accessories"
~~~

On the heap, `Category` is only one object if both fields point to that exact instance. If each product constructs its own `Category` copy, memory grows with the number of copies.

Conversely, a shared object can retain far more data than expected. If `Product` references an `ApplicationContext`, a large cache, or a service object, the entire graph held by that object can remain alive. Avoid placing infrastructure components or unnecessarily large object graphs inside entities.

### Mutating Objects After Saving

With the Map adapter, if the Map holds the same reference to the entity, modifying fields on that instance may be visible on subsequent reads without another save call:

~~~java
Product product = new Product(
        "P-100",
        "Keyboard",
        new BigDecimal("1200000"),
        "https://cdn.example.com/p-100.png"
);

operations.insert(product);

// If the adapter retains the same object reference, the new value
// may be observed on the next read.
product.setName("Mechanical Keyboard");
~~~

This behavior is tied to Map-backed object references, not a universal guarantee across all KeyValue adapters. Adapters that serialize or copy objects may have different semantics.

## 6. Cost of ID Keys and Map Structures

IDs also consume memory. A `String` ID requires a `String` object and its character/byte backing array; a `UUID` or numeric ID has a different object layout. Besides the ID, the Map must hold an entry and a value reference.

For hash-based Maps, internal table capacity generally grows with entry count and load factor. When a Map resizes, it may allocate a new table and redistribute entries. During resizing, temporary allocations can cause used heap to spike before GC reclaims the old structure.

Points to remember:

- Short IDs do not eliminate object and entry overhead.
- Many long IDs add memory for key objects.
- Custom ID objects require stable `equals` and `hashCode`.
- Hash collisions can impact access performance.
- Deleting entries does not necessarily shrink the Map table immediately.
- Exact table capacity details depend on the Map implementation and JDK.

Do not assume every adapter uses the same Map implementation. `MapKeyValueAdapter` can accept a custom `Map` or `KeySpaceStore`; therefore, byte overhead and resize behavior should be measured on the actual configuration.

## 7. How Deleting Data Affects the Heap

When an entry is deleted from the Map, the adapter drops the store's reference to that object. The object and its object graph only become eligible for Garbage Collector reclamation if no other references from live roots remain.

For example, deleting from a repository while still holding the object in a cache or static collection keeps the data on the heap:

~~~java
Product product = products.findById("P-100").orElseThrow();

products.deleteById("P-100");

// The product variable still references the object.
// The object cannot be reclaimed until this reference is no longer live.
~~~

Additionally, a Map may retain its expanded internal table even after many entries are deleted. Thus, a drop in current entity count does not mean heap usage immediately drops proportionally. The JVM may also keep allocated heap for reuse rather than immediately returning memory to the OS.

When cleaning up data:

1. Identify the exact keyspace and scope to delete.
2. Delete entries via the repository/template or designed administrative API.
3. Release collections, caches, or application references that are no longer needed.
4. Observe heap usage after GC has had a chance to run.
5. Check whether the Map/store retains oversized structures or long-lived empty keyspaces.

Do not use `System.gc()` as a guaranteed way to free memory. It is merely a hint to the JVM and does not prove objects have been reclaimed.

## 8. How Keyspace Count Affects Operations

Keyspaces do not only introduce memory overhead. They also affect how the application manages data:

- More keyspaces require more Maps and metadata.
- A `findAll` or `count` operation typically operates within the corresponding entity's keyspace.
- An overly large keyspace increases the amount of data scanned during property queries.
- Deleting an entire keyspace can free a large object graph if no other references exist.
- Continuously creating dynamic keyspaces can cause the store to accumulate many small Maps if there is no cleanup policy.

Do not create keyspaces arbitrarily per user, session, or request. If data partitioning is needed, weigh the extra Map overhead against management and access-scoping benefits. For short-lived data, establish an explicit expiration and keyspace deletion policy; the basic Map adapter should not be assumed to have built-in TTL.

## 9. Impact on Querying, Sorting, and Pagination

Direct lookup by ID can usually use the Map key and achieve near-constant average access time with an appropriate hash map. Querying by properties such as `name`, `status`, or nested properties typically requires evaluating many entities in the keyspace if no separate index exists.

As the number of entities in a keyspace grows:

- `find(query, keyspace)` may have to iterate over more objects.
- `count(query, keyspace)` may have to evaluate conditions across more objects.
- `exists(query, keyspace)` may stop upon finding the first match, but the no-match case may still examine the entire set.
- Sorting may need to process the entire result set and typically requires roughly O(n log n) comparisons.
- Paging does not guarantee reading or sorting only one page's worth of elements; the adapter may have to process a large set before slicing the page.

Large entities increase data retention costs and can make property access, comparison, or result copying more expensive. A keyspace with many small entities may have lighter object graphs yet still consume significant CPU when queries scan the full set.

If your application needs frequent queries across hundreds of thousands or millions of records, evaluate an adapter with indexes or backend-side filtering/sorting rather than assuming the Map adapter will perform well.

## 10. Estimating Memory Before Deployment

There is no single fixed byte count for a Java entity. Size depends on:

- JDK and object layout (compressed oops, alignment, headers).
- Field types: primitives, wrappers, `String`, arrays, or collections.
- Sizes and element counts of collections.
- Object graph depth and shared objects.
- Map implementation, entry count, and table capacity.
- Number of keyspaces and keyspace names.
- Auxiliary references held by the application outside the Map adapter.

You can use an approximate model for planning:

~~~text
Total additional heap
  ≈ keyspace count × per-keyspace overhead
  + entity count × entry/ID/entity overhead
  + total retained object graph size
  + temporary memory for queries, sorting, and resizing
~~~

This model helps identify which variables to measure, but do not calculate final capacity by multiplying one object size by the entity count. Measure on data with a size distribution representative of production.

### Comparing Two Modeling Strategies

| Strategy | Contents in Map Entity | Pros | Costs to Monitor |
|---|---|---|---|
| Full entity | Metadata, long description, tags, history, payload | Single read gets rich data | Large object graph, heavy GC and queries |
| Lean entity | ID, status, core metadata, reference to payload | Smaller heap, lighter queries | May require additional reads from another store |

Splitting every field into a separate store is not always desirable. Balance memory, access count, consistency, and operational complexity.

## 11. Measuring Heap in the Application

A simple measurement can read used heap before and after loading data:

~~~java
public final class HeapUsage {

    private HeapUsage() {
    }

    public static long usedHeapBytes() {
        Runtime runtime = Runtime.getRuntime();
        return runtime.totalMemory() - runtime.freeMemory();
    }
}
~~~

Measurement example in a test run:

~~~java
long before = HeapUsage.usedHeapBytes();

for (int i = 0; i < 10_000; i++) {
    String id = "P-" + i;
    products.save(new Product(
            id,
            "Product " + i,
            new BigDecimal("125000"),
            "https://cdn.example.com/" + id + ".png"
    ));
}

long after = HeapUsage.usedHeapBytes();
long delta = after - before;

System.out.printf("Heap delta: %,d bytes%n", delta);
~~~

This is only a rough measurement. Heap can fluctuate due to JIT compilation, class loading, log buffers, caches, GC, and other objects in the application. To make measurements more meaningful:

1. Run the same JDK version and JVM configuration.
2. Start the application and warm up the code before measuring.
3. Use data with a representative size distribution.
4. Measure multiple times and compare trends rather than relying on a single run.
5. Run separate tests for different dataset sizes.
6. Record entity count, keyspace count, total payload size, and heap delta.

Do not divide a single run's heap delta by the entity count and treat it as the exact size of one entity. That is only a rough average under those exact measurement conditions.

## 12. Using JFR, Heap Dumps, and JOL to Investigate

When you need to find why heap usage is growing, JVM tools provide deeper visibility.

### Java Flight Recorder (JFR)

JFR records object allocation events, GC activity, threads, and other runtime metrics. Run JFR during a representative load test to identify which object types are allocated heavily and when heap grows.

JFR helps answer:

- Which objects are allocated most frequently?
- Which code paths generate high allocation rates?
- When does GC run most frequently?
- Does query or write load cause sharp heap fluctuations?

### Heap Dump

A heap dump lets you inspect which objects are retained, what reference paths reach them, and which dominators hold most of the heap. Tools such as Eclipse MAT or VisualVM can analyze heap dumps.

For example, if entities were deleted yet heap stays high, check for:

- Static collections or caches still holding entities.
- Listeners, callbacks, or thread-locals holding objects.
- Iterators or query results still referenced.
- A root object referencing an entire large graph.
- The store still retaining uncleaned keyspaces or entries.

### Java Object Layout (JOL)

JOL helps inspect object layout and object graph size in a specific JVM:

~~~java
import org.openjdk.jol.info.GraphLayout;

Product product = products.findById("P-100").orElseThrow();

System.out.println(GraphLayout.parseInstance(product).toFootprint());
System.out.println(GraphLayout.parseInstance(product).totalSize());
~~~

JOL output depends on the running JVM and the passed object graph. It helps understand a single entity's object graph size, but does not automatically account for Map entry overhead, the entire store, shared objects, or other application heap usage. To measure total retained heap, use a heap dump and dominator/retained-size analysis.

## 13. Designing Entities to Control Memory

Several design choices help avoid retaining unnecessarily large data:

### Keep Only Data Needed for the Use Case

Do not load full history or file contents into an entity if a list view only needs ID, name, and status. Load details when the user opens the detail page.

### Separate Large Payloads from Entities

Store a payload's object key, URI, or ID in the entity. Keep binaries in object storage or a system built for large data.

### Cap Unbounded Collections

Audit, event, or price-history lists can grow indefinitely. Define retention policies, cap element counts, or move history to a separate store.

### Avoid Duplicating Shared Objects

If many entities share identical immutable metadata, consider a shared object or reference code. However, do not use object sharing to obscure lifecycles or introduce hard-to-control mutations.

### Avoid Holding References to Infrastructure Layers

Entities should not hold services, repositories, application contexts, connection clients, or global caches. Such references can keep massive object graphs alive and blur domain boundaries.

### Use Appropriate Data Types

Primitives can avoid wrapper object overhead for some numeric/boolean fields. However, do not change types just to save a few bytes if doing so breaks semantics or weakens type safety. Optimize after measuring.

## 14. Designing Keyspaces to Balance Memory and Management

A keyspace should represent a data group with clear lifecycle or access semantics:

| Partitioning Approach | When Appropriate | Considerations |
|---|---|---|
| By entity type | Product, Customer, Session | Simple, easy to understand |
| By data lifecycle group | Active records and temporary records | Requires clear transition or cleanup rules |
| By tenant | When separate logical scope per tenant is needed | Many tenants create many Maps; keyspaces are not a security boundary |
| Per entity | Rarely appropriate | High Map overhead and hard to manage |
| Per request | Should not be used by default | Keyspaces grow unbounded and are hard to clean up |

If tenant isolation is required, enforce tenant validation at the application layer and ensure callers only access authorized keyspaces. Creating separate Maps does not automatically provide authorization.

When keyspaces are short-lived, design explicit cleanup operations. Do not leave dynamic keyspaces around forever simply because nothing invokes cleanup.

## 15. Practice Scenario: Comparing Entity Count and Entity Size

You can construct three datasets to observe trends:

1. **Small:** 10,000 entities with only ID, name, and status.
2. **Medium:** 10,000 entities adding 20 tags and a long description.
3. **Large:** 10,000 entities adding change history with hundreds of items per entity.

Keep the same keyspace count and entity count across runs. Then run another trial increasing the keyspace count while keeping total entities constant. This lets you observe the impact of object graphs and keyspace overhead independently.

Record the results:

| Trial | Keyspaces | Entities | Data Size | Post-Warmup Heap | GC / Notes |
|---|---:|---:|---|---:|---|
| Small | 1 | 10,000 | Small | Measure actual | Record |
| Medium | 1 | 10,000 | Medium | Measure actual | Record |
| Large | 1 | 10,000 | Large | Measure actual | Record |
| Many keyspaces | 1,000 | 10,000 | Small | Measure actual | Record |

Do not compare runs if the JDK, heap size, data, or warm-up state differ. You can run each scenario in a separate process to reduce interference from previous runs' data.

## 16. Common Mistakes

### Monitoring Only Entity Count

Two datasets with the same entity count can have vastly different retained heaps. Measure object graphs and payloads, not just record counts.

### Creating Too Many Small Keyspaces

Every keyspace has structural overhead. Choose keyspaces based on actual data groups and lifecycles rather than creating a Map per request or per entity.

### Storing Binary Payloads Directly in Entities

Large byte arrays remain on the heap along with the object graph. Store payloads in an appropriate system and keep only references in entities when the use case allows.

### Assuming Deleting Entries Immediately Reduces Heap

Objects are only reclaimed when no references remain and GC processes them. Maps may also retain their allocated capacity.

### Holding Entities in Caches or Secondary Collections

Deleting from a repository does not free an object if a cache, static field, listener, or thread-local still references it.

### Using a Single Heap Delta as Exact Capacity

Runtime heap measurements are influenced by GC, JIT, and other allocations. Use multiple runs, JFR, and heap dumps to confirm.

### Assuming All Adapters Have the Same Memory Cost

The Map adapter holds object graphs in heap; adapters that serialize or store remotely have different memory models. Re-measure when switching adapters.

## 17. Memory Control Checklist

- [ ] Maximum expected entity count per keyspace is known.
- [ ] Actual number of keyspaces created during the application lifecycle is known.
- [ ] Object graph size has been estimated, not just direct fields.
- [ ] Collections and arrays have been checked for unbounded growth.
- [ ] Large payloads are stored externally rather than directly inside entities.
- [ ] Entities hold no unnecessary references to services, caches, or application contexts.
- [ ] Entity deletion and keyspace cleanup policies are defined.
- [ ] References keeping objects alive after Map deletion have been checked.
- [ ] Heap has been measured with production-like data and scale.
- [ ] JFR or heap dumps have been used when locating retained objects.
- [ ] Query, sorting, and paging costs on large keyspaces have been evaluated.
- [ ] Memory has been re-checked after changing the Map implementation or adapter.

## 18. Self-Check Exercises

1. Why is entity count alone insufficient to predict Map adapter heap usage?
2. Why can thousands of small keyspaces consume more memory than a few large keyspaces?
3. When a Map holds an entity, what object graph can remain retained on the heap?
4. If two entities reference the same immutable object, should you count that object's size twice when estimating?
5. Why does deleting an entry from a Map not guarantee immediate heap reduction?
6. How do the cost characteristics of `findById` and property queries differ as entity count grows?
7. Why does pagination not mean the adapter only processes one page's worth of elements?
8. What does JOL help inspect, and why does it not replace heap dumps for calculating retained heap of the entire store?
9. When should large payloads be separated from entities, keeping only a URI or object key?

**Hint:** Compare two datasets with the same entity count but different object graphs, then keep the object graph fixed and increase the number of keyspaces. Record heap usage, GC counts, and query latency to see which factor makes the biggest difference.

## References

- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue – MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [JDK Troubleshooting Guide](https://docs.oracle.com/en/java/javase/21/troubleshoot/)
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/)
- [Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/)
