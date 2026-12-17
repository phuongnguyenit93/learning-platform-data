# Handling Invalid, Renamed, or Removed Options

A Java application may run stably on one JDK yet fail to start after upgrading the JDK, switching JVM vendors, or moving into a container environment. One common cause is that launch scripts still pass JVM options that are outdated, syntactically invalid, or no longer supported by the newer version. Some options are rejected immediately when creating the virtual machine; others only emit warnings, are ignored, or have changed meaning.

To handle this properly, first identify **which exact JVM version is running**, **where the option is coming from**, and **how that version classifies the option**. Only then decide whether to fix the syntax, replace with a new option, drop an obsolete setting, or adjust operational goals. Do not blindly delete flags simply because they appear in a warning: some flags govern heap, GC, module access, or diagnostics, and removing them can change behavior or performance.

This lesson belongs to the **Startup and Configuration** chapter of the RUNTIME_JVM_RUNTIME module. It focuses on identifying, verifying, and migrating JVM options across Java versions, with examples primarily from HotSpot. Flag names and support statuses can vary across JDK builds and vendors; always verify on the exact target runtime.

After this lesson, you will be able to:

- Distinguish options of the Java launcher, JVM, application, and build tools.
- Recognize errors caused by invalid flag names, values, syntax, or argument positioning.
- Distinguish supported, deprecated, obsolete, removed, renamed, experimental, and diagnostic statuses.
- Locate hidden configuration sources in environment variables, scripts, services, containers, and build tools.
- Inspect effective flags on a live running JVM.
- Plan a controlled configuration migration and verify behavior after changes.

## 1. Where Are Options Processed?

When running a Java application, the command line passes through the Java launcher and then to the JVM. Beyond launcher options, certain options are forwarded to the virtual machine to control heap, GC, JIT, modules, logging, or diagnostics. Once the launcher starts the application, subsequent arguments are passed to the `main` method.

```mermaid
flowchart TD
    A[Launch command] --> B[Java launcher]
    B --> C{Parse arguments}
    C -->|Launcher option| D[Configure classpath, module, jar...]
    C -->|VM option| E[Initialize JVM with flags]
    C -->|Application argument| F[Arguments passed to main]
    D --> E
    E --> G{JVM creation succeeded?}
    G -->|No| H[Startup error message or warning]
    G -->|Yes| I[Run application]
    F --> I
```

A typical command:

```bash
java -Xms512m -Xmx2g -Dapp.profile=prod -jar service.jar --port 8080
```

In this example:

- `-Xms512m` and `-Xmx2g` are HotSpot VM options setting initial heap and maximum heap limit.
- `-Dapp.profile=prod` creates a system property readable by the application via `System.getProperty("app.profile")`.
- `-jar service.jar` instructs the launcher to run the application from the JAR.
- `--port 8080` is an application argument passed into `main(String[] args)`.

**Argument placement is critical.** JVM options must appear before the main class name or `-jar`. Example:

```bash
# Correct: -Xmx is processed as a JVM option
java -Xmx2g -jar service.jar

# Wrong for the intended goal: -Xmx2g after -jar is an application argument
java -jar service.jar -Xmx2g
```

In the second command, the launcher has already switched to the application arguments section after `-jar`; `-Xmx2g` is no longer used to configure the heap. The application receives that string as a normal argument.

### 1.1. Common Option Groups

| Group | Example | Role |
|---|---|---|
| Standard launcher options | `-cp`, `--class-path`, `--module-path`, `-jar`, `--version` | Selects classpath, modules, entry point, and launcher behavior. |
| System options | `-Dname=value` | Sets a system property for the application or libraries. |
| Extended JVM options | `-Xms`, `-Xmx`, `-Xss` | Controls certain runtime traits; exact meaning depends on the JVM. |
| Advanced options | `-XX:+UseG1GC`, `-XX:MaxMetaspaceSize=...` | Controls implementation-specific flags, commonly in HotSpot. |
| Module options | `--add-opens`, `--add-exports` | Adjusts module access permissions for compatibility or integration scenarios. |
| Application options | `--port`, `--profile` | Defined by the application itself, not JVM flags. |

