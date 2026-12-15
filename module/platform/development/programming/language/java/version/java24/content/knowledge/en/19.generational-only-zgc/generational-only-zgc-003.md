# Impact of the Change on the Legacy ZGenerational Option

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** ZGC Is Now Generational-Only.
>
> **Objectives:** understand how `-XX:ZGenerational` changed from JDK 21 through JDK 27; distinguish **ZGC mode** from **garbage collector selection**; fix legacy JVM configurations without breaking application startup; configure and verify Generational ZGC properly on JDK 24+.

**Current applicable takeaway:** **JEP 490 — ZGC: Remove the Non-Generational Mode** was integrated in **JDK 24**. Since then, ZGC **only has generational mode**: to select this collector, use **`-XX:+UseZGC`**, and do not add `-XX:+ZGenerational` or `-XX:-ZGenerational`. `ZGenerational` has been removed from supported options. Some HotSpot JDK 24/25 builds still accept the old flag merely to **warn and ignore it**; on newer JDKs such as 26/27, the flag can cause an **`Unrecognized VM option 'ZGenerational'`** error right at startup. Therefore, **removing the old flag from deployment configurations** is the right solution, rather than relying on temporary compatibility warnings.

This is a **runtime/GC change**, not a Java language, preview, or incubator feature. `--enable-preview` is not required, no source code changes are needed solely for JEP 490, and `javac --release` does not control the GC's generational mode.

## 1. Understanding Two Independent Choices

There are two separate questions to answer:

1. **Does the application use ZGC?** `-XX:+UseZGC` instructs HotSpot to select the Z Garbage Collector.
2. **If ZGC is used, does ZGC run generational or non-generational?** On **JDK 24+**, the answer is always **generational**, because non-generational has been removed.

```text
               HotSpot GC Selection
                       │
       ┌───────────────┴────────────────┐
       │                                │
  -XX:+UseZGC                     Other GC / JVM default
       │                           (e.g., G1 depending on JDK)
       │
       ▼
  JDK 24+:
  GENERATIONAL ZGC ONLY
       │
       ├─ Young generation
       ├─ Old generation
       └─ Collector self-tunes to workload

  No "non-generational ZGC" branch remains
  No need for -XX:±ZGenerational
```

**Dangerous confusion:** "Generational ZGC is the default since JDK 23" **does not** mean "ZGC is the default collector for every JVM." If `-XX:+UseZGC` is not specified, the JVM selects a garbage collector based on runtime policy, machine type, and active flags. **Once ZGC is selected**, it operates generationally on JDK 24+.

## 2. Timeline: JEP 439 → 474 → 490

| Version | Technical Milestone | Default **Once ZGC Is Selected** | `ZGenerational` Status |
| --- | --- | --- | --- |
| **JDK 21** | **JEP 439 — Generational ZGC** introduced | **Non-generational** | `-XX:+ZGenerational` enabled generational; `-XX:-ZGenerational` selected the old mode |
| **JDK 22** | Both modes continued to exist | **Non-generational** | Flag still used to select between the two modes |
| **JDK 23** | **JEP 474 — Generational Mode by Default** | **Generational** | `+ZGenerational` no longer needed; `-ZGenerational` selected the old mode but was **deprecated for removal** |
| **JDK 24** | **JEP 490 — Remove the Non-Generational Mode** | **Generational only** | Option **removed**; some HotSpot builds still warn and ignore the flag for compatibility |
| **JDK 25** | Continues generational-only | **Generational only** | Some HotSpot builds still ignore the old flag with a warning; not a guaranteed contract |
| **JDK 26–27** | Continues generational-only | **Generational only** | Current HotSpot builds can **reject** `+/-ZGenerational` with an `Unrecognized VM option` error |

The JDK 21–23 rows explain **historical context when reading legacy configurations**, **not a recommendation to continue using non-generational mode**. Choose a vendor-maintained runtime and test against the specific release.

