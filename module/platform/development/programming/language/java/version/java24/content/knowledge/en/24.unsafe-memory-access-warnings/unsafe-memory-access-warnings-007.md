# Using JFR and Runtime Diagnostics to Prioritize the `sun.misc.Unsafe` Replacement Roadmap

> **Chapter:** `sun.misc.Unsafe` Warnings  
> **Module:** `JAVA_VERSION_JAVA24` — surveying Java 24 capabilities that remain valuable when developing on newer JDKs, distinguishing standard features from version-dependent mechanisms, and choosing appropriate testing and upgrade practices.  
> **Updated:** 29/11/2026. [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) was implemented in **JDK 24**. Memory-access methods of `sun.misc.Unsafe` have been **deprecated for removal** since JDK 23 ([JEP 471](https://openjdk.org/jeps/471)); **JDK 27 still retains them while warning by default when called**. On JDK 27, `--sun-misc-unsafe-memory-access=warn` remains the default, **not automatically switched to `deny`**. This lesson prioritizes **diagnostic tools and supported replacement APIs**; legacy `Unsafe` APIs are mentioned only to locate and eliminate them, not to encourage writing new code with them.

## 1. The Problem: Warnings Appear Even When the App Does Not Call Unsafe

A service may not import `sun.misc.Unsafe` in any class written by the development team, yet upon upgrading from JDK 21/23 to JDK 24–27 it prints messages such as:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::objectFieldOffset has been called by
         example.library.internal.AtomicHelper (file:/.../some-library.jar)
WARNING: Please consider reporting this to the maintainers of class
         example.library.internal.AtomicHelper
WARNING: sun.misc.Unsafe::objectFieldOffset will be removed in a future release
```

This is **illustrative output**, not a log taken from a real dependency. JEP 498 helps teams discover direct code or **transitive libraries** performing memory read/write operations that lack long-term support.

The critical questions are not just "how do I silence the warning?" but:

1. **Which `Unsafe` method ran?** For example, `getInt`, `putObject`, `compareAndSwapObject`, `objectFieldOffset`, or `allocateMemory`.
2. **Which code issued the call?** Application source, a dependency, an agent, a plugin, or dynamically generated code.
3. **Is that execution branch critical?** Startup, authentication, database, hot request paths, background jobs, or rarely used features.
4. **If the JVM starts denying the operation**, which functionality breaks, what is the severity, and what is the customer impact?
5. **Is there a standard replacement API?** Typically `VarHandle` for fields/arrays on the Java heap and `MemorySegment`/`Arena` from FFM for off-heap memory.
6. **Has it been verified with runtime/JFR/CI?** Fixing local source does not prove every transitively dependent JAR is free of `Unsafe`.

**Goal of this lesson:** build an **evidence-backed inventory of call sites**, assign appropriate priorities, update/replace dependencies or code, and prove the system passes under the `deny` policy across critical test flows.

### 1.1. Do Not Confuse a Warning with an Immediate Failure

By default on JDK 24–27, the JVM **allows** `Unsafe` memory-access methods to be called while **printing a warning on first use**. Thus the application may continue running normally today. However, Java has announced a direction toward **denying in the future, then removing**; code depending on them carries JDK upgrade, maintenance, and memory-safety risks.

Switching to `--sun-misc-unsafe-memory-access=allow` only **hides the warning** without **fixing dependencies**. It is no indication that the code is now safe or future-supported.

## 2. JDK Milestones: Know Exactly What Still Applies

| JDK / milestone | Status | Meaning for diagnostics today |
|---|---|---|
| **JDK 9** | [JEP 193](https://openjdk.org/jeps/193) introduces `VarHandle`. | **Standard replacement** for many variable/field/array operations and atomic memory ordering. |
| **JDK 22** | [JEP 454](https://openjdk.org/jeps/454) standardizes FFM; JFR gains **`jdk.DeprecatedInvocation`** event. | Provides off-heap replacement tools and observation of calls to JDK APIs deprecated for removal. |
| **JDK 23** | [JEP 471](https://openjdk.org/jeps/471): `Unsafe` memory-access methods deprecated for removal. | Compilers may warn; start building a dependency inventory. |
| **JDK 24** | [JEP 498](https://openjdk.org/jeps/498): runtime warnings on `Unsafe` memory-access calls. | Defaults to `warn`; `debug`/`deny` can pinpoint and test dependency depth. |
| **JDK 25–27** | Warning mechanism and control flag remain present; Oracle JDK 27 Migration Guide continues urging migration. | **Do not** claim methods are removed or `deny` is default in JDK 27. Run audits and enforce proactive CI gates. |
| **Future JDK** | Projected roadmap may switch to default `deny` and then remove methods. | **Do not commit to a release date** before a final JEP/release note; resolve now to avoid surprises. |

**Affected scope:** JEP 498 targets **`sun.misc.Unsafe` memory-access methods** marked terminally deprecated. Do not infer that **every** method in the `Unsafe` class emits the same warning, or that the entire JDK `Unsafe` class was removed in JDK 24–27. Check the method list in [JEP 471](https://openjdk.org/jeps/471) and the target JDK Javadoc.

**No preview flag:** `--enable-preview` does not alter this warning; `--release 24` only controls source compilation target, **not** which runtime executes dependencies.

## 3. The Four `--sun-misc-unsafe-memory-access` Modes

These are runtime switches documented by the [Oracle JDK 27 java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html):

| Mode | Behavior | Diagnostic application |
|---|---|---|
| **`warn`** | Allows the operation; **at most one warning** on first use of a memory-access method in the JVM. | **JDK 24–27 default**. Initial warning flags an issue exists, but does not list all call sites. |
| **`debug`** | Still allows; **prints a warning line and stack trace on every use**. | Use in **time-bounded staging/tests** to locate the offending code path and dependency. Can produce very large logs. |
| **`deny`** | **Rejects every use** of a memory-access method with `UnsupportedOperationException`. | Use in **CI, integration tests, and controlled canaries** to uncover functionality that will break when restricted. |
| **`allow`** | Allows without warning. | Only a **temporary time-boxed workaround** while fixes are pending; do not put in long-term strategy. |

Example commands:

```bash
# Confirm current JDK default/warning:
java --sun-misc-unsafe-memory-access=warn -jar service.jar

# Capture stack traces per use in staging:
java --sun-misc-unsafe-memory-access=debug -jar service.jar

# Future test: legacy call paths will throw UnsupportedOperationException:
java --sun-misc-unsafe-memory-access=deny -jar service.jar
```

**Do not abruptly switch production to `deny`** without testing/canary and rollback plans: many libraries can touch `Unsafe` during startup or rare flows, causing cascading errors. Equally, **do not delay testing `deny`**: the gap between "merely printing a warning" and "refusing execution" is precisely the risk to evaluate.

### 3.1. Why Is `warn` Insufficient for Building an Inventory?

The JVM emits **at most one warning** in `warn` mode. When multiple dependencies use `Unsafe`, the first warning **does not represent** all remaining call paths. Conversely, `debug` provides many stack traces, yet precisely because of high frequency, **log volume can cause noise or exhaust disk** under heavy service traffic.

Therefore, combine tools:

```mermaid
flowchart LR
    A["warn: detect issue"] --> B["Startup JFR: locate call sites"]
    B --> C["debug: stack traces when needed"]
    C --> D["Static scan: find other dependencies"]
    D --> E["deny test: verify no dependencies remain"]
```

## 4. JFR: How Does the `jdk.DeprecatedInvocation` Event Help?

**Java Flight Recorder (JFR)** records structured events about JVM activity. Since JDK 22, the **`jdk.DeprecatedInvocation`** event helps identify calls to **deprecated JDK methods**, especially methods **deprecated for removal**.

For this topic, filter events with:

- **`method`** belonging to `sun.misc.Unsafe` and within the deprecated memory-access group;
- **`forRemoval = true`**;
- **`invocationTime`**: timestamp when the corresponding call was recorded;
- **`stackTrace`**: information on the **call site/caller**, helping identify the library or module owning the calling code.

Not every event named `DeprecatedInvocation` involves `Unsafe`. For example, another Java SE API deprecated for removal can emit the same event type. **Always filter by method and class name** when compiling an `Unsafe` replacement backlog.

### 4.1. Crucial Limitation: The JFR Event Is Not a Call Counter

An OpenJDK JFR engineer explained that this event "piggybacks" on **method resolution**. In the interpreter, it may record only the **first call site from a caller class to a specific method**; JIT-compiled paths can yield different call-site coverage. The event captures **one useful caller frame**, not a deep multi-layer full stack trace.

Therefore:

1. **Event count does not equal `Unsafe` call count** — never convert "12 events" into "12 memory accesses."
2. **Absence of events does not prove absence of dependent code**: the workload might not have hit that branch, recording settings may be wrong, or the method resolved before recording began.
3. **Top caller frame is not necessarily a business module**: it may be a helper inside a library. Tie it back to the dependency tree and `debug` stacks when finding the owner.
4. Use the event only to build an **evidence-backed list of methods/call sites**, combining other measurements to gauge frequency, critical paths, and impact.

### 4.2. Startup Limitation: JFR Must Be Requested from JVM Start

Official JDK 22 release notes for **JDK-8211238** state that to capture `jdk.DeprecatedInvocation` reliably, you must pass **`-XX:StartFlightRecording` directly on the JVM startup command line**. Simply running `jcmd PID JFR.start` **after** the process has started may **miss these events**, even while the recording captures other JFR events normally.

**Practical reason:** calls may already be resolved and executed before recording begins; deprecated invocation detection has startup setup constraints. When auditing `Unsafe`, prefer **relaunching a staging process with JFR from the very start**; do not conclude code is clean because a late-attached JFR shows no events.

> **Source limitation:** This behavior is documented by Oracle in JDK 22 release notes and remains an important precaution when building audit workflows on JDK 24–27. If a future JDK release improves capture mechanisms, verify with a positive-control test rather than assuming late attach replaces startup recording.

## 5. Workflow for Capturing JFR on JDK 24–27

### 5.1. Starting the Recording with the Application

The command below **requires no extra dependencies**; run with a **JDK supporting JFR** and the real application JAR in an authorized data-collection environment:

```bash
java \
  --sun-misc-unsafe-memory-access=warn \
  -XX:StartFlightRecording=filename=unsafe-audit.jfr,dumponexit=true,settings=profile \
  -jar service.jar
```

**Usage:** let the application start, exercise representative API endpoints, background jobs, and plugin paths, then **shut down gracefully** so JFR flushes to disk. If the service does not exit on its own, run a recording with `duration=...` or dump a recording already started at JVM launch using `jcmd PID JFR.dump filename=...`, with appropriate operational permissions.

**Note:** For this particular event, JFR is enabled **at JVM start**. Using `jcmd JFR.dump` to **extract data from a pre-started recording** is completely different from running `jcmd JFR.start` late.

### 5.2. Explicitly Enabling the Event and Checking Settings

To specify the event explicitly and restrict to terminal deprecations during testing, configure **directly at JVM startup**:

```bash
java \
  --sun-misc-unsafe-memory-access=warn \
  -XX:StartFlightRecording=filename=unsafe-audit.jfr,dumponexit=true,settings=profile,jdk.DeprecatedInvocation#enabled=true,jdk.DeprecatedInvocation#level=forRemoval \
  -jar service.jar
```

On modern JDKs, `level=forRemoval` focuses on methods marked for removal. Before rolling out across multiple vendors, check `jfr metadata --events jdk.DeprecatedInvocation` and `jfr configure` documentation to verify event types/settings supported by your actual JDK. Some `default.jfc`/`profile.jfc` templates already enable this event; declaring it explicitly makes audits easier to verify.

**Do not edit JFR config files bundled with the JDK directly.** If stable customization is needed, generate a separate `.jfc` file via `jfr configure`, version-control it in your pipeline, and specify settings explicitly; default events can vary by profile/vendor.

### 5.3. Reading the Recording File

```bash
# Check whether the recording contains this event:
jfr summary unsafe-audit.jfr

# Print only events related to deprecated invocations:
jfr print --events jdk.DeprecatedInvocation unsafe-audit.jfr

# Use JSON if feeding an internal parser:
jfr print --json --events jdk.DeprecatedInvocation unsafe-audit.jfr

# Inspect metadata/fields of the event type, even without a recording:
jfr metadata --events jdk.DeprecatedInvocation
```

Text output may look similar to:

```text
jdk.DeprecatedInvocation {
    method = sun.misc.Unsafe.objectFieldOffset(Field)
    invocationTime = 00:00:01.234
    forRemoval = true
    stackTrace = [
      example.library.internal.AtomicHelper.init() line: 42
      ...
    ]
}
```

The timestamps, method signatures, and stack frames above are **illustrative examples**. JFR may contain events for other deprecated JDK methods; when analyzing `Unsafe`, filter `method.getType().getName() == "sun.misc.Unsafe"` before creating backlog tickets.

### 5.4. Why Doesn't `jfr print --stack-depth=100` Produce Deeper Call Stacks?

`jfr print` prints up to `--stack-depth` frames, yet the `jdk.DeprecatedInvocation` event itself limits the caller info it records. **Increasing display depth cannot synthesize data the recording never stored**. When you need full stacks to trace from controller to helper, use **`--sun-misc-unsafe-memory-access=debug` in staging**, rather than expecting JFR to hold every frame.

## 6. Java Code Example to Read JFR and Aggregate Evidence

This example **uses supported JFR APIs** without calling any `sun.misc.Unsafe` method. It reads an **existing** recording, finds `jdk.DeprecatedInvocation` events targeting `sun.misc.Unsafe`, and prints the discovered method/caller pairs.

File `UnsafeJfrAudit.java` — runs on JDK 24+:

```java
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedMethod;
import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

public final class UnsafeJfrAudit {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java UnsafeJfrAudit <recording.jfr>");
        }

        // Group events with the same (Unsafe method, caller) into one inventory line.
        // Count is the number of OBSERVED JFR EVENTS, NOT actual call frequency.
        Map<String, Long> observedSites = new TreeMap<>();

        for (RecordedEvent event :
                RecordingFile.readAllEvents(Path.of(args[0]))) {
            if (!"jdk.DeprecatedInvocation".equals(
                    event.getEventType().getName())) {
                continue;
            }

            RecordedMethod callee = event.getValue("method");
            if (callee == null || callee.getType() == null
                    || !"sun.misc.Unsafe".equals(
                            callee.getType().getName())) {
                continue;
            }

            String caller = "<unknown-caller>";
            RecordedStackTrace trace = event.getStackTrace();
            if (trace != null && !trace.getFrames().isEmpty()) {
                RecordedMethod frameMethod =
                        trace.getFrames().get(0).getMethod();
                if (frameMethod != null && frameMethod.getType() != null) {
                    caller = frameMethod.getType().getName()
                            + "#" + frameMethod.getName();
                }
            }

            String key = "sun.misc.Unsafe#" + callee.getName()
                    + " <- " + caller;
            observedSites.merge(key, 1L, Long::sum);
        }

        if (observedSites.isEmpty()) {
            System.out.println(
                "No Unsafe events in recording; "
                + "does NOT mean the application uses no Unsafe.");
        } else {
            for (var entry : observedSites.entrySet()) {
                System.out.printf("events=%d | %s%n",
                        entry.getValue(), entry.getKey());
            }
        }
    }
}
```

Compile and run:

```bash
javac --release 24 UnsafeJfrAudit.java
java UnsafeJfrAudit unsafe-audit.jfr
```

**Interpreting the output:** Each line is an **evidence entry** of an observed deprecated method call and caller. The `events` column is merely the count of JFR records matching that key, **not method execution count**. Since the recording may omit some call sites, combine this data with static scans, `debug`, and coverage tests.

**Memory limit:** `RecordingFile.readAllEvents(...)` loads **all events** from the recording into memory. Use this only for moderately sized test files; when processing multi-GB recordings, use streaming `RecordingFile` APIs (reading event by event) or a dedicated analysis pipeline to avoid heap pressure.

### 6.1. JFR Does Not Automatically Assign Severity or "Owner Team"

Class `example.library.internal.AtomicHelper` only identifies the caller. To find which dependency owns that class, inspect:

- code source/JAR in the JVM warning (if printed);
- JVM `class+load` info, Maven/Gradle dependency trees, or SBOM;
- the transitive dependency chain pulling the JAR into the deployment;
- current version and replacement/updated library version.

Do not blame application developers solely because warnings appear in their process: the **technical root** may reside in a dependency, though the team owning the service remains responsible for tracking and updating that dependency before the deadline.

## 7. Detailed Diagnostics with `debug` and Runtime Logs

### 7.1. When to Enable `debug`?

Use it when JFR reveals a helper calling `Unsafe` yet you do not know which **controller/request/job** leads to that helper, or when you need to enumerate call paths masked by `warn` mode.

```bash
# Run only in staging/QA with representative traffic and protected logs.
java --sun-misc-unsafe-memory-access=debug \
     -jar service.jar
