# Releasing JAR Files with `URLClassLoader.close()` in Java

## 1. When Must a JAR File Be Released?

A Java application can load plugins from a JAR while the JVM is running, instead of putting every library on the application classpath at startup. `java.net.URLClassLoader` lets you create a class loader with a URL search path pointing to JARs/directories; that loader locates classes and resources when the application needs them.

An easy-to-miss detail: loading classes/resources can cause the loader to **open JAR files and hold handles**. If a server swaps plugin versions multiple times without managing old loaders, files can stay open longer than necessary:

- On Windows, replacing/deleting/renaming a held JAR can fail.
- On Linux/macOS, the file can be unlinked even while handles remain open, which does not mean the resource has been released.
- Multiple consecutive reloads can increase the count of open file descriptors/handles.
- Metadata, classes, and object graphs can remain in memory when references to the class loader exist, not solely because of file handles.
- Workers running inside the plugin could load new classes **at the exact moment** another thread closes the loader, creating a race with no guaranteed outcome.

Since Java 7, `URLClassLoader` implements `java.io.Closeable` and has the method `void close() throws IOException`. This API **is still supported on Java SE 21 and modern JDKs**. It is the standard way to end the lifecycle of JAR resources managed by the loader, without reflecting into JDK internals or waiting on the garbage collector.

This lesson addresses the topic **“Releasing JAR Files with URLClassLoader.close”** in the **“Secure Class Loading”** group.

**Module Special Note:** use only knowledge that still applies today; do not teach obsolete approaches. The content below uses Java 21, `try-with-resources`, `URLClassLoader.close`, `Files`, and `JarOutputStream`; it does **not** use finalizers, `Unsafe`, or hacks to close internal `JarFile` instances. Security, lifecycle, and resource ownership issues are explained separately.

### After Studying, You Will Know How To

1. Create a `URLClassLoader` to read a specific JAR.
2. Close the loader using `try-with-resources` or `close()`.
3. Understand what **can no longer be loaded** after close.
4. Understand why already-loaded classes or parent classes may still remain accessible after close.
5. Distinguish closing JAR/file handles from class unloading, object cleanup, and deleting the JAR on disk.
6. Manage `InputStream` when reading resources.
7. Handle `IOException`/suppressed exceptions and repeated close.
8. Prevent races between `loadClass` and `close`.
9. Stop a plugin in order: stop admission, drain, cleanup, close, release references.
10. Run a Java 21 demo that builds its own JAR, loads a class/resource, then closes and deletes the test file.

## 2. Understanding `URLClassLoader` Properly

`URLClassLoader` is a subclass of `SecureClassLoader` and implements `Closeable`. An instance of it takes a search path via `URL[]`, typically containing:

- A `file:` URL pointing to a directory (path URL ending with `/`).
- A `file:` URL pointing to an ordinary JAR file.
- A `jar:` URL following the `jar:file:/.../plugin.jar!/entry` syntax in appropriate cases.
- URLs with protocols supported by handlers, though executing remote dynamic code requires a separate security policy.

Example creating a loader from a JAR path:

~~~java
Path jarPath = Path.of("plugins", "plugin.jar");
URL jarUrl = jarPath.toUri().toURL();
try (URLClassLoader loader = new URLClassLoader(
        new URL[] {jarUrl}, ClassLoader.getPlatformClassLoader())) {
    Class<?> pluginType = loader.loadClass("plugin.Entry");
    // Use the plugin while the loader is still open.
}
~~~

This is an **illustrative snippet**, not a standalone program: it requires imports, and the `plugins/plugin.jar` file and `plugin.Entry` must actually exist. `ClassLoader.getPlatformClassLoader()` is a Java 9+ API, while the full runnable lesson uses JDK 21 and builds its own JAR so no pre-made file is needed.

### 2.1. Parent Delegation and Class Origin

Normally `loadClass` asks the parent before looking up a class from the loader's URLs. Therefore, a class with the same name in the parent can be defined by the parent, even if the child JAR also contains it. When you want to verify a class belongs to the plugin loader:

~~~java
boolean ownedByPluginLoader = pluginType.getClassLoader() == loader;
~~~

This is an illustrative snippet with `pluginType` and `loader` already declared. If the parent loads the class first, the comparison can be false. Do not assume every class inside the JAR is guaranteed to be defined by the child loader.

A class has **binary name + defining class loader** as its type identity in the JVM; the same class name from two different loaders is not necessarily castable across them. This is a distinct risk of plugin architectures and version switches.

### 2.2. Lazy Loading “On Demand,” Not Loading the Whole JAR at Once

`new URLClassLoader(...)` does not promise to read all entries or load every class inside the constructor. Searching may open the JAR when needed for `loadClass`, `getResource`, or `getResourceAsStream`. Thus `close` closes files **opened by the loader**, rather than scanning the entire filesystem for any JAR with the same name.

If code later references an unloaded dependency, the JVM may have to perform additional class loading. This is crucial when deciding when to close.

### 2.3. Trusted Class Loading Is Required

