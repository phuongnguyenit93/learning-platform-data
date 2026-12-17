# Mark Word, Class Information, and Variations Across Configuration and Versions

Every Java object is managed by the JVM using a runtime structure consisting of a header and the object's data. In HotSpot, the header typically contains a **mark word** and a pointer to the class metadata (Klass pointer); array objects also have a length field. The header helps the JVM identify the object's type, manage synchronization state, store the identity hash code, and support certain garbage collector operations.

However, the header structure is not specified by the Java Language Specification or the JVM Specification as a fixed byte layout. The mark word, class pointer width, compressed oops, object alignment, and field positions are implementation details. They can vary by JVM, CPU architecture, JDK version, heap size, and startup flags.

Therefore, when measuring object size or investigating memory performance, it is necessary to distinguish Java's logical model from the physical layout of a specific JVM. This lesson focuses on HotSpot, explaining common components in the object header, the states the mark word can represent, configurations that alter layout, and how to verify them with tools.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the object header and the role of the mark word in HotSpot.
2. Distinguish between mark word, Klass pointer, array length, and instance data.
3. Describe information that may be stored in the mark word, such as lock state, identity hash code, and GC age.
4. Explain why lock state and computing the identity hash code can modify the mark word.
5. Distinguish compressed ordinary object pointers (compressed oops) from compressed class pointers.
6. Calculate and estimate object size taking into account header, fields, and alignment.
7. Recognize the impact of architecture, heap size, collector, JVM flags, and JDK version.
8. Use Java Object Layout (JOL), jcmd, and JVM flags to measure actual layout.
9. Avoid depending on internal object layout in application code.

## 1. Object header and object layout

### 1.1. Java does not dictate what header an object must have

Java defines the observable behavior of an object: data types, fields, identity, synchronization, access, and lifecycle. The specification does not require every JVM to use the same number of header bytes or the same bit positions for each piece of information.

HotSpot needs certain metadata and runtime state to manage an object. A common layout can be visualized as follows:

~~~text
Regular object in HotSpot (conceptual model)

+---------------------------------------+
| Mark word                             |
| - lock / monitor state                |
| - identity hash code (when present)   |
| - GC age or other runtime info        |
+---------------------------------------+
| Klass pointer                         |
| - reference to type metadata in       |
|   Metaspace                           |
+---------------------------------------+
| Instance fields                       |
| - inherited fields and class fields   |
+---------------------------------------+
| Alignment padding                     |
+---------------------------------------+
~~~

This is a conceptual diagram, not a byte-layout contract for every HotSpot build. For array objects, the header typically includes an additional field storing the array length before the first element. Certain HotSpot builds and special configurations may use a different compact object header layout.

### 1.2. Common components

| Component | Role | Is it Java field data? |
|---|---|---|
| Mark word | Lock state, identity hash, age, and object management information | No |
| Klass pointer | Links the object to its class metadata in the JVM | No |
| Array length | Stores the number of elements in the array | Not a field declared in source |
| Instance fields | Object data such as int, long, reference | Yes |
| Padding | Byte padding so the object meets alignment | No |

The mark word and Klass pointer belong to the object header. Instance fields are data declared or inherited by the class. Padding is added to satisfy alignment requirements and does not represent a Java variable.

### 1.3. Regular objects and arrays

A regular object does not need to store a separate length. The JVM knows the field layout from class metadata.

An array needs to store its length because the element count is part of the array's own state. Conceptual layout:

~~~text
Object array or primitive array

+---------------------------------------+
| Mark word                             |
+---------------------------------------+
| Klass pointer                         |
+---------------------------------------+
| Array length                          |
+---------------------------------------+
| Element 0                             |
| Element 1                             |
| ...                                   |
| Element n - 1                         |
+---------------------------------------+
| Alignment padding                     |
+---------------------------------------+
~~~

For an object array, each element is a reference. For a primitive array, elements are the corresponding primitive data. Element size depends on the type and the JVM's reference configuration.

### 1.4. Headers are not directly accessible Java objects

Normal Java code has no standard API to read the mark word or Klass pointer. Operations such as getClass(), hashCode(), synchronized, and GC use runtime behavior provided by the JVM; they do not permit applications to rely on internal header offsets.

Tools like JOL can measure and display the layout of a specific JVM. Unsafe, debuggers, or heap analysis tools may access lower-level information, but those are diagnostic tools or internal APIs, not portable interfaces for applications to manipulate headers.

