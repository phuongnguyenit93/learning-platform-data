# ClassLoader Lifecycle and Avoiding Retaining Unused Classes During In-Memory Compilation

## 1. Background: Why Dynamically Compiled Code Can Retain Memory Long-Term

The Java Compiler API (`javax.tools.JavaCompiler`) allows an application to accept Java code as a string, compile it to bytecode, and store the output in memory. To **use** the bytecode, the application creates a `ClassLoader` and loads/defines the classes from byte arrays. This mechanism is common in rule engines, plugin engines, IDEs, template compilers, and code-checking systems.

A problem arises when source code is updated repeatedly: each new build creates new classes, yet old versions may stay alive because listeners, caches, threads, instances, reflection metadata, or service registries still hold references. After many compile/load cycles, **heap usage and class metadata (metaspace in HotSpot)** can keep growing if old loaders cannot be reclaimed.

Two foundational conclusions:

- **The application controls the version's lifecycle:** deciding when to create it, stop accepting tasks, close resources, and drop references to old loaders and instances.
- **The JVM controls class unloading:** once a defining class loader becomes eligible for collection, the JVM *may* unload the classes it defined; **there is no guaranteed unloading time**.

Do not confuse "compilation finished," "called close," or "set variable to null" with "the class has definitely been unloaded." All explanations below focus on Java **17+** and APIs in current use.

## 2. Understanding Three Distinct Lifecycles

| Object | When is it created? | What to do when no longer needed? |
| --- | --- | --- |
| Source/bytecode `JavaFileObject`, `byte[]`, `JavaFileManager` | During each `CompilationTask.call()` | Close the file manager; drop unneeded buffers/caches |
| `ClassLoader`, `Class<?>`, and objects created from dynamic classes | When loading/defining and invoking classes | Retire the version, close business resources, and clear **strong references** |
| Runtime class metadata | Created by the JVM during load/link | The JVM decides when to reclaim/unload once the defining loader is eligible; there is no standard API to force unloading individual classes |

~~~text
String source
    │ JavaCompiler.getTask(...).call()
    ▼
byte[] class file (in MemoryFileManager)
    │ new MemoryLoader(...).loadClass(...)
    ▼
Class<?> (bound to defining ClassLoader)
    │ reflection / new instance
    ▼
object serving requests
    │ stop traffic → drain → close/deregister
    ▼
no remaining strong references holding old version/loader
    │ JVM reachability conditions
    ▼
GC can reclaim loader; JVM can unload classes afterward
~~~

### Compilation ≠ Loading ≠ Execution

`CompilationTask.call()` only compiles and reports success/failure. It does not create an application `ClassLoader`, does not replace already-loaded classes, and does not execute methods of the newly compiled class. `ClassLoader#defineClass` uses bytecode to define a class in a loader; `ClassLoader#loadClass` typically checks whether the class is already loaded, **delegates to the parent**, and only then calls `findClass` if needed. Creating an instance or invoking a method afterward is a separate step.

### Class Identity: Same Name Can Still Be Different Types

In the JVM, a runtime class is identified by **binary name and defining class loader**. Two classes with the same name defined by two different loaders are **two distinct types**. For example:

~~~java
Class<?> oldType = oldLoader.loadClass("demo.Message");
Class<?> newType = newLoader.loadClass("demo.Message");

boolean namesEqual = oldType.getName().equals(newType.getName()); // true
boolean sameType = oldType == newType;                            // false
~~~

The snippet above is **illustrative code**, assuming two loaders actually define `demo.Message`. Simply instantiating two `ClassLoader` objects is not enough to conclude the types differ: if the **parent** already defined that class, parent-first delegation returns **the same `Class<?>`** from both calls.

To load version v2 with the same binary name without mutating the class already defined by loader v1, the standard model is **a dedicated loader per version**. A regular loader cannot call `defineClass` again with the same binary name to overwrite an existing version; doing so can throw `LinkageError`.

**API boundary:** If a plugin implements a shared interface (such as `Plugin`), place that interface in a shared host-owned class loader, and place implementations in separate child loaders. Never let host and plugin accidentally compile and load two separate copies of the communication interface itself, as that leads to `ClassCastException` and assignability failures.

## 3. Conditions for an Old ClassLoader to Be Reclaimed