`URLClassLoader` only manages how classes are found and defined; **it is not a sandbox**. Loading and running classes from an uncontrolled JAR can let that code execute inside the JVM with the process's privileges. Before loading, check source, integrity, dependencies, and trust policy; for untrusted code, process/OS-level isolation is required rather than just a class loader.

## 3. What Does `URLClassLoader.close()` Do Exactly?

The Java SE 21 Javadoc describes:

**One:** After `close()`, the loader can no longer be used to find/load **new** classes and resources defined by the loader itself from its URL search path.

**Two:** Already-loaded classes/resources and classes/resources belonging to the parent hierarchy **remain accessible**. `close` does not destroy `Class<?>`, does not delete plugin instances, and does not revoke execution rights of already-loaded code.

**Three:** For `jar:` and `file:` URLs, the loader makes a best effort to close the files it opened. If multiple `IOException`s occur, the second and subsequent errors may be attached as suppressed exceptions.

**Four:** If one thread is in `loadClass` at the exact time another thread calls `close`, the result of the load is **undefined** per the Javadoc. This is not an API with a safe concurrent load/close guarantee.

**Five:** Calling `close()` on an already-closed loader **has no effect**. Therefore, repeated close is idempotent.

### 3.1. State Before/After Closing

| Component/Operation | Before close | After close |
| --- | --- | --- |
| `loadClass("plugin.A")` never loaded yet | Can load from JAR | Cannot newly load from the closed loader's search path |
| Already-loaded `Class<?>` of `plugin.B` | Accessible | Remains accessible while references exist |
| Method of already-loaded `plugin.B` | Callable | Callable if no additional classes/resources are needed |
| `java.lang.String` from parent/bootstrap | Accessible | Remains accessible |
| `getResource("config/info.txt")` only in child JAR | Findable | Can no longer be newly found from child loader JAR |
| `getResourceAsStream` managed by loader | Can keep a read stream | Resources opened via this method are closed when the loader closes |
| File handles opened by loader | May remain open | Loader attempts to close them |
| Running plugin objects | Do not stop automatically | **Still do not stop automatically** |
| JAR file on disk | Exists | **Not automatically deleted** |
| Class metadata in JVM | Managed by JVM | **Not immediately unloaded** |

**Note:** still being able to call a method on an already-loaded class after close **does not mean every call will forever succeed**. If the method triggers lazy resolution of another unloaded class in the same JAR, execution can fail (e.g., `NoClassDefFoundError`). In production, active plugin work should finish before closing.

### 3.2. The Loader Object Still Exists After Close

`close` does not set the `loader` variable to null, does not clear the array from `getURLs()`, and does not force GC. For example:

~~~java
loader.close();
URL[] oldSearchPath = loader.getURLs();
~~~

This is an illustrative snippet when the caller owns the loader. That `getURLs` still returns URLs **does not indicate the JAR file is still open** or that those URLs can continue loading new classes. It is path information, not a resource lifecycle test.

### 3.3. Parent Can Still Provide Classes/Resources

If `loader.loadClass("java.lang.String")` still works after close, that is valid behavior because `String` comes from the bootstrap/platform hierarchy, not because the plugin JAR was reopened. Similarly, a resource available in the parent can still be found through the closed child loader.

## 4. `try-with-resources` to Close in the Right Scope

`URLClassLoader implements Closeable`, so try-with-resources can be used:

~~~java
try (URLClassLoader loader = new URLClassLoader(
        new URL[] {jarPath.toUri().toURL()},
        ClassLoader.getPlatformClassLoader())) {
    Class<?> entry = loader.loadClass("plugin.Entry");
    // Use within this scope.
}
// loader.close() is called when leaving the block.
~~~

This is an illustrative snippet with `jarPath`/`plugin.Entry` supplied by the application. If the body throws, Java still attempts `close()` per the try-with-resources contract. If both the body and close throw, the close error typically becomes a **suppressed exception** on the body's primary error, rather than silently losing track of it.

### 4.1. Long-Lived Plugin Case

**Lifetime anti-example:**

~~~java
Object createPlugin(Path jarPath) throws Exception {
    try (URLClassLoader loader = new URLClassLoader(
            new URL[] {jarPath.toUri().toURL()},
            ClassLoader.getPlatformClassLoader())) {
        return loader.loadClass("plugin.Entry")
                .getConstructor().newInstance();
    }
}
~~~

This is a non-standalone snippet and **should not be used if the host will continue using the plugin afterward**. The factory closed the loader before the caller uses the returned object. The plugin may need to invoke a new dependency/resource later and fail.

**Right approach:** the host manages a holder/resource bundle containing the plugin instance **and** the loader, keeps the loader open while the plugin is ACTIVE, then stops/drains/runs plugin-owned cleanup and closes the loader at the proper time.

### 4.2. The Owner Is Responsible for Closing

The component that creates the loader is usually responsible for closing it. If an API receives a loader from other code, it should not close a loader it does not own. Closing a loader shared by multiple plugin tasks can block valid loads by those tasks.

In the class loader hierarchy, do not close a parent loader of the JVM just because you own a child `URLClassLoader`.

### 4.3. If Closing Manually