## 2. What information does the mark word store?

### 2.1. The mark word is a flexible state region

In traditional HotSpot, the mark word is a word in the header used to store certain state that changes over the object's lifecycle. Commonly mentioned pieces of information include:

- Synchronization or object lock state.
- Identity hash code if already computed.
- GC age in configurations/collectors that use an age field in the header.
- Biased locking information in older versions that supported that mechanism.
- Alternative state or values when the object is locked or its monitor is inflated.

Not all of this information coexists as independent fields at all times. Some bits are interpreted differently depending on lock state. When an object is locked or its monitor is inflated, the mark word may be used to reference a lock record or monitor structure instead of holding all the same information as in the unlocked state.

### 2.2. Bit layout depends on version and configuration

In older HotSpot diagrams, a 64-bit mark word is often depicted with bits reserved for lock state, biased-lock flag, age, and hash code. This is a useful historical model for understanding the idea, but it should not be used as a fixed bit map for every JDK.

The specific interpretation can vary depending on:

- HotSpot version.
- 32-bit or 64-bit architecture.
- Locking mechanism enabled.
- Whether the object is unlocked, locked, or monitor-inflated.
- Whether the object already has an identity hash code.
- Garbage collector and GC state.
- Compact object headers configuration if supported by the JVM build.

Therefore, header analysis notes should record at least the JVM version, vendor/build, architecture, and relevant flags. You should not take a mark word diagram from an old blog post and deduce bit offsets for a current production runtime.

### 2.3. Lock state

When an object is used as a monitor, the JVM needs to track synchronization state. For example:

~~~java
final class Counter {
    private int value;

    void increment() {
        synchronized (this) {
            value++;
        }
    }
}
~~~

The synchronized block requires the thread to own the object's monitor before executing the protected region. HotSpot can use fast locking paths under low contention, then transition to an appropriate monitor structure when needed.

In HotSpot implementations, the mark word can encode lock state or hold a value referencing a lock/monitor structure. When a monitor is inflated, synchronization information is managed in a separate monitor structure and the header may hold a corresponding marker or reference.

You should not assume that every entry into synchronized always allocates a heavy monitor. The JVM has multiple optimization strategies for uncontended or low-contention cases; exact strategies vary across versions.

### 2.4. Lightweight locking and monitor inflation

The states can be visualized in a simplified way:

~~~mermaid
flowchart TD
    A["Unlocked object"] --> B["Thread enters synchronized"]
    B --> C["Fast / lightweight lock path"]
    C --> D{"Contention or full monitor needed?"}
    D -->|No| E["Execute critical section"]
    E --> F["Exit lock region"]
    F --> A
    D -->|Yes| G["Inflate monitor"]
    G --> H["Synchronize via monitor structure"]
    H --> I["Release monitor"]
    I --> A
~~~

This is a conceptual model. HotSpot has changed locking representations and implementations across versions; builds may use stack locking, lightweight locking, or other optimizations. The diagram only illustrates the idea of transitioning from a lightweight lock path to a full monitor structure when required.

Monitor inflation can occur upon contention, wait/notify, or other runtime requirements needing monitor state. Once a monitor has inflated, it does not necessarily revert immediately to a lightweight form after the critical section ends; deflation depends on runtime mechanisms and appropriate timing.

### 2.5. Biased locking is a historical mechanism

Older HotSpot versions supported biased locking, allowing an object to bias toward one thread to reduce synchronization overhead when only a single thread uses the monitor most of the time.

Biased locking was deprecated and disabled by default starting in JDK 15 per JEP 374. Support status and related flags depend on version; it should not be used as the default model when explaining locking on modern JDKs.

When reading old documentation with biased-lock bits or the UseBiasedLocking option, check the JDK version in use before applying it. A mark word diagram showing a biased-lock bit does not accurately describe the header of every modern JVM.

## 3. Identity hash code and the mark word

### 3.1. Distinguishing hashCode from identity hash code

An object can override hashCode():

~~~java
final class Customer {
    private final String id;

