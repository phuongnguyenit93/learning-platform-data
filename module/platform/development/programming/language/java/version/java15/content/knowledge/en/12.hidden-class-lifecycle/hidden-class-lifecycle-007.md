# Impact of Hidden Classes on Stack Traces and Diagnostic Tools (Java 15+)

## 1. The problem to understand

**Hidden classes** have been officially supported in Java since **Java 15** (JEP 371), typically created dynamically via `MethodHandles.Lookup.defineHiddenClass(...)`. They are useful for code-generating runtimes, frameworks, and implementations that need classes with flexible lifecycles while **not wanting those classes to be discoverable by name like ordinary classes**.

This capability has direct consequences for **debugging, stack traces, logging, profilers, and Java agents**:

- An exception may actually originate inside a hidden class, yet **standard stack traces omit that frame**.
- `StackWalker` has a mode to show hidden frames, enabling deeper analysis when running on **the exact thread and execution point**.
- The name returned by `Class.getName()` for a hidden class is **not an ordinary binary name**, so looking up the class by string name can fail.
- Tools querying **all classes in the JVM** can see hidden classes, whereas mechanisms that only search classes **by name/class loader** cannot see them.
- A hidden class can be unloaded when no longer kept alive under JVM rules. Therefore, the list of classes observed at different points in time can differ.

**Key message:** *hidden* means hidden from certain default lookups and stack frames; it does **not** mean the code does not execute, exceptions do not happen, or debuggers/profilers are completely unable to observe the class.

All APIs used in this lesson (`defineHiddenClass`, `Class.isHidden`, `StackWalker`, `Instrumentation`, and JVM TI) remain relevant in current Java. Examples compile in Java 15 and run cleanly on Java 17+.

## 2. Identifying a hidden class: cannot be inferred from its name like an ordinary class

After definition:

~~~java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(classBytes, true);
Class<?> hidden = hiddenLookup.lookupClass();
~~~

This is an **illustrative snippet**, in which `classBytes` must be valid class-file bytecode belonging to the same runtime package and `Lookup` must have full privileges (`PRIVATE` and `MODULE`). `hiddenLookup` is a new `Lookup` object pointing to the hidden class; from it you can retrieve `Class<?>` or look up a `MethodHandle`.

Some properties:

~~~java
hidden.isHidden();                // true
hidden.getName().contains("/");  // true for JVM-generated names
~~~

`Class.getName()` for a hidden class returns a string containing a slash character `/` and a JVM-generated suffix, for example in the descriptive form:

~~~text
com.example.Template/0x...      (unstable suffix)
~~~

**Do not** treat the string above as a standard binary name or use it as a stable ID. Specifically:

~~~java
Class.forName(hidden.getName()); // ClassNotFoundException
~~~

This result is **by design**, and does not prove the hidden class was never defined or was already unloaded. A hidden class cannot be looked up again via `Class.forName` or `ClassLoader.loadClass` by ordinary name.

**For diagnostics**, retain the `Class<?>` or `MethodHandles.Lookup`/`MethodHandle` returned from the definition call. If you need to log a stable business-level identifier, generate a dedicated ID for **the code-generation instance**—such as component name, generation ID, and version—instead of relying on the JVM's `/0x...` suffix.

## 3. Exception stack traces may omit frames of hidden classes

Consider the execution path:

~~~text
HiddenClassDiagnosticsDemo.main()
    └─ MethodHandle.invokeExact()
         └─ HiddenClass(...).fail()
              └─ throw new IllegalArgumentException("boom")
~~~

At runtime, `fail()` **actually runs inside the hidden class**. However, on JDK 24 (HotSpot) used in the verification example, hidden class frames are filtered out of `Throwable.getStackTrace()` and standard printed stack traces. The first visible frame may be `main`—where the `MethodHandle` invocation took place.

This explains the common situation where an error from dynamically generated code appears with a short trace, or where the trace starts at the dispatcher/framework rather than the generated method that threw the error.

~~~java
try {
    // Invoke a MethodHandle targeting a hidden class method...
} catch (IllegalArgumentException ex) {
    ex.printStackTrace();
}
~~~

