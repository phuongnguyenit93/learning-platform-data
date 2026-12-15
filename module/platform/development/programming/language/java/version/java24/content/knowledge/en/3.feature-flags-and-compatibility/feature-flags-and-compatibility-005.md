# Unlocking Experimental Options with `-XX:+UnlockExperimentalVMOptions`

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Feature Flags and Compatibility
> **Objective:** understand the role of `-XX:+UnlockExperimentalVMOptions` in the HotSpot JVM; know how to enable, inspect, evaluate, and remove an experimental option on **JDK 24**; and distinguish JVM flags from preview features, incubator modules, and standard APIs. When carrying this knowledge to newer JDKs, always verify the actual status of each flag for that version.

Java 24 includes notable changes such as Stream Gatherers, Class-File API, virtual thread improvements, AOT class loading/linking, and post-quantum cryptographic algorithms. Those changes do **not all belong to the experimental category**. In Java 24, a true example of an experimental JVM option is **Compact Object Headers (JEP 450)**. The `-XX:+UnlockExperimentalVMOptions` option allows HotSpot to accept flags classified as experimental, but it **does not automatically enable all experimental features**.

The scope of this guide is HotSpot on JDK 24; other JVMs may not accept the same `-XX` flags. Following the principle of using knowledge that remains accurate today, the lesson clearly separates syntax that still applies from status *specific to a particular JDK release*. For instance, Compact Object Headers moved from experimental in JDK 24 to a product option in JDK 25 and became enabled by default in JDK 27. Do not copy a JDK 24 configuration verbatim into a current environment.

## 1. Understanding the Three Layers: Unlock Flag, Feature Flag, and Application Behavior

In HotSpot syntax, `-XX` introduces advanced JVM options. For boolean options:

- `-XX:+FlagName`: requests enabling (`true`) a flag.
- `-XX:-FlagName`: requests disabling (`false`) a flag.
- `-XX:FlagName=Value`: sets a value for a flag taking an argument; exact syntax depends on the flag.

Specifically, `-XX:+UnlockExperimentalVMOptions` is an **unlock flag**. It merely permits configuring flags in the experimental category; to use a particular feature, you must also pass its corresponding flag.

```text
JVM startup command line (HotSpot)
                |
                v
-XX:+UnlockExperimentalVMOptions
   permits specifying experimental flags
                |
                v
-XX:+<SpecificExperimentalFlagName>
   requests enabling the chosen feature
                |
                v
JVM initializes config → checks support → launches application
```

`<SpecificExperimentalFlagName>` in the diagram is an illustrative placeholder, **not a real flag name**. Allowing a flag to be specified does not mean every machine, architecture, or JDK build supports that feature.

| Component | Effect | What Cannot Be Inferred |
| --- | --- | --- |
| `-XX:+UnlockExperimentalVMOptions` | Grants permission to **declare** HotSpot experimental flags | Does not automatically enable every experimental flag |
| `-XX:+UseCompactObjectHeaders` on **JDK 24** | Requests enabling Compact Object Headers | Cannot run if not unlocked and if the platform does not meet requirements |
| `java --version` | Confirms the Java release being invoked | Does not reveal the full JVM flag configuration of another application |
| `-XX:+PrintFlagsFinal` | Prints all flags and their final values resolved by the JVM at startup | Does not prove the application meets performance or compatibility targets |

**Project significance:** This is configuration for the **JVM process at startup**, not a Java source-code API and not a per-request runtime toggle. Every Java process (the application, forked test processes, build tools) has its own startup options.

## 2. Practical Syntax: Always Declare Flags Before the Application Entry Point

Test with an installed JDK 24 and confirm its version:

```bash
java --version
```

If you only want to check configuration without source code or a JAR file, use `-version`:

```bash
# On HotSpot JDK 24: unlock without enabling a specific feature yet.
java -XX:+UnlockExperimentalVMOptions -version

# On HotSpot JDK 24: enable Compact Object Headers.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
```

For a packaged application:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

**Order matters:** place the unlock flag **before** the experimental flag; both must appear **before** `-jar app.jar` or the `main` class name. If `-XX:+UseCompactObjectHeaders` is placed after the JAR name, it is generally passed as an application argument rather than a JVM startup option.

On HotSpot JDK 24, try running:

```bash
java -XX:+UseCompactObjectHeaders -version
```