### 2.1. Why Remove Non-Generational?

Generational collectors exploit a common property of many Java programs: **most objects die young**, while a smaller subset lives longer. By separating objects into **young** and **old generations**, ZGC can process short-lived objects more frequently without repeatedly performing equivalent work across the entire heap.

JEP 490 removes the now-redundant non-generational branch to reduce the cost of maintaining and testing two algorithm sets in HotSpot. Standardizing on a single implementation lets the development team focus on optimizing Generational ZGC. **It does not promise that every workload will reduce latency, CPU, or RSS** compared to the removed old mode; real applications still need benchmarking.

## 3. Exact Meaning of `+` and `-` in the Old Flag

On older JVMs that supported the flag:

```bash
# HISTORICAL JDK 21/22: select Generational ZGC.
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar

# HISTORICAL JDK 21–23: select Non-generational ZGC.
java -XX:+UseZGC -XX:-ZGenerational -jar app.jar
```

The `+` sign enables a boolean flag, and `-` disables it. **However**, the commands above **are not configurations to use for JDK 24 and later** because the `ZGenerational` option itself has been removed.

Current syntax:

```bash
# JDK 24+ and modern JDKs: ZGC is generational-only.
java -XX:+UseZGC -Xms256m -Xmx1g -jar app.jar
```

If you want the JVM to select a GC automatically, **remove `-XX:+UseZGC`**, rather than adding `-XX:-ZGenerational`. The old flag only ever chose a **mode within ZGC**, not G1, Serial GC, or Parallel GC.

### 3.1. How Should Each Old Configuration Be Fixed?

| Old Configuration | Issue Starting JDK 24+ | Replacement on JDK 24+ |
| --- | --- | --- |
| `-XX:+UseZGC -XX:+ZGenerational` | Redundant generational flag, already removed | **`-XX:+UseZGC`** |
| `-XX:+UseZGC -XX:-ZGenerational` | Requests a mode that no longer exists | **`-XX:+UseZGC`**; re-test performance |
| `-XX:+ZGenerational` without `UseZGC` | Meaningless/unsupported flag; does not select ZGC | Remove `ZGenerational`; decide collector separately |
| `-XX:-ZGenerational` to "boost throughput" | Old mode is gone; outdated tuning tip | Measure current ZGC and other supported GCs |
| `-XX:+UseZGC` | Already selects ZGC properly | **Keep as is**, but test memory/latency on the new JDK |
| No collector flag | JVM chooses GC automatically | No change needed for JEP 490; verify which GC was selected |

Specifically for `-XX:-ZGenerational`: there is **no equivalent option** to retain non-generational ZGC on JDK 24+. If a workload previously depended on that mode, re-evaluate collector selection policy on a supported JDK release.

## 4. Why Can a Removed Configuration Still Start Up Sometimes?

HotSpot VMs may keep a flag in an **obsolete** list for a period of time solely to emit a compatibility warning when encountering the old option. **This does not mean the non-generational feature still exists**.

Actual observations may vary by release/build:

```text
JDK 24/25 (some builds):
  OpenJDK ... warning:
  Ignoring option ZGenerational; support was removed in 24.0

JDK 26/27 (current builds):
  Unrecognized VM option 'ZGenerational'
  Error: Could not create the Java Virtual Machine.
```

Both examples are **illustrative message formats**, not exact strings every JVM vendor must print identically. Some builds emit warnings, while others reject the option as unrecognized. When a warning occurs, the JVM still **runs Generational ZGC** when `UseZGC` is enabled, regardless of whether `+` or `-` was passed to `ZGenerational`.

**Safe rule for CI/CD:** builds must completely eliminate the `ZGenerational` string from **effective JVM options**. Successful startup on JDK 24/25 **does not guarantee** the same configuration will start on JDK 26/27.

### 4.1. Quick Check Without an Application

