# Reading Allocation Samples by Stack Trace to Locate Object Creation Sites

Java Flight Recorder (JFR) provides the **jdk.ObjectAllocationSample** event to sample object allocation activity. Each sample reports the class of the recorded object, the allocation weight (**weight**), the thread, and the stack trace at the sampling point. By grouping and summing weight by class or stack trace, you can identify which code paths are creating significant memory allocation pressure.

Reading allocation samples is not just about finding the class with the most samples. You need to combine three perspectives: **objectClass** tells you the type of object, **weight** helps estimate the represented allocation volume, and **stackTrace** points to the call path leading to object creation. This lesson covers the workflow from recording to call site, how to interpret the data, and how to verify effectiveness after optimizing.

## 1. What Information Do Allocation Samples Provide?

The **jdk.ObjectAllocationSample** event was added in JDK 16 and remains supported in modern JDKs. Important fields include:

| Field | Meaning during analysis |
| --- | --- |
| **objectClass** | Class of the sampled object, such as **byte[]**, **String**, or **OrderDto** |
| **weight** | Sample weight in bytes, used to estimate allocation pressure |
| **eventThread** | Thread performing the sampled allocation |
| **stackTrace** | Call stack at the point where the sample was recorded, helping trace back to object-creating code |
| **startTime** | Timestamp when the sample was recorded in the recording |

The most important point is that **weight is not the exact size of the sampled object itself**. It is a relative weight representing the sampled amount of allocation. JFR uses sampling to reduce overhead instead of emitting an event for every object; when summing the weights of multiple samples by class, thread, or stack trace, the result forms a statistical estimate of allocation pressure.

Therefore, distinguish between two metrics:

- **Sample count:** the number of events recorded for a group.
- **Total weight:** the estimated allocation amount represented by the samples in that group.

A group with many events does not necessarily have the largest total weight. Conversely, a few samples with high weight can represent substantial allocation. When ranking hot spots, examine both, while prioritizing total weight and share relative to the goal of reducing allocations.

## 2. Understanding the Relationship Between Class, Thread, and Stack Trace

An allocation sample should be read as a trace answering three questions:

1. **Which object is being allocated?** Inspect **objectClass**.
2. **Which thread is executing it?** Inspect **eventThread**.
3. **Which code path leads to the allocation?** Inspect **stackTrace**.

Illustrative example of a printed event:

~~~text
jdk.ObjectAllocationSample {
  startTime = 09:42:18.125
  objectClass = byte[] (classLoader = bootstrap)
  weight = 768.0 kB
  eventThread = "http-nio-8080-exec-7" (javaThreadId = 47)
  stackTrace = [
    java.util.Arrays.copyOf(...)
    java.lang.String.getBytes(...)
    com.example.InvoiceFormatter.format(...)
    com.example.InvoiceService.createReceipt(...)
    com.example.InvoiceController.handle(...)
  ]
}
~~~

This is illustrative data to explain how to read an event:

- **byte[]** is the class of the sampled object.
- **768.0 kB** is the weight of the sample, not a conclusion that a single byte array is 768 KB in size.
- **http-nio-8080-exec-7** is the thread handling the request.
- The stack trace leads from the allocation operation in the standard library to application methods such as **InvoiceFormatter.format()** and **InvoiceService.createReceipt()**.

When reading a stack trace, look for application code frames near the allocation site, then walk upward through callers to understand why that code path is invoked frequently. Library frames such as **Arrays.copyOf()** or string-handling methods may be the direct allocation site; the application frames above them usually reveal which business operation triggered the allocation.

Do not draw conclusions from the class name alone. For instance, **byte[]** can be created by image processing, file reading, encoding, compression, string conversion, or networking libraries. The stack trace and thread help distinguish these causes.

## 3. Capturing a Recording with Sufficient Allocation Data

Before analyzing, ensure the recording enables allocation sample events and stack traces. The JFR **profile** configuration is generally suitable for a short profiling session:

~~~bash
java -XX:StartFlightRecording=filename=allocation-profile.jfr,settings=profile,duration=3m -jar app.jar
~~~

Run a representative workload during the recording. If the application is already running, you can start a recording with **jcmd**:

~~~bash
jcmd <pid> JFR.start name=AllocationProfile settings=profile duration=3m filename=allocation-profile.jfr
~~~

The **profile** configuration collects more data than **default**, making it suited for time-bounded investigations. For long-term recordings, consider **default** and evaluate overhead in the deployment environment.

After the recording ends, check the summary:

~~~bash
jfr summary allocation-profile.jfr
~~~

Confirm that the recording has an appropriate duration and contains **jdk.ObjectAllocationSample** events. If the event does not appear, check the JFC configuration and workload: the event might not be enabled, the recording might be too short, or no matching allocations occurred during the window.

## 4. Printing Allocation Samples and Stack Traces with jfr

Use **jfr print** to inspect events:

~~~bash
jfr print --events jdk.ObjectAllocationSample --stack-depth 20 allocation-profile.jfr
~~~

Parameters:

- **--events jdk.ObjectAllocationSample** prints only allocation sample events.
- **--stack-depth 20** requests displaying up to 20 stack trace frames for additional caller context.

If the output is long, you can redirect it to a text file to search or filter by class and package name. Avoid reading a recording by printing all events when the application is busy; filtering to the right events first makes it easier to focus.

Example of multiple samples with the same class but different stack traces:

~~~text
objectClass = byte[]
weight = 2.4 MB
eventThread = "http-nio-8080-exec-7"
stackTrace = [
  java.util.Arrays.copyOf(...)
  com.example.InvoiceFormatter.format(...)
  com.example.InvoiceService.createReceipt(...)
]

objectClass = byte[]
weight = 1.1 MB
eventThread = "file-worker-2"
stackTrace = [
  java.nio.ByteBuffer.allocate(...)
  com.example.FileImporter.readChunk(...)
]
~~~

Both samples involve **byte[]**, but the allocation paths differ. The first sample originates from invoice processing; the second comes from file reading. If you only view total allocations by class, these two sources are merged together, making it harder to decide on the right optimization strategy.

## 5. Grouping Samples by Class to Find Prominent Object Types

Start by seeing which classes have high total weight. An illustrative summary table:

| Class | Sample count | Total weight | Share |
| --- | ---: | ---: | ---: |
| **byte[]** | 420 | 1.8 GB | 45% |
| **String** | 510 | 1.1 GB | 28% |
| **HashMap$Node** | 180 | 620 MB | 15% |
| **OrderDto** | 95 | 480 MB | 12% |

The figures above merely illustrate ranking, not actual benchmark or recording results.

How to interpret:

- **byte[]** has the largest total weight: check buffer copying, data conversion, file reading, encryption, or compression.
- **String** has a high sample count: examine string processing, parsing, formatting, concatenation, or intermediate string creation.
- **HashMap$Node** has notable weight: inspect code creating new maps, resizing maps, or inserting many entries.
- **OrderDto** appears frequently: determine whether the DTO truly needs to be created at every step or if data conversion steps can be reduced.

Do not optimize a class simply because it tops the table. Allocations may be a necessary cost to represent business results. Check where the class is created, whether repeated creation can be avoided, and whether it impacts GC or latency.

## 6. Grouping by Stack Trace to Locate Call Sites

After identifying prominent classes, move to grouping samples by stack trace. The goal is to find the methods or call paths responsible for the majority of the weight.

An example aggregation by call site:

| Stack trace / application method | Prominent classes | Total weight | Initial assessment |
| --- | --- | ---: | --- |
| **InvoiceFormatter.format()** | **byte[]**, **String** | 920 MB | May be creating many intermediate strings or buffers |
| **FileImporter.readChunk()** | **byte[]** | 610 MB | Inspect buffer size and lifecycle |
| **OrderMapper.toDto()** | **OrderDto**, **HashMap$Node** | 430 MB | Check repeated conversions and collection creation |

