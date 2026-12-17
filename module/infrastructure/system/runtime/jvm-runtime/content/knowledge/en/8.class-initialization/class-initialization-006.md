# Circular Initialization and Observability of Provisional Values

A Java class can begin initializing, call into another class, and then the second class accesses the first class before the initial initialization finishes. This is a **circular class initialization** scenario. The JVM does not re-run the initializer of a class currently being initialized by the current thread itself; that recursive initialization request is treated as completing normally so the thread can continue. Because of this, code inside the call cycle can read default static values or values that have only been partially assigned.

This phenomenon easily introduces subtle bugs: class `A` reads a value from class `B`, and `B` reads a field of `A` before that field's initialization turn has arrived. The default value read can be stored into another field and persist even after both classes finish initializing.

At JVM runtime, three facts must be understood: every static field has a default value before initializers run; initializers execute in textual order; and the JVM handles recursive initialization requests differently depending on whether the requesting thread is the thread currently initializing the class.

## 1. Default Values Exist Before Static Initializers

Before the JVM executes static initializer expressions and static blocks, static fields already hold default values according to their data types:

| Field type | Default value |
|---|---|
| byte, short, int, long | 0 |
| float, double | 0.0 |
| char | null character, code 0 |
| boolean | false |
| Reference type, array | null |

Example:

~~~java
class Settings {
    static int retries;
    static boolean enabled;
    static String endpoint;

    static {
        retries = 3;
        enabled = true;
        endpoint = "https://example.internal";
    }
}
~~~

Before the static block runs, the fields hold `0`, `false`, and `null` respectively. When the class initializes, the static block assigns the new values.

This does not mean ordinary Java programs can arbitrarily read fields of an uninitialized class without triggering initialization. An active use such as reading a non-constant static field requires the JVM to initialize the class first. Provisional values usually surface in a specific situation: the very thread initializing a class loops back to access that class through a dependency cycle.

## 2. How the JVM Handles Recursive Initialization Requests

According to the type initialization procedure in JVMS §5.5 and JLS §12.4.2, the JVM must synchronize initialization of a class or interface. Three key cases can be summarized:

| State when initialization is requested | Behavior |
|---|---|
| Type already initialized successfully | Complete the request immediately; do not run the initializer again |
| Current thread is currently initializing the type | Complete the recursive request immediately; continue execution |
| Another thread is currently initializing the type | The requesting thread must wait for initialization to finish and then re-check the state |

The second case is the direct reason provisional values can be observed. The JVM avoids having a thread wait on itself, since that would make an initialization cycle self-deadlock. However, when the recursive request is bypassed, the class's fields still only hold their default values or the values the initializer has assigned up to that point.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Thread requests initialization of class C"] --> B{"Initialization state of C"}
    B -- "Already complete" --> C["Continue using C"]
    B -- "Current thread is initializing C" --> D["Allow recursive request to complete"]
    D --> E["May read default values or partially assigned values"]
    B -- "Another thread is initializing C" --> F["Wait for initializing thread"]
    F --> G{"Initialization succeeded?"}
    G -- "Yes" --> C
    G -- "No" --> H["Receive initialization error"]
    B -- "No thread initializing yet" --> I["Mark current thread as initializing thread"]
    I --> J["Initialize superclass / required interfaces"]
    J --> K["Run static field initializers and static blocks"]
    K --> L["Mark complete or erroneous"]
~~~

This rule applies to both classes and interfaces. However, ancestor type initialization order differs: class initialization processes the superclass and superinterfaces declaring default methods per JVM rules; initializing an interface does not automatically initialize its superinterfaces.

## 3. Example: Two Classes in Circular Initialization

Consider two classes in the same package:

~~~java
class Alpha {
    static int early = 7;
    static int fromBeta = Beta.value;
    static int late = 11;
}

class Beta {
    static int value = Alpha.late;
}

