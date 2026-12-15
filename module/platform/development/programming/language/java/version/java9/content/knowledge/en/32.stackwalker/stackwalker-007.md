# Reflection Frames, Hidden Frames, and Observation Options with `StackWalker`

Java 9 introduced `java.lang.StackWalker`, a dedicated API for traversing the call stack of the current thread. By default, `StackWalker` focuses on useful application call frames and hides implementation frames such as reflection frames and hidden frames marked by the JVM. When deeper diagnostics are needed, you can select the `SHOW_REFLECT_FRAMES`, `SHOW_HIDDEN_FRAMES`, and `RETAIN_CLASS_REFERENCE` options.

These three options serve distinct purposes: observing reflection frames, observing all hidden frames, or obtaining a `Class<?>` reference from a stack frame. They do not alter execution flow; they only adjust what information a stack walk can observe.

## 1. Stack Frames and How StackWalker Observes the Call Stack

Each method invocation creates a frame on the thread's call stack. A frame holds information about the active method, its declaring class, source location if available, and certain execution attributes. When a method calls another method, a new frame is pushed onto the stack; when the method returns, that frame is popped.

`StackWalker` lets you walk these frames in order from the current frame back toward callers. It supplies a stream of `StackWalker.StackFrame`, enabling applications to filter, map, or take only needed frames without eagerly constructing a full stack trace array.

Example reading class and method names:

```java
StackWalker walker = StackWalker.getInstance();
walker.forEach(frame ->
    System.out.println(frame.getClassName() + "." + frame.getMethodName()));
```

`StackWalker.getInstance()` creates a walker with default options. Reflection frames and hidden frames are filtered out of the default output, keeping the call stack less cluttered by internal invocation mechanics.

## 2. What Are Reflection Frames?

Reflection allows a program to look up classes, methods, or constructors and invoke them at runtime. Calls such as `Method.invoke(...)` and `Constructor.newInstance(...)` pass through JDK reflection implementation classes. These internal frames can appear on the call stack while the reflective call is in progress.

For example:

```java
Method method = Service.class.getDeclaredMethod("run");
method.invoke(service);
```

While `run()` is executing, the call stack may contain the application method's frame, the frame calling `Method.invoke`, and JDK reflection implementation frames. Those implementation frames usually do not help when finding the business caller, so `StackWalker` hides them by default.

Reflection frames are a specific subset of implementation frames. The `SHOW_REFLECT_FRAMES` option shows this group while still filtering out other hidden frames.

## 3. What Are Hidden Frames?

A hidden frame is a frame that the JVM marks as hidden during a normal stack walk. Frames supporting method handle invocation are an important example: the JVM may use internal frames to execute a method handle call, but they are not necessarily part of the business call stack an application wants to display.

Reflection frames also belong to the group of frames hidden by default. Therefore, `SHOW_HIDDEN_FRAMES` is the broader option: it requests showing all hidden frames, including reflection frames and other JVM-marked hidden frames.

Do not confuse a hidden frame with a hidden class. A hidden frame concerns whether the JVM exposes a frame during a stack walk; a hidden class is a separate JVM class-definition mechanism. Both concepts relate to the runtime, but they are not synonymous.

## 4. StackWalker's Three Observation Options

`StackWalker.Option` defines three options:

| Option | Effect | When to Use |
| --- | --- | --- |
| `RETAIN_CLASS_REFERENCE` | Retains the ability to get the `Class<?>` object from `StackFrame`. | When you need to compare class identity, annotations, modules, or class metadata. |
| `SHOW_REFLECT_FRAMES` | Shows reflection frames that are normally filtered out. | When investigating calls made through reflection or reflection-based frameworks. |
| `SHOW_HIDDEN_FRAMES` | Shows all hidden frames, including reflection frames and JVM-marked hidden frames. | When deeply analyzing call flows, method handles, or runtime details. |

You can create a walker with a single option:

```java
StackWalker reflectionWalker =
    StackWalker.getInstance(StackWalker.Option.SHOW_REFLECT_FRAMES);

StackWalker hiddenWalker =
    StackWalker.getInstance(StackWalker.Option.SHOW_HIDDEN_FRAMES);

StackWalker classWalker =
    StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);
```

Or combine multiple options using a set:

```java
StackWalker walker = StackWalker.getInstance(Set.of(
    StackWalker.Option.RETAIN_CLASS_REFERENCE,
    StackWalker.Option.SHOW_REFLECT_FRAMES
));
```

`Set.of(...)` was introduced in Java 9. If you need both `Class<?>` access and visibility into reflection frames, you can combine both options in the same walker.

