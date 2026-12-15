# Configuring MetaspaceReclaimPolicy After Checking JVM Support

> **Chapter:** Elastic Metaspace  
> **Scope:** Determining whether a JVM supports the `-XX:MetaspaceReclaimPolicy` flag, understanding its meaning on older HotSpot builds, and handling upgrades properly. This flag was introduced alongside Elastic Metaspace in JDK 16 but was marked obsolete in JDK 21; on modern JDKs it must not be used to control Metaspace reclamation. This lesson focuses on verifying the actual runtime, keeping configurations compatible, and diagnosing Metaspace using supported tools.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what kind of data Metaspace stores and why it lives outside the Java heap.
2. Understand that Elastic Metaspace was introduced in JDK 16 to improve returning memory after class loaders are unloaded.
3. Identify the history and support scope of `MetaspaceReclaimPolicy`.
4. Verify flags on the exact JVM, vendor, and version running the application.
5. Distinguish accepted flags from flags that still take effect.
6. Remove obsolete flags when running JDK 21 and later.
7. Monitor class unloading, Metaspace, and class loaders using `jcmd`, unified logging, and Native Memory Tracking.
8. Avoid misusing `MetaspaceSize` or `MaxMetaspaceSize`.

## 1. What Is Metaspace?

Metaspace is HotSpot's native memory region used to store metadata of loaded classes. Metadata includes class structural information, methods, constant pools, and internal data required for the JVM to execute Java code.

Metaspace differs from the Java heap:

| Area | Stores | How to Observe |
| --- | --- | --- |
| Java heap | Objects and arrays allocated by the application | Heap usage, heap dumps, GC logs |
| Metaspace | Class metadata and data associated with class loaders | `jcmd VM.metaspace`, GC/metaspace logs |
| Compressed Class Space | A region related to class metadata when compressed class pointers are enabled | Class space statistics in Metaspace reports |
| Other native memory | Thread stacks, code cache, native libraries, direct buffers, and other JVM structures | Native Memory Tracking, OS tools |

Because Metaspace lies outside the heap, raising `-Xmx` does not directly set a limit for Metaspace. A process can have plenty of free heap yet still encounter `OutOfMemoryError: Metaspace` if metadata exceeds its limit or native memory is insufficient.

Do not conclude that every increase in process memory is caused by Metaspace. Distinguish heap, Metaspace, class space, direct memory, thread stacks, and other native areas.

## 2. Class Loaders Determine Metadata Lifecycle

Class metadata is tied to the class loader that loaded the class. While a class loader remains strongly referenced, classes managed by that loader usually remain alive and metadata cannot yet be reclaimed.

When a class loader is no longer referenced and becomes eligible for collection:

1. GC can determine that the class loader is no longer reachable.
2. Classes managed by the loader can be unloaded if the collector and configuration permit class unloading.
3. Metadata belonging to the loader is freed from the corresponding arena.
4. The Metaspace manager can reuse free chunks or uncommit unneeded regions to return committed memory to the operating system.

Therefore, Metaspace reclamation depends on class loader lifecycles and class unloading. A reclaim option cannot free metadata of a class loader that is still alive.

Scenarios prone to creating many class loaders or dynamic classes include:

- Redeploying applications in an application server.
- Loading and unloading plugins repeatedly.
- Frameworks generating proxies or classes via bytecode generation.
- Hot reload in development environments.
- Script engines or runtimes compiling dynamic code.
- Caches or threads retaining references to old class loaders.

A class loader retained by a thread context class loader, `ThreadLocal`, static cache, listener, or executor can prevent its classes from unloading. In that case, increasing reclamation aggressiveness will not solve the root cause.

## 3. Elastic Metaspace in JDK 16

JEP 387, Elastic Metaspace, was introduced in JDK 16. This change rewrote HotSpot's Metaspace manager to reduce memory waste and return unneeded regions after class unloading more efficiently.

Key points:

- Reduces memory consumption in certain workloads with many small class loaders.
- Manages metadata chunks using a more flexible mechanism.
- Can uncommit empty Metaspace regions rather than keeping the entire committed portion.
- Decouples retaining reserved virtual memory address space from memory currently committed for use.
- Provided a reclamation mechanism tunable via `MetaspaceReclaimPolicy` in older supported JDKs.

### Reserve, Commit, and Used

Three concepts to distinguish:

| Concept | Meaning |
| --- | --- |
| Reserved | Virtual memory address region the JVM sets aside for potential use |
| Committed | Portion of the region that has been committed and is ready for the JVM to use |
| Used | Portion of metadata data currently in use |