Java Language Specification §12.7 states: a class or interface may be unloaded only when its **defining class loader** may be reclaimed by the garbage collector. You cannot arbitrarily unload a single class from a loader that is still reachable.

**Reachability** is the central issue. Even after executing `oldLoader = null`, strong reference chains may still exist:

~~~text
GC root: application singleton registry
    └── Map<String, Object>
           └── plugin v1 instance
                  └── Class<?> plugin v1
                         └── defining ClassLoader v1
                                └── v1 classes
~~~

Beyond instances, retaining `Class<?>`, `Method`, `Constructor`, `MethodHandle`, or related metadata/objects can keep the loader alive. A `byte[]` holding raw bytecode **is not the same** as a loaded `Class<?>` object; however, bytecode caches also consume heap and need bounded lifetimes.

**Distinguish three situations:**

1. The old loader is still serving active tasks or sits in a valid registry: it **should** stay alive.
2. The old loader has been retired, yet a registry/thread/callback accidentally retains it: this is a **memory leak candidate** to investigate.
3. The old loader is unreachable, yet GC/unloading has not run yet: merely observing that the collector has not reclaimed it yet is not proof of a leak.

`System.gc()` is **not** a guarantee of class unloading. Do not write production logic that waits for it to finish before activating a new version. Nor is an unreduced RSS or metaspace reading proof of a leak: the JVM can keep allocated memory regions for reuse.

## 4. Common Places That Retain Unneeded Classes and Loaders

| Retention point | Why is it dangerous? | How to release |
| --- | --- | --- |
| Static map/singleton in host | Stores `Class<?>`, instances, `Method`, factories, lambdas, callbacks from old version | Cache by version and remove entries on retirement; never cache unboundedly |
| In-flight requests / callbacks | Running tasks hold v1 objects/code on the call stack | Stop sending new work, **drain** running work before teardown |
| Threads and executors spawned by plugin | Active threads run plugin code or hold TCCL pointing to old loader | Bounded shutdown/cancel/join; verify tasks have terminated |
| Thread context class loader (TCCL) | Long-lived pool threads retain loader via `setContextClassLoader` | Save previous loader and **restore in `finally`** |
| `ThreadLocal` | Values or related objects linger on reused threads | Call `remove()` on the exact thread that set the value |
| Event bus, scheduler, listener | Registry keeps subscriptions, lambdas, or tasks from v1 | Unregister/cancel with clear ownership |
| Host-cached `ServiceLoader` | Retains old provider instances/loader scope | Release old `ServiceLoader`/providers; create a new one per version |
| Logging/MBean/driver/shutdown hooks | JVM-wide registries hold old implementations/callbacks | Use proper unregister/deregister APIs |
| File manager, output buffer, diagnostic cache | Retains `JavaFileObject`, source text, bytecode, or class references | Close `JavaFileManager`; discard buffers and collectors after the job |

### Example: TCCL Must Have `finally`

~~~java
ClassLoader previous = Thread.currentThread().getContextClassLoader();
try {
    Thread.currentThread().setContextClassLoader(pluginLoader);
    runPluginOperation();
} finally {
    Thread.currentThread().setContextClassLoader(previous);
}
~~~

This is **illustrative code in a context where `pluginLoader` and `runPluginOperation()` are already defined**. TCCL is a property of the current thread; do not assume an executor thread has the same TCCL as the submitting thread. In a thread pool, an unrestored TCCL can keep v1 alive across many requests.

For `ThreadLocal`, use `try/finally` to call `remove()` on the thread that wrote it. Do not rely on weak keys or garbage collection to clear values immediately. For callbacks, listeners, background tasks, and sockets opened by a plugin, close/cancel them **before** dropping references rather than waiting for GC.

### `ServiceLoader.reload()` Is Not Class Unloading

`ServiceLoader.reload()` only clears the provider cache of **that `ServiceLoader` instance**; it does not change the chosen class loader or module layer, does not close old providers, and does not unload classes. During plugin hot reload, manage **`ServiceLoader` per version**, pick a fresh scope, stop using old providers, and drop references after draining.

## 5. Runnable Java 17+ Program: Compiling and Loading Two Versions from Memory

The program below uses `String` sources and captures `.class` bytes in a `ByteArrayOutputStream` via `ForwardingJavaFileManager`. Each version is loaded with its own `MemoryLoader`. A `WeakReference<ClassLoader>` illustrates **observing without keeping the loader alive**.

