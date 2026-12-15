# Distinguishing Allocation Sampling from Recording Every Allocation

When you need to find sources of heavy object creation in Java, Java Flight Recorder (JFR) provides two primary observation methods: allocation sampling and recording detailed events tied to specific allocation paths. These two approaches differ in level of detail, collection cost, and how the data is interpreted.

JDK 16 added **jdk.ObjectAllocationSample** for low-overhead allocation profiling. JFR still has the **jdk.ObjectAllocationInNewTLAB** and **jdk.ObjectAllocationOutsideTLAB** events to observe allocation cases involving Thread Local Allocation Buffers (TLAB). However, the names of those two TLAB events are easily misunderstood: they do not produce a record for every object allocated on the heap. This lesson clarifies the distinction so you can choose the appropriate collection method in modern Java.

## 1. Why Observe Allocations?

Every time an application creates an object, the JVM must allocate memory on the heap. Temporary objects are usually reclaimed quickly, but if the application creates them at a high rate, the garbage collector must work harder. This can increase GC frequency, consume CPU, and affect latency.

Some common allocation sources:

- Creating DTOs or intermediate objects when processing each request.
- Converting data across multiple layers or multiple formats.
- Creating temporary strings inside loops.
- Unnecessarily boxing primitives into wrapper types.
- Copying collections or creating a new buffer for each read/write operation.
- Repeatedly creating iterators, capturing lambdas, or callback objects on a hot execution path.

To optimize the right place, you need to identify which classes are allocated frequently, which threads create them, and which stack traces lead to which call sites. JFR can collect this data at varying levels of detail.

## 2. TLAB and Object Allocation Paths in HotSpot

HotSpot typically uses a **Thread Local Allocation Buffer (TLAB)** to allocate small objects quickly. Each Java thread has its own allocation buffer. When space remains in the TLAB, the JVM can allocate an object simply by advancing a pointer within that memory region.

When the current TLAB runs out of space or is no longer suitable for the object being allocated, the JVM may allocate a new TLAB. Objects that are too large or unsuitable for a TLAB may be allocated outside the TLAB.

This can be visualized simply as:

~~~text
Java thread
   |
   +-- TLAB has space ----------> allocate object in current TLAB
   |
   +-- TLAB needs refill -------> allocate new TLAB, then allocate object
   |
   +-- object unsuitable for TLAB ---> allocate outside TLAB
~~~

Most small objects are allocated quickly within the existing TLAB. Therefore, if events are only recorded when a new TLAB is allocated or when an object is placed outside a TLAB, the recording will not have an event corresponding to every object on the heap.

This is the basis for properly understanding JFR's three allocation events.

## 3. ObjectAllocationSample: Allocation Sampling

JDK 16 added the **jdk.ObjectAllocationSample** event to JFR. This event is designed for low-overhead allocation profiling, suited for routine monitoring or identifying allocation trends in a workload.

The event has the following main fields:

| Field | Meaning |
| --- | --- |
| **objectClass** | Class of the sampled object |
| **weight** | Relative weight of the sample, in bytes |
| **thread** | Thread performing the allocation |
| **stackTrace** | Call stack where the sample was recorded |

### Understanding weight properly

**weight** is not the exact size of the sampled object. It is a weight representing the amount of allocation corresponding to the sample. When aggregating weight across many events by class, thread, or stack trace, the result yields a statistical estimate of allocation pressure.

Illustrative example:

| Class | Total weight in recording |
| --- | ---: |
| **byte[]** | 720 MB |
| **String** | 480 MB |
| **OrderDto** | 160 MB |

This table suggests that **byte[]** is an allocation group worth investigating. It does not mean the recording captured every individual byte array object totaling exactly 720 MB. Use weight to rank and locate call sites, then cross-check against GC, latency, and the actual workload.

### Sampling does not record every object

JFR rate-limits sample events to control overhead. A recording may contain very few events compared to the number of objects the application actually creates. Samples are aggregated by weight to reflect allocation pressure; do not treat the raw event count as the total number of objects.

The JDK 16 documentation notes that this event is enabled in both the **default** and **profile** configurations, with maximum limits at release time of 150 and 300 events per second, respectively. Current JDK configurations may vary by version and distribution; check the JFC file in use before relying on a specific number.

## 4. Two TLAB Events That Record Specific Allocation Cases

JFR also has two more detailed allocation events. They still exist in modern JDKs, but because they incur higher overhead, they are not enabled by default in the standard JDK 16 configurations.

### jdk.ObjectAllocationInNewTLAB

This event is emitted when an allocation triggers the allocation or refill of a TLAB. It records:

- **objectClass:** class of the object that triggered the refill.
- **allocationSize:** size of that object.
- **tlabSize:** size of the newly allocated TLAB.
- **thread** and **stackTrace:** thread and call stack at the allocation site.

Key point: the event describes the object that forced the JVM to refill a TLAB. It does not record every small object allocated afterward in that new TLAB. Objects allocated quickly inside an existing TLAB do not produce individual **ObjectAllocationInNewTLAB** events.

### jdk.ObjectAllocationOutsideTLAB

This event is emitted when an object is allocated outside a TLAB. It records:

- **objectClass:** class of the object.
- **allocationSize:** size of the object.
- **thread** and **stackTrace:** thread and call stack at the allocation site.

For the outside-TLAB allocation path, an event can be recorded for each object in this category. However, it does not include normal objects allocated within an existing TLAB.

### Comparing the three events

| Characteristic | ObjectAllocationSample | ObjectAllocationInNewTLAB | ObjectAllocationOutsideTLAB |
| --- | --- | --- | --- |
| Collection method | Sampling | Event when a TLAB is allocated/refilled | Event for allocations outside a TLAB |
| Scope | Samples representing allocation pressure | Object triggering a new TLAB | Object allocated outside a TLAB |
| Size | **weight** is sample weight | **allocationSize** and **tlabSize** | **allocationSize** |
| Stack trace | Can be collected | Can be collected | Can be collected |
| Overhead | Lower | Higher | Higher |
| Best suited for | Routine profiling, finding hot spots | Detailed investigation of TLAB refills | Investigating objects allocated outside TLABs |

Therefore, the two TLAB events should not be called a mode that records every heap allocation. Combining them still does not form a complete trace of all objects: normal allocations inside an existing TLAB still have no individual events.

## 5. How Did JDK 16 Change Which Allocation Events Are Enabled?

According to the JDK 16 Release Notes:

- **jdk.ObjectAllocationSample** was introduced and enabled in both **default** and **profile**.
- **jdk.ObjectAllocationInNewTLAB** and **jdk.ObjectAllocationOutsideTLAB** incur higher overhead.
- Both TLAB events were disabled in both standard configurations to reduce overhead.

This is why profiling should start with **ObjectAllocationSample**. When sampling points to a suspicious allocation group that lacks enough detail for investigation, you can enable the TLAB events in a short, targeted recording.

The **default.jfc** and **profile.jfc** files are template configurations bundled with the JDK. **default.jfc** targets continuous recording with low overhead; **profile.jfc** collects more data and can have a larger performance impact. Inspect the configuration of the exact JDK you are running, as event rates and settings can differ by version.

## 6. When Should You Choose Sampling vs. Enabling TLAB Events?

| Scenario | Collection approach to start with |
| --- | --- |
| Want to know which classes and call sites create many objects in a real workload | **ObjectAllocationSample** |
| Need routine profiling in a production environment | **default.jfc** with default sampling |
| Short investigation of an already identified allocation hot spot | **profile.jfc**, then consider enabling TLAB events |
| Suspect large objects are being allocated outside TLABs | Enable **ObjectAllocationOutsideTLAB** in a short recording |
| Want to see which allocations cause TLAB refills | Enable **ObjectAllocationInNewTLAB** in a short recording |
| Want to count every single object on the heap accurately | The JFR events above do not provide a full trace; specialized instrumentation and overhead evaluation are needed |

Do not enable TLAB events simply because you want more events. A recording with more events does not automatically mean more useful data. Define the question you need to answer first, then select just enough events.

## 7. Creating a JFR Configuration to Enable TLAB Events

On modern JDKs, you can use **jfr configure** to create a custom configuration file based on **profile.jfc**. For example, to enable both TLAB events:

~~~bash
jfr configure --input "/path/to/jdk/lib/jfr/profile.jfc" --output allocation-detail.jfc jdk.ObjectAllocationInNewTLAB#enabled=true jdk.ObjectAllocationOutsideTLAB#enabled=true
~~~

Replace **/path/to/jdk** with the path to the JDK in use. The command creates **allocation-detail.jfc**, keeping the profile configuration as the base and enabling the two selected events. Do not edit the default configuration files directly in the JDK directory; create a separate file so changes are easy to control.

Launch the application with the new configuration:

~~~bash
java -XX:StartFlightRecording=filename=allocation-detail.jfr,settings=allocation-detail.jfc,duration=60s -jar app.jar
~~~

This example captures a 60-second recording. Choose a duration long enough to cover the workload under investigation and avoid keeping the detailed configuration active longer than necessary.