Not every option starting with `-` is a JVM flag. For example, `--add-opens` is a launcher option related to the module system; `-D` is syntax for setting a system property; `-XX` is typically a flag group specific to a JVM implementation. Consult the documentation of the component that actually receives the option.

### 1.2. Flag Syntax

Common forms in HotSpot:

```bash
# Numeric or size values
-Xms512m
-Xmx2g
-Xss1m
-XX:MaxMetaspaceSize=512m

# Boolean enable/disable flags
-XX:+UseG1GC
-XX:-UseG1GC

# System properties
-Duser.timezone=UTC
-Dapp.profile=production
```

For boolean `-XX` flags, `+` typically enables and `-` typically disables. For valued flags, the name, `=` sign, and unit must match the syntax accepted by the JVM. Some flags expect sizes, durations, or lists of values; never infer units solely from an example of a different flag.

Even a valid flag name can fail if its value is invalid, incompatible with another flag, or out of valid bounds. For example, `-Xmxmany` is not a valid size. Likewise, setting initial heap larger than maximum heap may be rejected or handled differently depending on runtime and companion options; inspect the actual error message.

## 2. Classifying Options by Support Status

The terms "deprecated", "obsolete", and "removed" are not synonymous. They represent distinct stages in an option's lifecycle. Terminology and warning formats can vary by JVM vendor, so consult the documentation of the exact release.

| Status | Common Meaning | How to Handle |
|---|---|---|
| Supported | Flag is supported by the target version. | Keep if still needed; verify value and effect. |
| Deprecated | Flag may still be accepted, but the vendor recommends migrating to another approach; may emit a warning. | Plan a replacement and check release notes for removal timeline. |
| Obsolete | Flag is outdated in the implementation; may be ignored, emit a warning, or no longer have its prior effect. | Verify whether the flag still has any real effect; remove or migrate per configuration goal. |
| Removed | Flag has been removed from the target version. | Find a replacement option or mechanism; if none exists, redesign configuration around the goal. |
| Renamed / replaced | Flag name or configuration mechanism was replaced by another name/approach. | Look up the official mapping; verify both default values and new semantics. |
| Experimental | Experimental flag, typically requiring explicit unlocking and subject to change or removal. | Use only with clear justification, on the exact version, with testing and rollback ready. |
| Diagnostic | Flag for diagnostics or internal observation, which may require unlocking. | Enable only when investigating; evaluate overhead and support scope. |

A flag accepted at startup is not guaranteed to take effect. The JVM may emit a warning and ignore an obsolete flag; a wrapper may swallow or rewrite arguments; or a flag may not apply to the active collector or mode. Therefore, verification criteria must not be merely "the process started", but rather "the JVM received the intended configuration and observable behavior matches".

### 2.1. Deprecated Does Not Mean Removed

When a flag is deprecated, it may continue working across one or more versions. Warnings usually signal the need to plan a migration. Do not rush to delete a flag if it still controls an important behavior before you understand its replacement.

Look in the release documentation for:

- The first version marking it deprecated.
- Whether the flag is still accepted or has moved to obsolete.
- Whether a startup warning is printed.
- The planned removal version and recommended replacement mechanism.
- Whether default behavior changed even when the flag is omitted.

### 2.2. Obsolete Flags May Still Be Recognized by the Parser

In some HotSpot builds, obsolete flags are still recognized for compatibility yet ignored or logged with a warning. This is hazardous because scripts can start successfully while configuration the operator assumes is active no longer takes effect.

Read all stderr/stdout at startup, inspect runtime flag values, and verify via observable metrics. Never treat the absence of a fatal error as proof that a flag still works.

### 2.3. Removed Flags Usually Cause the JVM to Refuse Startup

When a flag has been removed from the JVM version's parser, errors such as `Unrecognized VM option`, `Unrecognized option`, or equivalent messages may appear. Exact messages depend on the launcher and JVM. Some wrappers may also process arguments before they reach the JVM.

When encountering this error, determine which category the flag belongs to, check change history in release notes, and find the alternative configuration approach. Do not swap in a similarly named flag without verifying its semantics.

### 2.4. Renamed or Replaced Flags Require Semantic Comparison

A new option may replace old functionality without preserving the same defaults, units, scope, or timing of application. When renaming, check:

