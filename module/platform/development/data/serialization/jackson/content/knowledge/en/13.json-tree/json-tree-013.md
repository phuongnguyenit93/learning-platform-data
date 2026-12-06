# Measuring Tree Memory Cost by Document Size

When using Jackson to read JSON into a `JsonNode`, an application creates an object tree on the heap. This tree preserves object/array structures, field names, and values so code can perform random access, traverse multiple times, or mutate data. In return, the required memory is usually significantly larger than the byte size of the original JSON file.

To accurately assess memory cost, you cannot simply take the file size and multiply by a fixed factor. Two JSON documents with the same byte count but very different shapes can create different numbers of Java objects and collection structures. You need to consider node count, string length, number of fields in objects, number of array elements, numeric types, JDK/Jackson version, and measurement method.

## 1. JSON size and in-heap tree size are two different quantities

Example JSON file:

```json
{
  "id": 101,
  "name": "An",
  "active": true
}
```

The file above only contains UTF-8 characters and JSON delimiters. When Jackson builds the tree, the data is represented by multiple Java objects:

```text
ObjectNode
  |
  +-- Map<String, JsonNode> containing fields
        |
        +-- String "id"      -> IntNode(101)
        +-- String "name"    -> TextNode("An")
        +-- String "active"  -> BooleanNode(true)
```

The diagram illustrates the conceptual object tree structure; internal storage details can vary across Jackson versions.

JSON file size measures stored or transmitted bytes. Tree size measures heap memory of Java objects created and kept reachable. The tree incurs additional overhead for object headers, references, collections, entries, internal arrays, `String` instances, and value nodes.

Therefore:

- A 1 MB JSON file does not mean the `JsonNode` tree occupies only 1 MB of heap.
- Two files of the same size can produce trees of different memory footprints.
- If the input is currently in a `String`, the input string may coexist with the tree during processing, increasing peak memory.
- After dropping references to the source string, the string's memory can be reclaimed when GC runs; the tree remains if the application holds the root node.

## 2. Components that make up the tree's memory cost

A JSON tree consists of several node types. Each type has its own structure and cost.

### 2.1. ObjectNode and properties

`ObjectNode` represents a JSON object. In common Jackson Databind versions, an object node holds properties in an internal map capable of preserving insertion order. The map must store keys, values, entries/buckets, and an internal array of references.

For example:

```json
{
  "userId": 101,
  "displayName": "An",
  "enabled": true,
  "address": {
    "city": "Ho Chi Minh City",
    "country": "Vietnam"
  }
}
```

This JSON object creates a root `ObjectNode`, a nested `ObjectNode`, and multiple entries for the properties. Each field name is a string used by the map as a key. Thus, an object with many fields can consume substantial memory even when its values are short.

Object cost also depends on field count and how the map grows capacity. Maps typically allocate backing arrays with capacity determined by growth thresholds, so allocated capacity does not necessarily equal the current entry count.

### 2.2. ArrayNode and elements

`ArrayNode` represents a JSON array. It holds child nodes in order, typically through a list backed by an array of references.

```json
[
  10,
  20,
  30,
  40
]
```

An array needs a node for the array structure and storage for references to its elements. Elements can be scalar nodes or nested object/array nodes. An array containing millions of small values can still consume a lot of memory due to node and reference counts, even though the JSON text is compact.

### 2.3. TextNode and String

JSON string values are typically represented by `TextNode`, holding a Java `String`. Memory depends on string length, internal JDK encoding, and object overhead.

On JDK 8, `String` typically uses `char[]`; starting with JDK 9, Compact Strings can store Latin-1 content using `byte[]` when applicable. Therefore, the same JSON text can have different footprints across JDK versions.

Long strings increase content memory. Very many short strings increase object header and reference counts. A document containing many field names and string values can consume more memory than a document containing simple numeric values of the same byte size.

### 2.4. Numeric and boolean/null nodes