Long-lived code can hold the loader as a field and implement `AutoCloseable`:

~~~java
@Override
public void close() throws IOException {
    // Only once all activities using the loader have quiesced/drained.
    loader.close();
}
~~~

This is an illustrative snippet without class/field declarations. Before closing, the component should stop admission; ensure cleanup does not skip the loader if plugin-specific shutdown throws an exception (use `finally` or appropriate aggregation).

## 5. Managing Resource Streams Inside a JAR

`URLClassLoader.getResourceAsStream(name)` can return an `InputStream`, or `null` if the resource is absent.

~~~java
try (InputStream in = loader.getResourceAsStream("config/info.txt")) {
    if (in == null) {
        throw new IOException("Resource not found");
    }
    String content = new String(in.readAllBytes(), StandardCharsets.UTF_8);
}
~~~

This is an illustrative snippet requiring imports and an open loader. `readAllBytes` fits small data; for resources of uncontrolled size, use streaming and a byte budget to avoid holding large payloads on the heap.

**Two layers of ownership:**

- The caller owns the `InputStream` of a task and should close it early with try-with-resources.
- The owner of the `URLClassLoader` is responsible for closing the loader after the entire plugin lifecycle.

The Javadoc states that if the loader is closed, resources opened via `URLClassLoader.getResourceAsStream` will also be closed. However, that **does not mean** every stream opened with `getResource(name).openStream()` or every `JarFile` created by other components is managed by the loader. Close each resource according to its proper owner.

### 5.1. Resource URL Returned Before Close

Suppose you hold onto `URL url = loader.getResource("config/info.txt")`, then close the loader. The `url` value does not automatically vanish; if you manually call `url.openStream()` afterward, it may open a **separate** connection not owned by the old loader and subject to different caching/locking behavior. Therefore, **do not use a saved URL** to prove the loader is still active, nor skip closing directly opened streams.

### 5.2. If a Stream Is Being Read During Close

Do not assume reading will complete normally or always raise the same exception type. If plugin workers are reading streams/JARs when the loader is closed, the outcome depends on the read path and resource state. Stop accepting new work and drain active streams/loads before closing.

### 5.3. Separately Opened JARs Must Be Closed Separately

~~~java
try (JarFile jar = new JarFile(jarPath.toFile())) {
    // Inspect entries owned by this code.
}
~~~

This is an illustrative snippet with `jarPath` and imports. A `JarFile` opened **outside** the loader has independent ownership. `loader.close()` must not be treated as “closing every JarFile in the JVM.” Similarly, `ZipFile`, `FileSystems.newFileSystem`, `Files.newInputStream`, native libraries, and custom URLConnections have their own lifecycles.

## 6. Close Is Not Class Unloading or Stopping the Plugin

There is no public `ClassLoader.unloadClass(...)` to call instead of `close`. The JVM can unload classes when the defining loader and its classes/instances are no longer reachable; that is a GC/runtime decision, not an immediate consequence of close.

References that can keep a plugin loader alive:

- Plugin instances held by the host in a registry/cache.
- `Class<?>`, `Method`, `MethodHandle`, or reflection artifacts stored in the host.
- Listeners/callbacks still registered with an event bus.
- Threads created by the plugin still alive.
- Thread context class loader (`Thread.currentThread().getContextClassLoader()`) still pointing to the plugin loader.
- `ThreadLocal` or static fields/caches still linked to plugin objects.
- Futures, scheduled tasks, native callbacks, or service registry references.

**Proper procedure:** stop admission → drain/cancel jobs per policy → unregister listeners → close plugin-owned resources → close loader → drop strong references → allow JVM reclamation when possible.

`System.gc()` does not guarantee immediate class unloading or JAR release. `finalize()` or JDK-internal reflection hacks to close JARs are not recommended — those approaches violate the Special Note on current APIs.

### 6.1. Close Does Not Revoke Execution Rights

Already-loaded plugin code can keep running if threads/instances remain; close does not revoke permissions, stop the CPU, or roll back DB writes or I/O side effects. In a plugin architecture, a separate plugin `start/stop` or `AutoCloseable` contract is needed.

### 6.2. Limits of “Already Loaded Can Still Work”

If class `plugin.First` is already loaded and method `message()` only returns a literal, calling it after close can succeed. If the method references an unloaded `plugin.Helper` and the loader needs to read more from the JAR, a linkage error can occur. This is why production requests must not continue using a retired plugin just because a demo succeeded in calling a method after close.

### 6.3. Class Unloading Metrics

To check for classloader leaks, use JFR/heap dumps/JVM classloading metrics and track the number of retained loaders/classes across multiple reload cycles. **Do not just check Files.delete on Linux**, because unlink semantics do not tell you whether open handles remain held.

## 7. Concurrent `loadClass` with `close` Is an Unsupported Race

Oracle Javadoc states: if a thread is loading a class when close is called, **the result of the load is undefined**.

~~~text
Worker A                             Shutdown B
--------                             ----------
loader.loadClass("plugin.Helper")
    | (looking up in JAR)
    |                                 loader.close()
    +-------------- RACE -------------+