```bash
# Use the exact java binary of the target JDK.
java --version

# CORRECT: selects Generational ZGC and prints GC info.
java -XX:+UseZGC -Xlog:gc=info -version
```

The log line can confirm the collector is `The Z Garbage Collector`; on JDK 24+, it only has generational mode. `-XX:+ZGenerational` is not needed to achieve this.

Only in a **test environment**, you can run the following command to observe differences across Java versions (do not use as a production command):

```bash
# LEGACY COMMAND TO TEST FLAG COMPATIBILITY, NOT RECOMMENDED.
java -XX:+UseZGC -XX:-ZGenerational -version
```

If it prints a warning and continues, **do not conclude that non-generational mode is still supported**. If the JVM rejects it, remove the old flag from where the configuration is assembled. Do not add `-XX:+IgnoreUnrecognizedVMOptions` to "hide" errors in production: it can mask other critical JVM configuration mistakes.

## 5. How Does Generational ZGC Work?

Generational ZGC is a **low-latency**-focused garbage collector that performs most heavy work concurrently with application threads. "Generational" means distinguishing objects by age to concentrate more collection cycles on short-lived objects.

```text
     Object is allocated
             │
             ▼
       YOUNG GENERATION
             │
       ├─ dies early → collected
       │
       └─ survives eligible GC cycles
                  │
            tenuring / aging
                  │
                  ▼
           OLD GENERATION
                  │
            longer-lived
                  │
                  ▼
        collected when needed
```

ZGC tracks references and maintains metadata so collection proceeds safely while the application continues running. When appropriate, **minor collections** focus on the young generation; **major collections** cover a broader scope, including the old generation. The JVM adjusts generation sizes, GC thread counts, and aging thresholds according to load.

**Do not assume:** "young = a fixed RAM region," "old = never collected," or "major GC = always pauses the entire application for a long time." ZGC uses its own concurrent mechanisms, and GC definitions and logs must be interpreted according to the collector itself.

### 5.1. Why Is Generational Usually Helpful?

For HTTP request-processing workloads:

- Many `String`s, DTOs, buffers, and small collections live only for a single request.
- Sessions, caches, and application metadata may live for minutes or hours.
- If the system had to repeatedly process the entire pool of long-lived objects in every cycle, collector overhead could be high.
- Tracking young/old lets the collector focus resources on the area generating the most garbage.

In return, tracking generations and inter-generational references also **costs CPU, metadata, and barrier work**. Do not treat Generational ZGC as "free" or the fastest choice for every workload, especially when an application is CPU-bound or tightly memory-constrained.

## 6. Two Kinds of "Default" Easy to Confuse

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "Since JDK 23, **when using ZGC**, generational is the default mode." | **True** | JEP 474 changed the default mode inside ZGC |
| "Since JDK 24, **only generational ZGC remains**." | **True** | JEP 490 removed non-generational mode |
| "Since JDK 24, every Java application runs ZGC automatically." | **False** | The JVM still picks a GC by policy/default without `-XX:+UseZGC` |
| "`-XX:+UseZGC` is enough to select Generational ZGC on JDK 24+." | **True** | No `ZGenerational` needed |
| "`-XX:-ZGenerational` on JDK 24+ switches to G1." | **False** | The option was removed, and it was never a GC selector |
| "`-XX:+ZGenerational` should still be kept because JDK 25 only warns." | **False** | Compatibility warnings are not a stable API, and newer JDKs can reject it |

The historical details here serve **to read legacy configurations for removal**, not to reuse non-generational ZGC.

## 7. A Minimal Still-Valid ZGC Configuration

Example for a HotSpot JDK 24+ JVM service:

```bash
java -XX:+UseZGC \
     -Xms512m \
     -Xmx2g \
     -Xlog:gc*:file=gc.log:time,uptime,level,tags \
     -jar service.jar
```

Explanation:

- `-XX:+UseZGC`: selects the collector; it is **always generational** in JDK 24+.
- `-Xms512m`: sets initial/minimum heap according to the option and implementation.
- `-Xmx2g`: upper limit of the Java heap; this is a **primary tuning lever** for ZGC.
- `-Xlog:gc*`: writes GC logs to verify collection, inspect cycle causes, and track heap usage.
- `gc.log`: requires write permissions and an appropriate production log rotation policy.

This is a **heap size example**, not a default recommendation for every service. Choose `-Xmx` based on **live set**, allocation rate, p99 latency, concurrency, and total memory/container limits. ZGC needs **headroom** so allocation can proceed while collection runs; a heap too tight against the live set can force the application to wait due to memory exhaustion.

### 7.1. `SoftMaxHeapSize` Is Not a Replacement for `ZGenerational`

```bash
java -XX:+UseZGC -Xms512m -Xmx2g \
     -XX:SoftMaxHeapSize=1536m \
     -jar service.jar
```

`-XX:SoftMaxHeapSize` is a **soft target**: ZGC tries to keep the heap below that level, but is permitted to exceed it up to `-Xmx` when needed to avoid allocation stalls. It **does not** pin the size of the young or old generation and **does not** enable non-generational mode. The value should be chosen via measurement, not set automatically to a fixed percentage.

### 7.2. `ZUncommit` Is a Different Feature, Not a Removed Flag

According to Oracle JDK 24 documentation, ZGC can return unused heap regions to the OS. This mechanism is controlled via `ZUncommit` and `ZUncommitDelay`:

```bash
# Optional when targeting specific latency/memory goals, not mandatory.
java -XX:+UseZGC -Xms512m -Xmx2g \
     -XX:-ZUncommit -jar service.jar
```

**Distinguish:** **`ZGenerational` has been removed**, whereas **`ZUncommit`** is a different ZGC option still documented in JDK 24 and newer releases. Do not blindly delete every flag starting with `Z` when upgrading JDKs.

If `-Xms` equals `-Xmx`, uncommitting heap below `-Xms` will not occur. Combining `-Xms = -Xmx` with `-XX:+AlwaysPreTouch` can be useful for workloads prioritizing ultra-low latency, at the cost of **startup time and memory commitment**. Measure rather than applying by default.

## 8. Java Application Example for Practicing GC Verification

The following program uses no new APIs, preview features, or external dependencies. It allocates a batch of short-lived objects while retaining a small number of objects to simulate a workload with two lifetime groups.

**File:** `ZgcFlagMigrationDemo.java`

```java
public class ZgcFlagMigrationDemo {
    private static volatile Object retained;

    public static void main(String[] args) {
        int blocks = args.length == 0
                ? 10_000 : Integer.parseInt(args[0]);

        // Retain roughly 2 MiB of data when the loop finishes.
        byte[][] ring = new byte[32][];
        long checksum = 0;

        for (int i = 0; i < blocks; i++) {
            byte[] data = new byte[64 * 1024];
            data[0] = (byte) i;

            // The old object in this slot becomes garbage.
            ring[i % ring.length] = data;
            checksum += data[0] & 0xff;
        }

        retained = ring; // Prevent the optimizer from eliminating the live reference.
        System.out.println("blocks=" + blocks
                + ", checksum=" + checksum);
    }
}
```

Compile at a stable source level:

```bash
javac --release 21 ZgcFlagMigrationDemo.java
```

Run with an actual **JDK 24 or newer JVM**:

```bash
java -XX:+UseZGC \
     -Xms128m -Xmx256m \
     -Xlog:gc*=info \
     ZgcFlagMigrationDemo 10000
```

When `blocks=10000`, the total `byte[]` arrays allocated in the loop amount to about **625 MiB** (excluding headers and other arrays), while `ring` retains only the last 32 arrays. This gives the GC an opportunity to run when the heap is capped at 256 MiB. **No specific count** of minor/major cycles or pause durations can be guaranteed: JIT, collector, heap ergonomics, OS, system load, and runtime timing all affect behavior.

