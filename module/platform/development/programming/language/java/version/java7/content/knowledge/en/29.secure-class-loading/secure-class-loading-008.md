# Safely Testing ClassLoader Closing and Resource Changes

## 1. The Problem: When Dynamically Loading Plugins/JARs, What Does Closing a Loader Mean?

Suppose a Java application opens a plugin from **plugin.jar**. The plugin contains a class **sample.extension.Greeting** and a resource **config/version.txt**. Initially the class returns **v1**, and the resource content is also **v1**. When deploying version **v2**, we want to ensure that:

1. The old loader is closed so it stops opening further private classes/resources from the old JAR.
2. Resource read streams and JAR files opened by the loader are managed properly, avoiding file locks or file descriptor leaks.
3. The new loader can read **v2**; without confusing it with **v1** classes or resources already cached/loaded by the old loader.
4. The system does not rely on false assumptions such as “calling close destroys all objects and unloads all classes.”
5. No thread is still using the loader during replacement; the closing and version-transition workflow has a clear synchronization point.

The focus is **testing loader lifecycles and resource changes**. The best-suited API for illustration is **java.net.URLClassLoader**, because it implements **Closeable/AutoCloseable** and has a **close()** method. Do not blindly apply this closing contract to every subclass of **ClassLoader**: **ClassLoader** itself has no general close() method.

### Right Expectations and Wrong Expectations

| Event | What Can Be Expected per URLClassLoader Contract |
| --- | --- |
| Before close | Can load classes/resources from URLs managed by the loader, if they exist and access permissions are valid |
| After close | The loader can no longer load **new classes/resources defined/found by itself within its URLs** |
| After close, already-loaded classes | Existing **Class** objects and instances **remain usable**; close does not destroy them |
| After close, classes/resources provided by parent | Still accessible through delegation |
| After close, JAR/files opened by loader | **URLClassLoader.close()** attempts to close files opened by the loader; may throw **IOException** |
| Opening a new loader pointing to updated artifact | Can load the new version's classes/resources, provided the parent does not block via delegation and no external cache/file handle interferes |
| Calling close | Does **not** guarantee GC runs, does **not** force class unloading, does **not** automatically stop threads, does **not** close all resources created by plugin code itself |
| Closing while another thread is loading | The outcome of the concurrent load operation is **not guaranteed**; lifecycle must be synchronized explicitly |

Therefore, a test that merely checks **loader.close() does not throw an exception** is **insufficient**. You must verify **post-close behavior**, **resource contents before/after replacing the artifact**, **class identity**, and **release of related resources**.

## 2. The Contract of URLClassLoader.close()

A standard usage pattern:

~~~java
URL jarUrl = jarPath.toUri().toURL();

try (URLClassLoader loader = new URLClassLoader(
        new URL[] { jarUrl }, ClassLoader.getPlatformClassLoader())) {

    Class<?> plugin = loader.loadClass("sample.extension.Greeting");

    try (InputStream stream =
            loader.getResourceAsStream("config/version.txt")) {
        if (stream == null) {
            throw new FileNotFoundException("config/version.txt");
        }
        String text = new String(
                stream.readAllBytes(), StandardCharsets.UTF_8);
        System.out.println(text);
    }
} // Automatically calls loader.close() and stream.close() at the proper scope.
~~~

This is an **illustrative snippet**: it needs imports for **URL, URLClassLoader, InputStream, FileNotFoundException, StandardCharsets**; **jarPath** must be declared and I/O exceptions handled. It is not a standalone runnable program. The complete program is in section 6.

Key points:

- **try-with-resources** ensures **close()** is called for the loader when leaving scope, even if the block throws an exception. If both an inner operation and close fail, Java keeps the primary error and may add the close error to the list of **suppressed exceptions**.
- URLClassLoader's **close()** can throw **IOException**. Do not silently ignore it, as this error may indicate a file was not completely released.
- Calling close again on an already-closed loader **has no additional effect** per the API.
- While tasks are actively using the loader, close cannot be treated as an atomic cancellation safe for all threads. Stop accepting new work, wait for tasks using the plugin to finish, then close.
- The **getResourceAsStream(name)** API returns an **InputStream** or **null** if not found. Close the stream with try-with-resources even though the loader handles streams it opened directly upon closing.
- **ClassLoader.getResourceAsStream** and **URLClassLoader.getResourceAsStream** use delegating resource lookup. You cannot conclude a resource definitely came from the plugin merely because it was called via the plugin loader object.

