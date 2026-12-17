# Observing Object Layout with Tools Suited to the Running JVM

Java does not dictate how many header bytes an object must have, in what order fields must sit, or how many bytes a reference always occupies. Those details belong to the JVM implementation. Therefore, when you want to know how an instance is actually laid out, you must measure on the exact runtime your application uses.

Different tools answer different questions. **Java Object Layout (JOL)** helps inspect an instance's header, field offsets, and padding, while estimating the footprint of an object graph. **Instrumentation** provides a shallow size estimate via a JVM API. **Heap dumps** and tools like Eclipse Memory Analyzer (MAT) help find object counts, reference paths, and retained sizes. **Java Flight Recorder (JFR)** shows where and at what rate the application allocates objects. No single number replaces all of these perspectives.

## Objectives

After this lesson, you will be able to:

- Explain why object layout depends on the JVM, version, architecture, and startup flags.
- Identify the runtime and options that affect object layout.
- Use JOL to inspect headers, field offsets, padding, shallow size, and graph footprint.
- Distinguish JOL from size estimation via Instrumentation.
- Use heap dumps and MAT to analyze counts, retained sizes, and reference paths.
- Use JFR to locate allocation sites and rates without confusing allocation profiles with live object sizes.
- Choose tools based on the question to answer and record measurement conditions so results remain comparable.

## 1. Why must you measure on the exact JVM?

The Java specification describes observable program behavior without fixing the physical layout of objects. The following details can differ:

- Size and structure of the object header.
- Size of object references and class metadata pointers.
- Instance field ordering algorithm.
- Object alignment and padding.
- Array layout and array-specific header fields.
- How the JVM stores class metadata and static data.

For example, on a 64-bit HotSpot JVM, Compressed Oops can allow a reference to be represented in 4 bytes. Another configuration may use 8-byte references. Object sizes can therefore change even when Java source code stays identical.

Several factors commonly affect results:

| Factor | Why it matters |
|---|---|
| JVM implementation | HotSpot, OpenJ9, and other JVMs may use different layouts and internal structures |
| JDK version | Headers, field layout algorithms, GC, and runtime mechanisms can change across versions |
| CPU architecture | Machine pointer widths, alignment, and ABI conventions can differ |
| Compressed Oops | Can change object reference size |
| Compressed Class Pointers | Can change how class metadata pointers are stored in the header |
| Object alignment | Affects trailing padding bytes at the end of an object |
| Garbage collector and VM flags | Can affect layout choices or object management mechanisms |
| Class loader | Same class name defined by different loaders yields two distinct runtime classes |

Do not pull an object diagram off the Internet and apply it to every Java process. Identify the runtime first, measure, and only then interpret the results.

## 2. Identifying the running JVM and configuration

Before measuring, record at least the Java version, VM name, vendor, architecture, and memory-related flags.

### 2.1. Inspecting information from the Java process itself

You can print the following system properties inside the application:

~~~java
public class RuntimeIdentity {
    public static void main(String[] args) {
        System.out.println("java.version = " +
                System.getProperty("java.version"));
        System.out.println("java.vm.name = " +
                System.getProperty("java.vm.name"));
        System.out.println("java.vm.vendor = " +
                System.getProperty("java.vm.vendor"));
        System.out.println("java.vm.version = " +
                System.getProperty("java.vm.version"));
        System.out.println("os.arch = " +
                System.getProperty("os.arch"));
        System.out.println("sun.arch.data.model = " +
                System.getProperty("sun.arch.data.model"));
    }
}
~~~

These properties show what the program actually sees at runtime. The sun.arch.data.model property is implementation-dependent; if absent, use architecture info provided by the runtime or operating system.

### 2.2. Checking version and startup flags

Basic commands:

~~~bash
java -version
java -XshowSettings:vm -version
~~~

On HotSpot, you can inspect VM flags:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