Jackson has specialized node classes such as `IntNode`, `LongNode`, `DoubleNode`, `DecimalNode`, `BooleanNode`, and `NullNode`. Node type depends on the token and how Jackson represents the value.

- Small integers may be represented by nodes holding primitive `int` or `long`.
- Exact decimal numbers may require `BigDecimal`, with separate object and numeric data overhead.
- Booleans and null may use shared instances in certain Jackson node classes.
- Certain numeric nodes may have caching mechanisms depending on type and version.

Do not assume every scalar always allocates a brand-new object, nor assume all scalars share a single instance. For realistic estimates, measure on the exact Jackson version your application uses.

### 2.5. Depth and nested structures

Deeply nested JSON creates extra object/array nodes and references linking them. For instance, an object containing an array of child objects has a different cost from a flat object containing the same number of scalars.

Greater depth does not always consume more heap than a large node count, though it can increase traversal overhead, stack usage, or the risk of exceeding nesting limits. Monitor total node count, maximum depth, and scalar data size together.

## 3. Memory estimation model

Tree cost can be approximated as:

```text
Tree heap ≈
    size of JsonNodes
  + size of object/array containers
  + object key Strings
  + value Strings and value objects
  + reference arrays, map entries, and spare capacity
```

This is a model for identifying cost sources, not a formula yielding an exact byte count. Every Java object also has an object header, alignment, and references; these factors depend on the JVM, architecture, compressed oops, object alignment, and JDK.

Another way to view it is breaking down by document shape:

| JSON characteristic | Components that typically increase cost |
|---|---|
| Many objects with many fields | ObjectNode, map, entries, key Strings |
| Very large arrays | ArrayNode, backing list, and references for each element |
| Many long strings | TextNode, String, and backing character/byte storage |
| Many decimal numbers | DecimalNode and BigDecimal |
| Deep/wide nested structures | Many container nodes and references |
| Input already in a String | Source string may coexist with the tree |

There is no fixed ratio such as "the tree is always 3x larger than the JSON". The actual ratio varies by data and runtime. For objects with many short fields, collection overhead can dominate. For payloads with many long strings, string content can dominate.

## 4. Distinguishing shallow size, retained size, and allocation

When reading profiler results, understand three distinct concepts:

- **Shallow size:** the size of a single object itself, excluding objects it references.
- **Retained size:** the memory that can be reclaimed if that object and the objects kept alive solely by it become unreachable. This is the useful metric for evaluating how much heap a tree is holding.
- **Allocation size/rate:** the number of bytes allocated during an operation or per unit time. A parse operation may allocate many temporary objects even if it does not retain all of them once finished.

For example, the shallow size of `ObjectNode` excludes its internal map and all child nodes. Measuring only the shallow size of the root would drastically underestimate the tree's memory.

Conversely, total allocation during parsing does not equal retained heap after parsing. Parsers, buffers, or temporary objects can be reclaimed once the operation finishes. If you need to know how large a tree the application is holding, measure retained size or heap after unnecessary references have been released.

## 5. Measuring input document size

Before measuring the tree, record the source JSON size in bytes. For a file:

```java
long inputBytes = Files.size(Path.of("large-document.json"));
```

If data is already in a `String`, `String.length()` returns the number of UTF-16 code units, not the UTF-8 byte count on the wire. To find the UTF-8 size:

```java
byte[] utf8 = json.getBytes(StandardCharsets.UTF_8);
int utf8Bytes = utf8.length;
```

Avoid allocating an extra large byte array copy just to measure in a production code path if unnecessary. For benchmarks, precompute the input size during setup so encoding cost is excluded from parse measurements.

Clearly document whether the measured byte count is:

- File size on disk.
- Byte payload received over the network.
- UTF-8 byte length of the JSON string.
- Or character/code-unit count in a Java `String`.

These numbers are not interchangeable.

## 6. Measuring the object graph with Java Object Layout (JOL)

JOL is an OpenJDK tool for inspecting object layouts on the JVM. `ClassLayout` measures the shallow layout of an object; `GraphLayout` traverses the object graph reachable from a root and summarizes the footprint of objects in the graph.