Total weight by stack trace helps identify which call sites to investigate first. A method may appear in multiple different stack traces; in that case, view the aggregation by method or by the stack branch relevant to your question.

### Reading stack traces from allocation to caller

When opening a stack trace:

1. Identify the frame closest to the direct allocation operation, typically a library method or constructor.
2. Find the first frame belonging to an application package.
3. Read the callers above it to understand the business processing path.
4. Compare stack traces for the same class to uncover multiple distinct allocation sources.
5. Prioritize call sites with high total weight that appear in important workloads.

If stack traces only show library frames, increase **--stack-depth** or open the recording in JMC to see additional callers. If the recording did not capture stack traces, you must create a new recording with stack traces enabled; an unrecorded call stack cannot be recovered.

## 7. Using JDK Mission Control to Inspect the Allocation Profile

JDK Mission Control (JMC) provides a GUI to group allocations and view stack traces more easily than reading text output.

Basic workflow:

1. Open **allocation-profile.jfr** in JMC.
2. Open the **Method Profiling** page or the allocation analysis section corresponding to your JMC version.
3. View the list of top allocations by class, package, or method.
4. Select a prominent class or method to view its stack trace.
5. Use tables and charts to compare allocation shares across code paths.
6. Correlate with threads and time ranges on the timeline.

In JMC, distinguish sample count from estimated allocation amount. The **Method Profiling** page displays top allocations by package and class, then lets you inspect stack traces to locate the relevant code. If you need to verify the exact **weight** field of events, check event details or use **jfr print**; presentation and column names may vary across JMC versions. Do not interpret sample count as byte count.

When multiple stack traces pass through the same method, look at the combined weight aggregated by method. A method appearing across many call paths may be a high-impact optimization point.

## 8. Practical Example: Finding Allocations from Repeated String Concatenation

Suppose an endpoint generates receipt text from a list of order lines:

~~~java
public String formatReceipt(List<OrderLine> lines) {
    String receipt = "";

    for (OrderLine line : lines) {
        receipt += line.name()
            + ": "
            + line.quantity()
            + "\n";
    }

    return receipt;
}
~~~

If the list has many lines, each concatenation in the loop can create new strings and underlying byte arrays. Earlier content gets copied into the new result. In JFR, you may see **String** or **byte[]** with significant weight and stack traces passing through **formatReceipt()**.

After confirming the call site, try using **StringBuilder**:

~~~java
public String formatReceipt(List<OrderLine> lines) {
    StringBuilder receipt = new StringBuilder();

    for (OrderLine line : lines) {
        receipt.append(line.name())
            .append(": ")
            .append(line.quantity())
            .append('\n');
    }

    return receipt.toString();
}
~~~

This approach builds the content in a single builder and creates only the final result string. It generally reduces intermediate string creation inside the loop. However, re-measure with the same workload to verify the improvement and ensure output formatting remains unchanged.

Other allocation sources and investigation directions:

| Signal in samples | Area to inspect | Investigation direction |
| --- | --- | --- |
| **byte[]** with copy/encode in stack | File, network, charset handling | Check buffer copying and repeated conversions |
| **String** with format/concat in stack | Formatters, serializers, mappers | Check string concatenation and intermediate string creation |
| **HashMap$Node** | Map initialization or population | Check new maps created in loops, capacity, and entry counts |
| **ArrayList**, **Object[]** | Creating or growing collections | Check expected sizes and collection copies |
| Wrappers like **Integer** or **Long** | Boxing in generics or object APIs | Check unnecessary boxing on hot code paths |

These signals only suggest where to look in the code. They do not by themselves prove that an API or class is the root cause.

## 9. Distinguishing Allocation Hot Spots from Memory Leaks