When not unlocked, the JVM rejects the option because it is experimental. Exact message wording varies by build and vendor; the sign to recognize is the JVM reporting that the experimental flag must be unlocked. **Do not treat this command as a test on JDK 25/26/27**, since the flag's status changed in those releases.

Option parsing errors can occur before `main()` runs. Any rejected option causes startup to fail; handle this by checking the version, syntax, and flag status rather than ignoring errors.

## 3. JDK 24 Example: Compact Object Headers

### 3.1. Why Is This Feature Worth Experimenting With?

Every Java object has an *object header* storing JVM metadata, such as synchronization state or type information. In common 64-bit HotSpot implementations prior to this change, the header occupied roughly 12–16 bytes depending on configuration. **JEP 450** lets you test an 8-byte header layout aimed at reducing heap usage in applications with many small objects.

This is an optimization of **in-memory object layout**, not an application data-compression scheme, not a replacement for the garbage collector, and it requires no changes to Java classes.

```text
General illustration (not to scale)

Standard header:        [         12/16-byte header          ][data][padding]
Compact header (JDK 24):[     8-byte header      ][data][padding]
```

Actual gains depend on heap characteristics, object sizes, alignment, CPU architecture, and workload. Do not extrapolate a fixed percentage of heap reduction or throughput increase from a few-byte difference in the diagram.

### 3.2. Enabling on HotSpot JDK 24

```bash
# Baseline: JDK 24 default, Compact Object Headers disabled.
java -jar app.jar

# JDK 24 experiment: unlock and enable the specific feature.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

To observe behavior without launching an app, replace `-jar app.jar` with `-version`. To measure impact, run both configurations on the same JDK, workload, and resource limits. If using CDS or AOT alongside this layout, check **JDK 24** archive compatibility requirements; do not assume one archive can be reused across two different object layouts.

**Cases requiring thorough testing:** libraries/agents/JNI/native code that interact deeply with object layout, tightly heap-constrained systems, GC-latency-sensitive apps, and multi-architecture deployments. The JVM accepting a flag **is not** proof of system compatibility.

### 3.3. How Feature Status Changes Across JDKs

| Version | Compact Object Headers Status | Proper Understanding |
| --- | --- | --- |
| **JDK 24** | **Experimental** — JEP 450; disabled by default | To enable on HotSpot: `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` |
| **JDK 25–26** | **Product option** — JEP 519; disabled by default | Use `-XX:+UseCompactObjectHeaders` directly without the experimental unlock flag |
| **JDK 27** | **Product option, enabled by default** | Usually no enable flag is needed; `-XX:-UseCompactObjectHeaders` can still disable it, though deprecation/removal is planned later |

This table reflects release documentation up to **November 2026**. When upgrading further, verify the release notes and `java --version` of the actual runtime rather than assuming JDK 24 status still holds. A flag can transition from *experimental* to *product*, change defaults, become *obsolete*, or be removed.

## 4. Verifying Which Flags the JVM Actually Supports

### 4.1. Confirming JDK, Vendor, and HotSpot

```bash
java --version
java -XshowSettings:properties -version
```

In the output, inspect `java.version`, `java.vendor`, `java.vm.name`, and the Java path in use. Many environments have multiple JDKs installed simultaneously; terminal, IDE, CI, containers, or embedded runtimes may invoke different builds.

### 4.2. Printing Flag Status at Startup

```bash
# On JDK 24: list HotSpot flag values after unlocking.
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version

# On JDK 24: compare after requesting the feature to be enabled.
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -XX:+PrintFlagsFinal -version
```

The output is very long; on Linux/macOS, filter for the flag name:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version | grep UseCompactObjectHeaders
```

