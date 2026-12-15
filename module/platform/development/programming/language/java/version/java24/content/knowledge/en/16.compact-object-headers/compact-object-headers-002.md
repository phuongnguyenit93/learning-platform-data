# Mark Word, Class Pointer, Alignment, and Object Header Size

## 1. Problem to Solve and Current Status

Every Java object allocated on the heap by HotSpot has an **object header** containing metadata so the JVM knows which class the object belongs to, manages `synchronized`, tracks the identity hash code, and supports the garbage collector (GC). Before Compact Object Headers, on 64-bit HotSpot with compressed class pointers, an ordinary object's header consisted of an **8-byte mark word + 4-byte class pointer = 12 bytes**. Without compressed class pointers, the header could be **16 bytes**.

For applications creating millions of small objects, repeated per-object metadata is a significant cost. **Compact Object Headers (COH)** pack the necessary metadata into **a single 64-bit (8-byte) word**, reducing footprint, increasing data density in CPU caches, and potentially reducing GC work. This is a **memory layout change inside HotSpot**, requiring no Java source code edits or changes to `Object` contracts.

This lesson belongs to the **Compact Object Headers** chapter of module `JAVA_VERSION_JAVA24`, focusing specifically on four concepts: **mark word**, **class pointer**, **alignment**, and **object header size**. Notably, shrinking a header from 12 to 8 bytes **does not mean every object on the heap shrinks by exactly 4 bytes**; alignment can cause specific objects to save 0 or 8 bytes.

### Current Status by JDK (as of November 29, 2026)

| Version | JEP and Maturity | Default on 64-bit HotSpot | Appropriate Usage |
| --- | --- | --- | --- |
| **JDK 24** | [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) | **Off** | Enable only when evaluating the feature using `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. |
| **JDK 25 LTS** | [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): **product/final** | **Off** | Can be enabled with `-XX:+UseCompactObjectHeaders`, no experimental unlock needed. |
| **JDK 26** | Product feature remains supported | **Off** | Enable after measurements and compatibility testing; do not use legacy experimental syntax. |
| **JDK 27** | [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534) | **On** | Normally **no flags needed**; can temporarily compare/roll back with `-XX:-UseCompactObjectHeaders`. |

**Important note:** JDK 27 enables compact headers by default. Many articles about Java 24–25 still instruct enabling it manually, but that is **not the default requirement on JDK 27**. The flag to disable `UseCompactObjectHeaders` on JDK 27 still works today, though Oracle has announced **plans to deprecate/remove it in the future**; do not design new systems with long-term reliance on the legacy layout. JDK 27 has also made `UseCompressedClassPointers` **obsolete**; see section 10.

### Learning Objectives

After this lesson, you will be able to:

1. Describe **mark word** metadata and the role of the **class/klass pointer**.
2. Understand how HotSpot compacts a 96-bit or 128-bit header into **64 bits**.
3. Calculate **shallow object size** with alignment/padding and explain why savings are uneven.
4. Distinguish **ordinary objects**, **array headers**, **instance fields**, **reference fields**, and **metaspace**.
5. Enable/disable or inspect `UseCompactObjectHeaders` properly on JDK 24, 25–26, and 27.
6. Verify using Java Object Layout (JOL), `jcmd GC.class_histogram`, and A/B benchmarks rather than inferring solely from header byte counts.
7. Avoid relying on internal byte offsets/bitfields when writing libraries, agents, or JNI/FFM code.

## 2. How Does a Java Object Sit in Memory?

At a conceptual level, an ordinary object on the heap has the following parts:

```text
+--------------------------+
| Object header            |  JVM metadata
+--------------------------+
| Instance fields          |  int, long, references, ...
+--------------------------+
| Internal padding/gaps    |  May exist due to per-field alignment
+--------------------------+
| Object-end padding       |  Rounds object size up to alignment boundary
+--------------------------+
```

**The header is not field data declared by the programmer**, nor is it the metadata in `Class<?>`. Each object has its own header. Class `Klass` metadata resides in VM-managed memory (typically **metaspace**), while the object header holds a **reference/encoding** to locate that metadata.

For **arrays**, HotSpot must also store the **array length**. Thus, an ordinary 64-bit array header can consist of a mark word, class pointer, and an additional 4-byte length; compact layout still needs the array length, so an array header is not merely 8 bytes.

Three terms to distinguish:

| Term | Meaning |
| --- | --- |
| **Header size** | Size of metadata at the start of an object; legacy is typically 12 bytes, compact is 8 bytes on 64-bit HotSpot using compressed class pointers. |
| **Shallow size** | Size of **the object itself** on the heap: header + fields/array elements + padding. Excludes sizes of objects pointed to by references. |
| **Retained size** | Memory that would be freed if an object and all objects reachable only through it were removed; depends on the **reference graph**, not directly derived from the header. |

For example, an `ArrayList<Point>` may have **one `ArrayList` object, one backing `Object[]`, and many `Point` objects**. Shrinking the `Point` header can be much more impactful than shrinking the `ArrayList` header when millions of `Point` instances exist.

## 3. Mark Word: 8 Bytes Holding Object Lifecycle State

The **mark word** in traditional 64-bit HotSpot is a **64-bit** word holding various runtime information. Depending on the moment and object state, its bits can be used/interpreted differently:

| Metadata Type | What Is It Used For? | What to Understand |
| --- | --- | --- |
| **Identity hash code** | Identifies hash by identity, related to `System.identityHashCode(object)` and default `Object.hashCode()`. | Identity hash is **not a unique key**, not an immutable heap address, and may be generated lazily on demand. |
| **Lock state/tag bits** | Encodes monitor/lightweight locking state. | `synchronized` remains correct with compact headers; the JVM changes internal management without altering Java semantics. |
| **GC age** | Stores age in terms of survival cycles/collections in generational collectors. | Not lifetime in seconds; it is GC metadata. |
| **GC forwarding indicator** | Helps identify objects when GC relocates them or uses forwarding metadata. | The JVM must preserve the ability to determine the class when an object is GC'd/locked. |
| **Reserved bits** | Reserved for future VM directions, including Project Valhalla. | Not bits that applications may freely use. |

### 3.1. Identity Hash Code Is Not Business `hashCode()`

```java
final class Order {
    private final String id;