Single-file layout:

~~~text
InMemoryLoaderLifecycleDemo.java
~~~

**Complete contents of `InMemoryLoaderLifecycleDemo.java`:**

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.lang.ref.WeakReference;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class InMemoryLoaderLifecycleDemo {
    private static final String CLASS_NAME = "demo.Message";

    private static final class Source extends SimpleJavaFileObject {
        private final String text;

        Source(String text) {
            super(URI.create("string:///demo/Message.java"), Kind.SOURCE);
            this.text = text;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }
    }

    private static final class Bytecode extends SimpleJavaFileObject {
        private final ByteArrayOutputStream buffer = new ByteArrayOutputStream();

        Bytecode(String className, Kind kind) {
            super(URI.create("bytes:///" + className.replace('.', '/')
                    + kind.extension), kind);
        }

        @Override
        public OutputStream openOutputStream() {
            return buffer;
        }

        byte[] bytes() {
            return buffer.toByteArray();
        }
    }

    private static final class MemoryFileManager
            extends ForwardingJavaFileManager<StandardJavaFileManager> {
        private Bytecode output;

        MemoryFileManager(StandardJavaFileManager delegate) {
            super(delegate);
        }

        @Override
        public JavaFileObject getJavaFileForOutput(
                JavaFileManager.Location location, String className,
                JavaFileObject.Kind kind, FileObject sibling) throws IOException {
            if (!CLASS_NAME.equals(className) || kind != JavaFileObject.Kind.CLASS) {
                throw new IOException("Unexpected output: " + className);
            }
            output = new Bytecode(className, kind);
            return output;
        }

        byte[] classBytes() {
            if (output == null) {
                throw new IllegalStateException("No bytecode generated");
            }
            return output.bytes();
        }
    }

    private static final class MemoryLoader extends ClassLoader {
        private final byte[] bytecode;

        MemoryLoader(ClassLoader parent, byte[] bytecode) {
            super(parent);
            this.bytecode = bytecode;
        }

        @Override
        protected Class<?> findClass(String name) throws ClassNotFoundException {
            if (!CLASS_NAME.equals(name)) {
                throw new ClassNotFoundException(name);
            }
            return defineClass(name, bytecode, 0, bytecode.length);
        }
    }

    private static byte[] compile(String version) throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler unavailable");
        }
        String source = "package demo; public final class Message {"
                + "public String text() { return \"" + version + "\"; } }";
        DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
        try (MemoryFileManager files = new MemoryFileManager(
                compiler.getStandardFileManager(
                        diagnostics, Locale.ROOT, StandardCharsets.UTF_8))) {
            JavaCompiler.CompilationTask task = compiler.getTask(
                    null, files, diagnostics,
                    List.of("--release", "17", "-proc:none"),
                    null, List.of(new Source(source)));
            if (!Boolean.TRUE.equals(task.call())) {
                throw new IllegalStateException(
                        "Compilation failed: " + diagnostics.getDiagnostics());
            }
            return files.classBytes();
        }
    }

    private static WeakReference<ClassLoader> demonstrate() throws Exception {
        ClassLoader parent = InMemoryLoaderLifecycleDemo.class.getClassLoader();
        MemoryLoader first = new MemoryLoader(parent, compile("v1"));
        MemoryLoader second = new MemoryLoader(parent, compile("v2"));

        Class<?> oldType = first.loadClass(CLASS_NAME);
        Class<?> newType = second.loadClass(CLASS_NAME);
        Object oldInstance = oldType.getDeclaredConstructor().newInstance();
        Object newInstance = newType.getDeclaredConstructor().newInstance();

        System.out.println("old: " + oldType.getMethod("text").invoke(oldInstance));
        System.out.println("new: " + newType.getMethod("text").invoke(newInstance));
        System.out.println("same binary name: "
                + oldType.getName().equals(newType.getName()));
        System.out.println("same class identity: " + (oldType == newType));
        System.out.println("new type accepts old: " + newType.isInstance(oldInstance));
        System.out.println("old still usable: "
                + oldType.getMethod("text").invoke(oldInstance));

        return new WeakReference<>(first);
    }

    public static void main(String[] args) throws Exception {
        WeakReference<ClassLoader> observation = demonstrate();
        System.out.println("weak monitor installed: " + (observation != null));
        System.out.println("unloading guaranteed: false");
    }
}
~~~