Uncommitting a region can reduce committed memory while the reserved address region remains. Thus, process virtual size metrics do not necessarily decrease by the same amount as committed memory.

After class unloading, Metaspace may retain empty chunks for reuse or uncommit part of them back to the operating system. Timing and amount returned also depend on allocator state, workload, and JVM implementation.

### Elastic Metaspace Is Not a Class Loader Leak Fix

If the application continuously retains old class loaders, metadata stays alive. Elastic Metaspace only manages reclaimable free regions better; it cannot unload classes that are still referenced.

When Metaspace grows steadily across redeploy cycles, inspect class loader counts, loaded class counts, and references holding loaders before changing JVM parameters.

## 4. History and Support Scope of MetaspaceReclaimPolicy

`-XX:MetaspaceReclaimPolicy` was a HotSpot flag introduced alongside JEP 387 in JDK 16. Oracle JDK 16 Release Notes describe three values:

| Value on Older JDKs | Described Behavior | Notes |
| --- | --- | --- |
| `balanced` | Reclaims with low computational overhead; this was the default | Default policy on JDK 16–20 |
| `aggressive` | Increases reclamation in exchange for potentially higher bookkeeping cost | Only a historical choice on older supported JDKs |
| `none` | Disables Metaspace reclamation activity | Not for normal configurations |

Version scope of the flag in HotSpot:

| JDK | Status |
| --- | --- |
| JDK 16–20 | Flag supported; `balanced` is default |
| JDK 21 and later | Flag is obsolete and ignored, and the JVM emits a warning |
| Non-HotSpot JVM or customized vendor build | Do not infer from Java version number; must check the exact runtime |

### Why Was the Flag Obsoleted?

JDK 21 Release Notes clearly state that `MetaspaceReclaimPolicy` was obsoleted because its practical impact was limited and it was rarely used. When passed on JDK 21, the flag emits an obsolescence warning and is ignored.

This means:

- The JVM accepting the command line does not prove the flag still has any effect.
- Keeping `-XX:MetaspaceReclaimPolicy=aggressive` on newer JDKs does not increase reclamation.
- Do not recommend `none` or `aggressive` for modern JDKs.
- Do not replace the flag name with a guessed alternative; use documented tools and options for the running runtime.

In modern HotSpot, Metaspace management continues to be coordinated automatically by the JVM. There is no new `MetaspaceReclaimPolicy` flag as a direct replacement for applications.

## 5. Verify the Exact JVM Before Configuring

`-XX` options are usually specific to a JVM implementation, not Java SE options guaranteed across all JVMs. The same application might run on a HotSpot build on a developer machine and a different JVM in production.

Before evaluating flags, identify the exact executable actually used by the service.

### Step 1: Identify Version and Vendor

Run using the exact executable:

```bash
java -version
```

If the application uses `JAVA_HOME`, verify the exact binary in that directory:

```bash
"$JAVA_HOME/bin/java" -version
```

On Windows PowerShell:

```powershell
& "$env:JAVA_HOME\bin\java.exe" -version
```

Record vendor, version, runtime build, and VM name. Checking with a different `java` binary than the production binary yields results of no value for production configuration.

### Step 2: View Published HotSpot Flags