**Stream note:** Per the URLClassLoader specification, resource streams opened **via URLClassLoader's own getResourceAsStream method** will be closed when the loader closes. However, streams, sockets, JarFiles, file watchers, or threads opened by plugin code itself do not automatically fall under the loader's ownership. Always close each resource where it was created. A **URL** obtained from getResource() and subsequently opened externally with **URL.openStream()** should likewise not be assumed to fall under the loader's tracking mechanism; manage that stream yourself.

## 3. Separating Three Concepts: Close, Reload, Unload

### Close: Closing New Access Capability of URLClassLoader

**close()** transitions the loader to a state where it no longer supplies **new classes/resources from its own URLs**, while closing opened files it manages. It **does not erase already-defined bytecode in the JVM**.

### Reload: For New Classes, a New Loader Is Normally Required

A Java class is identified by **binary name + defining class loader**, not only package/class name. If two different URLClassLoaders define **sample.extension.Greeting** themselves, the JVM treats them as **two distinct Classes** despite identical names. Thus:

~~~java
Class<?> oldClass = oldLoader.loadClass(
        "sample.extension.Greeting");
Class<?> newClass = newLoader.loadClass(
        "sample.extension.Greeting");

boolean differentIdentity = oldClass != newClass;
~~~

This is illustrative: both loaders must actually define this class themselves rather than both receiving it from a parent. **differentIdentity** is **true** under that condition. If both receive the same class loaded by a parent, the result can be **false**. A loader does not normally “redefine” the same binary name just because a JAR file on disk changed.

### Unload: Depends on ClassLoader Liveness and GC

**Class unloading** can occur only when the JVM determines the class and corresponding loader are no longer kept alive by required roots. Retaining any **Class**, instance, MethodHandle, stack frame, thread, context class loader, static cache, or other reference can keep the loader/class alive. **close() is not System.gc() and does not guarantee unloading**.

Avoid writing tests like **assert weakReference.get() == null** right after **System.gc()**: GC does not guarantee collection at a specific time. Instead, verify deterministic conditions such as:

- All tasks using the loader have finished.
- All owned streams, JarFiles, and handles are closed.
- The old loader no longer loads new private classes.
- The new loader reads the updated version.
- No obvious cache/registration retains the old loader; use profiling/heap dumps if a leak is suspected, rather than making functional tests depend on GC timing.

## 4. Designing Meaningful Test Scenarios

A practical test suite should cover the following scenarios.

| Scenario | Setup | Result to Verify |
| --- | --- | --- |
| Initial load | JAR v1 containing class Greeting and resource version.txt v1 | Class returns v1, resource returns v1 |
| Reading resource | Open stream via getResourceAsStream | Read proper UTF-8 and close stream |
| Closing loader | Use try-with-resources or explicit close | No IOException in normal test environment |
| Loading **never-loaded class** after close | JAR v1 has class Late, yet before close never called loadClass(Late) | With private resource and no duplicate class in parent, loadClass(Late) throws ClassNotFoundException |
| Finding **unused resource** after close | JAR has config/late.txt absent from parent | Cannot be found from the closed loader's URLs |
| Using **already-loaded** class after close | Retain reference to Class Greeting | Can still instantiate/invoke code of the loaded class |
| Swapping artifact then creating new loader | Close loader v1, create JAR v2 at same path, create new URLClassLoader | New class and new resource return v2 |
| Comparing class identity | Retain Class v1, get Class v2 from new loader | Two Classes differ if defined by two loaders |
| Repeated close | Call close a second time | No additional action |
| Non-existent resource | Use wrong name | getResourceAsStream returns null; test handles explicitly |
| Parent contains duplicate resource name | Both parent and child have the same resource | Parent-first may return parent's copy; do not use this result to prove reload |
| Reading JAR during update | Old stream unclosed or tasks still active | Overwriting must not be considered safe; switch versions after all old work stops |

For reliable tests, use **unique package/resource names** absent from the test application's classpath; do not use **java.lang.String** or overly common resources. Use a **temporary directory** for data, without modifying the live running classpath/JAR. Clean up data in **finally** so the test environment is not polluted.

## 5. Choosing a Parent Loader and Managing Resource Paths

### Parent Delegation Can Skew Results