In a running HotSpot process:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Replace PID with the Java process ID to inspect. The commands and flags above are specific to HotSpot or particular JDK versions; do not assume other JVMs support the same syntax.

When reviewing output, pay attention to flags such as UseCompressedOops, UseCompressedClassPointers, and ObjectAlignmentInBytes if reported by the runtime. These help explain why the same class has different shallow sizes across two environments.

### 2.3. Measuring under identical deployment conditions

To compare two runs, keep consistent:

- Same JDK build and JVM implementation.
- Same CPU architecture and OS where possible.
- Same heap settings and VM flags affecting layout.
- Same classpath/module path and library versions.
- Same class loader defining the measured classes.

If the application runs in a container, measure from the process inside the container using the exact production image and command line. Measuring on a developer laptop with a different JDK or flags may yield unrepresentative results.

## 3. Choosing the right size metric to measure

Before opening a tool, clarify the question. "How much memory does this object use?" can refer to several different quantities.

| Quantity | Meaning |
|---|---|
| Shallow size | Memory region of the object itself, including header, instance fields, and padding per JVM layout |
| Referenced object size | Size of another object pointed to by a reference field; that object has a separate allocation |
| Graph footprint | Total size of objects traversed from a root per tool rules; shared objects are handled by the tool's visited-set tracking |
| Retained size | Amount of memory that could be freed if an object or object set ceased keeping those objects alive, per dominator analysis of the heap graph |
| Allocation rate | Amount or count of objects allocated over a time interval |
| Live heap | Heap memory occupied by live objects at the time of observation |

For example, an Order has a Customer customer field. Order's shallow size counts the customer reference slot, without adding Customer's size. Graph footprint starting from Order can include Customer and objects referenced by Customer. Retained size answers which objects would lose reachability if Order ceased to exist.

Do not add these quantities together arbitrarily. State clearly whether you are reporting shallow size, graph footprint, retained size, or allocation.

## 4. JOL: a tool for observing object layout

**Java Object Layout (JOL)** is an OpenJDK library and toolkit for analyzing object layout on the running JVM. JOL is especially useful when you need to know:

- How many bytes the header occupies in the current runtime.
- At which offset each field resides.
- Whether gaps exist between fields or at the end of an object.
- What the aligned instance size is.
- What footprint an object graph starting from a root has.

JOL reads implementation data from the VM and may use internal mechanisms to infer layout. Results must be interpreted in the exact runtime context; if JOL warns that it could not retrieve certain information or the VM is not fully supported, treat that as a measurement limitation and check documentation for the JOL/JVM versions in use.

### 4.1. Adding JOL to a project

With Maven, add the dependency:

~~~xml
<dependency>
    <groupId>org.openjdk.jol</groupId>
    <artifactId>jol-core</artifactId>
    <version>0.17</version>
</dependency>
~~~

If using Gradle:

~~~groovy
dependencies {
    implementation("org.openjdk.jol:jol-core:0.17")
}
~~~

Choose a JOL version compatible with your project's JDK and check release notes if using a newer runtime or a non-HotSpot JVM.

### 4.2. Viewing VM details

First example:

~~~java
import org.openjdk.jol.vm.VM;

public class JolVmInfo {
    public static void main(String[] args) {
        System.out.println(VM.current().details());
    }
}
~~~

This information helps identify layout characteristics detected by JOL, such as architecture, object alignment, reference size, and compression options. Save this output alongside measurement results so future comparisons share the right context.

### 4.3. Inspecting the layout of an instance

Consider the classes:

~~~java
class Customer {
    int id;
    String name;
}

class Order {
    long orderId;
    int itemCount;
    boolean paid;
    Customer customer;
}
~~~

Using JOL:

~~~java
import org.openjdk.jol.info.ClassLayout;

public class InspectOrder {
    public static void main(String[] args) {
        Order order = new Order();
        order.orderId = 9001L;
        order.itemCount = 3;
        order.paid = true;
        order.customer = new Customer();

        System.out.println(
                ClassLayout.parseInstance(order).toPrintable()
        );
    }
}
~~~