Run from the directory containing the file using **JDK 17+ with a compiler**:

~~~bash
javac --release 17 InMemoryLoaderLifecycleDemo.java
java InMemoryLoaderLifecycleDemo
~~~

**Exact** stdout:

~~~text
old: v1
new: v2
same binary name: true
same class identity: false
new type accepts old: false
old still usable: v1
weak monitor installed: true
unloading guaranteed: false
~~~

The sample was compiled and run successfully on OpenJDK 21 with `--release 17`.

### Why Does This Output Occur?

1. `compile("v1")` and `compile("v2")` use two separate tasks and two separate file managers. `Source` simulates `demo/Message.java` in memory; `MemoryFileManager` returns `Bytecode` so `javac` writes output to the stream.
2. `first` and `second` both have the application loader as their parent, yet the parent **does not** contain `demo.Message` in this example. Thus each child defines its own copy via `findClass`/`defineClass`.
3. `oldType.getName()` and `newType.getName()` are equal, yet `oldType == newType` is `false`. A v1 object is not an instance of the v2 class either.
4. Loading v2 **does not invalidate** v1 objects; v1 can still be called. Hence a drain and cleanup procedure is required before retiring an old version.
5. `demonstrate()` returns only a `WeakReference` to the v1 loader, returning no instances or `Class<?>` objects to the caller. Once the method exits, if no other strong references hold v1, the loader **can** become eligible for GC. The line `weak monitor installed: true` does not claim GC has occurred.
6. The demo intentionally **does not** call `System.gc()`, does not measure unloading latency, and prints no collector-dependent outcomes; stdout is therefore deterministically testable.

**Demo limitation:** `MemoryFileManager` supports only the single output class `demo.Message`. In a real engine, `javac` can emit multiple classes (including nested classes), in which case outputs must be stored in `Map<String, Bytecode>` and the loader must look up the right bytecode by binary name. The sample also provides no sandbox: never run bytecode from untrusted sources in a production JVM merely because it compiled cleanly.

## 6. Safe Version Swapping: Swap Then Drain, Do Not Force GC

A proper hot-reload workflow must separate **switching the active version** from **shutting down the old version**:

~~~text
(1) compile source v2 → bytecode
    ↓
(2) create loader v2 → load classes → initialize plugin v2 → health-check
    ↓
(3) atomic swap active handle v1 → v2
    ├─ new requests use v2
    └─ in-flight requests on v1 are allowed to finish
    ↓
(4) drain v1 requests, stop old version schedulers/tasks/listeners
    ↓
(5) close resources/plugin, restore TCCL, remove ThreadLocals
    ↓
(6) deregister event bus/MBeans/drivers, clear v1 caches & registries
    ↓
(7) drop strong references to v1 instances, Classes, and loader
    ↓
(8) JVM can GC loader and unload classes later
~~~

To switch traffic, the host can hold an `AtomicReference<PluginHandle>`; each `PluginHandle` manages a version's loader, instance, and resources. However, **merely setting `current = newHandle` is not enough**: older tasks may still be running. You need in-flight work/refcount tracking, synchronized draining, and safeguards against closing loaders/resources while another thread still uses them.

An old version can temporarily coexist alongside a new version. That is **by design** while draining. A real leak happens when a retired version remains pinned indefinitely by a registry or callback reference.

### Does `URLClassLoader.close()` Unload Classes?

**No.** `URLClassLoader` is a loader for JARs/directories and has `close()`. Per the current API, `close()` prevents the loader from finding new classes/resources from its URLs and closes files/JARs opened by the loader (best effort). Already-loaded classes **remain usable** while referenced; closing a URL loader is not class unloading and does not stop plugin code.

If using `URLClassLoader`, shut down the plugin and drain tasks before closing the loader. The Javadoc notes that the result of a class-loading operation concurrent with `close()` is undefined. For `MemoryLoader extends ClassLoader` in our demo, **there is no built-in `close()`**; you must clean up application- and plugin-owned resources, then drop references.

## 7. Observing Whether an Old Loader Remains Alive

You can create a `WeakReference<ClassLoader>` when instantiating the loader, store it in a monitoring structure, and inspect it after clearing strong references:

~~~java
WeakReference<ClassLoader> watch = new WeakReference<>(pluginLoader);

