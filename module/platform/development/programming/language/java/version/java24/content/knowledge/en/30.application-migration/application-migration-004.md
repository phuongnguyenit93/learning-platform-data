# Auditing Removed, Obsolete, and Default-Changed JVM Flags

> **Chapter:** Upgrading Applications to Java 24 — **JAVA_VERSION_JAVA24**. This lesson provides a workflow for auditing **JVM startup options**, handling **removed**, **obsolete**, **deprecated** flags, and **changed defaults** when migrating an application from an older JDK to Java 24, while preparing compatibility with current JDKs through **JDK 27 (November 2026)**. The goal is not to copy the old set of JVM tuning flags verbatim, but to retain settings that still add value, test real-world impact, and build a repeatable upgrade process.

**Update status:** Java 24 removes the launcher options `-t`, `-tm`, `-checksource`, `-cs`, `-noasyncgc`, and `-Xfuture`; **ZGC is now generational-only (JEP 490)**; **the Security Manager cannot be re-enabled (JEP 486)**. Another group of options is only **deprecated**, continuing to work in JDK 24. By JDK 27, some options in that group have been removed, `UseCompressedClassPointers` has become **obsolete** (recognized but ignored), **G1** has become the default GC in all environments (JEP 523), and **Compact Object Headers** are enabled by default (JEP 534). The conclusions below are grounded in **version-specific** Oracle/OpenJDK documentation and should not be applied mechanically to every JVM vendor.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **removed**, **obsolete**, **deprecated**, **deprecated for removal**, **experimental**, and **default changed**.
2. Audit **all sources constructing the JVM command line**: startup scripts, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, `@argument-file`, containers, test runners, IDEs, and Java child processes.
3. Identify flags removed in **JDK 24**, replace deprecated launcher aliases, and avoid confusing **warnings** with **startup failures**.
4. Recognize additional **JDK 25–27** changes, especially `UseCompressedClassPointers`, class verification flags, and JVMCI.
5. Understand default changes involving **ZGC**, **G1**, **object headers**, **locking**, and **Security Manager**.
6. Use `java -XX:+PrintFlagsFinal -version`, `-XX:+PrintCommandLineFlags`, `jcmd ... VM.flags`, and `VM.command_line` to verify which configuration the JVM actually uses.
7. Write a Java program to inspect select VM flags programmatically instead of assuming documented options took effect.
8. Design CI smoke tests, A/B experiments, and a rollback plan when upgrading a service from JDK 21/23 to JDK 24 or later.
9. Avoid masking misconfigurations with `-XX:+IgnoreUnrecognizedVMOptions` or enabling experimental flags indiscriminately.
10. Build an audit table of flags to remove, replace, re-benchmark, or track in subsequent updates.

**Prerequisites:** Familiarity with the `java` launcher and basic `-XX` options, plus access to JDK 24 or newer. Examples are **illustrative commands to run in your test environment**, not pre-measured benchmarks; replace `app.jar`, `<PID>`, and paths to match your system. No tools outside the JDK are required for the core workflow.

## 2. Six JVM Option States: Do Not Lump Them Together

Oracle clearly distinguishes:

| State | JVM behavior when passed | Risk during JDK upgrade | Action |
|---|---|---|---|
| **Supported** | Recognized and applied | **Default** or effectiveness may still shift | Keep if backed by rationale and measurements |
| **Deprecated** | Usually still accepted/applied, with warning | May disappear in a later release | Plan replacement |
| **Deprecated for removal** | Still present in the release, slated for removal | Can become a startup error in a future release | Prioritize early removal |
| **Obsolete** | **Accepted but ignored**, usually with warning | Application may behave **differently than expected** | Remove the flag; do not assume it takes effect |
| **Removed** | Usually prints **Unrecognized option/VM option** and process fails to start | Loss of availability | Remove or replace with a supported option |
| **Default changed** | Command line unchanged, JVM **still starts**, yet picks a different policy | Changes GC, heap footprint, CPU/latency, security | Measure baseline, verify effective values |

**Key point:** An **obsolete** option is dangerous differently from a **removed** option. Removed causes an obvious startup failure; obsolete can **silently nullify tuning intent** if operators only check that the process started.

~~~mermaid
flowchart TD
    A["JVM receives startup options"] --> B{"Option name still recognized?"}
    B -->|"No: removed/unknown"| C["Launcher/VM error → nonzero exit"]
    B -->|"Yes"| D{"Option obsolete?"}
    D -->|"Yes"| E["Warn and ignore<br/>behavior differs from old expectation"]
    D -->|"No"| F{"Deprecated?"}
    F -->|"Yes"| G["May still execute + warning<br/>plan removal"]
    F -->|"No"| H["Execute supported option"]
    E --> I["Verify effective flags/defaults"]
    G --> I
    H --> I
~~~

There are also **system properties** starting with `-D`, **module options** like `--add-opens`, and **GC-specific switches**. Some changes (such as `-Djava.security.manager=allow` in JDK 24) trigger a **VM initialization error** despite valid `-D` syntax. Therefore, do not scan only `-XX` flags.

### Verification Questions for Every Flag

Before keeping a flag, ask:

- **Which** feature does it control, and is it still valid on the target JDK?
- Which JDK **vendor/build** accepts it?
- Does the current default already satisfy the requirement?
- If removed, do **functional outcomes**, GC pauses, throughput, RSS, or startup change?
- Does the flag introduce operational/security risk or block future JDK upgrades?
- Is there an **owner and removal deadline** if it is only temporary?

**Never equate "JVM printed no error" with "flag was actually applied".**

## 3. Inventorying Exactly Where the JVM Command Line Comes From

