# Tracking Hidden Classes in Thread Dumps and Stack Traces Appropriately (Java 15+)

## 1. Context: A Hidden Class Can Execute Even When Ordinary Stack Traces Hide It

**Hidden classes** were standardized in **Java 15** via **JEP 371 — Hidden Classes**. They serve frameworks or runtimes that dynamically define classes as **implementation details**, such as runtime code generation. Java provides the official API `MethodHandles.Lookup.defineHiddenClass(byte[], boolean, ClassOption...)` to define a class from bytecode, and `Class.isHidden()` to inspect it.

When troubleshooting, you can encounter an apparently contradictory situation:

- A framework actually executes code inside a **hidden class**.
- An exception's `Throwable.getStackTrace()` does not show the hidden class frame.
- Default `StackWalker` omits **hidden frames**.
- `StackWalker` with `SHOW_HIDDEN_FRAMES` finds the matching frame **on the currently running thread**.
- A thread dump or `ThreadMXBean` may display a different structure; **do not assume every API returns the exact same stack trace**.

This article belongs to the **Error Diagnostics** section of the **Java 15** module. The focus is **choosing the right observation source** to investigate hidden-class code, distinguishing hidden classes from hidden frames, reading dynamic class names, and understanding the limits of thread dumps, stack traces, `StackWalker`, JFR, and `jcmd`. Hands-on code uses **Java 17+** and current APIs, without relying on `sun.misc.Unsafe.defineAnonymousClass` or internal/legacy APIs.

> **Key point:** *Hidden class* is a property of a **`Class<?>` object**; *hidden frame* is a **call frame on the stack** filtered by default stack-walking tools under JVM rules. The two concepts are related, yet **must not be equated**.

## 2. What Is a Hidden Class and How Can It Be Identified?

### 2.1. Defining and Identifying via Current APIs

A sufficiently privileged `MethodHandles.Lookup` can define a hidden class from a byte array containing a valid class file:

~~~java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(classBytes, true);

Class<?> hiddenClass = hiddenLookup.lookupClass();
boolean hidden = hiddenClass.isHidden();
String dynamicName = hiddenClass.getName();
~~~

This is an **illustrative snippet**, where `classBytes` is valid bytecode in the same runtime package as the lookup class; `defineHiddenClass` enforces `Lookup` access privileges and throws if bytes or access conditions are invalid. Section 7 provides a **complete** program reading bytes from a `javac`-compiled class without external bytecode libraries.

Key properties:

| Property | Hidden Class |
| --- | --- |
| `Class.isHidden()` | Returns `true` for classes defined via the hidden-class mechanism. |
| `Class.getName()` | Has an internal form with a suffix separated by **`/`**, e.g., `pkg.Generated/0x...` on HotSpot; **not a valid binary name** under the Java Language Specification. |
| `Class.forName(dynamicName)` | **Cannot be used to look up a hidden class again.** Hidden classes are not discoverable by binary-name lookup. |
| `ClassLoader.loadClass(dynamicName)` | Likewise has no contract to retrieve a hidden class by that dynamic name. |
| `Lookup.lookupClass()` | Returns the hidden class's `Class<?>` right after `defineHiddenClass`. |
| `MethodHandle` | Can hold a direct invocation handle to a method on the defined hidden class. |
| `ClassOption.NESTMATE` | Allows the hidden class to join the appropriate nest as a nestmate; private nest access must still obey access checks. |
| `ClassOption.STRONG` | Binds the hidden class's lifecycle more strongly to its class loader; by default hidden classes can unload when no longer suitably referenced. |

**Do not treat `.../0x...` names as stable identifiers for business rules.** The identity suffix varies across runs and across class definitions. When logging the identity of generated code, also record an application-level **framework/job ID, handler ID, source mapping, bytecode fingerprint, or code-generator version**, rather than relying on the suffix holding a fixed value.

### 2.2. Hidden Classes Do Not Necessarily Have a `.java` File

Hidden classes are often generated as bytecode by frameworks. Stack trace frames may lack `SourceFile` or `LineNumberTable`, or carry the source file name of a template used to generate the class. Therefore:

