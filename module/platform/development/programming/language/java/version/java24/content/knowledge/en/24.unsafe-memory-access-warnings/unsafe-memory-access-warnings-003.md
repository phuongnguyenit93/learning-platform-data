# Runtime Warning Behavior and Identifying Callers in Dependent Libraries

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** sun.misc.Unsafe Warnings.
>
> **Objective:** understand how JEP 498 warns on unsupported `sun.misc.Unsafe` memory operations starting in Java 24; distinguish `warn`, `debug`, `allow`, and `deny`; locate the exact library/JAR causing warnings even when application code does not call `Unsafe` directly; and plan a safe upgrade using `VarHandle` and the Foreign Function & Memory API (FFM).

**Status as of 29/11/2026:** **JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe** was introduced in **JDK 24**. From then on, **executing** affected memory-access methods emits a runtime warning. Both the **JDK 24 and JDK 27** `java` specifications confirm the current default is `--sun-misc-unsafe-memory-access=warn`: permitting the call while **warning at most once per JVM process**. Do not claim "JDK 26 or 27 already defaults to `deny`" merely because an earlier removal roadmap projected it.

**Current recommendation:** **use `debug` when investigating; upgrade libraries or swap implementations; run `deny` in CI to test removal readiness; do not keep `allow` as a long-term solution.** All of the options above apply to the **JVM at runtime**, not `javac`, and do not require `--enable-preview`.

## 1. Why Does `sun.misc.Unsafe` Appear in Application Logs?

`sun.misc.Unsafe` is an **unsupported** API used by many Java libraries to:

- Read/write object fields and array elements via offsets.
- Perform low-level compare-and-swap (CAS) and volatile/ordered memory operations.
- Allocate, read, write, or free **native/off-heap memory**.
- Look up field positions via calls such as `objectFieldOffset(...)`.
- Optimize buffers, serialization, concurrent data structures, or framework internals.

These techniques were useful before Java provided enough standard primitives. However, they couple libraries to JVM implementation details, pose **memory safety** risks, complicate maintenance, and lack guarantees across JDK releases.

Even before JDK 24, Java provided standard replacements:

| Need | API to consider | Standardization milestone |
| --- | --- | --- |
| Typed field/array read/write, CAS, ordering control | **`VarHandle`** (`java.lang.invoke`) | JDK 9, JEP 193 |
| Allocating/managing native memory with explicit lifetime | **`Arena`, `MemorySegment`, `ValueLayout`** | JDK 22, JEP 454 |
| Calling structured native functions / FFI | **FFM API** and appropriate linker | JDK 22, JEP 454; certain native operations are restricted |
| Byte buffers | **`ByteBuffer`** or FFM when specific native regions are needed | Depends on data processing requirements |
| Concurrent counters/references | `AtomicInteger`, `AtomicReference`, `VarHandle` | Standard APIs with clear contracts |

**You cannot automatically replace every `Unsafe` call with an API just because the name sounds similar.** You must compare *memory ordering*, atomicity, lifetime, thread confinement, alignment, and heap/off-heap boundaries. For third-party libraries, **upgrading to a version supporting the newer JDK** is usually better than patching bytecode yourself or keeping an outdated fork.

## 2. Timeline to Distinguish

| Java version | Key change | Impact on applications |
| --- | --- | --- |
| **JDK 9** | **JEP 193** introduces `VarHandle` | Standard API for variable access/CAS |
| **JDK 22** | **JEP 454** finalizes FFM API | Native memory region and lifetime model replacing many Unsafe uses |
| **JDK 23** | **JEP 471** deprecates `sun.misc.Unsafe` memory-access methods for removal | Compiling code that calls them may emit deprecation warnings |
| **JDK 24** | **JEP 498** adds **runtime warning** | Already-compiled libraries can still emit warnings at execution time |
| **JDK 25–27** | `--sun-misc-unsafe-memory-access` option remains active; JDK 27 docs still state default `warn` | Use `debug/deny` to prepare; do not speculate on default-change dates |
| **Future** | Certain methods may be denied by default or removed | Must **eliminate reliance on unsupported APIs** before upgrading the JDK |

JEP 498 sets a **warn → restrict → remove** direction for unsupported calls, but **actual enforcement dates must come from the release in use**, rather than taking a projected date from a historical document as current reality.