ClassLayout.parseInstance(order).toPrintable() can display:

- Relative address/offset of each region within the instance.
- Header components recognized by JOL.
- Fields and field types.
- Alignment gaps.
- Final instance size.

Illustrative output may resemble:

~~~text
com.example.Order object internals:
 OFFSET  SIZE     TYPE DESCRIPTION
      0     ...          (object header)
     ..      8   long    Order.orderId
     ..      4   int     Order.itemCount
     ..      1   boolean Order.paid
     ..      4   Customer Order.customer
     ..     ...          (alignment/padding)
Instance size: ... bytes
~~~

The ellipses represent runtime-dependent values, not fixed byte counts. Do not treat this illustrative output as a standard layout for all JVMs.

### 4.4. parseInstance and parseClass

Two common calls:

- ClassLayout.parseInstance(object) analyzes a concrete instance on the current runtime.
- ClassLayout.parseClass(SomeType.class) analyzes the layout JOL infers for the class without requiring an existing instance.

When cross-checking runtime state of a concrete object, prefer parseInstance. For classes with inheritance, static fields, and configuration-dependent layout options, read the tool output carefully rather than inferring from source declarations.

### 4.5. Inspecting object graphs

Shallow size excludes referenced objects. To inspect the footprint of a cluster of objects, use GraphLayout:

~~~java
import org.openjdk.jol.info.GraphLayout;

public class InspectOrderGraph {
    public static void main(String[] args) {
        Order order = new Order();
        order.orderId = 9001L;
        order.customer = new Customer();
        order.customer.id = 42;
        order.customer.name = "Linh";

        GraphLayout graph = GraphLayout.parseInstance(order);
        System.out.println(graph.toPrintable());
        System.out.println(graph.toFootprint());
    }
}
~~~

GraphLayout traverses objects reachable from the supplied root and aggregates footprint as JOL identifies it. This is a useful way to see how a small object can keep many other objects alive.

Important points to note:

- Graph footprint is not the shallow size of the root.
- An object shared across multiple reference paths in the same graph must be counted by discovered object set, not added repeatedly for each reference encountered.
- A root does not automatically include every object in the heap or every static field in the application.
- The graph can mutate during measurement if the application concurrently modifies references.
- Results depend on JOL's traversal capability and the runtime.

### 4.6. Measuring arrays

Arrays have their own header containing information such as length, followed by the element data area. Example:

~~~java
int[] numbers = new int[100];
String[] names = new String[100];

System.out.println(ClassLayout.parseInstance(numbers).toPrintable());
System.out.println(ClassLayout.parseInstance(names).toPrintable());
~~~

An int array stores primitive values directly. A String array stores references; the referenced String objects have separate allocations. Therefore, the shallow size of String[] does not include the sizes of individual Strings.

## 5. Reading JOL output properly

When reviewing output, focus on these sections:

### 5.1. Object header

The header holds VM-internal data such as lock state, identity hash code, age, or class information depending on layout and runtime state. Encoding and header size depend on JVM, version, and options.

Do not assume the header is always 12 or 16 bytes. Those are simply figures encountered in some traditional 64-bit HotSpot configurations. Newer versions or header modes can differ.

### 5.2. Field offsets

Offsets indicate each field's relative position inside the instance. HotSpot may arrange fields to satisfy alignment requirements or reduce gaps; do not assume heap order matches source declaration order.

Static fields do not reside inside each instance and are not counted in an instance's shallow size. A subclass contains both inherited fields and self-declared fields; inspect actual layout in tool output.

### 5.3. Padding

Padding can appear between fields or at the end of an object. Its purpose is to satisfy alignment requirements of the VM and architecture.

Conceptual calculation:

~~~text
rawSize = headerSize + fieldStorage + internalPadding
instanceSize = alignUp(rawSize, objectAlignment)
~~~

