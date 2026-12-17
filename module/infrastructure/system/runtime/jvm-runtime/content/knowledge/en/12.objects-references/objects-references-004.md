# Compressed Ordinary Object Pointers and Compressed Class Pointers

## 1. Why does HotSpot compress pointers on a 64-bit JVM?

On a 64-bit JVM, a regular pointer address can occupy 8 bytes. If every object reference and every pointer to class metadata had to store a full 8 bytes, the heap and runtime structures could consume significantly more memory. HotSpot has two separate compression mechanisms to reduce this cost:

- **Compressed ordinary object pointers (compressed oops):** compresses references to objects on the Java heap.
- **Compressed class pointers:** compresses pointers to HotSpot's class metadata, commonly called `Klass` metadata.

Both mechanisms have similar goals, yet they reference two different kinds of data. Compressed oops reduces the size of object references in fields, arrays, and appropriate heap structures. Compressed class pointers reduces the size of the class pointer in the object header and related runtime structures.

These mechanisms are HotSpot implementation details, not mandatory requirements of the JVM Specification. Flag names, defaults, and availability depend on JVM version, architecture, heap size, and configuration.

## 2. Distinguishing object references and class metadata pointers

A Java object can reference another object, while the JVM also needs to know which class the object belongs to. These two pieces of information are distinct:

```text
Java heap
┌──────────────────────────────────────────────┐
│ Object A                                     │
│  object header                               │
│   ├── mark word                              │
│   └── class pointer  ───────────────┐        │
│  fields                             │        │
│   └── reference to Object B ────┐   │        │
└─────────────────────────────────│───│────────┘
                                  │   │
                                  v   v
                             Object B Klass metadata
                             (Java heap) (Metaspace)
```

- The reference from a field of `Object A` to `Object B` is an **object reference**. Compressed oops can store this reference in a narrow form.
- The pointer from the object header to the metadata describing `Object A`'s class is a **class pointer**. Compressed class pointers can store this pointer in a narrow form.

You should not confuse the class pointer with a `java.lang.Class` object. Every class has a class mirror in the form of a `java.lang.Class` object on the Java heap; HotSpot's internal `Klass` metadata is stored in the native metadata area. The `Class` object and `Klass` metadata are related, yet they do not reside in the same memory area.

## 3. Compressed ordinary object pointers (compressed oops)

### 3.1. What do compressed oops store?

Compressed oops is HotSpot's way of representing certain object references as a narrow 32-bit value instead of a full 64-bit pointer. Rather than storing the object's absolute address directly, the JVM stores an encoded value and decodes it when accessing the object.

This typically benefits:

- Reference fields in objects.
- Reference elements in object arrays.
- Other heap structures using compressed oops according to HotSpot's implementation.

For example, the following class has two reference fields:

```java
class Order {
    Customer customer;
    Address shippingAddress;
}
```

If compressed oops is enabled, the `customer` and `shippingAddress` fields can be stored in narrow reference form in the object layout. This reduces the space per reference compared to storing full 64-bit pointers.

Compressed oops does not mean every Java reference variable everywhere is always a 32-bit slot. Local variables can be kept by the compiler in registers or on the stack depending on execution; compression mainly describes the object reference representation that HotSpot uses in the heap and related structures.

### 3.2. How encoding and decoding work

The conceptual model of compressed oops can be expressed as follows:

\[
\text{address} = \text{base} + (\text{narrowOop} \ll \text{shift})
\]

Where:

- `narrowOop` is the stored narrow reference value.
- `base` is the base address of the heap region used in decoding.
- `shift` represents the number of left-shift bits, tied to object alignment.

In HotSpot's compressed oop representation, the narrow value `0` is reserved for the `null` reference; the decoder handles that case separately. The formula above describes decoding a non-`null` reference conceptually.

Because objects are aligned to a certain boundary, several low bits of the address are always 0. HotSpot can drop these bits when storing the reference and restore them with a left shift upon decoding. When the heap sits in a suitable address range, the base can be 0 (zero-based mode); in other cases, the JVM may use a non-zero base. Mode selection depends on platform, heap address, and runtime configuration.