- `StackTraceElement.getFileName()` may return `null`.
- `getLineNumber()` may return a negative value (no line information).
- Method names may be generated, without mapping directly to application Java source.
- A well-designed framework should preserve **inputs, expressions, or code-generation rules** for diagnostics.

Do not interpret `Unknown Source` as "the JVM did not create a frame"; it usually means **missing source metadata**. Conversely, seeing a file name and line number in a frame does not prove the class is an ordinary Java class, because hidden-class bytecode can still include debug metadata.

### 2.3. Confusion with Anonymous/Local Classes and Lambdas

- `new Object() {}` is an **anonymous class in the Java language**; `$1` in its name does not prove `isHidden() == true`.
- `static class Inner` is a **nested class**, not automatically a hidden class.
- A lambda may be implemented using hidden-class generation on a given JDK; **`LambdaMetafactory` implementation details can change across runtimes**. Do not rely on `$$Lambda` substrings or a specific suffix to deduce the exact type.
- Check **`Class.isHidden()`** when you actually have a `Class<?>`, rather than guessing from log strings.

## 3. Distinguishing Four Common Stack Trace Sources

| Source | What Does It Observe? | Can It Show Hidden Classes/Frames? | Key Limitations |
| --- | --- | --- | --- |
| `Throwable.getStackTrace()` / `printStackTrace()` | Snapshot captured when `Throwable` is constructed/populated, plus formatted exception chain | May **filter out certain hidden frames**; on tested HotSpot JDK 24, the hidden-class frame did not appear in `new Exception().getStackTrace()` | Not a snapshot of all threads; can be wrapped, truncated, altered via `setStackTrace`, or formatted differently by loggers. |
| `Thread.currentThread().getStackTrace()` and `otherThread.getStackTrace()` | Per-`Thread` stack snapshot | Exact behavior depends on the JVM; tested JDK 24 **did not show** the hidden-class frame with this API | Taken at call time; races are possible and it can differ from the stack at exception time. |
| `StackWalker.getInstance(...)` | Walks the stack **of the calling thread** | Filters hidden frames by default; use `SHOW_HIDDEN_FRAMES` to reveal all hidden frames per JVM rules | **Cannot walk from thread A to thread B** using thread A's `StackWalker`. |
| `ThreadMXBean.getThreadInfo(...)` / `jcmd Thread.print` | Thread diagnostic snapshot, typically including state, stack, and lock info | Can include frames filtered by other APIs; tested JDK 24 showed the hidden-class frame in `ThreadMXBean` | Depends on tool/runtime, sampling instant, and thread type; `ThreadMXBean` covers only platform threads in modern Java. |

**Do not write a parser assuming `Throwable`, `Thread.getStackTrace`, `ThreadMXBean`, and `jcmd` always contain the same frame count or frame names.** They serve different purposes and apply different filtering/formatting rules.

### 3.1. `Throwable` Does Not Necessarily Retain the Entire Call Path

~~~java
try {
    executeFrameworkCode();
} catch (Throwable failure) {
    failure.printStackTrace();
}
~~~

This is an **illustrative snippet** with an application-provided `executeFrameworkCode()`. A `Throwable` normally captures the stack when constructed or via `fillInStackTrace`; it **does not record the history of all threads**. If a failure passes through a `MethodHandle`, proxy, reflection, or generated class, implementation frames may be hidden under runtime rules. When a framework wraps exceptions, also inspect **`getCause()`**, `getSuppressed()`, and the root exception.

The `... N more` line in `Throwable.printStackTrace()` is normally formatting that **elides shared frames** between a cause and its enclosing exception; it does not prove hidden classes exist. Truncated stack lines from logger configs or stack-depth limits are a separate mechanism from hidden frames.

Never assume that adding `SHOW_HIDDEN_FRAMES` to a new `StackWalker` will **retroactively restore** frames into an already-captured `Throwable` stack trace; they are independent APIs.

### 3.2. `StackWalker`: The Right Tool for Inspecting the Current Call Path

~~~java
StackWalker walker = StackWalker.getInstance(
        Set.of(StackWalker.Option.RETAIN_CLASS_REFERENCE,
               StackWalker.Option.SHOW_HIDDEN_FRAMES));