This is a model for understanding output, not a universal algorithm to hand-calculate every object. JOL reports the layout it observes or infers on the current runtime.

### 5.4. Compressed references

If the VM uses compressed references, a reference field can be smaller than a machine pointer. Therefore, do not deduce reference field size solely from running on a 64-bit machine.

Check VM details and runtime flags. The same class can have different instance sizes when Compressed Oops or Compressed Class Pointers change.

## 6. Instrumentation: estimating shallow size from a Java agent

Java Instrumentation provides the getObjectSize(Object) API. This API returns an **implementation-dependent estimate** of the memory used by the specified object. It is useful when measuring shallow size from Java code, yet it excludes all referenced objects.

To obtain an Instrumentation instance, applications typically load a Java agent via the -javaagent option.

### 6.1. Minimal agent

~~~java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    private SizeAgent() { }

    public static void premain(
            String agentArgs,
            Instrumentation inst
    ) {
        instrumentation = inst;
    }

    public static long shallowSizeOf(Object object) {
        if (instrumentation == null) {
            throw new IllegalStateException("Agent has not been loaded");
        }
        return instrumentation.getObjectSize(object);
    }
}
~~~

The agent manifest must declare:

~~~text
Premain-Class: SizeAgent
~~~

Package the agent class into a JAR with that manifest, then launch the application:

~~~bash
java -javaagent:size-agent.jar -jar application.jar
~~~

Inside the application:

~~~java
Order order = new Order();
long bytes = SizeAgent.shallowSizeOf(order);
System.out.println("shallow size estimate = " + bytes);
~~~

### 6.2. Limitations of getObjectSize

getObjectSize:

- Returns an implementation-dependent estimate from the JVM, not a portable byte guarantee across VMs.
- Measures the passed-in object only, without adding referenced objects.
- Does not report individual field offsets or padding locations; use JOL if detailed layout is needed.
- Does not measure retained size or total graph footprint.

Instrumentation suits quick checks inside an application or internal tooling. To explain why an object has that size, use JOL to view headers, fields, and alignment.

## 7. Heap dumps and Eclipse Memory Analyzer

When the question shifts from "how is one object laid out?" to "how many objects is the application retaining and why haven't they been freed?", a heap dump is more appropriate.

A heap dump records objects in the heap along with reference relationships supported by the dump format. Analysis tools such as Eclipse Memory Analyzer (MAT) can help:

- Count objects by class.
- Inspect shallow heap by class or instance.
- Inspect the dominator tree.
- Compute retained size.
- Find reference paths to GC roots.
- Detect unbounded collections or objects kept alive unexpectedly.

### 7.1. Capturing a heap dump on HotSpot

For a HotSpot process, you can use:

~~~bash
jcmd <pid> GC.heap_dump C:\dumps\service.hprof
~~~

Replace PID with the actual process ID and choose a path writable by the process. Syntax and options can vary by JDK; check jcmd help on the exact runtime before running.

Capturing a heap dump can cause significant pauses, generate large files, and in some modes trigger GC. Consider timing, disk space, and service impact before executing in production.

On OpenJ9 or other JVMs, dump generation methods and analysis tools may differ. Consult documentation and utilities bundled with the exact distribution; do not assume HotSpot commands are always available.

### 7.2. Shallow size and retained size in MAT

In MAT:

- Shallow Heap is the size of the object itself per heap dump data and the tool's interpretation.
- Retained Heap is the total size of the set of objects kept alive by the examined object under dominator analysis.
- Dominator Tree helps locate objects or reference branches dominating most of the heap.
- Paths to GC Roots helps trace paths from an object to a root keeping it alive.

For instance, a cache may have a small shallow size yet retain hundreds of thousands of Customers. The cache's retained size can be large because if the cache ceased to be reachable, many Customers could also be freed.

Retained size depends on the reference graph structure and dominator analysis. It is not the sum of sizes of every object a field could ever point to at any point in time.