    Order(String id) {
        this.id = id;
    }

    @Override
    public int hashCode() {
        return id.hashCode(); // value-based hash, not identity hash
    }
}
```

- `order.hashCode()` here is computed from `id`, which is not the data stored in the mark word.
- `System.identityHashCode(order)` requests the identity-based hash, bypassing `Order`'s override.
- Compact headers **do not change** the contracts of `equals`, `hashCode`, or `System.identityHashCode`. When debugging memory, do not rely on identity hash codes as pointers or unique identifiers across runs.

### 3.2. Changing the Mark Word Does Not Change the Concurrency Contract

How HotSpot writes lock bits and organizes monitors is a runtime detail. `synchronized(lock)`, `wait`, and `notifyAll` continue to obey the Java Memory Model. Compact headers **do not eliminate monitors**, nor do they automatically cure deadlocks or contended locks.

JDK 24 also includes a **separate** improvement, [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491). JEP 491 addresses monitor-induced pinning for virtual threads; **do not confuse it with JEP 450**, even though both mechanisms affect HotSpot and relate to synchronization.

## 4. Class Pointer: Every Object Must Know Its Own Class

In traditional HotSpot, the header splits into two regions:

```text
Legacy object header, 64-bit HotSpot, compressed class pointers:
+---------------------------+-------------------------+
| Mark word: 8 bytes        | Klass pointer: 4 bytes  |
+---------------------------+-------------------------+
                 Total: 12 bytes (96 bits)

Legacy object header, if class pointer is uncompressed:
+---------------------------+-------------------------+
| Mark word: 8 bytes        | Klass pointer: 8 bytes  |
+---------------------------+-------------------------+
                 Total: 16 bytes (128 bits)
```

The **Klass pointer** is a VM-encoded value used to access class metadata at runtime. It is required for operations like type checks, method dispatch, reading class information, and scanning objects according to their layout.

On 64-bit HotSpot, class pointers are usually compressed:

- Traditional **Narrow Klass** stores a **32-bit** (4-byte) encoding, not a full 64-bit machine pointer.
- The VM has a mechanism to decode this encoding into a `Klass` address in metadata space.
- This is a **different** concept from **compressed ordinary object pointers (compressed oops)**: compressed oops affect **references in fields/arrays**, not the class pointer in the header.
- **Compressing class pointers** does not eliminate `Class<?>` objects in the program and does not proportionally reduce class metadata size.

Why is there still room to compress further? The legacy mark word has bits not needed constantly. Compact headers exploit that room and **change the class pointer encoding** from roughly 32 bits down to **22 bits** inside the shared word.

## 5. Compact 64-Bit Header: Mark Word and Class Pointer Combined

When Compact Object Headers are enabled, HotSpot stores class metadata **inside the same 64-bit mark word**. For ordinary objects, there is no longer a separate 4-byte `klass` region following the mark word.

### 5.1. Bit Diagram of a Compact Header on 64-Bit HotSpot

```text
Bits from high (63) to low (0)

+------------+------------------+------------+---------+------------+----------+
| klass 22 b | identity hash 31 | reserve 4  | age 4   | self-fwd 1 | lock 2   |
+------------+------------------+------------+---------+------------+----------+

        22          31                4         4           1           2
                         Total: 64 bits = 8 bytes