In Java, a ClassLoader usually **delegates class/resource lookup to its parent first**. For example, a plugin loader points to JAR v2 yet the application loader already loaded a class with the same name from JAR v1. **loadClass** through the new loader may still receive the class defined by the parent. In that case, creating a **new URLClassLoader** is not enough to observe v2.

The demo program uses:

~~~java
new URLClassLoader(
        new URL[] { jarPath.toUri().toURL() },
        ClassLoader.getPlatformClassLoader());
~~~

**ClassLoader.getPlatformClassLoader()** serves as parent in the test. For generated plugin classes relying only on standard Java SE, this parent does not contain **sample.extension.Greeting**. Thus the test genuinely observes class definitions per plugin loader. This is a **test configuration**, not advice that all production plugins should use the platform loader: production plugins typically need to see the host's shared APIs on the application loader to implement the right interfaces.

A practical plugin design should place **the host's shared API** in a stable parent loader, and **implementations** in separate plugin loaders. Avoid creating two differently class-loaded copies of the same interface meant to be shared: doing so can trigger **ClassCastException** even though class names look identical.

### Resource Names Are Not OS File Paths

With **ClassLoader.getResourceAsStream**, use resource names **relative to the classpath/JAR root**, using **/** regardless of OS:

~~~java
loader.getResourceAsStream("config/version.txt");
~~~

Do not prepend an OS absolute path inside the JAR; names normally **do not start with /**. The **Class.getResourceAsStream** API adds package-relative rules based on the Class, differing from ClassLoader usage; pick APIs and names consistently.

Resources can reside in a directory or a JAR. Test **the primary read path** the application actually uses: **ClassLoader.getResourceAsStream**, **Class.getResourceAsStream**, **Module.getResourceAsStream**, or URL streams with their own semantics. In **named modules**, module encapsulation and open-package rules can affect resource lookup.

### Changing a Resource Does Not Automatically Refresh Loaded Classes

Two distinct operations:

- **Editing an external config file outside the JAR**: if code **reads via Files.readString each time** on an actual Path, it can see new contents without replacing the ClassLoader. If code caches contents in a field, a separate cache refresh policy is needed.
- **Editing a resource inside a JAR and expecting the old loader to read the new copy**: not a reliable reload contract. JAR connections, file handles, and class/resource lookups can cache; already-defined classes certainly do not swap bytecode themselves. Close streams/loaders, build a new versioned artifact, and create a new loader when reloading is needed.

If hot reload is needed in production, prefer **versioned** artifacts (e.g., plugin-v1.jar, plugin-v2.jar), prepare a separate new loader, run health checks, switch routing, and then close the old loader when no work remains. **Do not** overwrite a JAR actively used by multiple threads.

## 6. Complete Java 17+ Program: Closing URLClassLoader, Updating JAR, and Testing v1/v2

The example builds a JAR itself inside a temporary directory. It creates two classes:

- **sample.extension.Greeting** with a **version()** method returning string v1 or v2.
- **sample.extension.Late**: packaged yet **not loaded before closing the loader**.

The JAR also contains **config/version.txt** and **config/late.txt**. The program tests reading **class + resource before close**, inability to load new members **after close**, the old class remaining usable, and the new loader reading **v2**. The demo uses the JDK's **JavaCompiler**, so it must be run with a **full JDK 17+** (not just a runtime missing the compiler module). All temporary files are cleaned up in **finally**.

Save the code below into **LoaderLifecycleDemo.java**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Comparator;
import java.util.stream.Stream;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public class LoaderLifecycleDemo {
    private static final String NAME = "sample.extension.Greeting";
    private static final String RESOURCE = "config/version.txt";

    private static void add(JarOutputStream out, String name, byte[] bytes)
            throws IOException {
        out.putNextEntry(new JarEntry(name));
        out.write(bytes);
        out.closeEntry();
    }

    private static void buildJar(Path root, Path jar, String version)
            throws IOException {
        Path sourceDir = root.resolve("src/sample/extension");
        Path classes = root.resolve("classes");
        Files.createDirectories(sourceDir);
        Files.createDirectories(classes);

        Path greeting = sourceDir.resolve("Greeting.java");
        Path late = sourceDir.resolve("Late.java");
        Files.writeString(greeting,
                "package sample.extension; public class Greeting { "
                + "public String version() { return \"" + version + "\"; } }",
                StandardCharsets.UTF_8);
        Files.writeString(late,
                "package sample.extension; public class Late { }",
                StandardCharsets.UTF_8);

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Requires a JDK with javac");
        }
        int exit = compiler.run(null, null, null,
                "-encoding", "UTF-8",
                "-d", classes.toString(),
                greeting.toString(), late.toString());
        if (exit != 0) {
            throw new IllegalStateException("Compile failed: " + exit);
        }

        try (JarOutputStream out = new JarOutputStream(
                Files.newOutputStream(jar,
                        StandardOpenOption.CREATE,
                        StandardOpenOption.TRUNCATE_EXISTING))) {
            add(out, "sample/extension/Greeting.class",
                    Files.readAllBytes(
                            classes.resolve("sample/extension/Greeting.class")));
            add(out, "sample/extension/Late.class",
                    Files.readAllBytes(
                            classes.resolve("sample/extension/Late.class")));
            add(out, RESOURCE, version.getBytes(StandardCharsets.UTF_8));
            add(out, "config/late.txt",
                    "not-loaded".getBytes(StandardCharsets.UTF_8));
        }
    }

    private static String readResource(URLClassLoader loader)
            throws IOException {
        try (InputStream in = loader.getResourceAsStream(RESOURCE)) {
            if (in == null) {
                throw new IOException("Missing resource " + RESOURCE);
            }
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    private static String invokeVersion(Class<?> greeting)
            throws ReflectiveOperationException {
        Object instance = greeting.getDeclaredConstructor().newInstance();
        return (String) greeting.getMethod("version").invoke(instance);
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("loader-lifecycle-");
        try {
            Path jar = root.resolve("plugin.jar");
            buildJar(root, jar, "v1");
            URL location = jar.toUri().toURL();
            Class<?> oldClass;
            URLClassLoader first = new URLClassLoader(
                    new URL[] { location }, ClassLoader.getPlatformClassLoader());
            try (first) {
                oldClass = first.loadClass(NAME);
                System.out.println("firstClass=" + invokeVersion(oldClass));
                System.out.println("firstResource=" + readResource(first));
            }

            try {
                first.loadClass("sample.extension.Late");
                throw new AssertionError("Closed loader loaded a new class");
            } catch (ClassNotFoundException expected) {
                System.out.println("afterCloseNewClass=unavailable");
            }
            System.out.println("afterCloseNewResource="
                    + (first.getResource("config/late.txt") == null
                        ? "unavailable" : "still-visible"));
            System.out.println("oldClassAfterClose=" + invokeVersion(oldClass));

            buildJar(root, jar, "v2");
            try (URLClassLoader second = new URLClassLoader(
                    new URL[] { location }, ClassLoader.getPlatformClassLoader())) {
                Class<?> newClass = second.loadClass(NAME);
                System.out.println("newClass=" + invokeVersion(newClass));
                System.out.println("newResource=" + readResource(second));
                System.out.println("differentClassIdentity="
                        + (oldClass != newClass));
            }
        } finally {
            try (Stream<Path> stream = Files.walk(root)) {
                stream.sorted(Comparator.reverseOrder()).forEach(p -> {
                    try {
                        Files.deleteIfExists(p);
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                });
            }
        }
    }
}
~~~

Compile and run using a terminal with **JDK 17+**:

~~~bash
javac LoaderLifecycleDemo.java
java LoaderLifecycleDemo
~~~

Expected output (compiled/run and verified with JDK 24 on Windows):

~~~text
firstClass=v1
firstResource=v1
afterCloseNewClass=unavailable
afterCloseNewResource=unavailable
oldClassAfterClose=v1
newClass=v2
newResource=v2
differentClassIdentity=true
~~~

**Why is each line meaningful?**

1. **firstClass/firstResource=v1**: the first loader locates the exact class and resource packaged in JAR v1. The resource stream is closed immediately after reading.
2. **afterCloseNewClass=unavailable**: class **Late** is in the JAR yet was not loaded before close. After close, the first loader cannot fetch the new class from the JAR. The parent here does not contain Late.
3. **afterCloseNewResource=unavailable**: name **config/late.txt** resides only in JAR v1 and was not fetched before close. After close, **getResource** returns null in this test environment.
4. **oldClassAfterClose=v1**: retaining the loaded Class still allows instantiating and calling v1 code; **close does not immediately unload** classes.
5. **newClass/newResource=v2**: after closing the first loader and writing JAR v2, the second loader reads the new version.
6. **differentClassIdentity=true**: two separate loaders defined two classes with the same name **sample.extension.Greeting**, so their runtime identities differ.
7. The **finally** block uses **Files.walk** in reverse order to delete child files before parent directories. Any cleanup failure is propagated via **UncheckedIOException**, rather than silently reporting test success.

**Demo scope:** the example overwrites **the same plugin.jar path** in a sequential test environment after closing loader v1, which is not a hot-reload release strategy for production. In real systems, use **a new JAR with a new name/version**, without modifying a JAR currently in use. The demo also intentionally retains the **oldClass** reference to prove close **is not unload**; in a GC-eligibility test, all strong references must be dropped before discussing class unloading.

### Verifying Beyond Stdout

To turn the example into an integration test, replace some **System.out.println** calls with assertions:

~~~java
// Illustrative fragment, using first/second variables from the example.
if (!"v1".equals(readResource(first))) {
    throw new AssertionError("Wrong v1 resource");
}
~~~

However, place the assertion **before first is closed**. **Do not copy this snippet after close** because it would attempt to read the resource again from a closed loader. In the complete program, the stdout lines and identity comparisons illustrate the exact verification points.

**JUnit 5** can be used for real integration tests: **@TempDir** to create temporary directories; **assertThrows(ClassNotFoundException.class, ...)** for an unloaded class after close; **assertEquals("v2", ...)** after creating the new loader; **assertNotSame(oldClass, newClass)** when the parent does not define that class. Ensure tests only assert guaranteed behaviors, without demanding GC/unloading within fixed times.

## 7. Safe Procedure for Changing Resources or Plugins

In an application serving user requests, **closing the loader immediately when a new JAR arrives** easily causes race conditions. A safer sequence:

~~~text
Receive plugin-v2.jar (a new, immutable artifact)
        |
        v
Verify path, metadata, checksum/signature per policy
        |
        v
Create new URLClassLoader, load v2 classes and resources
        |
        v
Run health checks, verify API/compatibility
        |
        v
Route new work to plugin v2
        |
        v
Wait for in-flight work using plugin v1 to finish
        |
        v
Stop threads, schedulers, streams, file watchers belonging to v1
        |
        v
Clear registrations/caches/TCCL referencing v1
        |
        v
Close loader v1 and check close errors
        |
        v
Allow cleaning up old artifact once nobody uses it
~~~

Important conditions:

- **Manage ownership**: whichever component creates **URLClassLoader** is normally responsible for closing it. Do not let a small request close a loader shared by multiple other requests.
- **Use versioned artifacts**: separate paths per version avoid overwriting open files and support rollback.
- **Block new loads through the old loader** before closing. **close()** is not guaranteed safe while another thread is loading; a management-side state-transition/synchronization point is required.
- **Leave no threads/plugin tasks behind**: a thread with **contextClassLoader** pointing to the old loader, or a singleton/cache holding a plugin instance, can keep the loader ineligible for GC.
- **Do not modify a JAR file currently being read**. On Windows it may be locked; on other OSes overwriting can lead to unpredictable behavior. Do not build correctness on a specific OS quirk.
- **If close throws IOException**, log appropriate details and decide a cleanup failure policy; do not assume all files were released.
- **Data needing migration between v1/v2** should use DTO/API classes defined by the shared parent loader; do not cast instances of a same-named v1 class directly to v2's class.

### Testing Multi-Threaded Hot Swap

A separate integration test should run **multiple tasks using loader v1**, prepare v2, and verify that:

1. Running v1 tasks finish or are stopped per the defined protocol.
2. New work after the switch point always routes through v2.
3. No thread is calling **loadClass** on loader v1 while the management thread calls close.
4. Requests do not receive a mix of v1 classes and v2 resources.
5. No resource streams/schedulers/watch services belonging to v1 remain after shutdown.
6. Restarting or rolling back to a separate artifact runs on a brand-new loader, without “reopening” a closed loader.

For **Thread Context ClassLoader (TCCL)**, plugin-executing code may temporarily set TCCL to locate services/resources. You must **restore the old TCCL in finally**, especially when running on a thread pool. Do not leave worker threads' TCCL set permanently to a plugin loader expecting close to clear the reference automatically.

## 8. Limitations Easily Overlooked When Testing Files and Resources

### Opened Streams Do Not Automatically Turn into New Content

Example:

~~~java
try (InputStream in = loader.getResourceAsStream(
        "config/version.txt")) {
    if (in == null) {
        throw new IOException("Resource not found");
    }
    byte[] snapshot = in.readAllBytes();
}
~~~

This snippet is only illustrative inside a method declaring/handling **IOException**, with **loader** still open. **snapshot** is the byte data read at that point in time. If the file on disk changes afterward, the old byte array **does not update automatically**. If a library caches the parsed copy of the resource, a separate invalidation mechanism is needed; a new URLClassLoader does not clear all application caches.

**Resource paths** can be shadowed by a parent or another classpath entry; resource name alone is insufficient to prove which JAR it came from. When diagnosing, while the loader is still open you can log:

~~~java
URL resourceUrl = loader.getResource("config/version.txt");
System.out.println(resourceUrl);
~~~

This is an illustrative snippet; the obtained URL helps inspect the source location, yet is no promise that after the loader closes, **URL.openStream()** will still read the old data. A URL may open a new connection or undergo different caching and lifetimes. Do not use post-close URL reading in place of testing the **loader.getResource...** contract.

### File Locking on Windows and Unix

While a JAR is held open by **JarFile/URLClassLoader**, **overwrite/delete/rename** operations can be restricted on Windows due to held file handles. On Unix, deleting a path does not necessarily close an open file descriptor, so “successful deletion” does not prove no leak exists. Verify via **ownership + close + task state**, not solely by `Files.delete` results.

### JarURLConnection and Caching

**URLConnection** has a **useCaches** policy and JAR URL connections can maintain separate caches. If the application opens resource URLs via APIs outside the loader's lifecycle, it can pin the JAR file or stale content. Closing **URLClassLoader** does not replace managing all externally created connections/streams. For systems requiring frequent hot swaps, test opening and closing resources using exact production APIs and avoid treating an implementation-specific cache as a portable contract.

### Missing Resource and I/O Error Do Not Mean the Same Thing

- **getResourceAsStream** returns **null** when a resource cannot be found (which can also result from module visibility rules), rather than creating an empty file.
- While **reading an opened InputStream**, I/O can fail; distinguish **resource absent** from **read failure**.
- **close()** can throw IOException; do not equate with ClassNotFoundException.
- **ClassNotFoundException** when trying to load an absent class after close is testable in an isolated test, yet if the parent has a class with the same name, **loadClass** can still return the parent class.
- **NoClassDefFoundError** can also arise because a dependency needed for resolution/initialization is no longer available; do not use it as a generic signal that close succeeded.

## 9. Do Not Confuse ClassLoader with a Security Boundary

ClassLoader **separates class namespaces and resource lookup**, yet **is not a security sandbox** for untrusted Java code. Closing a loader also does not “revoke” execution capabilities of already-running instances or stop plugin code from opening files/sockets via APIs permitted by the application.

For third-party plugins or resources from external sources:

- Accept artifacts only from **trusted sources**, checking checksums/signatures per deployment model.
- Validate input paths, **symlinks**, traversal, directory write permissions, and artifact changes during inspection; use immutable versioned structures.
- Use clear API/module boundaries, preferring to expose only necessary contracts.
- Do not expect ClassLoader or legacy **SecurityManager** to protect the process from malicious bytecode; SecurityManager has been removed from newer JDKs and is unsuitable as a sandbox foundation.
- If untrusted code must be run, use **process/container isolation**, OS privilege systems, resource limits, and explicit communication protocols.

Loader lifecycle tests verify **resource management and versioning**; they **do not prove a plugin is safe to run** merely because classes/resources loaded properly and the loader closed cleanly.

## 10. Failure, Cause, and Remediation Matrix

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| Still able to call v1 code after close | Loaded class and instance remain alive | Normal behavior; do not treat close as unload |
| Still finding a class/resource after close | Parent delegation or previously loaded class | Check defining loader and whether resource/class exists in parent |
| Still seeing v1 after JAR update | Using old loader, parent shadowing, app cache, or connection cache | Create new loader, use versioned artifacts, test class identity |
| Cannot overwrite/delete JAR on Windows | Stream, JarFile, loader, or URLConnection still holds file | Close all resources and use versioned JARs |
| Reloading v2 causes ClassCastException casting to v1 type | Same name defined by two different loaders | Communicate via shared parent interface/DTO; do not cast v1 to v2 |
| getResourceAsStream returns null | Wrong name, missing resource, parent/module visibility, or loader closed | Check path with `/`, close/open proper loader, log resource URL while open |
| IOException on close | Error closing files/streams managed by loader | Log and report lifecycle error, do not ignore |
| Plugin threads/counters still active after close | Threads/schedulers/instances still pin loader | Shut down tasks, TCCL, and caches before close |
| Unload test fails intermittently | Relies on System.gc and timing | Use heap profiler/WeakReference for observation, not instant GC assertions |
| Resource v2 loads yet class remains v1 | Resource re-read, old class already loaded, or parent supplies class | Test which loader defined the class; use new loader and versioned JAR |
| One thread loading class while another closes | Missing shutdown protocol and synchronization | Stop new tasks, wait for in-flight loads to finish, then close |
| Temp files left behind after test | Missing finally/stream close or wrong cleanup order | Clean files in finally, close streams, delete children before parents |

## 11. Practical Application Checklist

**Before running tests:**

1. Confirm the loader type has **close()** and clear ownership; do not assume ClassLoader in general is closeable.
2. Pick unique class/resource names to eliminate parent shadowing, or explicitly verify the defining loader's identity.
3. Prepare fixed v1/v2 artifacts and independent temporary paths without modifying production JARs.
4. Establish a standard charset (UTF-8), resource paths using **/**, and clear assertions.