This is an explanatory model, not an API contract for applications to encode addresses themselves. Normal Java code must not manipulate narrow oop values directly.

### 3.3. Why can 32 bits represent a heap larger than 4 GB?

A 32-bit value has (2^{32}) combinations. If used directly as byte addresses, it could only represent a 4 GiB range. However, compressed oops does not necessarily map one value to one byte. When objects are aligned, the JVM can left-shift the narrow value to reconstruct addresses, allowing a 32-bit value to cover an address range larger than 4 GiB.

Conceptual example: if every valid object address is spaced at multiples of 8 bytes, the lowest three bits are always 0. Storing the remaining bits and shifting left by 3 bits during decoding expands the representable address range. The actual range also depends on base, mode, alignment, and platform address limits.

On HotSpot, compressed oops is typically enabled automatically on 64-bit JVMs when ergonomics determines that the heap and platform are suitable. With a common 8-byte alignment configuration, the heap range is often cited around 32 GiB; increasing alignment can extend the representable range but increases padding. Actual heap addresses, encoding mode, version, and platform also influence the decision, so 32 GiB is not an absolute threshold for every machine.

## 4. Compressed class pointers

### 4.1. Where does the class pointer point?

HotSpot needs metadata to know which class an object belongs to, what superclasses/interfaces the class has, and how to dispatch methods. This internal metadata is represented by the `Klass` structure and related structures in Metaspace.

In HotSpot's traditional object header, there is a class pointer field pointing to `Klass` metadata. On a 64-bit JVM, this field can be represented as a **compressed class pointer** (also called `narrowKlass`) instead of a full 64-bit pointer.

Compressed class pointers can reduce the size of the object header and runtime structures containing class pointers. It does not compress references from one object to another; that is the role of compressed oops.

### 4.2. Compressed Class Space

To decode narrowKlass, HotSpot needs an address range of class metadata that can be referenced in compressed form. This address region is called **Compressed Class Space**. When compressed class pointers are enabled, part of class metadata is allocated in this space; other metadata resides in Metaspace outside class space.

Conceptual model:

```text
HotSpot native memory
└── Metaspace
    ├── Compressed Class Space
    │   └── Klass metadata referenceable via narrowKlass
    └── Other Metaspace
        └── Other metadata and related structures

Java heap
├── Objects and arrays
├── Reference fields (may use compressed oops)
└── Class mirror: java.lang.Class

Object header (traditional HotSpot model)
├── Mark word
└── Klass pointer (may be a compressed class pointer)
```

Compressed Class Space is an address region within HotSpot's Metaspace organization, not a second Java heap. The reserved size of the region does not mean all of that region has been committed to RAM.

### 4.3. Encoding model for narrowKlass

Similar to compressed oops, narrowKlass is a narrow value decoded into a metadata address. Conceptual model:

\[
\text{Klass address} = \text{classBase} + (\text{narrowKlass} \ll \text{classShift})
\]

`classBase` and `classShift` belong to HotSpot's implementation on the specific platform. Class space is arranged so metadata addresses fit the narrow representation. The formula helps understand the bit-saving mechanism; applications must not rely on internal addresses or decode narrowKlass themselves.

## 5. Comparing compressed oops and compressed class pointers

| Criterion | Compressed oops | Compressed class pointers |
|---|---|---|
| Narrow representation name | `narrowOop` | `narrowKlass` |
| Points to | Objects on the Java heap | HotSpot `Klass` metadata |
| Related region | Java heap | Metaspace, specifically Compressed Class Space |
| Easy-to-picture location | Reference fields and object arrays | Class pointer in object header/runtime structures |
| HotSpot flag | `UseCompressedOops` | `UseCompressedClassPointers` |
| Goal | Reduce object reference size | Reduce class metadata pointer size |
| Characteristic memory error | No separate OOME specifically for compressed oops; heap allocation can still fail | May encounter `OutOfMemoryError: Compressed class space` when class space is exhausted |

Both mechanisms can be enabled together on a 64-bit JVM, but actual status must be checked. Enabling compressed oops does not prove compressed class pointers is also enabled, and vice versa.