```

| Bit Field | Width | Function |
| --- | ---: | --- |
| `klass` | **22 bits** | Compressed class pointer to locate type metadata. |
| `hash` | **31 bits** | Identity hash code, unreduced relative to this mark word encoding. |
| `reserve` | **4 bits** | Space reserved for future VM directions, especially Valhalla. |
| `age` | **4 bits** | Object age for GC. |
| `self-fwd` | **1 bit** | Status flag related to GC forwarding. |
| `lock` | **2 bits** | Lock/monitor state tag. |
| **Total** | **64 bits** | Everything fits in **one 8-byte word**. |

This diagram reflects the representation in **HotSpot/JEP 450–534**, not a guarantee of bit positions in the **Java Language Specification**. Java apps and JNI code should not assume these exact bit positions will stay fixed forever.

### 5.2. Why Narrow `klass` Down to 22 Bits?

22 bits allow roughly **2²² = 4,194,304** representable encodings. The class pointer encoding mechanism is adapted to fit this space, and the implementation has a limit on the number of classes the JVM can load with compact headers enabled. This is a **real operational constraint** for applications generating massive numbers of dynamic classes; it is not an issue for most typical enterprise applications.

**Do not misunderstand:** 22 bits are **not** a 64-bit metadata address arbitrarily "truncated by 42 bits". It is an **encoded pointer** decoded by internal JVM logic. Nor does it mean every Java application may assume 4 million classes is a standard Java SE quota.

### 5.3. Hashing, Locking, and GC Must Keep Working

Because the class pointer now resides inside the mark word, locking and GC operations **cannot blindly overwrite the entire word and lose `klass`**. HotSpot adapted lightweight locking, monitor inflation, and forwarding so required metadata remains accessible.

The intended result is **preserving Java semantics**:

- `synchronized` still protects critical sections.
- `System.identityHashCode` remains stable for the same object throughout its lifetime.
- GC still moves, scans, and accesses class metadata accurately.
- `instanceof`, reflection, and virtual method dispatch continue working.
- Applications do not need to know whether objects use legacy or compact headers.

This is an architectural advantage: the JVM lowers metadata overhead without forcing developers to restructure classes to retain identical correctness.

## 6. Alignment: Why Can a 4-Byte Header Reduction Save 0 or 8 Bytes?

**Alignment** requires an object's size/address to match a byte boundary. On many **64-bit HotSpot** configurations, `ObjectAlignmentInBytes` is typically **8 bytes**, though configurable via JVM flags and platform settings.

Given the total bytes of header + fields + internal padding, we can model:

```text
shallowSize = alignUp(headerBytes + fieldsBytes + internalPaddingBytes,
                      objectAlignmentBytes)

alignUp(n, a) = ((n + a - 1) / a) * a    (for positive integers n, a)
```

This is an **illustrative model**. HotSpot may reorder fields and insert padding to satisfy per-field alignment, superclass inheritance, and other VM requirements. Measure actual layouts rather than blindly applying the formula to every class.

### 6.1. Four Examples Under 8-Byte Alignment

Assuming 64-bit HotSpot, compressed class pointers prior to enabling, 4-byte `int` fields, and field layout matching the examples:

| Object Type | Pre-alignment Total (Legacy) | Legacy Shallow Size | Pre-alignment Total (Compact) | Compact Shallow Size | Savings/Object |
| --- | ---: | ---: | ---: | ---: | ---: |
| `new Object()` (no fields) | 12 | **16** | 8 | **8** | **8 B** |
| `class OneInt { int x; }` | 12 + 4 = 16 | **16** | 8 + 4 = 12 | **16** | **0 B** |
| `class Pair { int x, y; }` | 12 + 8 = 20 | **24** | 8 + 8 = 16 | **16** | **8 B** |
| An object with 12 B contiguous fields | 12 + 12 = 24 | **24** | 8 + 12 = 20 | **24** | **0 B** |

This answers a common misconception:

> **A 4-byte header reduction does not mean a 4-byte shallow size reduction.** Because sizes round up to multiples of 8, some objects shrink by **8 bytes**, some **save 0 bytes**, and complex classes depend on how HotSpot lays out fields.

With 1 million `Pair` objects as in the example, their shallow sizes alone change from roughly **24 MB to 16 MB**, saving **8 MB**. However, the total heap also includes arrays holding references, metadata, other objects, live set behavior, fragmentation, allocation behavior, and GC overhead; **do not conclude the whole heap shrinks by exactly 8 MB** without measuring.

### 6.2. Padding Can Also Appear Between Fields

For example:

```java
final class MixedFields {
    byte status;
    long total;
    int count;
}
```

Do not simply calculate `1 + 8 + 4` and assign field offsets in **declaration order**. HotSpot may reorder fields to satisfy alignment and exploit gaps. When the header shrinks, field offsets and gaps can change. Therefore:

- **Source order is not a memory layout guarantee**.
- Primitive sizes form the baseline, but **field offsets** are decided by the VM.
- `ObjectAlignmentInBytes=16` (where supported on a given JVM) can yield different results than 8.
- Classes with inheritance and reference fields have more complex layouts than illustrative tables.

**Never hardcode "the first field is always at byte 12"**; that breaks when compact headers are default on JDK 27.

### 6.3. Object Headers and CPU Cache Lines

Smaller objects can increase how many objects fit in a memory page or cache line, improving **data locality** and reducing bytes GC must move or scan. However, processing speed does not scale proportionally with the byte reduction percentage: reference chasing, branching, cache misses, GC policies, contention, and application logic still cost time.

For large arrays holding primitive data, the header is only a tiny fraction; the impact of compact headers can be much smaller than in applications holding millions of small nodes.

## 7. Array Headers, Array Length, and Compressed Ordinary References

Arrays are special objects that have a JVM-managed **length** field and an elements region right after metadata.

```text
Legacy int[] (64-bit HotSpot, compressed klass):
  mark (8 B) + klass (4 B) + length (4 B) + int elements + padding
             = 16 B before counting elements

