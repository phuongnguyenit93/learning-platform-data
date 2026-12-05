# getObjectSize and Shallow Size Estimates

## 1. Which part of an object does getObjectSize measure?

A Java Agent can receive an `Instrumentation` object when the JVM starts the agent. This interface provides various runtime observation and intervention capabilities; one specialized method is `getObjectSize(Object)`.

The method returns a `long` value representing an **implementation-dependent approximation** of the amount of memory consumed by the specified object itself. In practice, this is commonly called shallow size: the size associated with that object itself, not the entire object graph it references.

The result is not an exact measurement under the Java specification. It may include part or all of the object's overhead depending on the implementation, and it does not include storage for referenced objects. Do not use it to infer total heap, retained size, or the amount of RAM occupied by the process.

The `java.lang.instrument` API was introduced in Java 5 and still applies in modern JDKs. This lesson focuses on obtaining `Instrumentation` via a startup agent, interpreting results within the right scope, and choosing other tools when deeper analysis is needed.

## 2. Why is the result only an estimate?

The Java language does not mandate a specific byte layout for objects in the heap. The JVM is free to choose how objects, fields, references, array headers, and alignment are represented to suit its implementation.

The actual size can be affected by:

- JVM implementation and runtime version.
- 32-bit or 64-bit architecture.
- Object header and how class metadata/references are represented.
- Compressed ordinary object pointers or compressed class pointers if supported and enabled by the JVM.
- Object alignment and padding.
- Field types, number of fields, and field layout chosen by the VM.
- Array structure and number of elements.
- JVM options affecting object layout.

Therefore, the same class can produce different results across two JVMs, two configurations, or two runtime versions. Do not record one measured number and treat it as a fixed size of the class across all environments.

## 3. Distinguishing shallow size, deep size, and retained size

Three concepts are often confused:

| Concept | Meaning | Does getObjectSize provide it directly? |
| --- | --- | --- |
| Shallow size | Estimated storage of one object itself | Yes, implementation-dependent |
| Deep size | Total size of the object and objects reachable from it | No |
| Retained size | Amount of heap that could be reclaimed if the object or group of objects were removed from the reachability graph | No |

For example, an `Order` object holds references to a `Customer` and an `Item[]` array. `getObjectSize(order)` does not add the size of the Customer object or the Items. It only estimates the Order object passed in.

Deep size requires traversing the object graph, avoiding double-counting objects referenced by multiple branches, and handling cycles. Retained size additionally requires analyzing dominator relationships in the heap graph; it cannot be computed by summing the shallow sizes of a few arbitrary objects.

## 4. Obtaining Instrumentation from a Java Agent

Ordinary applications cannot directly create an `Instrumentation` instance using a constructor. The JVM passes this instance to the agent at the `premain` entry point when the agent is loaded at startup.

A minimal wrapper:

~~~java
package example.agent;

import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    private SizeAgent() {
    }

    public static void premain(
            String agentArgs,
            Instrumentation inst) {
        instrumentation = inst;
    }

    public static long sizeOf(Object value) {
        if (value == null) {
            throw new IllegalArgumentException(
                    "value must not be null");
        }

        Instrumentation current = instrumentation;
        if (current == null) {
            throw new IllegalStateException(
                    "SizeAgent was not started with -javaagent");
        }

        return current.getObjectSize(value);
    }
}
~~~

`premain(String, Instrumentation)` is the standard entry point for a startup agent. The static volatile field publishes the instance for application code to read after the JVM calls premain. The null check in the wrapper is this example's policy; do not interpret it as an object size rule guaranteed by the JVM.

The agent should keep initialization small and avoid performing heavy work in premain. If agent initialization fails, the JVM may fail to start the application as expected; log configuration errors clearly and avoid letting the agent silently return fake numbers.

## 5. Declaring Premain-Class in the manifest

The agent JAR needs a manifest declaring the class that has the premain method. Example manifest content:

~~~text
Manifest-Version: 1.0
Premain-Class: example.agent.SizeAgent
~~~

The class name must match the compiled package and class. The manifest must be properly packaged inside the JAR file; merely placing the class on the classpath without declaring `Premain-Class` leaves the JVM unaware of which entry point to call.