With HotSpot, flags can be listed:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep -i Metaspace
```

On Windows PowerShell:

```powershell
& "$env:JAVA_HOME\bin\java.exe" -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String -Pattern "Metaspace"
```

On JDK 16–20, `MetaspaceReclaimPolicy` is a product flag and may appear in the list with default value `balanced`. On JDK 21 and later, do not treat its absence from the active flag list as an installation error; the flag has been obsoleted.

`PrintFlagsFinal` is a HotSpot diagnostic tool. Do not use this command as a portable check across all JVM implementations.

### Step 3: Check Behavior When Passing the Flag on a Short-Lived Process

You can run a process that only prints version to observe how the runtime handles the flag:

```bash
java -XX:MetaspaceReclaimPolicy=balanced -version
```

Interpreting results:

| Result | Interpretation |
| --- | --- |
| JDK 16–20 HotSpot accepts the flag without an obsolete warning | Flag is supported by the older runtime |
| JDK 21+ emits an obsolete warning and still prints version | Flag is recognized for compatibility but ignored |
| JVM reports `Unrecognized VM option` | Runtime does not support this flag name |
| Other JVM initialization error | Read the full message; do not conclude from exit code alone |

The command above only tests how the option parser handles the flag. It does not prove the policy produces performance benefits on real workloads.

Do not test multiple policies on production processes. If you need to compare historical JDK 16–20 behavior, use a test environment with the exact vendor, patch version, and repeatable workload.

## 6. Configuration Decisions by Version

Based on verification results, choose the course of action:

| Runtime | Decision |
| --- | --- |
| HotSpot JDK 16–20 with specific compatibility requirement | Can evaluate the flag in a test environment; keep default `balanced` as baseline |
| HotSpot JDK 21+ | Remove the flag from JVM options; it is obsolete and has no effect |
| Non-HotSpot JVM | Consult vendor documentation; do not apply HotSpot options unless supported |
| Unknown runtime or mixed vendors | Standardize runtime before changing configurations |

### Historical Configuration for JDK 16–20

On a HotSpot JDK 16–20 runtime verified to support it, the default configuration can be left for the JVM to choose automatically:

```bash
java -jar application.jar
```

`balanced` is already the default value, so it normally does not need to be stated explicitly in the launch command. If a legacy system has it explicitly configured, document the reason and measure before deciding whether to keep or remove it.

If the default value must be stated explicitly in a verified legacy compatibility environment, the syntax is:

```bash
java -XX:MetaspaceReclaimPolicy=balanced -jar application.jar
```

This is only a configuration example for HotSpot JDK 16–20. It is not a recommendation to add the flag to new applications and must not be carried over to JDK 21 and later.

Do not take this historical configuration and apply it to JDK 21+.

### Configuration for Modern JDKs

For JDK 21 and later, remove entries such as:

```text
-XX:MetaspaceReclaimPolicy=balanced
-XX:MetaspaceReclaimPolicy=aggressive
-XX:MetaspaceReclaimPolicy=none
```

Do not replace them with another reclaim flag unless the exact JVM's documentation publishes one. Let the JVM manage Metaspace via its current mechanism, then use metrics to decide whether limits need adjusting or class loader lifecycles need fixing.

Check all places where JVM options may be stored:

- Service start/stop scripts.
- Container images, Docker entrypoints, and Kubernetes manifests.
- `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS`.
- Application server or service manager configurations.
- CI/CD scripts and deployment environment variables.

An old flag can remain inside a container configuration even after being removed from a startup script on a developer machine.

## 7. Do Not Confuse MetaspaceSize with MaxMetaspaceSize

The two options below still serve distinct purposes on modern HotSpot, but they do not replace `MetaspaceReclaimPolicy`.

| Option | Meaning | What It Does Not Mean |
| --- | --- | --- |
| `-XX:MetaspaceSize` | Initial threshold that can trigger GC when Metaspace usage crosses it; the JVM may adjust the threshold | Not a hard limit of Metaspace |
| `-XX:MaxMetaspaceSize` | Upper limit for Metaspace | Not a policy deciding how to reclaim after class unloading |

### MetaspaceSize

`MetaspaceSize` relates to the initial GC trigger threshold as Metaspace grows. It is not a fixed allocated region size and not the maximum limit.

Do not lower `MetaspaceSize` merely to try forcing the JVM to reclaim memory more often. Doing so can cause GC to run more frequently without fixing why class loaders remain alive.

### MaxMetaspaceSize

You can set a cap to bound maximum Metaspace in a process:

```bash
java -XX:MaxMetaspaceSize=512m -jar application.jar
```

The example only illustrates syntax, not a recommended value for every application. Setting the cap too low can cause `OutOfMemoryError: Metaspace` even while the application legitimately needs to load classes.

Before setting a cap, measure usage during normal load, peak load, redeploys, and startup. Leave sufficient headroom for frameworks, proxies, instrumentation, and dynamically generated classes.

## 8. Diagnosing Metaspace on Modern JDKs

When Metaspace grows, first investigate whether the number of class loaders and loaded classes is increasing over time.

### Metaspace Statistics with jcmd

Find the Java process PID, then run:

```bash
jcmd <pid> VM.metaspace
```

To see per-class-loader details:

```bash
jcmd <pid> VM.metaspace show-loaders=true scale=MB
```

Additional options such as `show-classes`, `by-chunktype`, `by-spacetype`, or `vslist` can be used if deeper analysis is required. Specific options depend on JVM version; check the runtime's help first:

```bash
jcmd <pid> help VM.metaspace
```

### Class Loader Statistics

```bash
jcmd <pid> VM.classloader_stats
```

This command helps observe class counts and usage associated with each class loader. If each redeploy introduces a new group of loaders and old loaders do not disappear after appropriate GC cycles, investigate references retaining the loaders.

Do not conclude a leak from a single statistics snapshot. Compare across multiple timestamps after the workload stabilizes and after phases where class unloading can occur.

### Unified Logging

Diagnostic logging can be enabled:

```bash
java -Xlog:gc+meta=info,class+unload=info -jar application.jar
```

- `gc+meta` provides Metaspace-related information during GC activity.
- `class+unload` records class unloading.
- Use higher log levels only in investigation environments when more detail is needed, as log volume can grow.

Unified logging is the current mechanism; avoid relying on legacy class loading trace flags that have been superseded.

### Native Memory Tracking

If overall native memory analysis is needed, enable NMT right at launch:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Then query:

```bash
jcmd <pid> VM.native_memory summary
```

NMT must be enabled at JVM startup to collect corresponding metrics. This tool has overhead and does not replace a heap dump. Use it in environments suited to the application's observability requirements.

## 9. Distinguishing Legitimate Metaspace Growth from a Class Loader Leak

Metaspace growth does not automatically mean a memory leak. An application may load additional classes due to traffic, framework initialization, or proxy creation during warm-up.

| Symptom | Possibility to Examine |
| --- | --- |
| Metaspace grows at startup and then stabilizes | Normal initial class loading and warm-up |
| Class count rises as features are invoked for the first time, then stabilizes | On-demand class loading |
| Class loader count grows across each redeploy and old loaders persist | Possible references retaining class loaders |
| Metaspace grows continuously after each plugin load/unload | Inspect plugin lifecycle, threads, caches, and listeners |
| Class unloading occurs but committed memory does not drop immediately | Free regions may be kept for reuse or not yet eligible to uncommit |
| `OutOfMemoryError: Metaspace` occurs when loading classes | Check limits, native memory, and metadata growth rate |

### Common Reference Sources Retaining Class Loaders

- Live threads with an old context class loader.
- Uncleared ThreadLocals.
- Static fields or singletons holding objects from an unloaded application.
- Global caches holding `Class`, `Method`, proxies, or framework metadata.
- Unregistered listeners.
- Executors, timers, or callbacks still holding objects from an old loader.
- Native code or agents holding references to classes/objects.

While a class loader remains reachable, raising a reclaim policy cannot make its metadata disappear.

## 10. Procedure When Upgrading from JDK 16 to Modern JDKs

1. **Record runtime:** vendor, VM name, version, and actual JVM options.
2. **Find legacy flags:** scan for `MetaspaceReclaimPolicy` in scripts, containers, service configs, and environment variables.
3. **Check support:** use the exact executable to check flags and obsolete warnings.
4. **Classify version:** JDK 16–20 has the flag; JDK 21+ treats the flag as obsolete/ignored in HotSpot.
5. **Remove flag on newer JDKs:** do not keep an option merely because the JVM still accepts it.
6. **Establish baseline:** collect Metaspace, class loader stats, and GC/class-unload logs.
7. **Run representative workload:** warm-up, peak load, redeploy, plugin reload, and shutdown.
8. **Evaluate limits:** only consider `MaxMetaspaceSize` after gathering metrics and sizing appropriate headroom.
9. **Investigate abnormal growth:** inspect loaders, caches, threads, and references retaining classes.
10. **Automate checks:** detect obsolete flags in configurations prior to release.

## 11. Decision Flowchart

```mermaid
flowchart TD
    A["Check actual JVM"] --> B{"Which HotSpot JDK?"}
    B -->|"JDK 16–20"| C["Check MetaspaceReclaimPolicy"]
    B -->|"JDK 21 and later"| D["Flag is obsolete and ignored"]
    B -->|"Other JVM"| E["Consult vendor docs"]
    C --> F{"Measurable need exists?"}
    F -->|"No"| G["Keep default balanced"]
    F -->|"Yes"| H["Compare in test environment"]
    H --> I["Measure GC, class unload, committed memory, and CPU"]
    D --> J["Remove flag from configuration"]
    E --> K["Use only vendor-supported options"]
    G --> L["Monitor with jcmd and unified logging"]
    I --> L
    J --> L
    K --> L
    L --> M{"Abnormal Metaspace growth?"}
    M -->|"Yes"| N["Investigate class loaders and native memory"]
    M -->|"No"| O["Keep current JVM configuration"]