// Inspect only after retiring and dropping all other strong references.
ClassLoader current = watch.get();
boolean alreadyCleared = current == null;
current = null;
~~~

This is **contextual integration code**, not a test guaranteeing class unloading. `WeakReference` **does not** keep the loader alive. `get()` may return the referent or `null` depending on the collector. If it returns the referent, the `current` variable temporarily holds a strong reference and must not be retained long.

Distinguish:

- `watch.get() != null` **is not necessarily a leak**; the JVM may simply not have run GC yet, or an old request may legitimately still be running.
- `watch.get() == null` shows the weak referent was cleared; it **does not** replace class unloading measurements or guarantee all business resources were closed.
- `System.gc()` and assertions like "the loader must disappear within 1 second" are not portable test conditions.

For systematic monitoring, you can use a `ReferenceQueue<ClassLoader>`, keep the **WeakReference objects** reachable, and count clear/enqueue events across lifecycles. Also observe loader/version counts, heap dumps and GC-root paths, Java Flight Recorder, class unloading logs, and metaspace trends over **multiple reload cycles**. On HotSpot, `-Xlog:class+unload=info` helps observe unloading events, though it is **logging**, not forced unloading. A single-point RSS or metaspace reading is insufficient to diagnose a leak.

## 8. Common Mistakes

| Misconception | Reality |
| --- | --- |
| "`oldLoader = null` is enough." | Objects, `Class` objects, reflection caches, threads, or other listeners can still retain the loader |
| "Recompiling the same class name overwrites v1." | Runtime class identity is bound to the defining loader; a new loader/version is required |
| "Two `demo.Message` types with the same name can definitely be cast." | Not if they were defined by different loaders |
| "`URLClassLoader.close()` unloads old classes." | It releases URL/JAR resources; it does not unload already-loaded classes |
| "`ServiceLoader.reload()` replaces provider bytecode." | No; it only resets the provider cache in the old scope |
| "Running `System.gc()` lets you wait for immediate unloading." | GC and unloading timing are never guaranteed |
| "A v1 task still running proves a leak." | If in-flight work remains, keeping v1 alive until completion may be required |
| "TCCL/`ThreadLocal` do not affect unloading." | Long-lived threads can retain old loaders, classes, and objects |
| "A new loader sandboxes arbitrary code." | `ClassLoader` does not restrict file/network/process permissions; untrusted code needs separate isolation |

## 9. Self-Check Questions

1. **Why can v1 and v2 classes with the same name be two different types?** Because they can be defined by two different defining class loaders.
2. **Does setting the loader variable to `null` cause immediate unloading?** No. You must consider the entire strong-reference graph and GC timing.
3. **Should the old version be closed immediately after an atomic swap?** Not if in-flight tasks remain; drain first, then shut down and deregister.
4. **Why must TCCL be restored in thread pools?** Otherwise, reused threads retain the old loader and look up classes/resources in the wrong scope.
5. **Can `WeakReference.get() != null` alone prove a memory leak?** No; check whether the version is still active or held by unnecessary references versus simply not yet collected by GC.
6. **Does `URLClassLoader.close()` close threads or sockets created by a plugin?** No. Plugins need a shutdown/`AutoCloseable` contract called by the owner at the right time.
7. **Does compiling in memory automatically make bytecode vanish when closing the file manager?** No; if the host or loader retains bytecode or `Class<?>` objects, they stay alive according to their own reachability.

## 10. Current Official Sources

- [Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): class definition, parent delegation, and defining loaders.
- [Java Language Specification SE 25 — 12.7 Unloading of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.7): conditions under which classes can unload.
- [Java SE 25 — JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): compiling via `CompilationTask`.
- [Java SE 25 — JavaFileManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaFileManager.html) and [ForwardingJavaFileManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ForwardingJavaFileManager.html): managing and closing compiler outputs.
- [Java SE 25 — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): practical limits of `close()`.
- [Java SE 25 — WeakReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/WeakReference.html): observing without keeping the referent alive.
- [Java SE 25 — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): provider caching and `reload()`.

**Conclusion:** Compilation produces bytecode, loaders establish class identity, the application manages version lifecycles, and the JVM decides when to GC and unload. To avoid retaining unused classes, release **all references, callbacks, and resources** according to ownership and measure trends across multiple version cycles instead of relying on `System.gc()`.