boolean hasHiddenClass = walker.walk(frames ->
        frames.anyMatch(frame -> frame.getDeclaringClass().isHidden()));
~~~

This is an illustrative snippet requiring `java.lang.StackWalker` and `java.util.Set` imports; run it **inside the exact thread being diagnosed**.

- `SHOW_HIDDEN_FRAMES`: asks `StackWalker` to reveal hidden frames, including reflection frames and other runtime implementation frames.
- `RETAIN_CLASS_REFERENCE`: allows calling `StackFrame.getDeclaringClass()`; without this option, accessing `getDeclaringClass()` throws `UnsupportedOperationException`.
- `StackFrame.getClassName()` and `getMethodName()` provide descriptive info; for hidden classes, **do not assume the class name string is a binary name loadable via `Class.forName`**.
- `StackWalker.getInstance()` skips hidden frames by default.
- `StackWalker.getCallerClass()` follows special filtering rules and **still skips reflection/`MethodHandle`/hidden frames**, even if the walker was configured with `SHOW_HIDDEN_FRAMES`; do not use it blindly to "grab a hidden caller".

**Important:** the `Stream<StackFrame>` is valid only inside the `walk(...)` callback; it closes once the callback returns. Never return the stream outside and reuse it later. If diagnostic info must be retained, **materialize** the result into a list or record inside the callback. In latency-sensitive systems, avoid walking full stacks continuously on hot paths.

## 4. Thread Dumps and `StackWalker` Do Not Replace Each Other

### 4.1. When Should You Take a Thread Dump?

A thread dump is appropriate for diagnosing **hung threads, deadlocks, lock contention, blocking I/O, thread starvation, or high CPU**. It provides a **point-in-time snapshot**. If a failure flashes past quickly and finishes, a dump taken afterward may no longer contain the offending frames.

A typical JVM process diagnostic sequence:

~~~bash
jcmd -l
jcmd <PID> VM.command_line
jcmd <PID> Thread.print -l
~~~

`<PID>` is the **actual PID** of the target Java process; this is placeholder syntax in the guide, not a literal shell argument. `jcmd -l` lists JVM processes; `Thread.print -l` requests a thread dump plus `java.util.concurrent` lock details when supported by the runtime. Run with an appropriate user/permissions on a host or environment permitted to attach to the target JVM.

On **JDK 21+** with `Thread.dump_to_file`, you can capture snapshots suitable for applications using virtual threads:

~~~bash
jcmd <PID> Thread.dump_to_file -format=json /tmp/threads-<PID>.json
~~~

On Linux, replace `<PID>` in both places with the real PID and ensure the output path is writable; exact paths/options can vary across operating systems, JDK versions, and deployment tools. JDK 24/25 `jcmd` docs use `-format=json`. For virtual threads (Java 21+), `Thread.dump_to_file` is designed to provide a view including virtual threads; **`ThreadMXBean` does not include virtual thread IDs**. Never use `ThreadMXBean.dumpAllThreads` results to claim there are no issues in virtual threads.

**Note:** `jcmd Thread.print` and `Thread.dump_to_file` have different snapshot mechanisms and goals; they may surface different amounts of lock/thread detail depending on the JDK. Do not insist one tool must show exactly "N hidden-class frames" and treat the other tool as broken.

### 4.2. Timing Capture Properly and Reading Dynamic Class Names

If a dump includes a frame such as:

~~~text
at example.GeneratedHandler/0x0000000800123400.execute(GeneratedHandler.java:42)
~~~

This is an **illustrative format example**, not a fixed hidden class name. The `/0x...` portion can be the dynamic class suffix. Do not naively treat `/` inside a **hidden class name** as a module/class-loader separator: `StackTraceElement.toString()` may also prepend **module name / class loader name** under its own formatting rules.

A more reliable approach when you can modify or instrument framework code is logging:

- `classRef.isHidden()`;
- `classRef.getName()` (for logs within that JVM run only, never as a durable cache key);
- handler ID, operation name, framework-generated source mapping, **template/source version**;
- `thread.getName()` and **thread ID**, request/job correlation ID;
- stack frame method name and source line (if metadata exists);
- module, class loader, JDK version, and trace ID as needed.