**During tests:**

1. Open loader v1, load a class, read a resource with a properly closed stream.
2. Capture Class and v1 values, then close loader v1.
3. Test that **never-loaded/searched** classes/resources are no longer provided by the old loader; simultaneously confirm already-loaded classes still work.
4. Create artifact v2 and a **new loader**, verify v2 class + resource contents and **Class identity**.
5. Verify all threads/streams/file handles are closed, even when tests throw exceptions.
6. Clean up temporary directories in finally; for Windows-specific tests, observe that files are no longer locked after shutdown.

**In production:**

1. Use **versioned immutable artifacts**, shifting traffic after health checks.
2. Stop new work to v1, wait for old work to finish before closing the loader.
3. Release streams, schedulers, threads, TCCL, caches, and references of the old plugin.
4. Do not conclude class unloading succeeded from **close** or an isolated GC call.
5. If config needs continuous reloading, choose a dedicated cache/refresh strategy instead of expecting the classpath to self-update.
6. Log **plugin version + loader identity + resource origin** to investigate version mix-ups.

### Self-Check Questions

1. **Does `URLClassLoader.close()` delete all loaded classes?** No. Already-loaded classes remain usable while referenced.
2. **Why test an unloaded Late class after close?** To verify the loader cannot load new classes from its JAR; testing only already-loaded classes does not prove this.
3. **Why can a new loader return a different Class even with the same binary name?** JVM class identity depends on the defining loader as well.
4. **Can `getResourceAsStream("config/version.txt")` still return from the parent after close?** Yes, if the parent provides that resource; tests must isolate sources.
5. **Does successful JAR deletion prove no file handle leaks?** No, especially on OSes that allow unlinking while descriptors remain open.
6. **If a JAR is modified while the loader is still running, is the reload result guaranteed?** No. Use new artifacts and a version-transition workflow.
7. **Does close automatically stop plugin threads?** No. They must be stopped and cleaned up per lifecycle.
8. **Should tests force `System.gc()` to make oldClass disappear immediately?** No. Class unloading has no guaranteed deadline.
9. **In the module system, why might a resource not be found even though the file exists?** Because of named-module visibility/encapsulation rules and resource lookup mechanics.
10. **Is ClassLoader enough to sandbox untrusted code?** No. Process/container isolation and proper security policies are required.

**Remember:** To safely test loader closing and resource changes, verify **v1 before close → restricted new loads after close → v2 via new loader**, while clearly distinguishing **close, reload, and class unloading**. Combine try-with-resources, accurate resource names, controlled parent delegation, versioned artifacts, and a race-free shutdown workflow.

**Still-current references:**

- [Oracle Java SE 25 — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): `close()`, `getResourceAsStream()`, behavior with open JARs/files.
- [Oracle Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): parent delegation, `loadClass`, and resource lookup.
- [Oracle Java SE 25 — JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): compiling sources in JDK examples.
- [Oracle Java SE 25 — JarOutputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/jar/JarOutputStream.html): building JARs in tests.