Compact int[]:
  compact header (8 B) + length (4 B) + int elements + padding
             = 12 B before counting elements
```

Assuming 8-byte alignment:

| Array Example | Legacy | Compact | Explanation |
| --- | ---: | ---: | --- |
| `new int[0]` | 16 B | 16 B | Header plus length saves 4 B, but padding offsets it. |
| `new int[3]` | 32 B | 24 B | Legacy: 16 + 12 = 28 → 32; compact: 12 + 12 = 24. |
| `new int[1_000_000]` | Approx. 4 MB + header | Approx. 4 MB + header | Saving a few bytes on one huge array matters little compared to payload. |

**Do not generalize** these numbers to all VMs, alignments, or array types. `byte[]`, `Object[]`, and `long[]` have different element sizes; `Object[]` also depends on ordinary reference width (compressed oops).

Distinguish two kinds of compression:

1. **Compressed class pointer**: how the object header points to `Klass` metadata; compact headers pack the encoding into **22 bits** inside the mark word.
2. **Compressed oops**: how **a field referencing another object** or an `Object[]` element is stored; it can be **4 bytes instead of 8 bytes** depending on HotSpot configuration. Compact headers do not change this ordinary reference compression mechanism.

For example, `Node { Node next; int value; }` involves a **header**, a **reference field**, and an **int field**. Knowing how much `Node` shrinks requires considering all field offsets, ordinary reference compression, and alignment.

## 8. Interaction with `synchronized`, Identity Hash, and Garbage Collection

A practical question: "Does trimming bytes in the mark word break monitors or GC?" By the feature's contract, **no**. The JVM changes internally while maintaining compatibility with existing semantics.

### 8.1. Example Showing Correctness Remains Unchanged

The file **`HeaderSemanticsDemo.java`** below uses **only Java SE APIs**; it runs with or without compact headers:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class HeaderSemanticsDemo {
    private static final Object LOCK = new Object();
    private static final AtomicInteger events = new AtomicInteger();

    public static void main(String[] args) {
        Object identity = new Object();
        int before = System.identityHashCode(identity);

        synchronized (LOCK) {
            events.incrementAndGet();
            int inside = System.identityHashCode(identity);
            if (inside != before) {
                throw new AssertionError("identity hash changed");
            }
        }

        int after = System.identityHashCode(identity);
        if (before != after || events.get() != 1) {
            throw new AssertionError("unexpected behavior");
        }

        System.out.println("Identity stable: " + (before == after));
        System.out.println("Events: " + events.get());
    }
}
```

Expected output on supported JDKs:

```text
Identity stable: true
Events: 1
```

This example does not measure header size; it only illustrates that **program semantics do not need to change**. `AtomicInteger` is unnecessary when all updates are guarded by the same monitor, but it is used here as an easy-to-read observable example. In complex programs, maintaining a clear synchronization protocol is essential.

### 8.2. GC Still Needs Object Age and Object Type

Generational GCs use metadata such as object age to coordinate promotion; relocating collectors rely on forwarding mechanisms. Compact headers **do not remove** the need to classify objects by class, compute heap oop size, or identify reference fields for scanning.

Improvements in **GC pauses**, throughput, and CPU vary by collector and workload. JEP 519 notes experiments showing reduced heap usage/CPU on certain SPECjbb and JSON parsing configurations, but **this is not a promise of 20% heap or 8% CPU savings for every application**. Benchmark on the exact GC deployed: G1, ZGC, or the corresponding collector.

### 8.3. Additional Areas to Test

- Code with heavy `synchronized` and `System.identityHashCode` on long-lived objects.
- Applications using GCs with frequent object relocation and many small objects.
- Agents, profilers, heap analyzers, JNI, or JVMTI tools that previously parsed raw object headers manually.
- Size-measuring tools relying on offsets that assume a 12 B legacy header.
- Frameworks generating huge numbers of dynamic classes: proxies, bytecode generation, hot reload, and custom class loaders.

JDK 27 enabling compact headers by default **does not mean** you must switch to `ReentrantLock`, rewrite `equals`/`hashCode`, change GCs, or disable virtual threads.

## 9. Version-Accurate JVM Flags: JDK 24, 25–26, and 27

