# HotSpot Object Header, Field Data, and Padding Structure

In Java, we often picture an object as the set of fields declared in a class. When the JVM allocates an object, HotSpot must store additional information to identify the class, support synchronization, manage lifecycle, and allow the garbage collector to move or track the object. Therefore, an object's memory region typically consists of a **header**, **instance field data**, and **alignment padding**.

Understanding this layout helps explain why two classes with the same number of fields can still occupy different amounts of memory, why a Java reference does not necessarily have the same size as a machine pointer, and why the actual byte size of an object must be measured on the exact running JVM.

## Objectives

After this lesson, you will be able to:

- Describe the main components in the header of a HotSpot object.
- Distinguish between Mark Word, class pointer, object reference, and field data.
- Explain how data types, inheritance, and reference compression affect instance layout.
- Distinguish internal gaps within field data from trailing padding at the end of an object.
- Measure object size on an actual JVM and interpret the results without relying on fixed assumptions.

## 1. What does an object on the heap contain?

A reference variable in Java holds a value used to access an object. The reference itself does not contain all of the object's data. When allocating an instance, HotSpot reserves a memory region in the heap and organizes that region according to the VM's rules.

With a common HotSpot layout on a 64-bit machine, a typical instance can be visualized as follows:

~~~text
Object start address
┌────────────────────────────────────────────┐
│ Mark Word                                  │  Header
├────────────────────────────────────────────┤
│ Klass Word / class metadata pointer        │  Header
├────────────────────────────────────────────┤
│ Superclass and subclass instance fields    │
├────────────────────────────────────────────┤
│ Padding to reach ObjectAlignmentInBytes    │
└────────────────────────────────────────────┘
Allocation end address
~~~

This is a conceptual diagram, not a guarantee of offsets or byte counts for every HotSpot version. The concrete layout depends on the JDK version, CPU architecture, VM configuration, pointer compression mode, and several other implementation choices.

An array has an additional length field because the JVM needs to know the number of elements in the array:

~~~text
┌────────────────────────────────────┐
│ Mark Word                          │
├────────────────────────────────────┤
│ Klass Word                         │
├────────────────────────────────────┤
│ Array length                       │
├────────────────────────────────────┤
│ Element data                       │
├────────────────────────────────────┤
│ Alignment padding                  │
└────────────────────────────────────┘
~~~

The elements of a primitive array are stored directly inside the array data area. For a reference array, each element is a reference to another object; the referenced objects typically reside in separate allocation regions.

## 2. Object Header

The header contains information that HotSpot needs to manage the object. In a common layout, an instance header has two main components: the Mark Word and the Klass Word.

### 2.1. Mark Word

The Mark Word is an information region whose interpretation changes depending on the object's state and HotSpot's internal mechanisms. Depending on the version and configuration, bits in this region may be used for information such as:

- **Lock state:** indicates locking-related state; in certain states, this region may encode lock information or a reference to a monitor when a lock is inflated.
- **Identity hash code:** the object's identity hash code once computed. This is not the result of every **hashCode()** call if the class overrides that method; the identity hash code is tied to the **System.identityHashCode()** mechanism.
- **Object age:** some bits may record age for generational garbage collection, such as deciding whether an object stays in the young generation or is promoted.
- **GC or VM information:** certain collectors and execution states may require specific interpretations of the header.

You should not memorize the Mark Word as a fixed bit diagram. Bit partitioning and lock-state encoding have changed across HotSpot generations. For example, biased locking is a historical mechanism and should not be treated as the default state in modern JDKs. When analyzing dumps or JOL output, cross-check against the JVM version and collector in use.

The Mark Word also explains why the header is not merely the "class name part" of an object. It participates in runtime operations such as synchronization, object identity, and memory management.

### 2.2. Klass Word

The Klass Word contains information for HotSpot to identify the object's class. In implementation terms, it points to HotSpot's class metadata structure, commonly called **Klass**, located in the metadata area (Metaspace).