- How the old value translates to the new value.
- Whether the new flag applies only at startup or can be changed at runtime.
- Whether unlocking conditions or specific modules/collectors are required.
- Impacts on logs, memory, CPU, latency, and compatibility.

There is no universal rule that every old flag has a one-to-one equivalent new flag.

## 3. Examples of Changes Across JDK Versions

The examples below illustrate common migration patterns. They primarily describe HotSpot; verify against your target JVM build and vendor.

### 3.1. PermGen Replaced by Metaspace in HotSpot

Prior to Java 8, HotSpot had PermGen for certain class metadata. Starting in HotSpot Java 8, PermGen was removed and Metaspace is used to store most class metadata in native memory. Consequently, old flags such as `-XX:PermSize` and `-XX:MaxPermSize` no longer control metadata regions as in older JDKs.

If the original goal was limiting class metadata memory, consider `-XX:MaxMetaspaceSize` on corresponding HotSpot builds. `-XX:MetaspaceSize` controls the initial threshold tied to triggering metadata GC, not a direct clone of `PermSize`. Do not rename flags mechanically without understanding the original goal.

A new configuration example must be weighed against the application:

```bash
java -XX:MaxMetaspaceSize=512m -jar service.jar
```

Set a limit only when backed by operational data and rationale. Setting the limit too low can trigger `OutOfMemoryError: Metaspace`, especially when many classes, long-lived class loaders, or dynamic class generation are present.

### 3.2. CMS Removed from HotSpot

Concurrent Mark Sweep (CMS) was a HotSpot collector that was marked deprecated in earlier JDK releases before being removed from HotSpot starting in JDK 14. An old configuration containing:

```bash
-XX:+UseConcMarkSweepGC
```

may no longer start on HotSpot JDK 14 or later. There is no single universally right replacement for all applications. G1 is the default collector in many modern HotSpot server builds; ZGC or Shenandoah may fit certain latency targets and version conditions. Collector choice must be based on pause requirements, throughput, footprint, heap capacity, and benchmark results under comparable load.

### 3.3. Unified Logging Changed GC Log Configuration