**JDK 24 does not remove all of `sun.misc.Unsafe` immediately.** Nor does the mere presence of this class in code or on the classpath **automatically trigger a runtime warning**; this warning is tied to **executing a memory-access method within JEP 498 scope**.

## 3. Warning Scope: Which Methods, and When?

Examples of commonly involved groups:

- `objectFieldOffset(...)` and field-offset calculation operations.
- `getInt(...)`, `putInt(...)`, `getObject(...)`, `putObject(...)` with object/offset or raw memory overloads.
- `compareAndSwapObject(...)`, `compareAndSwapInt(...)`, and low-level atomic update methods.
- `allocateMemory(...)`, `freeMemory(...)`, and off-heap memory access operations.

The exact list and overloads are determined by **JEP 471/498** and the JDK implementation; **not every method** in `sun.misc.Unsafe` has the same deprecation status. When classifying a call, check the exact signature and JDK Javadoc rather than concluding "all Unsafe calls are blocked."

Two different scenarios:

```text
Compiling library                Starting and running application
       │                                    │
   javac sees call                          │
   @Deprecated(forRemoval) API              │
       │                                    │
   compiler warning                         │
                                            │
                                 executes a memory-access method
                                            │
                                    JEP 498 runtime warning
```

- **Compile-time warning**: appears when you compile source referencing a deprecated API.
- **Runtime warning**: appears when prepackaged code in another JAR **actually calls** an affected method on JDK 24+.

Thus, **a clean build or a project not importing `Unsafe` directly does not prove safety**. For instance, a JSON/concurrency/networking library may contain `Unsafe` code invoked indirectly across multiple layers.

## 4. The Four `--sun-misc-unsafe-memory-access` Values

Place the option **before** `-jar`, main class name, or `--module`:

```bash
java --sun-misc-unsafe-memory-access=warn -jar app.jar
```

| Value | Warning | Allows calling memory-access methods? | Purpose |
| --- | --- | --- | --- |
| **`warn`** | **At most one warning per process** on first use | **Yes** | Default on JDK 24–27 per current manual |
| **`debug`** | One warning line **and stack trace per call** | **Yes** | Find multiple call sites and indirect dependencies |
| **`allow`** | Suppresses this warning output | **Yes** | Temporary noise reduction once risk is assessed |
| **`deny`** | Rejects with `UnsupportedOperationException` at each prohibited call | **No** | **Pre-testing for future restriction**; discovers broken functional paths |

**Critically important:** `debug` can generate **massive stack traces** under high-load applications; do not leave it enabled widely on production traffic. `deny` can cause library initialization to fail or infrequently used code paths to start erroring. Run in test/CI environments with broad test coverage before considering policy changes.

### 4.1. Testing Each Mode in a Controlled Way

```bash
# 1. Observe the first call (current default).
java --sun-misc-unsafe-memory-access=warn -jar app.jar

# 2. Capture call stacks for every use in a small test set.
java --sun-misc-unsafe-memory-access=debug -jar app.jar

# 3. Test simulating the API being blocked in the future.
java --sun-misc-unsafe-memory-access=deny -jar app.jar

# 4. Only in situations requiring keeping the system running while awaiting a fix.
java --sun-misc-unsafe-memory-access=allow -jar app.jar
```

No mode turns `Unsafe` into a **long-term guaranteed API**. `allow` only **silences the warning**; a future JDK that completely removes the methods cannot be "restored" via `allow`.

### 4.2. `deny` Is Not "JVM Always Crashes at Startup"

When a memory-access call is blocked, **`UnsupportedOperationException` is thrown at that call site**. If uncaught, the exception may propagate to the startup thread or request handler; some frameworks may **catch the exception and automatically fall back** to another implementation.

Therefore:

- `deny` + successful application startup only proves **executed paths** caused no unhandled errors.
- `deny` + a failing request/test helps pinpoint the dependency path.
- Tests must check **functional results**, logs, latency, and fallback performance, not just the exit code.

## 5. What Does the Runtime Warning Look Like?

Example log format from a synchronization library using Guava; **names and paths are illustrative only** and must not be taken as a claim that every version of Guava has an issue:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::objectFieldOffset has been called by
         com.example.concurrent.LegacyAtomicHelper
         (file:/opt/app/lib/legacy-concurrency.jar)
WARNING: Please consider reporting this to the maintainers of class
         com.example.concurrent.LegacyAtomicHelper