A startup agent is passed with the `-javaagent` option:

~~~text
java -javaagent:size-agent.jar -cp "size-agent.jar;application.jar" example.app.Main
~~~

The classpath example uses a semicolon for Windows. On Linux/macOS, the classpath separator is typically a colon. The agent JAR is placed on the classpath in the example so the application can call the `SizeAgent.sizeOf()` wrapper; a different system may use a dedicated bridge/API for the application to access results.

Agent arguments can be passed after an equals sign, for example `-javaagent:size-agent.jar=mode=sample`. The JVM passes that string into `agentArgs`; parsing and validating arguments is the agent's responsibility.

## 6. Calling getObjectSize in an application

After the JVM has called premain, application code can use the wrapper:

~~~java
Object value = new Object();

long estimatedBytes = SizeAgent.sizeOf(value);

System.out.println(
        "Estimated shallow size: " + estimatedBytes + " bytes");
~~~

The result is an estimated number of bytes according to the running JVM. Do not assert a specific value such as 16 or 24 bytes in documentation or portable tests, because layout depends on implementation and configuration.

If the agent was not loaded via `-javaagent`, the wrapper will throw a state error. Do not replace this error with a default value of 0; the number 0 could be misunderstood as the object occupying no memory.

## 7. Measuring an object with references is not measuring the referenced objects

Example of an object containing primitive and reference fields:

~~~java
public final class PayloadHolder {
    int sequence;
    boolean active;
    byte[] payload;
}

PayloadHolder holder = new PayloadHolder();
holder.sequence = 7;
holder.active = true;
holder.payload = new byte[1024];

long holderSize = SizeAgent.sizeOf(holder);
long payloadArraySize = SizeAgent.sizeOf(holder.payload);

System.out.println("Holder: " + holderSize);
System.out.println("Payload array: " + payloadArraySize);
~~~

`holderSize` is the storage estimate of holder, whose layout may contain a reference slot for the payload field. It does not add all the bytes of the payload array.

`payloadArraySize` is a separate measurement for the array object. Do not add these two numbers together and claim that is the deep size of the entire graph if other objects are referenced, objects are shared, cycles exist, or there is off-heap storage.

## 8. An array is a separate object

In Java, an array is also an object. For a primitive array, the storage for the elements resides inside the array object according to the JVM's layout. For a reference array, the array holds references; the target objects remain separate objects.

~~~java
int[] numbers = new int[100];
String[] names = new String[20];

long numbersSize = SizeAgent.sizeOf(numbers);
long namesArraySize = SizeAgent.sizeOf(names);

System.out.println("int[] estimate: " + numbersSize);
System.out.println("String[] estimate: " + namesArraySize);
~~~

The two arrays have headers and elements of different types; the results still depend on implementation, alignment, and how references are represented. `getObjectSize(names)` does not include the contents of the Strings pointed to by the elements of names.

Do not calculate array size with a guessed formula such as fixed header plus element count times a fixed primitive/reference size if the goal is measuring across multiple JVMs. Use the method in the actual runtime or specialized tools to observe the layout.

## 9. Primitives are not objects passed to the method

`getObjectSize` takes an `Object` parameter. Primitives like `int`, `long`, or `boolean` cannot be passed directly; if boxing creates a wrapper object, the method measures that wrapper object.

Example:

~~~java
int count = 10;
Integer boxed = Integer.valueOf(count);

long boxedSize = SizeAgent.sizeOf(boxed);
~~~

The result is not "the size of an int". It is an estimate for the Integer instance passed in. Boxing may reuse cached objects per implementation/API rules for certain values; do not infer that every call to valueOf always creates a new object.

If you want to measure the layout of a primitive array, pass the array itself such as `int[]`. Do not create a wrapper just to measure a primitive because that measurement answers a different question.

## 10. Why do object header and alignment change the result?

An object typically needs metadata for the JVM to identify its class, manage synchronization state, store identity hash code, or hold other runtime information. The arrangement and size of these components are not a contract of the Java language.