Add the `jol-core` dependency to a measurement project (it does not need to go into production dependencies):

```groovy
dependencies {
    implementation("org.openjdk.jol:jol-core:<version>")
}
```

Example measuring a Jackson tree:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openjdk.jol.info.GraphLayout;

ObjectMapper mapper = new ObjectMapper();
JsonNode root = mapper.readTree(json);

GraphLayout graph = GraphLayout.parseInstance(root);

System.out.println(graph.toFootprint());
System.out.println("Graph bytes: " + graph.totalSize());
```

`toFootprint()` shows object distribution by class—such as how many `ObjectNode`, `ArrayNode`, `TextNode`, `String`, map entry, or array instances exist. `totalSize()` provides the total footprint of the traversed graph.

To see the difference between shallow and graph size:

```java
System.out.println(ClassLayout.parseInstance(root).toPrintable());
System.out.println(GraphLayout.parseInstance(root).toFootprint());
```

The first inspects only the layout of the root node; the second inspects the reachable graph. Do not treat `ClassLayout` of the root as the total tree memory.

### 6.1. Limitations when using JOL

JOL is helpful for structural analysis, but its result is not the total memory cost of the process:

- It measures the object graph reachable from the passed root, excluding parser buffers and temporary objects that are no longer reachable from the root.
- Shared objects may be counted in the graph according to JOL's traversal; understand which root is being measured and which references are shared.
- Results depend on JDK, JVM flags, compressed references, and alignment.
- It does not represent fragmentation, reserved heap regions, metaspace, native memory, or overall runtime overhead.

Use JOL to understand which components drive the footprint, and cross-check with a heap profiler when you need application-level impact.

## 7. Using heap histograms and heap dumps

When an application is running, JDK tools can inspect which classes occupy the most heap.

### 7.1. GC class histogram

For a Java process with PID `<pid>`:

```bash
jcmd <pid> GC.class_histogram
```

The histogram lists instance counts and total shallow bytes per class. If JSON trees consume substantial memory, you may see large numbers of classes like `ObjectNode`, `ArrayNode`, `TextNode`, `String`, `LinkedHashMap$Entry`, `ArrayList`, or reference arrays.

The histogram helps identify which classes have high counts, though it does not by itself answer which objects are retaining them. Some classes such as `String` may be used by many different components.

### 7.2. Heap dump and dominator tree

You can capture a heap dump:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Open the file in Eclipse Memory Analyzer (MAT), VisualVM, or an equivalent tool. Use the histogram to locate Jackson nodes, then inspect the dominator tree and retained size to identify which root or application component is holding the large tree.

For example, if a cache retains `JsonNode` instances for many documents without a capacity bound, retained heap can grow with the number of stored documents. In that case, cost comes not only from one large tree, but also from the number of simultaneously live trees.

Heap dumps can contain JSON content, strings, tokens, or sensitive business data. Store and share dump files according to your organization's data protection policies.

## 8. Using JFR to observe allocation during parsing

Java Flight Recorder (JFR) records runtime events, including object allocations. You can use JFR to see which object types a parse operation creates and at what allocation rate.

Example starting the application with recording enabled:

```bash
java -XX:StartFlightRecording=filename=json-tree.jfr,settings=profile -jar app.jar
```

Open the recording in Java Mission Control and inspect allocation events or the allocation profile. Focus on phases parsing large JSON; Jackson classes, collections, Strings, and arrays may show up in the profile.

JFR answers questions about allocation during execution. It does not replace retained-size analysis: objects allocated and quickly reclaimed can still cause a high allocation rate without continuing to occupy heap afterward.

## 9. Measuring allocation with JMH

If you need to compare parsing into a tree against another processing approach, use JMH rather than timing with `System.nanoTime()` in an arbitrary loop. JMH handles warmup, measurement iterations, and forks to reduce JIT and JVM state interference.

Example simple benchmark:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
public class JsonTreeBenchmark {
    private final ObjectMapper mapper = new ObjectMapper();
    private final String json = loadFixture();

    @Benchmark
    public void parseTree(Blackhole blackhole) throws Exception {
        JsonNode root = mapper.readTree(json);
        blackhole.consume(root);
    }
}
```