Allocation samples only show where objects are created. They do not indicate whether objects continue to be retained after they are no longer needed.

| Question | Data to inspect |
| --- | --- |
| Where are objects created? | **jdk.ObjectAllocationSample**, stack trace |
| Which class or call site creates the most allocations? | Total weight by class, method, and stack trace |
| Which objects live unusually long? | **jdk.OldObjectSample**, live object data, or heap dump |
| Who is still retaining the objects? | Paths to GC roots and heap analysis |
| Are allocations causing GC pressure? | Allocation rate, GC events, pause times, and heap usage |

A method with high allocation weight does not necessarily cause a memory leak. It may create many short-lived objects that are reclaimed normally. Conversely, a memory leak can arise from a small number of objects kept referenced long-term.

If a leak is suspected, switch to analyzing long-lived objects, **OldObjectSample**, GC roots, or heap dumps. Do not rely solely on allocation stack traces to conclude objects are leaking.

## 10. Verifying Optimizations with Before-and-After Recordings

After changing the code, capture a new recording under equivalent conditions:

- Same JFR configuration, especially events and stack traces.
- Same duration and representative workload.
- Same number of requests or same input data volume if possible.
- Same JDK, CPU, heap, and application configuration.
- Compare total weight by class, stack trace, and method.

To compare fairly when request counts differ, you can normalize total weight by the number of completed requests. For example:

\[
\text{Estimated bytes/request} =
\frac{\text{Total sample weight}}{\text{Completed requests}}
\]

This is an estimated metric from sampling, not an exact per-request byte measurement. Compare only when recording conditions and workloads are sufficiently similar.

Beyond allocations, monitor:

- GC frequency and pause times.
- Heap usage and allocation rate.
- Throughput.
- p95/p99 latency.
- CPU usage.

A change might reduce allocations while increasing CPU or latency. Conclude an optimization is successful only when both runtime metrics and business requirements align.

## 11. Practical Workflow from Sample to Object Creation Site

You can apply the following workflow to a hot spot:

1. Record JFR with **settings=profile** for a short period with a representative workload.
2. Run **jfr summary** and confirm **jdk.ObjectAllocationSample** is present.
3. Print events with **jfr print --events jdk.ObjectAllocationSample --stack-depth 20**.
4. Group total weight by **objectClass** to find prominent object types.
5. Group by **stackTrace** or method to locate the object-creating code path.
6. Use **eventThread** and timestamps to identify the workload or background task.
7. Open the code at the application frame near the allocation site and look for repeated object creation.
8. Make a small change with a clear hypothesis; do not add caches or object pools based solely on a ranking table.
9. Record JFR again with an equivalent workload and compare weight, GC, throughput, and latency.
10. If long-lived object retention is suspected, switch to live-object analysis tools or heap dumps.

## 12. Conclusion

Reading **jdk.ObjectAllocationSample** by stack trace helps shift from a broad observation like "the application creates many objects" to a specific method and call path to investigate. **objectClass** tells you the object type, **weight** estimates the represented allocation amount, **eventThread** identifies the thread, and **stackTrace** pinpoints the call site.

Group weight by class and stack trace, find application frames near the allocation site, and inspect the code under realistic workloads. After optimizing, re-record JFR under equivalent conditions and compare allocations alongside GC, throughput, and latency. Remember that allocation samples only describe where objects are created; finding retained objects and memory leaks requires data on long-lived objects and paths to GC roots.

## References

- [JDK 16 Release Notes — New jdk.ObjectAllocationSample Event](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [JFR Event Metadata — ObjectAllocationSample, OpenJDK](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/jfr/metadata/metadata.xml)
- [JDK Mission Control 9 — Using JDK Flight Recorder](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
- [JDK Mission Control 9 User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html)
- [Java SE 27 — Diagnostic Tools and Flight Recorder](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Java SE 27 — JFR Configuration](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