After the header come the fields and any padding needed to satisfy alignment. Two classes with the same number of fields but different field types and layouts may have different layouts. Changing compressed references or object alignment settings can also change the result.

Do not use a measurement from a developer machine to hardcode memory limits for production on a different JVM. Measure on the exact target runtime, architecture, flags, and workload, and treat the results as comparative data within that environment.

## 11. getObjectSize is not a measurement of allocation rate

`getObjectSize` returns an estimate of the size of one object passed in at the time of the call. It does not tell you:

- How many objects are created per second.
- Which method or call site allocations come from.
- How long objects live.
- How many objects have been reclaimed by GC.
- Which objects hold references keeping a graph reachable.
- Total allocation volume within a request.

To measure allocation rate or find allocation hot spots, use a suitable profiler or event recording, such as JDK Flight Recorder on supported JDKs. Select events and stack traces according to the goal because profiling also has overhead.

## 12. getObjectSize is not retained heap

An object with a small shallow size can keep a very large graph alive. For example, a small cache entry has a reference to a collection containing millions of objects. The shallow size of the cache entry cannot reflect the amount of heap retained by the cache.

Retained size requires analyzing the heap graph and dominator relationships: which object is the sole retaining point keeping a set of objects reachable. Use heap dumps and appropriate heap analysis tools to inspect retained size, dominator trees, and paths to GC roots.

Do not use summing shallow sizes as a substitute for a heap dump. Two objects can reference the same third object; adding independent graphs can double-count. Reference cycles also cause naive traversal to loop infinitely without an identity-based visited set.

## 13. Do not arbitrarily build a generic deep-size walker with reflection

One might think of traversing fields via reflection and calling `getObjectSize` on each object. A general-purpose approach is hard to get right and prone to side effects:

- Must handle cycles and objects referenced by multiple branches.
- Must skip primitive fields because primitives are not separate objects.
- Must decide how to account for arrays and reference elements.
- Static fields do not belong to the object instance being measured.
- Reflection into private fields of JDK modules may be blocked by strong encapsulation.
- Some objects hold native memory or off-heap resources.
- While traversing, the application may mutate the object graph.
- Classloaders, proxies, internal collections, and VM structures can cause traversal to miss items or miscount.

If deep/retained size is needed, prefer profilers and heap analyzers designed for that purpose. Only write a graph walker for known application structures, in test environments, with clear identity and concurrency rules.

## 14. The result does not represent native memory

Heap objects can hold references to off-heap resources, such as direct buffers, native allocations, or handles to native libraries. Measuring the wrapper object with `getObjectSize` does not measure the entire native allocation managed by the wrapper.

For example, a direct `ByteBuffer` has object metadata on the heap, while the backing data region may be allocated off-heap. The size of the ByteBuffer object is not the capacity of the native buffer.

When analyzing process memory, combine heap metrics with native memory tracking or suitable OS/JDK tools. Do not add wrapper object sizes to infer RSS, committed native memory, or container memory usage.

## 15. When is getObjectSize useful?

This method is useful for controlled comparisons:

- Comparing the relative footprint of several instance types on the same JVM.
- Observing the effect of field layout in an experiment.
- Estimating shallow size to form hypotheses about object cost.
- Inspecting a specific array/object in a diagnostic tool.
- Assisting layout research alongside JOL or a profiler.

It is not suitable as the sole source for:

- Precisely calculating required heap capacity.
- Estimating the retained size of a cache or session.
- OOM alerting based on manually summed object sizes.
- Measuring allocation rate in a hot path.
- Comparing absolute byte counts across different vendors/JDKs/flags.

Use the method for the exact question it answers; if the question is different, choose the corresponding tool.

## 16. Do not call in a hot path or on every request

Although the API is simple, calling it continuously in business logic can create overhead and couple code to the instrumentation agent. A monitoring system can increase load by itself if it measures every newly created object on every request.

Appropriate practices:

- Measure only when there is a clear diagnostic goal.
- Sample representative objects rather than measuring every instance.
- Perform measurements in a diagnostic path or dedicated benchmark.
- Do not emit individual object sizes as metrics with unique ID labels.
- Measure the overhead of the agent and collector.
- Disable or reduce instrumentation after investigation if it is no longer needed.