`catch` still receives the exact exception. **The error message, cause, suppressed exceptions, and exception type do not disappear simply because the hidden class frame is hidden.** However, the default stack trace may lack the portion of the call chain that helps pinpoint the throw site.

**Do not infer from an absent frame that the hidden class was garbage collected:** a stack trace is a presentation of call frames; class lifecycle is an independent matter.

### A standard stack trace is not complete proof of the call stack

Different stack-capture mechanisms may filter frames using different rules and options. The default behavior above is verified by the program in section 6; do not assume every debugger, JFR configuration, native agent, or JVM vendor displays the exact same set of frames.

## 4. Using `StackWalker` to inspect hidden frames

`java.lang.StackWalker` has existed since Java 9 and remains the standard API for traversing the **current thread's stack**. The two most relevant options:

| Option | Effect |
| --- | --- |
| `StackWalker.Option.SHOW_HIDDEN_FRAMES` | Requests displaying all hidden frames, including reflection/implementation frames normally filtered out |
| `StackWalker.Option.RETAIN_CLASS_REFERENCE` | Allows calling `StackFrame.getDeclaringClass()` to obtain the real `Class<?>`, including checking `isHidden()` |

### 4.1. Default: omits hidden frames

~~~java
StackWalker normalWalker = StackWalker.getInstance();
~~~

`normalWalker.walk(...)` excludes hidden frames from the frame stream under the default configuration. Even if you only add `RETAIN_CLASS_REFERENCE`, that **does not enable displaying hidden frames**.

### 4.2. To see hidden classes, enable both options

~~~java
import java.lang.StackWalker;
import java.util.Set;

StackWalker detailedWalker = StackWalker.getInstance(
        Set.of(
                StackWalker.Option.SHOW_HIDDEN_FRAMES,
                StackWalker.Option.RETAIN_CLASS_REFERENCE));

boolean containsHidden = detailedWalker.walk(
        frames -> frames.anyMatch(
                frame -> frame.getDeclaringClass().isHidden()));
~~~

This is an **illustrative snippet**, executed on the thread you want to observe. If currently executing inside a hidden class, `containsHidden` can be `true`.

- `SHOW_HIDDEN_FRAMES` can also surface internal frames related to reflection or `MethodHandle`; **not all hidden frames belong to hidden classes you generated**.
- To locate a specific known hidden class, compare `frame.getDeclaringClass() == hiddenClass` rather than filtering names containing `/`.
- `getDeclaringClass()` requires `RETAIN_CLASS_REFERENCE`; omitting this option and calling the method can raise `UnsupportedOperationException`.
- `StackWalker.walk(...)` only operates on the **live stack at the moment of the call**; once a hidden method has returned, you cannot invoke a new `StackWalker` outside it and expect to inspect disappeared frame history.
- Do not pass the `Stream<StackFrame>` received from `walk(...)` outside the callback for deferred traversal: the stack stream is only valid during callback execution.

### 4.3. Do not confuse `getCallerClass()` with `walk()`

`StackWalker.getCallerClass()` filters out reflection, `MethodHandle`, and hidden frames even when the walker has `SHOW_HIDDEN_FRAMES`. If your goal is to **observe hidden frames themselves**, use `walk(...)` with the appropriate options rather than `getCallerClass()` as a substitute API.

## 5. Observing a frame does not guarantee complete source-code information

When a tool can inspect a hidden frame, whether it displays the **source file, line number, bytecode index, or method name** depends on metadata inside the class file and the tool's capabilities.

- `StackWalker.StackFrame.getFileName()` returns the source file name from metadata such as `SourceFile` if present; otherwise it can return `null`.
- `getLineNumber()` reads debug info such as `LineNumberTable`; if no corresponding line exists, it can return a negative value.
- `getMethodName()` is the method name at the frame; `getByteCodeIndex()` returns the bytecode offset when appropriate information is available.
- If a framework **generates bytecode itself** without emitting debug metadata, even with `SHOW_HIDDEN_FRAMES` enabled, tools still cannot know which source line corresponds to a bytecode instruction.

To support diagnosing dynamically generated classes, emit standard source/line-number metadata where appropriate and maintain a mapping **generation ID → bytecode generation source → template/script version → method**. Avoid logging full bytecode or sensitive content merely for debugging.

