# Enabling UseCompactObjectHeaders and Verifying Actual JVM Configuration

## 1. Objectives and Version Context

This lesson belongs to the **Compact Object Headers** chapter of the **JAVA_VERSION_JAVA25** module. Java 25 introduces Compact Object Headers via **JEP 519**: HotSpot can shrink each object's header from 96 or 128 bits down to 64 bits on 64-bit architectures. This reduces the heap required for workloads with many small objects, potentially improving locality and lowering memory pressure.

The exact point to grasp is the default state:

- **JDK 24:** Compact Object Headers was still an experimental feature under JEP 450.
- **JDK 25:** JEP 519 makes the feature a product option. It can be enabled with `-XX:+UseCompactObjectHeaders`, yet **remains disabled by default**. `-XX:+UnlockExperimentalVMOptions` is not needed.
- **JDK 27:** JEP 534 enables Compact Object Headers by default. If compatibility investigation is needed, JDK 27 still allows disabling it with `-XX:-UseCompactObjectHeaders`, though that path is scheduled for deprecation and future removal.

This lesson focuses on configuring and verifying on **JDK 25**, while explicitly noting JDK 27 differences to prevent carrying default assumptions across versions. This is a **HotSpot JVM** option, not a Java API that a program can invoke.

After this lesson, you will be able to:

1. Explain what compact object headers change on the heap.
2. Enable or disable `UseCompactObjectHeaders` using the appropriate JVM option for JDK 25.
3. Distinguish default values from values set on the command line.
4. Verify the actual value of a running JVM using `PrintFlagsFinal` and `jcmd`.
5. Detect cases where you inspected the wrong Java executable, container, or service process.
6. Identify the 64-bit architecture requirement and class-count limit.
7. Evaluate impacts on memory footprint, GC, latency, and throughput using a controlled workload.
8. Avoid experimental/deprecated flags from older guides.

## 2. Object Headers and Benefits of a Compact Layout

### 2.1. What Does an Object Header Contain?

Every object managed by HotSpot has internal metadata at the start of its memory region. The header holds information the JVM needs to manage the object, such as:

- Class identification information.
- Lock/monitor state.
- Identity hash code once generated.
- Metadata for the garbage collector, such as object age or forwarding state.

Normal Java code operates through references and object APIs. Programs must not rely on a specific byte layout of the header; that layout is a JVM implementation detail.

### 2.2. What Do Compact Object Headers Change?

According to the Oracle JDK 25 Garbage Collection Tuning Guide, traditional headers are 96 or 128 bits; when compact headers are enabled, the size is reduced to 64 bits on 64-bit architectures.

| Layout | Header Size | Meaning |
| --- | ---: | --- |
| Traditional header with compressed class pointer | 96 bits (12 bytes) | Header contains object metadata and compressed class pointer |
| Traditional header without compressed class pointer | 128 bits (16 bytes) | Header occupies more bytes |
| Compact Object Header | 64 bits (8 bytes) | Metadata is encoded inside a compact header |

Oracle notes an average heap footprint reduction of about **4 bytes per object**. Actual savings depend on object count, object types, alignment, field layouts, and workload characteristics. Do not multiply the object count by 4 bytes as a guarantee that RSS or heap usage will drop by that exact amount.

### 2.3. Which Workloads Can Benefit?

Benefits are often meaningful for applications retaining many small objects:

- Maps, Sets, and collection structures with large entry counts.
- Object graphs in domain models.
- In-heap caches holding many value objects.
- Syntax trees, metadata, or graph-representation structures.
- Message/event payloads deserialized into many objects.
- Applications that allocate and retain many small objects for long periods.

If an application primarily retains a few large primitive arrays, byte buffers, direct memory, or off-heap data, object headers may represent only a small fraction of total footprint. In such cases, improvement may be negligible.

**Compact Object Headers is not a new garbage collector.** It is an object layout change in HotSpot. Choosing G1, ZGC, or another collector remains a separate decision driven by application pause time, throughput, and memory requirements.

## 3. Flag Status by JDK Version

### 3.1. Version Table

| JDK | Compact Object Headers Status | Configuration |
| --- | --- | --- |
| 24 | Experimental (JEP 450) | Experimental enablement belongs to the old version; do not use as guidance for JDK 25 |
| 25 | Product option (JEP 519), disabled by default | Enable with `-XX:+UseCompactObjectHeaders` |
| 27 | Enabled by default (JEP 534) | No enable flag needed; `-XX:-UseCompactObjectHeaders` can disable during transition |