If continuous allocation metrics are needed, use a profiler or event instrumentation designed for allocation telemetry instead of adding a `getObjectSize` call after every constructor.

## 17. Sample measurements must keep objects and workloads consistent

When comparing two classes, create instances under the same conditions and measure on the same runtime. Avoid comparing a fully initialized object with a partially initialized one if their actual structures differ.

A controlled measurement should record:

- JVM vendor and version.
- Architecture and flags affecting layout.
- Class and object state.
- Array size or relevant field count.
- Agent version and how the agent is loaded.
- Sample count, distribution of results, and aggregation method.
- Workload and measurement timing.

Do not use a single call to draw general conclusions. The result remains an implementation-specific estimate; repeating helps observe stability within the same environment, without turning it into a portable contract.

## 18. Benchmarks must avoid being confused with layout measurement

If the goal is to compare performance or allocation of data structures, benchmarks must be separated from object size measurement. Benchmarks can be affected by JIT compilation, warmup, dead-code elimination, escape analysis, GC, and background load.

Use JMH for microbenchmarking when appropriate. JMH is an external benchmarking tool outside the JDK, not a Java Agent API. Measuring execution time in a benchmark is not the same as accurately measuring footprint; `getObjectSize` is also not a throughput benchmark.

A workflow may consist of:

1. Use JMH to measure throughput/latency or allocation rate with an appropriate benchmark.
2. Use `getObjectSize` to inspect the shallow size of representative instances.
3. Use JFR/profiler to locate allocation call sites.
4. Use heap dumps to analyze retained size if needed.
5. Record runtime, flags, and tool versions for every result.

## 19. JOL and profilers have different roles

Java Object Layout (JOL) is an external diagnostic library outside the JDK, commonly used to observe object layout, field offsets, padding, and footprint on the running JVM. JOL can help explain why two classes have different layouts, though results still depend on runtime and configuration.

Profilers and heap analyzers focus on broader questions such as allocation, retained heap, dominator trees, GC roots, and object graphs. JFR provides an event timeline depending on JDK version and recording configuration.

Distinguishing data sources:

| Tool/API | Appropriate question |
| --- | --- |
| `Instrumentation.getObjectSize` | Storage estimate of a single object |
| JOL | Observing object layout in a specific runtime |
| JFR/profiler | Allocation, GC, threads, locks, and event timeline |
| Heap dump analyzer | Object graph, dominators, and retained size |
| OS/container metrics | RSS, native/process memory, and container limits |

Do not treat JOL as a standard API or a Java layout guarantee. Use library/tool versions compatible with the target JDK and run them in a controlled diagnostic environment.

## 20. Java 5, Java 9, and version milestones to distinguish

The `java.lang.instrument` API and `Instrumentation.getObjectSize` have existed since Java 5. On Java 5 through Java 8 runtimes, applications use the classpath and startup agents under the pre-module-system model.

Since Java 9, the Java platform is organized into modules; the instrumentation API belongs to the `java.instrument` module. Code in a named module must declare the corresponding dependency:

~~~java
module example.application {
    requires java.instrument;
}
~~~

If the agent/application runs on the classpath, there is no need to create a module descriptor just to use this API. Java 9 introduced the module system to the platform; strong encapsulation for JDK internals has been enabled by default since Java 17 after a transition period. Therefore, do not rely on JDK private fields to compute deep size or open internal access just to read object layout.

Modern JDKs continue to support startup agents and the Instrumentation API. However, agent loading behavior, the Attach API, and diagnostic tools can vary by JDK. State the target runtime explicitly rather than assuming all current features existed at the Java 5 milestone.

## 21. Prefer startup agents over arbitrary dynamic attach

For systems known to need an agent, the predictable choice is loading at startup with `-javaagent`. The agent has `premain` called by the JVM before application main runs and can publish Instrumentation to the application.

Dynamic agent loading using `agentmain` and the Attach API belongs to tooling/runtime mechanisms with their own conditions. JDK 21 began warning about loading agents dynamically into a running process; the policy allowing it can depend on runtime version and configuration. Do not design new production systems around arbitrary attach without a clear governance process.