public class CircularInitDemo {
    public static void main(String[] args) {
        System.out.println("Alpha.fromBeta = " + Alpha.fromBeta);
        System.out.println("Alpha.early = " + Alpha.early);
        System.out.println("Alpha.late = " + Alpha.late);
        System.out.println("Beta.value = " + Beta.value);
    }
}
~~~

If the program runs starting from an uninitialized class state, the output is:

~~~text
Alpha.fromBeta = 0
Alpha.early = 7
Alpha.late = 11
Beta.value = 0
~~~

Why does `Beta.value` equal `0` even though `Alpha.late` eventually equals `11`? Let us trace the execution order:

1. `main` reads `Alpha.fromBeta`. The JVM begins initializing `Alpha`. Before running initializers, fields `early`, `fromBeta`, and `late` all hold the default value `0`.
2. The JVM executes `Alpha`'s initializers in textual order. Field `early` is assigned `7`.
3. At field `fromBeta`, the JVM needs to read `Beta.value`, so it starts initializing `Beta`.
4. While initializing `Beta`, the expression for `Beta.value` reads `Alpha.late`.
5. `Alpha` is currently being initialized by this very thread. The recursive initialization request for `Alpha` is completed immediately by the JVM without re-running `Alpha`'s initializer.
6. Field `Alpha.late` has not reached its assignment turn yet, so it is still `0`. `Beta.value` receives `0` and initialization of `Beta` completes.
7. Returning to `Alpha`, field `fromBeta` receives `Beta.value`, which is `0`.
8. `Alpha`'s initializer continues and assigns `late` to `11`. `Alpha` finishes initializing.

The value `0` was copied into `Beta.value` and `Alpha.fromBeta`. Assigning `11` to `Alpha.late` afterward does not retroactively update those two fields. This is a logic bug that can persist indefinitely without any exception being thrown.

### 3.1. Why Does Declaration Order Matter?

If the order of fields in `Alpha` is changed:

~~~java
class Alpha {
    static int early = 7;
    static int late = 11;
    static int fromBeta = Beta.value;
}
~~~

When `Beta` reads `Alpha.late`, that field has already been assigned `11`. The outcome of the dependency cycle changes:

~~~text
Alpha.fromBeta = 11
Alpha.early = 7
Alpha.late = 11
Beta.value = 11
~~~

Changing declaration order changed program behavior. Therefore, the order of static field initializers and static blocks within the same class is a critical part of semantics, not merely source formatting.

## 4. Static Initializers and Static Blocks Run in Textual Order

The JVM executes static variable initializer expressions and static blocks in the order they appear in the class body. Example:

~~~java
class Sequence {
    static int first = log("first", 1);

    static {
        log("static block", 2);
    }

    static int third = log("third", 3);

    private static int log(String name, int value) {
        System.out.println(name);
        return value;
    }
}
~~~

When `Sequence` initializes, the print order is:

~~~text
first
static block
third
~~~

If one of these expressions accesses another class and forms an initialization cycle, the other class can read fields assigned in earlier steps, yet will receive default values for fields positioned after the access point.

When investigating, mark the order of all static declarations and static blocks in the class, then trace each expression that can trigger another class. Do not merely scan the field list or assume all fields are assigned before any static block runs.

## 5. Distinguishing Circular Initialization from Constant Variables

Not every static field access triggers class initialization. A constant variable is a `final` variable of primitive type or `String`, initialized with a constant expression. The compiler typically inlines its value into the consuming class.

Example:

~~~java
class Limits {
    static {
        System.out.println("Limits initialized");
    }

    static final int MAX_RETRIES = 3;
    static final Integer RETRY_COUNT = 3;
}
~~~

Reading `Limits.MAX_RETRIES` does not itself trigger initialization of `Limits` if the compiler replaces the read with the constant `3`. Conversely, `RETRY_COUNT` is not a constant variable because its type is `Integer`; reading this field is an active use.