An application can receive flags from **many places**, not only the `java` command visible in a README or shell script.

| Source | Example | What to check |
|---|---|---|
| Direct launcher | `java -Xmx512m -jar app.jar` | JVM options must come **before** `-jar app.jar` |
| JVM environment variables | `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` | Options are injected even when not shown on the command line |
| Shell/service wrappers | `JAVA_OPTS`, `CATALINA_OPTS`, `ExecStart` | Which variables the script actually passes |
| Argument files | `java @jvm-options.txt -jar app.jar` | Every line/value inside the file is expanded |
| Build/test | Maven Surefire `argLine`, Gradle `jvmArgs` | Test JVMs and worker JVMs have their own flags |
| Container/orchestrator | Docker `ENTRYPOINT`, Compose, Kubernetes `command/args`, Helm | Actual image/runtime may differ from a laptop |
| Runtime image | `jlink` modules / JVM distribution | Specific collectors or management modules may be absent |
| Child JVMs | Job runners, compiler daemons, forked processes | Each JVM process must be checked individually |

**Position note:** `java -XX:+UseG1GC -jar app.jar` selects the collector. `java -jar app.jar -XX:+UseG1GC` typically just passes that string to `main(String[] args)`, **not** as a VM flag.

**Environment variable note:** `JAVA_OPTS` only takes effect if a launcher script explicitly reads it; `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS` are recognized directly by the JVM/launcher. Do not assume precedence rules across duplicate values without inspecting the actual command line and target JVM output.

### Environment Inspection Commands

~~~shell
java --version
javac --version
java -XshowSettings:properties -version
java -XshowSettings:system -version
~~~

`-XshowSettings:system` can be useful with containers/CPU quotas; output availability depends on OS/runtime. On Windows, inspect variables with PowerShell:

~~~powershell
Write-Output "JDK_JAVA_OPTIONS=$env:JDK_JAVA_OPTIONS"
Write-Output "JAVA_TOOL_OPTIONS=$env:JAVA_TOOL_OPTIONS"
Write-Output "JAVA_OPTS=$env:JAVA_OPTS"
~~~

In Bash:

~~~bash
printf 'JDK_JAVA_OPTIONS=%s\n' "$JDK_JAVA_OPTIONS"
printf 'JAVA_TOOL_OPTIONS=%s\n' "$JAVA_TOOL_OPTIONS"
printf 'JAVA_OPTS=%s\n' "$JAVA_OPTS"
~~~

**Do not dump entire environments or runtime arguments to public logs** if passwords, tokens, secrets, or sensitive paths may be present. Collect configs with proper **redaction**, access control, and retention limits.

## 4. Launcher Options Removed in JDK 24

Oracle JDK 24 release notes explicitly state the following **launcher aliases are no longer accepted by `java`**:

| Flag removed in **JDK 24** | Historical meaning | How to handle |
|---|---|---|
| `-t` | Historical tracing/debug option | **Remove**, switch to modern diagnostic tools |
| `-tm` | Historical tracing/debug option | **Remove**, use `-Xlog`/JFR/JDK tools as appropriate |
| `-checksource` | Very old launcher source-check mechanism | **Remove**; rely on current build/`javac`/tests |
| `-cs` | Alias of `-checksource` | **Remove** |
| `-noasyncgc` | GC option from legacy JVMs | **Remove**; choose a supported collector and measure |
| `-Xfuture` | Legacy strict class verification option | **Remove**; if explicit full verification is needed, `-Xverify:all` can be used |

These names **must not remain in startup scripts** even after application code upgrades to Java 24. When `java` rejects an option, the application **never reaches `main`** to handle the error itself.

### Options Removed Earlier That Still Linger in Old Docs

The **Removed Java Options** section of the JDK 24 `java` manual also lists:

| Flag no longer supported on JDK 24 | Replacement |
|---|---|
| `-XX:InitialRAMFraction=N` | `-XX:InitialRAMPercentage=P` when genuinely needed |
| `-XX:MaxRAMFraction=N` | `-XX:MaxRAMPercentage=P` |
| `-XX:MinRAMFraction=N` | `-XX:MinRAMPercentage=P` |
| `-XX:+ScavengeBeforeFullGC` | Drop old option and evaluate current collector behavior |

**Do not turn `"Fraction=N"` into `"Percentage=N"` via string replacement**: the two options use **different units**. For example, ratio `4` corresponds to `1/4` = **25%**, not `4%`. Even then, modern heap sizing also depends on container limits, `-Xmx`, ergonomics, compressed references, and HotSpot version; you must **re-measure actual heap behavior**, rather than locking `25%` without understanding the workload.

### Trial Execution Behavior

~~~shell
# Negative test on Java 24+; expect JVM rejection:
java -Xfuture -version

# Valid form when explicitly requesting full verification:
java -Xverify:all -version
~~~

When running a **negative test**, capture **exit code and stderr**. Messages may say `Unrecognized option` or `Unrecognized VM option` depending on option type/JDK build. Do not rely on one exact message phrasing to classify all flags.

## 5. Launcher Aliases Deprecated in JDK 24

Not every "old" flag is already gone. **JDK 24 deprecated for removal** the seven launcher aliases below, while **still accepting** them in that release.

| Alias deprecated in JDK 24 | Replacement option | Notes |
|---|---|---|
| `-verbosegc` | `-verbose:gc`; usually prefer `-Xlog:gc*` | Unified Logging is more flexible |
| `-noclassgc` | `-Xnoclassgc` | Still question whether disabling class unloading is needed |
| `-verify` | `-Xverify:all` | Not a way to enable preview |
| `-verifyremote` | `-Xverify:remote` | **Old alias removed in JDK 27** |
| `-ss1m` | `-Xss1m` | Thread stack size |
| `-ms256m` | `-Xms256m` | Initial heap size |
| `-mx2g` | `-Xmx2g` | Maximum heap size |