In PowerShell on Windows:

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version | Select-String "UseCompactObjectHeaders"
```

On JDK 24, look for the `UseCompactObjectHeaders` line: a tag like `{experimental}`, its enabled/disabled value, and its origin (default vs. user command line). Column formatting and `=` / `:=` notation may vary by build; reading the **actual value** matters more than memorizing a fixed output format.

If the flag is missing, **do not assume** it is an experimental flag waiting to be unlocked. It may not exist yet, may have been renamed or removed, or may only be supported by another JVM build. Check documentation for the active JDK before trying additional flags.

### 4.3. Inspecting an Application Process Rather Than Only a Test Command

`java -version` verifies a single invocation, not that a running application process started with the same flags. On a live HotSpot process, inspect its configuration with JDK diagnostic tools:

```bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
```

Replace `<PID>` with the actual process ID; angle brackets are only placeholders. These commands require appropriate process permissions and a JVM supporting diagnostic commands. `VM.flags` may display only a subset of flags; for the complete final flag list, pass `-XX:+PrintFlagsFinal` at startup or use the corresponding JDK diagnostic facility.

## 5. Distinguishing HotSpot Experimental Flags from Other Java 24 Mechanisms

This is the most common mistake when learning new features: **not every JEP announced in JDK 24 requires `UnlockExperimentalVMOptions`**.

| Mechanism Category | How to Enable / Use | Examples in **JDK 24** |
| --- | --- | --- |
| **Experimental VM flag** | `-XX:+UnlockExperimentalVMOptions` followed by the desired experimental flag | Compact Object Headers — JEP 450 |
| **Diagnostic VM flag** | `-XX:+UnlockDiagnosticVMOptions` followed by the corresponding diagnostic flag | Deep HotSpot diagnostic options |
| **Preview language/API** | `--enable-preview` at compile/run when required; with `javac`, pass `--release` for the current version | Scoped Values (JEP 487), Structured Concurrency (JEP 499) in preview status in JDK 24 |
| **Incubator API/module** | Add the appropriate module with `--add-modules`, plus compile config when needed | Vector API (JEP 489) via `jdk.incubator.vector` |
| **Standard API/feature** | Use normal product APIs or configuration; no experimental unlock required | Stream Gatherers (JEP 485), Class-File API (JEP 484), improved virtual thread `synchronized` interaction (JEP 491) |
| **Standard capability with dedicated config steps** | Follow the documented workflow/flags for that exact JDK | AOT class loading/linking (JEP 483); ML-KEM (JEP 496) and ML-DSA (JEP 497) via appropriate APIs/providers |

For a genuine **preview feature** in JDK 24, the syntactic workflow is:

```bash
javac --enable-preview --release 24 Example.java
java --enable-preview Example
```

You must use JDK 24 for that example, and `Example.java` must actually use a preview feature for enabling preview to be meaningful. Conversely, Stream Gatherers and the Class-File API were **standardized in JDK 24**: they do not require `--enable-preview`, `--add-modules`, or `-XX:+UnlockExperimentalVMOptions` merely to use those two APIs.

A practical rule: **check the JEP status and guide for the target JDK version first**, then choose the flag. Never use `--enable-preview`, `--add-modules`, and `-XX:+UnlockExperimentalVMOptions` interchangeably.

## 6. Controlled Experimentation and Rolling Back to Baseline

Because experimental mechanisms carry no product-level stability guarantee, the most effective approach is **running an experiment to gather evidence**, then deciding whether to adopt it on the active JDK.

### Step 1: Define the Hypothesis

For Compact Object Headers, a hypothesis might be: "The application retains many small objects; a compact header layout will reduce peak heap, GC frequency, or RSS." Define clear success metrics, such as live heap set, RSS, throughput, p95/p99 latency, startup time, CPU, and GC pauses. Never assume a fixed improvement percentage before measuring.

### Step 2: Establish a Reproducible Baseline

Run the system without experimental flags; record the exact JDK build, vendor, OS, architecture, container limits, `-Xms`/`-Xmx`, GC, dependency versions, and workload. In test environments, you can add appropriate unified logging:

```bash
java -Xlog:gc=info -jar app.jar
```

### Step 3: Test the Experimental Config on the Same JDK 24

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -Xlog:gc=info -jar app.jar
```

Under identical resource limits and input load, run enough iterations to avoid drawing conclusions from noisy single runs. Beyond GC logs, use JFR, profilers, observability tooling, and functional tests as appropriate. If the workload has a long warmup, measure startup and steady state separately.

### Step 4: Test Compatibility Before Broader Rollout

Pay special attention to serialization, JNI/native code, Java agents, instrumentation, memory-sensitive tooling, startup/checkpoint archives, and recovery across process restarts. Compare data against the baseline and document discrepancies. Passing functional tests does not mean the configuration yields performance gains.

### Step 5: Keep a Rollback Path and Re-Evaluate on JDK Upgrades

A clean rollback on JDK 24 is **removing** `-XX:+UseCompactObjectHeaders` from the startup command (and removing the unlock flag if no other experimental feature is active). Isolate configurations by version—for instance, testing per JDK version group in CI/staging—rather than putting both flags unconditionally in shared environment variables.