## 6. Object header and impact on object size

In a traditional 64-bit HotSpot layout, an object header typically consists of:

- **Mark word:** contains runtime information such as lock state, identity hash code, or GC data depending on object state.
- **Klass word:** pointer to class metadata; can be compressed if compressed class pointers is enabled.

Arrays also have length information. Following the header are instance fields and padding needed to satisfy object alignment.

In certain traditional 64-bit HotSpot configurations, the mark word typically occupies 8 bytes and a compressed klass word occupies 4 bytes; if the class pointer is uncompressed, that field may require 8 bytes. This is only an illustrative model. Actual layout depends on HotSpot version, architecture, VM options, object kind, field layout, and newer object header features.

Example:

```java
class Point {
    int x;
    int y;
}

class Node {
    Node next;
    Object value;
}
```

For `Point`, the data part is primarily two primitive fields. For `Node`, besides the header there are two reference fields; compressed oops can reduce the storage size of these references. Final size is still affected by padding and alignment, so you cannot simply sum Java type sizes to deduce object size.

### 6.1. Alignment and padding

HotSpot typically aligns objects to a multiple of `ObjectAlignmentInBytes`. A common value is 8 bytes, though it can be configured among valid values supported by the JVM. Padding ensures objects start at suitable addresses and can make an object's size larger than the sum of header plus fields.

Alignment has two effects:

- It can create a gap between the end of object data and the boundary of the next object.
- It determines how many low bits can be dropped when encoding compressed references.

Increasing alignment can extend the address range representable by compressed references, but can also increase padding and actual heap consumption. Therefore, changing `ObjectAlignmentInBytes` is not a free optimization.

## 7. Ergonomics: why does the JVM enable or disable compression automatically?

HotSpot often chooses the state of both mechanisms based on various conditions. Compressed oops depends on platform, heap address range, heap size, and object alignment. Compressed class pointers depends on the ability to lay out/reserve Compressed Class Space and implementation conditions. This is part of JVM ergonomics.

Scenarios that can influence the choice:

- A 64-bit JVM on a supported platform can typically enable compressed oops and compressed class pointers by default.
- A heap too large for the compressed representation range may cause HotSpot to disable compressed oops or pick a different mode.
- `ObjectAlignmentInBytes` affects object alignment, padding, and the representable range of compressed oops.
- `CompressedClassSpaceSize` affects the address range dedicated to compressed class space when compressed class pointers are used.
- Explicit enable/disable flags can override ergonomics decisions, though only when supported by the JVM and platform.

You should not infer status solely from heap size or from the JVM being 64-bit. Inspect the effective flags of the exact process.

## 8. HotSpot flags to know

| Flag | Meaning | Impact to understand |
|---|---|---|
| `-XX:+UseCompressedOops` | Enables compressed ordinary object pointers | Reduces the size of certain object references on the heap |
| `-XX:-UseCompressedOops` | Disables compressed oops | Object references use wider representation per runtime layout |
| `-XX:+UseCompressedClassPointers` | Enables compressed class pointers | Uses narrowKlass for class metadata pointers when supported |
| `-XX:-UseCompressedClassPointers` | Disables compressed class pointers | Class pointer uses uncompressed representation; object header may be larger |
| `-XX:ObjectAlignmentInBytes=<size>` | Configures object alignment | Affects padding and compressed oops encoding range |
| `-XX:CompressedClassSpaceSize=<size>` | Size of Compressed Class Space address region | Relates to capacity for metadata referenced via narrowKlass |
| `-Xmx<size>` | Maximum heap limit | Can affect compressed oops ergonomics decision |

Example of viewing default/effective flags in a new JVM:

```bash
java -XX:+PrintFlagsFinal -version
```

Look for the lines `UseCompressedOops`, `UseCompressedClassPointers`, `ObjectAlignmentInBytes`, and `CompressedClassSpaceSize`. These are HotSpot diagnostic options; output can vary across versions and vendors.

For a running process, use `jcmd`:

```bash
jcmd -l
jcmd 24680 VM.flags -all
jcmd 24680 VM.info
```