### 7.3. Does a heap dump replace JOL?

No. Heap dumps suit inspecting the heap state of an entire process and investigating object retention. JOL is better suited to viewing detailed layout of an instance on a running JVM.

A heap dump can show a class's average or total shallow heap in a snapshot, yet it does not always explain individual field offsets or internal header details like JOL does.

## 8. Java Flight Recorder: observing where objects are allocated

Java Flight Recorder (JFR) records runtime events with typically low overhead under appropriate settings. For object-related problems, JFR helps find:

- Which classes are heavily allocated.
- Which stack traces create objects.
- How allocation rate changes over time.
- Large allocations or notable allocation patterns.

Allocation events and detail levels can vary by JDK, recording configuration, and event type. Some events record sampled allocations, so they do not represent every single object created.

### 8.1. Capturing a recording

On HotSpot with JFR, you can start a recording for a process:

~~~bash
jcmd <pid> JFR.start name=allocation settings=profile filename=C:\dumps\allocation.jfr duration=60s
~~~

Once the recording finishes, use the jfr tool or JDK Mission Control to analyze it. Event names, fields, and configuration depend on the JDK. Filter for the allocation events actually contained in the recording, such as object allocation sample events.

### 8.2. Which questions does JFR answer?

JFR is well suited to answer:

- Which classes create many objects during the observation window?
- Which stack traces are notable allocation sources?
- When in the workload do allocations spike?
- Did a code change reduce the allocation rate?

JFR does not replace JOL when you need field offsets and headers. An allocation event also does not by itself tell you how long an object lives or its retained size in the heap.

## 9. Choosing tools by question

| Question | Appropriate tool | Main output |
|---|---|---|
| What are the header, field offsets, and padding of an instance? | JOL ClassLayout | Detailed layout and shallow instance size |
| How much footprint do an object and its referenced objects create? | JOL GraphLayout | Graph footprint from selected root |
| Need a quick shallow size estimate directly in Java code? | Instrumentation.getObjectSize | Estimated bytes for the passed-in object |
| Which classes occupy most heap and which objects keep them alive? | Heap dump + MAT | Histogram, shallow heap, dominator tree, retained size |
| Where are objects created and when do allocations spike? | JFR | Allocation events/samples, stack traces, and trends over time |
| How much heap is the process using overall? | JMX/Runtime memory metrics or JVM monitoring tools | Process-level heap used/committed/max |

Tools complement one another. An investigation workflow might start with JFR to locate allocation sources, use a heap dump to identify live objects and who retains them, and then use JOL to explain the layout of key classes.

## 10. Why can't Runtime.totalMemory() measure a single object?

Java provides:

~~~java
Runtime runtime = Runtime.getRuntime();

long total = runtime.totalMemory();
long free = runtime.freeMemory();
long max = runtime.maxMemory();
long used = total - free;

System.out.println("heap used = " + used);
System.out.println("heap committed = " + total);
System.out.println("heap max = " + max);
~~~

These values describe the heap at runtime level:

- totalMemory is the heap currently allocated/committed by the JVM.
- freeMemory is the free portion within that heap.
- maxMemory is the heap limit the JVM can use under current configuration.

They do not tell you how many bytes an individual instance occupies. Heap differences before and after creating an object are also not a reliable measurement for one instance, because GC, region-based allocation, TLABs, JIT, other objects, and background activity can alter the numbers.

## 11. Example workflow for measuring a real class

Suppose an application has an Order class created millions of times:

~~~java
class Order {
    long id;
    int itemCount;
    boolean paid;
    Customer customer;
}

class Customer {
    long id;
    String name;
    String region;
}
~~~

You can proceed as follows:

### Step 1: Record the runtime

Collect java.version, java.vm.name, java.vm.vendor, java.vm.version, os.arch, and relevant VM flags. Also save the process command line if reproduction is needed.

### Step 2: Measure a representative instance with JOL