Class information allows the VM to know what type an object has, what its field layout is, and which methods belong to that type. The Klass Word is not the full **java.lang.Class** object that a Java program can access via **SomeType.class**; the **Class** object is the Java-side class mirror, whereas **Klass** is the VM's internal metadata.

On a 64-bit JVM, the Klass Word can be stored as a full pointer or a compressed class pointer. Therefore, the observed header size can differ across configurations.

### 2.3. Array Header

In addition to the basic header components, an array needs to store the element length. This length allows the JVM to perform bounds checking on array accesses and supports runtime operations. Array elements begin after the array header; exact positions are still affected by alignment and VM layout.

## 3. How is instance field data laid out?

Following the header is the area storing instance fields. This area can contain primitive fields and reference fields.

### 3.1. Common field type sizes

The table below describes common data sizes in HotSpot's field layout. This is information about common implementations, not a Java specification mandate on object offsets.

| Field type | Common data size |
|---|---:|
| byte, boolean | 1 byte |
| short, char | 2 bytes |
| int, float | 4 bytes |
| long, double | 8 bytes |
| Object reference | 4 or 8 bytes, depending on configuration |

One point to remember is that the size of a reference is not the same as the size of the referenced object. For example, a **String name** field in an instance only holds a reference; the data of the **String** object and the objects it uses are not counted in the shallow size of the instance containing that field.

### 3.2. Compressed references and compressed class pointers

On a 64-bit JVM, machine addresses are typically 64 bits wide. If every Java reference used a full 8 bytes, applications with many objects would spend significantly more memory on reference fields and reference array elements.

HotSpot can use **Compressed Ordinary Object Pointers (Compressed Oops)** to represent a reference with a narrower value, typically 32 bits. When accessing the object, the JVM decodes this value into the appropriate address based on parameters such as heap base and shift. Thus, a compressed reference is not simply an independent 32-bit address that can be used directly like a machine pointer.

**Compressed Class Pointers** is a separate mechanism for compressing the pointer to class metadata. These two mechanisms are related but are two different options:

- **UseCompressedOops** controls compression of object references.
- **UseCompressedClassPointers** controls compression of the class pointer in the header.

In many 64-bit HotSpot configurations, the JVM may enable these compression mechanisms via ergonomics, but the outcome depends on heap size and startup configuration. You should not assume every 64-bit JVM has 4-byte references.

With a common layout having an 8-byte Mark Word and a 4-byte Klass Word when class pointers are compressed, the instance header is often described as 12 bytes. If the Klass Word uses an 8-byte pointer, the corresponding header is typically 16 bytes. These are only illustrative figures for a common layout; other versions or header modes may produce different results.

### 3.3. Inheritance and static fields

An instance of a subclass must contain the instance state inherited from its superclass along with the instance fields declared by the subclass. Therefore, when calculating object size, you cannot only count the fields that appear directly in the subclass declaration.

HotSpot determines field positions according to internal layout rules. The VM may arrange fields to satisfy alignment requirements and use memory space efficiently; you should not infer actual offsets solely from the declaration order in source code. Inheritance relationships and VM constraints also affect the final layout.

A **static** field belongs to the class and is not duplicated in each instance. Class metadata stores information about the field and related offsets; static field values are stored in class-level storage associated with the class mirror. Therefore, when measuring an instance, do not add the sizes of static fields to that instance's size.

## 4. Padding and memory alignment

CPUs and the VM typically access data more efficiently when data lies at addresses meeting alignment requirements. HotSpot may therefore insert blank bytes between fields or at the end of an object.

There are two kinds of gaps to distinguish:

- **Internal padding:** blank space between fields, often appearing when the next field must start at a suitable alignment boundary.
- **Trailing object padding:** blank space added after the last field so that the total object size is a multiple of the object alignment.

HotSpot has the **ObjectAlignmentInBytes** option to specify the object alignment level. A common value is 8 bytes, though it can be configured differently within the range supported by the VM. When alignment is 8 bytes, the total allocation size of an object is typically rounded up to the next multiple of 8.

The conceptual calculation can be described as follows:

