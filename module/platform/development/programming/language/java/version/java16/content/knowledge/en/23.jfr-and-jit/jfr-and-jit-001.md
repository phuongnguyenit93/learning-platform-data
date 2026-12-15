# The jdk.ObjectAllocationSample Event Added in Java 16

JDK 16 added the **jdk.ObjectAllocationSample** event to Java Flight Recorder (JFR), helping monitor object allocation activity with low overhead. This event records a sample of allocated objects, the object's class, stack trace, and sample weight (**weight**). By aggregating the weights of multiple samples by class, thread, or stack trace, developers can estimate which areas are generating significant memory allocation pressure.

This event remains useful in modern Java. It is enabled in standard JFR configurations, including **default** and **profile**. This lesson focuses on how to capture recordings, read the data, and use the results to locate high object allocation sources in an application.

## 1. Why Did JDK 16 Add ObjectAllocationSample?

Java applications continuously create objects during request processing, data transformation, string building, collection creation, and business task execution. Many objects are short-lived and reclaimed by the garbage collector. Each allocation may be inexpensive, but if the allocation rate is too high, the application can create extra pressure on the garbage collector, increase young-generation collection frequency, and impact latency.

Before JDK 16, JFR had events such as **jdk.ObjectAllocationInNewTLAB** and **jdk.ObjectAllocationOutsideTLAB** to describe certain allocation activities related to Thread Local Allocation Buffers (TLAB). These events provide allocation details but incur higher overhead.

JDK 16 added **jdk.ObjectAllocationSample** to support sampled allocation profiling with lower overhead. According to the JDK 16 Release Notes:

- The event is enabled in the **default** and **profile** configurations.
- At the time of introduction, the maximum limit was 150 events per second in **default** and 300 events per second in **profile**.
- The older TLAB events have higher overhead and were disabled in both standard configurations to reduce overhead.

Current JFR configurations maintain this approach: **default.jfc** is used for continuous recording with a low level of detail, and **profile.jfc** collects more data over a short period. Therefore, when investigating allocations, start with this sampling event and choose the configuration suited to your recording goal.

## 2. What Information Does ObjectAllocationSample Record?

**jdk.ObjectAllocationSample** belongs to the **Java Application** category. The event contains the following key information:

| Field | Meaning |
| --- | --- |
| **objectClass** | Class of the sampled object |
| **weight** | Weight of the sample, expressed in bytes |
| **thread** | Thread performing the allocation |
| **stackTrace** | Call stack at the point where the allocation was recorded |

The **weight** field is important to interpret correctly. It is not simply the exact size of the sampled object, nor is it the number of bytes of a single **new** call. It is the relative weight of the sample. When summing the weights of multiple samples by a class, thread, or stack trace, the result produces a statistically meaningful estimate of allocation pressure.

Illustrative example:

| Sample | Class | Weight |
| --- | --- | ---: |
| 1 | **byte[]** | 320 KB |
| 2 | **String** | 480 KB |
| 3 | **byte[]** | 400 KB |
| 4 | **OrderDto** | 160 KB |

When aggregated, **byte[]** has a total weight of 720 KB, while **String** has 480 KB. This suggests that byte array allocation accounts for a notable share during the observed recording period. The numbers above are illustrative examples to demonstrate how to read the data; they are not figures from an actual recording.

Do not interpret an event with a weight of 320 KB as a single **byte[]** object of size 320 KB. A single sample may represent a larger amount of allocation than the sampled object itself. View weight across groups of samples and over the observation period.

## 3. Distinguishing Allocation Sampling from Recording Every Object

**ObjectAllocationSample** is a sampling event. It does not record an event for every allocated object. JFR limits event frequency to keep overhead low; consequently, a recording may contain far fewer events than the number of objects the application actually creates.

They can be distinguished as follows:

| Characteristic | ObjectAllocationSample | Detailed TLAB-style allocation events |
| --- | --- | --- |
| Purpose | Estimate allocation pressure via sampling | Record details of specific allocation activities |
| Event count | A subset of samples, rate-limited | Can generate many more events |
| Key information | Class, weight, thread, stack trace | Class, allocation size, and TLAB info depending on the event |
| Overhead | Lower, suitable for routine profiling | Higher, requires consideration before enabling |
| Usage | Find classes and call sites with high allocation pressure | Detailed investigation when there is a specific reason |