Create an Order with fields populated and print:

~~~java
System.out.println(VM.current().details());
System.out.println(ClassLayout.parseInstance(order).toPrintable());
~~~

Record header, field offsets, padding, and instance size. Repeat on the target runtime if the results are meant for production decisions.

### Step 3: Measure graph footprint

~~~java
System.out.println(
        GraphLayout.parseInstance(order).toFootprint()
);
~~~

This shows how many objects an Order keeps alive via reference fields. Compare with shallow size to determine whether the cost lies in the root object or child objects.

### Step 4: Use JFR to find where Order instances are created

Record an allocation profile under a representative workload. Inspect stack traces creating Order and related classes. If Order counts grow abnormally, locate the code paths creating them.

### Step 5: Use a heap dump when retention is suspected

Capture a heap dump under reproducible conditions. Use MAT to inspect the histogram, dominator tree, and paths to GC roots. If Orders survive longer than expected, look for collections, caches, ThreadLocals, or listeners holding references.

### Step 6: Test changes and re-measure

After changing data structures or reducing object counts, run the same workload with the same runtime settings. Compare allocation rate, live heap, retained size, and latency; do not look solely at a shallow size figure.

## 12. Mistakes when measuring object layout

1. **"Every 64-bit JVM has 8-byte references."** Incorrect. Some 64-bit HotSpot configurations can use compressed references.
2. **"Summing field sizes gives instance size."** Insufficient. Headers, field ordering, gaps, and padding also matter.
3. **"Declaration order is heap order."** Not guaranteed. The JVM may lay out fields using its own algorithm.
4. **"Shallow size includes referenced objects."** Incorrect. Those objects have separate allocations.
5. **"Graph footprint is retained size."** Incorrect. Graph footprint traverses objects from a root; retained size is based on dominators and reclaimability.
6. **"Instrumentation.getObjectSize is a portable byte count."** Incorrect. It is an implementation-dependent estimate and applies only to the passed object.
7. **"Runtime.totalMemory() minus freeMemory() gives the size of a newly created object."** Incorrect. These are overall heap metrics affected by GC and other allocations.
8. **"JFR allocation samples record every single object."** Incorrect. Sampling events are statistical samples and depend on configuration.
9. **"Heap dumps never impact the application."** Incorrect. Taking a dump can cause pauses and consume significant disk space.
10. **"One JOL result applies to every JDK."** Incorrect. Results are tied to the runtime, architecture, and flags measured.

## 13. Checklist for reporting measurement results

When recording layout results, include:

- JDK version and JVM vendor/name/version.
- OS/CPU architecture.
- Relevant flags such as compressed references and object alignment if available.
- Version of JOL or measurement tool.
- Class name, class loader, and instance creation conditions.
- Shallow size or graph footprint; if graph, which root was used.
- Any warnings or limitations reported by the tool.
- Whether results were collected in a test or production environment.

Short report example:

~~~text
Runtime: HotSpot, JDK <version>, 64-bit
Layout tool: JOL <version>
Target: com.example.Order
Measurement: ClassLayout.parseInstance(order)
Result: instance size <measured bytes>
Notes: compressed-reference flags and object alignment recorded with VM details
~~~

Do not fill hypothetical numbers into a report. Use real process output and store measurement conditions alongside the results.

## Conclusion

Object layout is a JVM implementation detail and must be observed on the exact runtime, version, architecture, and startup flags. JOL is an appropriate choice for inspecting headers, field offsets, padding, and graph footprint. Instrumentation provides an in-application shallow size estimate. Heap dumps with MAT help analyze counts and retained sizes; JFR helps locate allocation sources and trends.

When investigating memory, decide which quantity needs measuring first, then pick the matching tool. Combining detailed layout, reference graphs, retained size, and allocation profiles explains both the cost of an individual instance and why an application creates or retains too many objects. Every result should be accompanied by runtime metadata to avoid misapplying numbers across different JVMs.