When you have only a frame string from a remote dump, **you cannot call `Class.isHidden()`** because you have no `Class<?>` object. Suffix-based regexes can assist investigation on a **specific JDK**, but cannot replace direct API checks.

### 4.3. `ThreadMXBean`: Reading Another Platform Thread's Stack

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
ThreadInfo info = bean.getThreadInfo(platformThread.getId(), 100);
if (info != null) {
    for (StackTraceElement f : info.getStackTrace()) {
        System.out.println(f.getClassName() + "." + f.getMethodName());
    }
}
~~~

This is an **illustrative snippet**; it requires importing `java.lang.management.ManagementFactory`, `ThreadMXBean`, and `ThreadInfo`, and assumes an active `platformThread` variable. `getThreadInfo(id, 100)` caps output at **100 stack frames**. `info == null` can mean the thread finished, does not exist, or is a virtual thread on modern JDKs.

Do not take a single snapshot and conclude a thread never enters a hidden class. Capture while work is actively executing, or add **in-process diagnostics** / JFR events to track fast-moving state.

## 5. Key Experiment: APIs Can Differ on the Same JDK

In a test run on **JDK 24**, a dynamic class was defined via `Lookup.defineHiddenClass(..., NESTMATE)` and a thread waited inside a method of that class. Observed results:

| Stack Inspection Method | Hidden-Class Frame Present in Test Run? |
| --- | --- |
| Default `StackWalker` inside the hidden class's method | **No** |
| `StackWalker` with `SHOW_HIDDEN_FRAMES` and `RETAIN_CLASS_REFERENCE` | **Yes** |
| `new Exception().getStackTrace()` created inside the hidden method | **No** |
| `Thread.currentThread().getStackTrace()` inside the hidden method | **No** |
| `otherThread.getStackTrace()` while the hidden method is waiting | **No** |
| `ThreadMXBean.getThreadInfo(workerId, 100).getStackTrace()` | **Yes** |

**"Yes/No" entries in this table are measurements from HotSpot JDK 24**, not a mandatory contract across all JDKs/vendors, dump tools, or JIT optimizations. **Do not write rigid production assertions against frame counts or suffix formats.** The takeaway is to pick the API suited to your observation goal, verify the runtime/version, and interpret missing frames cautiously.

Some hidden frames may be reflection/`MethodHandle` implementation frames **even when the declaring class is not a hidden class**. Conversely, a hidden class may be referenced in memory without having an active frame at dump time. **Finding no `/0x...` name in a thread dump does not prove a hidden class does not exist.**

## 6. Standalone Runnable Lab: Defining a Hidden Class, Checking `StackWalker` and `ThreadMXBean`

Compile a single Java file containing both:

- **`HiddenTraceDiagnostics`:** regular class reading bytecode, defining the hidden class, starting the worker, and capturing thread snapshots.
- **`GeneratedBody`:** nested class serving as a **bytecode template**; `javac` produces `HiddenTraceDiagnostics$GeneratedBody.class`. The program reads those bytes from the classpath and calls `defineHiddenClass` so the JVM creates **a separate hidden class** from those bytes.

`ClassOption.NESTMATE` lets the hidden class access private members of the outer class via the nest relationship. Inside the hidden method, the worker runs two `StackWalker` instances: default and expanded. Once the worker signals entry, `main` uses `Thread.getStackTrace()` and `ThreadMXBean` to snapshot the worker while it waits on a latch. A `finally` block releases the worker even if an assertion fails.