```

In this mode the JVM continues permitting calls while printing a **stack trace for every memory-access method invocation**. Initially this is very informative; afterwards, heavy log volume can affect CPU, I/O, storage cost, and expose sensitive class names/paths. Therefore:

1. Keep duration **short and controlled**; avoid running for hours on hot paths with millions of Unsafe calls.
2. Drive scripted workloads so stack traces correlate cleanly with endpoints, jobs, or flows.
3. Store logs within team security boundaries; **redact** paths, usernames, and sensitive metadata when filing tickets.
4. Once call sites are identified, **turn off debug** and switch to `deny`/lighter JFR testing.

### 7.2. Capturing Class-Loading / JAR Information for Callers

If a warning only reveals a class name or the app ships multiple similar JARs:

```bash
java \
  --sun-misc-unsafe-memory-access=warn \
  -Xlog:class+load=info:file=classload.log:uptime,level,tags \
  -jar service.jar
```

`-Xlog:class+load=info` logs where classes are loaded from (when the JVM/loader provides that info), mapping **caller class → artifact/JAR**. With custom class loaders or generated code, origins can be more intricate; check runtime artifacts and module graphs rather than merely grepping JAR filenames on disk.

`class+load` output is **diagnostic**; it is not a tool that automatically removes `Unsafe`. On large services, logs can grow huge, so configure paths/rotation and collect carefully.

### 7.3. `jcmd` Inspects the Right JVM, but Does Not Make Late JFR Attach Complete

```bash
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 JFR.check