If operations require dynamic attach, check the documentation for the exact JDK, OS permissions, module/tooling requirements, and corresponding opt-in flags. Do not suppress warnings or relax runtime policies by default. Deliberately configured startup agents are usually easier to audit, test, and reproduce.

## 22. Modules and class visibility when packaging the agent

In the example, the agent JAR serves as both `-javaagent` and an entry on the classpath so the application can call `SizeAgent`. This is simple for practice, though large systems may separate the agent implementation from the API bridge.

If splitting JARs, ensure the bridge class is shared by the right classloader. Two classes with the same name loaded by two different classloaders remain two different types in the JVM; passing static state across the wrong classloader can cause the application to see instrumentation as uninitialized.

With named modules, declare module dependencies and verify visibility as designed. Do not open entire internal modules just to read object size; the `getObjectSize` method does not require accessing private fields of an object.

## 23. Agent security and lifecycle

An agent runs inside the application process and inherits permissions according to the process's execution environment. An agent can read runtime data or use other instrumentation capabilities if granted; install agents only from trusted sources.

Principles:

- Protect the agent JAR, manifest, and deployment directory.
- Verify hashes/signatures according to the organization's supply chain process.
- Do not accept arbitrary agent paths or agent arguments from user requests.
- Restrict permissions to attach to production processes.
- Do not expose object references, class details, or heap diagnostics to unauthenticated endpoints.
- Limit logged data and protect diagnostic files.
- Manage agent versions in sync with the target JDK.

If the agent only needs `getObjectSize`, do not enable redefine/retransform class capabilities in the manifest. Only declare permissions/capabilities that the agent actually uses.

## 24. Testing getObjectSize properly

Tests should verify agent wiring and measurement scope semantics, not lock onto a specific byte size:

1. Run the application with `-javaagent` and verify that `premain` is called.
2. Call the wrapper with a non-null object and verify it returns a non-negative value.
3. Run without the agent and verify the wrapper reports a clear initialization error.
4. Measure an object with reference fields and verify the test does not treat referenced objects as part of the holder result.
5. Measure an array separately and record the result as implementation-specific.
6. Compare classes on the same JVM, with the same flags, and at the same object creation state.
7. Run on a different JDK/VM to see why numbers should not be hardcoded.
8. Verify the agent does not measure every object in a hot path.
9. Measure the overhead of the diagnostic path when the agent is enabled.
10. Verify the agent JAR and module/classloader visibility in the exact production packaging.

Do not write tests like `assertEquals(16, sizeOf(new Object()))` across all JDKs. That test turns an observation of one implementation into a false portable assumption.

## 25. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Treating the result as an exact size | Depends on VM layout and flags | Clearly document as an implementation-specific estimate |
| Calling sizeOf on an object and treating it as deep size | Misses the referenced graph | Use a heap analyzer when deep/retained size is needed |
| Manually summing a wrapper object and all references | May double-count or omit items | Perform graph analysis with identity/dominators |
| Using measurements from a dev machine for production | Layout/runtime may differ | Measure on the exact target JDK and flags |
| Calling in a hot path | Increases overhead and coupling to the agent | Measure only via sampling/diagnostics |
| Hardcoding byte sizes into unit tests | Tests break easily when changing JVMs | Test semantics, do not lock specific numbers |
| Forgetting `Premain-Class` | JVM does not invoke the agent entry point | Check the JAR manifest |
| Application cannot see the wrapper class | Agent ran, but classloaders do not share state | Package bridge/classpath clearly |
| Confusing primitives with objects | API does not accept primitives directly | Measure wrappers or arrays according to the actual question |
| Treating direct buffer size as heap object size | Ignores native backing storage | Measure native/process memory separately |
| Dynamic attach not allowed | Agent fails to load or runtime warns | Prefer startup `-javaagent`, check JDK policy |
| Exposing agent diagnostics uncontrolled | Leaks runtime data | Authentication, authorization, and output limits |

## 26. Practice exercise