**Example startup configuration update:**

~~~text
Old:
java -ms256m -mx2g -verbosegc -jar app.jar

New:
java -Xms256m -Xmx2g -Xlog:gc*=info -jar app.jar
~~~

**Do not duplicate old and new options in the same command**; conflicting flags can yield unintended values. With `-Xlog`, verify output/file rotation/format syntax against the exact JDK version. If broad GC detail is unnecessary, use an appropriate log level instead of `gc*` everywhere.

### Deprecated Does Not Mean Removed

On **JDK 24–26**, `-noclassgc`/`-verifyremote` are usually still accepted with warnings. **JDK 27** removes both of those aliases. Therefore, migration work targeting JDK 24 when a later move to 27 is already planned should **replace them right away** to avoid fixing them twice.

### LockingMode in JDK 24

JDK 24 also deprecates `-XX:LockingMode` along with modes **LM_LEGACY=1** and **LM_MONITOR=0**. HotSpot changed the **default to LM_LIGHTWEIGHT=2 in JDK 23**. This is an internal VM synchronization detail, not a behavioral guarantee for Java applications.

~~~text
Should not be retained long-term:
-XX:LockingMode=0
-XX:LockingMode=1
~~~

If a mode was previously forced to work around a bug or performance regression, re-test `synchronized`, contention, virtual threads, and GC on the new JDK. **Do not assume Java lock semantics changed**: Java monitor guarantees and the Java Memory Model must still be preserved by the VM.

## 6. Obsolete Options: The JVM Accepts Them Without Doing What You Want

Some **obsolete** options in the JDK 24 `java` manual:

| Option | Status | Why remove it |
|---|---|---|
| `--illegal-access=permit` / `=warn` / `=deny` | **Obsolete since JDK 17** | No longer relaxes strong encapsulation; must use public APIs/module-specific remedies |
| `-XX:RTM*` group and `-XX:+UseRTMLocking` | Listed as **obsolete** in JDK 24 manual | Legacy RTM locking is no longer useful/supported; these flags are removed in subsequent releases |

Example:

~~~shell
# Example auditing an old flag; do not keep in new configs:
java --illegal-access=permit -version
~~~

If the JVM merely warns and ignores it, **that does not mean access relaxation succeeded**. For libraries needing reflective access to internal packages, the right approach is upgrading the library, using supported APIs, or opening **a specific package/module** with `--add-opens` as a bounded, reviewed compatibility measure.

**Do not switch to `jdk.internal.*` just to dodge an obsolete flag.** That builds technical debt and can break the application on later JDKs.

## 7. JDK 24: ZGC Moves Exclusively to Generational

**JEP 490** removes **non-generational ZGC** in JDK 24. This affects both **mode-selection flags** and **default collector behavior**.

~~~text
Before Java 24:
-XX:+UseZGC
-XX:+ZGenerational
-XX:-ZGenerational  (to select non-generational mode on older JDKs)

Java 24+:
-XX:+UseZGC
# ZGC only has generational mode; ZGenerational option is no longer needed/supported.
~~~

| Scenario | JDK 24+ |
|---|---|
| Select ZGC via `-XX:+UseZGC` | **Supported** on builds/platforms with ZGC |
| Want non-generational via `-XX:-ZGenerational` | **Impossible**, that mode has been removed |
| Keep `-XX:+ZGenerational` from old configs | **Avoid**: the flag has been removed |
| Want to evaluate performance | Keep ZGC collector, measure CPU, heap headroom, throughput, p95/p99, and GC logs |

**Do not assume ZGC is the default collector for every JDK.** It is only chosen when requested by the environment/JVM options or runtime-specific configuration. Changing ZGC's internal mode does not change the **JVM-wide default** from G1 to ZGC.

### How to Verify the Active Collector

~~~shell
java -XX:+UseZGC -Xlog:gc=info -version
java -XX:+UseG1GC -Xlog:gc=info -version
~~~

`-version` verifies the JVM accepts the collector, **but creates no workload to compare pauses or throughput**. To evaluate impact, run **the same application under the same load** with GC logs/JFR.

## 8. Security Manager: Not an Ignorable Obsolete Flag

**JEP 486** in JDK 24 **permanently disables the Security Manager**. Configurations such as:

~~~shell
# Negative test on JDK 24+: halts JVM before main().
java -Djava.security.manager=allow -version
~~~

Settings like bare `-Djava.security.manager`, `=allow`, `=default`, or custom class names **all trigger a VM initialization error**. **`=disallow`** remains permitted yet **enables no sandbox**, and need not be kept since the feature is disabled.

| Configuration | Result from JDK 24 |
|---|---|
| Omit `java.security.manager` | JVM runs, no Security Manager |
| `-Djava.security.manager=disallow` | JVM runs, still no Security Manager |
| `-Djava.security.manager=allow` | **Fails at VM initialization** |
| `-Djava.security.manager=default` | **Fails before main** |
| `-Djava.security.manager` (empty) | **Fails before main** |
| `-Djava.security.policy=...` | Does not restore Security Manager; old policy no longer enforces a sandbox |

**Do not just delete the flag and assume the product is still secure.** If the application previously relied on the Security Manager to isolate plugins, redesign around **process isolation, OS permissions, container sandboxing, and proper business authorization**. `--add-opens`, `--enable-preview`, and policy files **do not bring back** the Security Manager.

## 9. Timeline After Java 24: JDK 25, 26, 27