~~~

Do not assume A is guaranteed to succeed or always throw `ClassNotFoundException`. Lifecycle coordination is needed at the application layer.

### 7.1. A Clear State Machine

~~~text
ACTIVE
  | - accept new requests/classes
  v
STOPPING
  | - reject new admission, route traffic to another version
  v
DRAINING
  | - wait for active tasks/in-flight class loads to finish until deadline
  v
CLOSING
  | - stop plugin, close plugin-owned resources/streams/executors
  | - loader.close()
  v
CLOSED
  | - clean up old JAR when no other owners hold it
  v
RELEASED
~~~

This is an **application-designed state machine**, not an automatic state of `URLClassLoader`. If checking `active=true` and incrementing leases are two separate non-atomic operations, a request can slip in right after shutdown observes an in-flight count of 0. A lock or synchronized admission protocol is needed when deciding to “accept request” and “enter STOPPING.”

### 7.2. Shutdown Deadlines

If tasks do not finish within the allowed timeframe, do not wait indefinitely. There must be a concrete cancellation/retry/error policy and an assessment of whether tasks are in native I/O or uninterruptible code. `Thread.interrupt()` does not guarantee immediate stop. `URLClassLoader.close` is not a way to cancel tasks; do not call close while threads are loading classes just to force them to stop.

### 7.3. Hot Reload via Two Versioned Paths

Create a new loader from `plugin-v2.jar`, validate plugin v2, switch traffic/routing to v2, then drain and close the loader of `plugin-v1.jar`. Keeping **separate JAR paths per version** reduces the need to overwrite an open file and supports rollback. If v2 initialization fails, the v2 loader must be closed in the error path.

## 8. The JAR File After Close: Windows vs POSIX

### 8.1. Why Does `Files.delete` Need Close on Windows?

On Windows, an open file may not be deletable or renamable due to file sharing/locking rules. `URLClassLoader.close()` closes file handles opened by the loader, helping release the file at the proper point in its lifecycle. **However**, antivirus/indexers, another `JarFile`, or another process can still hold the file. Therefore, close does not by itself guarantee deletion will always succeed.

### 8.2. Successful Deletion on Linux Does Not Prove the Loader Closed

POSIX filesystems can allow unlinking a filename even while file descriptors remain open; data is only freed when the last handle closes. Thus merely printing `Files.delete()==success` is insufficient to conclude all resources have been released. Follow the proper lifecycle, inspect open descriptors, and verify application references.

### 8.3. The JAR Remains on Disk After Close

`URLClassLoader.close()` **does not automatically delete the JAR file**. File cleanup is the responsibility of deployment code after verifying no resource owners remain. The Java sample below creates a **temporary** JAR belonging to the program itself, so it actively deletes it; production code must not delete user JARs just because one component's loader has closed.

### 8.4. Why Is `getURLs()` Not a Test of Open-File State?

`getURLs()` returns the configured search path URLs, not the list of currently open file descriptors. A closed loader can still return old URLs. Do not use the count of URLs or a surviving `URL` to conclude file locks have not been released.

## 9. Exceptions from `close` and try-with-resources

Contract:

~~~java
public void close() throws IOException
~~~

This is the illustrative signature of the public method.

- The loader attempts to close all files it has opened.
- It catches `IOException`s internally while closing each file so it can attempt the remaining files.
- If there is only one IOException, it rethrows that error.
- If there are multiple errors, the second and subsequent errors are added to `getSuppressed()` on the first error.
- Unchecked exceptions and errors **are not necessarily** caught by this best-effort mechanism.
- Subsequent close calls when already closed are a no-op.

### 9.1. When the Body Also Throws

With try-with-resources, if code in the body throws, the resource-closing exception from `close` is usually attached as a suppressed exception on the body error. This is a different suppression layer from multiple IOExceptions aggregated internally within `URLClassLoader.close` alone. When handling incidents, inspect the primary exception, `getCause()`, and `getSuppressed()` instead of logging only the first message.

### 9.2. Do Not Swallow I/O Errors During Cleanup

If close fails, record the plugin's version/path, exception, and suppressed exceptions in appropriate logs. Avoid putting file URLs containing secrets in public logs. If a file lock remains, deployment should defer retry/file deletion with a backoff policy rather than immediately overwriting. **Do not call GC** as a cure for file handle locks.

### 9.3. Repeated Close

`URLClassLoader.close()` is idempotent. The test below calls close a second time solely to verify this. Normal code only needs one owner to close once; redundant repeated closes are not a technique for increasing robustness.

## 10. Execution Safety: Do Not Use URLClassLoader as a Sandbox

The parent topic “Secure Class Loading” also concerns **the origin and privileges of code**. A class loader allows locating/loading classes; it does not turn those classes into code isolated from the host JVM.

Do not let untrusted input arbitrarily determine a `JAR URL` and class name for the host to load/execute. For plugins:

1. Read only from a deployment allowlist/trust store.
2. Verify integrity/signatures/checksums per the threat model.
3. Pin/scan dependencies and enforce version rules.
4. Run the service with least OS privileges.
5. Do not expose handles to privileged services, secrets, or process-wide registries to untrusted plugins.
6. If untrusted code genuinely must be run, use a process/container sandbox and a separate IPC interface.

**Do not use SecurityManager policies from legacy guides to build a new Java sandbox.** SecurityManager is deprecated and disabled on modern JDKs; `SecureClassLoader` in `URLClassLoader`'s inheritance tree does not create a security boundary by itself. Closing a loader does not revoke capabilities of already-loaded code.

### 10.1. URLs Are Not Only Local Files

`URLClassLoader` accepts URLs and can interact with various protocols/handlers. If an endpoint lets clients send arbitrary URLs, the application can incur unwanted network/file access, or even load attacker code. Restrict sources, schemes, path traversal, and version policies before creating a loader.

### 10.2. Parent/Class Identity

If host and plugin share a common interface, the shared API should be defined by the parent loader while plugin-specific code stays in the child loader. If the same `PluginApi` name is defined by two loaders, type identities differ and `ClassCastException` can occur upon integration. `close` cannot fix this architectural issue.

## 11. Java 9+ and Cases Where URLClassLoader Should Not Be Used

`URLClassLoader` remains suitable for **classpath-style JARs** on Java 17/21 and supports multi-release JARs per runtime rules. However, if loading **named modules** with JPMS readability/exports/opens is required, examine `ModuleFinder`/`ModuleLayer` or a module-aware framework; `URLClassLoader` is not itself a full module resolver.

The `ClassLoader` base class does not implement `Closeable`, so custom loaders may need their own lifecycle methods. Do not blindly call close on every class loader via casts.

If a plugin has JNI/native libraries, they have their own lifecycle/locking; `URLClassLoader.close` does not promise to unload native libraries or release every DLL/file handle created by JNI.

## 12. Full Java 21 Program: Create JAR, Load, Close, and Clean Up

This is a **self-contained** demo needing no JDBC/network/third-party JARs. It creates a temporary directory, writes two source files for `plugin.First` and `plugin.Second`, uses the JDK's `JavaCompiler` to compile them into classes, builds a JAR using `JarOutputStream`, and then uses `URLClassLoader` to load a class and resource.

The program intentionally:

- Loads `plugin.First` and calls `message()` **before** close.
- Reads `config/info.txt` from the JAR, closing the `InputStream` separately.
- Closes the loader with `try (loader)`.
- Calls the already-loaded class's method again to prove the object/class remains accessible.
- `loadClass("plugin.First")` returns the already-loaded class without needing to read from the JAR anew.
- Accesses parent class `java.lang.String`.
- Attempts to load `plugin.Second` **for the first time after close**, receiving `ClassNotFoundException`.
- Verifies the resource present only in the child JAR can no longer be newly located after close.
- Calls close again to verify idempotence.
- Deletes the temporary JAR after close and cleans up the entire directory in `finally`.

**Platform note:** The JAR deletion output line reflects the **test environment**, not a guarantee that the file can be deleted on every OS if antivirus/another process holds a lock. The program uses `JavaCompiler` so it must run with a **full JDK 21**, not a runtime missing the compiler.

### 12.1. Standalone Java File