If you do not observe the expected GC activity, increase the workload in a **controlled test environment**, inspect heap logs, and avoid drawing collector performance conclusions from a single run.

### 8.1. Running the Same Bytecode on Two JDK Versions

You can use the same `.class` file compiled with `--release 21` to test JDK 21 and 24/25/26/27, provided the runtime and modules are compatible. Match the flags **per version**, rather than sharing an obsolete flag set:

```bash
# Historical: only if NEEDING to study Generational ZGC on JDK 21.
# DO NOT use this pattern on JDK 24+.
java -XX:+UseZGC -XX:+ZGenerational ZgcFlagMigrationDemo

# JDK 24+: no ZGenerational.
java -XX:+UseZGC ZgcFlagMigrationDemo
```

The goal is to verify **startup capability and program output**, not to assume performance differences between two JDKs stem solely from JEP 490. Those JDKs contain many other compiler, GC, and runtime changes.

## 9. Finding Old Flags Where Configurations Actually Take Effect

`ZGenerational` rarely lives in Java source code. It can come from entrypoints, containers, service managers, deployment charts, or the JVM environment.

| Places That May Contain Flags | Example | Risk |
| --- | --- | --- |
| Shell launch script | `java -XX:+ZGenerational ...` | Old scripts carried over to a new JDK |
| `JAVA_TOOL_OPTIONS` | Env automatically read by the VM | Affects multiple Java processes and JNI launches |
| `JDK_JAVA_OPTIONS` | Env read by the Java launcher | Injects flags invisible in the main script |
| `JAVA_OPTS`/`JVM_OPTS` | **Application-convention** variables, not standard JVM options | Entrypoint/service scripts may inject options from these variables |
| Dockerfile / Compose | `ENV ...`, `command:`, `entrypoint:` | Old layers still carry the flag after updating the base image |
| Kubernetes / Helm | `env:`, `args:`, values templates | Shared deployment templates across multiple services |
| Systemd | `ExecStart`, `Environment`, EnvironmentFile | Service restarts on hosts with newer versions can fail |
| Maven/Gradle/JVM test forks | Surefire `argLine`, Gradle `jvmArgs`, IDE Run Configuration | Build succeeds but tests or application fail to run |
| Monitoring/agent launchers | Wrapper/daemon flags | Flags assembled from places rarely inspected |

Note: `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS` are two JDK mechanisms with distinct behaviors; `JAVA_OPTS` takes effect only if the entrypoint or build tool **reads it explicitly**. `JAVA_OPTS` should not be treated as a standard Java system property.

### 9.1. Searching Configuration Code Owned by Your Team

Example run inside your **project's** deployment configuration directories:

```bash
# Linux/macOS:
grep -R -n -- 'ZGenerational' ./deploy ./scripts ./config
```

On PowerShell:

```powershell
Get-ChildItem .\deploy, .\scripts, .\config -File -Recurse |
    Select-String -Pattern 'ZGenerational'
```

Adjust paths to match your actual project. **Do not edit only a `Dockerfile`** if a Helm chart still injects `ZGenerational` at runtime. In a deployment, compare the **effective command line** and final environment variables inside the running process.

Do not leak secrets/tokens from the environment into CI logs merely to search for flags. Only identify where `ZGenerational` is set and which JDK release is actually used.

## 10. Diagnosing Startup Warnings or VM Errors

### 10.1. Checking the Actual Runtime

```bash
java --version

# Check which collector is selected when running a simple process.
java -XX:+UseZGC -Xlog:gc=info -version
```

If running in Docker/Kubernetes, **execute this against the deployed image/runtime**, not just a developer laptop. `java --version` on a build machine can differ from the container's JVM, a server-launched JVM, or a Gradle test worker.

On HotSpot, you can inspect a live process:

```bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

`<PID>` is a **placeholder**; replace it with the PID of the Java process being diagnosed. Output can vary by build/JDK; `VM.command_line` may not show every environment flag if an application launcher transforms options itself. Combine checks across effective configuration, startup stderr, and GC logs.

### 10.2. Symptom Troubleshooting Matrix

| Observation | Likely Cause | Action |
| --- | --- | --- |
| `Ignoring option ZGenerational; support was removed in 24.0` | VM still has a compatibility parser, **ignores old flag** | **Remove flag** immediately; do not wait until the runtime rejects it |
| `Unrecognized VM option 'ZGenerational'` | Newer runtime no longer recognizes the option | Remove both `+ZGenerational` and `-ZGenerational` from all sources |
| JVM starts, but application demands non-generational | That mode **does not exist** as of JDK 24 | Redesign GC policy/benchmarks; do not look for an equivalent replacement flag |
| `Using The Z Garbage Collector` missing from `-Xlog:gc` | JVM is not using ZGC or log config differs | Verify `-XX:+UseZGC`, version, logs, and effective flags |
| JVM reports conflicting GC options | Multiple collectors like G1 and ZGC selected together | Select exactly **one** GC for the target configuration |
| GC latency/RSS changed after JDK upgrade | Workload, heap ergonomics, or VM changed, not necessarily `ZGenerational` | Compare metrics and GC logs across builds |
| Build PASSES but deploy FAILS | Compilation does not validate production process VM flags | Add a startup smoke test with effective VM options |

**Not recommended:** adding `-XX:+IgnoreUnrecognizedVMOptions` across the production fleet as a workaround. This can hide typos in other GC, memory, or security options. Manage flags by version, remove unsupported options, and let the JVM surface real configuration errors.

## 11. Optimizing the Heap After Removing the Flag: Measure Instead of Hunting for a Replacement Mode

When an application moves from JDK 21/22 non-generational ZGC to JDK 24+, **the GC mechanism has changed**. Removing `-ZGenerational` is mandatory, and performance must also be evaluated:

1. **Live set:** bytes of objects remaining alive after a GC cycle finishes.
2. **Allocation rate:** how fast new objects are allocated; are there spikes?
3. **Heap headroom:** free space available for application allocations while GC runs concurrently.
4. **Allocation stalls:** are application threads waiting for GC to free space?
5. **CPU competition:** do GC threads and application threads contend for CPU in a container with a small quota?
6. **Target latency:** p95/p99/p99.9 matter more than "average pause" in latency-sensitive services.
7. **Memory footprint:** committed heap, RSS, native memory, and cgroup limits are not identical.

### 11.1. Three Illustrative Configurations (Not Prescriptive Defaults)

```bash
# A: Simple baseline for a 2 GiB heap service.
java -XX:+UseZGC -Xmx2g -jar app.jar

# B: Soft target below the hard cap, leaving room for spikes.
java -XX:+UseZGC -Xms512m -Xmx2g \
     -XX:SoftMaxHeapSize=1536m -jar app.jar

# C: Prioritizing latency, avoiding frequent heap uncommit.
java -XX:+UseZGC -Xms2g -Xmx2g \
     -XX:+AlwaysPreTouch -jar app.jar