When investigating an initialization cycle, identify exactly which accesses actually trigger class initialization. Seeing a class name in source code is insufficient to conclude that class's initializer has run. Use `javap` to inspect bytecode if you need to confirm whether the compiler inlined a constant or emitted a `getstatic` instruction.

## 6. Initialization Cycles Involving Interfaces

Interfaces also have static fields and static initializers. Fields declared in an interface are implicitly `public static final`, though not all of them are constant variables. A field initialized with a method call or non-constant expression still requires interface initialization.

Example:

~~~java
interface Left {
    int VALUE = Right.VALUE + 1;
}

interface Right {
    int VALUE = Left.VALUE + 1;
}
~~~

The fields above are not constant variables because their values depend on a non-constant field in the other interface. When one field is accessed to begin initialization, the other interface may be initialized via the same recursive mechanism. If the same thread loops back to the interface currently initializing, the recursive request completes; the value read may be the default value.

Two interface rules to remember:

- Direct initialization of an interface does not automatically initialize its superinterfaces.
- Class initialization initializes superinterfaces that declare default methods before running the class's initializer.

Accordingly, when tracing a dependency cycle between classes and interfaces, determine the active use operation and the actual initialization order. Do not assume that merely because an interface extends another interface, the parent interface's initializer always runs first.

## 7. Provisional Values and Safety Under Multiple Threads

Two situations must be distinguished:

**Same thread currently initializing the class:** if the call path loops back to that class, the JVM does not wait and does not re-run the initializer. Code may read fields still at default values or only partially assigned. This is the case in the `Alpha`/`Beta` example.

**Another thread requests use of the class:** if the class is currently being initialized by another thread, the requesting thread must wait until initialization finishes or fails. When initialization succeeds, threads continuing active use observe the state established by initialization.

The class initialization synchronization mechanism provides visibility guarantees for operations using the class after initialization completes. Therefore, do not confuse another thread waiting for initialization with a recursive cycle on the same thread.

However, visibility bugs can still be created if a static initializer leaks a reference to an object or state being set up into another channel before completion. For example, an initializer registers a callback with a shared registry, then continues mutating the object after registration. Another thread might invoke the callback via the registry before full configuration is ready. Class initialization wait rules do not protect every indirect access path like that.

### 7.1. Do Not Start a Thread and Wait for It to Read the Class Being Initialized

A dangerous pattern is starting a new thread from a static initializer and calling `join`:

~~~java
class StartupState {
    static final String STATUS = initialize();

    private static String initialize() {
        Thread worker = new Thread(
            () -> System.out.println(StartupState.STATUS),
            "startup-reader"
        );

        worker.start();

        try {
            worker.join();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }

        return "ready";
    }
}
~~~

The flow can deadlock:

1. The main thread is initializing `StartupState` and executing `initialize()`.
2. `initialize()` creates `worker` and waits for `worker` to finish via `join()`.
3. `worker` reads `StartupState.STATUS`. Because another thread is initializing `StartupState`, `worker` must wait for initialization to finish.
4. The main thread only finishes initialization after `initialize()` returns, yet it is waiting for `worker`.

Neither thread can make progress. Avoid waiting on another thread inside a static initializer if that thread might access the class currently being initialized.

### 7.2. Initialization Cycles Between Two Threads Can Cause Deadlock

Another situation occurs when two threads begin initializing two different classes simultaneously:

- Thread `T1` starts initializing `Alpha`; `Alpha`'s initializer needs `Beta`.
- Thread `T2` starts initializing `Beta`; `Beta`'s initializer needs `Alpha`.
- `T1` must wait for `Beta`, which `T2` is initializing.
- `T2` must wait for `Alpha`, which `T1` is initializing.

This is a deadlock during class initialization. There does not need to be an explicit Java `synchronized` block in source code; waiting on initialization state is managed by the JVM. Consequently, standard monitor-based deadlock detectors may not fully explain this situation.

