# Current Configuration: Do Not Rely on the Removed Non-Generational Mode

Starting in JDK 24, Z Garbage Collector (ZGC) has only the generational mode (*Generational ZGC*). On JDK 27, enabling ZGC only requires `-XX:+UseZGC`; no flag is needed to enable generational mode. The flags `-XX:+ZGenerational` and `-XX:-ZGenerational` were removed in JDK 24, so legacy configurations still containing them will cause the JVM to refuse to start.

ZGC automatically tunes generation sizes, GC thread counts, and object promotion thresholds. JDK 27 documentation recommends starting by providing enough maximum heap for the live set and headroom required while GC runs. Add other tuning flags only when measured data indicates they solve a specific issue.

## Status and Changes Across Versions

Generational ZGC evolved through the following stages:

| Java Version | Change | Configuration Implication |
|---|---|---|
| Java 21–22 | Generational ZGC introduced as experimental and opt-in | Enabled with `-XX:+UseZGC -XX:+ZGenerational`; use this historical syntax only when maintaining those older JDKs |
| Java 23 | JEP 474 made generational mode default; non-generational mode deprecated for removal | `-XX:+UseZGC` already selected generational; `-XX:-ZGenerational` could still request the old mode but should not be used |
| Java 24 | JEP 490 removed non-generational ZGC | Generational became the sole mode; the `ZGenerational` flag was removed |
| Java 25–27 | Continues with generational-only ZGC | `-XX:+UseZGC` is the collector flag; no flag exists to switch back to non-generational mode |

As of November 29, 2026, JDK 27 is the latest GA release. JDK 27 has no change restoring non-generational mode. JDK 27 ZGC documentation explicitly confirms that `ZGenerational` was removed in JDK 24.

## Minimal Configuration on JDK 27

To run an application with ZGC:

```bash
java -XX:+UseZGC -jar app.jar
```

`-XX:+UseZGC` selects ZGC as the garbage collector. On JDK 27, this collector automatically runs in generational mode. Do not add `-XX:+ZGenerational` and do not add `-XX:-ZGenerational`.

If you want to set explicit heap limits, configure `-Xms` and `-Xmx`:

```bash
java -XX:+UseZGC -Xms2g -Xmx8g -jar app.jar
```

- `-Xms2g`: initial/minimum heap size is 2 GB.
- `-Xmx8g`: maximum heap limit is 8 GB.
- ZGC adjusts the heap within the allowed range based on live set and allocation rate.

The values above only illustrate syntax. Account for host or container RAM, memory for metaspace, thread stacks, direct buffers, native libraries, and other processes. Do not set `-Xmx` equal to all RAM visible to the application.

## Choosing `-Xmx`, `-Xms`, and `SoftMaxHeapSize`

For ZGC, `-Xmx` is the most important tuning knob. ZGC runs concurrently with the application, so the heap must hold the live set and have headroom for allocations while GC collects. If the heap is too small for the allocation rate, the application may wait for GC to reclaim memory.

`-XX:SoftMaxHeapSize` sets a soft limit less than or equal to `-Xmx`. ZGC tries to keep the heap below the soft limit, yet can exceed it up to `-Xmx` if needed to avoid stalling the application due to lack of allocation space.

Example:

```bash
java -XX:+UseZGC \
     -Xms2g -Xmx8g \
     -XX:SoftMaxHeapSize=6g \
     -jar app.jar
```

In this example, 6 GB is the soft target for the heap; 8 GB remains the hard limit. `SoftMaxHeapSize` does not replace `-Xmx` and does not guarantee the heap always stays below the soft limit.

### When Prioritizing Consistent Latency

If the environment has enough RAM and you want to avoid committing/uncommitting heap while the application runs, set `-Xms` equal to `-Xmx` and enable `AlwaysPreTouch`:

```bash
java -XX:+UseZGC \
     -Xms8g -Xmx8g \
     -XX:+AlwaysPreTouch \
     -jar app.jar
```

Setting `-Xms` equal to `-Xmx` prevents ZGC from uncommitting heap below the minimum heap level; `AlwaysPreTouch` instructs the JVM to touch memory pages before putting the heap into service. This can reduce latency variance caused by runtime memory commits, while increasing pre-reserved RAM and startup time. Apply only when the memory budget permits.