When moving to JDK 25, 26, 27, or newer, re-examine defaults and flag meanings instead of blindly keeping old flags. In particular, JDK 27 enables Compact Object Headers by default, so the effect of "enabling" it differs from JDK 24.

## 7. Common Errors and How to Analyze Them

| Symptom | Possibilities to Check | Appropriate Resolution |
| --- | --- | --- |
| JVM reports a flag is experimental and must be unlocked | Missing `-XX:+UnlockExperimentalVMOptions` when passing an experimental flag on that JDK | Only add the unlock flag if genuinely testing that feature and the JDK supports it |
| `Unrecognized VM option` | Typo, wrong JDK, wrong JVM vendor, or flag renamed/removed | Check `java --version`, release notes, `PrintFlagsFinal`, and full error text |
| Application starts, but no effect is visible | Unlocked without enabling the feature flag; flag placed after `-jar`; or effect is small | Inspect the process command line, final flag values, and measured metrics |
| Works on dev machine, fails in CI/container | Different JDK/vendor/architecture/startup config | Pin the test runtime, inspect the image, and check the real startup command |
| A formerly "experimental" flag no longer needs unlocking on a newer release | The flag was promoted to a product option | Remove unnecessary unlock, check the new status, and re-benchmark |
| Passed `--enable-preview` yet HotSpot experimental flag still fails | Preview and HotSpot experimental are two independent mechanisms | Choose the right category of flag; do not enable both indiscriminately |
| Config has no effect during tests | Forked test processes have separate JVM arguments | Pass the flags to the actual test-runner JVM and verify that process |

**Important scope reminder:** `-XX:+UnlockExperimentalVMOptions` is not a mechanism to "bypass all JVM safety checks". It simply permits declaring a subset of HotSpot flags. Enabling a specific flag can still alter runtime behavior or impact performance/compatibility and must be verified against your actual workload.

## 8. Short Practice Lab

This lab assumes **HotSpot JDK 24**. If using JDK 25 or newer, read the version-change table in section 3.3 first; do not use those results to infer JDK 24 behavior.

1. Run `java --version` and record the version/vendor/VM. Explain why the JDK on a developer workstation may differ from the JDK inside a container.
2. Run `java -XX:+UseCompactObjectHeaders -version`. Explain why the JVM rejecting the flag before unlocking is expected on JDK 24.
3. Run `java -XX:+UnlockExperimentalVMOptions -version` and then `java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version`. Explain the difference between **permitting a flag** and **enabling a flag**.
4. Use `-XX:+PrintFlagsFinal` to locate `UseCompactObjectHeaders` and observe its value when disabled vs. enabled. Describe how to check the same thing on a live application process with `jcmd`.
5. Design a baseline-vs-experimental comparison for an application holding many small objects. Specify at least two performance metrics and two compatibility test categories.
6. If migrating the application to JDK 27, explain why you should not keep the JDK 24 flag pair merely because "it worked fine before".

**Self-check questions:**

- Why does adding only `-XX:+UnlockExperimentalVMOptions` not activate Compact Object Headers on JDK 24?
- How does `-XX:+UnlockDiagnosticVMOptions` differ from the experimental unlock flag?
- Why cannot `--enable-preview` replace `-XX:+UnlockExperimentalVMOptions`?
- How do you verify which flags are applied to a real running application's JVM?
- When upgrading to a newer JDK, what should you check before keeping or removing a JVM flag?

## 9. Official Reference Sources

The following documents provide syntax and per-release status. When applying to a project today, prioritize documentation **matching your actual JDK and vendor**, even if an older blog claims a feature is "still experimental".

- [Oracle JDK 24 — `java` command: advanced options](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `-XX` syntax, `UnlockExperimentalVMOptions`, `PrintFlagsFinal`, `--enable-preview`.
- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): experimental flag enabling Compact Object Headers and notes on CDS archives in release 24.
- [OpenJDK JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): technical goal and status in JDK 24.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) and [OpenJDK JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): promotion from experimental to product.
- [Oracle — JDK 27 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): Compact Object Headers enabled by default in JDK 27.
- [OpenJDK — JDK 24 project/JEP list](https://openjdk.org/projects/jdk/24/): exact classification of standard, preview, and incubator changes in release 24.

**Target outcome:** use `-XX:+UnlockExperimentalVMOptions` strictly within scope **if and only if** the running JDK requires unlocking a specific experimental flag; verify the flag actually takes effect, measure performance/compatibility, and adjust configuration as status evolves across Java releases.
