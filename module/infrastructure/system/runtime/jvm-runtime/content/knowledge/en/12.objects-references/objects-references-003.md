# Object Alignment and the Cost of Data Types, Arrays, and Boxing

In Java, two variables with the same logical values can consume very different amounts of memory. An `int` array stores integer values contiguously in a single data region; an `Integer` array stores references to many wrapper objects; a `List<Integer>` adds collection structures and extra references on top. When element counts grow large, this difference affects memory footprint, access speed, allocation volume, and garbage collector pressure.

The JVM must also align objects and arrays according to implementation requirements. An object typically consists of a header, fields, and padding so its final size conforms to alignment. Header size, field arrangement, reference width, and alignment boundaries are not fixed across all JVMs by the Java Language Specification. Therefore, you need to distinguish language rules from HotSpot's concrete layout and measure on the exact JDK, architecture, and runtime flags.

This lesson focuses on estimating and measuring the cost of objects, primitives, arrays, and boxing, so you can choose a data representation suited to the workload.

## 1. Java values and how the JVM stores them

Java has two fundamental groups of data types:

- **Primitive types:** boolean, byte, char, short, int, long, float, and double. A primitive variable holds a value of the corresponding type.
- **Reference types:** class, interface, array, enum, record, and other reference types. A reference variable holds a reference to an object or the value null.

Example:

~~~java
int count = 10;
Integer boxedCount = 10;

int[] primitiveValues = {1, 2, 3};
Integer[] boxedValues = {1, 2, 3};
~~~

In this example:

- count holds the int value directly.
- boxedCount holds a reference to an Integer object.
- primitiveValues references an array containing contiguous int values.
- boxedValues references an array containing Integer references; each element may point to a wrapper object or be null.

A reference variable does not contain the entire object. The width of a reference is also not necessarily 8 bytes just because the JVM runs on a 64-bit operating system. HotSpot can use compressed ordinary object pointers (compressed oops), allowing many heap references to be represented in 32 bits.

## 2. Object layout: header, fields, and padding

At the implementation level, an object typically has three parts:

1. **Object header:** metadata needed by the JVM, typically consisting of a mark word and a reference to class metadata.
2. **Instance fields:** fields of the class and parts inherited from superclasses.
3. **Padding:** padding bytes so that the object size satisfies alignment requirements.

This can be visualized as:

~~~text
+-------------------------------+
| Object header                 |
+-------------------------------+
| Instance field                |
+-------------------------------+
| Instance field                |
+-------------------------------+
| Padding (if needed)           |
+-------------------------------+
~~~

### 2.1. Header in HotSpot

With a traditional 64-bit HotSpot configuration using compressed class pointers, a header typically has:

| Component | Illustrative size | Role |
|---|---:|---|
| Mark word | 8 bytes | Object state info, lock, identity hash code, and other management data |
| Compressed class pointer | 4 bytes | Reference to metadata describing the class |
| Total | 12 bytes | Typical object header in this configuration |

If compressed class pointers are not used, the class pointer portion is typically wider. Some HotSpot versions or configurations may use a different header format, including compact object header modes. Therefore, 12 bytes is not a Java guarantee and is not true for every HotSpot configuration.

The mark word can carry different kinds of information depending on object state and collector/runtime. Do not rely on bit-level interpretations as a stable API.

### 2.2. Alignment and final size

HotSpot typically aligns objects to a multiple of a value called ObjectAlignmentInBytes. A common default is 8 bytes, though it can vary by JVM, version, and configuration.

Estimation formula:

~~~text
Object size
  = round up to alignment
    (header + field region + internal padding if any)
~~~

Illustrative example with a 12-byte header and 8-byte alignment:

| Contents | Size before rounding | Object size after alignment |
|---|---:|---:|
| Empty object | 12 bytes | 16 bytes |
| Object with one int | 12 + 4 = 16 bytes | 16 bytes |
| Object with one long | 12 + 8 = 20 bytes | 24 bytes |
| Object with two longs | 12 + 16 = 28 bytes | 32 bytes |

This is an approximate calculation model for one specific HotSpot configuration. Actual field layout, header format, compressed pointers, and alignment can change the result. Measure rather than turning these numbers into constants in code.