### 6.1. Full Code: `HiddenTraceDiagnostics.java`

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class HiddenTraceDiagnostics {
    private static final CountDownLatch ENTERED = new CountDownLatch(1);
    private static final CountDownLatch RELEASE = new CountDownLatch(1);
    private static final AtomicReference<Throwable> FAILURE = new AtomicReference<>();
    private static volatile boolean defaultShowsHidden;
    private static volatile boolean fullShowsHidden;
    private static volatile boolean throwableShowsHidden;
    private static volatile boolean currentThreadShowsHidden;
    private static int passed;

    private static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError(label);
        passed++;
        System.out.println(label + "=PASS");
    }

    public static class GeneratedBody {
        public static void execute() throws InterruptedException {
            StackWalker ordinary = StackWalker.getInstance(
                    Set.of(StackWalker.Option.RETAIN_CLASS_REFERENCE));
            StackWalker expanded = StackWalker.getInstance(
                    Set.of(StackWalker.Option.RETAIN_CLASS_REFERENCE,
                           StackWalker.Option.SHOW_HIDDEN_FRAMES));
            defaultShowsHidden = ordinary.walk(frames ->
                    frames.anyMatch(f -> f.getDeclaringClass().isHidden()));
            fullShowsHidden = expanded.walk(frames ->
                    frames.anyMatch(f -> f.getDeclaringClass().isHidden()));
            throwableShowsHidden = Arrays.stream(new Exception("sample").getStackTrace())
                    .anyMatch(f -> f.getClassName().contains("/0x"));
            currentThreadShowsHidden = Arrays.stream(Thread.currentThread().getStackTrace())
                    .anyMatch(f -> f.getClassName().contains("/0x"));
            ENTERED.countDown();
            RELEASE.await(5, TimeUnit.SECONDS);
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] templateBytes;
        try (InputStream input = HiddenTraceDiagnostics.class
                .getResourceAsStream("/HiddenTraceDiagnostics$GeneratedBody.class")) {
            if (input == null) throw new IllegalStateException("Missing class resource");
            templateBytes = input.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup = MethodHandles.lookup().defineHiddenClass(
                templateBytes, true, MethodHandles.Lookup.ClassOption.NESTMATE);
        Class<?> hiddenClass = hiddenLookup.lookupClass();

        check("classIsHidden", hiddenClass.isHidden());
        check("nameHasSlashSuffix", hiddenClass.getName().contains("/"));
        check("hiddenIsNestmate", hiddenClass.getNestHost() == HiddenTraceDiagnostics.class);

        boolean classForNameRejected = false;
        try {
            Class.forName(hiddenClass.getName());
        } catch (ClassNotFoundException expected) {
            classForNameRejected = true;
        }
        check("classForNameRejected", classForNameRejected);

        MethodHandle handler = hiddenLookup.findStatic(
                hiddenClass, "execute", MethodType.methodType(void.class));
        Thread worker = new Thread(() -> {
            try {
                handler.invokeExact();
            } catch (Throwable failure) {
                FAILURE.set(failure);
            }
        }, "hidden-worker");

        try {
            worker.start();
            check("workerEnteredHiddenMethod", ENTERED.await(5, TimeUnit.SECONDS));
            check("ordinaryWalkerFiltersHidden", !defaultShowsHidden);
            check("expandedWalkerSeesHidden", fullShowsHidden);

            boolean remoteThreadShowsHidden = Arrays.stream(worker.getStackTrace())
                    .anyMatch(f -> f.getClassName().contains("/0x"));
            ThreadMXBean bean = ManagementFactory.getThreadMXBean();
            ThreadInfo info = bean.getThreadInfo(worker.getId(), 100);
            boolean mxBeanShowsHidden = info != null
                    && Arrays.stream(info.getStackTrace())
                             .anyMatch(f -> f.getClassName().contains("/0x"));

            System.out.println("OBS_THROWABLE_HIDDEN=" + throwableShowsHidden);
            System.out.println("OBS_CURRENT_THREAD_HIDDEN=" + currentThreadShowsHidden);
            System.out.println("OBS_REMOTE_THREAD_HIDDEN=" + remoteThreadShowsHidden);
            System.out.println("OBS_THREAD_MXBEAN_HIDDEN=" + mxBeanShowsHidden);
        } finally {
            RELEASE.countDown();
            worker.join(2000);
        }

        check("workerTerminated", !worker.isAlive());
        check("workerFailureAbsent", FAILURE.get() == null);
        System.out.println("TOTAL_PASS=" + passed);
    }
}
~~~

### 6.2. Compile and Run

Save the file as UTF-8 in a dedicated directory:

~~~bash
javac --release 17 -encoding UTF-8 -g HiddenTraceDiagnostics.java
java HiddenTraceDiagnostics
~~~