Starting in JDK 9, HotSpot introduced unified logging via `-Xlog`. Older logging options may be marked deprecated or have compatibility mappings depending on the release. A common unified logging configuration is:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
```

This example applies to HotSpot builds supporting unified logging. Check selector, output, decorator, and log level syntax in the target version's documentation. If you must support older and newer JDKs simultaneously, maintain version-specific configurations rather than assuming one logging syntax works across all of them.

### 3.4. Flags Can Be Removed Even When the Application Is Unchanged

An application's source code can remain unchanged while an old launch script still contains a flag removed in a newer JDK. When upgrading the JDK, failure occurs before the application runs; this is a runtime configuration compatibility issue. Therefore, JDK upgrade testing must include launching with production-accurate arguments, not merely compiling the source code successfully.

## 4. Identifying the Exact Running JVM

Before looking up flags, confirm the version and vendor of the JVM used by the process. A machine may have multiple JDKs installed; `java` on PATH, the runtime used by the IDE, and the service's runtime may differ.

### 4.1. Checking from the Terminal

```bash
java -version
java --version
javac -version
```

`java -version` works on both old and new Java versions; `java --version` is available in modern JDKs. Record version, vendor, and build info if printed. `javac -version` helps identify the compiler, though it does not prove the production application runs on that same runtime.

On Windows PowerShell, inspect the resolved command paths:

```powershell
Get-Command java -All
where.exe java
```

On Linux/macOS:

```bash
command -v java
which java
```

Check `JAVA_HOME`, PATH, and service/container configuration. Do not rely on output from your personal terminal if the real process is launched by systemd, Windows Service, an IDE, Maven, Gradle, or a container orchestrator.

### 4.2. Inspecting a Running Process

With HotSpot, `jcmd` can query a running JVM:

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

- `jcmd -l` lists identifiable JVM processes.
- `VM.version` shows runtime version info of the target process.
- `VM.command_line` shows the command line recorded by the JVM.
- `VM.flags -all` lists flags and current values provided by HotSpot, often with origin/category details.

Permissions, JDK version, and environment can restrict querying capabilities. Run `jcmd` with appropriate permissions and from a compatible JDK. Do not send commands that mutate runtime flags when your goal is strictly inspection.

### 4.3. Printing Flags Supported by HotSpot

You can inspect the list of flags and their final values with:

```bash
java -XX:+PrintFlagsFinal -version
```

To print flags set on the command line alongside values chosen by JVM ergonomics, use:

```bash
java -XX:+PrintCommandLineFlags -version
```

These are HotSpot tools, not a standard interface for every JVM. The flag list can be long; filter for the names you need to check and retain value/origin details if provided in the output. A flag not appearing or failing to query is not enough to conclude support status across all vendors.

## 5. Finding the Source of Options Passed to the JVM

Flags can originate from multiple configuration layers. Editing only the command line visible in one script may not eliminate an offending flag.

Common sources:

| Source | Example | How to Check |
|---|---|---|
| Application launch script | `run.sh`, `.bat`, PowerShell script | Search for `java`, `-X`, `-XX`, `-D`, and variables interpolated into the command. |
| Standard launcher/JVM environment variables | `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` | Print environment values in the exact user/service/container context. |
| Implementation-specific environment variables | `_JAVA_OPTIONS` in some HotSpot builds | Check if logs report the JVM picked up this variable; do not treat as a portable interface. |
| Wrapper/build tool variables | `JAVA_OPTS`, `MAVEN_OPTS`, `GRADLE_OPTS` | Inspect wrapper scripts or configs; naming and rules depend on the tool. |
| Service manager | systemd unit, Windows Service wrapper | Inspect startup configuration, environment files, and service parameters. |
| Container/orchestrator | Dockerfile, Compose, Kubernetes env/args | Inspect image, entrypoint, command, args, and env of the live workload. |
| IDE or test runner | Run configuration, Gradle/Maven test task | Check VM options in run configurations and separate test configurations. |

### 5.1. `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS`

`JDK_JAVA_OPTIONS` is an environment variable read by modern Java launchers and prepended to launcher arguments. It is useful for centralized configuration of `java` invocations, yet can inject flags into a launch command that do not appear directly in the script.

`JAVA_TOOL_OPTIONS` is read by the JVM when a VM is created, useful when JVMs are initialized via JNI or another launcher. A message such as "Picked up JAVA_TOOL_OPTIONS" in output is a signal to inspect this variable.

`_JAVA_OPTIONS` appears in some HotSpot environments, but is not a standardized portable Java interface. Do not rely on it for multi-vendor configurations without explicit verification.

`JAVA_OPTS`, `MAVEN_OPTS`, and `GRADLE_OPTS` are typically wrapper or build tool conventions, not standard variables automatically read by every Java launcher. Inspect the specific tool to learn which process receives the variable: the JVM running the build tool, a forked application JVM, or a test JVM.

### 5.2. Inspecting the Environment on Windows and Unix

PowerShell:

```powershell
Get-ChildItem Env:JAVA_HOME,Env:JDK_JAVA_OPTIONS,Env:JAVA_TOOL_OPTIONS,Env:_JAVA_OPTIONS -ErrorAction SilentlyContinue
```

Linux/macOS:

```bash
printf '%s\n' "$JAVA_HOME" "$JDK_JAVA_OPTIONS" "$JAVA_TOOL_OPTIONS" "$_JAVA_OPTIONS"
```

Perform checks under the exact user account and launch context of the service. Environment variables in an interactive terminal session may differ from those of a service or container.

## 6. Workflow for Resolving Startup Option Errors

When the JVM fails to start, work from the most specific detail in the error message. Avoid changing multiple flags at once, as it makes it difficult to know which change resolved the problem.

### Step 1: Capture the Error Message Intact

Record the complete output from launcher invocation until JVM exit. Distinguish messages produced by the launcher, the JVM, or a wrapper. Common errors include:

| General Message | What to Investigate |
|---|---|
| `Unrecognized option` | Option name unrecognized by the launcher or placed in the wrong position. |
| `Unrecognized VM option` | JVM does not recognize the flag name or the flag is no longer supported. |
| `Improperly specified VM option` / invalid value | Invalid flag value, unit, or syntax. |
| `Could not create the Java Virtual Machine` | VM creation failed; usually a summary line accompanied by a more specific cause above it. |
| Deprecated/obsolete/ignored flag warning | JVM may still start, yet the flag must be re-evaluated for effectiveness and migration timeline. |

Exact wording varies by JDK, vendor, and platform. Always read lines preceding the general error; the earlier lines usually contain the more actionable cause.

### Step 2: Identify the Exact Process and Runtime

Run `java -version`, check the executable path, and verify the service's runtime. If the JVM started, use `jcmd <pid> VM.version` and `VM.command_line` to confirm the live process.

### Step 3: Locate All Sources Supplying Flags

Check scripts, environment variables, wrappers, service managers, containers, IDEs, and build tools. Also look for dynamically interpolated variables such as `${JAVA_OPTS}` or `%JAVA_OPTS%`; an offending flag may live in an included configuration file elsewhere.

### Step 4: Classify Each Flag

For each flag, record its name, value, original goal, configuration source, status on the old JDK, and status on the target JDK. Cross-check flag documentation, release notes, and migration guides for the exact vendor.

### Step 5: Choose the Resolution

- **Typo or syntax error:** fix exact name, sign, value, and unit.
- **Deprecated flag:** identify the new mechanism and schedule replacement before removal.
- **Obsolete flag with no effect:** remove or replace per configuration goal; verify behavior after removal.
- **Removed flag:** find a replacement mechanism serving the same goal, or adjust design if no equivalent remains.
- **Renamed flag:** confirm the new name and value mapping; do not replace strings mechanically.
- **Experimental/diagnostic flag:** verify unlock requirements and decide whether enabling it in that environment is truly necessary.

### Step 6: Test on the Target Runtime

Launch using the exact JDK, user, and container closest to production configuration. Check startup output, runtime flags, GC logs, heap usage, module access, or data relevant to the flag's goal.

### Step 7: Document and Prepare Rollback

Save the old configuration, new configuration, JDK version, test results, and before/after metrics. If changing collector, heap, or module access, keep a clear path back to the previous configuration before broad rollout.

## 7. Goal-Oriented Migration Examples

### Example A: Upgrading JDK and Encountering an Old CMS Flag

Old script:

```bash
java -Xms2g -Xmx2g -XX:+UseConcMarkSweepGC -jar service.jar
```

On HotSpot JDK 14 and later, CMS has been removed. Identify why CMS was chosen: pause goals, throughput, operational familiarity, or a configuration copied from a legacy system. Benchmark supported collectors, such as G1 or another collector fitting the JDK and goals, then compare pauses, throughput, CPU, and footprint. Simply deleting the flag causes the JVM to use the default collector, which can alter behavior even though the application starts.

### Example B: Legacy PermGen Configuration

Old script:

```bash
java -XX:PermSize=128m -XX:MaxPermSize=512m -jar service.jar
```

On HotSpot Java 8 and later, PermGen was replaced by Metaspace. Before adding `-XX:MaxMetaspaceSize`, determine the original purpose of the PermGen cap and measure class metadata in the application. Setting a Metaspace limit too low can trigger metadata exhaustion errors. Without a clear limit requirement, adding a new cap solely to mirror the old configuration is unnecessary.

### Example C: Migrating GC Log Configuration to Unified Logging

An older configuration might use pre-JDK 9 logging flags. On HotSpot builds supporting unified logging, migrate to:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
```

