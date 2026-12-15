# Verifying JDK Distribution, Platform, and Configuration Support for Shenandoah

## 1. Goal: Confirm the Right JDK Before Enabling Generational Shenandoah

Generational Shenandoah is the generational garbage collection mode of Shenandoah GC, finalized as an official feature in **JDK 25** via **JEP 521**. This mode preserves Shenandoah's concurrent, low-pause approach and adds two generational regions: a young generation for most newly created objects, and an old generation for longer-lived objects.

However, **not every JDK 25 distribution packages Shenandoah**. Java SE does not require every implementation to provide the same set of garbage collectors. Shenandoah is a HotSpot JVM feature; availability depends on the JDK vendor, build configuration, operating system, and CPU architecture of the running binary.

This lesson belongs to the **Generational Shenandoah** chapter of the **JAVA_VERSION_JAVA25** module, directly titled **“Verifying JDK Distribution, Platform, and Configuration Support for Shenandoah”**. The focus is verifying that the binary actually includes Shenandoah, checking vendor-supported environments, and selecting the correct JDK 25 flags. The content uses only mechanisms applicable today; it does not treat JDK 24's experimental workflow as deployment guidance for JDK 25.

### After This Lesson, You Will Be Able To

1. Explain Generational Shenandoah and the official status of JEP 521.
2. Distinguish between Java version, JDK distribution, JVM implementation, and the GCs built into a binary.
3. Evaluate support across vendor, OS, and CPU architecture.
4. Understand why two Java 25 binaries can have different lists of available GCs.
5. Verify Shenandoah using launch commands, flags, and GC logs.
6. Enable generational mode with the correct syntax, without outdated experimental flags for Java 25.
7. Evaluate limits, performance, resources, and deployment conditions in containers/production.

## 2. What Is Generational Shenandoah?

Shenandoah is a HotSpot garbage collector that performs most marking and object relocation work concurrently with the application. Its goal is to keep GC pauses short, avoiding direct linear growth with heap capacity as seen in traditional full-heap collection approaches.

**Generational Shenandoah** adds a two-generation model:

- **Young generation:** where new objects are allocated; most application objects typically become unreachable fairly quickly.
- **Old generation:** where objects survive multiple collection cycles and remain referenced by the application.

~~~mermaid
flowchart TD
    A["New object allocated"] --> B["Young generation"]
    B --> C{"Object survives collection?"}
    C -->|No| D["Reclaim memory"]
    C -->|Yes| E["Promotion"]
    E --> F["Old generation"]
    F --> G["Old-generation collection on demand"]
    G --> H["Reclaim objects no longer reachable"]
~~~

This model exploits the *weak generational hypothesis*: most newly created objects have short lifetimes. The GC can focus on collecting the young generation frequently, while processing the old generation less often. Consequently, certain high-allocation-rate workloads can reduce unnecessary GC work.

Generational mode still relies on Shenandoah's concurrent design. It does not mean every GC phase runs completely without stopping the application; brief phases still require coordination with application threads. Do not treat Shenandoah as a hard real-time collector or a zero-pause guarantee.

## 3. Status of JEP 521 in Java 25

| JDK | Generational Mode Status | Usage |
| --- | --- | --- |
| JDK 24 | Experimental under JEP 404 | Required unlocking experimental VM options |
| **JDK 25** | **Product feature under JEP 521** | **Use Shenandoah flags directly; no experimental unlock needed** |

JEP 521 moves generational mode out of experimental status in JDK 25. Operators can enable it with:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -jar app.jar
~~~

In Java 25, there is no need to add `-XX:+UnlockExperimentalVMOptions` just to enable generational mode. This is a key difference from the experimental phase in JDK 24.

**Generational mode remains an explicitly enabled option in JDK 25.** Shenandoah's default remains single-generation `satb` mode. Therefore, adding only `-XX:+UseShenandoahGC` selects Shenandoah, but does not mean generational mode is active.

Authoritative sources: [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521) and [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404).

## 4. Separating Four Layers of Information When Checking Support

When saying “JDK 25 supports Shenandoah,” you need to clarify which of four distinct layers is meant:

| Layer | Question | Check Example |
| --- | --- | --- |
| Java/JDK release | Is the binary actually Java 25? | `java -version` |
| Distribution/vendor | Who built and packaged the binary? | `java.vendor`, package metadata |
| JVM implementation | Running HotSpot or another VM? | `java.vm.name` |
| GC availability | Was Shenandoah compiled/packaged into this binary? | Launch with Shenandoah flags and read GC logs |

The Java SE specification does not require every JDK vendor to provide Shenandoah. A JDK can be Java 25 compliant while packaging only a specific subset of garbage collectors.

Shenandoah is a **HotSpot** collector. If a runtime uses a different JVM implementation, you cannot assume HotSpot flags will exist or carry the same semantics.

**Operational rule:** verify the exact binary the application will use. Installation directory names, container image tags, version strings, or another JDK on the same machine having Shenandoah do not prove the active binary supports this collector.

## 5. Availability by JDK 25 Distribution

The examples below help guide binary selection. This list does not replace official vendor support documentation for individual updates, OSes, and architectures.

| Distribution | Shenandoah Status in JDK 25 | How to Confirm |
| --- | --- | --- |
| Red Hat build of OpenJDK 25 | Red Hat confirms Shenandoah is included; generational mode is enabled with `-XX:ShenandoahGCMode=generational` | Check the exact package and platform supported by Red Hat |
| Azul Zulu 25 | Release notes list Shenandoah-specific fixes, indicating the collector is present in the corresponding builds | Check the specific Zulu package and run a probe |
| Oracle JDK 25 | Oracle's GC documentation for JDK 25 lists Serial, Parallel, G1, and ZGC; does not list Shenandoah | Do not assume an Oracle JDK 25 binary has Shenandoah; test directly before configuring |
| Other distributions | Do not infer solely from the OpenJDK or Java 25 name | Cross-check release notes/vendor support and run a probe on the real binary |

### Red Hat build of OpenJDK 25

Red Hat documentation confirms that the Red Hat build of OpenJDK includes Shenandoah. For JDK 25, distribution selection documentation lists RHEL 9 and RHEL 10 platforms; Red Hat does not provide a Red Hat build of OpenJDK 25 for Windows. Red Hat distributes Eclipse Temurin 25 for Windows, which is a different binary and must be verified against Temurin documentation.

This demonstrates separating **having the collector in the build** from **whether the vendor provides a binary on the target platform**.

### Azul Zulu 25

Azul Zulu 25 GA release notes include bug fixes tagged for Shenandoah. This is evidence that this build line includes the Shenandoah implementation. Still, verify the specific package and architecture being downloaded; a download platform matrix does not automatically guarantee every package shares the exact same GC configuration.

### Oracle JDK 25

Oracle JDK 25 documentation on available collectors describes Serial, Parallel, G1, and ZGC. The JDK 25 `java` tool documentation also does not list Shenandoah flags. Therefore, when using Oracle JDK 25, do not put Shenandoah flags into production configs assuming they will work. If Shenandoah is required, choose a distribution with confirmed support and test that binary.

References:

- [Red Hat build of OpenJDK 25 — Overview](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/getting_started_with_red_hat_build_of_openjdk_25/openjdk-overview)
- [Red Hat build of OpenJDK 25 — Distribution selection](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/getting_started_with_red_hat_build_of_openjdk_25/openjdk-distribution-selection)
- [Azul Zulu 25 GA Release Notes](https://docs.azul.com/core/pdfs/25-ga/azul-zulu-ca-release-notes-25-ga-rev1.0.pdf)
- [Oracle JDK 25 — Available Collectors](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html)

## 6. Checking OS and CPU Architecture

Shenandoah existing in OpenJDK source code does not mean every vendor builds and distributes it for every OS/CPU. Check two separate layers:

1. **Upstream port/build support:** which platforms Shenandoah's source and ports can run on.
2. **Vendor distribution support:** whether the vendor releases, tests, and supports a binary for that exact OS/CPU.

The upstream Shenandoah overview describes Linux as the primary continuously tested platform; Windows as a secondary target; and macOS as community-tested. For CPUs, x86_64 and AArch64 are primary targets; some other architectures are community-tested or unsupported. This reflects upstream port status, not a product support commitment from any individual vendor. The upstream support page also includes historical entries for various JDKs/architectures; use only the OS/CPU portion as porting context, not as a vendor-certified JDK 25 binary matrix.

| Platform | Published Upstream Status | What to Confirm with the Vendor |
| --- | --- | --- |
| Linux | Primary target, continuously tested | Distro, kernel, libc, architecture, and JDK package |
| Windows | Secondary target, continuously tested | Windows version, CPU architecture, and build variant |
| macOS | Community-tested | macOS version, x64/Apple Silicon, and package |
| x86_64 | Primary CPU target | Correct 64-bit architecture binary |
| AArch64 | Primary CPU target | ARM64 binary and vendor-supported OS |
| PPC64 / RISC-V64 | Community-tested in upstream overview | Use only when vendor confirms build and support |
| S390X / SPARC | Not listed as supported targets in upstream overview | Do not assume Shenandoah is present |

JDK 25 removed the 32-bit x86 port under JEP 503. Do not use older port tables listing x86_32 to conclude that a Java 25 binary still supports that platform.

### Do Not Use Certified Platform Tables to Infer GC Availability

For example, Oracle JDK 25 publishes a list of certified OS/CPU configurations. That list only indicates which platforms are certified to install and run Oracle JDK; it does not prove Oracle JDK 25 includes every upstream OpenJDK GC. You must check the vendor's collector list separately and verify at runtime.

Upstream source: [OpenJDK Shenandoah GC — Support Overview](https://wiki.openjdk.org/display/shenandoah/Support).

## 7. Identifying the Binary Actually Running

Before adding flags, record runtime details from the exact deployment environment.

~~~bash
java -version
~~~

This command shows version, vendor/runtime, and VM build. Next, inspect environment properties:

~~~bash
java -XshowSettings:properties -version
~~~

Focus on these properties:

| Property | Meaning |
| --- | --- |
| `java.version` | Java version |
| `java.vendor` | JDK provider |
| `java.vm.name` | JVM implementation name |
| `java.vm.vendor` | JVM provider |
| `java.vm.version` | VM version/build |
| `os.name` | Operating system |
| `os.arch` | CPU architecture |

If the machine has multiple JDKs, determine the real path of the executable:

Linux/macOS:

~~~bash
which java
readlink -f "$(which java)"
~~~

Windows PowerShell:

~~~powershell
Get-Command java | Select-Object -ExpandProperty Source
~~~

Do not rely solely on `JAVA_HOME` if a service process, container entrypoint, or process manager invokes a different binary via `PATH`.

## 8. Probing Whether the Binary Has Shenandoah

The most direct method is asking the JVM to select Shenandoah and print GC logs at startup:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc -version
~~~

If the binary includes Shenandoah, the GC log will show the collector being selected. If the JVM reports an unrecognized option or unsupported collector, that binary does not provide Shenandoah in its current configuration.

After confirming the collector exists, test generational mode:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc -version
~~~

This command checks two conditions simultaneously: Shenandoah is present in the binary and generational mode is accepted.

### Inspecting Flag Values

You can print VM flags after startup:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -XX:+PrintFlagsFinal -version
~~~

Look for the flags:

- `UseShenandoahGC`
- `ShenandoahGCMode`
- `ShenandoahGCHeuristics`

For generational mode, the mode value must be `generational`. The default heuristics value is `adaptive`.

**Probing with `-version` only confirms that the VM accepts the configuration at startup.** It does not prove a real workload runs stably or gains latency/throughput benefits. After probing, run smoke tests and representative workloads with GC logging enabled.

## 9. Enabling Generational Shenandoah Properly on Java 25

Minimal configuration:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

Meaning:

| Flag | Effect |
| --- | --- |
| `-XX:+UseShenandoahGC` | Selects Shenandoah GC |
| `-XX:ShenandoahGCMode=generational` | Selects young/old generation mode |
| `-jar app.jar` | Launches the application |

If the application needs logging for observation during testing:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc \
  -jar app.jar
~~~

Do not simultaneously enable another collector such as `-XX:+UseG1GC` or `-XX:+UseZGC`. Each JVM selects only one GC for the heap.

### Default Remains Single-Generation Mode

In Java 25, `ShenandoahGCMode` defaults to `satb`, i.e., single-generation mode. If you want to use generational, you must explicitly configure `-XX:ShenandoahGCMode=generational`.

Adding only `-XX:+UseShenandoahGC` and forgetting this mode runs single-generation Shenandoah, not the Generational Shenandoah exercise.

## 10. Heuristics: Keeping Supported Configurations

`ShenandoahGCHeuristics` determines when the GC starts cycles and adjusts handling within cycles. The default heuristics value is `adaptive`.

For generational mode in JDK 25, `adaptive` is the supported choice. Do not copy `static` or `compact` configurations from single-generation examples and apply them to generational mode.

| Heuristics | General Meaning | With JDK 25 Generational Mode |
| --- | --- | --- |
| `adaptive` | Adjusts cycles based on heap status and target free space | Supported; default |
| `static` | Triggers GC based on free-heap thresholds | Not a supported choice for generational |
| `compact` | Runs cycles more frequently to reclaim additional space | Not a supported choice for generational |

Normally, start with the default:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

There is no need to add `-XX:ShenandoahGCHeuristics=adaptive` unless explicitly documenting the setting; the JVM already uses this default value.

Reference: [Java launcher options — Shenandoah flags](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html). JDK 26 documentation preserves the same flag semantics; when running JDK 25, always check the corresponding binary and update documentation.

## 11. Why Not Use UnlockExperimentalVMOptions in Java 25?

In JDK 24, Generational Shenandoah was introduced as experimental under JEP 404. At that time, users had to add `-XX:+UnlockExperimentalVMOptions` to unlock the mode.

Starting in JDK 25, JEP 521 promoted generational mode to a product feature. The current configuration only needs:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

There is no need to carry the experimental unlock flag from JDK 24 scripts into Java 25. Keeping the old flag does not make the configuration more accurate and can mislead readers into thinking generational mode is still experimental.

When upgrading from JDK 24:

1. Check that the JDK 25 binary includes Shenandoah.
2. Remove dependency on the experimental unlock flag that only served JEP 404.
3. Keep the two flags selecting Shenandoah and generational mode.
4. Rerun GC logs, smoke tests, and performance tests on the new build.

## 12. Verifying Configuration in Containers

A common mistake is having a host JDK that supports Shenandoah while the container holds a different JRE/JDK without the collector.

Run the probe **inside the image**:

~~~bash
docker run --rm --entrypoint java my-app:tag \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc \
  -version
~~~

If the application runs on Kubernetes, inspect the `command`/`args` and image digest of the running Pod; do not infer from an image tag on a developer's machine.

Container checklist:

- Image uses the exact vendor/build containing Shenandoah.
- Binary in the image is a supported Java 25 update.
- Base OS image and CPU architecture match the package.
- Multi-stage builds do not accidentally pull the wrong JRE from another stage into the runtime image.
- GC flags are present in the actual command/entrypoint executed.
- Container memory limit is sufficient for both heap and native memory.
- Logs can be collected after rollout.

In Linux containers, HotSpot is aware of container resource limits. Nevertheless, heap size must be verified against the actual memory limit; do not set `-Xmx` beyond the Pod's memory budget.

## 13. Choosing Heap Size and Leaving Enough Headroom for Concurrent GC

Shenandoah performs most GC work concurrently with the application. While GC runs, the application keeps allocating objects. Therefore, the heap needs enough free space to absorb allocations during the time it takes the collector to finish a cycle.

Example heap limit configuration:

~~~bash
java \
  -Xms1g \
  -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc \
  -jar app.jar
~~~

The heap values above are examples only, not universal recommendations. Choose `-Xms` and `-Xmx` based on:

- Actual live data set.
- Allocation rate at normal and peak loads.
- Container memory limit or machine RAM.
- Number of concurrent GC threads and CPU allocated to the JVM.
- Headroom required for GC, metaspace, thread stacks, direct buffers, and native libraries.

If allocation pressure exceeds collection capacity, Shenandoah may have to pace allocating threads, fall back to degenerated GC, or trigger full GC. These events can increase latency even though the collector targets low pauses.

## 14. Confirming Generational Mode via GC Logs

Enable unified logging:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc*,gc+ergo=debug:file=gc.log:time,uptime,level,tags \
  -jar app.jar
~~~

In a workload with sufficient allocation, logs can show triggers or GC cycles belonging to the young generation. Rely on actual logs to verify the mode, rather than just seeing a line that the application started successfully.

### Signs to Monitor

| Sign | Diagnostic Meaning |
| --- | --- |
| Frequent young GCs | Can be normal behavior in generational mode |
| Old-generation collection | Processing the long-lived object region |
| Pacing | Application threads have allocations throttled when GC needs more time |
| Degenerated GC | A concurrent cycle could not keep up and must finish work in a pause |
| Full GC | More severe condition; check heap headroom, live set, and allocation |
| Prolonged concurrent cycles | Can be caused by large live data, insufficient CPU, or high allocation pressure |

Do not judge a GC solely by total cycle count. Cross-reference pause time, concurrent time, allocation rate, throughput, and request latency under the same workload.

## 15. Verifying Flags on a Running Process

If a service is already running, you can use `jcmd` to inspect JVM flags and command line:

~~~bash
jcmd -l
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
~~~

Replace `<pid>` with the actual process ID. Check:

- Does the process use the right JDK binary?
- Is `UseShenandoahGC` enabled?
- Is `ShenandoahGCMode` set to `generational`?
- Are there conflicting GC flags on the command line?
- Do heap size and related options match the deployment manifest?

If `jcmd` attach fails in a container, check the process user, attach permissions, and container configuration. Do not conclude GC is disabled just because attach tools are restricted; cross-check the startup command and GC logs.

## 16. Limitations to Understand Before Deployment

Generational Shenandoah is a product feature in JDK 25, yet outcomes still depend on workload and environment.

### Distribution Limitations

- Some vendors do not package Shenandoah.
- Some vendors support JDK 25 only on a subset of OSes/CPUs.
- A binary containing Shenandoah may not support every platform that upstream code can port to.
- Container images may use a different runtime than the host.

### Performance Limitations

- Concurrent GC uses CPU in parallel with the application.
- Barriers and object relocation can incur overhead.
- Insufficient heap headroom increases the risk of pacing or degenerated/full GC.
- Pause times still depend on root sets and phases requiring coordination with application threads.
- There is no guarantee every workload will be faster than G1 or ZGC.

### Configuration Limitations

- Generational mode must be enabled explicitly in JDK 25.
- The supported heuristic for generational mode is `adaptive`.
- Do not apply JDK 24 experimental flags as default guidance for Java 25.

## 17. Comparing Against G1 and ZGC Before Choosing

Shenandoah is not the default collector and not the optimal choice for every application. Compare on real workloads.

| Criterion | G1 | ZGC | Generational Shenandoah |
| --- | --- | --- | --- |
| Primary goal | Balance throughput and pause-time goals | Very low latency, large heaps | Low-pause concurrent GC with generational collection |
| Default selection | Usually default on server-class HotSpot | Must be explicitly selected | Must be explicitly selected |
| Generational | Yes | Generational mode is default in modern JDKs | Explicitly enabled with mode flag |
| Platform support | Broad across HotSpot distributions | Depends on build and JDK | Depends on build and JDK |
| Decision approach | Suitable baseline for many applications | Consider when latency is critical | Consider when low pauses are needed and the binary supports Shenandoah |

Do not choose Shenandoah merely for advertised low pause times. Measure:

- p95/p99 pause times.
- End-to-end request latency.
- Throughput under steady load and burst load.
- CPU utilization and GC CPU time.
- RSS/heap occupancy.
- Counts of pacing, degenerated GCs, and full GCs.

If G1 already meets SLOs at low operational cost, there is no need to switch collectors just to adopt a new feature.

## 18. Pre-Rollout Verification Workflow

You can apply the checklist in this order:

~~~mermaid
flowchart TD
    A["Identify JDK vendor, build, and VM"] --> B{"Does binary have Shenandoah?"}
    B -->|No| C["Choose supported distribution or keep current GC"]
    B -->|Yes| D["Check OS and CPU architecture"]
    D --> E{"Does vendor support this platform?"}
    E -->|No| C
    E -->|Yes| F["Run generational mode probe"]
    F --> G{"Flags accepted?"}
    G -->|No| C
    G -->|Yes| H["Run smoke test and collect GC logs"]
    H --> I["Benchmark representative workload"]
    I --> J{"Meets SLO and resource budget?"}
    J -->|No| K["Tune heap/workload or choose another GC"]
    J -->|Yes| L["Canary then rollout"]
~~~

### Practical Steps

1. Record vendor, version, build, VM name, OS, and CPU architecture.
2. Cross-check vendor release notes and supported platforms.
3. Run the `-XX:+UseShenandoahGC` probe.
4. Run the probe adding `-XX:ShenandoahGCMode=generational`.
5. Check logs and flags to confirm the mode.
6. Run smoke/integration tests.
7. Benchmark with G1 or the current collector as a baseline.
8. Deploy canary and monitor GC logs, latency, throughput, CPU, and RSS.
9. Broaden rollout only with evidence of meeting SLOs and clear rollback capability.

## 19. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Unrecognized VM option 'UseShenandoahGC'` | Binary was not built with Shenandoah or VM does not support flag | Identify vendor/build; pick a binary with Shenandoah |
| `ShenandoahGCMode` not recognized | Runtime lacks Shenandoah or version/build does not support mode | Run `java -version` and probe on exact binary |
| Shenandoah seen, but no young collections | Only `UseShenandoahGC` enabled without generational mode, or workload has not triggered collection | Check `ShenandoahGCMode` and generate a representative allocation workload |
| Runs on host, fails in container image | JDK inside image differs from host | Run probe inside the container |
| Startup error due to multiple GC flags | Conflicting collector configuration | Keep only one GC selection flag |
| Invalid heuristics in generational mode | `static` or `compact` is set | Remove override and use `adaptive` |
| Pacing appears frequently | GC cannot keep up with allocation or lacks heap/CPU headroom | Analyze allocation, live set, heap, and CPU quota |
| Degenerated/full GCs increase | Concurrent cycles do not reclaim fast enough | Check GC logs, heap headroom, live data, and allocation bursts |
| Low pauses but throughput drops | Concurrent work/barriers consume additional CPU | Measure CPU, throughput, and request latency; compare G1/ZGC |
| Old flag requires experimental unlock | Using a JDK 24 script | Switch to JDK 25 product feature configuration |

## 20. Lab Exercise: Verifying Distribution and Enabling Generational Mode

### Scenario

You receive a Spring Boot application running in a Java 25 container. The team wants to test Generational Shenandoah to reduce pause times when the application has a high allocation rate.

### Tasks

1. Record the output of `java -version`.
2. Inspect `java.vendor`, `java.vm.name`, `java.vm.version`, `os.name`, and `os.arch` via `-XshowSettings:properties`.
3. Determine whether the binary belongs to Oracle JDK, Red Hat build, Azul Zulu, or another distribution.
4. Check vendor documentation to confirm Shenandoah is packaged for that OS/CPU.
5. Run probe:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc -version
~~~

6. Run generational probe:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc -version
~~~

7. Test-run the application with:

~~~bash
java \
  -Xms1g \
  -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc*,gc+ergo=debug:file=gc.log:time,uptime,level,tags \
  -jar app.jar
~~~

8. Generate a representative workload with request mix and allocation rate close to production.
9. Check young/old GC activity, pause times, throughput, CPU, RSS, pacing, and degenerated/full GCs.
10. Run the exact same workload with the current collector for comparison.
11. Write a conclusion: does the binary support it, does the vendor support the platform, was generational mode actually selected, and does it meet SLOs?

### Self-Assessment Questions

1. Why does Java 25 not guarantee every JDK distribution includes Shenandoah?
2. How does JEP 521 change the status of generational mode?
3. Why is enabling `-XX:+UseShenandoahGC` alone insufficient to turn on generational mode?
4. Why does Java 25 not require `-XX:+UnlockExperimentalVMOptions` for generational mode?
5. Why can Oracle JDK 25 and Red Hat build of OpenJDK 25 have different GC lists?
6. Why does upstream OS/CPU support not equate to vendor certified support?
7. Which command checks whether the runtime binary can select Shenandoah?
8. Which heuristic is supported when running generational mode?
9. Why must you run the probe inside the container?
10. Why do low pauses not mean zero CPU overhead?
11. What do pacing and degenerated GC indicate about allocation pressure?
12. Which metrics are needed to compare Shenandoah against G1/ZGC?

## 21. Pre-Production Checklist

- [ ] Identified exact Java 25 vendor, build, and JVM implementation.
- [ ] Vendor confirms the binary includes Shenandoah.
- [ ] OS and CPU architecture fall within the support scope of the package used.
- [ ] Did not infer GC availability from the OpenJDK name or certified OS list.
- [ ] Probe `-XX:+UseShenandoahGC` succeeds on the deployment binary.
- [ ] Probe `-XX:ShenandoahGCMode=generational` succeeds.
- [ ] Removed old experimental unlock flags from JDK 25 configuration.
- [ ] Verified `ShenandoahGCMode=generational` rather than the default `satb` mode.
- [ ] Did not set heuristics other than `adaptive` for generational mode.
- [ ] No conflicting GC selection flags.
- [ ] Heap and container memory limits have sufficient headroom.
- [ ] GC logs enabled during the evaluation phase.
- [ ] Checked young/old collections and failure modes.
- [ ] Benchmarked the same workload against the current collector.
- [ ] Compared latency, throughput, CPU, RSS, and GC overhead.
- [ ] Canary, rollback, and plan to revert to the current collector are in place.
- [ ] Process exists to re-verify after every JDK vendor/update or base image change.

**Completion criteria:** learners can accurately check whether a distribution, OS, CPU architecture, and JVM build support Shenandoah; enable Generational Shenandoah using official JDK 25 flags; verify the mode via flags/logs; and make deployment decisions based on benchmarks and vendor support. JEP 521 promoted generational mode to a product feature, yet real-world usability still depends on the specific binary and platform.

## 22. Official Documentation and References

- [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): generational mode becomes a product feature in JDK 25.
- [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): experimental phase prior to JDK 25.
- [JEP 503 — Remove the 32-bit x86 Port](https://openjdk.org/jeps/503): 32-bit x86 port limitation in JDK 25.
- [Red Hat build of OpenJDK 25 — Overview](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/getting_started_with_red_hat_build_of_openjdk_25/openjdk-overview): Red Hat confirms the distribution includes Shenandoah.
- [Red Hat build of OpenJDK 25 — Distribution selection](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/getting_started_with_red_hat_build_of_openjdk_25/openjdk-distribution-selection): JDK 25 distribution platforms and Windows limitation.
- [Red Hat build of OpenJDK 25 — Release notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html-single/release_notes_for_red_hat_build_of_openjdk_25.0.1/index): how to enable generational mode and changes from JDK 24.
- [Azul Zulu 25 GA Release Notes](https://docs.azul.com/core/pdfs/25-ga/azul-zulu-ca-release-notes-25-ga-rev1.0.pdf): Shenandoah-related fixes in Zulu 25.
- [Oracle JDK 25 — Available Collectors](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html): collector set documented for Oracle JDK 25.
- [Oracle JDK 25 — Certified System Configurations](https://www.oracle.com/java/technologies/javase/products-doc-jdk25certconfig.html): OS/CPU platforms certified by Oracle; this is not a GC guarantee table.
- [OpenJDK Shenandoah GC — Support Overview](https://wiki.openjdk.org/display/shenandoah/Support): upstream OS/CPU port status; cross-check against vendor packages.

When upgrading to a JDK newer than Java 25, recheck default modes, flags, and supported platforms for that release. Do not mechanically apply JDK 25 status to subsequent versions.