## 6. Complete Java example: comparing an ordinary class and a hidden class

The program below creates an ordinary `Template` class, reads the bytes of `Template.class`, and redefines them as a **hidden class**. Both variants share identical bytecode yet differ in **class identity and stack visibility rules**.

Inside `Template.inspect()`, the program calls `StackWalker` right **while the method is executing**, checking whether the current class appears in the default walker and in a walker with `SHOW_HIDDEN_FRAMES`; it then constructs an exception to check `getStackTrace()`.

File name: **`HiddenClassDiagnosticsDemo.java`**.

~~~java
import java.io.InputStream;
import java.lang.StackWalker;
import java.lang.StackWalker.Option;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;
import java.util.Set;

public class HiddenClassDiagnosticsDemo {
    static class Template {
        public static boolean[] inspect() {
            Class<?> self = MethodHandles.lookup().lookupClass();
            boolean defaultSeesSelf = StackWalker.getInstance(
                    Set.of(Option.RETAIN_CLASS_REFERENCE))
                    .walk(frames -> frames.anyMatch(
                            frame -> frame.getDeclaringClass() == self));
            boolean expandedSeesSelf = StackWalker.getInstance(
                    Set.of(Option.RETAIN_CLASS_REFERENCE, Option.SHOW_HIDDEN_FRAMES))
                    .walk(frames -> frames.anyMatch(
                            frame -> frame.getDeclaringClass() == self));
            Throwable captured = new IllegalStateException("captured");
            boolean throwableSeesSelf = Arrays.stream(captured.getStackTrace())
                    .anyMatch(frame -> frame.getClassName().equals(self.getName()));
            return new boolean[]{defaultSeesSelf, expandedSeesSelf, throwableSeesSelf};
        }

        public static void fail() {
            throw new IllegalArgumentException("boom");
        }
    }

    public static void main(String[] args) throws Throwable {
        boolean[] ordinary = Template.inspect();

        byte[] bytes;
        try (InputStream in = HiddenClassDiagnosticsDemo.class.getResourceAsStream(
                "HiddenClassDiagnosticsDemo$Template.class")) {
            if (in == null) throw new IllegalStateException("class bytes missing");
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, true);
        Class<?> hidden = hiddenLookup.lookupClass();
        boolean[] inspected = (boolean[]) hiddenLookup.findStatic(
                hidden, "inspect", MethodType.methodType(boolean[].class))
                .invokeExact();

        System.out.println("ordinaryDefaultSeesSelf=" + ordinary[0]);
        System.out.println("ordinaryThrowableSeesSelf=" + ordinary[2]);
        System.out.println("isHidden=" + hidden.isHidden());
        System.out.println("nameHasSlash=" + hidden.getName().contains("/"));
        System.out.println("defaultWalkerSeesHidden=" + inspected[0]);
        System.out.println("showHiddenWalkerSeesHidden=" + inspected[1]);
        System.out.println("capturedThrowableSeesHidden=" + inspected[2]);

        try {
            Class.forName(hidden.getName());
            System.out.println("classForName=found");
        } catch (ClassNotFoundException expected) {
            System.out.println("classForName=notFound");
        }

        try {
            hiddenLookup.findStatic(
                    hidden, "fail", MethodType.methodType(void.class))
                    .invokeExact();
            System.out.println("unexpectedNoException");
        } catch (IllegalArgumentException expected) {
            System.out.println("caughtMessage=" + expected.getMessage());
            boolean hiddenInTrace = Arrays.stream(expected.getStackTrace())
                    .anyMatch(frame -> frame.getClassName().equals(hidden.getName()));
            System.out.println("caughtTraceSeesHidden=" + hiddenInTrace);
            System.out.println("firstTraceClass=" +
                    expected.getStackTrace()[0].getClassName());
        }

        System.out.println("checks=" + (
                ordinary[0] && ordinary[2] && hidden.isHidden()
                && hidden.getName().contains("/")
                && !inspected[0] && inspected[1] && !inspected[2]));
    }
}
~~~

### Compile and run