## 5. How Do `SHOW_REFLECT_FRAMES` and `SHOW_HIDDEN_FRAMES` Differ?

This is the most important distinction when choosing an observation mode:

- Default: reflection frames and hidden frames are hidden.
- `SHOW_REFLECT_FRAMES`: shows reflection frames; other hidden frames remain filtered out.
- `SHOW_HIDDEN_FRAMES`: shows all hidden frames, including reflection frames and JVM-marked method handle frames.

Summary table:

| Frame Type | Default | `SHOW_REFLECT_FRAMES` | `SHOW_HIDDEN_FRAMES` |
| --- | --- | --- | --- |
| Application method frames | Shown | Shown | Shown |
| Reflection frames | Hidden | Shown | Shown |
| Other hidden frames, e.g., method-handle plumbing | Hidden | Hidden | Shown |

`SHOW_HIDDEN_FRAMES` is appropriate when you need the broadest visibility. However, results may contain many JDK and JVM implementation details, making logs longer and more dependent on the runtime version.

## 6. `RETAIN_CLASS_REFERENCE` and the Class Object

By default, `StackFrame` provides the class name via `getClassName()`. If you need the actual class object, create the walker with `RETAIN_CLASS_REFERENCE` and then call `getDeclaringClass()`.

```java
StackWalker walker = StackWalker.getInstance(
    StackWalker.Option.RETAIN_CLASS_REFERENCE);

Class<?> declaringClass = walker.walk(frames ->
    frames.findFirst()
        .orElseThrow()
        .getDeclaringClass());
```

When a walker does not enable `RETAIN_CLASS_REFERENCE`, calling `getDeclaringClass()` throws `UnsupportedOperationException`. Therefore, enable this option when creating the walker if your logic requires class identity.

`getClassName()` is suitable when you only need a name for logging or display. `getDeclaringClass()` is useful when you need to compare with `==`, inspect annotations, read metadata, or execute logic based on the `Class<?>` object itself.

`RETAIN_CLASS_REFERENCE` does not by itself reveal reflection frames or hidden frames. It is orthogonal to the two frame-visibility options; you can combine them when you need both class identity and a detailed stack trace.

## 7. Creating a Walker and Traversing Frames

Common factories:

```java
StackWalker.getInstance();
StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);
StackWalker.getInstance(Set.of(
    StackWalker.Option.SHOW_REFLECT_FRAMES,
    StackWalker.Option.RETAIN_CLASS_REFERENCE
));
```

`StackWalker.getInstance(Set<Option> options, int estimateDepth)` also lets you supply an estimated stack depth to optimize internal buffer preparation. This is a sizing hint, not a limit on how many frames may be traversed.

There are two common traversal patterns:

```java
walker.forEach(frame -> inspect(frame));

List<String> methods = walker.walk(frames ->
    frames.map(StackWalker.StackFrame::getMethodName)
        .toList());
```

`forEach` is suitable when processing each frame immediately inside the callback. `walk` is suitable when you need to filter, find frames, map to other data, or compute an aggregate result.

## 8. Information Available from StackFrame

`StackWalker.StackFrame` provides these commonly used methods:

| Method | Meaning |
| --- | --- |
| `getClassName()` | Fully qualified name of the class declaring the method. |
| `getMethodName()` | Method name. |
| `getDeclaringClass()` | `Class<?>` object; requires `RETAIN_CLASS_REFERENCE`. |
| `getFileName()` | Source file name if available from the runtime. |
| `getLineNumber()` | Line number if suitable debug information exists. |
| `getByteCodeIndex()` | Bytecode index of the execution point if determinable. |
| `isNativeMethod()` | Indicates whether the frame belongs to a native method. |
| `toStackTraceElement()` | Converts the frame into a `StackTraceElement`. |

Not every frame has a file name or line number. For instance, code without debug info, native methods, or internal frames may return undefined values. Do not treat `getFileName()` and `getLineNumber()` as data that is always present.

## 9. The Stream in walk Is Only Valid Within the Callback Scope

`walk(Function<Stream<StackFrame>, T>)` supplies a stream to the callback function and executes the stack walk within the scope of that call. Consume the stream inside the callback and return the processed data.

Correct:

```java
List<String> callers = walker.walk(frames ->
    frames.limit(10)
        .map(StackWalker.StackFrame::getClassName)
        .toList());
```

Do not return the stream itself for later use:

```java
// Do not use the stream after walk has finished.
Stream<StackWalker.StackFrame> frames =
    walker.walk(stream -> stream);
```