### 9.1. Java 24: Experimental and Opt-In

JEP 450 tests COH experimentally; use:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -jar app.jar
```

The `\` is for line continuation in Linux/macOS shells; on Windows PowerShell, write **one line**:

```text
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

**Do not use `--enable-preview`**: this feature is a HotSpot **experimental flag** change, not a preview Java language/API feature. Without the flag, JDK 24's default layout remains legacy.

For A/B comparison, run the same JDK and the same application binary:

```bash
java -jar app.jar
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

### 9.2. Java 25 LTS and Java 26: Product/Final, Yet Opt-In

Starting with JEP 519, `UseCompactObjectHeaders` is a **product option** and no longer requires `UnlockExperimentalVMOptions`:

```bash
# Default JDK 25/26 baseline (non-compact headers).
java -jar app.jar

# Enable compact headers to measure.
java -XX:+UseCompactObjectHeaders -jar app.jar
```

JDK 25 is an LTS release and COH is **final**, yet **still off by default** (same in JDK 26). When studying Java 25, do not call the feature "preview" or "experimental", and do not claim it is enabled by default.

### 9.3. Java 27: Compact Headers Enabled by Default

```bash
# Normal usage: Compact Object Headers are already on.
java -jar app.jar

# Only when A/B testing, diagnosing, or temporarily rolling back.
java -XX:-UseCompactObjectHeaders -jar app.jar
```

`-XX:-UseCompactObjectHeaders` is a **temporary escape hatch** for environments with tools still assuming the legacy object header. Because Oracle plans to remove the opt-out in a future release, fix tools/agents so they do not depend on the legacy header instead of keeping this flag forever.

**CDS archives:** JDK 25+ includes CDS archive variants supporting compact headers; JDK 27 defaults to archives compatible with COH. There is no need to manually select `classes_coh.jsa` for ordinary use. When using custom AOT caches/CDS archives, evaluate compatibility and regenerate them for the target JDK/VM configuration.

### 9.4. Verifying the Flag in the Actual Runtime

Command:

```bash
java -XX:+PrintFlagsFinal -version
```

Look for `UseCompactObjectHeaders` in the output:

```text
# Example output format, exact spacing/line syntax not guaranteed:
bool UseCompactObjectHeaders = true  {product} {default}
```

On Linux/macOS you can filter with:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
```

On Windows PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
```

**Verify against the JVM running production**, not just the `java` on your development machine's `PATH`. For containers/CI, check version and flags directly inside the actual runtime image.

### 9.5. Do Not Use Outdated `UseCompressedClassPointers` Guidance on JDK 27

As of JDK 27, `UseCompressedClassPointers` is **obsolete**. For example, `-XX:-UseCompressedClassPointers` is no longer a valid way to "compare a 16-byte header" on JDK 27: HotSpot will emit a warning ignoring the flag; class pointers are compressed by current design.

Instead of the old flag, compare:

- JDK 27 **compact ON by default**: `java -jar app.jar`.
- JDK 27 **compact OFF temporarily**: `java -XX:-UseCompactObjectHeaders -jar app.jar`.

Do not apply tricks for disabling compressed class pointers from JDK 21 or JDK 24 blog posts to JDK 27 environments.

## 10. Practical Measurement with `jcmd GC.class_histogram` and JOL

Merely seeing `UseCompactObjectHeaders=true` is insufficient to conclude a workload reduces heap. There should be two layers of verification:

1. **Layout/size:** on the current JVM and configuration, what is the shallow size of a specific class?
2. **Workload:** does the entire application actually reduce live heap, allocation rate, or GC work? Is throughput/latency affected?

### 10.1. Standalone Java Example to Observe Many Objects of One Type

Save **`HeaderHistogramDemo.java`** in your learning environment:

```java
public final class HeaderHistogramDemo {
    private static final class Pair {
        final int x;
        final int y;

        Pair(int x, int y) {
            this.x = x;
            this.y = y;
        }
    }

    // Hold a strong reference so GC does not reclaim objects
    // before jcmd counts the histogram.
    private static volatile Pair[] keep;

    public static void main(String[] args) throws Exception {
        int count = args.length == 0
                ? 700_000
                : Integer.parseInt(args[0]);

        if (count < 1) {
            throw new IllegalArgumentException("count must be positive");
        }

        Pair[] pairs = new Pair[count];
        for (int i = 0; i < count; i++) {
            pairs[i] = new Pair(i, i + 1);
        }

        keep = pairs; // Keep all objects alive
        long checksum = (long) keep[0].x + keep[count - 1].y;

        System.out.println("PID: " + ProcessHandle.current().pid());
        System.out.println("Instances: " + count);
        System.out.println("Checksum: " + checksum);

        // Window to open a second terminal and take the histogram.
        Thread.sleep(60_000);
    }
}
```

Compile with JDK 24+:

```bash
javac --release 24 HeaderHistogramDemo.java
```

On **JDK 27**, open terminal A and run:

```bash
# Run A: compact headers by default.
java -cp . HeaderHistogramDemo 700000