After migration, verify that the log file is created, contents include required events, timestamps correlate with application logs, and log rotation/retention is managed. Output syntax and selectors should be tailored to operational needs and JDK version.

## 8. When Should `IgnoreUnrecognizedVMOptions` Be Used?

HotSpot provides the flag:

```bash
-XX:+IgnoreUnrecognizedVMOptions
```

This flag instructs the JVM to ignore certain unrecognized VM options instead of halting with an error. It can be helpful in scripts shared across multiple versions when you have deliberately verified that a specific option is absent on certain runtimes.

However, if used broadly, it can mask typos or allow an important tuning flag to be silently ignored while the application still starts. Do not use it as a default fix for an unverified migration. If multiple JDKs must be supported, it is better to detect the runtime version and choose the matching flag list, then verify effective configuration.

This flag also does not turn an invalid value into a valid value, nor does it guarantee every JVM initialization error is ignored. Specific behavior must be tested on the target HotSpot version.

## 9. Diagnostic and Experimental Flags

Some internal HotSpot flags are classified as diagnostic or experimental. To inspect or use certain flags in these groups, the JVM may require unlocking them first:

```bash
-XX:+UnlockDiagnosticVMOptions
-XX:+UnlockExperimentalVMOptions
```

These are two separate groups; not every flag requires both. If the JVM reports a flag needs unlocking, check its classification and documentation for the exact JDK version. Place the unlock option before the flag being unlocked to keep argument parsing clear.