From the "are my JVM flags still valid?" viewpoint, these milestones matter for long-term upgrade planning.

| JDK release | Changes affecting flags or defaults | Action |
|---|---|---|
| **24** | Removes ancient launcher options; ZGC generational-only; Security Manager disabled; old launcher aliases deprecated; Compact Object Headers **experimental, off** | Remove eliminated flags, test startup, check collector |
| **25** | `-XX:[+/-]UseCompressedClassPointers` **deprecated**; Compact Object Headers becomes a product feature yet **off by default** | Do not design assumptions around uncompressed class pointers |
| **26** | Continues compact headers/product features and release GC/runtime updates | Compare flags/defaults on the exact build |
| **27** | `UseCompressedClassPointers` **obsolete**; removes additional launcher/verification flags; G1 default **in all environments**; Compact Object Headers **on by default**; JVMCI removed | Remove ignored/unrecognized flags, run A/B tests on heap/GC/startup |

### 9.1. JDK 27 Removes More Legacy Options

Per Oracle JDK 27 release notes:

| Flag removed in JDK 27 | Alternative |
|---|---|
| `-noclassgc` | `-Xnoclassgc` if genuinely required (think carefully before disabling class unloading) |
| `-verifyremote` | `-Xverify:remote` |
| `-noverify` | **No replacement** to continue disabling verification as before |
| `-Xverify:none` | **No replacement** to disable all verification |

Removing `-noverify`/`-Xverify:none` preserves class-file verification. **Do not** hunt for a "newer" flag to make the VM skip equivalent safety checks.

### 9.2. JDK 27: `UseCompressedClassPointers` Obsolete

In **JDK 25**, `-XX:+UseCompressedClassPointers` and `-XX:-UseCompressedClassPointers` were **deprecated**. In **JDK 27**, both forms are **obsolete and ignored** with warnings per the release notes; HotSpot uses **compressed class pointers**.

~~~text
Remove from flag sets for JDK 27:
-XX:+UseCompressedClassPointers
-XX:-UseCompressedClassPointers
~~~

**Do not use `-XX:-UseCompressedClassPointers` to "revert object headers to the old layout" in JDK 27.** That flag no longer has any effect. When running an A/B test on Compact Object Headers in JDK 27, use `-XX:-UseCompactObjectHeaders` **only while the release still permits it**, since that disablement option is expected to be deprecated/removed after JDK 27.

### 9.3. JDK 27: Renaming a G1 Flag

`-XX:InitiatingHeapOccupancyPercent` has been **renamed to `-XX:G1IHOP`** because it is G1-specific. On **JDK 27**, the old name **is still recognized yet deprecated**, so you can migrate:

~~~text
Old: -XX:InitiatingHeapOccupancyPercent=45
New: -XX:G1IHOP=45
~~~

The value `45` here only **illustrates syntax**, and is **not a recommended tuning value** for every system. Before keeping an IHOP override, verify whether G1's current adaptive heuristics perform better.

### 9.4. JDK 27: JVMCI and `UseGraalJIT` Are Gone

JDK 27 removes the **experimental JVM Compiler Interface (JVMCI)** from HotSpot, including related modules/flags and `-XX:+UseGraalJIT`. If a system used JIT features via JVMCI or flags containing `JVMCI`, this is an **upgrade blocker requiring a vendor/compiler architecture decision**, not just a "flag rename".

**Do not infer that normal Java JIT was removed**: HotSpot still includes its supported JIT compiler. What was removed is the **experimental JVMCI interface** and mechanisms built upon it in that build, not all runtime optimizations.

## 10. Changed Defaults: The App Starts Yet Behaves Differently

An application with the **same JAR file** and **same command line** can still exhibit changed performance, footprint, or behavior when upgrading from JDK 21/23 to 24/27.

### 10.1. Default GC When `-XX:+Use...GC` Is Omitted

**JEP 523** makes **JDK 27 select G1 by default in all environments**, including constrained-CPU/RAM containers and machines. Previously, HotSpot generally chose **G1** on standard machines, yet could fall back to **Serial GC** with a single CPU or low memory.

**Do not misunderstand:** JEP 523 **does not remove Serial GC**. You can still explicitly select `-XX:+UseSerialGC` if benchmarks show Serial fits your workload better. If the application already pins a collector explicitly, changing the **default** will not switch its collector.

~~~shell
# Observe the collector chosen automatically by HotSpot:
java -Xlog:gc=info -version

# Test explicit choices in a lab environment:
java -XX:+UseSerialGC -Xlog:gc=info -version
java -XX:+UseG1GC    -Xlog:gc=info -version
~~~

**Do not guess JVM-wide defaults from `-Xmx` alone**. Container CPU quotas, memory limits, and distribution builds can also influence collector selection and sizing.

### 10.2. Compact Object Headers Default Changes in JDK 27

- **JDK 24 — JEP 450:** experimental, off by default; requires `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` to test.
- **JDK 25/26 — JEP 519:** product feature, yet **off by default**; enable with `-XX:+UseCompactObjectHeaders`.
- **JDK 27 — JEP 534:** **on by default**; can be **temporarily** disabled with `-XX:-UseCompactObjectHeaders` for comparison, noting the disable flag may be removed in the future.

Smaller headers can reduce **small-object footprint**, though per-class savings still depend on alignment/field layout. Do not claim total heap/RSS shrinks by a fixed percentage, and inspect serialization/native agents/JNI if libraries assume internal HotSpot layouts.

~~~shell
# On JDK 27: A/B comparison on the same JVM/build and workload.
java -Xlog:gc=info -jar app.jar
java -XX:-UseCompactObjectHeaders -Xlog:gc=info -jar app.jar
~~~