Create `src/main/java/demo/UrlClassLoaderCloseExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import java.util.stream.Stream;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class UrlClassLoaderCloseExample {
    private UrlClassLoaderCloseExample() {}

    private static void writePluginClass(Path source, String name, String value)
            throws IOException {
        String code = "package plugin;\n"
                + "public final class " + name + " {\n"
                + "  public String message() { return \"" + value + "\"; }\n"
                + "}\n";
        Files.writeString(source, code, StandardCharsets.UTF_8);
    }

    private static void addFile(JarOutputStream jar, Path source, String entryName)
            throws IOException {
        jar.putNextEntry(new JarEntry(entryName));
        Files.copy(source, jar);
        jar.closeEntry();
    }

    private static void deleteTree(Path dir) throws IOException {
        try (Stream<Path> walk = Files.walk(dir)) {
            for (Path path : walk.sorted(Comparator.reverseOrder()).toList()) {
                Files.deleteIfExists(path);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("url-loader-close-");
        try {
            Path sources = Files.createDirectories(root.resolve("src/plugin"));
            Path classes = Files.createDirectories(root.resolve("classes"));
            Path first = sources.resolve("First.java");
            Path second = sources.resolve("Second.java");
            writePluginClass(first, "First", "FIRST-OK");
            writePluginClass(second, "Second", "SECOND-OK");

            JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
            if (compiler == null) {
                throw new IllegalStateException("Run with a JDK, not a JRE-only runtime");
            }
            int result = compiler.run(null, null, null,
                    "--release", "21", "-encoding", "UTF-8",
                    "-d", classes.toString(), first.toString(), second.toString());
            if (result != 0) {
                throw new IllegalStateException("Plugin source compilation failed");
            }

            Path archive = root.resolve("sample-plugin.jar");
            try (JarOutputStream jar =
                         new JarOutputStream(Files.newOutputStream(archive))) {
                addFile(jar, classes.resolve("plugin/First.class"),
                        "plugin/First.class");
                addFile(jar, classes.resolve("plugin/Second.class"),
                        "plugin/Second.class");
                jar.putNextEntry(new JarEntry("config/info.txt"));
                jar.write("HELLO-RESOURCE".getBytes(StandardCharsets.UTF_8));
                jar.closeEntry();
            }

            URL url = archive.toUri().toURL();
            URLClassLoader loader = new URLClassLoader(
                    new URL[] {url}, ClassLoader.getPlatformClassLoader());
            Class<?> firstClass;
            Object firstInstance;
            Method messageMethod;
            try (loader) {
                firstClass = loader.loadClass("plugin.First");
                firstInstance = firstClass.getConstructor().newInstance();
                messageMethod = firstClass.getMethod("message");
                System.out.println("owned-by-url-loader="
                        + (firstClass.getClassLoader() == loader));
                System.out.println("before-close=" + messageMethod.invoke(firstInstance));
                try (InputStream in = loader.getResourceAsStream("config/info.txt")) {
                    if (in == null) {
                        throw new IOException("JAR resource is missing");
                    }
                    System.out.println("resource-before-close="
                            + new String(in.readAllBytes(), StandardCharsets.UTF_8));
                }
            }

            System.out.println("already-loaded-after-close="
                    + messageMethod.invoke(firstInstance));
            System.out.println("loaded-class-still-known="
                    + (loader.loadClass("plugin.First") == firstClass));
            System.out.println("parent-class-still-available="
                    + (loader.loadClass("java.lang.String") == String.class));

            boolean newClassBlocked = false;
            try {
                loader.loadClass("plugin.Second");
            } catch (ClassNotFoundException expected) {
                newClassBlocked = true;
            }
            System.out.println("new-class-blocked=" + newClassBlocked);
            System.out.println("new-resource-unavailable="
                    + (loader.getResource("config/info.txt") == null));
            loader.close();
            System.out.println("repeated-close-ok=true");
            Files.delete(archive);
            System.out.println("jar-removed-after-close=" + Files.notExists(archive));
        } finally {
            deleteTree(root);
        }
    }
}
~~~

### 12.2. Compiling and Running

Place the file at the path above, stand in the directory containing `src`, and use JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/UrlClassLoaderCloseExample.java
java -cp out demo.UrlClassLoaderCloseExample
~~~

This is a complete program using only the JDK; `javac` produces output in `out`, while the demo itself creates the test JAR in a temporary directory and cleans up after running. If checking in CI, run on a machine with a full JDK 21 and write permission to the temporary directory.

### 12.3. Exact Stdout During Testing

~~~text
owned-by-url-loader=true
before-close=FIRST-OK
resource-before-close=HELLO-RESOURCE
already-loaded-after-close=FIRST-OK
loaded-class-still-known=true
parent-class-still-available=true
new-class-blocked=true
new-resource-unavailable=true
repeated-close-ok=true
jar-removed-after-close=true
~~~

### 12.4. Output Breakdown

| Line | What Is Verified |
| --- | --- |
| `owned-by-url-loader=true` | Class `plugin.First` was defined by the child loader |
| `before-close=FIRST-OK` | Class from the JAR was instantiated/invoked while loader was open |
| `resource-before-close=HELLO-RESOURCE` | Resource in the JAR was read, InputStream was closed |
| `already-loaded-after-close=FIRST-OK` | Already-loaded class/instance can still run when no extra classes are needed |
| `loaded-class-still-known=true` | After close, still returns the previously loaded class |
| `parent-class-still-available=true` | Parent/bootstrap class remains accessible |
| `new-class-blocked=true` | Cannot newly load `plugin.Second` present only in the closed child JAR |
| `new-resource-unavailable=true` | Child JAR's own resource can no longer be newly located through the loader |
| `repeated-close-ok=true` | Second `close` is a no-op |
| `jar-removed-after-close=true` | In the test environment, temporary JAR file was successfully deleted after close |

### 12.5. Why Does the Demo Load Only Class First Before Close?

If both First and Second had been loaded before close, loading Second again could return the cached class and fail to prove the loader blocks **new loads**. The demo intentionally places `plugin.Second` in the JAR without ever calling `loadClass("plugin.Second")` until after close; only then is the test clearly distinguishing.

### 12.6. Why Was That Resource Name Chosen Specifically?

`config/info.txt` exists only in the JAR created by the demo, not in the parent platform loader. Using a common resource already available in the parent could let `loader.getResource` still find it after close and cause misunderstanding. Therefore, resource tests must ensure **the resource origin belongs to the child loader**.

### 12.7. Why Not Use `System.gc()` for Testing?

GC does not guarantee a schedule for class unloading or file closing. The demo directly tests the semantics of `URLClassLoader.close`: new loads are blocked, loaded classes remain callable, and the file owned by the loader can be cleaned up on the test host. This is a more reasonable test than forcing GC and hoping for a random outcome.

## 13. Plugin/Hot Reload Lifecycle in Production

A typical workflow is:

~~~text
Plugin version A is ACTIVE
      |
      |-- initialize version B loader from new JAR path
      |-- validate plugin B and its dependencies
      |-- switch routing to plugin B once B is ready
      |
Plugin version A -> STOPPING
      |
      |-- reject new requests to A
      |-- wait for running tasks on A to finish or cancel per policy
      |-- call pluginA.stop()/close()
      |-- unregister listeners/ThreadLocal/context loader
      |-- close loaderA, handle IOException
      |-- drop references to A and loaderA
      |
      v
Clean up A.jar when no other owners remain
~~~

Key point: if new plugin initialization fails, close the newly created loader in `finally`/try-with-resources; if A's shutdown callback fails, still attempt to close other resources while preserving error reporting. **Do not directly overwrite the version A JAR currently in use** if a versioned path can be chosen.

### 13.1. Request Admission Must Synchronize with Shutdown

A volatile flag `accepting=true` that requests check before incrementing an active count can race with the shutdown thread. Shutdown may see active count=0 and close the loader just as a new request starts loading a class. A synchronized check-then-acquire lease protocol or lock is needed to ensure no new work appears after the drain step determines completion.

### 13.2. Retained Classloaders Held by the Host

Even after close, if the host caches `Class<?>`, `MethodHandle`, `ServiceLoader`, callbacks from the plugin, or a thread contextClassLoader still points to the old loader, the JVM may not unload classes. Therefore, file-handle cleanup and heap/class metadata cleanup must be observed **separately**.

### 13.3. A Loader Is Not a Security Boundary

If a JAR is attacker-controlled, closing the loader after 1 second **does not** prevent already-executed plugin code from reading secrets during that window. Running untrusted code requires process isolation and OS privilege limits; closing a loader is solely resource management.

## 14. Common Mistakes

| Mistake | Risk | Proper Practice |
| --- | --- | --- |
| Creating `URLClassLoader` and not closing it | File handles/JAR stay open too long | Try-with-resources or lifecycle close |
| Opening resource stream and not closing it | Stream/file resource stays held | Close InputStream per scope |
| Thinking close automatically deletes the JAR | File remains on disk | Separate deployment cleanup |
| Thinking close destroys all plugin instances | Instances still have references | Stop plugin, drop registry refs |
| Thinking close immediately unloads Class | JVM makes no such guarantee | Drop references, observe GC/JFR |
| Closing while worker loads class | Undefined result | Quiesce/drain before close |
| Returning plugin instance after loader closed | Lazy class/resource loads may fail | Keep loader open throughout plugin lifecycle |
| Ignoring `IOException` on close | Hides leaks/locks and suppressed errors | Report/log errors and best-effort cleanup |
| Calling `System.gc()` to release files | No guarantee | `loader.close()` by owner |
| Using JDK-internal reflection/Unsafe | Nonportable, obsolete | Public `close` API |
| Testing only Files.delete on POSIX to prove close | Unlink can succeed while file is open | Inspect open handles/lifecycle |
| Thinking close guarantees delete on all OSes | Other processes can hold file | Check actual errors |
| Using `getURLs` to check open/closed | Only search path metadata | Application-managed state machine |
| Thinking parent classes stop working after close | Parent is not closed | Distinguish child and parent |
| Using loader as sandbox for untrusted plugin | Code has JVM process privileges | Trusted JAR + OS/process isolation |
| Leaving contextClassLoader pointing to old loader | Classloader leak | Restore context loader and release refs |
| Mixing duplicate API classes in parent/child | ClassCastException/type identity | Shared API in parent by architecture |
| Using classloader to load named module assuming full JPMS | Module rules do not auto-apply | Appropriate ModuleFinder/ModuleLayer |

## 15. Self-Check Questions (with Answers)

**Q1.** Since which Java version has `URLClassLoader.close()` existed?  
**Answer:** Java 7 and still supported on modern Java.

**Q2.** Which files does it close?  
**Answer:** Files/JARs opened by the loader for its URL search path, on a best-effort basis; not every JAR in the JVM.

**Q3.** Does the base `ClassLoader` have `close`?  
**Answer:** No; `URLClassLoader implements Closeable`.

**Q4.** Why should try-with-resources be used?  
**Answer:** Automatically calls close on both the success path and when the body throws, preserving suppressed errors if any.

**Q5.** Can `loadClass` on an unloaded class still read from the child JAR after close?  
**Answer:** No, a closed loader no longer performs new loads from its own URLs.

**Q6.** Can a class already loaded before close still be used?  
**Answer:** Possibly, if it does not have to resolve/load new dependencies from the closed loader.

**Q7.** What about parent classes after close?  
**Answer:** Still accessible via delegation.

**Q8.** Does close immediately unload classes?  
**Answer:** No. Reachability/GC is required, with no timing guarantee.

**Q9.** Does close stop plugin threads?  
**Answer:** No; tasks must be stopped/awaited separately.

**Q10.** What happens when one thread loads a class while another closes?  
**Answer:** The load result is undefined per Javadoc; the race must be avoided.

**Q11.** Can `close()` throw?  
**Answer:** Yes, `IOException`, and with multiple errors there may be suppressed exceptions.

**Q12.** What about closing twice?  
**Answer:** The second call is a no-op.

**Q13.** Does `getResourceAsStream` need to be closed?  
**Answer:** Yes. Use try-with-resources for the stream, even though the loader also manages resources opened via this method.

**Q14.** Is a `JarFile` opened outside the loader closed along with it?  
**Answer:** No; each owner closes its own resources.

**Q15.** Does successful JAR deletion on Linux prove close?  
**Answer:** No, POSIX can unlink an open file.

**Q16.** After closing the loader, is JAR deletion guaranteed to succeed everywhere?  
**Answer:** No; permissions/other file holders can block it.

**Q17.** Why use versioned JAR paths during hot reload?  
**Answer:** Avoids overwriting an open file and supports clear rollback/deployment.

**Q18.** Do TLR/GC or finalize help release JARs?  
**Answer:** Do not use finalizers or GC as a close mechanism; call `URLClassLoader.close`.

**Q19.** Is URLClassLoader sufficient to sandbox untrusted code?  
**Answer:** No; trusted sources and process/OS isolation are needed.

**Q20.** Why does the test JAR have both First and Second?  
**Answer:** First is loaded before close; Second is unloaded to prove new loads are blocked.

**Q21.** What if a plugin class is held by the host in a static cache?  
**Answer:** The loader/class may remain reachable and fail to unload despite close.

**Q22.** Why must thread contextClassLoader be restored?  
**Answer:** Long-lived thread pools can retain the old loader, causing retained classes.

**Q23.** If `getURLs()` returns URLs after close, is the loader still open?  
**Answer:** Cannot conclude that; it is just the search path configuration.

**Q24.** With JPMS named modules, does URLClassLoader automatically resolve the module graph?  
**Answer:** No; module-aware APIs like `ModuleFinder`/`ModuleLayer` are required.

## 16. Project Adoption Checklist

- [ ] Know the JAR source, parent loader, and owner of `URLClassLoader`.
- [ ] Load only trusted/allowlisted JARs; verify integrity per security policy.
- [ ] Use `Path.toUri().toURL()` to point to local JARs; do not construct URLs arbitrarily.
- [ ] When scope is short, use try-with-resources for the loader.
- [ ] When the plugin is long-lived, keep the loader open while the plugin is ACTIVE.
- [ ] Do not return a plugin instance from a factory that closed the loader prematurely.
- [ ] Close `InputStream`/`JarFile`/`ZipFile`/connections separately per ownership.
- [ ] Manage plugin threads, listeners, contextClassLoader, caches, and resource lifecycles.
- [ ] Block new submissions and class loads before close.
- [ ] Use a synchronized drain/lease protocol to prevent concurrent load/close.
- [ ] Apply a deadline and cancellation policy if tasks have not stopped.
- [ ] Close the loader with `close` and handle `IOException`/suppressed errors.
- [ ] Do not use `System.gc`/finalizers/JDK-internal hacks instead of close.
- [ ] Do not assume close automatically unloads classes or deletes JARs.
- [ ] Do not assume JAR deletion succeeds on every OS after close.
- [ ] For hot reload, prefer versioned JAR paths and switch traffic before retiring the old plugin.
- [ ] Monitor open file handles, active plugin tasks, and classloader retention.
- [ ] Do not use URLClassLoader as a sandbox and do not rely on legacy SecurityManager.
- [ ] If JPMS named modules are needed, use an appropriate module-aware lifecycle.
- [ ] Apply current Java APIs and fully follow the Special Note.

## 17. Official Documentation

- [Oracle Java SE 21 — URLClassLoader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLClassLoader.html): `close()` contract, opened resources, delegation, streams, and races.
- [Oracle Java SE 25 — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): evidence the API continues to be supported on newer JDKs.
- [Oracle Java SE 21 — ClassLoader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ClassLoader.html): `loadClass`, parent delegation, and resource lookup.
- [Oracle Java SE 21 — Closeable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Closeable.html): close and resources.
- [Oracle Java SE 21 — JarFile](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/jar/JarFile.html): owner and cleanup when opening JARs directly.
- [Oracle Java SE 21 — JarOutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/jar/JarOutputStream.html): building the temporary JAR in the example.
- [Oracle Java SE 21 — Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): creating temp files and deleting the JAR after close.
- [Oracle Java SE 21 — JavaCompiler](https://docs.oracle.com/en/java/javase/21/docs/api/java.compiler/javax/tools/JavaCompiler.html): compiling JAR classes in the demo.
- [Oracle Java SE 21 — ModuleLayer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ModuleLayer.html): lifecycle of JPMS named modules.

**Conclusion:** `URLClassLoader.close()` is the standard API that **releases JAR/file handles opened by the loader and prevents loading new classes/resources from that loader**. It does not delete the JAR, does not immediately unload classes, does not stop threads, and does not create a security sandbox. The safe pattern is **identify owner → stop new loads → drain active work → clean up plugin → close loader → drop references → clean up JAR when permitted**. This is knowledge still supported on modern Java, without needing obsolete tricks.