Sampling does not tell you the exact total number of objects created. It helps identify trends and locations worth investigating. Sparse samples or overly short recordings may not represent the workload; record over a sufficiently long period and run a workload close to production.

It is also necessary to distinguish **allocation pressure** from a **memory leak**:

- High allocation pressure means the application creates objects at a high rate or volume.
- A memory leak is a condition where objects that are no longer needed remain referenced, preventing memory from being reclaimed as intended.

An application can create many temporary objects without leaking. Conversely, a small number of objects retained long-term can also cause a leak. **ObjectAllocationSample** primarily helps locate where objects are created; when a leak is suspected, you also need to inspect data on long-lived objects, GC roots, or heap dumps.

## 4. Capturing a JFR Recording to Monitor Allocations

JFR is built into the JVM. You can start a recording when launching the application or attach to a running JVM.

### Capturing a recording at application startup

Use the **-XX:StartFlightRecording** option:

~~~bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=profile,duration=2m -jar app.jar
~~~

In this example:

- **filename=allocation.jfr** sets the recording file name.
- **settings=profile** uses the configuration that collects more data for profiling.
- **duration=2m** limits the recording to two minutes.

When the recording finishes, JFR writes the data to **allocation.jfr**. The **profile** configuration is suitable for a short investigation session; it can incur higher overhead than the **default** configuration.

If you need continuous recording in a production environment, consider **settings=default**. This configuration is designed for continuous recording with low overhead. Do not use the profile configuration for extended periods by default without evaluating its impact on the application.

### Capturing a recording on a running JVM

You can use **jcmd** to start a recording without restarting the application:

~~~bash
jcmd <pid> JFR.start name=AllocationProfile settings=profile duration=2m filename=allocation.jfr
~~~

Replace **<pid>** with the process ID of the JVM to inspect. You can view running recordings:

~~~bash
jcmd <pid> JFR.check
~~~

If you need to control recordings using separate commands, JFR provides **JFR.start**, **JFR.check**, **JFR.dump**, and **JFR.stop**. Check the help for the exact JDK being run using **jcmd <pid> help JFR.start** or **jcmd <pid> help JFR.dump**, because detailed options and syntax may vary by version.

Controlling recordings with **jcmd** requires appropriate access permissions to the JVM process. In container or production environments, also ensure the diagnostic tool can see the target process and has permission to attach.

## 5. Reading a Recording with the jfr Tool

Once you have **allocation.jfr**, use the **jfr** command included with the JDK to inspect the information.

### Viewing a recording overview

~~~bash
jfr summary allocation.jfr
~~~

This command displays event counts, recording duration, and overview statistics. Before analyzing deeply, check whether the file contains data and whether the recording duration is sufficient to represent the workload.

### Printing only ObjectAllocationSample

~~~bash
jfr print --events jdk.ObjectAllocationSample --stack-depth 20 allocation.jfr
~~~

Where:

- **--events jdk.ObjectAllocationSample** filters to the exact event you want to inspect.
- **--stack-depth 20** requests displaying up to 20 stack trace frames.

The output lets you inspect the sampled class, weight, thread, and call stack location. The default stack trace depth of **jfr print** may be limited; increase the depth when you need to find upper callers, though this also makes the output longer.

### Inspecting event metadata

~~~bash
jfr metadata --events jdk.ObjectAllocationSample allocation.jfr
~~~

This command shows which fields the event has in the recording. This is useful when analyzing files generated by a different JDK or when event metadata changes between versions.

### Analyzing with JDK Mission Control

JDK Mission Control (JMC) opens **.jfr** files and presents data through tables, charts, and analysis groups. When investigating allocations, open the sections related to Memory or allocation sites, then examine:

- Which classes have a large total weight.
- Which stack traces repeat frequently and have high weight.
- Which threads generate the most allocations.
- At what points in the recording allocations spike.
- Whether the call sites correlate with GC activity or application latency.

JMC makes filtering and grouping data more convenient than reading all events in text form. Use a JMC version that supports the **jdk.ObjectAllocationSample** event and is compatible with the JDK recording being analyzed.

## 6. Workflow for Finding High Object Allocation Sources

You can follow this sequence:

1. **Generate a representative workload:** select the processing flow, endpoint, or task showing signs of heavy object creation.
2. **Capture a recording:** start JFR with **profile** for a short period sufficient to cover the workload.
3. **Verify the data:** run **jfr summary** to inspect the recording and filter events with **jfr print**.
4. **Rank classes:** sum weight by **objectClass** to identify object groups with high allocation pressure.
5. **Find call sites:** inspect stack traces of high-weight, recurring samples to identify the methods creating objects.
6. **Correlate thread and time:** determine whether allocations come from workers, request handlers, schedulers, or background tasks.
7. **Inspect the code:** check for repeated data conversions, temporary string creation, unnecessary boxing, collection copying, or buffer allocations inside loops.
8. **Make targeted changes:** optimize only locations with evidence from the recording; avoid adding object pools or caches without justification.
9. **Record again:** run the same workload and compare weight by class/call site, GC rate, and latency before and after the change.

For example, if the recording shows **byte[]** has high weight and stack traces frequently pass through a file-reading method, check whether that method allocates a new buffer on every read or converts data multiple times. If **String** appears with high weight in a formatter's stack trace, check whether string concatenation or normalization is repeated inside a loop.

Do not optimize solely because a class appears in many samples. A class may be allocated heavily yet still be necessary and not a bottleneck. Cross-check against throughput, latency, GC, and business goals.

## 7. Adjusting Allocation Sampling Configuration

JFR provides two built-in configurations:

| Configuration | Goal | AllocationSample in current JDK configs |
| --- | --- | --- |
| **default.jfc** | Continuous recording, low overhead | Enabled, capped at around 150 events/second |
| **profile.jfc** | Short profiling, more data | Enabled, capped at around 300 events/second |

The rates of 150 and 300 events/second are rate limits in the standard configurations, not the number of objects created per second, nor a fixed rate that the application is guaranteed to reach.

If you need to customize events, modern JDKs provide the **jfr configure** command to create a new configuration file. For example:

~~~bash
jfr configure --input profile.jfc --output allocation.jfc jdk.ObjectAllocationSample#enabled=true jdk.ObjectAllocationSample#stackTrace=true
~~~

Then use **allocation.jfc** when starting the recording:

~~~bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=allocation.jfc,duration=2m -jar app.jar
~~~

Create a custom configuration from an existing template rather than editing **default.jfc** or **profile.jfc** directly inside the JDK directory. When changing throttling or enabling additional detailed allocation events, measure overhead on a representative workload and only increase collection levels when the extra information is genuinely needed.

## 8. Limitations to Keep in Mind When Reading Results

- **Weight is a statistical weight:** it is not the exact size of the sampled object or the exact byte count of each individual allocation.
- **The event does not record every allocation:** do not use the event count to count total objects.
- **Short recordings may lack representativeness:** rare call sites or workloads absent during the recording window will not be fully represented.
- **Stack traces must be enabled:** if stack traces are not collected, tracing back to call sites will be limited.
- **Sampling has overhead:** JFR is designed for low overhead, which does not mean zero. The profile configuration and enabling extra events can increase cost.
- **Allocation does not equal a leak:** this event shows where objects are created; other tools and data are needed to determine whether objects are retained too long.
- **Comparisons require identical conditions:** use equivalent workload, duration, JFR configuration, and environment when evaluating before and after optimization.

JFR results are runtime observational data. Combine them with GC metrics, heap usage, latency, and throughput to understand actual impact rather than looking at a single event in isolation.

## 9. Conclusion

**jdk.ObjectAllocationSample** was added in Java 16 to support allocation profiling with low overhead. The event records the class of the sampled object, the **weight**, thread, and stack trace. Aggregating weight by class or call site helps identify areas creating many objects and causing allocation pressure.

In modern Java, use **default.jfc** for continuous recordings and **profile.jfc** for short profiling sessions. Use **jcmd** or **-XX:StartFlightRecording** to capture data, then analyze with **jfr** or JDK Mission Control. Read weight as a statistical estimate, find high-impact call sites, and re-measure under an equivalent workload after optimizing.

## References

- [JDK 16 Release Notes — New jdk.ObjectAllocationSample Event Enabled by Default](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [JDK 27 Diagnostic Tools — Flight Recorder](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [JDK 27 Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [The jfr Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [OpenJDK JFR Event Metadata — ObjectAllocationSample](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/jfr/metadata/metadata.xml)