### 10.3. Lightweight Locking and Legacy Modes

Since **JDK 23**, the default `LockingMode` is lightweight. JDK 24 deprecates legacy modes (`0`/`1`). Test monitor contention, `synchronized`, and virtual threads rather than forcing flags solely to reproduce legacy locking/layouts.

### 10.4. Feature Status by Version Is Not Identical to Being Default

| Feature | JDK 24 | JDK 25–26 | JDK 27 |
|---|---|---|---|
| **Generational Shenandoah** | **Experimental** — needs `UnlockExperimentalVMOptions`, Shenandoah-enabled build | **Product**, still explicitly selected | **Product**, still explicitly selected; Shenandoah default mode remains `satb` |
| **Compact headers** | Experimental, off | Product, off | Product, **on** |
| **ZGC generational** | **Mandatory** (non-generational removed) | Continues | Continues |
| **JVM-wide G1 GC default** | Usually G1, exceptions on small environments may pick Serial | Environment-dependent | **G1 in all environments** |
| **Security Manager** | Cannot be enabled | Cannot be enabled | Cannot be enabled |

Do not cite JDK 28 guidance or unshipped JEPs to claim JDK 27 defaults changed. For experimental features, always check **unlock flags and actual distribution support**.

## 11. Checking Effective Flags Using the JVM Itself

### 11.1. `PrintFlagsFinal` and `PrintCommandLineFlags`

~~~shell
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version
~~~

`PrintCommandLineFlags` shows select VM options supplied on the command line or chosen/set ergonomically. `PrintFlagsFinal` prints a **very long list** of HotSpot flags and their **effective values**, along with metadata like default/command-line/ergonomic depending on the version.

Find key flags in Bash:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 |
    grep -E 'UseG1GC|UseSerialGC|UseZGC|UseCompactObjectHeaders|MaxRAMPercentage'
~~~

In PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseG1GC|UseSerialGC|UseZGC|UseCompactObjectHeaders|MaxRAMPercentage'
~~~

**Notes:**

- A flag that **no longer exists or is obsolete** may **not appear** in `PrintFlagsFinal`. Do not interpret absence as `false`.
- Experimental or diagnostic flags may require their corresponding unlock option to become visible.
- Default values may differ due to **vendor, CPU architecture, heap sizing, container**, or VM ergonomics.
- `-version` does not fully represent **application behavior under load**; it only checks startup and configured values.

### 11.2. `jcmd` on a Running JVM

~~~shell
jcmd -l
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> VM.flags -all
~~~

Replace `<PID>` with the actual process ID. `jcmd` must be permitted to attach to the target process; in containers, namespace, user, and runtime image restrictions may apply. `VM.command_line` displays the actual command line, while `VM.flags` displays active options and values; combine both to separate what was **requested** from what was **applied by the JVM**.

**Do not send raw `VM.command_line` output to untrusted logging systems**: command lines can contain sensitive configuration. Enforce restricted access, redaction, and secure CI artifact storage.

### 11.3. Reading HotSpot Flags via Java MXBean