Replace `24680` with the actual PID. `VM.flags -all` reports the process's flag values; `VM.info` provides additional implementation-specific runtime details. Check `jcmd PID help` if a diagnostic command is unavailable in the version in use.

## 9. Benefits and costs of compressed pointers

### 9.1. Memory benefits

When object references are stored in 4 bytes instead of 8 bytes, an object with many reference fields can be smaller. Object arrays containing many reference elements can also save substantial space. When object counts are high, footprint reduction can help:

- Fit more objects in the heap within the same RAM limit.
- Reduce the amount of data read/written across CPU caches and the memory bus.
- Reduce memory pressure and in some workloads reduce GC work due to a smaller heap footprint.

Compressed class pointers can reduce the size of the class word in object headers and related runtime structures. Overall benefit depends on object counts, layout patterns, and number of classes.

### 9.2. Decoding overhead

The JVM must decode narrow values into addresses to access objects or metadata. This can require base addition and bit shifting. The JIT typically optimizes these operations, so per-access cost is usually small across many workloads, though you should not assume compression is always faster in every situation.

If compression is disabled, pointers can be used directly in wider form, but object/metadata structures can occupy more memory. Final performance depends on CPU, cache, heap layout, workload, and GC.

### 9.3. Trade-off when increasing heap size

Increasing `-Xmx` can cause the JVM to change its compressed oops decision. If compression is disabled, each object reference can occupy more bytes, making the heap larger while relatively reducing how many objects fit in the same capacity.

This does not mean keeping the heap below a fixed threshold. An application needs a heap large enough to avoid overly frequent GC or OOME. Benchmark with a representative workload and check effective flags before and after changing `-Xmx`.

## 10. Inspecting object layout with tools

### 10.1. Java Object Layout (JOL)

JOL is a library for observing the object layout of a running JVM. You can use `ClassLayout` to print the header, fields, and padding of an instance:

```java
import org.openjdk.jol.info.ClassLayout;

public class LayoutDemo {
    static class Node {
        int id;
        Object value;
        Node next;
    }

    public static void main(String[] args) {
        Node node = new Node();
        System.out.println(ClassLayout.parseInstance(node).toPrintable());
    }
}
```

JOL is an external library outside the JDK and requires adding the appropriate dependency to the project. Results reflect the running runtime, version, architecture, and JVM flags. Some details may require internal access permissions or JVM support; read warnings in the output.

JOL is useful for comparing object layouts when enabling/disabling compressed oops or compressed class pointers in separate runs. Do not take a number from one machine as a fixed size for every JVM.

### 10.2. Reading runtime flags and heap info

Combine:

```bash
jcmd 24680 VM.flags -all
jcmd 24680 VM.info
jcmd 24680 GC.heap_info
```

`VM.flags -all` confirms compression and alignment flags; `VM.info` provides summary details; `GC.heap_info` reports heap status as supported by the JVM. These commands help explain why two environments have different object layouts or footprints.

## 11. Analysis scenario: heap grows and object footprint changes

Suppose an application processes millions of `Node` objects, each containing two references. When comparing two runs:

| Property | Run A | Run B |
|---|---|---|
| JVM | HotSpot 64-bit | HotSpot 64-bit |
| Compressed oops | Enabled | Disabled |
| Compressed class pointers | Enabled | Enabled |
| Alignment | 8 bytes | 8 bytes |
| Heap max | 4 GiB | 40 GiB |

This is a hypothetical dataset for illustration, not a default prediction for every HotSpot build. If Run B uses wider references, reference fields in objects can increase footprint. With very high object counts, a small per-object difference can add up to substantial heap usage.

Analysis workflow:

1. Confirm actual flags via `jcmd PID VM.flags -all`.
2. Use JOL to compare the layout of the same class in both runs.
3. Use a heap histogram or heap dump to check object counts and retained sizes.
4. Measure GC pauses, throughput, and CPU with the same workload.
5. Compare full process RAM as well, not just `-Xmx`, because native memory and Metaspace also contribute to footprint.

Do not conclude compressed oops is the sole cause if the two runs also differ in GC, JDK, heap occupancy, input data, or warm-up level.

## 12. Errors and symptoms to watch for