WARNING: sun.misc.Unsafe::objectFieldOffset will be removed in a future release
```

Useful information:

| Warning part | What can be inferred? | What cannot yet be inferred? |
| --- | --- | --- |
| `sun.misc.Unsafe::objectFieldOffset` | **The Unsafe method actually called** | Not necessarily that every request uses this method |
| `called by com.example...` | The class directly calling Unsafe | Not necessarily that this class is application code |
| `file:/.../legacy-concurrency.jar` | Class location at runtime, helping find the JAR artifact | Does not auto-identify exact Maven version if the JAR was shaded/renamed |
| Maintainer reporting line | Need to upgrade/migrate the library | Does not mean the JVM has immediately stopped supporting the app |
| `will be removed in a future release` | Clear compatibility risk | Does not state a current **date** or **default-deny JDK** |

**The JDK warns when code is executed, not merely when a JAR sits in the `lib` folder.** Some call sites only appear when traffic hits specific TLS, buffer cleanup, codec, cache, or serialization paths.

### 5.1. Single Warning Can Mask Other Call Sites

The default `warn` outputs **at most one message**. If library A touches `Unsafe` at startup, library B calling `Unsafe` later may **emit no additional warning** in the same process.

```text
Startup:
    library A -> Unsafe.objectFieldOffset  → warning (first time)
    library C -> Unsafe.getInt              → no new warning

After a few minutes:
    library B -> Unsafe.allocateMemory      → no new warning

Wrong conclusion: "Only library A uses Unsafe".
```

To uncover multiple paths, rerun with **`debug`** and exercise representative workloads. A single-line log **is not a complete inventory**.

## 6. Tracing Callers in Dependent Libraries with `debug`

### Step 1 — Confirm the Actual Running JVM

```bash
java --version
java --sun-misc-unsafe-memory-access=warn -version
```

Run in the **actual container/JVM runtime**, not just the build environment. If a service uses a custom launcher, pass the flag to the JVM **actually spawned by the launcher**; setting flags in a different terminal has no effect.

### Step 2 — Collect Stack Traces in a Test Environment

```bash
# Linux/macOS: redirect stderr separately; do not run on sensitive traffic.
java --sun-misc-unsafe-memory-access=debug -jar app.jar 2> unsafe-debug.log
```

On PowerShell:

```powershell
java --sun-misc-unsafe-memory-access=debug -jar app.jar 2> unsafe-debug.log
```

In practice, replace `app.jar` with your application artifact and trigger the functional paths under investigation. The log file is a **local investigation artifact** whose permissions and deletion must follow security policies because stack traces can reveal class names, internal paths, and application topology.

### Step 3 — Read the Stack Trace from Inside Out

```text
WARNING: sun.misc.Unsafe::getLong called by
         com.vendor.buffer.NativeMemoryAccessor
         (file:/srv/app/lib/buffer-utils-2.7.jar)
    at com.vendor.buffer.NativeMemoryAccessor.read(...)
    at com.vendor.buffer.BufferDecoder.decode(...)
    at com.example.payment.PaymentHandler.process(...)
    at ...
```

In this example:

1. **Unsafe method:** `getLong` — the operation needing replacement.
2. **Direct caller:** `NativeMemoryAccessor` — the class executing the unsupported API.
3. **Artifact:** `buffer-utils-2.7.jar` — the upgrade candidate.
4. **Application entry point:** `PaymentHandler.process` — the code path to include in regression tests.

When classes are **shaded**, repackaged, or embedded in a **fat JAR**, packages may be renamed and locations point only to `app.jar`. In that case, consult dependency lockfiles, build metadata, library sources, or team-owned artifact maps to find the origin. **Do not** guess dependency names solely from a similar-looking class name.

### Step 4 — Inspect the Dependency Chain

Maven example, inside a project with `pom.xml`:

```bash
mvn dependency:tree
```

Gradle example, inside a project with Gradle configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

These are **reference commands for learners**, not instructions to run on production. With Gradle on Windows, `gradlew.bat` can be used. If a transitive dependency pulls in an old library version:

```text
service
  └── framework A
        └── transport B
              └── unsafe-helper C  ← class directly calling Unsafe