~~~text
rawSize = headerSize + fieldDataSize + internalPadding
objectSize = alignUp(rawSize, ObjectAlignmentInBytes)
~~~

Where **alignUp(x, a)** rounds **x** up to the next multiple of **a**. The formula helps understand the components, but does not replace measuring the actual layout because **fieldDataSize**, **internalPadding**, and **headerSize** are determined by VM configuration.

### Padding calculation example

Suppose an illustrative configuration has:

- Header: 12 bytes.
- Field data: 13 bytes.
- Internal padding: 3 bytes.
- Object alignment: 8 bytes.

Then:

~~~text
rawSize = 12 + 13 + 3 = 28 bytes
objectSize = alignUp(28, 8) = 32 bytes
~~~

The object requires 32 bytes in the heap under the above assumptions. The last four bytes are alignment padding. This is an arithmetic example to illustrate rounding, not a fixed result for a specific Java class.

### Why can field order change size?

Consider a class with **byte**, **int**, and **long** fields. The total raw data size of the fields is 13 bytes. However, if the position of the long field does not satisfy the alignment used by the VM, a gap may appear before that field. Afterward, the object may also need trailing padding to reach **ObjectAlignmentInBytes**.

HotSpot may choose a field layout different from source code order to reduce gaps. Therefore, you cannot conclude how many bytes a class occupies simply by summing data type sizes.

## 5. Java example and how to measure actual layout

Consider the following two classes:

~~~java
class AuditedEntity {
    long createdAt;
    boolean active;
}

class Invoice extends AuditedEntity {
    int itemCount;
    Object owner;
    byte state;
}
~~~

An instance of **Invoice** has state inherited from **AuditedEntity** and fields declared by **Invoice**. Beyond field data, the instance also has a header and padding. The **owner** field is a reference; its size depends on whether the JVM enables Compressed Oops. Primitive fields have the common data sizes shown in the table above, but final offsets still depend on the field layout algorithm and alignment.

To inspect the real layout of an instance, you can use **Java Object Layout (JOL)**. This library reads information from the running JVM and displays offsets, field sizes, headers, and padding.

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;
import org.openjdk.jol.vm.VM;

public class LayoutExample {
    public static void main(String[] args) {
        Invoice invoice = new Invoice();
        invoice.itemCount = 3;
        invoice.owner = new Object();
        invoice.state = 1;

        System.out.println(VM.current().details());
        System.out.println(ClassLayout.parseInstance(invoice).toPrintable());
        System.out.println(GraphLayout.parseInstance(invoice).toFootprint());
    }
}
~~~

The three outputs above answer different questions:

- **VM.current().details()** provides information about the VM environment and the layout assumptions detected by JOL.
- **ClassLayout.parseInstance(invoice).toPrintable()** displays the shallow layout of the **invoice** instance itself, including header, fields, and gaps.
- **GraphLayout.parseInstance(invoice).toFootprint()** inspects the graph of objects reachable from the instance and aggregates that graph's footprint. This result may include **owner** and related objects, so it is not equivalent to the shallow size of **invoice** alone.

When comparing results, run the same JOL version on the exact JDK, architecture, and JVM options used by the application. Results from a test program with a different configuration may not be representative of the production process.

### Checking related JVM options

You can inspect VM flags when launching the JVM:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Look for the flags **UseCompressedOops**, **UseCompressedClassPointers**, and **ObjectAlignmentInBytes** in the output. If you are analyzing an already running process, you can use:

~~~bash
jcmd <pid> VM.flags
~~~

**PID** is the Java process ID to inspect. This command helps identify the actual flags of the process, avoiding confusion with the configuration of another run.

## 6. Shallow size and object graph size

When reading memory metrics, you need to identify which type of size is being discussed:

| Concept | Meaning |
|---|---|
| Shallow size | Allocation size of an object itself, including header, instance fields, and padding |
| Referenced object | Object pointed to by a reference field; its memory is allocated separately |
| Object graph footprint | Total size of objects reachable from a root as determined by the measurement tool |
| Retained size | Amount of memory that could be freed if an object or set of objects were no longer kept alive, per dominator analysis of the heap graph |