# After observing, run B in a NEW process:
java -XX:-UseCompactObjectHeaders -cp . HeaderHistogramDemo 700000
```

While each process is running, open terminal B and replace `<PID>` with the printed PID:

```bash
jcmd <PID> GC.class_histogram
```

Look for **`HeaderHistogramDemo$Pair`** in the output. The command returns a table with **`#instances`** and **`#bytes`**; divide `#bytes / #instances` for `Pair` to estimate **shallow bytes per object**.

With **64-bit HotSpot, 8-byte alignment**, and typical placement of two `int` fields, expected values are:

```text
                  Compact ON       Compact OFF
Pair instances    700000           700000
Pair size         16 B             24 B
Pair bytes        11200000         16800000
```

These are **expected illustrative values**, not outputs run on your machine. They exclude the `Pair[]` array, class metadata, and application overhead. `GC.class_histogram` can cause pauses/expensive GC operations; **do not run it uncontrolled on heavily loaded production systems**.

On **JDK 25/26**, run A/B using:

```bash
java -XX:+UseCompactObjectHeaders -cp . HeaderHistogramDemo 700000
java -XX:-UseCompactObjectHeaders -cp . HeaderHistogramDemo 700000
```

On **JDK 24**, the enabling command must add `-XX:+UnlockExperimentalVMOptions` before `-XX:+UseCompactObjectHeaders`; run in a test environment, not as a long-term production configuration.

### 10.2. Measuring Object Layout with JOL

[OpenJDK Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/) is a specialized tool for inspecting the layout/footprint of objects and fields. JOL **is not a built-in Java SE API in every JDK**; obtain a compatible JOL version from a trusted source.

Example once a suitable `org.openjdk.jol:jol-core` dependency is configured:

```java
import org.openjdk.jol.info.ClassLayout;

public final class JolLayoutDemo {
    static class OneInt {
        int value;
    }

    static class Pair {
        int x;
        int y;
    }

    public static void main(String[] args) {
        System.out.println(ClassLayout.parseClass(Object.class).toPrintable());
        System.out.println(ClassLayout.parseClass(OneInt.class).toPrintable());
        System.out.println(ClassLayout.parseClass(Pair.class).toPrintable());
    }
}
```

Run twice under the same JVM/JDK with compact ON/OFF; observe **instance size**, field offsets, headers, and padding. Older JOL versions or environments restricting attach/JVMTI may misparse the new layout or fall back to estimation. **Update JOL**, check tool warnings, and cross-check with histograms/the JVM.

To analyze arrays, use `ClassLayout.parseInstance(new int[3]).toPrintable()` if your JOL version supports it.

### 10.3. Histograms Measure One Class, While the Heap Has More

A `Pair` class may shrink dramatically, yet real applications contain these object types:

- `Integer` or single-`int` objects: may **not decrease in shallow size** due to padding.
- Objects with two `int`s, one `long`, or many small nodes: often have a clear chance to shrink.
- Very large primitive arrays: savings from a smaller header are negligible per byte of data.
- Graphs with many reference fields: benefits depend on compressed oops, field packing, and distribution.
- Custom GC/heap configurations: must be verified separately.

Evaluate using **JFR**, `-Xlog:gc*`, class histograms in staging environments, allocation profilers, used heap after GC, and process memory footprint. **RSS** may not drop immediately with live bytes due to heap commit/reserve and GC policies.

## 11. Memory Optimization Does Not Mean Everything Runs Faster

Compact Object Headers typically deliver the biggest gains for applications holding many **small, sufficiently long-lived objects** occupying live heap, such as graph nodes, business objects with few fields, records, request models, or ORM data.

Decision table:

| Workload | Expectation | What to Measure |
| --- | --- | --- |
| Millions of small objects whose layouts benefit | Lower shallow bytes, higher heap density, potentially less GC work | Class histogram, live set, GC pause count/duration, throughput. |
| A few huge `byte[]`/`int[]` arrays | Header is only a small fraction of total data | Actual heap footprint, memory bandwidth, GC. |
| Objects with a single `int` field | Padding may cancel out all header savings | JOL before/after, instance counts. |
| Code frequently using `identityHashCode`/monitors | Semantics must hold; performance depends on JVM implementation | Correctness tests, lock contention, p95/p99, CPU. |
| Agents/JNI/libraries using hardcoded field offsets | Incompatibility risk when layout changes | Smoke tests, instrumentation, native crash monitoring. |
| Applications with massive numbers of dynamic classes | Risk of hitting encoded class count limit | Class loading metrics, JFR, stress tests. |

Because the feature alters low-level representation, libraries using **`Unsafe`/JVMTI/native agents** require closer scrutiny than ordinary Java code. Java code accessing fields/arrays only through valid APIs generally needs no changes.