```

## 12. Common Pitfalls

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| JDK 21+ starts with a `MetaspaceReclaimPolicy` warning | Flag is obsolete | Remove the flag from JVM options |
| Flag is still accepted so assumed to still work | JVM recognizes the flag name for compatibility but ignores it | Check warnings and release notes documentation |
| Using `aggressive` to fix a Metaspace leak | Old class loaders are still reachable | Investigate references holding loaders |
| Using `none` to reduce overhead | Reclamation disabled on older runtime | Do not use as a normal production configuration |
| Lowering `MetaspaceSize` to force reclaim | Confusing GC threshold with a cap or reclaim policy | Measure GC and use default first |
| Setting `MaxMetaspaceSize` too low | Legitimate metadata exceeds limit | Measure peak load and leave headroom |
| Metaspace committed does not drop right after unload | Chunks may be retained for reuse or not yet uncommitted | Observe multiple cycles and distinguish used/committed/reserved |
| `PrintFlagsFinal` does not list the flag on another JVM | HotSpot flags are not portable | Verify vendor and documentation for the exact runtime |
| NMT has no data | NMT was not enabled at JVM startup | Enable from startup on the next diagnostic run |

## 13. Configuration and Operations Checklist

| Item | Verification Question |
| --- | --- |
| Runtime | Have the exact production binary, vendor, VM, and version been identified? |
| HotSpot | Was it verified that the JVM is HotSpot before using `-XX` flags? |
| Support | Was the flag checked on the exact runtime rather than inferred from the build machine's JDK? |
| JDK 16–20 | If still used, is there a reason and data justifying a policy change? |
| JDK 21+ | Has `MetaspaceReclaimPolicy` been removed from configurations? |
| Class unloading | Has it been verified that class loaders are eligible to unload? |
| Diagnostics | Do you know how to use `jcmd VM.metaspace` and `VM.classloader_stats`? |
| Logging | Has appropriate unified logging been enabled in investigation environments? |
| NMT | If native memory analysis is needed, was it enabled from startup? |
| Limits | Are `MetaspaceSize` and `MaxMetaspaceSize` used with their correct meanings? |
| CI/CD | Is there a step scanning scripts/containers/service configs for obsolete flags? |
| Regression | Have warm-up, peak load, redeploy, and plugin lifecycles been tested? |

## 14. Practice Exercises

### Exercise 1 — Determine JVM Support

Use JDK 17, JDK 21, or a newer JDK to run `java -version`, `-XX:+PrintFlagsFinal`, and a short startup test with `MetaspaceReclaimPolicy=balanced`. Record warnings and explain why “accepted” does not mean “still effective”.

### Exercise 2 — Compare JDK 16 and JDK 21 Documentation

Read the JDK 16 Release Notes and JDK 21 Release Notes. Record when the flag was introduced, its historical values, and its obsolete status.

### Exercise 3 — Observe Class Loaders

Run an application capable of loading a group of plugins. Invoke `jcmd VM.classloader_stats` before and after unloading plugins. Check whether old loaders disappear after references are released and appropriate GCs occur.

### Exercise 4 — View Metaspace Statistics

Use `jcmd VM.metaspace show-loaders=true scale=MB`. Compare used, committed, and reserved across different timestamps. Explain why the numbers do not necessarily decrease simultaneously.

### Exercise 5 — Enable Unified Logging

Launch a test application with `-Xlog:gc+meta=info,class+unload=info`. Observe when classes unload and Metaspace info across GC cycles.

### Exercise 6 — Check NMT

Launch a test JVM with `-XX:NativeMemoryTracking=summary`, then run `jcmd VM.native_memory summary`. Identify the Class/Metaspace statistics section and distinguish it from the Java heap.

### Exercise 7 — Audit Production Configurations

Find all declarations of `MetaspaceReclaimPolicy` in scripts, containers, and service configs. Identify target runtimes, remove the obsolete flag on modern JDKs, and write tests confirming the application continues operating properly.

## Official References

- [JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387) — goals and Metaspace management changes.
- [Oracle JDK 16 Release Notes — JEP 387](https://www.oracle.com/java/technologies/javase/16all-relnotes.html) — historical values `balanced`, `aggressive`, `none`, and default.
- [Oracle JDK 21 Release Notes — MetaspaceReclaimPolicy](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html) — flag obsoleted, emits warning, and ignored.
- [OpenJDK HotSpot — obsolete JVM flags](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/arguments.cpp) — table of obsolete flags in current HotSpot source code.
- [Java SE 25 — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html) — `VM.metaspace`, `VM.native_memory`, and diagnostic commands.
- [Java SE 25 — java launcher and unified logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — `-Xlog` configuration and class/GC tags.
- [Oracle Java 25 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshooting-memory-leaks.html) — class loader statistics and Metaspace investigation.

**Guiding principle:** Always verify the exact JVM before passing a `-XX` flag. `MetaspaceReclaimPolicy` was only meaningful on HotSpot JDK 16–20; starting in JDK 21, the flag is obsolete and ignored. On modern JDKs, remove the old flag, let the JVM manage Metaspace, and use `jcmd`, unified logging, and Native Memory Tracking to pinpoint why memory grows before altering limits.