If the application is already running, you can use **jcmd** to start the recording:

~~~bash
jcmd <pid> JFR.start name=AllocationDetail settings=allocation-detail.jfc duration=60s filename=allocation-detail.jfr
~~~

Replace **<pid>** with the process ID of the JVM to inspect. The command must be run on the same machine under an account with appropriate attach permissions for the JVM process.

## 8. Reading and Comparing Data in a Recording

Start with a recording overview:

~~~bash
jfr summary allocation-detail.jfr
~~~

Print the TLAB allocation events:

~~~bash
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB --stack-depth 20 allocation-detail.jfr
~~~

When reading the results, pay attention to:

- **ObjectAllocationInNewTLAB:** inspect the class and stack trace of the object triggering the refill; distinguish **allocationSize** from **tlabSize**.
- **ObjectAllocationOutsideTLAB:** inspect the class, size, and call site of objects allocated outside a TLAB.
- **ObjectAllocationSample:** inspect total weight by class, thread, and stack trace to find allocation groups with high pressure.
- **Thread:** identify whether allocations come from request handlers, workers, schedulers, or background tasks.
- **Stack trace:** trace back to the method creating the object, then inspect the code to see if temporary object creation or repeated data copying can be avoided.

You can open the **.jfr** file in JDK Mission Control (JMC) to filter events, group by class, and view stack traces visually. When comparing two recordings, use the same workload, configuration, duration, and run conditions so the results are meaningful.

## 9. Example of How to Interpret the Data

Suppose a sampling recording shows **byte[]** has large weight, concentrated in the stack trace of a file-reading method. This is a sign to inspect how buffers are allocated.

Next, enable TLAB events in a short recording and notice many **ObjectAllocationOutsideTLAB** events coming from an image-processing method. That method may be creating large arrays that exceed normal TLAB allocation capacity. Inspect the buffer sizes, creation frequency, and whether buffers can be reused over an appropriate lifecycle.

If **ObjectAllocationInNewTLAB** events appear frequently, inspect which objects trigger refills and their corresponding stack traces. Do not add **tlabSize** to total object allocation: it is the size of the new allocation buffer, not the size of the object.

After modifying the code, record JFR again under the same workload and compare:

1. Total **ObjectAllocationSample** weight by class and call site.
2. Count and allocation sizes in the enabled TLAB events.
3. GC rate and time spent in GC.
4. Application throughput and latency.

Do not conclude a change is good solely because the event count dropped. Look at allocation pressure, GC, and end-to-end performance together.

## 10. Limitations and Notes When High Accuracy Is Required

- **Sampling is an estimate:** do not use sample event counts to count objects or treat weight as the exact size of an object.
- **InNewTLAB does not record every object in a TLAB:** it reflects allocations that trigger a new TLAB.
- **OutsideTLAB only reflects allocations outside a TLAB:** objects allocated within an existing TLAB do not appear in this event.
- **Detailed events incur higher overhead:** enable them only for the required duration and scope; measure impact on a representative workload.
- **JFR is not a counter for every allocation:** if per-object tracing is required, bytecode-level instrumentation or a specialized profiling solution is needed. Verify coverage and measure overhead before using in production.
- **Allocation does not equal a memory leak:** to find objects retained long-term, also inspect the live set, GC roots, heap dumps, or the **jdk.OldObjectSample** event.
- **Configurations depend on version:** inspect the JFC files and metadata of the exact JDK rather than assuming all distributions share the same settings.

## 11. Conclusion

**jdk.ObjectAllocationSample** is well-suited for finding trends and allocation hot spots with low overhead. The two events **jdk.ObjectAllocationInNewTLAB** and **jdk.ObjectAllocationOutsideTLAB** provide more detailed information for TLAB refills and outside-TLAB allocations, but they do not record every object allocated on the heap.

In modern Java, start with sampling, use TLAB events in short recordings when additional evidence is needed, and then analyze class, weight, size, and stack trace. Choose the collection level based on the question you need to answer, verify overhead, and confirm results with an equivalent workload after optimizing.

## References

- [Consolidated JDK 16 Release Notes — New jdk.ObjectAllocationSample Event](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [Troubleshoot Performance Issues Using Flight Recorder — Java SE 16](https://docs.oracle.com/en/java/javase/16/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Flight Recorder Configurations — Java SE 27](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [The jfr Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
- [JFR Event Metadata — OpenJDK](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/jfr/metadata/metadata.xml)
- [HotSpot Allocation Implementation — OpenJDK](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shared/memAllocator.cpp)