**Do not substitute the single-file source launcher `java HiddenTraceDiagnostics.java` for this workflow:** the example requires **`HiddenTraceDiagnostics$GeneratedBody.class`** emitted by `javac` and available on the classpath. The commands above work when run in the directory containing both `.class` files and the source, or with `-cp` pointing to the compilation output directory.

**Verified stdout on HotSpot JDK 24**, with **9 mandatory checks** and four observation lines:

~~~text
classIsHidden=PASS
nameHasSlashSuffix=PASS
hiddenIsNestmate=PASS
classForNameRejected=PASS
workerEnteredHiddenMethod=PASS
ordinaryWalkerFiltersHidden=PASS
expandedWalkerSeesHidden=PASS
OBS_THROWABLE_HIDDEN=false
OBS_CURRENT_THREAD_HIDDEN=false
OBS_REMOTE_THREAD_HIDDEN=false
OBS_THREAD_MXBEAN_HIDDEN=true
workerTerminated=PASS
workerFailureAbsent=PASS
TOTAL_PASS=9
~~~

**The `OBS_*` lines are observations on JDK 24**, not mandatory assertions across every runtime. The program does not hard-code hidden class suffixes, line numbers, frame counts, or specific thread states beyond the essential checks.

### 6.3. Reading Each Check

| Result | Meaning |
| --- | --- |
| `classIsHidden=PASS` | `Class.isHidden()` confirms the class was truly defined as a hidden class. |
| `nameHasSlashSuffix=PASS` | The hidden class's name contains `/` per its non-binary naming scheme. |
| `hiddenIsNestmate=PASS` | `ClassOption.NESTMATE` established nestmate membership in the experiment. |
| `classForNameRejected=PASS` | Hidden class cannot be looked up with `Class.forName(dynamicName)`. |
| `workerEnteredHiddenMethod=PASS` | The worker actively executed the hidden-class method, avoiding a "too-early snapshot". |
| `ordinaryWalkerFiltersHidden=PASS` | `StackWalker` without `SHOW_HIDDEN_FRAMES` did not report the hidden class frame in this run. |
| `expandedWalkerSeesHidden=PASS` | Enabling `SHOW_HIDDEN_FRAMES` + `RETAIN_CLASS_REFERENCE` revealed a frame with `getDeclaringClass().isHidden() == true`. |
| `OBS_THROWABLE_HIDDEN=false` | `Throwable.getStackTrace()` inside the hidden method did not report the hidden-class frame in this run. |
| `OBS_CURRENT_THREAD_HIDDEN=false` | Default thread stack trace inside the hidden method did not report the hidden-class frame in this run. |
| `OBS_REMOTE_THREAD_HIDDEN=false` | `worker.getStackTrace()` from `main` did not report the hidden-class frame in this run. |
| `OBS_THREAD_MXBEAN_HIDDEN=true` | `ThreadMXBean.getThreadInfo` showed the hidden-class name frame in this run. |
| `workerTerminated=PASS` | The worker exited the latch and terminated after cleanup. |
| `workerFailureAbsent=PASS` | No unexpected exception occurred in the hidden method. |

**Why does the code search for `"/0x"` in the four `OBS_*` lines?** That is a **formatting indicator observed on the tested HotSpot JDK**, used for observation rather than as a universal API to detect hidden classes. The actual assertions about hidden classes rely on `Class.isHidden()` and `StackWalker.StackFrame.getDeclaringClass().isHidden()`. Production applications should never build security policies or class recovery logic by parsing this suffix.

## 7. Real-World Workflow for Diagnosing Hidden Classes

### Step 1: Verify Versions and Code-Generation Source

Record the JDK vendor/build, framework/agent version, source/mapping version, module/class loader, and how dynamic code is produced (`MethodHandle`, proxy, bytecode generation). If a framework generates the code rather than your own application, check the framework's diagnostics documentation for enabling generated-code logging or mappings.

**Do not use deprecated internal APIs to define hidden classes:** use `MethodHandles.Lookup.defineHiddenClass` and `Class.isHidden` when interacting with modern Java code.

### Step 2: Identify the Incident Type