### 3.2. JDK 25: Product Option, Yet Disabled by Default

JEP 519 changes the flag status from experimental to product option. That means JDK 25 users can enable it directly:

~~~bash
java -XX:+UseCompactObjectHeaders -jar app.jar
~~~

No need to add:

~~~text
-XX:+UnlockExperimentalVMOptions
~~~

The `-XX:+UseCompactObjectHeaders` option **does not turn on automatically just because the JVM is Java 25**. Oracle JDK 25 explicitly documents its default as `disabled`. Therefore, if you want the compact layout on JDK 25, set the flag in the startup configuration of the actual JVM process.

You can explicitly disable it in a test run with:

~~~bash
java -XX:-UseCompactObjectHeaders -jar app.jar
~~~

On JDK 25, this command helps establish a traditional baseline for comparison. In production, keep it disabled only if measurements and compatibility requirements show it is necessary.

### 3.3. Current Update: JDK 27 Changed the Default

JEP 534 in JDK 27 enables Compact Object Headers by default. This matters when applications upgrade from JDK 25 to JDK 27:

- JDK 25 without an explicit flag defaults to `false`.
- JDK 27 without an explicit flag defaults to `true`.
- A leftover JVM argument `-XX:-UseCompactObjectHeaders` can force JDK 27 to continue using the old layout even though the new release enables it by default.

When upgrading JDK versions, audit JVM options in Dockerfiles, Helm charts, systemd services, startup scripts, and environment variables. Do not assume a process uses the same layout simply because source code and application binaries are unchanged.

## 4. Enabling Compact Object Headers on JDK 25

### 4.1. Running a JAR Application

Basic command:

~~~bash
java -XX:+UseCompactObjectHeaders -jar app.jar
~~~

It can be combined with other JVM options:

~~~bash
java -Xms1g -Xmx2g -XX:+UseCompactObjectHeaders -jar app.jar
~~~

JVM options must precede `-jar` and the JAR filename. Arguments after the JAR filename are passed to the application, not interpreted as JVM options.

### 4.2. Running a Main Class with Classpath

~~~bash
java -XX:+UseCompactObjectHeaders -cp "app.jar:lib/*" com.acme.Application
~~~

The example above uses the Linux/macOS `:` separator. On Windows, classpaths use `;`:

~~~powershell
java -XX:+UseCompactObjectHeaders -cp "app.jar;lib/*" com.acme.Application
~~~

Keep the classpath and JVM options matching your real application configuration. A simple test command without the same agents, container, or service wrapper may not reflect the production process configuration.

### 4.3. Docker and Containers

You can pass the flag in `ENTRYPOINT`:

~~~dockerfile
ENTRYPOINT ["java", "-XX:+UseCompactObjectHeaders", "-jar", "/app/app.jar"]
~~~

Or pass it through a JVM options environment variable supported by the image/entrypoint. For instance, some images use `JAVA_TOOL_OPTIONS`:

~~~dockerfile
ENV JAVA_TOOL_OPTIONS="-XX:+UseCompactObjectHeaders"
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Do not assume every image uses the same environment variable mechanism. Inspect the image's entrypoint and startup logs, and verify on the running process. `JAVA_TOOL_OPTIONS` may be applied implicitly by the runtime/container, so verify actual effective values rather than only reading the Dockerfile.

### 4.4. Do Not Mix JDK 24 Flags into JDK 25 Configs

Some older JDK 24 guides include the flag pair:

~~~text
-XX:+UnlockExperimentalVMOptions
-XX:+UseCompactObjectHeaders
~~~

Starting in JDK 25, `UseCompactObjectHeaders` is a product option. The new configuration only needs:

~~~text
-XX:+UseCompactObjectHeaders
~~~

Keeping `UnlockExperimentalVMOptions` in scripts solely to enable compact headers is no longer necessary. Avoid copying commands verbatim from old preview/experimental docs.

## 5. Verifying Flags Before Launching the Application

### 5.1. Check the JDK and Architecture in Use

First verify the `java` binary in the terminal:

~~~bash
java -version
java -XshowSettings:properties -version
~~~

Under properties, inspect:

- `java.version`: Java runtime version.
- `java.vendor`: runtime vendor.
- `os.arch`: operating system architecture.
- `sun.arch.data.model`: JVM data width if displayed by the runtime.

HotSpot Compact Object Headers require a 64-bit JVM. Do not check only the `javac` compiler version; the process running the application might use a different JDK/JRE.

### 5.2. Using PrintFlagsFinal to Inspect Flag Values

Launch a test JVM with the flag enabled and print all final flags:

~~~bash
java -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version
~~~

Look for the line:

~~~text
bool UseCompactObjectHeaders = true {product} {command line}
~~~

This output shows the JVM recognized the flag and the final value is `true`; `{command line}` indicates the value came from startup arguments.

To see the JDK 25 default in a fresh JVM without passing the flag:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

The corresponding line typically looks like:

~~~text
bool UseCompactObjectHeaders = false {product} {default}
~~~

Both commands spawn a new JVM to inspect. They do not read the state of an already running service process.

On Linux/macOS, you can filter the line of interest:

~~~bash
java -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
~~~

On PowerShell:

~~~powershell
java -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String UseCompactObjectHeaders
~~~

### 5.3. Distinguishing Value and Configuration Origin

Example:

~~~text
bool UseCompactObjectHeaders = true {product} {command line}
~~~

Read this as follows:

- `bool`: boolean flag type.
- `UseCompactObjectHeaders`: flag name.
- `true`: effective value in the inspected JVM.
- `{product}`: flag belongs to the product option category.
- `{command line}`: value was set via startup arguments.

If you see:

~~~text
bool UseCompactObjectHeaders = false {product} {default}
~~~

then the inspected JVM did not receive the enable flag and is using JDK 25's disabled default.

If the output does not show the expected value, check the Java binary, JVM options, and launcher before modifying application code.

## 6. Verifying Configuration of a Running JVM Process

This is the most critical step when an application is launched via a service manager, container, Kubernetes, IDE, or wrapper script.

### 6.1. Find the Right Process

~~~bash
jcmd -l
~~~

This lists JVM processes that the current user can attach to. Identify the PID of the target application, avoiding build tools, sidecars, or unrelated JVMs.

### 6.2. Inspect Current Flags with jcmd

~~~bash
jcmd <pid> VM.flags -all
~~~

Find the `UseCompactObjectHeaders` line. For example:

~~~text
bool UseCompactObjectHeaders = true {product} {command line}
~~~

On Windows PowerShell:

~~~powershell
jcmd <pid> VM.flags -all |
  Select-String UseCompactObjectHeaders
~~~

On Linux/macOS:

~~~bash
jcmd <pid> VM.flags -all | grep UseCompactObjectHeaders
~~~

`VM.flags` prints the flags and current values of the specified JVM process. The `-all` option prints all flags supported by the VM.

### 6.3. View the Actual Command Line

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.version
~~~

Use these together:

- `VM.command_line`: checks the command line used to launch the process.
- `VM.version`: confirms the HotSpot/JDK version of the process.
- `VM.flags -all`: checks current effective flag values.

`VM.command_line` reveals startup arguments, but does not replace checking effective values. `VM.flags -all` is the direct confirmation of which value a flag currently holds.

### 6.4. When jcmd Cannot Attach

If the process cannot be found or attached to:

1. Verify the PID belongs to the right JVM.
2. Run `jcmd` on the same machine/container host meeting runtime attach conditions.
3. Use a user with permissions matching the user running the JVM.
4. Use the JDK toolset matching the running JVM.
5. Check whether the process disabled the attach mechanism or runs in a restricted environment.

In containers, PID namespaces can make the PID visible from the host differ from the PID inside the container. Run `jcmd -l` inside the proper namespace or use observability tools suited to your deployment environment.

### 6.5. Object Layout Cannot Be Changed Mid-Run

`UseCompactObjectHeaders` determines object layout at JVM startup. You cannot safely change layout by editing environment variables or running a `jcmd` command after the application has started. Set the flag in startup options and perform a controlled process restart.

## 7. Limits to Check Before Enabling

### 7.1. 64-Bit JVM

Compact Object Headers is designed for 64-bit HotSpot. Verify the actual runtime architecture rather than inferring it from the host CPU if the application runs inside a container or a different image.

### 7.2. Class Count Limit