The JSON string and fixture are prepared during setup or before the benchmark so input creation time is not counted alongside parse time. `Blackhole` prevents the result from being eliminated as dead code.

Running the benchmark with the GC profiler:

```bash
java -jar benchmarks.jar JsonTreeBenchmark -prof gc
```

Allocation/op and GC rate metrics help compare allocation costs between processing strategies. This is still the allocation of the benchmark operation, not the retained size of a long-lived tree.

If the goal is measuring retained heap of multiple coexisting trees, run a separate experiment: parse a defined number of documents, intentionally retain root nodes in a collection, drop references to inputs when no longer needed, and then capture a heap dump to measure retained size. Do not use allocation/op results to directly conclude that a single tree retains that exact byte count.

## 10. Designing experiments by JSON size and shape

To understand how memory scales with document size, prepare multiple fixtures of varying scales and shapes.

| Fixture set | Characteristic to isolate |
|---|---|
| Flat object | Increase field count while keeping values short |
| Number array | Increase scalar element count |
| Object array | Increase object node and map entry counts |
| Long strings | Increase string content length |
| Nested objects | Increase container count and depth |
| Decimal numbers | Increase `DecimalNode`/`BigDecimal` count |

Example size matrix:

```text
Fixture A: 100 KB JSON
Fixture B: 500 KB JSON
Fixture C:   1 MB JSON
Fixture D:   5 MB JSON
Fixture E:  10 MB JSON
```

These are sample levels for designing measurements; choose sizes reflecting real workloads. For each fixture, record:

1. Source JSON size in bytes.
2. Counts of objects, arrays, fields, elements, and strings.
3. Maximum depth.
4. Node count and class distribution if measurable.
5. Graph footprint or retained size of the root.
6. Allocation/op, parse time, and GC activity if using benchmarks.

Keep the JDK, Jackson version, JVM flags, mapper configuration, and input construction fixed. Run multiple iterations after warmup. Do not compare measurements taken from two machines with different heap layouts or JDKs without explicitly noting the environment.

## 11. Separating peak memory from retained memory

When parsing a large JSON document, peak memory can be much higher than the retained size of the tree once parsing finishes.

Example flow reading from a `String`:

```text
JSON String in heap
       |
       v
JsonParser + temporary buffers
       |
       v
JsonNode tree built incrementally
       |
       v
Application holds root node
```

While the tree is being constructed, the source JSON string, parser buffers, temporary objects, and the new tree may coexist. Once parsing finishes and no references remain to the input, parser, or buffers, GC can reclaim part of that memory. If the application retains both the JSON string and the tree, both continue occupying heap.

Therefore, distinguish:

- **Peak heap:** maximum heap required during reading and processing.
- **Retained tree heap:** heap the tree continues to hold after parsing.
- **Allocation volume:** total objects/bytes allocated during parsing, including temporary objects.

For memory-constrained services, peak heap and the number of concurrently live trees are often just as critical as the size of an individual tree.

## 12. Estimating impact when processing multiple documents

Suppose a worker holds `N` JSON trees concurrently. If each tree has an average retained size `T`, the heap portion dedicated to the trees can be initially estimated as:

\[
H_{trees} \approx N \times T
\]

This is only a linear estimate for budgeting. In a real application, there are also wrapper objects, caches, queues, request contexts, input buffers, thread stacks, frameworks, and other business data.

For example, if measurements on representative data show a tree retains around 8 MB and a batch holds 20 trees, the trees alone can occupy about 160 MB before accounting for other components. This number is only meaningful when 8 MB was measured on the exact corresponding JDK, Jackson version, and data structure.