- **Runtime exception:** prioritize `Throwable`, causes/suppressed exceptions, request traces, and generated-code mappings; add in-process `StackWalker` at critical boundaries if needed.
- **Hung thread / lock:** capture **multiple thread dumps over time**, not a single snapshot; inspect `WAITING/BLOCKED/RUNNABLE`, stacks, monitors, thread names/IDs, and CPU.
- **Brief / high-frequency events:** check JFR/profiling and application instrumentation, since thread dumps can repeatedly miss the frame's execution window.
- **Class-loading / metaspace issues:** check class load/unload logs, JFR class events, and code-generator mappings; a single thread dump does not prove all classes remain live or were unloaded.

### Step 3: If You Can Edit Code, Place `StackWalker` at the Right Point

Enable `SHOW_HIDDEN_FRAMES` and `RETAIN_CLASS_REFERENCE` **inside the exact call path under diagnosis**, bound the frame depth, and log method/source/line plus `isHidden`. Never use `StackWalker` on thread A to try reading thread B's call stack; use `ThreadMXBean`, thread dumps, or JFR when inspecting other threads.

Illustrative snippet storing a compact snapshot:

~~~java
StackWalker detailed = StackWalker.getInstance(Set.of(
        StackWalker.Option.SHOW_HIDDEN_FRAMES,
        StackWalker.Option.RETAIN_CLASS_REFERENCE));

List<String> frames = detailed.walk(stream ->
        stream.limit(30)
              .map(f -> f.getDeclaringClass().isHidden()
                      + " " + f.getClassName() + "#" + f.getMethodName()
                      + ":" + f.getLineNumber())
              .toList());
~~~

This is a **non-standalone snippet** requiring `StackWalker`, `Set`, and `List` imports. `stream.limit(30)` inspects only the top 30 frames, avoiding unbounded stack logging on hot paths. When analyzing mismatches, **`true/false` from `isHidden()`** is far more reliable than guessing hidden classes from suffixes.

### Step 4: If You Cannot Edit Code, Take Thread Dumps and Correlate

Run `jcmd <PID> Thread.print -l` against the exact JVM, capturing at least several snapshots while the symptom persists. On Java 21+ with virtual threads, consider `Thread.dump_to_file` as well. Correlate by **thread name/ID, state, blocking call, and request ID**, rather than searching solely for a class name ending in `/0x`.

`ThreadMXBean.getThreadInfo` can read another **platform thread's** stack, yet it is **not a comprehensive API for virtual threads**. If a tool reports only Java application thread frames and omits implementation-specific frames, conclude **"this tool does not display the frame"**, not **"the hidden class did not run"**.

### Step 5: Set Security Boundaries for Logging

Thread dumps and stack traces can expose **class names, source paths, business schemas, lock objects, request context, and system architecture**. They can also be large and expensive to collect in production. Enforce:

- access control over collecting, storing, and viewing thread dumps/JFR;
- retention limits, size quotas, and overhead monitoring;
- stripping/anonymizing request payloads, tokens, and secrets from logs or correlation attributes;
- bounded sampling, stack depth, and snapshot frequency;
- enabling detailed class-loading debug logs only while actively investigating.

Never dump bytecode or entire dynamically generated classes into application logs without clear justification and access controls. The word "hidden" in **hidden class** **is not a security feature to conceal malicious code or hide behavior**.

## 8. Common Mistakes