Do not enable batches of diagnostic or experimental flags in production just to "try them out". Some options can increase overhead, change execution paths, generate massive logs, or change across releases. Enable intentionally, time-box when possible, and record the impact.

## 10. Post-Change Verification

Successful startup is only the first step. Confirm the flag took effect and the original goal is still met.

| Flag Goal | Post-Migration Check |
|---|---|
| Heap limit | Inspect effective flags, max heap, and allocation behavior under load. |
| GC selection | Confirm active collector and compare pauses, throughput, CPU, and heap occupancy. |
| Metaspace configuration | Monitor metadata usage, class unloading, and risk of `OutOfMemoryError: Metaspace`. |
| GC logging | Verify logs are written with sufficient events, timestamps, and proper retention. |
| Module access | Exercise flows needing reflection/access; check warnings or `InaccessibleObjectException` errors. |
| JIT/diagnostics | Confirm flag is active and observe overhead, code cache, or recorded data. |
| Thread stack | Test thread creation capacity, stack depth, and native memory consumption under real load. |

On HotSpot, the following commands assist verification:

```bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
```

Cross-check flag values against the command line and configuration goal. If a flag can be modified at runtime, check its manageability and current value in the flag's documentation; do not assume every `-XX` flag can be changed via `jcmd`.

## 11. JDK Upgrade Checklist

Before moving a service to a newer JDK, complete these items:

1. Collect the full command line, including environment variables and wrapper configs.
2. Record vendor, version, build, and architecture of the active JDK.
3. Inventory all `-X`, `-XX`, `-D`, launcher, and module options.
4. Look up each flag's status on the target version: supported, deprecated, obsolete, removed, renamed, experimental, or diagnostic.
5. Cross-check vendor release notes and migration guides.
6. Identify the original goal of each flag rather than copying legacy settings blindly.
7. Maintain separate configurations per JDK release line if multiple versions must be supported.
8. Run startup tests with exact production-like arguments and environment.
9. Verify effective flags and re-measure heap, GC, CPU, latency, native memory, or logs according to the goal.
10. Record results, rollback plan, and configuration owner.

## 12. Self-Check

**Scenario 1:** The command `java -jar app.jar -Xmx2g` runs, yet the heap does not grow to the expected size. Why?

**Hint:** `-Xmx2g` appears after `-jar` and is therefore passed to the application as an argument; place the flag before `-jar`.

**Scenario 2:** The JVM starts successfully yet prints a warning about an obsolete flag. Can you conclude the setting still applies?

**Hint:** No. The flag may be recognized yet ignored. Inspect runtime flags and relevant live metrics.

**Scenario 3:** After a JDK upgrade, the JVM reports `Unrecognized VM option`. What should you do first?

**Hint:** Capture the full message, confirm the actual runtime, locate the flag source, and check release notes for the target version.

**Scenario 4:** Can you replace `-XX:MaxPermSize` with `-XX:MaxMetaspaceSize` and keep the exact same numeric value?

**Hint:** Do not replace mechanically. PermGen and Metaspace differ in how they are managed; measure metadata usage and understand the purpose of the old cap.

**Scenario 5:** Should you enable `-XX:+IgnoreUnrecognizedVMOptions` in every environment so an application runs across multiple JDKs?

**Hint:** Avoid using it by default. It can hide typos or cause important settings to be ignored. Branch configuration by version and verify effective flags.

## Conclusion

JVM options have lifecycles and support scopes specific to launcher, implementation, and JDK version. When a flag is invalid, renamed, or removed, identify the exact runtime, trace configuration sources, classify the flag's status, and understand its original goal before replacing it. After migration, verify both flag values and runtime behavior under appropriate load. This keeps JDK upgrades controlled and prevents situations where an application starts successfully yet silently runs with an unintended configuration.