## ZGC Flags Still Supported on JDK 27

JDK 27 still documents several ZGC tuning options. Most applications should start with `-XX:+UseZGC` and size the heap first; the flags below should only be adjusted when GC logs or benchmarks prove they are needed.

| Flag | Meaning | Default per JDK 27 Docs |
|---|---|---|
| `-XX:+UseZGC` | Selects ZGC | Off if not selected |
| `-XX:ZAllocationSpikeTolerance=<factor>` | Allocation spike tolerance anticipated by ZGC | `2.0` |
| `-XX:ZCollectionInterval=<seconds>` | Maximum interval between two GC cycles; `0` disables interval-based triggering | `0` |
| `-XX:ZFragmentationLimit=<percent>` | Acceptable heap fragmentation threshold | `25` |
| `-XX:+ZProactive` | Allows ZGC to proactively run cycles when low impact is predicted | Enabled |
| `-XX:+ZUncommit` | Allows returning unused heap memory to the OS | Enabled |
| `-XX:ZUncommitDelay=<seconds>` | Time a region must remain unused before becoming eligible to uncommit | `300` seconds |

`ZUncommit` remains a valid flag in JDK 27; it was not removed alongside `ZGenerational`. Uncommitting can be disabled with `-XX:-ZUncommit`, though the JVM may retain more committed memory after load subsides. If `-Xms` equals `-Xmx`, ZGC does not shrink the heap below that minimum anyway.

## Legacy Configurations That Must Be Removed

Before JDK 24, `ZGenerational` was the flag used to select generational mode or revert to non-generational mode. JEP 490 removed non-generational mode and removed the flag itself from the JVM.

| Legacy Configuration | Status on JDK 27 | Action |
|---|---|---|
| `-XX:+UseZGC -XX:+ZGenerational` | `ZGenerational` is no longer recognized | Remove `-XX:+ZGenerational`; keep `-XX:+UseZGC` |
| `-XX:+UseZGC -XX:-ZGenerational` | Flag is no longer recognized; cannot request non-generational mode | Remove `-XX:-ZGenerational`; ZGC is always generational |
| Only `-XX:+UseZGC` expecting non-generational on new JDKs | No longer carries that meaning since JDK 24 | Understand this as how current generational-only ZGC is enabled |

Both `+ZGenerational` and `-ZGenerational` are invalid on JDK 27 because the option itself was removed, not merely because `true` or `false` values are unsupported. Whenever this flag remains in scripts, environment variables, or deployment configs, the JVM halts at startup with `Unrecognized VM option`.

Do not confuse `ZGenerational` with flags that still exist such as `ZUncommit`, `ZUncommitDelay`, `ZProactive`, or `ZAllocationSpikeTolerance`. Check documentation for the exact JDK version instead of copying an entire block of flags from an older configuration.

## Checking the Actual JDK and Accepted Flags

Before testing flags, identify the exact `java` binary the application uses. A machine may have multiple JDKs installed; results from a different `java.exe` do not prove the production configuration uses the right runtime.

```bash
java -version
```

In Windows PowerShell, use `where.exe java`; on Linux/macOS, use `which java` to inspect the executable path.

### Printing Flag Values After JVM Option Processing

`-XX:+PrintFlagsFinal` prints flag values after processing command-line arguments and JVM ergonomics. On Windows PowerShell:

```powershell
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseZGC|ZGenerational|SoftMaxHeapSize|ZUncommit'
```

On Linux/macOS:

```bash
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 \
    | grep -E 'UseZGC|ZGenerational|SoftMaxHeapSize|ZUncommit'
```

In the output, you should see `UseZGC` with value `true`. Current flags such as `SoftMaxHeapSize` and `ZUncommit` may also appear. `ZGenerational` will not appear because that flag no longer exists in JDK 27.

`PrintFlagsFinal` is useful for inspecting the final values of flags recognized by the JVM; it does not replace launching the application with the actual command line. When testing a specific option, test in an isolated verification process rather than injecting test flags into production commands.

### Testing a Removed Flag

To confirm legacy configurations are no longer accepted by the runtime, you can test separately:

```bash
java -XX:+UseZGC -XX:-ZGenerational -version
```

On JDK 27, this command must fail with a message similar to:

```text
Unrecognized VM option 'ZGenerational'
Error: Could not create the Java Virtual Machine.
```

`-XX:+ZGenerational` is likewise rejected because the same option name was removed. This is an intentional compatibility test; do not use commands containing legacy flags to start real applications.

### Confirming the Running Collector

An accepted flag does not by itself prove the application uses the intended collector if the actual command line includes additional configurations. Enable unified GC logging to verify at JVM startup:

```bash
java -XX:+UseZGC -Xlog:gc -jar app.jar
```

In the startup log, look for the line confirming ZGC, typically containing `Using The Z Garbage Collector`. Detailed logs can be written to a file:

```bash
java -XX:+UseZGC \
     -Xlog:gc*:file=gc.log:time,uptime,level,tags \
     -jar app.jar
```

Check the logs of the actual running application and cross-reference with the actual startup command. Do not rely solely on IDE settings if production runs via a service, container, or different script.

## Distinguishing Deprecated, Obsolete, and Removed Flags

Not all legacy flags behave the same way:

| Status | JVM Behavior | How to Handle |
|---|---|---|
| Deprecated | Still accepted and acted upon, but emits a warning | Plan to migrate to the replacement name/API |
| Obsolete | Still accepted but ignored, usually with a warning | Remove from config since it no longer has any effect |
| Removed | No longer recognized; JVM errors on startup | Remove the flag or replace with current documented configuration |

`ZGenerational` falls into the removed category starting in JDK 24. JDK 27 may also have other flags deprecated or obsoleted for reasons unrelated to ZGC; do not infer a flag's status merely from the `-XX` prefix.

## Process for Updating ZGC Configuration to JDK 27

1. Verify the runtime binary with `java -version` and `where java`/`which java`.
2. Search for `ZGenerational` in startup scripts, Dockerfiles, manifests, service configs, `JAVA_TOOL_OPTIONS`, and `JDK_JAVA_OPTIONS`.
3. Remove both `-XX:+ZGenerational` and `-XX:-ZGenerational` from configurations.
4. Keep `-XX:+UseZGC` to enable ZGC; do not add a generational mode selection flag.
5. Set `-Xmx` based on live set, allocation rate, and headroom; set `-Xms` or `SoftMaxHeapSize` only for specific operational goals.
6. Run `PrintFlagsFinal` to check flag values and `-Xlog:gc` to confirm the actual collector.
7. Measure throughput, pause times, allocation stalls, and memory footprint using a representative workload before changing other tuning flags.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Keeping `-XX:-ZGenerational` to disable generational mode | JDK 27 JVM refuses to start | Remove the flag; ZGC is generational only |
| Keeping `-XX:+ZGenerational` thinking the new mode must be enabled | JDK 27 JVM refuses to start | Use only `-XX:+UseZGC` |
| Assuming `ZUncommit` was also removed | Accidentally deleting a valid flag | Check JDK 27 docs; `ZUncommit` is still supported |
| Setting `-Xmx` right at the live set without allocation headroom | Application may stall waiting for GC to reclaim memory | Provide enough heap for workload and resource limits |
| Treating `SoftMaxHeapSize` as a hard cap | Heap can still grow past soft limit | Use `-Xmx` as the maximum limit |
| Checking only the default `java` on PATH | Application may actually run on a different JDK | Check the executable in the real script/service/container |
| Assuming ZGC is in use just because the JVM started | Actual collector may differ if command line differs | Inspect `UseZGC` and GC startup logs |
| Copying many tuning flags without measuring | Adds complexity or degrades latency/throughput | Start with `UseZGC`, heap sizing, and benchmarks |

## References

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — introduces generational mode as opt-in in Java 21.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — makes generational mode default in Java 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removes non-generational mode and the `ZGenerational` flag starting in Java 24.
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — generational-only ZGC, heap sizing, `SoftMaxHeapSize`, uncommit, and large pages.
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC`, remaining supported ZGC flags, distinguishing deprecated/obsolete/removed, and validating JVM flag arguments.
- [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms ZGC runs generational by default and non-generational mode was removed.