~~~bash
javac --release 17 -encoding UTF-8 HiddenClassDiagnosticsDemo.java
java HiddenClassDiagnosticsDemo
~~~

The APIs used here all exist in Java 15, so it also compiles with `javac --release 15 ...`. The program was verified using `--release 15`, `--release 17`, and a JDK 24 JVM. **Exact output of the verified run**:

~~~text
ordinaryDefaultSeesSelf=true
ordinaryThrowableSeesSelf=true
isHidden=true
nameHasSlash=true
defaultWalkerSeesHidden=false
showHiddenWalkerSeesHidden=true
capturedThrowableSeesHidden=false
classForName=notFound
caughtMessage=boom
caughtTraceSeesHidden=false
firstTraceClass=HiddenClassDiagnosticsDemo
checks=true
~~~

### Explanation of output

1. `ordinaryDefaultSeesSelf=true` and `ordinaryThrowableSeesSelf=true`: for ordinary `Template`, the tested stack APIs locate that class's frame.
2. `isHidden=true`: `defineHiddenClass` genuinely defines a new hidden class from `Template`'s class file.
3. `nameHasSlash=true`: the hidden class's runtime name has a `/0x...` suffix; the full name is not printed because it can differ on every run.
4. `defaultWalkerSeesHidden=false`: a walker **without** `SHOW_HIDDEN_FRAMES` skipped the current hidden class's frame.
5. `showHiddenWalkerSeesHidden=true`: a walker with **both** `SHOW_HIDDEN_FRAMES` and `RETAIN_CLASS_REFERENCE` finds the exact `Class<?>` object of the hidden class.
6. `capturedThrowableSeesHidden=false`: an exception created inside the hidden class still does not show that class's frame in `Throwable.getStackTrace()` on the tested JVM.
7. `classForName=notFound`: the hidden class cannot be found again by its name string.
8. `caughtMessage=boom`: an exception thrown inside the hidden class still propagates out and is caught normally.
9. `caughtTraceSeesHidden=false` and `firstTraceClass=HiddenClassDiagnosticsDemo`: the hidden frame is filtered out in the default trace; the caller's frame becomes the first visible position in the example.
10. `checks=true`: re-verifies the main conditions via a boolean expression.

**Do not confuse two kinds of hidden:** `SHOW_HIDDEN_FRAMES` is a **frame-filtering** option, whereas `Class.isHidden()` is a property of a **class**. A frame hidden by the JVM to simplify stack traces does not necessarily belong to an application-defined hidden class.

**Note on auxiliary files:** during compilation, `javac` creates `HiddenClassDiagnosticsDemo.class` and `HiddenClassDiagnosticsDemo$Template.class`. The program reads the second class file from the classpath via `getResourceAsStream(...)`. No external libraries or network connectivity are needed.

## 7. Diagnostic tools: "not findable by name" differs from "absent from the JVM"

### 7.1. Java agents and `java.lang.instrument.Instrumentation`

With **an initialized Java agent** holding an `Instrumentation` instance:

| API | Are hidden classes included? | Meaning |
| --- | --- | --- |
| `Instrumentation.getAllLoadedClasses()` | **Yes**, if the class is retained by the JVM and present at call time | List of all classes currently in the JVM, including hidden classes |
| `Instrumentation.getInitiatedClasses(loader)` | **No** | This API returns classes discoverable by name via the class loader, so it excludes hidden classes |
| `Class.forName(hidden.getName())` | **Cannot find it** | Not a valid way to look up a hidden class |
| `Class.isHidden()` on a `Class<?>` object | **Can identify it** | Direct way to check a held class object |

This explains why a profiler or instrumentation tool can detect a hidden class even though the application cannot call `Class.forName` to locate it.

`getAllLoadedClasses()` is only available if you are writing/controlling an **agent**, not as a static method callable from arbitrary application code. If you want to inspect from normal application code, retain the `Class<?>` or method handle in the code-generation system from the start.

**Instrumentation limitation:** being able to *enumerate* does not mean you can modify a hidden class's bytecode with `redefineClasses`/`retransformClasses`. Hidden classes are not valid class-modification targets under standard instrumentation mechanisms; for code requiring regeneration, design a path to generate **a new hidden class** from new source/bytecode rather than assuming hot-redefinition of the old class. When using an agent, check policy and `isModifiableClass(Class<?>)` before any class-modification attempt.