When a system processes in batches, cap the number of simultaneously retained documents, release references after processing, and avoid unbounded tree caches. If documents are much larger than the heap budget, consider streaming instead of the tree model.

## 13. Comparing the tree model with the streaming model

The tree model is convenient when you need random field access, node modification, or repeated traversal. However, it must hold the entire parsed structure in heap.

The Streaming API (`JsonParser`/`JsonGenerator`) processes token by token. If an application only needs to read certain fields or process each record in an array and discard it, holding the entire document may be unnecessary.

| Criterion | Tree model (`JsonNode`) | Streaming API |
|---|---|---|
| Random access | Convenient | Not direct; must advance parser to target token |
| Modifying JSON structure | Can manipulate nodes | Usually requires re-writing stream or building separate structure |
| Data retention memory | Grows with entire tree | Can stay close to buffers and current processing state if handled sequentially |
| Processing very large documents | Can cause heap pressure | More suitable if full document does not need to be retained |
| Processing code | Usually concise and intuitive | More verbose, must manage token state |

Streaming does not automatically guarantee constant memory. If an application reads tokens and stores every record into a `List`, memory still grows with total retained data. The benefit appears when code finishes processing each piece and releases its data.

## 14. Principles for reducing memory cost

### 14.1. Build a tree only when operating on the whole structure

If you only need to extract `id`, `status`, and a few other values, a streaming parser or deserializing directly into a DTO can save memory compared to building a `JsonNode` for the entire document.

### 14.2. Limit input size and depth

Set request size limits, nesting depth limits, and element count limits appropriate for business needs. Jackson offers `StreamReadConstraints` in supported versions to restrict input characteristics such as string/number lengths and nesting depth. Choose limits suited to your Jackson version and data contract.

### 14.3. Avoid retaining trees in unbounded caches

If `JsonNode` must be cached, set entry or capacity bounds, TTL, and eviction policies. JSON trees often hold many small objects; caching thousands of trees can grow heap rapidly.

### 14.4. Release references with proper lifecycle

Once processing is complete, do not keep the root node in static fields, long-lived collections, or unnecessary callbacks. Java GC reclaims objects when they are no longer reachable; you should not and do not need to try calling `System.gc()` after every document.

### 14.5. Measure on data shaped like production

A fixture containing only small numbers does not represent payloads containing heavy text or nested objects. Measure on anonymized data that preserves size and structural distributions similar to real traffic.

## 15. Practical measurement workflow

A workflow you can apply in a project:

1. Select JSON fixtures representing small, medium, and large documents.
2. Record source sizes in UTF-8 bytes or file bytes.
3. Parse with the exact `ObjectMapper` and configuration running in production.
4. Use JOL to inspect root graph footprint and class distribution.
5. If you need to pinpoint which trees retain heap, take a heap dump and check retained size/dominator tree with MAT.
6. If you need to measure allocation or compare speed, write a JMH benchmark and use the GC profiler.
7. Repeat with flat objects, large arrays, long strings, and nested objects.
8. Estimate how many trees can live concurrently, then compare against the heap budget and headroom for peak memory.
9. If the tree model exceeds budget or creates heavy GC pressure, move appropriate flows to DTOs or the streaming API.

Do not draw conclusions from a single run or a single ratio between file size and heap size. Results must be tied to specific fixtures, JDK, Jackson version, JVM flags, and measurement methods.

## 16. Summary

The memory cost of `JsonNode` depends on node count, field count, array element count, string length, numeric types, nested structure, and collection/object overhead on the JVM. JSON size on disk or over the network is only the input size and does not accurately predict the tree's retained heap.

Distinguish shallow size, retained size, allocation, and peak memory. Use JOL to examine object graphs, heap histograms/dumps to find objects retaining heap, JFR to observe allocations at runtime, and JMH to compare parsing strategies. Measure with representative data on the actual runtime, then estimate how many trees can coexist concurrently. When an application does not need full-structure access, streaming or deserializing directly into DTOs generally reduces the amount of data kept in heap.