```

Compare the same application, same JVM build/OS/CPU, same memory quota, concurrency, and workload. **Configuration C** consumes/commits more memory from startup; it is not suitable by default for scale-to-zero environments or RAM-constrained containers. **B** does not guarantee RSS stays under 1.5 GiB because the soft heap limit is not a total process memory cap.

### 11.2. ZGC Is Not Always the Best Choice

Generational ZGC places high priority on **low latency** and expanding concurrent work. For an application prioritizing **throughput** or memory footprint over tail latency, G1, Parallel GC, or another JVM-supported GC may be more appropriate.

Do not switch collectors simply because `ZGenerational` was removed. Decisions must be grounded in SLOs, workload, CPU/memory budgets, and benchmarks. If switching from ZGC to G1, use `-XX:+UseG1GC` per the target runtime docs and **remove `-XX:+UseZGC`**, never using `-XX:-ZGenerational`.

## 12. Multi-JDK CI/CD Testing to Prevent Regressions

Suppose a team runs both JDK 21 and JDK 25/27 during an upgrade phase. **Do not force a single legacy flag set across both** if those flags mean different things across releases.

```text
             Source / application artifact
                         │
               Select target runtime
                         │
              ┌──────────┴───────────┐
              │                      │
       Legacy JDK 21            JDK 24+
      (if still used)         (new strategy)
              │                      │
  choose GC mode per          -XX:+UseZGC
  explicit requirement        no ZGenerational
              │                      │
              └──────────┬───────────┘
                         │
          Startup smoke test + GC log
                         │
            API/integration/load test
                         │
             Deploy and monitor SLO