**Do not treat JEP 519 benchmarks as a universal SLA.** Some experiments show substantial live heap or CPU reductions, but actual numbers depend on the ratio of benefitting objects, alignment, GC, hardware, and workload. In many applications, performance gains are smaller than benchmark noise across only a few runs.

## 12. JDK 25 → JDK 27 Upgrade Scenario: Operational Meaning of Default Flip

A service running **JDK 25 LTS** might or might not have tried `-XX:+UseCompactObjectHeaders`. When migrating to **JDK 27**, compact headers are enabled by default, so even **when source code does not change**, object footprint and layout can change.

### 12.1. Upgrade Checklist

1. **Record baseline:** JDK vendor/build, GC, `ObjectAlignmentInBytes`, heap sizing, module/agent options, and `UseCompactObjectHeaders` flag before upgrading.
2. **Audit native/agent dependencies:** zero-copy serializers, profilers, APMs, JNI/JVMTI, libraries using Unsafe field offsets, class layout tools, heap readers.
3. **Run A/B on the same JDK 27:** default ON, temporarily OFF with `-XX:-UseCompactObjectHeaders` to isolate COH effects where possible.
4. **Verify correctness:** serialization, deserialization, synchronization, identity hashing, dynamic class loading, and GC stress.
5. **Measure real performance:** live heap, allocation rate, GC pauses, CPU, throughput, startup, and latency percentiles. A JDK upgrade brings many other improvements, so separate COH effects from GC/JIT changes.
6. **Evaluate class loading:** applications generating many proxies/lambdas/dynamic classes need testing on realistic workloads.
7. **Update runbooks:** document JDK 27 compact ON by default, warnings for legacy `UseCompressedClassPointers`, and the support lifetime of the opt-out flag.
8. **Prepare rollback:** if a native agent fails due to legacy header assumptions, fixing/upgrading the agent is the priority. `-XX:-UseCompactObjectHeaders` is only a temporary measure still supported on JDK 27.
9. **Check CDS/AOT:** when runtime/image/flags change, regenerate JDK-dependent application caches and verify startup.
10. **Communicate metrics:** lower committed/live heap can help increase density, but does not automatically reduce `-Xmx` or operational cost if sizing stays unchanged.

### 12.2. Why Not Force Production onto Experimental JDK 24?

JDK 24 is useful for understanding **JEP 450** and object header design mechanics. However, it is non-LTS, and its COH implementation is **experimental**. Modern production systems wanting to benefit from compact headers can choose **JDK 25 LTS** (final feature, opt-in) or **JDK 27** (final feature, default ON) according to organizational update, support, testing, and operations policies.

Do not blindly copy `-XX:+UnlockExperimentalVMOptions` scripts from JDK 24 to JDK 25/27 just because of an older guide; unlocking is no longer required for COH in those releases.

## 13. Misconceptions to Eliminate

| Misconception | Correct Explanation |
| --- | --- |
| "The mark word disappears in compact headers." | **No.** The 64-bit mark word still exists, but **also contains the compressed `klass` pointer**. |
| "Compact just shrinks the 8-byte mark word down to 4 bytes." | **Wrong.** The entire header becomes **one 8-byte word**, instead of 8-byte mark + 4/8-byte klass. |
| "The class pointer is an ordinary `Object` reference." | **Wrong.** It is an encoded pointer to VM `Klass` metadata, distinct from compressed oops in fields. |
| "Header shrinks by 4 bytes so every instance shrinks by 4 bytes." | **Wrong.** Padding/alignment can cause an object to save **0 or 8 bytes**, or other results depending on layout. |
| "`new Object()` with a 12-byte legacy header takes 12 bytes on the heap." | **Wrong.** With 8 B alignment, shallow size is usually **16 B**; compact can be **8 B**. |
| "An object with one `int` is guaranteed to be smaller when compact." | Not necessarily; `12 + 4 = 16` and `alignUp(8 + 4, 8) = 16`. |
| "Every compact array header is only 8 bytes." | **Wrong.** Arrays still have **length** metadata, typically adding 4 bytes before elements. |
| "Overridden `hashCode()` is stored in the mark word." | The mark word pertains to **identity hash**, not arbitrary values returned by overridden methods. |
| "COH changes `equals`, `synchronized`, or memory visibility." | No. The feature changes VM implementation while preserving Java semantics. |
| "Compact headers are preview in JDK 25." | **Wrong.** It became **product/final** via JEP 519, though not enabled by default. |
| "You must add `-XX:+UseCompactObjectHeaders` on JDK 27." | **No.** JEP 534 enables it by default. |
| "Use `-XX:-UseCompressedClassPointers` to revert to legacy layout on JDK 27." | **Wrong.** This flag is **obsolete**; use `-XX:-UseCompactObjectHeaders` while legacy layout testing remains supported. |
| "Code reading headers with `Unsafe` and fixed offset 12 can stay." | No. Layout is a HotSpot detail; offsets must be retrieved/handled per runtime rather than hardcoded. |
| "Smaller headers guarantee 20% memory savings for every service." | No; you must measure object distribution, padding, live heap, allocation, and GC. |
| "Enabling COH is an optimization like AOT, removing the need for the JVM." | No; COH optimizes **heap object layout**; AOT class loading/linking optimizes **startup**—they are different mechanisms. |