### 2.3. Fields are not necessarily placed in declaration order

Source code:

~~~java
class Sample {
    byte flag;
    long timestamp;
    int count;
    Object owner;
}
~~~

does not guarantee that the fields are placed contiguously in the exact order above inside the object. The JVM may reorder fields to satisfy alignment, optimize gaps, or follow implementation constraints.

Superclass fields also affect subclass layout. Consequently, summing field sizes in source order and concluding the object occupies that exact sum is often inaccurate.

Additionally, static fields are not instance fields located inside each object. On modern HotSpot, static values are associated with the class mirror on the heap, while metadata describing fields is managed separately. This implementation should not be generalized as a requirement for every JVM.

## 3. Compressed references and their impact on footprint

On a 64-bit JVM, an object reference can be represented using 8 bytes or, when compressed oops are enabled and runtime conditions allow, using an encoded 4-byte value.

| Reference configuration | Typical reference width |
|---|---:|
| Compressed oops | 4 bytes |
| Uncompressed reference on 64-bit JVM | 8 bytes |

Compressed oops reduces the size of references in objects and arrays, thereby reducing footprint and the amount of data GC must traverse. The JVM decodes the reference value into a heap address when needed.

Whether compressed oops are used depends on heap range, alignment, JVM, and runtime flags. Do not assume that running 64-bit means every reference is always 8 bytes or always 4 bytes.

You can inspect related flags on HotSpot:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Look for values such as:

~~~text
UseCompressedOops
UseCompressedClassPointers
ObjectAlignmentInBytes
~~~

For a running process, you can use:

~~~shell
jcmd <pid> VM.flags
~~~

Actual flags and values depend on the JVM version, vendor, and configuration. If you change alignment or disable compressed pointers, re-measure footprint, heap range, and performance; do not change them just because an individual object appears smaller.

## 4. Primitive fields and the cost of each type

Primitive value sizes under the Java model are typically described as follows:

| Type | Commonly used value width |
|---|---:|
| boolean | 1 byte when stored in fields/arrays on common HotSpot; the specification does not force every implementation to use one exact representation |
| byte | 1 byte |
| char | 2 bytes |
| short | 2 bytes |
| int | 4 bytes |
| float | 4 bytes |
| long | 8 bytes |
| double | 8 bytes |

These numbers help estimate primitive data, but they are not the entire object size. Headers, alignment, padding, and how the JVM arranges fields must still be factored in.

### 4.1. Larger types are not always slower

You should not choose byte over int solely because byte is smaller. The JVM typically performs integer arithmetic on the operand stack in int-sized units; byte and short are usually widened during computation. Smaller types can shrink array size, but may add conversion overhead or complicate code.

Choose types based on value domain and semantics first, then measure performance and footprint on real data. For example, byte suits data always within a small range needing dense storage; int is usually suitable for counters, indices, and general integer arithmetic.

### 4.2. Boolean arrays and bit sets

A boolean[] typically uses about one byte per element on HotSpot, not one bit. If you need to store millions of boolean flags, BitSet can represent many flags within bit words and reduce footprint substantially.

~~~java
boolean[] flags = new boolean[1_000_000];

java.util.BitSet compactFlags = new java.util.BitSet(1_000_000);
compactFlags.set(10);
boolean enabled = compactFlags.get(10);
~~~

BitSet has bit-manipulation and backing-storage management overhead; it fits when data is primarily a set of flags. If independent object-style access or different semantics are needed, weigh the trade-offs before switching.

## 5. Array layout and the cost of arrays

Arrays in Java are also objects. An array typically has a header, a length field, an element region, and trailing padding per alignment.

### 5.1. Primitive arrays

For primitive arrays, elements are stored contiguously in the array's data region:

~~~java
int[] ids = new int[1_000_000];
long[] timestamps = new long[1_000_000];
byte[] payload = new byte[1_000_000];
~~~

Estimated element data:

| Array | Element data for 1,000,000 elements |
|---|---:|
| byte[] | approximately 1 MB |
| short[] | approximately 2 MB |
| char[] | approximately 2 MB |
| int[] | approximately 4 MB |
| float[] | approximately 4 MB |
| long[] | approximately 8 MB |
| double[] | approximately 8 MB |