    Customer(String id) {
        this.id = id;
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
~~~

In this example, hashCode() returns a hash based on id. It is not necessarily the identity hash code managed by the JVM.

System.identityHashCode(object) returns the identity hash code according to Object's behavior, even when the class overrides hashCode(). This value is tied to the object's identity during the object's lifetime per the API contract, but it is not guaranteed to be unique across all objects.

~~~java
Customer customer = new Customer("C-42");

int logicalHash = customer.hashCode();
int identityHash = System.identityHashCode(customer);
~~~

The two values may differ.

### 3.2. Identity hash can be stored in the mark word

In traditional HotSpot, when the identity hash code is requested for the first time, the JVM may compute and store that value in the mark word. Calling:

~~~java
int hash = System.identityHashCode(object);
~~~

can alter the object's header state.

The hash value is not necessarily computed when the object is created. An object whose identity hash has never been needed may not yet have this value in its header.

If the object is locked or its monitor is inflated, the mark word may already be used to represent lock state. In that case, the JVM must preserve or store the hash information via an appropriate mechanism, such as in a displaced header or monitor metadata. Details are implementation-dependent.

### 3.3. Why can identity hash and locking interact?

The mark word has finite capacity and is used for multiple states. When an identity hash code is generated while an object is locked, the JVM must preserve both the lock state and the identity hash. This may cause the JVM to use a different storage path or affect locking optimizations.

This observation should not be turned into a rule that calling identityHashCode always inflates monitors or always makes synchronized slow. The impact depends on object state, HotSpot version, and the locking mechanism.

When investigating performance, benchmark the actual workload and compare cases with and without identityHashCode calls before drawing conclusions.

### 3.4. Identity hash is not an object address

System.identityHashCode(object) must not be treated as a memory address or object offset. GC can move objects in the heap; identity hash still needs to maintain stable behavior per the Java contract.

An identity hash value can collide between two different objects. It also provides no information about the object's location in the heap.

## 4. GC age and object management information

### 4.1. Age in generational garbage collection

Some garbage collectors divide the heap into regions or generations by object age. Objects surviving young generation collections may be considered older and eligible for promotion to an older region/generation.

In traditional HotSpot, the mark word can contain a small age field representing the object's age across collection cycles. This value is used by the collector's promotion/tenuring policy.

~~~text
New object
    |
    v
Young generation
    |
    | survives collection
    v
Age increases per collector policy
    |
    +---- reaches tenuring threshold ----> Old generation
    |
    +---- below threshold ---------------> remains in young
~~~

The diagram is a typical generational model. Not every collector or version uses the exact same way of storing age in the mark word. G1, Parallel GC, Serial GC, and other collectors have different object management policies; some collectors may use auxiliary information or different representations.

### 4.2. Age is not wall-clock age

An object's GC age is not the number of seconds the object has existed. It typically reflects the number of relevant collection cycles survived or a similar internal metric.

A newly created object that lives for a long time without undergoing young collections may have a low age. An object retained across many collection cycles can have a high age even over a shorter wall-clock duration.

### 4.3. Tenuring tuning should not rely solely on the mark word

Options such as MaxTenuringThreshold can influence the promotion age threshold in certain collectors. However, a collector may dynamically adjust thresholds or apply its own policies.

When investigating allocation and promotion, combine:

- GC logs.
- JFR allocation and GC events.
- Heap occupancy before/after collection.
- Survivor/tenuring statistics if provided by the collector.
- Actual JVM flags.

You should not read a few mark word bits and infer an object's entire GC history.

## 5. Klass pointer and class information

### 5.1. What is the Klass pointer?

In HotSpot, an object header typically has a pointer to internal metadata describing the object's class. This metadata is commonly called Klass. It stores information needed by the JVM to know what type the object belongs to, its field layout, how method dispatch works, and other runtime attributes.

~~~text
Object reference
      |
      v
+----------------------------+
| Object header              |
|                            |
| Mark word                  |
| Klass pointer -------------+------+
+----------------------------+      |
| Instance fields            |      |
+----------------------------+      |
                                      v
                             +----------------------+
                             | Klass metadata       |
                             | - class identity     |
                             | - field layout       |
                             | - method metadata    |
                             | - superclass         |
                             | - interfaces         |
                             +----------------------+
                                      |
                                      v
                                  Metaspace
~~~

The Klass pointer is not a pointer to the java.lang.Class mirror object. It points to HotSpot's internal metadata. The Class object returned by Java reflection is a Java object representing the type at runtime and is linked to that metadata.

### 5.2. Where does class metadata live?

In modern HotSpot, class metadata is managed in Metaspace. Metaspace is a native memory region dedicated to class metadata, not the regular Java heap.

Various class-related data may live in multiple places:

- Klass metadata and method metadata in Metaspace.
- The class mirror as a java.lang.Class object in the heap.
- Static fields accessed via the class mirror or VM mechanism depending on version.
- Runtime constant pool and related structures in the appropriate metadata/runtime areas.

You should not describe all class data as a single block residing solely in the heap or in Metaspace. The exact organization is an implementation detail.

### 5.3. What does the Klass pointer help the JVM do?

When the JVM processes an object, class metadata enables:

- Type checking and casts.
- Method dispatch based on runtime type.
- Locating fields and field offsets.
- Resolving superclasses/interfaces.
- Handling reflection.
- Assisting GC in scanning references according to the object's layout.
- Providing information for the JIT and runtime.

This is why every object needs to be linked to metadata describing its type.

### 5.4. Two objects of the same class share metadata

Two instances of the same class definition typically point to the same Klass metadata:

~~~text
Object A ----+
             |
             +----> Klass metadata: com.example.Order
             |
Object B ----+
~~~

Each object has its own mark word and instance data. Class metadata is shared among instances created by the same defining class loader.

If two class loaders define two classes with the same binary name, they have two distinct class definitions and runtime metadata structures. Therefore, objects from two loaders cannot necessarily be cast to one another even when the class name is identical.

## 6. Compressed pointers: compressed oops and compressed class pointers

### 6.1. Why compress pointers?

On a 64-bit JVM, addresses/references can typically require 64 bits. If every object reference used 8 bytes, objects with many reference fields or large object arrays could consume significantly more heap.

HotSpot can use compressed ordinary object pointers (compressed oops), representing heap references with a narrower value, usually 32 bits, and decoding them to addresses when needed.

Common benefits:

- Reduced reference field size.
- Reduced object array size.
- Lower heap footprint and cache pressure.
- Potentially allowing more objects to fit in the same heap capacity.

The compression mechanism relies on a suitable heap base and shift/alignment. A 32-bit value stored in an object should not be treated as an absolute address; it typically needs to be decoded.

### 6.2. Compressed oops differ from compressed class pointers

Two flags are commonly mentioned:

- UseCompressedOops: compresses ordinary object pointers, i.e., references to objects in the heap.
- UseCompressedClassPointers: compresses the pointer to class metadata/Klass in the header.

They serve two different kinds of pointers.

| Type | Points to | Typical impact |
|---|---|---|
| Compressed oops | Objects in the heap | Size of reference fields and object array elements |
| Compressed class pointers | Klass metadata | Size of the class pointer part in the object header |

A JVM may support both and often enables them automatically depending on heap/platform conditions, but you should not assume they are always in the same state. Check the actual runtime flags.

### 6.3. Typical 64-bit object layout

A common example on 64-bit HotSpot with compressed class pointers:

~~~text
Object header (common example, not a JVM standard)

Offset 0:  8 bytes  Mark word
Offset 8:  4 bytes  Compressed Klass pointer
Offset 12: ...      Instance fields
             ...    Alignment padding
~~~

If compressed class pointers are disabled, the Klass pointer may take 8 bytes:

~~~text
Object header (illustrative when class pointer is 64-bit wide)

Offset 0:  8 bytes  Mark word
Offset 8:  8 bytes  Klass pointer
Offset 16: ...      Instance fields
             ...    Alignment padding
~~~

When object layout changes, field offsets and total object size can also change. Do not hardcode offsets from one configuration and use them on another machine.

### 6.4. Heap size affects compressed oops

Compressed oops can only represent a certain address range after decoding. HotSpot chooses the compression mode and decoding method based on heap range, alignment, and architecture.

When the heap exceeds a threshold suitable for compressed mode, the JVM may disable compressed oops or choose another mode. Exact thresholds depend on configuration and implementation; do not memorize a single fixed number and apply it to every machine.

A larger heap may reduce compression capability or increase reference size, thereby increasing the footprint of an object graph. However, a larger heap can also reduce GC pressure. Both footprint, throughput, and latency must be measured.

### 6.5. Do not equate compressed oops with CPU pointer compression

Compressed oops is a reference representation technique managed by the JVM. It is not the CPU automatically compressing every 64-bit address in an application. The JVM decodes or encodes references according to runtime rules and can optimize those operations in machine code.

## 7. Alignment, padding, and object size

### 7.1. Objects are typically aligned

HotSpot typically aligns objects to a specific byte boundary, commonly 8 bytes. An object with a logical size of 13 bytes may need to be rounded up to 16 bytes to satisfy alignment.

Alignment makes memory access and certain runtime operations more efficient, while also supporting assumptions of the collector and pointer compression.

HotSpot options such as ObjectAlignmentInBytes can change the alignment boundary within the range supported by the VM. Changing alignment can affect object size, pointer compression capability, and overall heap footprint.

### 7.2. Object estimation examples

Consider a simple class:

~~~java
class Point {
    int x;
    int y;
}
~~~

In a common 64-bit HotSpot configuration with compressed class pointers and 8-byte object alignment, an illustrative layout:

~~~text
Mark word                    8 bytes
Compressed Klass pointer     4 bytes
int x                        4 bytes
int y                        4 bytes
------------------------------------
Total before alignment      20 bytes
Rounded for alignment       24 bytes
~~~

The 24-byte figure is only an illustrative layout example. Actual results may differ due to compact object headers, field layout, VM version, flags, and alignment.

A class with reference fields is also affected by compressed oops:

~~~java
class Node {
    Object value;
    Node next;
    int flags;
}
~~~

If references are 4 bytes, the total layout can be significantly smaller than with 8-byte references. However, padding and field ordering can still change the final size.

### 7.3. Field layout is not guaranteed to follow source order

You should not assume fields always lie in an object in the exact order declared in source code. The JVM may reorder fields according to implementation rules to satisfy alignment, reduce padding, or meet compatibility requirements.

Inherited fields also affect layout. HotSpot may place superclass and subclass fields using an internal strategy; actual offsets should be measured rather than deduced by eye from source code.

Certain annotations or special options, such as @Contended in supported environments, can add padding to reduce false sharing. This is a CPU cache optimization topic and should not be used casually because it increases footprint.

### 7.4. Static fields do not reside in each instance

For example:

~~~java
class Session {
    static int activeCount;
    long createdAt;
    Object owner;
}
~~~

activeCount is a static field, shared at the class level, not duplicated inside every Session object like createdAt and owner.

The object header does not store all static state. Class metadata and static field storage belong to class runtime management, not the instance data portion of each object.

### 7.5. Arrays have an additional length field

For an array, besides the header there is typically a length field. For example, an int[10] needs space for 10 int elements plus the header and padding.

Size can be estimated as:

~~~text
Array size ≈ aligned(
    object header
    + array length field
    + element count × element size
)
~~~

For Object[], element size depends on compressed oops. For long[], each long element occupies 8 bytes per the Java model. This is an estimation formula; exact layout should be measured on the running JVM.

## 8. Compact Object Headers and changes across versions

### 8.1. Why does HotSpot change the object header?

The object header is per-object overhead. In applications creating millions or billions of small objects, a few extra bytes per object can make a substantial difference in heap footprint.

Optimization directions include:

- Compressing the class pointer.
- Compressing object references.
- Changing how lock state/hash/age are represented.
- Reducing header size with compact object headers.
- Changing alignment or field packing.

These optimizations must preserve Java semantics: identity, synchronization, type checking, GC, and reflection must continue working as specified.

### 8.2. Compact Object Headers

Some newer HotSpot builds provide or experiment with a Compact Object Headers mechanism to reduce header overhead by combining or compressing state and class metadata information more efficiently.

Feature status, flag names, and support levels depend on the JDK release. On builds with experimental support, you may encounter options such as:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
~~~

Not every JDK build accepts this option. Check the flags of the exact runtime before trying it:

~~~bash
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version
~~~

Compact headers can change how the mark word is interpreted, Klass metadata offsets, and object sizes. Traditional header diagrams may no longer hold when this feature is enabled.

Do not enable experimental features in production solely because a single measurement showed a few bytes saved. You must verify stability, vendor support, configuration limits, and performance on real workloads.

### 8.3. Biased locking and modern locking

Older HotSpot documentation may describe a mark word with a biased-lock bit. Biased locking was deprecated and disabled by default in JDK 15. Later releases have continued evolving locking strategies; do not infer current state solely from JDK 8 or JDK 11 documentation.

When comparing two JDK releases, inspect:

- The default locking mechanism of each release.
- Whether locking flags still exist or have been removed.
- Mark word structure by implementation.
- JOL results under the same architecture and alignment.
- JFR or benchmarks on contention under similar workloads.

### 8.4. JVM vendors and collectors can also differ

HotSpot is a widely used JVM implementation, but not every JVM uses the same object header. OpenJ9, GraalVM distributions, or other VMs may have their own layouts and object management mechanisms.

Even within HotSpot, collectors and versions can affect internal information kept in the header or auxiliary structures. Therefore, do not treat an object size reported by JOL on one vendor as a universal value for Java.

## 9. Measuring object layout with JOL

### 9.1. What is JOL?

Java Object Layout (JOL) is a toolkit in the OpenJDK ecosystem for observing object, class, and footprint layouts on the running JVM.

JOL is useful for answering:

- How many bytes does the header occupy?
- Is the Klass pointer compressed?
- At which offset does each field reside?
- Does the object have padding?
- What do an array's header and length look like?
- How much memory does an object graph consume under the current JVM layout?

JOL reflects the current implementation and configuration; it does not turn that layout into a portable Java standard.

### 9.2. Example using ClassLayout

Add the JOL Core dependency to your project according to the version you are using. For example:

~~~java
import org.openjdk.jol.info.ClassLayout;

class Point {
    int x;
    int y;
}

public class LayoutDemo {
    public static void main(String[] args) {
        Point point = new Point();

        System.out.println(
            ClassLayout.parseInstance(point).toPrintable()
        );
    }
}
~~~

JOL can print the offset, size, and contents of each part of the object. The output typically shows the mark word, class pointer, fields, and padding.

For a class without an instance or to inspect class layout:

~~~java
System.out.println(ClassLayout.parseClass(Point.class).toPrintable());
~~~

### 9.3. Measuring graphs and footprints

An object can hold many other objects via references. To inspect the footprint of an object graph:

~~~java
import org.openjdk.jol.info.GraphLayout;

System.out.println(
    GraphLayout.parseInstance(root).toFootprint()
);
~~~

GraphLayout helps estimate the size of objects reachable from a root according to how JOL traverses the graph. It does not replace a heap dump or profiler retained-size analysis: objects may be shared across multiple roots, held via weak references, or involve GC/runtime details not reflected by a simple count.

### 9.4. Verifying that JOL detects the VM layout

JOL needs the ability to observe the JVM's layout. If the environment blocks attach, lacks permissions, or uses an incompletely supported implementation, JOL may warn or fail to determine certain details.

Read JOL's warnings rather than taking only the final number. Compare results on the exact JDK, vendor, architecture, and flags under investigation.

## 10. Checking JVM flags and actual configuration

### 10.1. Viewing effective flags

You can print flags:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Focus on relevant flags:

- UseCompressedOops.
- UseCompressedClassPointers.
- ObjectAlignmentInBytes.
- UseBiasedLocking on older JDKs that still support it.
- Flags related to compact object headers if provided by the runtime.
- Heap flags such as InitialHeapSize and MaxHeapSize.

Flag names and statuses depend on version/vendor. A flag may be ergonomic, experimental, deprecated, or no longer present.

### 10.2. Viewing flags of a running process with jcmd

For a running Java process:

~~~bash
jcmd PID VM.flags
jcmd PID VM.flags -all
jcmd PID VM.info
~~~

Replace PID with the actual process ID. VM.flags shows the process's flags; VM.info provides additional JVM and environment details. Available commands and detail levels depend on the JDK.

Do not simply run java -XX:+PrintFlagsFinal in your shell and assume that is the service's configuration. The service may use a different JDK, a different wrapper, or flags passed through environment variables/launchers.

### 10.3. Comparing two configurations

To evaluate the impact of compressed oops or class pointers, you can create a small program and run it under two controlled configurations:

~~~bash
java -XX:+UseCompressedOops -cp app.jar LayoutDemo
java -XX:-UseCompressedOops -cp app.jar LayoutDemo
~~~

Only test flags supported by the current runtime. For compressed class pointers, you can test similarly if allowed by the JVM:

~~~bash
java -XX:-UseCompressedClassPointers -cp app.jar LayoutDemo
~~~

Do not change many flags at once if the goal is to isolate cause. Record the JDK version, heap size, object alignment, collector, and JOL output for each run.

## 11. Reading object layouts and reasoning about memory

### 11.1. Do not just sum field sizes

Suppose a class has:

~~~java
class Record {
    byte state;
    long timestamp;
    Object payload;
    int count;
}
~~~

You cannot take 1 + 8 + 4 + 4 and conclude the object occupies 17 bytes. You also need to account for:

- Mark word.
- Klass pointer.
- Alignment of each field under VM layout.
- Reference size under compressed oops.
- Padding between fields or at the end of the object.
- Inherited fields if any.
- Compact header/alignment configuration.

Use JOL to confirm instead of guessing.

### 11.2. Small objects can suffer high header overhead

An object containing only one boolean still needs a header, and its final size can be much larger than one byte of data. If an application creates millions of wrappers or small objects, headers and padding can take up a significant portion.

This does not mean you should replace every object with primitive arrays or complex structures. An object model provides encapsulation, extensibility, and clean APIs. Optimization should be based on profiling and workload.

### 11.3. Reference size affects the object graph

If a node has many references, compressed oops can substantially reduce reference field sizes. However, the practical benefit depends on the proportion of references in the object graph.

For example:

~~~java
class TreeNode {
    TreeNode parent;
    TreeNode left;
    TreeNode right;
    Object value;
    int flags;
}
~~~

Four references can occupy 16 bytes when compressed oops uses 4 bytes per reference, or 32 bytes when each reference occupies 8 bytes, excluding header, other fields, and padding. This is only a comparison of the reference part; the final layout must be measured.

### 11.4. Larger alignment can increase padding

Increasing ObjectAlignmentInBytes may help certain pointer compression modes or memory accesses, but it can also increase padding across many small objects.

If each object grows by 8 bytes and the application has tens of millions of objects, the cumulative overhead can be large. Do not change alignment based solely on a microbenchmark; measure heap footprint and GC behavior on the real application.

## 12. Connection to GC, heap dumps, and JFR

### 12.1. Heap dumps show objects and reference paths

A heap dump can help analyze:

- Object counts by class.
- Shallow size of each object.
- Retained size of object graphs.
- GC roots and reference paths keeping objects alive.
- Data structures or caches consuming heap.

Headers are typically included in shallow size according to the tool's layout/format, though a heap dump does not necessarily display individual mark word bits directly. When exact byte layout is needed, use JOL or a JVM-appropriate tool.

### 12.2. JFR helps observe allocation and GC

Java Flight Recorder can record:

- Allocations by class and stack trace.
- Garbage collection events.
- Object counts/sizes in certain event types or profiles.
- Thread contention and monitor events.
- Timing and CPU load associated with the workload.

JFR is not a tool for directly reading the mark word of every object. It helps understand allocation rate, object lifetime, and GC pressure to determine whether layout optimization is worthwhile.

### 12.3. Combining tools

| Question | Appropriate tool |
|---|---|
| What is the exact byte layout of a specific object? | JOL ClassLayout |
| What is the footprint of an object graph? | JOL GraphLayout, heap dump analyzer |
| Which class creates many objects? | JFR allocation events, profiler |
| Which object is keeping the heap alive? | Heap dump, dominator tree, GC root path |
| Does the JVM have compressed oops enabled? | jcmd VM.flags, PrintFlagsFinal |
| What is the current object alignment? | JVM flags |
| Is class metadata growing abnormally? | Metaspace metrics, GC logs, jcmd VM.metaspace if supported |
| Is lock contention significant? | JFR monitor/lock events, thread dump |

No single tool answers every question. JOL explains layout, JFR explains runtime behavior over time, heap dumps explain the live object graph, and jcmd reports JVM configuration.

## 13. Practical scenarios

### 13.1. Heap grows after a JDK upgrade

After upgrading the JDK, an application has a higher heap footprint even though object counts remain nearly unchanged.

Possibilities to check:

- Compressed oops or compressed class pointers changed state.
- Different object alignment.
- Header layout changed.
- Field layout changed due to compiler/VM.
- New dependencies added fields or intermediate objects.
- GC or workload changes caused objects to live longer.

Workflow:

1. Record the JDK vendor/version and flags of the old and new processes.
2. Use the same workload and the same heap constraints.
3. Measure representative classes with JOL.
4. Compare object counts, shallow size, and retained size in heap dumps.
5. Use JFR to inspect allocation rate and lifetimes.
6. Determine whether the difference is due to layout or a changed object graph.

### 13.2. Many small objects cause high heap consumption

An application stores millions of wrapper objects or nodes with few fields. The shallow size of each object may be larger than the useful data due to headers and padding.

Directions to consider:

- Use primitive collections if the workload and API suit them.
- Combine small objects into a more compact structure.
- Avoid creating unnecessary temporary objects on hot paths.
- Use object pooling only when a benefit is measured and lifecycle is safely managed.
- Keep a clean object design if the cost is not a bottleneck.

Before changing the data model, measure the header/padding ratio on actual classes with JOL and inspect the allocation profile.

### 13.3. Synchronized slows down after computing identity hash

An application calls System.identityHashCode() on an object used as a monitor. After a change, contention or throughput appears different.

Things to check:

- Is the object frequently locked concurrently?
- Is the identity hash computed before or while the object is locked?
- Did monitor inflation and contention increase?
- Did the JDK change its locking implementation?
- Can a private lock object be used to separate the domain object's identity hash from the monitor?

Do not conclude identity hash is the cause based solely on correlation. Use JFR lock events, benchmarks, and verify other workload changes.

### 13.4. Disabling compressed oops increases heap usage

If compressed oops is disabled, each reference can become wider. Objects containing many references and object arrays may grow in size.

This can cause:

- Higher heap occupancy.
- Lower cache locality.
- More bytes for GC to scan.
- Fewer objects fitting within the same heap capacity.

However, an uncompressed configuration may be appropriate in certain very large heap environments or specific address constraints. Decide only after measuring throughput, latency, and footprint.

## 14. Misconceptions to avoid

1. **Assuming the JVM Specification defines the mark word.** The mark word is a HotSpot implementation detail, not a mandatory layout for every JVM.
2. **Assuming the mark word always holds hash, lock, and age simultaneously.** Bits can be interpreted differently depending on state and version.
3. **Assuming the Klass pointer points to the java.lang.Class object.** It links the object to internal Klass metadata; the Class mirror is a separate Java object.
4. **Assuming compressed oops and compressed class pointers are the same thing.** One compresses references to heap objects; the other compresses class metadata pointers.
5. **Assuming the identity hash code is the object address.** The hash is not an address and is not guaranteed to be unique.
6. **Assuming calling hashCode() always writes an identity hash into the mark word.** A class can override hashCode; System.identityHashCode requests the identity hash per API.
7. **Assuming every synchronized creates a heavy monitor.** HotSpot has fast locking paths and locking strategies vary across versions.
8. **Assuming biased locking is default on modern JDKs.** This mechanism was deprecated and disabled by default starting in JDK 15; verify the specific runtime.
9. **Assuming GC age is age in seconds.** Age is internal information related to collection cycles/promotion, not wall-clock lifetime.
10. **Assuming fields appear in exact source order.** The VM may reorder fields and add padding.
11. **Assuming static fields reside in every object.** Static state is class-scoped, not duplicated per instance.
12. **Assuming object size equals the sum of its fields.** You must account for header, alignment, padding, and reference width.
13. **Assuming JOL gives one portable number.** JOL measures the layout of the running JVM/configuration.
14. **Assuming increasing heap always shrinks or grows objects by a fixed rule.** Heap size can affect compressed pointers, but outcomes depend on the runtime.
15. **Assuming disabling compressed oops always improves performance.** Wider references can increase memory traffic and footprint.
16. **Assuming compact object headers exist in every JDK.** Features and flags depend on version/vendor and may be experimental.
17. **Assuming application code can rely on header offsets.** Internal offsets are not a stable API and can change between builds.

## Conclusion

In HotSpot, an object header typically contains a mark word and a Klass pointer; arrays also include a length field. The mark word is a flexible state region that can relate to locking, identity hash code, and GC age. The Klass pointer connects the object to class metadata, while instance fields hold the object's own data. Compressed oops and compressed class pointers reduce the size of two different kinds of references; alignment and padding further affect total footprint.

Exact layouts vary by JVM implementation, architecture, JDK version, heap size, and flags. Use JOL to measure layout, jcmd to verify configuration, JFR to understand allocation/GC/locking, and heap dumps to analyze object graphs. Use those measurements to make verified optimization decisions rather than embedding assumptions about mark words or object offsets into application logic.