| Symptom | What to check |
|---|---|
| Heap footprint grows after raising `-Xmx` | Did compressed oops change state; are alignment and object layout different |
| `OutOfMemoryError: Compressed class space` | Class space, `CompressedClassSpaceSize`, number of classes and class loaders; this is not a compressed oops error |
| `OutOfMemoryError: Metaspace` | Metaspace used/committed, class unloading, and loader retention |
| RSS much higher than heap used | Native memory, Metaspace, thread stacks, code cache, direct buffers, and committed regions |
| Object size differs between two machines | JDK/vendor, CPU architecture, compressed flags, object alignment, and layout implementation |

Compressed oops does not have a dedicated OOME type analogous to `Compressed class space`. If the heap cannot allocate an object, the error is typically reported as a heap OOME; causes can be heap limit, fragmentation, or insufficient suitable allocation space.

## 13. Compressed pointers diagnostic workflow

1. Identify the exact running JVM: version, vendor, architecture, and PID.
2. Retrieve `VM.flags -all`; record the status of `UseCompressedOops`, `UseCompressedClassPointers`, `ObjectAlignmentInBytes`, `CompressedClassSpaceSize`, and `MaxHeapSize`.
3. Use `VM.info` and `GC.heap_info` to understand heap and runtime configuration.
4. If object sizes are needed, run JOL on the exact JVM and same class.
5. If class space exhaustion is suspected, inspect `VM.metaspace`, class loader stats, and the specific OOME message.
6. If heap footprint changed, compare object counts, retained size, alignment, and compressed oops across runs.
7. Benchmark with the same workload, same JDK, and near-equivalent configurations; change only one group of flags per experiment.
8. Record heap, native memory, GC, and throughput before deciding to keep a configuration.

Do not disable compressed pointers just to simplify reading addresses. Disabling compression can increase footprint and alter performance; test only with a specific hypothesis and confirming measurements.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Compressed oops compresses pointers to class metadata | It compresses references to objects on the heap |
| Compressed class pointers compresses object references | It compresses pointers to HotSpot's `Klass` metadata |
| The `java.lang.Class` object is the `Klass` metadata | The class mirror lives on the heap; `Klass` metadata is an internal structure in Metaspace |
| A 32-bit value can only point to 4 GiB | With alignment-based base and shift, compressed references can cover a larger address range |
| 64-bit JVMs always enable both compression mechanisms | Status depends on ergonomics, platform, heap, and effective flags |
| Increasing alignment always saves memory | Larger alignment can extend compression range but increases padding |
| `CompressedClassSpaceSize` is the Java heap size | It is the address space of compressed class space in Metaspace |
| Disabling compressed oops only affects CPU | It can increase object footprint due to wider references |
| A measured layout is fixed for every JDK | Layout depends on HotSpot version, flags, architecture, and object kind |

## 15. Self-check questions

1. Which two kinds of data do compressed oops and compressed class pointers point to?
2. Why can a 32-bit value represent references in an address range larger than 4 GiB?
3. What roles do `base` and `shift` play in the narrowOop decoding model?
4. How does Compressed Class Space relate to narrowKlass and Metaspace?
5. Distinguish `UseCompressedOops` and `UseCompressedClassPointers`.
6. Why can HotSpot's object header be smaller when compressed class pointers is enabled?
7. How does `ObjectAlignmentInBytes` affect object padding and pointer encoding?
8. Why can increasing `-Xmx` change compressed oops status and object footprint?
9. What two kinds of evidence do JOL and `jcmd VM.flags -all` provide?
10. When encountering `OutOfMemoryError: Compressed class space`, which regions and flags should be inspected?

## 16. Takeaways

Compressed oops compresses references to objects on the Java heap; compressed class pointers compresses pointers to `Klass` metadata in HotSpot. The two mechanisms use separate address regions and flags, can be enabled together, yet require checking their actual state. Base, shift, and object alignment allow narrow values to represent an address range larger than their raw width. When analyzing footprint or memory errors, confirm runtime flags, measure object layout with appropriate tools, and cross-check the heap against Metaspace/native memory before changing configuration.