### 7.2. JVM Tool Interface (JVMTI)

In the current JVM TI specification:

- `GetLoadedClasses` includes hidden classes if they are present in the JVM at enumeration time.
- `GetClassLoaderClasses` does **not** include hidden classes, because the loader cannot find them by ordinary name.
- `GetClassSignature` for a hidden class has a form **different from standard JNI type signatures** of named classes; do not assume every signature string is valid as an ordinary class type descriptor.

Therefore, **do not write debuggers/agents relying solely on name-discoverable class lists** to conclude a hidden class does not exist. Likewise, do not coerce a hidden class name containing `/` into a class name to pass to `ClassLoader.loadClass`.

### 7.3. JFR, debuggers, and profilers

Java Flight Recorder (JFR), debuggers using JDWP/JVMTI, and profilers have different observation points from `Throwable.getStackTrace()`. Which classes/frames they see depends on **event type, stack-capture method, recording options, sampling moment, JDK version, and tool capabilities**.

Do not promise that merely enabling JFR will make every hidden frame appear, or that because `Throwable` filtered a frame, JVM TI/JFR cannot record the class. The right practice is to verify with the exact **JDK version and tools** running in production, recording tool names/configurations in investigation findings.

With HotSpot/JDK supporting Unified Logging, class loading activity can be inspected when needed:

~~~bash
java -Xlog:class+load=info -cp . HiddenClassDiagnosticsDemo
~~~

This command can produce **many log lines**, including class-loading info, so use it during diagnostics and filter to an appropriate scope. Do not confuse a "class defined" log entry with proof that the class remains alive forever. Class-unloading logging can also be configured depending on the JDK, though the short sample above **does not guarantee an unload event will occur**.

## 8. Lifecycle impact and diagnosing after a class is freed

Under the hidden class mechanism, the JVM can unload a **non-strong** hidden class when it is no longer referenced under current rules; `ClassOption.STRONG` changes the retention relationship between the class and the class loader.

**For diagnostics:**

- A hidden class appearing in an earlier JVM class-list snapshot and disappearing in a later one **does not automatically indicate a leak or bug**. It may have been validly unloaded.
- While strong references remain to `Class<?>`, instances of the class, method handles, or other structures keeping the class alive, unloading behavior will differ. Do not use `System.gc()` as a deterministic check on unloading timing.
- If an application generates many hidden classes, monitor **creation count, live count, generation frequency, metaspace load, class unloading, and GC time** using runtime observability. Looking only at short traces is not enough to evaluate metaspace.
- If you need to investigate late-occurring errors, log **generation ID, script/template version, bytecode source, generating host class name, and call-site location** right at code-generation time. Do not attempt to reconstruct the class from a name suffix after frames or classes have disappeared.

`STRONG` is **not** a switch making stack traces show hidden frames, and `SHOW_HIDDEN_FRAMES` is **not** a switch controlling class lifecycle.

## 9. Guide to investigating an error from dynamically generated code

Suppose a system invokes a `MethodHandle` pointing to a hidden class and logs show an error only at the dispatcher class.

**Sensible workflow:**

1. **Preserve the real exception:** record exception class, message, cause, suppressed exceptions, and business context; do not replace every error with a generic exception that strips information.
2. **Attach context at the code-generation boundary:** create a generation ID and record a mapping to the source/template, version, component, and target class/method. Do not rely solely on `hiddenClass.getName()` as a trace key.
3. **Keep direct handles:** use `Lookup`/`Class<?>`/`MethodHandle` when inspection is needed. Do not call `Class.forName` on hidden names.
4. **When you need to see the real stack**, add a `StackWalker` capture point **inside the live execution path** with `SHOW_HIDDEN_FRAMES`; if you need to identify which classes are hidden, add `RETAIN_CLASS_REFERENCE`.
5. **Inspect debug metadata** in class files produced by the framework; if source file/line info is missing, frame display features cannot guess source mappings automatically.
6. **If using an agent**, compare `getAllLoadedClasses` with loader-discoverable APIs. Do not treat initiated class lists as total classes in the JVM.
7. **When suspecting metaspace/classloader leaks**, examine class loading/unloading metrics and memory over time; distinguish strong/weak hidden classes and retaining references.
8. **For less-trusted generated code**, avoid flooding logs with sensitive details. Log only necessary metadata, restrict access, and store logs per security policy.