For example, an **Invoice** object has an **owner** field pointing to another object. The shallow size of **Invoice** counts only its own memory and the **owner** reference slot. It does not add the entire memory of the owner object. To understand the memory consumption of the whole object cluster, you must inspect the object graph or analyze a heap dump.

Distinguishing these concepts is especially useful when investigating applications that create many small objects. A single instance may have a small shallow size, but a large number of instances and referenced objects can create a significant footprint.

## 7. Implications for performance and memory usage

Headers and padding are memory overhead beyond business data. For a large object, this overhead may be negligible. For millions of small objects, headers and padding can account for a significant share of the heap.

Some practical consequences:

- **Many wrappers create many objects:** a collection containing many **Integer** objects can incur additional headers, references in the collection, and padding compared to a structure storing primitive values directly. Library optimizations or caches may alter details, so measure the real workload.
- **Primitive arrays and reference arrays have different layouts:** **int[]** stores int values directly; **Integer[]** stores references, while each Integer is allocated separately if corresponding objects exist.
- **Reference compression can reduce footprint:** Compressed Oops reduces the size of reference slots in objects and arrays, though whether it is enabled and its actual benefit depend on heap configuration, VM, and workload.
- **Padding can accumulate:** a difference of a few bytes per instance can become substantial consumption when instance counts are very large.
- **Reducing object count is often worth considering:** in some workloads, reducing the number of objects or using an appropriate data structure can have a larger impact than saving a few bytes in a single instance.

Do not change field ordering or class design based solely on an assumed layout diagram. First measure with JOL or heap analysis tools in the exact environment, then verify the impact with a representative workload.

## 8. Common misconceptions

1. **"Java specifies that every object has a 12-byte header."** Incorrect. Header size depends on the HotSpot implementation, architecture, version, and configuration. The number 12 bytes only describes a common layout with an 8-byte Mark Word and a compressed 4-byte Klass Word.
2. **"A 64-bit JVM means every reference is 8 bytes."** Incorrect. HotSpot can use Compressed Oops to represent references in 4 bytes.
3. **"The Klass Word is the Class object itself."** Incorrect. The Klass Word points to HotSpot's internal class metadata; the class mirror is the Java object accessible in the program.
4. **"Summing field sizes gives the object size."** Insufficient. You must include the header, alignment gaps, and trailing object padding.
5. **"Field declaration order is the order in the heap."** You cannot assume this. HotSpot applies its own field layout algorithm.
6. **"Object size includes the objects it references."** Incorrect for shallow size. Referenced objects have separate allocations.
7. **"Static fields reside inside each instance."** Incorrect. Static fields belong to the class and use class-level storage.

## 9. Workflow for analyzing a memory-heavy class

When you need to explain why a class or group of objects occupies a lot of heap, you can follow this sequence:

1. Identify the JDK, architecture, collector, and VM flags of the process.
2. Use JOL to inspect the shallow layout of a representative instance; note header, field sizes, and padding.
3. Identify reference fields and the object graphs they keep alive.
4. Use a histogram or heap dump when you need to determine instance counts, shallow sizes, and reference relationships in the application.
5. Compare object counts against actual footprint, then test data structure changes on a representative workload.

Measurement results are only meaningful when tied to a specific environment. If the JDK, VM flags, or allocation patterns change, re-measure rather than reusing old numbers.

## Conclusion

A HotSpot object typically consists of a header, instance field data, and alignment padding. The Mark Word supports runtime states such as locking, identity hash code, and object age; the Klass Word helps the VM locate class metadata. Reference size can change via Compressed Oops, while inheritance, the field layout algorithm, and alignment determine the final positions and size of an instance.

To know how many bytes a class actually occupies, measure on the exact JVM with JOL and distinguish shallow size from object graph footprint. This approach provides a reliable basis for reading heap dumps, explaining memory pressure, and tuning the runtime.