# Use only when a recording was already started at launch:
jcmd 12345 JFR.dump filename=unsafe-audit-runtime.jfr
```

**Replace `12345` with the real PID**, with valid attach permissions and inside the right namespace/container. `VM.command_line` can leak credentials if the app passes secrets via system properties; redact before sharing.

For the `DeprecatedInvocation` event, **starting JFR at launch is recommended**. If the running process was not launched with `-XX:StartFlightRecording`, running `JFR.start` now is insufficient to prove presence or absence of Unsafe; plan a staging restart with explicit startup recording or use `debug` on a controlled run.

## 8. Static Scanning: Supplementing Evidence JFR May Not Have Seen

JFR depends on **actually executed code paths**; static analysis can locate references in class files never loaded during tests.

### 8.1. `jdeps --jdk-internals` Finds References to JDK Internals

```bash
# Example running on JDK 27, using the same JARs and dependencies as deployment.
jdeps --jdk-internals --multi-release 27 \
      --class-path "lib/*" app.jar
```

`jdeps` can flag classes or JARs linking to JDK internal APIs, including `sun.misc.Unsafe` usages. It **does not** tell you exactly which methods executed or runtime frequency; a reference may sit in dead code. If JARs are shaded or reflection hides dependency edges, extra inspection is needed.

**Note for JDK 24:** Do not take JDK 24's `jdeps` and pass `--multi-release 27` if the tool does not support that target; use the **JDK matching the target release**. For module-path applications, verify `--module-path`/`--add-modules` options and the real build artifact.

### 8.2. `jdeprscan` and `javac -Xlint:removal` Have Distinct Limits

```bash
# Detect Java SE APIs deprecated for removal in a built JAR.
jdeprscan --for-removal --release 27 app.jar