### Common misconceptions

| Misconception | Reality |
| --- | --- |
| "The stack trace doesn't show the generated method, so it didn't run" | Hidden frames can be filtered out of default traces |
| "`getName()` returns a string, so `Class.forName` can load it again" | A hidden class name is not a binary name discoverable via a loader |
| "Enabling `RETAIN_CLASS_REFERENCE` makes hidden frames appear" | **`SHOW_HIDDEN_FRAMES`** is needed so they are not filtered out |
| "`SHOW_HIDDEN_FRAMES` only shows application hidden classes" | It can also reveal reflection and hidden implementation frames |
| "`getCallerClass()` will return a hidden caller if `SHOW_HIDDEN_FRAMES` is on" | `getCallerClass()` still filters out hidden/`MethodHandle`/reflection frames |
| "JVM TI tools can't see hidden classes because `Class.forName` fails" | `GetLoadedClasses` includes hidden classes |
| "`getAllLoadedClasses` and `getInitiatedClasses` always return the same set" | Hidden classes are an important point of divergence |
| "Hidden classes can be modified directly like ordinary classes in any agent" | Modifiability must not be inferred from enumerability |
| "Missing frame means the class has already unloaded" | Stack filtering and class lifecycle are two independent issues |
| "Enabling `STRONG` makes stack traces complete" | `STRONG` governs liveness retention, not frame visibility |

## 10. Self-check

**Question 1.** An exception is thrown inside a hidden class, yet `ex.getStackTrace()[0]` is the dispatcher method. Can this be valid? **Yes**. Default stack traces can filter out hidden class frames.

**Question 2.** To check `getDeclaringClass().isHidden()` on hidden frames, which options are needed? **`SHOW_HIDDEN_FRAMES` and `RETAIN_CLASS_REFERENCE`**.

**Question 3.** Why does `Class.forName(hidden.getName())` fail while an agent can still list the class? Because hidden classes are **not discoverable by ordinary name**, yet the JVM still has the class object and enumerate-all APIs can see it.

**Question 4.** Can you wait until after a hidden method returns and then call `StackWalker` from `main` to inspect the old frame? **No**. `StackWalker` walks the current thread's stack at the time of the call; you must capture the stack while the method is still active or use another observation point.

**Question 5.** A hidden frame appears without a line number. Can `SHOW_HIDDEN_FRAMES` automatically recover the source? **No**. Tools also depend on debug metadata and mappings from the code-generation system.

## Applicable official documentation

- Oracle Java SE 26, **`MethodHandles.Lookup#defineHiddenClass`** and the `STRONG` option: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle Java SE 25, **`StackWalker`** (default filtering of hidden frames, `getCallerClass`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StackWalker.html
- Oracle Java SE 25, **`StackWalker.Option`** (`SHOW_HIDDEN_FRAMES`, `RETAIN_CLASS_REFERENCE`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StackWalker.Option.html
- Oracle Java SE 25, **`StackWalker.StackFrame`** (`getDeclaringClass`, `getFileName`, `getLineNumber`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StackWalker.StackFrame.html
- Oracle Java SE 26, **`Instrumentation`** (`getAllLoadedClasses` and `getInitiatedClasses`): https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html
- Oracle Java SE 26, **JVM Tool Interface** (`GetLoadedClasses`, `GetClassLoaderClasses`, `GetClassSignature`): https://docs.oracle.com/en/java/javase/26/docs/specs/jvmti.html
- Oracle Java 15 Release Notes, **JEP 371 Hidden Classes** (hidden class name is not a binary name): https://www.oracle.com/java/technologies/javase/15-relnote-issues.html
- OpenJDK **JEP 371: Hidden Classes**, standardized in Java 15: https://openjdk.org/jeps/371