A Java application maintains a cache consisting of many `CacheEntry` instances. Each entry has a `String key` and a reference to a `byte[] value`. The development team calls `Instrumentation.getObjectSize(entry)` and multiplies by the entry count to estimate total cache memory.

**Questions:**

1. What data type does `getObjectSize` return?
2. Why is a Java Agent needed to obtain `Instrumentation`?
3. What parameters does `premain` receive in the standard startup agent form?
4. Which manifest attribute must be declared so the JVM finds the entry point?
5. Does `getObjectSize(entry)` include the String key and byte[] value?
6. How does shallow size differ from deep size and retained size?
7. Why can the same class have different estimated byte counts across two runtimes?
8. How do object headers, alignment, and compressed references affect the result?
9. Why should the result of `new Object()` not be hardcoded in tests?
10. Why can multiplying shallow size by the entry count misestimate total cache size?
11. When should a heap dump analyzer be used instead of getObjectSize?
12. How does JOL differ from the standard Instrumentation API?
13. Why should `-javaagent` be used instead of arbitrary dynamic attach?
14. In which version was the `java.instrument` module introduced?
15. How can the overhead of collecting object sizes be measured?

### Guided answers

1. `long`, representing the implementation-dependent estimated number of bytes.
2. The Instrumentation instance is passed to the agent by the JVM; applications do not create an instance themselves via a public API.
3. The agent arguments string and the Instrumentation instance.
4. `Premain-Class`.
5. No. The holder result does not include storage of referenced objects; each object can be measured separately, but that does not automatically yield deep size.
6. Shallow is the object itself; deep is the reachable graph; retained is the heap kept alive by the object under dominator relationships.
7. JVM, version, architecture, object header, alignment, and layout flags can differ.
8. They affect overhead, reference size, and padding in object layout.
9. Java does not mandate a fixed byte layout across all JVMs.
10. It may omit Strings/arrays, double-count shared objects, and ignore native storage.
11. When object graphs, dominator trees, retained sizes, or paths to GC roots are needed.
12. JOL is an external diagnostic library outside the JDK; Instrumentation is a standard API returning an approximation for an object.
13. Startup agents have a clear lifecycle and avoid depending on dynamic attach policies.
14. Java 9, when the platform was organized into modules.
15. Compare a representative workload with diagnostics enabled vs. disabled, measuring CPU/allocation/latency and sampling within bounded limits.

## 27. Checklist for using getObjectSize

Before using the measurement in a tool or application, confirm:

1. **Agent loading:** is the agent loaded via startup `-javaagent` and has `premain` run?
2. **Instrumentation:** does the wrapper hold a valid instance, publish it safely, and report an error if the agent is missing?
3. **Input:** is the passed object non-null per the wrapper contract?
4. **Semantics:** is the result documented as an approximate shallow size?
5. **Object graph:** are referenced objects not implicitly summed?
6. **Retained memory:** is the result not used in place of dominator/heap analysis?
7. **Runtime:** are JDK vendor/version, architecture, and JVM flags recorded?
8. **Arrays:** are array objects distinguished from the objects referenced by the array?
9. **Primitive:** is wrapper size not confused with primitive storage?
10. **Native memory:** is direct/native backing storage measured separately?
11. **Sampling:** is it not called on every object in a hot path?
12. **Tool choice:** are JFR/profiler/JOL/heap dumps used for their respective questions?
13. **Version boundary:** are the Java 5 API origin, Java 9 modules, and JDK-specific agent behaviors clearly noted?
14. **Dynamic attach:** are clear policies and runtime permissions in place if attach is used?
15. **Security:** are the agent JAR and diagnostic data protected?
16. **Validation:** do tests verify semantics rather than asserting a fixed byte number?

`Instrumentation.getObjectSize(Object)` is useful when you need a storage estimate for a specific object on the running JVM. The result is implementation-dependent and does not represent deep size, retained heap, allocation rate, or native memory. Load the agent deliberately with `-javaagent`, record the runtime and flags, use measurements in controlled diagnostic paths, and switch to a profiler or heap analyzer when the question involves object graphs and actual retained memory.