These numbers exclude the array header and padding. For large arrays, the header portion is usually small compared to the element area; for very small arrays, the header and alignment can represent a significant fraction.

### 5.2. Reference arrays

An Integer[] does not directly hold int values. It holds references to Integer objects:

~~~java
Integer[] values = new Integer[1_000_000];
~~~

If compressed oops are enabled, each reference element may use 4 bytes; otherwise, typically 8 bytes. Each element can also be null.

When the array holds one million distinct wrapper objects, the costs include:

- The header and reference region of Integer[].
- The header and value field of each Integer object.
- Alignment padding of each wrapper.
- GC cost of tracking many separate objects.

This is why a reference array can consume much more memory than a primitive array.

### 5.3. Multidimensional arrays

Java does not have a single flat multidimensional array block by default. For example:

~~~java
int[][] matrix = new int[1000][1000];
~~~

is implemented as an outer array containing references to inner int[] arrays. There is one outer array object and many inner arrays. The inner arrays may not sit contiguously in the heap.

A flat representation:

~~~java
int[] flat = new int[1000 * 1000];

int value = flat[row * 1000 + column];
~~~

can reduce object count and pointer chasing while improving locality during sequential traversal. In return, the code must compute indices manually and manage row/column dimensions. If a matrix has jagged row lengths or needs flexible structural changes, int[][] may be easier to work with.

## 6. Boxing and unboxing

Boxing converts a primitive into a wrapper object. Unboxing extracts the primitive value from a wrapper.

~~~java
int primitive = 42;
Integer boxed = primitive;       // boxing
int restored = boxed;            // unboxing
~~~

The compiler typically represents boxing via a factory call such as Integer.valueOf and unboxing via intValue. For example:

~~~java
Integer boxed = Integer.valueOf(42);
int primitive = boxed.intValue();
~~~

Because wrappers are objects, boxing can create allocations and increase GC pressure. However, not every boxing operation creates a new object; wrappers may be reused from a cache.

### 6.1. Wrapper cache

Java guarantees that certain boxing results are shared within specific value ranges. For common types:

| Wrapper | Common or guaranteed cache range |
|---|---|
| Boolean | true and false |
| Byte | Entire byte range |
| Short | -128 to 127 |
| Integer | -128 to 127 |
| Long | -128 to 127 |
| Character | 0 to 127 |
| Float, Double | No boxing cache range guaranteed by Java |

The JLS specifies identity for certain boxing results of constant expressions within specific value ranges. HotSpot can often cache additional Integer values depending on configuration, but you should not rely on extensions beyond Java's guarantees if code needs to be portable.

Example:

~~~java
Integer a = 100;
Integer b = 100;
System.out.println(a == b); // true per boxing cache guarantee

Integer x = 1000;
Integer y = 1000;
System.out.println(x == y); // not guaranteed true
~~~

Do not use == to compare wrapper values. Use equals or convert to primitives where appropriate:

~~~java
boolean sameValue = x.equals(y);
~~~

Keep in mind that unboxing a null reference throws a NullPointerException:

~~~java
Integer count = null;
int value = count; // NullPointerException
~~~

### 6.2. Boxing in collections

Generic collections such as List<T> work with reference types. Thus, when using List<Integer>, an int value is boxed to be stored in the list and unboxed when retrieved as an int.

~~~java
java.util.List<Integer> numbers = new java.util.ArrayList<>();

numbers.add(10);          // boxing
int first = numbers.get(0); // unboxing
~~~

Besides wrapper objects, ArrayList also has the list object itself and a backing Object[] containing references. If using LinkedList, each element also requires a node object with links. Consequently, a collection of wrappers has much higher overhead than a primitive array holding the same number of values.

If a workload needs to store large numbers of primitive values, consider primitive arrays or specialized primitive collection libraries. Standard generic collection APIs do not automatically turn a List<Integer> into an int[] array.

## 7. Cost estimate: int[] versus Integer[]

Suppose we store one million distinct integers, each larger than the default Integer cache range.

In an illustrative 64-bit HotSpot configuration using compressed oops, compressed class pointers, and 8-byte alignment:

- int[] has roughly 4 bytes of data per element, plus array header and padding.
- Integer[] has roughly 4 bytes of reference per element, plus array header.
- Each Integer object has a header, one int field, and padding; in this example configuration it may take around 16 bytes.

Estimate:

| Representation | Approximate cost |
|---|---:|
| int[1,000,000] | about 4 MB + array header |
| Integer[1,000,000] reference array | about 4 MB + array header |
| 1,000,000 Integer objects | about 16 MB |
| Total for Integer[] and wrapper objects | about 20 MB + small headers |

Under these assumptions, Integer[] can use roughly five times the memory of int[] for the same one million values. Actual figures vary with compressed oops, object headers, alignment, caching, how many wrapper objects are shared, and how the JVM optimizes allocations.

If elements fall within the cache range, many references may point to the same wrapper object. If the array contains nulls or repeats the same wrapper, the number of distinct objects decreases. Conversely, if using a node-based collection or adding wrapper layers, footprint can grow even further.

This is an estimate to understand orders of magnitude of cost, not a measurement for every JVM.

## 8. Does boxing always create an allocation?

No. Source code may contain boxing, yet the JIT may eliminate some temporary allocations if the object does not escape the analyzable scope. HotSpot can apply escape analysis and scalar replacement to optimize objects that do not need to exist as real heap objects.

Example:

~~~java
static int add(Integer value) {
    return value + 1;
}
~~~

If the call is optimized and the wrapper does not escape, the JIT can eliminate intermediate allocations in certain scenarios. However, if the wrapper is stored in a collection, returned to a caller, or retained by a long-lived field, the object may escape and need to exist.

Therefore:

- Do not conclude that all boxing allocates objects.
- Do not assume the JIT always eliminates boxing.
- Measure allocation rate and GC on a real workload.
- Use primitives from the start when the data model is naturally primitive and stored in large quantities.

### 8.1. Accumulator example

Style with boxing:

~~~java
Integer total = 0;

for (int i = 0; i < 1_000_000; i++) {
    total += i;
}
~~~

The += operation is equivalent to unboxing, adding, and boxing again. The cache may reuse some small values; larger values can lead to wrapper allocations if not optimized away.

Style using a primitive:

~~~java
int total = 0;

for (int i = 0; i < 1_000_000; i++) {
    total += i;
}
~~~

The second version avoids wrappers in the accumulator and expresses the exact data type needed for computation. For values that may exceed the int range, choose long or an appropriate type to avoid overflow; do not switch types merely to save a few bytes.

## 9. Pointer chasing, locality, and GC cost

Footprint is not the only factor. How data is laid out affects cache locality and the number of dereferences.

Compare:

~~~java
int[] values;
~~~

with:

~~~java
Integer[] values;
~~~

When traversing int[], the CPU reads contiguous values from one memory region. When traversing Integer[], the CPU reads a reference and then must access the wrapper object at another location in the heap. This adds a dereference step and can cause cache misses.

Common consequences:

- Primitive arrays have good locality for sequential processing.
- Large object graphs create substantial pointer chasing.
- Many small objects increase allocation cost and GC work.
- Reference arrays require GC to scan reference slots to find live objects.
- Primitive arrays contain pure data and do not require GC to trace each element as a reference.

Not every workload is bound by memory locality. If operations are mostly waiting on I/O, accessing a database, or performing heavy computation, replacing Integer[] with int[] might not significantly improve total time. Measure the bottleneck before optimizing.

## 10. False sharing and cache line alignment

Object alignment in the JVM usually refers to the byte boundary at which an object starts and to which its size is rounded. A CPU cache line is a different hardware concept; many modern CPUs use 64-byte cache lines, though the exact size depends on architecture.

**False sharing** occurs when two threads update different variables whose data resides in the same cache line. CPU cache coherence can cause cache lines to bounce ownership between cores, degrading performance even though the threads are not writing to the same logical variable.

For example, two independent counters placed near each other in the same object or in adjacent objects may fall into the same cache line. This is an issue of physical data placement and cannot be concluded purely from field order in source code.

Possible approaches:

- Measure with multithreaded benchmarks to confirm false sharing.
- Separate frequently written data across threads.
- Use thread-partitioned data structures.
- Consider padding or HotSpot's @Contended mechanism once the problem is proven and implementation dependence is acceptable.