## 14. Exercises, Verification Suite, and Official Sources

### 14.1. Practice Exercises

1. Redraw the **legacy 96-bit** and **compact 64-bit** layouts; label the widths of `klass`, hash, reserved, age, self-forward, and lock bits.
2. Using 8 B alignment, calculate the shallow size of an object with no fields, an object with 1 `int`, an object with 2 `int`s, and `int[3]`. Compare with the tables in this lesson, then verify with JOL.
3. Try changing `ObjectAlignmentInBytes` on a test JVM (if supported), and explain why results change even though headers remain 8/12 B.
4. Run `HeaderHistogramDemo` on JDK 27 default and `-XX:-UseCompactObjectHeaders`. Compare `#bytes/#instances` for `Pair`, and explain why total heap does not decrease by exactly `Pair` bytes alone.
5. Run the same demo on JDK 24 **experimental** and JDK 25 **product**. Note the different flags; do not treat JDK 24 syntax as current deployment guidance.
6. Create a class with `int`, `long`, an `Object` reference, and a `byte`, and measure offsets in JOL. Do not assume source field order matches heap field order.
7. Compare `System.identityHashCode` and an overridden `Object.hashCode()` in a class, explaining which metadata relates to the mark word.
8. Run `jcmd GC.class_histogram` on a process with millions of tiny objects, **not** on a loaded production instance, recording measurement timing and overhead.
9. Design a test matrix for a JDK 25 → 27 service covering serializers, native agents, virtual threads, monitors, GC, and class loading.
10. If memory footprint does not shrink when enabling compact headers, formulate at least three testable hypotheses: object distribution, padding/alignment, large arrays, ordinary reference compression, GC sizing, or instrumentation.

### 14.2. Technical Verification Before Claiming Improvement

- [ ] Confirm the JVM is actually **64-bit HotSpot** supporting the COH option.
- [ ] Confirm the **JDK build** and flag status, rather than just reading documentation for another version.
- [ ] Compare the **same workload, same JDK**, once ON and once OFF when A/B testing.
- [ ] Understand class and array layouts, alignment, compressed oops, and field gaps.
- [ ] Inspect **class histograms/JOL**, rather than treating "4 B header reduction" alone as the result.
- [ ] Measure **live heap, used heap after GC, CPU/GC, latency, and throughput** with sufficient sample size.
- [ ] Ensure Java agents/native libraries do not hardcode offsets or parse legacy mark word layouts.
- [ ] When upgrading the JDK, check that `UseCompressedClassPointers` is obsolete on JDK 27.
- [ ] Verify correct `synchronized` and identity hash semantics without relying on layout to infer results.
- [ ] Do not depend permanently on `-XX:-UseCompactObjectHeaders` as if it were a Java SE contract.

### 14.3. Official Reference Documents

- [OpenJDK JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): **JDK 24** design, differences between mark word, klass pointer, and compact layout.
- [OpenJDK JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): promoted to **product/final** in **JDK 25**, compatibility evaluation and measurement results.
- [OpenJDK JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): **JDK 27 enabled by default**, legacy option status.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms transition from experimental to product.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): compact default, goal of shrinking header from 96 to 64 bits.
- [Oracle — Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): `UseCompactObjectHeaders` enabled by default and `UseCompressedClassPointers` obsolete.
- [Oracle — JDK 25 GC Tuning: Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): how to enable and class count limits.
- [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): product flag yet off by default and CDS archive support for COH.
- [Inside Java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/): default-on milestone and runtime impact.
- [Inside Java — Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/): interpreting benchmark results and practical scope of impact.
- [OpenJDK Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/): measuring shallow size, layout, and padding.
- [Oracle — `jcmd` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `GC.class_histogram` for inspecting heap objects.
- [OpenJDK Project Lilliput](https://openjdk.org/projects/lilliput/): broader HotSpot object header optimization context.

**Takeaway:** The **mark word** holds identity hash, lock state, GC age, and forwarding state; the **klass pointer** lets HotSpot locate class metadata. Compact Object Headers combine them into **a single 64-bit (8-byte) header** with a **22-bit compressed klass pointer**, replacing the legacy **12-byte** (or 16-byte uncompressed) header. **Actual object size** also depends on **fields, array length, internal padding, and alignment** — so header reduction cannot be assumed as per-instance savings across the board. **JDK 24/JEP 450 is experimental**, **JDK 25/JEP 519 is final yet opt-in**, and **JDK 27/JEP 534 enables compact headers by default**. Measure with JOL, histograms, GC logs, and A/B benchmarks on the target runtime, while avoiding hardcoded HotSpot layouts or dependence on legacy flags that are already or soon to be removed.