Create file **`JVMFlagProbe.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.util.List;

import com.sun.management.HotSpotDiagnosticMXBean;
import com.sun.management.VMOption;

public final class JVMFlagProbe {

    public static void main(String[] args) {
        System.out.println("Java: "
                + System.getProperty("java.runtime.version"));
        System.out.println("VM: "
                + System.getProperty("java.vm.name"));
        System.out.println("CPU available: "
                + Runtime.getRuntime().availableProcessors());

        HotSpotDiagnosticMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        HotSpotDiagnosticMXBean.class);

        if (bean == null) {
            System.out.println("HotSpotDiagnosticMXBean unavailable");
            return;
        }

        List<String> options = List.of(
                "UseG1GC",
                "UseSerialGC",
                "UseZGC",
                "UseCompactObjectHeaders",
                "UseCompressedClassPointers",
                "MaxRAMPercentage",
                "LockingMode",
                "G1IHOP"
        );

        for (String name : options) {
            try {
                VMOption option = bean.getVMOption(name);
                System.out.printf("%s=%s (origin=%s)%n",
                        name, option.getValue(), option.getOrigin());
            } catch (IllegalArgumentException ex) {
                // A flag may not exist or be exposed on this JVM.
                System.out.println(name + "=<not available>");
            }
        }
    }
}
~~~

Run on **JDK 24+** HotSpot including the `jdk.management` module:

~~~shell
javac JVMFlagProbe.java
java JVMFlagProbe
java -XX:+UseG1GC JVMFlagProbe
~~~

If the application uses **named modules**, add `requires jdk.management;` to `module-info.java` (and ensure the runtime includes that module). This is an **observational example**; `<not available>` must not be interpreted as a default value. Flags already obsolete in JDK 27 like `UseCompressedClassPointers` will no longer be exposed as effective flags.

**Do not hardcode expected output of `PrintFlagsFinal` or `getVMOption`**: values vary by JDK, host, and runtime options. Tests should verify data types, configuration origin, and appropriate business behavior.

## 12. Handling JVM Startup Failures

Suppose a service fails immediately after updating the base image from Java 21 to 24:

~~~text
Unrecognized option: -Xfuture
Error: Could not create the Java Virtual Machine.
~~~

Investigation steps:

1. **Capture the exact JDK**: vendor, full version/build, Java home, OS/arch.
2. **Collect the actual command line** assembled by wrappers and environment variables, not just strings in the README.
3. **Classify the option** using the Oracle `java` manual and release notes for the **exact target JDK**.
4. **Remove or replace only the offending option**; do not delete all memory/GC tuning indiscriminately.
5. Re-run the **startup smoke test** and watch for any **further deprecated/obsolete warnings**.
6. Once the process starts, verify **effective flags**, readiness, GC logs, and application behavior.
7. Only after smoke tests pass should benchmark/performance/security regression tests begin.

### Do Not Use `IgnoreUnrecognizedVMOptions` to Mask Errors

~~~shell
# NOT recommended as a migration approach:
java -XX:+IgnoreUnrecognizedVMOptions -Xfuture -jar app.jar
~~~

`-XX:+IgnoreUnrecognizedVMOptions` can cause some unrecognized VM options to be **skipped**, yet it **does not fix the intent** of old configs; worse, it can hide typos in `-Xmx`, GC flags, or critical settings. Nor is it **guaranteed** to turn every launcher/property error into a pass (e.g., Security Manager). In production, **fail fast on bad flags** so errors are not concealed behind a system merely assumed to be bounded/tuned.

### Distinguishing Three Signals

| Log / result | Meaning | Action required |
|---|---|---|
| `Unrecognized option / VM option`, nonzero exit | Removed/unknown option | Check manual, remove/replace |
| `Ignoring option ... support was removed` | Obsolete option, JVM usually still runs | Remove flag and verify impact |
| `Option ... is deprecated` | Option may still execute yet will soon be dropped | Replace with supported API/flag, do not treat as immediately fatal |
| No warning, JVM runs yet performance differs | Default/ergonomics changed, workload or config shifted | Compare `PrintFlagsFinal`/GC logs, run A/B test |

## 13. Pre-Flighting JVM Flags Before Running the App

### Bash/Linux/macOS

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Illustration only: pick flags valid on the target JDK.
java -Xms256m -Xmx1g -Xlog:gc=info -version

# Run the app only when the preceding preflight succeeds.
java -Xms256m -Xmx1g -Xlog:gc=info -jar app.jar
~~~

`app.jar` is a placeholder filename: substitute your built artifact. `set -euo pipefail` stops the script if preflight returns nonzero in this simple setup; production scripts also need signal handling, logging, and child process ownership.

### PowerShell

~~~powershell
java -Xms256m -Xmx1g '-Xlog:gc=info' -version
if ($LASTEXITCODE -ne 0) {
    throw "JVM option preflight failed"
}

java -Xms256m -Xmx1g '-Xlog:gc=info' -jar app.jar
if ($LASTEXITCODE -ne 0) {
    throw "Application exited with an error"
}
~~~

`-version` confirms part of the startup syntax **is accepted by the JVM**; it **does not** test classpath, agents, CDS/AOT archives, service dependencies, or permissions. Run the **complete final flag set** in a production-like smoke test, followed by readiness/integration tests.

### Flags to Watch Without Forcing by Default

**You do not need a wall of `-XX` flags on every Java service**. Many HotSpot values are computed ergonomically and evolve alongside workloads. Start small — e.g., `-Xmx` per memory budget, sensible GC logging, and collector only if explicitly warranted. Retain only tuning overrides backed by **valid benchmarks**.

## 14. Comparing Two JDKs Fairly: Separating Version and Flags

**Common evaluation flaw:** Running the old version with 20 tuning flags and the new version with defaults, seeing throughput change, and attributing the entire difference to a single flag.

Instead, design **two separate comparisons**:

1. **Compatibility:** Same app artifact and workload, testing target JDK with a **valid flag set**, comparing behavior/functional correctness.
2. **Tuning within one JDK:** Hold **a single JDK/build**, same host/CPU quota/heap/GC, and vary one flag at a time to measure its isolated effect.

~~~mermaid
flowchart TD
    A["Inventory app + vendor + flags"] --> B["Remove removed/obsolete and fix deprecated"]
    B --> C["Startup smoke test + PrintFlagsFinal"]
    C --> D["Functional/security/integration tests"]
    D --> E["Baseline on target JDK with defaults"]
    E --> F["A/B each override on the same JDK"]
    F --> G["Monitor heap/GC/CPU/latency/throughput"]
    G --> H{"Meets target?"}
    H -->|"No"| I["Keep default or roll back flag"]
    H -->|"Yes"| J["Canary + monitor + document"]
~~~

### Metrics to Compare

| Metric | Why it matters |
|---|---|
| **Startup/ready-to-serve** | CDS/AOT/JIT or GC flags can alter startup time |
| **Heap used/live set** | Collector and compact headers affect footprint |
| **RSS/native memory** | `-Xmx` is not the cap on total process memory |
| **GC pause p95/p99 and count** | Default collector/mode changes GC behavior |
| **Throughput and latency p95/p99** | Measures direct user impact |
| **CPU throttling / CPU time** | Container quota/GC/JIT can shift consumption |
| **Error rate, OOM, startup failure** | Separates performance from functional incidents |
| **Class, thread count, and memory pressure** | Uncovers effects invisible in heap alone |
| **JVM warnings and effective flags** | Ensures no dead obsolete options remain |

**Do not fabricate benchmark results.** All numerical values in reports must come from actual CI/load tests executed in defined environments.

## 15. Flag Audit Table Reusable in Projects

| Flag in old script | JDK 24 status | JDK 27 status | Action |
|---|---|---|---|
| `-Xfuture` | Removed | Removed | Remove; use `-Xverify:all` if needed |
| `-t`, `-tm`, `-cs` | Removed | Removed | Remove |
| `-noasyncgc` | Removed | Removed | Remove |
| `-verbosegc` | Deprecated | Avoid long-term | Use `-Xlog:gc` |
| `-noclassgc` | Deprecated | **Removed** | Only if needed: `-Xnoclassgc` |
| `-verifyremote` | Deprecated | **Removed** | `-Xverify:remote` |
| `-noverify`, `-Xverify:none` | Legacy/heading to removal | **Removed** | Remove, no equivalent replacement |
| `-ms`, `-mx`, `-ss` | Deprecated aliases | Avoid aliases | `-Xms`, `-Xmx`, `-Xss` |
| `--illegal-access=permit` | **Obsolete** | Not a solution | Remove; fix library/module access |
| `-XX:-ZGenerational` | No longer supported | No longer supported | Remove; ZGC is generational-only |
| `-Djava.security.manager=allow` | **Startup error** | **Startup error** | Remove, redesign security architecture |
| `-XX:LockingMode=0/1` | Deprecated | Do not rely on old mode | Remove override, test concurrency |
| `-XX:-UseCompressedClassPointers` | Check exact build | **Obsolete, ignored** | Remove; do not use to alter headers |
| `-XX:InitiatingHeapOccupancyPercent=N` | Old G1 flag active | Deprecated alias | Prefer `-XX:G1IHOP=N` if needed |
| `-XX:+UseGraalJIT`/`JVMCI` flags | Build-dependent experimental feature | **Removed JVMCI** | Review compiler strategy/vendor |
| No GC specified | HotSpot may pick Serial in small environments | **G1 default everywhere** | A/B test or choose GC explicitly if needed |
| No compact headers flag | **Off** | **On** | Benchmark and check native agents |

**This table is not an exhaustive catalog of every flag that ever existed.** Remaining flags must be verified against the **version-specific Oracle `java` manual and release notes**, plus actual JDK vendor/distribution behavior.

## 16. Deployment and Rollback Checklist

### Before Upgrading the JDK

- [ ] Record **JDK vendor, full build, architecture**, container image digest, and runtime support status.
- [ ] Collect **all** JVM startup flags from CLI, env, `@argfile`, test/worker JVMs, and deployment manifests.
- [ ] Classify every flag as supported/deprecated/obsolete/removed/default-sensitive.
- [ ] Remove **removed/obsolete** flags; replace deprecated aliases that have supported replacements.
- [ ] Evaluate **ZGC**, **Security Manager**, **reflection/module access**, **LockingMode**, and **JVMCI** configs if present.
- [ ] Record default-sensitive flags around GC, heap/compact headers, container/CPU quotas.
- [ ] Do not use `-XX:+IgnoreUnrecognizedVMOptions` to "cure" startup failures.

### During Testing

- [ ] Run `java --version`, `-XX:+PrintFlagsFinal -version`, and smoke test the **final flag set**.
- [ ] Run the main app, checking **readiness**, logs, exit status, and integrations.
- [ ] Collect `jcmd ... VM.command_line`/`VM.flags` where permissions and runtime allow.
- [ ] Test **functional correctness**, security, serialization, native agents/JNI, GC, and concurrency.
- [ ] Benchmark under representative workloads with real memory/CPU limits.
- [ ] Define and document acceptance thresholds for latency, throughput, RSS, and GC pauses.

### During Rollout

- [ ] Canary in an appropriate environment; avoid changing JDK, GC, heap, and collector flags simultaneously when separable.
- [ ] Monitor **startup failures**, warnings, OOMs, GC metrics, latency/throughput, and CPU throttling.
- [ ] Retain the **old tested JDK/container image + flag set** for controlled rollback.
- [ ] Once stable, **permanently remove temporary flags** and update documentation/CI.
- [ ] Periodically review release notes on every new JDK update/minor/major bump.

**Rollout stop conditions:** Any startup error, an important flag being ignored, missing test coverage for security/GC changes, or production metrics breaching accepted thresholds.

## 17. Common Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `Unrecognized option: -Xfuture` | Flag removed in JDK 24 | Remove; use `-Xverify:all` if bytecode verification is needed |
| `-noclassgc` works on JDK 24 yet fails on JDK 27 | Deprecated then **removed** | Remove or change to `-Xnoclassgc` if truly needed |
| `-Xverify:none` fails to start JDK 27 | Removed | Remove; no equivalent verification-disabling flag exists |
| Log `Ignoring option UseCompressedClassPointers` | Obsolete flag since JDK 27 | Remove; JVM always uses compressed class pointers |
| `-XX:-ZGenerational` unrecognized | Non-generational ZGC removed in JDK 24 | Remove flag, re-measure generational ZGC |
| VM prints `Enabling a Security Manager is not supported` | `java.security.manager` attempted enable/allow | Remove property; redesign security elsewhere |
| GC changes even with no flags added | Default GC changed on JDK upgrade, especially small JDK 27 containers | Check `-Xlog:gc`, `PrintFlagsFinal`; benchmark G1/Serial |
| Heap footprint shifts on JDK 27 | Compact headers enabled by default | Measure object histograms, heap/RSS; test agent assumptions |
| `UseGraalJIT` or JVMCI flag error on 27 | JVMCI removed | Drop flags and evaluate alternative JIT options |
| `PrintFlagsFinal` lacks the searched flag | Removed/obsolete flag, locked diagnostic/experimental flag, different JVM | Check manual/vendor, run specific startup check |
| JVM runs yet RSS is higher | Heap, native memory, GC, thread stacks, metaspace changed | Measure NMT/JFR/OS/container metrics; do not blame one flag blindly |
| Failure happens only in containers | Different image, CPU quota, memory limit, or env vars | Compare actual runtime, command line, `XshowSettings:system` |
| CI passes yet production fails | Test JVM lacked production flags/agents | Smoke test the **final merged configuration** and nested JVMs |
| No warning seen despite obsolete option | Ignored silently, option runs only in another process, or output redirected | Check stderr, exit status, effective flags |
| Enabling `IgnoreUnrecognizedVMOptions` makes error "vanish" | Bad flag may be silently skipped | Remove masking, fix root cause, add preflight gate |

## 18. Practice Exercises

1. **Classification:** Explain the difference between **deprecated**, **obsolete**, **removed**, and **default changed** with one JVM example each.
2. **JDK 24 removed:** Given a script containing `-Xfuture -t -noasyncgc`, rewrite it into a valid command and explain why not every flag has a 1:1 replacement.
3. **Heap sizing:** Why must `-XX:MaxRAMFraction=4` not be mechanically replaced with `-XX:MaxRAMPercentage=4`? When should fixed `-Xmx` be chosen?
4. **Deprecated aliases:** Convert `-ms256m -mx2g -ss1m -verbosegc` to standard forms and explain choosing an appropriate logging level.
5. **JDK 27 validation:** A container image still has `-noclassgc -verifyremote -Xverify:none`. Which flags have replacements and which must be removed?
6. **Obsolete:** Explain why `-XX:-UseCompressedClassPointers` being ignored in JDK 27 is dangerous if operators believe it disabled compression.
7. **ZGC:** Compare ZGC configuration before and after JDK 24; why is `ZGenerational` no longer a mode toggle?
8. **Security Manager:** A service uses `-Djava.security.manager=allow`. Why does the VM fail before `main`? What security boundaries must you audit before removing it?
9. **GC default:** Why can the same app with no explicit GC flag run Serial in a JDK 24 container yet G1 on JDK 27?
10. **Compact headers:** Design an A/B experiment on the **same JDK 27** to evaluate `-XX:-UseCompactObjectHeaders` rather than comparing across different machines/versions.
11. **PrintFlagsFinal:** Run `JVMFlagProbe` and `PrintFlagsFinal` on an available runtime; cross-check `UseG1GC`, `UseCompactObjectHeaders`, and `MaxRAMPercentage`.
12. **Hidden sources:** Why can `java -jar app.jar` fail from a flag absent in the shell command? List locations to inspect for `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, and `@argfile`.
13. **Module internals:** A library needs `--illegal-access=permit` to run. Why does the obsolete flag fail to resolve reflective access errors? Propose the proper fix.
14. **JVMCI:** A project uses `-XX:+UseGraalJIT` when upgrading to JDK 27. Why is removing the flag alone insufficient to claim equivalent performance?
15. **Tuning A/B:** Write a checklist keeping JDK, CPU, memory, collector, and load constant while testing a single G1 flag change.
16. **CI gate:** Design a job validating JVM startup flags and failing on obsolete warnings, removed errors, or unapproved default changes.
17. **Incident:** A service starts on JDK 27 yet `VM.flags` omits `UseCompressedClassPointers`. Investigate using the exact definition of obsolete and propose a configuration fix.
18. **Rollback:** If enabling compact headers by default breaks a native agent, how do you isolate the cause and conduct a time-boxed rollback instead of keeping `-XX:-UseCompactObjectHeaders` permanently?