```

### 12.1. Automation Checklist

- **Record actual JDK runtime:** run `java --version` inside every runtime image/runner, not just the build host.
- **Check flag text:** forbid `ZGenerational` in deployment templates/env targeting JDK 24+.
- **Startup test:** run a short Java command using the exact production JVM flags; catch `Unrecognized VM option`.
- **Collector check:** enable `-Xlog:gc` in a test environment; verify ZGC is selected if required.
- **Keep codebase GC-mode independent:** compile once with an appropriate `--release` and test on target JVMs; do not turn runtime flags into compiler flags.
- **Monitor performance:** keep load generator, traffic mix, data, and container limits identical; record heap, pause metrics, allocation stalls, CPU, and p99.
- **Review vendor release notes:** the fact that an obsolete flag still triggers a warning/ignore is not a contract guaranteed in newer releases.
- **Security/operations:** keep images/runtimes on security-patched lines, with rollback plans and post-rollout GC observation.

### 12.2. Example of Selecting Flags by JDK Version

In deployment management, a maintainable approach is keeping separate configurations:

```text
java21-options.conf   → flags effective on JDK 21
java25-options.conf   → -XX:+UseZGC -Xmx...
java27-options.conf   → -XX:+UseZGC -Xmx...
```

Once targeting only JDK 24+, **simplify to a single flag set without `ZGenerational`** and test against the exact vendor/version. If JDK 21 still needs support during transition, manage that branch's configuration explicitly with a retirement plan, and prevent old flags from leaking to newer JDKs via `JAVA_TOOL_OPTIONS`.

## 13. Misconceptions to Remove from Older Documentation

| Outdated Statement | Correction |
| --- | --- |
| "Enable Generational ZGC on modern Java with `+UseZGC +ZGenerational`." | **JDK 24+: `-XX:+UseZGC` is sufficient** |
| "To revert to classic ZGC, set `-ZGenerational`." | **Impossible**: non-generational was removed in JDK 24 |
| "Java 24 still supports two modes because the old flag emits a warning." | Warnings may just be the **obsolete flag** detection mechanism |
| "Since JDK 24 removed the flag, every 24/25 build crashes immediately if passed." | Inaccurate: some builds **ignore with a warning**, while newer releases can fail |
| "Omitting `ZGenerational` means reverting to non-generational." | **False**: JDK 24+ ZGC is always generational |
| "Generational ZGC is the default GC for every Java application." | **False**: distinguish GC selection from ZGC's internal mode |
| "All flags starting with `Z` have been removed." | `ZUncommit`, `ZUncommitDelay`, and other ZGC options remain applicable |
| "`-XX:+IgnoreUnrecognizedVMOptions` is a good upgrade solution." | **Remove obsolete options** instead of disabling JVM flag validation |
| "Simply choosing ZGC lowers every p99 without needing more RAM." | Requires **headroom** and benchmarking; the collector has its own CPU/memory costs |

## 14. Self-Assessment Questions and Exercises

**Exercise 1 — Reading the compatibility table.** State the status of `ZGenerational` on JDK 21, 22, 23, 24, and 27. Explain why "recognized but ignored" differs from "supported and effective."

**Exercise 2 — Fixing a launch script.** A script contains:

```bash
java -XX:+UseZGC -XX:+ZGenerational -Xmx4g -jar api.jar
```

Rewrite it for JDK 25/27 while still selecting ZGC. State why `--enable-preview` is not needed.

**Exercise 3 — Handling the removed mode.** A legacy service ran JDK 23 with `-XX:-ZGenerational` and good throughput. When moving to JDK 26, what should be done beyond removing the flag to determine appropriate collector/heap settings?

**Exercise 4 — Finding hidden flags.** A container runs fine when invoking `java --version` on the host, yet fails with `Unrecognized VM option ZGenerational` in Kubernetes. List the order to inspect the Dockerfile, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, Helm values, and entrypoint.

**Exercise 5 — Verifying Generational ZGC.** Run `ZgcFlagMigrationDemo` on JDK 24+ with `-XX:+UseZGC -Xlog:gc*`, read the GC logs, and explain why you will not necessarily see a predetermined count of minor/major collections.

**Exercise 6 — Heap headroom.** For a service with a 1.5 GiB live set and sudden allocation spikes, compare the meaning of `-Xmx=2g`, `-Xmx=4g`, and `SoftMaxHeapSize`. Explain why soft max does not replace a hard memory limit.

**Exercise 7 — Distinguishing Java compiler and JVM.** Why does `javac --release 21` not make JVM 27 accept `-XX:-ZGenerational`? Which layer determines the meaning of GC flags?

**Exercise 8 — Migration checklist.** Write a pipeline test ensuring no image targeting JDK 24+ contains `ZGenerational`, starts with the intended GC, and does not violate the p99 latency SLO after upgrade.

## 15. Official Sources and Version-Specific Verification Data

1. [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): generational mode introduced in Java 21, initially as an opt-in option.
2. [OpenJDK JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): switched ZGC's default mode in Java 23; deprecated non-generational mode.
3. [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): removed non-generational mode in Java 24.
4. [Oracle JDK 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): confirms `ZGenerational` was removed; `-Xmx`, `SoftMaxHeapSize`, `ZUncommit`/delay, large pages, and tuning guidance remain applicable.
5. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 490 in JDK 24, distinct from preview features.
6. [Oracle JDK 23 — Available Collectors](https://docs.oracle.com/en/java/javase/23/gctuning/available-collectors.html): historical documentation confirming JDK 23 defaulted to generational with the old mode deprecated, for understanding migration only.
7. [Oracle JDK 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-and-components.html): continues noting the removal of non-generational ZGC at JDK 24.
8. [Oracle JDK 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): selecting the collector with `-XX:+UseZGC` along with supported ZGC tuning flags.
9. [Inside Java — Introducing Generational ZGC](https://inside.java/2023/11/28/gen-zgc-explainer/): describes generational principles, memory headroom, and GC measurement methodology.
10. [JDK 24/25/26/27 — Sample Output Across Real JVMs](https://ankurm.com/git.app/asmhatre/javademos/src/branch/main/docs/output/88-zgc-generational.txt): example showing some builds warn/ignore `ZGenerational` in JDK 24/25 while rejecting it in 26/27. Use as **per-build** observational data, not a substitute for official specifications.

**Takeaway:** since **JDK 24**, ZGC is **generational-only**. **Keep `-XX:+UseZGC`, completely remove `-XX:±ZGenerational`** from configurations targeting JDK 24+, and check both warnings and startup failures on the target runtime. There is no "equivalent non-generational mode" to re-enable. After removing the flag, test ZGC on real workloads with **heap headroom, GC logging, tail latency, CPU, and memory usage**, rather than relying on tuning formulas from a removed mode.