@Contended is a HotSpot-specific mechanism, not a portable Java API. How it is enabled and its scope depend on JVM version, possibly requiring flags such as -XX:-RestrictContended. Do not add padding or use internal annotations by guesswork because it increases footprint and can have adverse effects.

## 11. Measure object layout instead of guessing

### 11.1. Java Object Layout (JOL)

JOL is an OpenJDK tool used to observe the object layout of a running JVM. It helps inspect headers, field offsets, padding, alignment, and object graph footprint.

Example:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

public class LayoutDemo {
    static class RecordLike {
        byte flag;
        int count;
        long timestamp;
        Object reference;
    }

    public static void main(String[] args) {
        RecordLike value = new RecordLike();

        System.out.println(ClassLayout.parseInstance(value).toPrintable());

        Object[] graph = {
            value,
            Integer.valueOf(1000),
            new int[10]
        };

        System.out.println(GraphLayout.parseInstance(graph).toFootprint());
    }
}
~~~

Integer.valueOf(1000) uses the standard boxing API; whether the object is reused depends on cache/runtime and should not be used to infer identity.

With JOL, you can use ClassLayout to view the shallow layout of an object and GraphLayout to view the footprint of the object graph reachable from a root. Results depend on JVM, flags, architecture, and object state.

JOL should be added to the classpath as a tooling library. Do not put JOL into a production runtime when measurement is only needed in a test environment.

### 11.2. Instrumentation.getObjectSize

A Java agent can obtain Instrumentation from premain and call:

~~~java
long shallowSize = instrumentation.getObjectSize(object);
~~~

This is an estimate of the shallow object size, excluding the entire object graph that the object references. The value is also not an exact, portable guarantee across JVMs.

Do not use getObjectSize to deduce the total memory of a collection without accounting for referenced objects, backing array storage, and auxiliary objects.

### 11.3. Heap dumps and profilers

Heap dumps show which objects are live, counts of wrappers, arrays, collections, and reference paths keeping them alive. They are useful for finding object retention and analyzing object graphs.

JFR or profilers can report allocation rates, which classes allocate many objects, allocation stacks, and GC times. These data answer whether boxing cost is truly significant in a workload.

Use tools according to the right goal:

| Question | Appropriate tool |
|---|---|
| At which offset is a field located, and does the object have padding? | JOL ClassLayout |
| How much shallow/deep footprint does an object graph occupy? | JOL GraphLayout or heap dump |
| Which wrappers is the process allocating heavily? | JFR allocation events or profiler |
| Which object is retaining memory? | Heap dump and dominator tree |
| What is the compressed oops/alignment configuration? | jcmd VM.flags or PrintFlagsFinal |
| Does an optimization improve throughput/latency? | JMH or representative benchmark |

## 12. Benchmarking boxing cost reliably

Do not compare two snippets by running once and timing with System.nanoTime. JIT warmup, dead-code elimination, escape analysis, GC, and system variance can skew results.

Use JMH to:

- Warm up the JVM before measuring.
- Repeat across multiple iterations and fork processes as needed.
- Prevent results from being eliminated by returning or consuming results.
- Use the GC profiler to observe allocation rate and bytes/op.
- Keep data and workload equivalent across variants.

Benchmark skeleton example:

~~~java
@Benchmark
public long sumPrimitive() {
    long sum = 0;
    for (int value : primitiveValues) {
        sum += value;
    }
    return sum;
}

@Benchmark
public long sumBoxed() {
    long sum = 0;
    for (Integer value : boxedValues) {
        sum += value;
    }
    return sum;
}
~~~

This benchmark measures both representation differences and data access cost. To isolate allocation boxing, add a separate data-creation benchmark and measure allocations. Do not mix array initialization time into a data-reading benchmark if the goal is only to measure traversal.

You can use the JMH GC profiler to observe allocations:

~~~shell
java -jar benchmarks.jar -prof gc
~~~

Run on the exact JDK and configuration similar to production. Record heap size, GC, CPU, compressed oops, alignment, and input data so others can reproduce the results.

## 13. Choosing data representation by workload