# When you own the source code:
javac -Xlint:removal -Xlint:deprecation \
      --release 24 -d out src/example/App.java
```

These commands are **illustrative patterns**; source files and directories must exist, and dependencies must be supplied if code requires compilation/scanning. **Do not rely on `jdeprscan` alone to find `sun.misc.Unsafe`**: the tool primarily scans **Java SE APIs**, whereas `sun.misc.Unsafe` lives in `jdk.unsupported` and belongs to internal/unsupported APIs. Combining `jdeps --jdk-internals`, JFR, warnings, and `debug` gives the proper picture.

`javac` only checks **source currently being compiled**, not prepackaged third-party bytecode; it can emit deprecation warnings for Unsafe uses in source, yet cannot guarantee dependencies are clean.

### 8.3. Building a Dependency Tree and SBOM

From class/JAR names, trace the **path pulling them into the application**:

```text
service-app
  └── core-framework
        └── transport-runtime
              └── legacy-unsafe-helper
                    └── sun.misc.Unsafe::objectFieldOffset
```

This is a **hypothetical** structure showing a *transitive dependency*, not describing a real library. Tabulate **artifact coordinates, version, module, owner, call site, and proposed fixed version**. If classes were shaded into a "fat JAR," actual class locations may not match the original Maven/Gradle dependencies; consult build manifests/SBOMs.

**Do not hex-patch vendor binary JARs** to silence warnings: instead upgrade upstream, configure a provider-supported safe implementation, or replace the library with one having clear maintenance.

## 9. Building an Evidence Inventory: Do Not Turn Event Count into Priority

Use one row per **(JDK method, caller, dependency, execution path)**. Example:

| Field to record | Illustrative example | Purpose |
|---|---|---|
| **Runtime** | HotSpot JDK 27, Linux x64, exact build | Distinguish JVM, platform, and default behavior issues. |
| **Unsafe method** | `sun.misc.Unsafe::objectFieldOffset` | Know which API category needs migration. |
| **Caller + artifact** | `example.bridge.AtomicHelper`, `bridge-x.y.jar` | Pinpoint where to patch or upgrade versions. |
| **Detection source** | JFR, `debug` stack, `jdeps`, CI `deny` | Assess confidence and reproducibility. |
| **Execution path** | Startup, payment endpoint, nightly batch | Determine impact and how to test. |
| **Reachability** | Always runs / behind feature flag / unobserved | Avoid assuming static references run frequently. |
| **Failure impact if denied** | Startup fails / feature lost / recoverable error | Basis for setting priority. |
| **Control level** | Team-owned source / vendor lib / shaded transitively | Determines remediation path. |
| **Replacement API** | `VarHandle` / FFM / newer library version | Concrete proposal, avoiding semantic mismatches. |
| **Existing tests** | Startup smoke, integration, concurrency, load test | Evidence needed to close the issue. |
| **Owner + deadline** | Responsible team, target sprint/JDK | Prevent "known but unowned" backlogs. |

### 9.1. Distinguishing "Evidence" from "Estimated Frequency"

- **JFR event:** proves **a call site was recorded** during observation; **does not prove execution count**.
- **Debug stack trace:** shows runtime call paths; log line counts reflect configuration, workload, and capture window, **not normalized throughput**.
- **Static scan:** indicates potential dependency, not necessarily reachable.
- **`deny` test:** proves a path **will fail** when denied, if the test exercises that path.
- **Application metrics / JFR CPU, allocation:** measure actual subsystem or endpoint frequency/impact, **not the standalone cost of an Unsafe call**.

To prioritize fixes, rank by **business impact + likelihood of runtime hitting the path + replacement difficulty**. Never rank "simply by how many DeprecatedInvocation events occurred."

## 10. P0–P3 Prioritization Matrix for the Replacement Roadmap

| Level | Suggested criteria | Action |
|---|---|---|
| **P0 — Upgrade blocker** | `deny` causes **startup failure** or critical security/data-flow failure; no safe fallback. | File blocker issue; upgrade dependency or code immediately, retest before upgrading runtime. |
| **P1 — High risk** | Frequently executed in hot request paths or memory-safety-sensitive data; fixed dependency available. | Prioritize next sprint; plan canary and benchmarks before rollout. |
| **P2 — Potentially affected, needs more evidence** | Static scan shows reference not yet seen at runtime, or runs only in optional features / rare batches. | Add integration tests and controlled JFR/debug, schedule version upgrade. |
| **P3 — Low current impact, still tracked** | Non-shipped test fixture, proven-disabled code path, or library has planned fix release. | Track upstream version, set due date and guard rails against regression. |

### 10.1. Two Scenarios Easy to Misprioritize

**Scenario A:** A JFR event appears once right at startup, yet the method belongs to the authentication library and identity checks run on every request. **Do not rate it P3 just because the event count is low**. Assign P0/P1 based on `deny` impact, dependent business flows, and ease of replacement.

**Scenario B:** `jdeps` flags an old library referencing `Unsafe`, yet that class resides in a plugin never loaded in production. You can rate it P2 to verify/prune the dependency; do not announce the app "calls Unsafe on every request" without evidence.

### 10.2. "Fix Code or Upgrade Dependency?" Decision Table

| Source of issue | Preferred handling | What to verify |
|---|---|---|
| Team-owned application code | Rewrite with `VarHandle`/FFM or equivalent higher-level APIs. | Atomic semantics, ordering, bounds, lifetime, and performance. |
| Dependency has stable release removing Unsafe | **Upgrade** version; avoid forking unnecessarily. | Tests, release notes, ABI/API compatibility, and license. |
| Transitive dependency pulls old version | Adjust dependency management, eliminate conflicting versions. | Effective dependency graph and shaded classes. |
| Vendor has not fixed it yet | Open issue with stack/JFR evidence, ask for roadmap. | Whether an alternative implementation or library replacement is viable. |
| Unused optional feature | Isolate/exclude dependency from runtime artifact if safe. | Startup, packaging, fallbacks, and before/after tests. |
| Agent/native integration | Check vendor support on newer JDKs; separate JNI/FFM restrictions. | Do not use `--enable-native-access` to mask `sun.misc.Unsafe` issues. |

## 11. Standard Replacement APIs by Access Pattern

JEP 471/JEP 498 recommend two **long-term supported** API groups:

1. **`VarHandle`** (standard since JDK 9): field/array/atomic operations on **Java-managed memory** with explicitly specified memory ordering.
2. **Foreign Function & Memory API (FFM)** (standard since JDK 22): `MemorySegment`, `Arena`, `ValueLayout`, and mechanisms for managing **off-heap memory** with explicit boundaries and lifetimes.

| Common legacy `Unsafe` usage | Supported replacement direction | What to verify |
|---|---|---|
| Read/write Java object field by offset | `VarHandle.get/set/getVolatile/setRelease/...` | Valid field access, access control, equivalent memory order. |
| CAS or atomic add on field | `VarHandle.compareAndSet/compareAndExchange/getAndAdd` | Return semantics, expected value, weak/strong, ordering. |
| Array element access via base+scale | Array-element `VarHandle` or standard array APIs. | Type, index, bounds checking, and throughput. |
| Off-heap read/write via integer address | `Arena.allocate` + `MemorySegment.get/set` + `ValueLayout`. | Lifetime, bounds, alignment, endianness, ownership, and close. |
| Off-heap memory copy | `MemorySegment.copy(...)` when source/destination are modeled as valid segments. | Overlap, byte size, and live memory regions. |
| Create native callbacks/functions | FFM `Linker/SymbolLookup` if suitable, or controlled JNI. | **Restricted native access** and ABI; permissions are separate from `Unsafe`. |
| Complex synchronization operations | `java.util.concurrent`, `Atomic*`, or locks/VarHandle. | Do not hand-roll lock-free data structures if standard libraries suffice. |

**Do not swap method names mechanically** and assume correctness: `getObjectVolatile`, CAS, release/acquire, and opaque accesses carry different semantics. A memory-order bug may surface only under concurrent load; "compiles cleanly with no warnings" is not enough.

## 12. Current Example 1: `VarHandle` Instead of Offsets/Unsafe CAS

This example uses **standard APIs**, obtains no `Unsafe` instance, and relies on no field offsets:

File `CounterWithVarHandle.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class CounterWithVarHandle {
    private volatile int count;

    private static final VarHandle COUNT;
    static {
        try {
            COUNT = MethodHandles.lookup()
                    .findVarHandle(CounterWithVarHandle.class,
                            "count", int.class);
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public int increment() {
        int previous = (int) COUNT.getAndAdd(this, 1);
        return previous + 1;
    }

    public int current() {
        return (int) COUNT.getVolatile(this);
    }

    public static void main(String[] args) {
        var counter = new CounterWithVarHandle();
        System.out.println(counter.increment()); // 1
        System.out.println(counter.increment()); // 2
        System.out.println(counter.current());   // 2
    }
}
```

Compile:

```bash
javac --release 24 CounterWithVarHandle.java
java --sun-misc-unsafe-memory-access=deny CounterWithVarHandle
```

Expected output:

```text
1
2
2
```

**Explanation:** `getAndAdd` is an atomic read-add-write on a `VarHandle`; the `volatile` field signals multithreaded state to readers, and `getVolatile` maintains volatile read semantics. On modern JDKs, HotSpot can optimize this operation with appropriate intrinsics/machine instructions without the app calling `Unsafe`. When migrating a complex lock-free structure, verify linearizability, overflow, visibility, and real contention.

**Access control caution:** For `private` fields of **another class**, use `MethodHandles.privateLookupIn(...)` under appropriate module-access conditions or design a permitted accessor API. Do not unconditionally open all packages with `--add-opens`.

## 13. Current Example 2: FFM Replacing Off-Heap Memory Access

File `OffHeapWithArena.java`, using standard FFM since JDK 22:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class OffHeapWithArena {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment =
                    arena.allocate(ValueLayout.JAVA_LONG);

            segment.set(ValueLayout.JAVA_LONG, 0, 42L);
            long value = segment.get(ValueLayout.JAVA_LONG, 0);
            System.out.println("value=" + value);
        } // arena.close(): ends lifetime of the allocated memory region
    }
}
```

Compile/run:

```bash
javac --release 24 OffHeapWithArena.java
java --sun-misc-unsafe-memory-access=deny OffHeapWithArena
```

Output:

```text
value=42
```

**Benefits:** `MemorySegment` carries size/lifetime info; `Arena` controls region allocation/closing, preventing typical raw-pointer bugs. With confined arenas, obey thread confinement and do not use segments after the arena closes; the JVM enforces bounds/lifetime per API.

**Do not confuse the two policies:** Safe operations like `arena.allocate` and `segment.get/set` in this example **do not require `--enable-native-access`**. If moving to FFM **restricted methods** such as `Linker.downcallHandle(...)`, `SymbolLookup.libraryLookup(...)`, or `MemorySegment.reinterpret(...)`, evaluate **per-module native-access permissions** separately per [JEP 472](https://openjdk.org/jeps/472). The `--enable-native-access` flag **does not disable** `sun.misc.Unsafe` warnings/deny, and `--sun-misc-unsafe-memory-access` **does not grant** native permissions for FFM/JNI.

## 14. Building a CI/CD Pipeline to Prove Dependencies Are Gone

### 14.1. Phase 1 — Discovery and Baseline

```text
Build artifact + dependency lock/SBOM
       ↓
jdeps --jdk-internals
       ↓
Startup JFR: jdk.DeprecatedInvocation
       ↓
Run startup + API + batch + plugin workloads
       ↓
If caller unclear: time-bounded debug stacks
       ↓
Evidence inventory and owner for each dependency
```

Document:

- JDK major/patch, JVM vendor, OS, and architecture;
- artifact/source commit, dependency versions, framework/agent versions;
- exercised endpoints/jobs, test datasets, and coverage;
- JFR settings and log storage paths;
- mapping from caller → source/JAR → owner;
- replacement API plan and required regression tests.

### 14.2. Phase 2 — Fix Directly and Upgrade Dependencies

In priority order:

1. **P0:** direct/indirect usage at startup or critical paths causing `deny` failure.
2. **P1:** unmaintained libraries, risky off-heap access code, or hot-path endpoints.
3. **P2:** rarely executed code paths still shipped inside the production artifact.
4. **P3:** fixtures/tooling not shipped at runtime or issues with scheduled upgrade releases.

After each change, run **unit/integration/concurrency tests**; do not merely watch warnings vanish during a single startup. Lock-free structures in particular need stress tests, sensible timeouts, and multithreaded correctness checks.

### 14.3. Phase 3 — `deny` Gate on the Target JVM

```bash
# Run on the exact target JDK and artifact after upgrading dependencies:
java \
  --sun-misc-unsafe-memory-access=deny \
  -jar service.jar
```

The CI gate must traverse **features likely to touch Unsafe**. If `UnsupportedOperationException` occurs in a library, record the stack/logs and fix that dependency. An early `deny` failure can prevent downstream branches from running, so **fix and rerun** until all critical scenarios complete.

**Close an issue** only with evidence that:

- no findings remain in static scans of the real artifact (or remaining findings have documented rationale, owners, and plans);
- representative workloads ran under `deny` and tests passed;
- JFR/debug on the new build found no additional related call sites;
- performance/correctness showed no unacceptable regression;
- automated checks prevent the old dependency from creeping back in future builds.

**Never claim "100% Unsafe-free" solely from an empty recording**. A dynamic call site or plugin active only in production may not have executed in the test environment.

### 14.4. Phase 4 — Canary and Rollback

For large services, after CI passes, run an observable canary monitoring startup, p95/p99, throughput, memory, GC pauses, native memory, error rates, and exercised features. Define clear rollback criteria. **Do not use `allow` to mask all warnings as a default rollback mechanism**; if forced to use it temporarily, require an owner, ticket, deadline, and dependency upgrade plan.

## 15. Avoiding Confusion Between JEP 498 and Other JDK Warnings

| Symptom / flag | Actual topic | Handled by `--sun-misc-unsafe-memory-access`? |
|---|---|---|
| `WARNING ... sun.misc.Unsafe::getInt/putObject/...` | **JEP 498**: `sun.misc.Unsafe` memory-access methods deprecated for removal. | **Yes**, use `warn/debug/deny` to inspect; do not use `allow` as a fix. |
| `WARNING ... native access` | **JEP 472**: JNI or restricted FFM operations lack native access. | **No.** Grant narrowly with `--enable-native-access=...` and test `--illegal-native-access=deny`. |
| `--add-opens`/`InaccessibleObjectException` | Deep reflection / JPMS encapsulation. | **No.** Fix code/reflection or open exact packages deliberately; does not replace Unsafe migration. |
| `UnsupportedOperationException` under `deny` | Unsafe memory method rejected by the JVM. | **Yes**, locate caller and fix before deploying under equivalent mode. |
| `IllegalCallerException` under native `deny` | Restricted JNI/FFM lacks privilege. | **No.** This is the per-module native-access policy. |
| `IllegalAccessError` when using other JDK internal APIs | Module exports/access rules or incompatible linking. | **Not necessarily** related to `sun.misc.Unsafe` memory calls. |
| `NoSuchMethodError` after upgrade | Method removed or binary mismatch. | **Not solved by `allow`**; inspect bytecode/JAR/API versions. |
| `jfr summary` shows no `DeprecatedInvocation` | Not captured, code path never ran, or no calls exist. | **Inconclusive alone**; check JFR startup caveat, settings, and static scans. |

**Policy distinction:** Native code can be dangerous, yet **JEP 472 and JEP 498 govern two different API groups**. An app using both JNI and `Unsafe` may need **two independent migration plans**.

## 16. Scenario and Remediation Table

| Scenario | Correct explanation | Investigation steps |
|---|---|---|
| Only one warning at startup | `warn` caps output at one warning; more call sites may exist. | Capture JFR from startup, use `debug` in staging, scan dependencies. |
| JFR shows two events while debug logs thousands of lines | Event is not a frequency counter; `debug` logs per invocation. | Use events as inventory; measure hot paths with a separate profiler/APM. |
| JFR empty after `jcmd JFR.start` on running app | `DeprecatedInvocation` requires startup setup. | Restart staging with `-XX:StartFlightRecording`. |
| JFR reports `Unsafe` without showing JAR | Stack may hold only one caller frame, generated code/custom loader. | Enable `debug`/`class+load`, inspect SBOM and CodeSource. |
| `jdeps` flags Unsafe yet `deny` tests PASS | Code path never ran or is excluded from deployed package. | Increase coverage; verify runtime dependencies and plugin activation. |
| `jdeprscan` does not report Unsafe | Tool focuses on Java SE deprecations; Unsafe is in `jdk.unsupported`. | Use JFR, `jdeps --jdk-internals`, warning/debug. |
| Replaced Unsafe with `VarHandle` but counter fails under load | Ordering/CAS semantics differ or code has a race. | Multithreaded stress tests; verify expected/set/acquire/release. |
| Replaced off-heap with FFM yet calls fail after arena close | Lifetime enforced by JVM; memory-management logic mismatched. | Redesign ownership and lifetime; add tests. |
| Switched to FFM and native access warning appears | Calling restricted FFM method/FFI; separate policy. | Check JEP 472; grant exact module or avoid restricted API. |
| Upstream has no fix yet | Dependency still needs support for current JDK. | Open issue with evidence; evaluate alternative libraries and deadline. |
| `-Xlog:class+load` produces too much data | Logging every class in complex startups is verbose. | Limit duration, rotate logs, check paths and redaction. |
| Enabling `debug` slows the system | Printing stacks on every Unsafe call incurs CPU/log I/O cost. | Use only in test/staging, sample small workloads, disable after analysis. |
| CI `deny` passes yet production still warns | Artifact/agent/plugin/runtime flags differ from CI or branch untested. | Diff image digest, deps, traffic coverage, startup args, and agents. |
| JDK 27 default is still `warn` | Matches Oracle JDK 27 java launcher. | Still test `deny` proactively for future tightening; do not guess releases. |

## 17. Work Checklist for PRs

```text
[ ] Record actual JVM vendor, version, patch, OS/CPU, and artifact digest.
[ ] Run JFR from JVM startup, not merely late-attached JFR.start.
[ ] Confirm jdk.DeprecatedInvocation event is enabled with appropriate settings.
[ ] Read JFR, filter methods in sun.misc.Unsafe, never treat event count as calls.
[ ] Supplement with controlled debug stacks and class+load when attribution is missing.
[ ] Run jdeps --jdk-internals, cross-check transitive deps/SBOM.
[ ] Understand limitations of jdeprscan and static scans.
[ ] Inventory method, caller, dependency, owner, critical path, and tests.
[ ] Assign P0/P1/P2/P3 by deny impact + reachability, not event count.
[ ] Prioritize upgrading dependencies with supported fixes.
[ ] For self-owned code, use VarHandle/FFM or standard concurrency APIs.
[ ] Verify memory ordering, bounds, lifetime, and concurrency correctness.
[ ] Run --sun-misc-unsafe-memory-access=deny in CI/integration.
[ ] Re-run tests after each fix to uncover branches masked by earlier failures.
[ ] Canary test: p99, CPU, memory, throughput, and business correctness.
[ ] Redact JFR/logs/JVM args before sharing; protect artifact files.
[ ] Maintain rollback plan and deadline for unfixed exceptions.
[ ] Prevent old dependencies from reappearing in future builds.
```

### 17.1. Ticket Closure Criteria

An `Unsafe` replacement ticket is considered complete when:

1. **Owner and root cause identified**: class/call-site name, artifact/version, source code or dependency path.
2. **Real remediation applied**: switched to standard APIs, upgraded dependency, removed unused library, or changed vendor.
3. **`deny` test evidence exists** for applicable flows; never automatically treat silenced warnings as success.
4. **No regressions** observed in correctness, concurrency, memory safety, or latency on target workloads.
5. **Guard rails** check JDK/dependency changes, and any remaining exceptions are tracked with deadlines.

## 18. Practice Exercises and Self-Check Questions

**Exercise 1 — JDK 27 default:** Why is the statement "JDK 27 removed `sun.misc.Unsafe`, so old code cannot run" false? Distinguish **deprecated for removal**, **default warning**, **explicit `deny`**, and **future method removal**.

**Exercise 2 — Startup JFR:** Construct a command running `service.jar` with `-XX:StartFlightRecording` and `--sun-misc-unsafe-memory-access=warn`. Why might calling `jcmd JFR.start` after 5 minutes yield incomplete results?

**Exercise 3 — Event counts:** A recording has 4 `jdk.DeprecatedInvocation` events pointing to `sun.misc.Unsafe`, while the debugger logs thousands of lines. Why can't you conclude Unsafe was only used 4 times?

**Exercise 4 — Assigning ownership:** JFR reports caller `example.transport.AtomicHelper`, `jdeps` shows `transport-runtime.jar`, and the dependency tree shows a framework transitively pulling this artifact. Identify the version-upgrade owner, how to verify an upstream fix, and acceptance criteria.

**Exercise 5 — Prioritization:** A library has one event at startup and `deny` prevents the whole service from starting. Classify as P0 or P3? **Hint:** business/operability impact outweighs event count.

**Exercise 6 — VarHandle:** Run `CounterWithVarHandle` and explain the difference between `getAndAdd` and a non-atomic `get`/`set` pair. Write a multithreaded test and inspect the final result.

**Exercise 7 — FFM:** Run `OffHeapWithArena`, then try accessing `segment` **after the arena is closed** in a separate test. Why is this a more helpful safeguard than raw memory addresses?

**Exercise 8 — Two policies:** An app replaces `Unsafe.allocateMemory` with FFM yet calls `Linker.downcallHandle`. Why might Unsafe warnings disappear while `--enable-native-access=<module>` is still needed?

**Exercise 9 — CI false negatives:** `jdeps --jdk-internals` finds nothing and `deny` tests PASS, yet production still warns due to a plugin loader. Propose ways to test dynamic plugins, startup flags, agent injection, and capture JFR/debug in staging.

**Exercise 10 — Migration plan:** Given three findings: (A) `Unsafe` in an auth library failing startup under `deny`, (B) `Unsafe` in an async transport hot path with a fixed newer dependency, (C) a static reference in a test-only fixture not shipped to production. Assign P0–P3 levels, remediation, owner, and test evidence.

## 19. Conclusion: Workflow to Apply Through Current JDKs

**JEP 498 does not ask learners to suppress a warning and move on; it signals a compatibility issue that must be resolved.** On **JDK 24–27**, `sun.misc.Unsafe` memory-access methods are deprecated for removal and **warn by default** when used, not yet denied by default on JDK 27. For a sustainable upgrade, you must know **which methods are called**, **which dependencies own the call sites**, and **the impact under `deny`**.

**JFR `jdk.DeprecatedInvocation`** is a structured inventory tool, especially when **starting the recording alongside the JVM**; it **does not** replace full-stack `debug`, is not a call-frequency counter, and can miss unexecuted branches. Combine it with `jdeps --jdk-internals`, class-loading logs, SBOMs, and CI `--sun-misc-unsafe-memory-access=deny`. Prioritize P0/P1 by startup, critical paths, data safety, and upgradability—not by event count.

**Current replacement paths** are `VarHandle` for field/array/atomic access, **FFM `MemorySegment`/`Arena`** for off-heap memory, and standard concurrency APIs rather than hand-writing primitives with `Unsafe`. Consider a fix complete only when **semantics are preserved, concurrency/lifetime tests exist, and CI passes `deny` across critical paths**. `allow`, `--add-opens`, or native-access grants are not fixes for `sun.misc.Unsafe`.

## 20. Official Sources and Further Reading

1. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — warnings since JDK 24, `allow/warn/debug/deny` flags, and upgrade goals.
2. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — method list, removal rationale, and replacement APIs.
3. [Oracle — JDK 24 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JDK 24 runtime warning milestone.
4. [Oracle — Java SE 27: The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `--sun-misc-unsafe-memory-access` and `warn` default still in effect.
5. [Oracle — JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — plan to retire `sun.misc.Unsafe`, VarHandle/FFM recommendations.
6. [Oracle — JDK 22 Consolidated Release Notes, JDK-8211238](https://www.oracle.com/java/technologies/javase/22all-relnotes.html) — `jdk.DeprecatedInvocation` event and the limitation that recording must start at JVM startup.
7. [Erik Gahlin (OpenJDK JFR) — Deprecated Event](https://egahlin.github.io/2024/05/31/deprecated-event.html) — `method`/`forRemoval`/`stackTrace` fields, single caller-frame limit, interpreter/JIT call sites.
8. [Oracle — Java SE 27: jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — `jfr print --events`, `jfr metadata`, `jfr summary`.
9. [Oracle — Java SE 27: jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `VM.command_line`, `VM.flags`, `JFR.check`, `JFR.dump`.
10. [Oracle — Java SE 27: JFR Configuration](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html) — `default.jfc`/`profile.jfc`, custom settings, and overhead.
11. [OpenJDK — JEP 193: Variable Handles](https://openjdk.org/jeps/193) and [Oracle — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — replacements for field/array/atomic accesses.
12. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM standard since JDK 22.
13. [Oracle — Arena (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) and [MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — managing foreign memory with bounds and lifetime.
14. [Oracle — Java SE 27: jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — locating JDK internal dependencies.
15. [Oracle — Java SE 27: jdeprscan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — scanning deprecated Java SE APIs, limits when scanning `sun.misc.Unsafe` in `jdk.unsupported`.
16. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — native access permissions are a **different** mechanism from the `Unsafe` policy.
17. [Inside.java — Peaceful and Bright Future of Integrity by Default](https://inside.java/2025/01/03/evolving-default-integrity/) — relationship between Unsafe warnings, JFR, and migrating to modern APIs.

> **Verification scope:** Commands are tied to specific JVMs/JDKs and must be run in authorized environments while protecting JFR/log artifacts. Never infer production cleanliness solely from a single warning, an empty JFR, or a brief CI smoke test. This is the **STEP 4 content authoring** stage, not a STEP 6 technical Content QA pass or a production system benchmark.