The frame stream is bound to the current stack walk; once the callback finishes, you cannot retain it for arbitrary later traversal. If you need results afterward, convert the needed information into `List<String>`, `List<StackTraceElement>`, or another data structure inside the callback.

## 10. Complete Example: Observing Reflection and Method-Handle Frames

The program below makes two distinct calls: one via `Method.invoke`, and one via `MethodHandle`. It compares the three observation modes and verifies that `RETAIN_CLASS_REFERENCE` can retrieve the declaring class.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import java.util.List;

public class Main {
    private static final StackWalker DEFAULT = StackWalker.getInstance();
    private static final StackWalker REFLECT =
        StackWalker.getInstance(StackWalker.Option.SHOW_REFLECT_FRAMES);
    private static final StackWalker HIDDEN =
        StackWalker.getInstance(StackWalker.Option.SHOW_HIDDEN_FRAMES);
    private static final StackWalker RETAIN =
        StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);

    public static void main(String[] args) throws Throwable {
        Method reflected = Main.class.getDeclaredMethod("capture", String.class);
        reflected.invoke(null, "reflection");

        MethodHandle handle = MethodHandles.lookup().findStatic(
            Main.class, "capture", MethodType.methodType(void.class, String.class));
        handle.invokeExact("method-handle");
    }

    private static void capture(String path) {
        List<String> ordinary = DEFAULT.walk(frames ->
            frames.map(StackWalker.StackFrame::getClassName).toList());
        List<String> reflection = REFLECT.walk(frames ->
            frames.map(StackWalker.StackFrame::getClassName).toList());
        List<String> hidden = HIDDEN.walk(frames ->
            frames.map(StackWalker.StackFrame::getClassName).toList());

        boolean defaultReflect = ordinary.stream().anyMatch(Main::isReflectionFrame);
        boolean shownReflect = reflection.stream().anyMatch(Main::isReflectionFrame);
        boolean hiddenReflect = hidden.stream().anyMatch(Main::isReflectionFrame);
        boolean defaultInvoke = ordinary.stream().anyMatch(Main::isMethodHandleFrame);
        boolean reflectInvoke = reflection.stream().anyMatch(Main::isMethodHandleFrame);
        boolean hiddenInvoke = hidden.stream().anyMatch(Main::isMethodHandleFrame);

        String declaringClass = RETAIN.walk(frames ->
            frames.filter(frame -> frame.getClassName().equals(Main.class.getName()))
                .findFirst()
                .orElseThrow()
                .getDeclaringClass()
                .getName());

        if ("reflection".equals(path)) {
            check(!defaultReflect && shownReflect && hiddenReflect,
                "reflection option behavior");
            check(Main.class.getName().equals(declaringClass),
                "retained class reference");
            System.out.println("reflection: default=" + defaultReflect
                + ", reflect-option=" + shownReflect
                + ", hidden-option=" + hiddenReflect);
            System.out.println("retained declaring class: " + declaringClass);
        } else {
            check(!defaultInvoke && !reflectInvoke && hiddenInvoke,
                "hidden method-handle behavior");
            System.out.println("method handles: default=" + defaultInvoke
                + ", reflect-option=" + reflectInvoke
                + ", hidden-option=" + hiddenInvoke);
        }
    }

    private static boolean isReflectionFrame(String name) {
        return name.startsWith("java.lang.reflect.")
            || name.startsWith("jdk.internal.reflect.");
    }

    private static boolean isMethodHandleFrame(String name) {
        return name.startsWith("java.lang.invoke.");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Save as `Main.java`, compile, and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Stdout on the JDK 17 environment used for testing:

```text
reflection: default=false, reflect-option=true, hidden-option=true
retained declaring class: Main
method handles: default=false, reflect-option=false, hidden-option=true
```

The output shows that `SHOW_REFLECT_FRAMES` reveals reflection frames without revealing method handle frames. `SHOW_HIDDEN_FRAMES` reveals both groups in this example. Specific internal frame names and counts can vary across JDKs and JVMs; the program checks frame groups by package rather than relying on the full stack trace.

## 11. Filtering Stack Frames to Find the Right Caller

In applications, printing the entire stack is rarely necessary. You can filter out internal framework package frames or skip utility classes to find the nearest application frame:

```java
String caller = StackWalker.getInstance().walk(frames ->
    frames
        .map(StackWalker.StackFrame::getClassName)
        .filter(name -> !name.startsWith("com.example.logging."))
        .findFirst()
        .orElse("<unknown>"));
```

This example only illustrates filtering by class name. In real systems, use package or module namespaces controlled by the application; do not rely on JDK internal class names because they may change across releases.

When the caller is needed as a `Class<?>`, use a walker with `RETAIN_CLASS_REFERENCE` and call `getCallerClass()` or `StackFrame.getDeclaringClass()` as needed. `getCallerClass()` is a convenience when you need the caller class without manually traversing frames; it requires a walker that retains class references.

## 12. When Should Each Option Be Enabled?

| Need | Choice | Reason |
| --- | --- | --- |
| Logging application callers | Default | Avoids noise from reflection and runtime details. |
| Investigating a framework calling the application via reflection | `SHOW_REFLECT_FRAMES` | Observes the reflection call path. |
| Investigating method handles or JVM-internal call flows | `SHOW_HIDDEN_FRAMES` | Observes hidden frames more completely. |
| Comparing classes by identity or reading metadata | `RETAIN_CLASS_REFERENCE` | Obtains the actual `Class<?>` object. |
| Inspecting reflection while needing class identity | Combine `SHOW_REFLECT_FRAMES` and `RETAIN_CLASS_REFERENCE` | Each option serves a separate purpose. |

Do not enable `SHOW_HIDDEN_FRAMES` for every default log if the application only needs caller names. It can lengthen logs, add runtime-dependent details, and make the business call stack harder to read.

## 13. Performance and Observation Limitations

- **Walk only when needed:** stack walking has overhead. Avoid capturing the entire stack in hot loops or on very high-frequency events.
- **Limit frame count:** use `limit(n)` when only the first few callers are needed.
- **Filter early:** map or filter inside `walk` instead of converting every frame into a string before processing.
- **Retain class references only when needed:** `RETAIN_CLASS_REFERENCE` allows obtaining class objects, but keeping those classes long-term can retain references to class loaders; retain only needed data.
- **Do not assume frames are always complete:** file names, line numbers, and bytecode indices may be undefined.
- **Do not observe other threads with the current walker:** `StackWalker` traverses the call stack of the thread performing the stack walk.
- **Do not rely on internal frames:** reflection and method-handle implementations may change across JDKs; use them only for appropriate diagnostics.
- **Do not treat stack traces as a security boundary:** class names and frames must not replace authentication or access control.

`StackWalker` provides a snapshot view at the time of the call. It is not a call-history log, does not monitor future threads, and does not replace a profiler or performance monitoring tool.

## 14. Common Pitfalls

1. **Expecting to see `Method.invoke` by default.** Reflection frames are normally filtered out; enable `SHOW_REFLECT_FRAMES` when needed for diagnostics.
2. **Using `SHOW_REFLECT_FRAMES` to see all hidden frames.** This option targets reflection only; use `SHOW_HIDDEN_FRAMES` when all hidden frames are needed.
3. **Thinking `SHOW_HIDDEN_FRAMES` is just another name for `SHOW_REFLECT_FRAMES`.** It is broader and can expose JVM-marked method handle frames as well.
4. **Calling `getDeclaringClass()` without enabling `RETAIN_CLASS_REFERENCE`.** The call can throw `UnsupportedOperationException`; configure the walker properly from the start.
5. **Enabling `RETAIN_CLASS_REFERENCE` to reveal frames.** This option retains class references and does not change frame visibility policy.
6. **Returning the stream from `walk` for later use.** The stream is valid only inside the stack walk callback; convert required results into a collection or another value.
7. **Relying on internal JDK frame names.** Names like `jdk.internal.reflect...` or `java.lang.invoke...` are implementation details; do not use them as business contracts.
8. **Assuming every frame has a file and line number.** Source information may be absent or undefined.
9. **Printing all hidden frames in production logs.** Stacks can become very long and contain unnecessary runtime details; enable only during investigation.
10. **Using StackWalker for permission checks.** Caller frames are not an authentication mechanism; use genuine application security boundaries and permission checks.

## 15. Key Takeaways

1. `StackWalker` was introduced in Java 9 to traverse the current thread's call stack.
2. Reflection frames and hidden frames are filtered out by default.
3. `SHOW_REFLECT_FRAMES` reveals reflection frames.
4. `SHOW_HIDDEN_FRAMES` reveals all hidden frames, including reflection and method-handle frames.
5. `RETAIN_CLASS_REFERENCE` allows `StackFrame.getDeclaringClass()` to return `Class<?>`.
6. `RETAIN_CLASS_REFERENCE` does not alter frame visibility on its own; it can be combined with visibility options.
7. `walk` and `forEach` should process frames within the stack walk scope; do not retain the stream for use after the callback.
8. Internal frame names and counts depend on the JDK/JVM; inspect for diagnostic intent rather than hard-coding the full stack trace.