A thread dump is usually key evidence: look for threads inside or waiting on completion of static initializers, typically represented by the `<clinit>` method. Cross-reference which classes each initializer is accessing to identify the dependency cycle.

## 8. What Happens If a Static Initializer Throws an Exception?

Circular initialization does not necessarily throw an exception. It can complete normally with wrong values due to premature reads. However, if a static initializer expression throws an exception, the class can transition to the erroneous state.

Example:

~~~java
class BrokenConfig {
    static final int VALUE = load();

    private static int load() {
        throw new IllegalStateException("configuration unavailable");
    }
}
~~~

If initialization terminates abnormally:

- The JVM marks the class as failed initialization (erroneous).
- If the original exception is not an `Error`, the first initialization attempt typically receives `ExceptionInInitializerError` wrapping the cause.
- Subsequent active uses may receive `NoClassDefFoundError` because the JVM does not retry running that class's initializer within the same runtime definition.

This differs from circular initialization reading default values: a class can be marked successfully initialized even though fields received unintended values. Thus, checking exception logs alone is insufficient; verify field results and initializer order as well.

## 9. Using javap to Find Dependency Cycles

The compiler typically generates a special method named `<clinit>` for static initializer expressions and static blocks. Use `javap` to inspect this method:

~~~shell
javap -c -p -v build/classes/com/example/Alpha.class
javap -c -p -v build/classes/com/example/Beta.class
~~~

In the output, inspect:

- The `<clinit>` method to see static initialization code.
- `getstatic` to identify which static fields are read.
- `putstatic` to identify which static fields are written.
- `invokestatic` if the initializer calls helper initialization methods.
- The constant pool to identify referenced classes and fields.

Abbreviated example:

~~~text
static {};
  Code:
     0: bipush        7
     2: putstatic     #...  // early:I
     5: getstatic     #...  // Beta.value:I
     8: putstatic     #...  // fromBeta:I
    11: bipush        11
    13: putstatic     #...  // late:I
    16: return
~~~

This is an illustrative representation for `Alpha`. It shows that field `early` is assigned before reading `Beta.value`, while `late` is only assigned after that operation. When inspecting real classes, offsets and instructions may vary by compiler.

Build a dependency diagram from `getstatic` instructions and method calls inside `<clinit>`. A cycle such as `Alpha -> Beta -> Alpha` is a sign to inspect field order and values that may be read on re-entry.

## 10. Observing Initialization at Runtime

On HotSpot JDK 9 and later, unified logging can be enabled to observe class initialization events:

~~~shell
java -Xlog:class+init=info -cp build/classes com.example.CircularInitDemo
~~~

If higher detail is needed, you can try:

~~~shell
java -Xlog:class+init=trace -cp build/classes com.example.CircularInitDemo
~~~

`trace` level can produce substantial log volume; enable it only during investigation and capture output cleanly. Logging syntax and event details depend on the HotSpot version.

When an application is running or hung, capture a thread dump:

~~~shell
jcmd <pid> Thread.print -l
~~~

Look for signs such as:

- Threads whose stacks pass through a static initializer, shown as `<clinit>`.
- One thread initializing class `A` and waiting for class `B`.
- Another thread initializing `B` and waiting for `A`.
- The main thread waiting on a worker while the worker waits on a class currently being initialized by the main thread.
- Other threads making no progress because they are waiting for initialization to complete.

Do not draw conclusions solely from thread state names. Reading the call stacks and inter-class dependencies is what identifies a wait cycle.

## 11. Designing to Avoid Circular Initialization

Static initialization should be simple, clearly ordered, and minimally dependent on other classes. Helpful design practices include:

1. **Avoid mutual calls between static initializers.** Do not let `A`'s initializer read values produced by `B`'s initializer if `B` also depends on `A`.
2. **Separate immutable data from initialization logic.** Place default values or true constants where they do not create call cycles.
3. **Use a single initialization coordinator.** A bootstrap method or composition root can construct components in an explicit order after classes are loaded.
4. **Do not perform I/O or wait on threads inside static initializers.** Reading files, making network calls, fetching secrets, or waiting on executors can prolong initialization and cause deadlocks.
5. **Avoid leaking references early.** Register callbacks, listeners, or shared objects only after their configuration is complete.
6. **Use a lazy holder when appropriate.** The initialization-on-demand holder idiom allows deferring instantiation until actually needed while leveraging class initialization synchronization guarantees.

Lazy holder example:

~~~java
public final class ClientProvider {
    private ClientProvider() {}

    private static class Holder {
        static final Client INSTANCE = createClient();
    }

    public static Client get() {
        return Holder.INSTANCE;
    }

    private static Client createClient() {
        return new Client();
    }
}
~~~

Class `Holder` is only initialized when `get()` accesses `Holder.INSTANCE` for the first time. The JVM guarantees thread-safe class initialization. However, a lazy holder does not automatically resolve dependency cycles if `createClient()` accesses back into `ClientProvider` or another class with an initialization cycle.

For environment-dependent configuration, it is usually better to create objects during a controlled bootstrap phase rather than reading files or calling external services directly inside a static initializer.

## 12. Workflow for Investigating Wrong Static Values

When a static field unexpectedly holds a default value, follow these steps in order:

1. Identify the class declaring the field and the first active use operation.
2. List static field initializers and static blocks in textual order.
3. Find method calls or field accesses that can initialize other classes.
4. Draw the dependency graph across classes and interfaces; look for paths returning to the type currently initializing.
5. Identify which thread executes each step. If the same thread loops back to the initializing class, check how far fields have been assigned.
6. Use `javap` to inspect `<clinit>`, `getstatic`, `putstatic`, and `invokestatic`.
7. Use `-Xlog:class+init` and thread dumps to verify actual runtime order.
8. Check class loaders if multiple definitions share the same name; each runtime class has its own initialization state.

A simple trace table helps avoid missing steps:

| Step | Thread | Action | Observable values |
|---|---|---|---|
| 1 | T1 | Start `Alpha` | `Alpha.early=0`, `Alpha.late=0` |
| 2 | T1 | Assign `Alpha.early=7` | `Alpha.early=7` |
| 3 | T1 | Access `Beta.value`, start `Beta` | `Beta.value=0` |
| 4 | T1 | `Beta` reads `Alpha.late` via recursive request | `Alpha.late=0` |
| 5 | T1 | Assign `Beta.value=0` | `Beta.value=0` |
| 6 | T1 | Assign `Alpha.fromBeta=0` | `Alpha.fromBeta=0` |
| 7 | T1 | Assign `Alpha.late=11` | `Alpha.late=11` |
| 8 | T1 | `Alpha` completes | Static values stabilize per initializer results |

This table corresponds to the `Alpha`/`Beta` example in Section 3. It shows that a field assigned later does not retroactively fix other fields that already received provisional values.

## 13. Key Takeaways

- Every static field holds a default value before initializer expressions and static blocks run.
- Initializers within the same class execute in textual order.
- When the same thread requests re-initialization of a class currently being initialized by itself, the JVM completes the recursive request immediately.
- Re-entrant call paths can read default values or partially assigned values; prematurely read values may be saved and will not update automatically.
- Another thread requesting an active use of a class currently being initialized must wait until initialization finishes.
- Circular initialization across two threads can cause deadlock; static initializers should not wait on threads capable of accessing back into the class being initialized.
- Use `javap` to inspect `<clinit>`, `getstatic`, and `putstatic`; use unified logging and thread dumps to observe runtime order.
- Avoid static initializers with cross-dependencies, I/O, thread waits, or leaking objects before setup completes.

When encountering a static field holding a default value even after the class's initializer has finished, check whether that field was read during a same-thread circular initialization. Tracing assignment order and dependent classes usually explains how a provisional value became the application's final state.