| Need | Representation to consider | Reason |
|---|---|---|
| Millions of contiguous integers | int[] or long[] | Contiguous data, few objects, good locality |
| Large number of boolean flags | BitSet | Can store many flags in a bit word |
| Missing/null values for integers | Integer[] or suitable nullable model | References can be null; must account for wrapper cost |
| Arithmetic inside loops | Primitive locals/fields | Avoids unnecessary boxing |
| Large integer collections, sequential access | Specialized primitive collections or arrays | Reduces wrappers and pointer chasing |
| Object data with dedicated behavior | Object model | Preserves encapsulation and domain semantics |
| Dense matrix, row-major traversal | Flat array if suitable | Reduces inner objects and improves locality |
| Independent updates from multiple threads | Partitioned structures or measured padding | Reduces contention and false sharing when evidenced |

Do not turn every model into primitive arrays just to save a few bytes. Objects express invariants, behavior, immutability, and domain boundaries. Switch to flat or primitive-specialized representations only when footprint, allocation, or locality is a measured bottleneck.

## 14. Workflow for investigating abnormal footprint

When a service uses more memory than expected, you can follow this sequence:

1. Identify which data kind dominates: objects, arrays, wrappers, collections, or buffers.
2. Use a heap dump or profiler to find classes with high instance counts and the reference paths retaining them.
3. Use JOL on several representative instances to measure actual layout.
4. Check compressed oops, compressed class pointers, and ObjectAlignmentInBytes via VM.flags.
5. Compare primitive arrays against reference arrays or collections in use.
6. Check for boxing on hot paths, especially accumulators, maps/lists, and APIs accepting wrappers.
7. Use JFR or JMH to measure allocation rate, GC, and throughput/latency.
8. Test representation changes in a representative benchmark, then re-measure under the same configuration.
9. Evaluate maintainability, null semantics, overflow, and concurrency before shipping optimizations to production.

When reading a heap dump, distinguish shallow size from retained size. Shallow size is the size of the object itself; retained size is the amount of memory that can only be freed if that object is no longer held. A reference array may have a large shallow size, while a cache or collection may retain an entire very large graph.

## 15. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| 64-bit JVMs always use 8-byte references | HotSpot can use 4-byte compressed oops |
| Sum of field sizes equals object size | Header, alignment, and padding also apply |
| Fields sit in exact declaration order | The JVM can arrange fields per layout implementation |
| int[] and Integer[] have equivalent footprints | Integer[] stores references and can retain separate wrapper objects |
| Every boxing creates a new object | Wrapper cache and JIT optimizations can eliminate or reuse allocations |
| == compares wrapper values | == compares identity; use equals or unbox to compare values |
| A 2D array is one contiguous block | Java typically creates an outer array and separate inner arrays |
| Object alignment is cache-line alignment | Two different concepts; false sharing depends on placement and hardware |
| Heap dumps show all native memory | Heap dumps mainly show heap objects; Metaspace and native allocations require additional tools |
| The smallest object always yields the fastest program | Locality, allocation rate, GC, CPU, and data design jointly affect performance |

## 16. Takeaways

- An object typically consists of a header, instance fields, and padding; exact layout depends on the JVM implementation.
- HotSpot can use compressed oops and compressed class pointers to reduce reference widths.
- ObjectAlignmentInBytes controls object alignment on HotSpot; it differs from CPU cache-line size.
- Primitive arrays store values directly and contiguously; reference arrays store references to objects.
- Multidimensional arrays in Java are typically arrays of inner arrays.
- Boxing converts a primitive into a wrapper reference; unboxing can throw NullPointerException if the reference is null.
- Wrapper caches allow reuse of certain values, but do not rely on identity beyond Java's guarantees.
- The JIT can eliminate temporary allocations via escape analysis, but escaping or long-lived objects typically must exist.
- Use JOL, heap dumps, JFR, and JMH to measure layout, footprint, allocation, and performance on the target runtime.
- Choose primitives, arrays, wrappers, or object models based on workload, semantics, and measured data.

When footprint grows abnormally, determine object counts and how they reference one another before changing data structures. Comparing layout, allocation rate, and locality across representations on the exact JVM will show which optimizations have real impact.