```

Update at the **appropriate version-management layer**: the framework's dependency management/BOM or the module owning the dependency, avoiding ad-hoc version overrides that could cause ABI conflicts.

## 7. `jdeps --jdk-internals`: Static Scanning to Supplement Runtime Logs

`jdeps` can find **static references** from class files to JDK internal APIs:

```bash
# Use jdeps from the matching JDK, e.g. JDK 24.
jdeps --jdk-internals --recursive --multi-release 24 \
      --class-path "lib/*" app.jar
```

Individual dependency JARs can be scanned if packaged separately:

```bash
for jar in lib/*.jar; do
  echo "=== $jar ==="
  jdeps --jdk-internals --multi-release 24 "$jar"
done
```

`--multi-release 24` analyzes the corresponding class versions of a **multi-release JAR**. If an artifact uses a complex classpath/module path, configure dependencies properly so `jdeps` resolves needed classes.

**Strengths and weaknesses of static scanning:**

- Can detect dependencies **referencing `sun.misc.Unsafe`** even if the code path has not executed.
- Can be used to **audit JARs destined for production** before deployment.
- **Does not** prove a risky method **is actually invoked** at runtime.
- Can **miss reflection, MethodHandles, bytecode generation, native bridges, or dynamically loaded libraries**.
- `jdeps --jdk-internals` finds internal API references in general; **it does not automatically classify** whether each reference belongs to JEP 498's memory-access list.

A reliable inventory should combine **static scanning + runtime debug + dependency graph + test workloads**, rather than relying on a single command.

### 7.1. Common Mistake When Scanning Only `app.jar`

A Spring Boot/fat JAR may contain **nested JARs** inside. `jdeps` does not necessarily unpack and analyze every nested JAR like the framework's actual runtime classpath. For complete results, scan **individual dependency JARs** from build artifacts or a properly structured runtime classpath.

Do not take `jdeps` producing "no output" as a guarantee that the application does not use `Unsafe`. Static scanning does not observe classes/code generated or loaded after the JVM starts.

## 8. Real-World Dependency Examples and Accurate Interpretation

### 8.1. Maven and Guava: Warnings Outside Application Code

In issue **Apache Maven MNG-8399**, Maven **3.9.9** running on JDK 24 emitted a warning about:

```text
sun.misc.Unsafe::objectFieldOffset
com.google.common.util.concurrent.AbstractFuture$UnsafeAtomicHelper
.../maven/lib/guava-33.2.1-jre.jar
```

Maven recorded the fix in **3.9.10**. This case teaches three things:

1. Warnings can come from the **build tool itself**, even before the application JAR runs.
2. The `maven/lib/...` path shows this is a **Maven runtime dependency**, not necessarily Guava inside the app.
3. You should upgrade the **corresponding Maven/tool distribution**, rather than editing `pom.xml` to change Guava for an unrelated application.

If a modern Maven application build still shows warnings, read the **actual class/JAR name** and Maven version. The historical example above does not prove Maven or Guava still uses Unsafe in every newer release.

### 8.2. Netty: Status Varies by Major/Minor Version

Per Netty documentation updated in 2026:

- **Netty 4.1** has cases still using `sun.misc.Unsafe` for accessing/freeing native/off-heap memory; the Netty team documents compatibility flags for this branch.
- **Netty 4.2** added paths using **`MemorySegment`/FFM**. On Java 25+ with proper configuration, Netty docs guide using **native access** to avoid `Unsafe` by default.
- Switching implementations can alter performance and how direct buffers are freed; check the **exact Netty version**, JDK, and chosen transport.

Example guidance **for Netty 4.2 on Java 25+**, when the app runs on the classpath/unnamed module:

```bash
java --enable-native-access=ALL-UNNAMED -jar app.jar
```

If Netty is on the module path, Netty docs suggest granting access to module `io.netty.common` instead of `ALL-UNNAMED`.

**Two completely different flags:**

- `--sun-misc-unsafe-memory-access=...` controls use of **unsupported memory-access methods of `sun.misc.Unsafe`**.
- `--enable-native-access=...` grants permission for **restricted native operations** in JNI/FFM per their respective contract.

**Do not use `--enable-native-access` to "turn off" Unsafe warnings.** When switching from `Unsafe` to FFM, restricted operations themselves may require native-access permissions, which is a **separate security decision/evaluation**. Granting permissions is not harmless and should be scoped to only the necessary modules.

### 8.3. Do Not Lump All Java 24 Warnings into One Error

JDK 24 also has **warnings for JNI/FFM native access** per JEP 472; later Java versions further tighten other warnings. If the log states:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe ...
```

that is **JEP 498**. If the log mentions `--enable-native-access`, native library loading, or `System.loadLibrary`, follow the **JEP 472/FFM mechanism**. Do not pass an arbitrary flag hoping to "disable all warnings."

## 9. Replacing `Unsafe` with `VarHandle` for Heap Operations

Suppose a legacy library uses **field offsets and CAS** to update a variable inside an object. In modern Java, `VarHandle` operates by **field name and type**, with contracts for ordering and atomicity.

**Complete** example, usable from JDK 9+ without generating JEP 498 warnings:

**File:** `VarHandleCounterDemo.java`

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleCounterDemo {
    private volatile int count;

    private static final VarHandle COUNT;

    static {
        try {
            COUNT = MethodHandles.lookup().findVarHandle(
                    VarHandleCounterDemo.class, "count", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public boolean compareAndSetCount(int expected, int newValue) {
        return COUNT.compareAndSet(this, expected, newValue);
    }

    public int getCount() {
        return (int) COUNT.getVolatile(this);
    }

    public static void main(String[] args) {
        var counter = new VarHandleCounterDemo();
        System.out.println(counter.compareAndSetCount(0, 5)); // true
        System.out.println(counter.compareAndSetCount(0, 9)); // false
        System.out.println(counter.getCount());              // 5
    }
}
```

Run with JDK 24 or a newer JDK:

```bash
javac --release 24 VarHandleCounterDemo.java
java --sun-misc-unsafe-memory-access=deny VarHandleCounterDemo
```

Because the example **does not use `Unsafe`**, `deny` does not block these operations. This test confirms **a standard replacement works when Unsafe memory-access is blocked**, not that an entire project is free of `Unsafe`.

**Points to watch during migration:**

- `VarHandle.compareAndSet` has **volatile**-style ordering; choosing `get`, `getOpaque`, `getAcquire`, `getVolatile`, `setRelease`, etc., must follow the required **memory model**.
- `VarHandle` has signature polymorphism and checks coordinate types/field type at invocation; do not use raw offsets or type-unsafe casts to "recreate Unsafe."
- For private fields in **another module**, lookup must respect access checks and appropriate `module opens`; the best solution is for the owning library to expose a stable API rather than abusing `--add-opens`.
- You can use `AtomicInteger` or `java.util.concurrent.atomic` classes when you do not need to create a custom `VarHandle`.
- Migrating CAS requires checking **comparison/identity** semantics, ordering, invariants, and retry logic rather than mechanically renaming functions.

## 10. Replacing `Unsafe.allocateMemory/getLong/freeMemory` with FFM

If a library uses **native/off-heap memory**, `java.lang.foreign` provides access with explicit bounds, alignment, and lifetime. The FFM API has been **standard since JDK 22**, so the example runs on JDK 24 **without preview**.

**File:** `ForeignMemoryDemo.java`

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ForeignMemoryDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory = arena.allocate(ValueLayout.JAVA_LONG);
            memory.set(ValueLayout.JAVA_LONG, 0, 42L);
            long value = memory.get(ValueLayout.JAVA_LONG, 0);
            System.out.println(value); // 42
        } // Arena closes: native memory region can no longer be accessed.
    }
}
```

Run:

```bash
javac --release 24 ForeignMemoryDemo.java
java --sun-misc-unsafe-memory-access=deny ForeignMemoryDemo
```

**Value over Unsafe:**

| Usually your own responsibility with Unsafe | Clarified via API in FFM |
| --- | --- |
| Manual address/offset arithmetic | `MemorySegment`, `ValueLayout`, contracted indices/offsets |
| Reading/writing beyond allocated region | Bounds checking via `MemorySegment` |
| Forgetting to free native allocation | `Arena` supports clear lifetime, `try-with-resources` |
| Use-after-free | Closing arena invalidates the segment |
| Unclear which thread may use the memory | `Arena.ofConfined()` binds to creating thread; `Arena.ofShared()` for multi-thread models |
| Unclear alignment/representation | `ValueLayout` describes type and alignment |

**Do not assume every FFM call is automatically safe or requires no permission:** **restricted** operations such as certain native linker calls or creating segments from arbitrary addresses may require `--enable-native-access`. The example above allocating/reading/writing an `Arena`-managed segment **does not need full native access enabled** just to run.

### 10.1. Do Not Copy Unsafe Semantics Verbatim to FFM

When migrating, check:

- **Thread confinement:** `Arena.ofConfined()` is not for arbitrary concurrent access from multiple threads.
- **Byte order:** binary data exchanged over network/files needs protocol-specified endianness; use an appropriate layout.
- **Alignment:** do not unintentionally read `JAVA_LONG` from an unaligned address.
- **Lifetime:** do not let a `MemorySegment` escape scope for use after the arena closes.
- **Concurrency:** coordinate access to shared segments; do not assume FFM provides automatic synchronization locks.
- **Native library integration:** FFM linker/calling conventions, permissions, OS/ABI, and latency differ from raw `Unsafe`.

## 11. Remediation Roadmap When Logs Point to a Dependent Library

A sensible sequence:

1. **Record the JDK and workload.** Capture `java --version`, artifact version, provider/OS, flags, and the code path triggering the warning.
2. **Enable `debug` in tests** and collect the direct calling class, `Unsafe` method, JAR location, and stack trace.
3. **Scan with `jdeps --jdk-internals`** to catch static references not hit in tests; check nested/transitive JARs.
4. **Build an inventory**: group by dependency, version, method, impact on startup/requests, and owner/maintainer.
5. **Find a supported library release** that migrated to `VarHandle`/FFM or removed the usage path; read specific changelogs.
6. **Upgrade in BOM/dependency management** and verify there are no version conflicts or shaded legacy classes.
7. **Regression test with `warn/debug`**, then run **`deny`** on representative code paths to catch behavior changes.
8. **Benchmark** if the library performs memory/concurrency operations on hot paths: throughput, allocation, p95/p99 latency, CPU, native memory, and GC.
9. **Close the loop** with upstream PRs/changelogs/tickets if no fix exists; set deadlines based on JDK support policies.
10. **Never allow `allow` to become an untracked survival condition** when deploying newer JDKs.

### 11.1. Library Remediation Priority Matrix

| Scenario | Priority | Action |
| --- | --- | --- |
| Library calls Unsafe at startup and `deny` fails the whole service | **Very high** | Upgrade library, replace module, or stay on a supported JDK until fixed |
| Library only calls Unsafe on a very rare route | High | Add route tests to prevent latent failures when JDK behavior changes |
| Library has a new version using `VarHandle` | High | Upgrade per compatibility matrix |
| Library has an FFM backend requiring native access | High | Evaluate module permissions and benchmark |
| Warning comes only from a **build-time** tool | Medium, isolate environment | Upgrade Maven/Gradle/plugin/build tool; do not misattribute to the app |
| Cannot identify caller due to fat JAR | High | Scan embedded artifacts, inspect package relocation and stacks |
| App does not exercise code path but JAR has static reference | Risk-based | Verify runtime/`deny` tests; plan dependency removal |
| Temporarily enabled `allow` to keep service running | High | Attach deadline and owner; track JDK upgrade in release plan |

### 11.2. Why You Should Not Try to "Fix" Libraries with `--add-opens`

`--add-opens` relates to **reflective access** into closed modules/packages. It **does not turn `sun.misc.Unsafe` memory-access into a standard API** and **does not silence JEP 498 warnings**. Similarly:

- `--illegal-access=permit` is a historical option obsolete since JDK 17, not a way to handle new warnings.
- `--enable-native-access=ALL-UNNAMED` is for native access per JEP 472/FFM, not a substitute for `--sun-misc-unsafe-memory-access`.
- `--enable-preview` applies only to preview APIs/language features of a given JDK, having no effect on JEP 498.
- `--sun-misc-unsafe-memory-access=allow` **masks the symptom** without removing reliance on methods subject to removal.

## 12. Separating Tool, Library, and Application Warnings

A `mvn test` run log may contain warnings from **three different JVMs or code paths**:

```text
Terminal
    │
    ├── Maven JVM (tool + bundled Guava/plugins)
    │         └── warning when Maven starts
    │
    ├── Test runner forked JVM (Surefire/Failsafe)
    │         └── warning from app dependencies in tests
    │
    └── App/server JVM (integration test/container)
              └── warning from networking, logging, serialization, ...
```

`warn` limits output to **one warning per JVM process**, not one warning per entire build pipeline. If Maven uses JVM A and the test worker uses JVM B, results can differ. `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS` are also applied per **launcher/VM rules**; do not assume a flag passed to the Maven JVM reaches the forked test JVM, or vice versa.

**Verification approach:** log the Java version and effective args for each process, run smoke tests on the exact deployment JVM, and cross-check the JAR location in the warning.

### 12.1. Distinguishing Testing from Production Dependencies

When seeing an `Unsafe` warning in an IDE or build tool:

- Check the **JAR path** in the warning: `/maven/lib/`, `/gradle/`, `/IDE/plugins/`, or `/app/lib/`?
- Check which **PID/JVM** produced the stderr log.
- Do not change production dependencies solely because of a warning from the Maven distribution.
- Conversely, do not claim "fixed by updating Maven" while **production** still uses the old version of a similar library.

## 13. CI/CD: From Warning Observation to Sustainable Policy

A JDK upgrade pipeline should include dedicated checks:

```text
Source + dependency lockfile
          │
          ├── Compile on target JDK
          │
          ├── Static scan: jdeps --jdk-internals
          │
          ├── Runtime smoke with =warn
          │      └── identify first warning/class/JAR
          │
          ├── Runtime integration with =debug
          │      └── collect multiple call stacks and workloads
          │
          ├── Runtime regression with =deny
          │      └── uncover failing code paths and fallback behavior
          │
          ├── Compatibility & performance tests
          │
          └── Release once libraries are fixed and exception policy is clear
```

**Avoid policies that merely grep for a warning string and treat its absence as absolute proof.** `allow` can suppress warnings, `warn` misses secondary call sites, tests can lack workload coverage, and errors can be caught by frameworks falling back to slower paths.

Technical checklist:

1. Which JDK is the actual target JVM? Run `java --version` inside the container/test runner.
2. Is `--sun-misc-unsafe-memory-access=allow` injected from a base image or `JAVA_TOOL_OPTIONS`, hiding warnings?
3. Have the direct calling class/JAR and dependency chain been identified?
4. Did you check the **method** called, not just occurrences of the name `Unsafe`?
5. Are there rare code paths (buffer cleanup, exception handlers, TLS fallback) left untested?
6. Did you test `deny` before switching JDKs, inspecting more than just exit status?
7. Did you switch to VarHandle/FFM or maintained libraries and re-measure performance?
8. If an FFM backend requires native access, was it granted to the **exact module** instead of all?
9. Are you aware the current JDK still defaults to `warn` without promising a specific date for switching default to `deny`?
10. Is test evidence stored **without secrets**, with rollback/owners for unfixed dependencies?

## 14. Common Diagnostic Mistakes

| Claim / symptom | Accurate analysis | Solution |
| --- | --- | --- |
| "I didn't import Unsafe, so the warning is a Java bug." | A dependency may call it indirectly | Read caller class and JAR in the warning |
| "Warning appeared once, so there must be only one caller." | `warn` emits at most one warning/process | Run `debug` to trace additional paths |
| "Maven warned about Unsafe, so app code uses Unsafe." | Could be just the Maven/plugin JVM | Inspect JAR path and process |
| "Setting `--add-opens` removes the warning." | That is an encapsulation mechanism, not JEP 498 | Upgrade library or swap API |
| "Using `--enable-native-access` disables Unsafe." | Native access and unsupported Unsafe are two separate mechanisms | Grant native access only if FFM/JNI design requires it |
| "Setting `--sun-misc-unsafe-memory-access=allow` eliminates risk." | Only disables log output; calls remain | Assign migration owner/deadline; use `deny` in CI |
| "`deny` always kills the JVM immediately at startup." | Exception occurs **when the method is called** | Create workload tests and inspect fallbacks |
| "JDK 26 definitely defaults to deny." | JDK 27 manual still documents `warn` | Verify the exact release/build instead of relying on projected schedules |
| "`jdeps` found no Unsafe = everything is safe." | Static scan misses reflection/dynamic code | Combine `debug`, tests, and dependency audits |
| "Having a JAR in lib is enough to emit a warning." | Runtime warning requires **invocation** of an affected method | Exercise the corresponding code paths |
| "`sun.misc.Unsafe` is the same as `jdk.internal.misc.Unsafe`." | Names/modules, API scopes, and access mechanisms differ | Check exact class, method, and JDK docs |
| "No need to test memory lifetime when moving to FFM." | FFM enforces different bounds/lifetime/thread checks | Write integration and concurrency tests |

## 15. Testing Practice

**Exercise 1 — Distinguish four modes.** On JDK 24+ with a real dependency using `sun.misc.Unsafe`, run `warn`, `debug`, `deny`, and `allow`. Tabulate: warning line count, stack traces, exceptions, and app behavior. **Do not use `allow` mode as the final result.**

**Exercise 2 — Read logs.** Given a log with `sun.misc.Unsafe::objectFieldOffset`, `called by com.vendor.Helper`, JAR path `lib/vendor.jar`, and stack reaching `com.example.AppService`, identify the offending method, library to upgrade, triggering app code point, and remediation owner.

**Exercise 3 — First warning.** Suppose an application has library A calling Unsafe at startup and library B calling it when a request arrives 10 minutes later. Why does `warn` fail to detect B? Design a workload with `debug` to capture both call sites.

**Exercise 4 — Build tool vs. runtime.** If Maven 3.9.9 warns during `mvn -version` while production app prints no warning, what might be happening? Explain how to distinguish Maven-bundled Guava from an application dependency.

**Exercise 5 — Static vs. runtime.** Run `jdeps --jdk-internals` on each dependency JAR and compare with `debug` stack traces. Give examples of why static scanning misses reflection and why runtime tests miss unexecuted code paths.

**Exercise 6 — VarHandle.** Run `VarHandleCounterDemo` with `--sun-misc-unsafe-memory-access=deny`; verify successful/failing CAS and explain `getVolatile` and memory ordering significance.

**Exercise 7 — FFM.** Run `ForeignMemoryDemo`, then attempt to access `MemorySegment` after `Arena` closes in a separate test. Explain why FFM's lifetime management differs from `Unsafe.allocateMemory/freeMemory`.

**Exercise 8 — Netty.** Compare Netty 4.1 and 4.2 documentation for JDK 25+, identify the FFM/native-access path, and explain why you cannot just enable `--enable-native-access` on every app and declare migration complete.

**Exercise 9 — CI policy.** Write a JDK 24→27 upgrade checklist for a multi-library service; specify where to place `debug`, `deny`, static scans, dependency tree checks, smoke tests, and performance tests.

## 16. Official Sources and Version-Specific Documentation

1. [OpenJDK JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498): goals, modes, warnings, and roadmap to remove unsupported APIs.
2. [OpenJDK JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471): method groups and deprecation status since JDK 23.
3. [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `--sun-misc-unsafe-memory-access=allow|warn|debug|deny`, default `warn`.
4. [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): **as of JDK 27, default is still `warn`**; do not treat projected roadmaps as current defaults.
5. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 498 and replacement with VarHandle/FFM.
6. [Oracle JDK 27 — Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): Unsafe removal plan and distinction between JDK internals warning types.
7. [Oracle JDK 24 — VarHandle API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html) and [JEP 193](https://openjdk.org/jeps/193): variable access, CAS, ordering.
8. [Oracle JDK 24 — Foreign Function & Memory API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/package-summary.html) and [JEP 454](https://openjdk.org/jeps/454): `Arena`, `MemorySegment`, lifetime, and restrictions.
9. [Oracle JDK 24 — `jdeps` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): `--jdk-internals` and scanning dependencies for multi-release JARs.
10. [Apache Maven MNG-8399](https://issues.apache.org/jira/browse/MNG-8399): example warning from Guava **inside Maven 3.9.9**, fixed in Maven **3.9.10**.
11. [Netty — Java 24 and sun.misc.Unsafe](https://github.com/netty/netty/wiki/Java-24-and-sun.misc.Unsafe): status across Netty 4.1/4.2, FFM/native access, and JDK 25+ compatibility.
12. [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): **JNI/native access warnings are a different scope** from JEP 498.

**Remember:** JEP 498 **exposes `sun.misc.Unsafe` memory-access calls at runtime** even when buried deep in dependent JARs. `warn` reports at most once; **`debug` reveals the class/JAR and stack traces of call sites**; `deny` enables early testing of removal risk; `allow` only temporarily hides warnings. When investigating, separate the **build tool JVM**, **test runner JVM**, and **production JVM**, combine **jdeps + runtime tests**, and then upgrade libraries or migrate to **`VarHandle` / FFM** with the proper memory contract. The replacement APIs are now standardized; do not build new solutions that depend on `sun.misc.Unsafe`.