The Oracle JDK 25 GC Tuning Guide states that when Compact Object Headers is enabled, the JVM has a limit of approximately **4 million distinct loaded classes**. This is a very high ceiling for most applications, but requires attention in applications with large-scale dynamic plugins/classloaders.

If a system exhibits unusual class growth:

- Monitor class and classloader counts over time.
- Investigate classloader leaks.
- Inspect plugins or modules loaded repeatedly.
- Do not enable compact headers if real workloads might exceed this limit.

A system loading enormous numbers of classes usually needs classloader lifecycle investigation before treating object headers as the bottleneck.

### 7.3. Compressed Class Pointers and Deprecated Flags

JDK 25 deprecated `UseCompressedClassPointers`. Compressed class pointer mode is the default; this option is retained during the transition and removed in a later release.

Therefore:

- Do not add `-XX:+UseCompressedClassPointers` just to enable compact headers.
- Do not use `-XX:-UseCompressedClassPointers` to test an older layout.
- Do not write new guides based on disabling compressed class pointers.

JDK 27 removed the `UseCompressedClassPointers` option. Remove these legacy JVM arguments from scripts/containers when upgrading.

### 7.4. Native Agents and Tools Depending on Internal Layout

Normal Java applications require no source code changes to use Compact Object Headers. However, audit components that rely on HotSpot internals, such as:

- Native/JVMTI agents reading raw object memory directly.
- Debug/diagnostic tools assuming fixed header sizes.
- Libraries using internal APIs or hard-coded offsets instead of querying the JVM.
- Native code interpreting object references or object metadata directly.

These are not part of the Java platform contract. Use agent/library versions supporting the target JDK and test with the flag enabled in staging.

### 7.5. CDS and Startup

JDK 25 supplies corresponding CDS archives for compact object header configurations, including `classes_coh.jsa` and `classes_nocoops_coh.jsa`, to maintain comparable startup performance under this layout.

If an application uses a custom runtime image or self-built CDS archives, verify how the archives are generated and how the JVM is configured. Do not assume an archive produced by an older pipeline accurately covers every flag combination.

## 8. Evaluating Impact with Controlled Benchmarks

### 8.1. Do Not Draw Conclusions Solely from the Flag Being Enabled

A `true` value proves the JVM is using the requested configuration. It does not prove the application reduced heap usage or increased throughput by any fixed percentage.

Improvement depends on:

- Number of live objects on the heap.
- Object sizes and distribution.
- Alignment and field layouts.
- Ratio of short-lived objects to long-lived objects.
- GC, heap size, allocation rate, and workload.
- CPU cache locality and data access patterns.

### 8.2. Setting Up Two A/B Runs

Run the same artifact on the same JDK 25 build in the same environment.

**Baseline — traditional header:**

~~~bash
java -Xms2g -Xmx2g -XX:-UseCompactObjectHeaders -Xlog:gc*:file=gc-baseline.log:time,uptime,level,tags -jar app.jar
~~~

**Candidate — compact header:**

~~~bash
java -Xms2g -Xmx2g -XX:+UseCompactObjectHeaders -Xlog:gc*:file=gc-compact.log:time,uptime,level,tags -jar app.jar
~~~

Use `-XX:-UseCompactObjectHeaders` as the baseline only in JDK 25, where the default is already off. On JDK 27, compact headers are enabled by default; if creating a disabled baseline for investigation, document clearly that it is a control configuration and do not leave the disable flag behind in production.

Keep identical:

- JDK vendor, version/build.
- Artifact and dependencies.
- Heap size and GC.
- Remaining JVM options.
- Container memory/CPU limits.
- Dataset, traffic profile, and run duration.
- Warm-up and iteration counts.

### 8.3. Metrics to Compare

| Metric | Purpose | Interpretation |
| --- | --- | --- |
| Live set / heap used after equivalent GC cycles | Inspect live Java data volume | Compare under identical workload and checkpoints |
| Heap occupancy | Inspect heap utilization pressure | Never compare two runs with different heap sizes |
| GC frequency and pauses | Inspect indirect GC effects | Do not assume less heap always means shorter pauses |
| Allocation rate | Inspect object creation rate | May stay nearly unchanged even with smaller headers |
| Startup time | Inspect startup impact | Separate JVM startup from external service connections |
| Throughput and p95/p99 latency | Evaluate application KPIs | Repeat multiple times; avoid single-run conclusions |
| RSS / process memory | Inspect whole-process footprint | Do not equate RSS with Java heap |