| Mistake | Fact / Proper Handling |
| --- | --- |
| No `/0x...` in `Throwable`, so no hidden class ran | The JVM can filter hidden frames. Use `StackWalker` with `SHOW_HIDDEN_FRAMES` in the target thread or a suitable diagnostic tool. |
| `SHOW_HIDDEN_FRAMES` and `Class.isHidden()` do the same thing | One controls visibility of **stack frames**; the other tests the kind of **`Class<?>`**. |
| Default `StackWalker` already shows every frame | It filters hidden/implementation frames by default. |
| Calling `getDeclaringClass()` on `StackWalker` without `RETAIN_CLASS_REFERENCE` | Throws `UnsupportedOperationException`; include the option when `Class` objects are needed. |
| Passing `Generated/0x...` to `Class.forName` reloads the class | Hidden classes have no binary name usable by such lookups. |
| Using `/0x...` suffixes as persistent IDs | Suffixes are dynamic and unsuitable as database keys or durable correlation IDs. |
| Calling `StackWalker` from `main` shows the worker's stack | No. `StackWalker` walks the **current thread**; use thread diagnostics for workers. |
| `ThreadMXBean.dumpAllThreads` definitely includes virtual threads on JDK 21+ | No. `ThreadMXBean` manages platform threads; use JDK-supported dumps for virtual threads. |
| Hidden class absent from thread dump means it was unloaded | A thread dump is a point-in-time snapshot that may filter frames; it does not determine class lifecycle. |
| `Unknown Source` means no code executed | Generated bytecode may lack `SourceFile`/`LineNumberTable`. |
| `... N more` in a stack trace means the JVM hid hidden frames | It normally elides shared frames of nested causes. |
| Capturing a stack after the incident and assuming it matches failure time | The thread may have moved on; use exception traces, JFR, app correlation, and timely snapshots. |
| Using legacy `Unsafe.defineAnonymousClass` because it sounds "anonymous" | That is internal/deprecated, not recommended for Java 15+. Use `Lookup.defineHiddenClass`. |
| Continuously collecting full dumps so nothing is missed | Causes heavy overhead and data-exposure risk; use targeted sampling/JFR and instrumentation. |

## 9. Practical Checklist and Official References

Before concluding a failure involves a hidden class:

1. Identify the JVM version, framework/generator, and why classes are dynamically generated.
2. When a `Class<?>` is available, test **`isHidden()`** instead of name regexes.
3. Do not assume `Class.getName()` of a hidden class is a binary name.
4. Distinguish **exception stacks**, **current-thread `StackWalker`**, **cross-thread dumps**, and **JFR events**.
5. When hidden frames in the current thread are needed, enable `SHOW_HIDDEN_FRAMES`; when `getDeclaringClass()` is needed, enable `RETAIN_CLASS_REFERENCE`.
6. Inspect `Throwable` causes/suppressed exceptions and formatter/logger configurations.
7. When investigating other threads, use `ThreadMXBean` or `jcmd`, capturing at appropriate times and counts.
8. With virtual threads on JDK 21+, use dump tools supporting them, not just `ThreadMXBean`.
9. Log request/job correlation, generated-handler IDs, and source mappings; avoid relying on dynamic name suffixes.
10. Verify tool behavior differences on the exact deployed JDK build.
11. Never treat the **absence of a frame** as proof of the **absence of a hidden class**.
12. Limit overhead, protect sensitive data, and bound dump/log retention.

### Current Official Documentation

- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): hidden classes standardized in Java 15.
- [Java SE 26 — Class, Hidden Classes section](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): `Class.isHidden` and non-binary hidden class names.
- [Java SE 26 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, `ClassOption.NESTMATE`, and `STRONG`.
- [Java SE 26 — StackWalker](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/StackWalker.html): stack walking and current-thread scope.
- [Java SE 26 — StackWalker.Option](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/StackWalker.Option.html): `SHOW_HIDDEN_FRAMES`, `RETAIN_CLASS_REFERENCE`.
- [Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): thread info and platform-thread scope.
- [Java SE 25 — jcmd Utility](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `Thread.print`, `Thread.dump_to_file`.
- [Java SE 26 — Virtual Threads and Diagnostics](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): thread dumps including virtual threads on supported runtimes.
- [Java SE 26 — StackTraceElement](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/StackTraceElement.html): class name, source file, line number, and module/class loader.
- [Oracle JDK 15 Release Notes — JEP 371](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html): `Class.getName()` behavior containing `/` for hidden classes.

**Conclusion:** hidden classes in Java 15+ can be **filtered from ordinary stack traces**. To diagnose accurately, verify the class via **`Class.isHidden()`**, use **`StackWalker.SHOW_HIDDEN_FRAMES`** and `RETAIN_CLASS_REFERENCE` inside the call path under observation, and combine **thread dumps/`ThreadMXBean`/JFR** according to thread type and JVM version. Never infer that a hidden class "does not exist" simply because one tool hides its frame.