**Completion criteria:** You can audit startup flags of a Java service, clearly classify **removed/obsolete/deprecated/default change**, eliminate invalid configurations on **JDK 24–27**, verify via runtime tools, and execute controlled A/B tests instead of copying an old JDK's flag list verbatim.

## 19. Official References

1. Oracle, [JDK 24 Migration Guide — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html) — list of JDK 24 changes and launcher options.
2. Oracle, [`java` Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — **Deprecated / Obsolete / Removed Java Options**, `PrintFlagsFinal`, and Unified Logging.
3. Oracle, [Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — deprecated launcher aliases, `LockingMode`, and practical changes.
4. Oracle, [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — ZGC, Security Manager, and migration risks.
5. OpenJDK, [JEP 490: ZGC — Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — ZGC generational-only on JDK 24+.
6. Oracle, [The Z Garbage Collector — JDK 24](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — `ZGenerational` removed.
7. OpenJDK, [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — `-Djava.security.manager` cannot enable the manager starting in JDK 24.
8. Oracle, [JDK 27 Migration Guide — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html) — flags removed in JDK 27.
9. Oracle, [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — obsolete `UseCompressedClassPointers`, removed verification options, JVMCI, compact headers by default.
10. Inside Java, [JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) — `G1IHOP` rename, deprecated/removed JVM flags, and default implications.
11. OpenJDK, [JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — JDK 27 selects G1 by default even in small environments.
12. OpenJDK, [JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — enables compact headers by default starting in JDK 27.
13. OpenJDK, [JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) — experimental in JDK 24.
14. OpenJDK, [JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) — product feature in JDK 25.
15. Oracle, [`jcmd` Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — `VM.flags` and `VM.command_line`.
16. Oracle, [`HotSpotDiagnosticMXBean` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html) — reading and managing HotSpot VM options.
17. Oracle, [Preparing for Migration — JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html) — trial runs on target JDK, upgrading libraries, and scanning obsolete options.
18. Oracle, [`java` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — verifying syntax and option groups of the target release.

> **Remember:** Never keep JVM options solely because "they used to make Java 8/11/17 fast". **Removed** options can prevent the JVM from starting; **obsolete** options are ignored; **deprecated** options still work yet lack long-term compatibility safety; **default changed** options can alter behavior without emitting warnings. You must inspect **the full real JVM command, effective runtime flags, and workload**. On Java 24, pay particular attention to removed launcher aliases, **generational-only ZGC**, and **disabled Security Manager**. When moving up to Java 27, check **removed verification flags, obsolete compressed class pointers, G1 default, and compact headers enabled by default**.