Compact headers shrink objects on the Java heap. They do not directly shrink direct buffers, native allocations, thread stacks, metaspace, or code cache.

### 8.4. Observation Tools

Enable GC logging:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Use `jcmd` to inspect the histogram in test environments:

~~~bash
jcmd <pid> GC.class_histogram
~~~

A class histogram shows which classes retain many instances and heap bytes, though by itself it does not directly measure header bytes saved per object. The command can incur overhead depending on heap size and contents, so choose an appropriate time.

If you need to inspect the layout of a specific object, you can use Java Object Layout (JOL) in a separate diagnostic program run with the same JDK and JVM flags. JOL is an implementation-layout observation tool, not a standard API for applications to depend upon.

### 8.5. Example of Interpreting Results

Suppose the candidate reduces post-GC live heap while throughput stays unchanged:

- The application may benefit in heap capacity and deployment density.
- There is no evidence that CPU paths got faster.
- If GC pauses or tail latency did not change, do not claim performance improved solely from lower heap usage.

If throughput dips slightly while live heap is lower, perform more runs and inspect allocation, cache locality, GC, JIT, and environmental noise before deciding. A single measurement is insufficient to accept or reject the feature.

## 9. Diagnosing When the Flag Does Not Behave as Expected

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Unrecognized VM option 'UseCompactObjectHeaders'` | Runtime is not a compatible HotSpot JDK or version is too old | Check `java -version`, vendor, and actual binary |
| JVM states flag is LP64/64-bit only | Running a 32-bit JVM | Switch to a supported 64-bit runtime |
| `PrintFlagsFinal` shows `false` | Flag not passed, stripped by wrapper, or wrong JVM process | Inspect command line and `jcmd <pid> VM.flags -all` |
| Terminal shows `true`, service shows `false` | Terminal and service use different JDKs/options | Check PID, service config, container entrypoint, and `JAVA_TOOL_OPTIONS` |
| Production process misses change after editing env | Flags are read at JVM startup | Restart process via deployment procedure |
| Application errors with agent/native library when enabled | Component relies on internal layout or lacks compatibility | Upgrade agent/library and test in isolation |
| Negligible heap benefit | Workload is not object-dense or headers are a small fraction of heap | Measure live set and object counts before proceeding |
| Cannot enable due to high class count | Application approaches compact header class limit | Investigate classloaders, plugins, and class unloading |

### 9.1. Step-by-Step Troubleshooting Workflow

1. Run `java -version` and confirm 64-bit HotSpot JDK 25.
2. Run a test JVM with `-XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version`.
3. Launch the application with the exact flag.
4. Use `jcmd -l` to identify the PID.
5. Run `jcmd <pid> VM.version`, `VM.command_line`, and `VM.flags -all`.
6. Confirm `UseCompactObjectHeaders = true`.
7. Run the staging workload and collect GC logs.
8. Compare against the baseline with the flag disabled under identical conditions.
9. Check native/JVMTI agents and classloaders if errors or limits occur.
10. Promote the configuration to production only after verifying KPIs and compatibility.

## 10. Safe Rollout Checklist

### Before Making Changes

- [ ] Confirm the process's JDK vendor/version/build.
- [ ] Confirm a 64-bit JVM.
- [ ] Check classloaders and loaded class count if the application is specialized.
- [ ] Inventory Java agents, native/JVMTI agents, and instrumentation tools.
- [ ] Establish baseline heap, GC, latency, and throughput.

### When Enabling on JDK 25

- [ ] Add `-XX:+UseCompactObjectHeaders` before `-jar` or the main class.
- [ ] Do not add `-XX:+UnlockExperimentalVMOptions`.
- [ ] Do not add the deprecated `UseCompressedClassPointers`.
- [ ] Restart the JVM to apply the new layout.
- [ ] Verify using `jcmd <pid> VM.flags -all`.

### After Enabling

- [ ] Run smoke tests and regression tests.
- [ ] Test code paths using native/JVMTI agents.
- [ ] Measure live heap, GC, throughput, and latency.
- [ ] Compare against the baseline under identical conditions.
- [ ] Record the JDK build and JVM arguments in deployment metadata.
- [ ] Re-check defaults when upgrading to JDK 27 or later.

## 11. Comprehensive Practice Exercise

**Scenario:** a Java 25 service keeps many small objects in caches and domain models. Operations wants to reduce heap usage, but needs to verify the actual JVM uses compact headers.

### Part A — Verify Baseline

1. Run `java -version`.
2. Check `os.arch` and `sun.arch.data.model`.
3. Run `java -XX:+PrintFlagsFinal -version`.
4. Record the value of `UseCompactObjectHeaders`.
5. Start the service without the flag enabled and verify the process with `jcmd`.

**Pass** when you distinguish the JDK 25 default from the service process configuration.

### Part B — Enable the Flag

1. Add `-XX:+UseCompactObjectHeaders` to the startup command.
2. Restart the service.
3. Use `jcmd -l` to find the PID.
4. Run `jcmd <pid> VM.flags -all`.
5. Run `jcmd <pid> VM.command_line`.
6. Confirm the flag value is `true`.

**Pass** when you provide evidence from the actual JVM process rather than a standalone `java -version` command.

### Part C — Measure Impact

1. Run baseline with `-XX:-UseCompactObjectHeaders`.
2. Run candidate with `-XX:+UseCompactObjectHeaders`.
3. Keep heap, GC, artifact, dataset, and traffic identical.
4. Collect GC logs, live heap, and latency.
5. Compare across multiple runs.
6. Document benefits, limits, and risks.

**Pass** when conclusions rest on measured data without assuming heap decreases by 4 bytes multiplied across every object.

### Part D — Evaluate JDK Upgrade

1. Run the same application on JDK 25.
2. Inspect default flags and startup options.
3. When upgrading to JDK 27, verify JEP 534 and the new default value.
4. Search for leftover `-XX:-UseCompactObjectHeaders` flags in scripts.
5. Document the desired post-upgrade configuration.

**Pass** when you explain why JDK 25 requires explicit enablement whereas JDK 27 enables it by default.

## 12. Self-Assessment Questions

1. Which JEP made Compact Object Headers a product option in JDK 25?
2. Does JDK 25 enable or disable `UseCompactObjectHeaders` by default?
3. Why does JDK 25 not require `-XX:+UnlockExperimentalVMOptions`?
4. How many bits does a traditional object header occupy, and how many bits remain in a compact header?
5. Why does an average 4-byte/object reduction not mean RSS drops by that exact multiple?
6. Which workloads are likely to benefit strongly from compact headers?
7. Do Compact Object Headers replace the garbage collector?
8. What JVM architecture is required to use compact headers?
9. What is the loaded class limit stated in the Oracle JDK 25 GC Tuning Guide?
10. Why should `UseCompressedClassPointers` not be used as a workaround in JDK 25?
11. How does `PrintFlagsFinal` help distinguish default values from command-line values?
12. Why is `java -XX:+PrintFlagsFinal -version` insufficient to verify a service process?
13. What evidence does `jcmd <pid> VM.flags -all` provide?
14. When should you inspect `VM.command_line` and `VM.version`?
15. Why must a process be restarted after changing `UseCompactObjectHeaders`?
16. What might native/JVMTI agents need checked when object layout changes?
17. Why should a class histogram not be treated as a direct measure of header bytes saved?
18. Which conditions must be held constant in an A/B benchmark?
19. How does JDK 27 change the default for Compact Object Headers?
20. Which JVM options should be audited when upgrading from JDK 25 to JDK 27?

## 13. References

- [OpenJDK JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): product-option status and goals of Compact Object Headers in JDK 25.
- [OpenJDK JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): initial experimental background in JDK 24.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): describes `-XX:+UseCompactObjectHeaders`, default disabled state, and average footprint reduction.
- [Oracle JDK 25 — Garbage Collection Tuning Guide, Other Considerations](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): 96/128-bit down to 64-bit header size and 4-million-class limit.
- [Oracle JDK 25 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): JEP 519 is a product option; `UseCompressedClassPointers` is deprecated in JDK 25.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `VM.flags`, `VM.command_line`, `VM.version`, and utilities for verifying a running JVM.
- [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): how to use `jcmd` to inspect processes and flags.
- [OpenJDK JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): default change in JDK 27.
- [Inside Java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/): Compact Object Headers enabled by default in JDK 27.
