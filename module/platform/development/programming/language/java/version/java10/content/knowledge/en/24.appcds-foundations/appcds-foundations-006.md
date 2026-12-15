# Scope of Classes and Class Loaders According to Active JDK Capabilities — AppCDS (Java 10+)

## 1. Core Problem

When a Java application starts up, the JVM must load many classes: core Java SE classes, application classes, libraries in JARs, modules, and sometimes plugin classes defined by a `custom ClassLoader`. **Class Data Sharing (CDS)** and **Application Class-Data Sharing (AppCDS)** allow pre-preparing metadata of certain classes in a **shared archive**, reducing startup costs and potentially saving memory when multiple JVMs share those data pages.

However, a frequent misconception is: "Enabling AppCDS means every class, including classes loaded by custom loaders, gets loaded from the archive." **Incorrect.** Supported scope depends on the **active JDK**, archive creation method, JAR/module source, class loader kind, class identity relationships, and compatibility conditions upon rerun.

In **Java 10**, JEP 310 added AppCDS to extend CDS to application classes on the class path. Subsequent JDK generations added module path support, dynamic archives, and new optimizations. Therefore, this lesson explains the Java 10 foundation while focusing on **rules still applicable on modern JDKs**, without recommending obsolete Java 10 runtimes or configuration flags for new applications.

After this lesson, you can:

1. Distinguish default CDS from AppCDS for application classes.
2. Identify bootstrap, platform, system/application, and custom class loaders.
3. Explain why the **defining loader** is part of a class's identity.
4. Understand archive boundaries across class path, module path, JARs, and dynamically generated classes.
5. Distinguish static archives from dynamic archives introduced in JDK 13.
6. Use `-Xlog:class+load=info` and `-Xlog:cds=info` to verify whether a class actually came from the archive.
7. Write a runnable Java 10 experiment, create a dynamic archive on a supporting JDK, and verify custom loaders can experience **different hits/misses**.
8. Choose a CDS/AppCDS or AOT cache strategy based on the actual JDK version, rather than copying legacy commands.

## 2. CDS, AppCDS, and Expected Effectiveness

CDS stores part of class data in a HotSpot-optimized form inside an **archive**. When a compatible JVM starts, the archive can be memory-mapped. Instead of preparing all class metadata from scratch, the JVM can leverage the pre-saved portion.

AppCDS (Application Class-Data Sharing) extends this mechanism to **application and library classes**, especially from JARs used during execution.

**Achievable benefits:**

- Shorter startup time for class-loading-heavy workloads.
- Sharing part of metadata across multiple JVM processes on the same host.
- Reduced class loading/parsing overhead in suitable environments.
- Supporting containers or services with fast startup requirements.

**Do not infer:**

- The archive holds the entire heap or mutable application objects.
- CDS guarantees every application speeds up by the same percentage.
- A class inside a JAR is automatically archived merely because the JAR is on the class path.
- An archive can be moved from one JDK build to another without checking.
- CDS replaces dependency management, bytecode verification, JPMS access, or security updates.

Since JDK 12, a default CDS archive is packaged in many JDK distributions and typically takes effect by default unless disabled. **A default CDS archive does not mean an AppCDS archive already exists for your own application.**

## 3. Class Loaders in Java 10+ and Common Scopes

A class loader is responsible for finding or defining classes. Java has built-in loaders and allows creating custom loaders.

| Loader | Typical Role | How to Identify | Relation to CDS/AppCDS |
| --- | --- | --- | --- |
| **Bootstrap** | Core JVM classes and certain Java SE classes | `String.class.getClassLoader() == null` on HotSpot | Many core classes are targets of basic CDS optimization |
| **Platform** | JDK modules/classes defined by the platform loader | `ClassLoader.getPlatformClassLoader()` | Eligible for archive usage with qualifying classes |
| **System/Application** | Normal application classes from class path/module path | `ClassLoader.getSystemClassLoader()` | Typical AppCDS case |
| **Custom** | Plugins, frameworks, child class loaders, custom loaders | Subclass instances of `ClassLoader` like `URLClassLoader` | Supported in suitable JDKs, **not guaranteed in all cases** |

Notes:

- Bootstrap loader is represented as `null` in many `Class.getClassLoader()` calls; that does not mean the class was loaded without a loader.
- Not all JDK modules belong to the platform loader. Some classes are defined by the bootstrap loader.
- The system loader is typically the built-in application loader; the JVM has a mechanism allowing custom system loaders, so do not rely on a hardcoded implementation class name.
- A custom loader can **delegate** to its parent. A loader requested to load a class is not necessarily the loader that ultimately **defines** that class.
- Do not alter the class loader hierarchy solely to force a class to "use CDS"; changing loaders also affects visibility, class identity, dependency resolution, and isolation.

### Example identifying loaders

```java
ClassLoader system = ClassLoader.getSystemClassLoader();
ClassLoader platform = ClassLoader.getPlatformClassLoader();

System.out.println(String.class.getClassLoader() == null);
System.out.println(system.getParent() == platform);
```

In a typical built-in application loader environment on HotSpot, both expressions may return `true`. If an app uses a custom system loader, verify against the actual runtime.

## 4. Defining Loader, Initiating Loader, and Thread Context ClassLoader

Three distinct concepts exist:

- **Defining loader** is the loader that actually defines `Class<?>`. You typically obtain it via `SomeType.class.getClassLoader()`.
- **Initiating loader** initiates a class load request; it may use delegation and receive the result from a parent loader.
- **Thread Context ClassLoader (TCCL)** is the value of `Thread.currentThread().getContextClassLoader()`. Frameworks may use it for service discovery or plugin lookup.

Changing the TCCL **does not** cause an already loaded class to be redefined:

```java
Thread thread = Thread.currentThread();
ClassLoader oldContext = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(customLoader);
    // Thread now has the custom context loader.
    // Defining loaders of existing Class<?> objects do not change.
} finally {
    thread.setContextClassLoader(oldContext);
}
```

This is an illustrative snippet requiring the `customLoader` variable. Do not treat TCCL as a flag turning CDS on or off. If a class was defined by the bootstrap loader or application loader, switching context loaders does not turn it into a custom loader class.

### Parent delegation affects how logs are read

For instance, a custom `URLClassLoader` has the system loader as its parent. When asked to load `demo.SomeClass`, the parent may locate and define it first; the custom loader is not the defining loader even though you called `custom.loadClass(...)`. Hence checking `clazz.getClassLoader()` matters more than looking only at the loader object that initiated the call.

## 5. Same Class Name With Different Defining Loaders Remains Different Classes

Java distinguishes classes not only by **binary name** but also by the loader that defined them.

```java
// Assuming first/second are two independent custom loaders:
Class<?> a = Class.forName("plugin.PluginGreeting", true, first);
Class<?> b = Class.forName("plugin.PluginGreeting", true, second);

System.out.println(a.getName().equals(b.getName())); // true
System.out.println(a == b);                          // false
```

Code requires actual loader variables and plugin JAR; Section 12 has the complete runnable version.

**Why does this matter for AppCDS?**

1. An archive entry must not merge two classes with different loaders into the same type just to raise cache hits.
2. Loader constraints, bytecode validity, package, and module access must be preserved.
3. If a plugin reloads via a new loader, a new class identity arises even if the binary name is unchanged.
4. Two same-named classes from two loaders cannot be cast to one another; managing shared APIs across plugins must be designed properly.
5. Archive hit/miss must be evaluated per **specific load**, not merely by class name.

When hearing "AppCDS supports custom loaders," understand it as **there are class-loading paths from custom loaders optimized by HotSpot**, not that all custom loaders are guaranteed identical treatment.

## 6. Scope Across JDK Generations — Do Not Misapply History

### Java 10: JEP 310 — Application Class-Data Sharing

Java 10 extended CDS to application classes, particularly classes loaded from the **application class path**. This was the foundational milestone introducing AppCDS. However, JDK 10 tool documentation at the time stated that **application classes from the module path were not supported by AppCDS**.

That was a **JDK 10 limitation**, not a conclusion for modern JDKs.

Certain feature-enable flags and commercial conditions in JDK 10 are **historical** information and should not be copied into modern configurations. On currently supported JDKs, consult that release's `java` documentation.

### Later JDKs: expanding class sources

On modern JDKs, class sources eligible for CDS/AppCDS support include:

- Base classes and the JDK runtime image.
- Application/libraries from **JARs on the class path**.
- Classes/modules in **modular JARs on the module path** under relevant conditions.
- Certain classes loaded by **custom class loaders** under appropriate constraints.

This is the **potentially eligible set**, not a list of all classes guaranteed to be in the archive.

### JDK 13: Dynamic CDS Archives — JEP 350

JDK 13 added a mechanism to **write a dynamic archive on application exit**, reducing manual class-list collection:

```bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar demo.ScopeDemo plugin.jar
```

The example runs only once the JARs are built and the JDK supports the option. This command **does not exist in JDK 10**.

Dynamic archives improve ergonomics and better support applications with custom loaders, yet there is still no rule that "every class loaded in a trial run will be archived."

### JDK 24 and beyond: AOT cache

JDK 24 introduced the **Ahead-of-Time (AOT) Cache** via JEP 483. Newer JDK releases continue advancing pre-runtime optimizations, including class loading/linking and storing other forms of information. This is a **broader** direction than traditional class metadata sharing.

JDK 25 and JDK 27 documentation still describe CDS/AppCDS. For systems running JDK 24+, evaluate the AOT cache direction supported by the JDK/framework, rather than assuming a 2018 AppCDS workflow is optimal in every case.

Do not mix AOT cache creation commands and traditional CDS commands from two different generations without understanding compatibility.

## 7. Scope Table: Which Classes Have a Chance to Be Archived?

| Class and Loading Source | Loader | AppCDS Possibility | What to Check |
| --- | --- | --- | --- |
| Core JDK classes like `String` | Bootstrap | CDS base archive typically involved | Do not assume every JDK class is in the archive |
| Certain platform modules | Bootstrap/Platform | Can be archived if eligible | Module and defining loader |
| Main class in JAR | Built-in application | Common case | Class path matches training run |
| Dependency from class-path JAR | Built-in application | Can archive used class subset | Whole JAR is not archived if unloaded |
| App module in modular JAR | JPMS-managed loader | Supported in newer JDKs | Consistent module path and flags |
| Class from unpacked `.class` directory | Application | Not a default archiving source per CDS tools | Use JARs for experiments |
| Plugin class in JAR | Custom `URLClassLoader` | **Possible**, not guaranteed | Check logs per class/loader on target JDK |
| Same FQN across two custom loaders | Two custom loaders | May have different hit/miss outcomes | Class identity must remain intact |
| Classes generated via runtime bytecode | Specialized loader/framework | Not generally guaranteed support | Analyze generated/hidden/proxy classes |
| Array classes written directly as class names in static class list | JVM-created | Cannot be treated as ordinary class list entries | Special rules apply to array classes |

**Distinguish source and result:** "Class loaded from JAR" does not mean "class was archived." "Custom loader supported by JDK" does not mean "every custom loader instance hits the same archive entry."

## 8. Class Path, Module Path, and JARs: Conditions for Archive Reuse

In modern JDK `java` documentation, notable conditions include:

- CDS archiving of application class paths is tied to **JARs**; do not build tests relying on non-empty directories containing loose `.class` files.
- Class path and module path have restrictions on **non-empty directories**.
- Module path supports **modular JARs**; do not assume exploded modules qualify like JARs.
- Class path at archive creation time must match or be a **prefix** of the runtime class path under documented rules; arbitrarily changing entry order can prevent archive use.
- JARs modified after archive creation time can render the archive unusable.
- Module graph options like `--module-path`, `--module`, `--add-modules` must match across runs when required.
- Options like `--patch-module`, `--upgrade-module-path`, and `--limit-modules` are incompatible with CDS per modern JDK documentation.

This **does not mean** the normal JVM cannot run classes from a directory. It only describes **archive optimization conditions**. Applications still run properly when CDS is skipped; it is a performance issue and must not alter class loading semantics.

### Archived class set does not equal the entire library

An application may carry JARs containing thousands of classes yet load only a fraction during startup/training. Creating an archive with a representative workload makes the class set more useful. Archiving unused classes consumes archive space without assured improvement.

### Specific JDK build is part of the constraint

Archives depend on the build/runtime and internal JVM mechanisms. When changing JDK, applying patch updates, switching images, or changing JARs/configs, check and **regenerate the archive**. Do not package an archive as a portable artifact completely decoupled from the JDK.

## 9. Dynamic Archive and Two Layers

In modern traditional CDS mechanics, think of it as:

```text
JDK/HotSpot
  └── Base/default shared archive
        └── Top/dynamic application archive
              ├── Eligible application classes
              ├── Eligible library classes
              └── Eligible custom-loader classes (conditional)
```

The JVM can use a static/base archive and a top/dynamic archive, with the option:

```text
-XX:SharedArchiveFile=<static_archive>:<dynamic_archive>
```

**On Windows**, the separator between two archives is a **semicolon** (`;`), not a colon. Where the dynamic archive already records its link to an appropriate base archive, you can supply only the top archive path and let the JVM locate the base.

```bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar demo.ScopeDemo plugin.jar
```

**Note:** The names "static/dynamic" describe how the archive is created, not a guarantee that the archive holds "all static/dynamic classes." Depending on mode, class coverage and optimization level still differ.

If an archive is incompatible, the JVM can fall back to normal loading under permissive configurations. Do not use `-Xshare:on` in production just to "force speed," as that mode can prevent the process from starting.

## 10. Custom Loaders and Archive Hit Conditions

On modern JDKs, AppCDS can support certain classes loaded by **custom class loaders**. Oracle and dev.java documentation describe this capability, yet boundaries must be understood:

- The archive must not alter a class's **defining loader**.
- Classes may be ineligible if bytecode is generated/transformed at runtime.
- Duplicate binary names across multiple loaders may be handled differently to preserve class identity.
- Classes not loaded during the training run generally cannot be expected to appear in that application archive.
- Differences in class path, plugin JARs, module graph, JVM agents, or VM options can prevent using the archived form.
- Custom loader support depth can vary across JDK versions and archive creation methods.

**Experimental example:** With two independent `URLClassLoader`s reading the same plugin JAR on a modern JDK, logs showed one load of `plugin.PluginGreeting` from `shared objects file (top)` and another load from `plugin.jar` itself. That aligns completely with keeping two `Class<?>` objects with distinct identities.

The accurate conclusion is **custom loaders can benefit, but each scenario requires verification**, neither "custom loaders are never supported" nor "custom loaders are always supported."

## 11. Designing a Reproducible Experiment

We need two JARs:

1. `app.jar` containing `demo.ScopeDemo`, loaded by the system/application loader via `-cp`.
2. `plugin.jar` containing `plugin.PluginGreeting`. The plugin JAR **is not on `-cp`**; `main` receives its path and constructs custom `URLClassLoader`s itself.

The program:

- Checks `String`'s bootstrap loader.
- Checks the main class defined by the system loader.
- Creates two `URLClassLoader`s with **parent set to the platform loader** so the plugin class is defined independently.
- Loads the same binary name in both loaders and compares identity.
- Changes TCCL and restores it, proving the defining loader does not change.
- Runs normally, creates a dynamic archive on JDK 13+, then uses logs to observe archive hits.

This is an experiment demonstrating VM mechanics, **not a mandatory plugin architecture template** for every application.

## 12. Complete Program — Java 10-Compatible Code

Create the file **`src/demo/ScopeDemo.java`**:

```java
package demo;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class ScopeDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected one plugin JAR path");
        }
        Path pluginJar = Paths.get(args[0]).toAbsolutePath();
        ClassLoader system = ClassLoader.getSystemClassLoader();
        ClassLoader platform = ClassLoader.getPlatformClassLoader();

        System.out.println("bootstrapStringLoaderNull=" +
                (String.class.getClassLoader() == null));
        System.out.println("mainDefinedBySystem=" +
                (ScopeDemo.class.getClassLoader() == system));
        System.out.println("systemParentIsPlatform=" +
                (system.getParent() == platform));

        URL url = pluginJar.toUri().toURL();
        try (URLClassLoader first = new URLClassLoader(new URL[] { url }, platform);
             URLClassLoader second = new URLClassLoader(new URL[] { url }, platform)) {
            Class<?> a = Class.forName("plugin.PluginGreeting", true, first);
            Class<?> b = Class.forName("plugin.PluginGreeting", true, second);
            System.out.println("pluginDefinedByFirst=" +
                    (a.getClassLoader() == first));
            System.out.println("pluginDefinedBySecond=" +
                    (b.getClassLoader() == second));
            System.out.println("sameBinaryName=" + a.getName().equals(b.getName()));
            System.out.println("sameClassObject=" + (a == b));
            System.out.println("pluginGreeting=" + a.getMethod("greeting").invoke(null));

            Thread thread = Thread.currentThread();
            ClassLoader oldContext = thread.getContextClassLoader();
            try {
                thread.setContextClassLoader(first);
                System.out.println("contextUsesFirst=" +
                        (thread.getContextClassLoader() == first));
                System.out.println("mainDefiningLoaderUnchanged=" +
                        (ScopeDemo.class.getClassLoader() == system));
            } finally {
                thread.setContextClassLoader(oldContext);
            }
        }
        System.out.println("done=true");
    }
}
```

Create the file **`src/plugin/PluginGreeting.java`**:

```java
package plugin;

public final class PluginGreeting {
    public static String greeting() {
        return "Hello from custom loader";
    }
}
```

In the experiment root directory, prepare two writable output directories `appclasses` and `pluginclasses`, then compile and package:

```bash
javac --release 10 -d appclasses src/demo/ScopeDemo.java
javac --release 10 -d pluginclasses src/plugin/PluginGreeting.java

jar --create --file app.jar -C appclasses .
jar --create --file plugin.jar -C pluginclasses .

java -cp app.jar demo.ScopeDemo plugin.jar
```

- `javac --release 10` confirms **Java 10 source/API target**.
- `jar --create` is JAR tool syntax supported by modern JDKs.
- The runtime JDK may be newer; `--release 10` **does not turn** the running JVM into JDK 10.
- `-cp app.jar` holds only the main class; `plugin.jar` is an **application argument** for the custom loaders.

**Verified baseline run stdout:**

```text
bootstrapStringLoaderNull=true
mainDefinedBySystem=true
systemParentIsPlatform=true
pluginDefinedByFirst=true
pluginDefinedBySecond=true
sameBinaryName=true
sameClassObject=false
pluginGreeting=Hello from custom loader
contextUsesFirst=true
mainDefiningLoaderUnchanged=true
done=true
```

How to read this:

1. `String.class.getClassLoader()==null` reflects the bootstrap loader representation in the tested HotSpot.
2. The main class belongs to the system loader under normal `-cp` execution.
3. The parent of the system loader is the platform loader in the tested environment.
4. The plugin class is defined by **two separate loaders**, because `plugin.jar` is not on the system class path.
5. Both have identical binary names yet are two different `Class` objects, preserving loader semantics.
6. Changing TCCL only modifies the thread's context, not main's defining loader.
7. Both loaders are closed upon exiting `try-with-resources`.

If the JVM's system class loader is replaced with a custom one, some loader/parent values may differ. Do not treat baseline details as invariants for every custom-configured JVM.

## 13. Creating a Dynamic CDS Archive and Reading Logs on JDK 13+

The following commands **are not Java 10 features**: Dynamic CDS Archives were introduced in JDK 13. They work on modern JDKs when supported by the VM and environment.

**Step 1: create the archive from a run**

```bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar demo.ScopeDemo plugin.jar
```

After the program finishes running, the JVM can write `app.jsa` containing eligible classes loaded during that run.

**Step 2: re-run with the archive and class loading logs**

```bash
java -XX:SharedArchiveFile=app.jsa -Xlog:class+load=info -cp app.jar demo.ScopeDemo plugin.jar
```

**Step 3 (optional): read CDS mechanism logs**

```bash
java -XX:SharedArchiveFile=app.jsa -Xlog:cds=info -cp app.jar demo.ScopeDemo plugin.jar
```

You do not need to run both logging commands simultaneously unless desired. They can print many debug lines; filter for the main and plugin classes in console/log output.

### Observed experimental results

With the two JARs and source code above, a verified run showed:

- Java 10 compilation succeeded.
- Baseline produced the exact 11 stdout lines shown.
- Dynamic archive creation succeeded; `app.jsa` existed after JVM exit.
- Re-run logged **`demo.ScopeDemo source: shared objects file (top)`**.
- For `plugin.PluginGreeting`, logs showed **one load from `shared objects file (top)`** and another load from **plugin.jar**.
- During dumping, HotSpot may emit a **`Duplicated unregistered class`** warning for the plugin class name defined by two custom loaders.

Example log line:

```text
[class,load] demo.ScopeDemo source: shared objects file (top)
```

This is **archive hit evidence**, not speculation from `app.jsa` existing.

Most interestingly: **two custom loaders loading the same class name can experience different archive hit/miss outcomes**. That does not break Java semantics; the two `Class` objects remain distinct, as shown by `sameClassObject=false`.

**Do not hardcode every warning or file path:** log structure, load ordering, custom class loader support level, and archiving decisions depend on the JDK/build. On another JDK, the plugin class might not enter the archive or might be handled differently. What should be tested is **correct class loading semantics and reading actual logs**.

## 14. When Should This Approach Not Be Applied Directly?

- **Running on JDK 10:** `ArchiveClassesAtExit` is a JDK 13+ launcher option, not JDK 10. Do not force new flags onto old JDKs.
- **Plugins loaded from non-JAR sources or dynamically transformed bytecode:** may not archive in the manner illustrated.
- **JARs/Classpath changing continuously:** the archive can quickly become incompatible.
- **Frameworks with specialized launchers/nested JARs:** follow the framework's specific CDS/AOT guide.
- **Production goal is hot reload:** class loader identities can change on every reload.
- **Wanting to reduce warmup, not just startup:** on JDK 24+, consider AOT cache as well if supported by the framework/JDK.

Do not build deployment scripts relying solely on `java` throwing no exceptions. Verify **which classes actually use the archive** and measure effectiveness.

## 15. Verification via Logging: What Is Meaningful?

| Signal | Reliable Conclusion |
| --- | --- |
| `app.jsa` appears | An archive file exists; **does not yet prove specific classes are reused** |
| `-XX:SharedArchiveFile=...` reports no error | JVM ran; archive may have been partially used or skipped per mode |
| `source: shared objects file (top)` | Class in that load had an **archive hit** |
| `source: file:/.../plugin.jar` | Class in that load was loaded from the JAR source |
| Warning duplicate unregistered class | Duplicate class across namespace/loaders caused VM to skip one copy on dump |
| `-Xlog:cds=info` | Information on archive creation/loading, compatibility/fallback conditions |
| `-Xshare:off` | CDS-disabled control to measure differences |
| `-Xshare:on` | Fail-fast diagnostic mode, **not recommended for production** |

Oracle documentation states `-Xshare:on` is a testing option: if the archive is unusable, the JVM may terminate immediately. Production configurations should generally allow the app to operate normally even if the optimization is unavailable, while reporting this status to logs/metrics.

### Performance testing

To evaluate CDS, do not eyeball a single timing run. You need to:

1. Hold JDK build, machine/CPU, JARs, classpath, module path, and startup workload constant.
2. Run multiple iterations with and without the archive.
3. Measure startup latency, CPU/memory footprint, and result distribution.
4. Observe class load sources of critical classes.
5. Verify correctness with the optimization enabled and disabled.

A memory-mapped archive may make some Windows metrics appear to **increase address-space mapping**, even though page sharing across JVMs lowers total physical memory. Choose the right metrics.

## 16. Common Limitations When Using Custom Loaders

**One — Parent delegation:** child loaders can receive classes defined by a parent loader. `custom.loadClass(name)` does not prove the custom loader is the defining loader; use `clazz.getClassLoader()`.

**Two — Class identity:** two loaders defining the same binary name create two distinct classes; the archive cannot merge them.

**Three — Generated bytecode:** proxies, hidden classes, bytecode instrumentation, and specialized loaders have different conditions than regular classes from JARs. There is no guarantee every generated class gets archived.

**Four — Hot reload:** a class reloaded through a new loader gets a new class identity. The archive may not optimize the corresponding load path.

**Five — Module access:** having an archive does not permit bypassing module readability, exports/opens, or bytecode verification.

**Six — Agents and bytecode transformers:** a training run missing an agent present in production can create differences, disabling certain optimizations. Test matching configurations.

**Seven — Resource lifecycle:** if creating `URLClassLoader` manually, close the loader at the proper time per contract. Closing a loader does not immediately unload classes; unloading depends on references and GC.

**Eight — Multiple processes:** shared metadata memory is more effective when multiple JVMs can mmap the same archive under matching conditions; do not assume processes on different machines share physical memory pages.

## 17. Modern JDK AOT Cache: Related but Not Identical

JDK 24 introduced the AOT cache, and JDK 25/27 continue expanding and simplifying this capability. The goal is performing more work **before running** the application, such as class loading/linking, rather than only caching traditional metadata formats.

AOT cache has its own conditions on:

- JDK/distribution/build.
- Application paths, classpath, module path.
- OS/CPU architecture.
- Training workload, dependency contents.
- Potentially incompatible JVM options.

There is no reason to assume an AOT cache generated once works indefinitely across all containers or newer JDKs. When a framework provides its own AOT workflow (such as Spring on newer JDKs), prioritize that framework's version-specific documentation.

Key takeaway per topic: **class loading optimization capability in modern JDKs still depends on loaders and configuration**; AOT cache does not render class identity rules obsolete.

## 18. Deployment Guidelines by JDK Capability

| JDK/Environment | Responsible Approach |
| --- | --- |
| Java 10 (historical milestone) | Understand JEP 310; do not deploy new production runtimes just to use old AppCDS enablement |
| JDK 13+ with dynamic archive | Try `ArchiveClassesAtExit` and `SharedArchiveFile` per version documentation |
| JDK 24+ with AOT cache | Evaluate AOT cache and compatible framework workflows |
| JDK 25/27 | Read the installed version's man page and CDS/AOT documentation directly |
| Standard classpath/JAR applications | Usually easier to try AppCDS than custom loaders/plugins |
| Apps using many plugins/custom loaders | Must include log tests, loader identity checks, and fallback |
| Apps with instrumentation/hot reload | Cross-check archive conditions under real configuration |
| Frequently rebuilt containers/images | Integrate archive regeneration into the pipeline if beneficial |

Rule: **do not infer capability solely from a version string or from the VM accepting a flag**. Read version-accurate docs and verify on the target runtime.

## 19. Mistakes to Avoid

**1.** Thinking AppCDS automatically archives every class in a JAR. In reality it only saves selected/eligible classes.

**2.** Thinking JDK 10 and JDK 27 have the same module path scope. JDK 10 documentation had restrictions that newer JDKs changed.

**3.** Thinking custom loaders are never supported by AppCDS. Modern JDKs have conditional support paths.

**4.** Thinking every custom loader instance benefits from the archive equally. The two-`URLClassLoader` example shows hit/miss can differ.

**5.** Confusing binary name with full class identity. The defining loader is also a crucial factor.

**6.** Confusing TCCL with the defining loader. Changing TCCL does not change type identity.

**7.** Using `-XX:ArchiveClassesAtExit` on JDK 10. Dynamic archives started in JDK 13.

**8.** Treating an archive file existing as proof plugin classes were stored. Class loading logs are required.

**9.** Creating an archive from a different classpath/JDK environment and forcing production to use it. Compatibility conditions may fail.

**10.** Replacing a JAR after creating an archive while keeping the old archive. This can render the archive unusable.

**11.** Assuming classes in a directory or exploded module are always equivalent to classes in a JAR for archiving. CDS tools impose specific constraints.

**12.** Running `-Xshare:on` in production without a fallback. The JVM may fail to start when the archive is invalid.

**13.** Thinking CDS alters module permissions/verification. It is strictly a VM optimization and must preserve semantics.

**14.** Seeing fast startup and claiming every plugin class hit the archive. Inspect load sources of individual classes.

**15.** Thinking an archive is portable across all JDK builds like a JAR. Archives depend on the VM/build.

**16.** Thinking AOT cache eliminates the need to test class loaders. AOT mechanisms must also preserve loader identity and carry their own conditions.

## 20. Code Review/QA Checklist

- [ ] Identified exact JDK feature/update/build and vendor in the real environment.
- [ ] Distinguished default CDS from application-created AppCDS.
- [ ] Avoided obsolete Java 10 flags for modern JDKs.
- [ ] Inventoried class sources: runtime image, class path JAR, modular JAR, custom loader.
- [ ] Checked class defining loader, not confused with TCCL.
- [ ] Managed two classes with identical binary names but different loaders properly.
- [ ] Dynamic dump only used where supported by the JDK (JDK 13+).
- [ ] Checked restrictions on classpath non-empty directories and exploded modules.
- [ ] JAR/module path/VM flags align across training, dump, and run.
- [ ] Archive regenerated when upgrading JDK or updating dependencies.
- [ ] Logs `class+load`/`cds` inspected to verify hits/misses.
- [ ] Did not assume every generated class or plugin class gets archived.
- [ ] Defined policy when archive is unused: fallback or test-only fail-fast.
- [ ] Tested startup and memory footprint on representative workloads.
- [ ] If using JDK 24+, evaluated framework-supported AOT cache.
- [ ] Archive and JDK/JAR originate from trusted deployment sources.

## 21. Self-Check Questions With Answers

**Question 1.** How do CDS and AppCDS differ?

**Answer:** AppCDS extends metadata sharing from core classes to eligible application/library classes, whereas basic CDS focuses mainly on JDK classes.

**Question 2.** Which JEP introduced AppCDS into Java 10?

**Answer:** JEP 310.

**Question 3.** Does `String.class.getClassLoader()==null` mean `String` was not loaded?

**Answer:** No. `null` here commonly represents the bootstrap class loader in HotSpot.

**Question 4.** Two independent `URLClassLoader`s define `plugin.PluginGreeting`. Are they the same runtime class?

**Answer:** No. Even though the binary name matches, different defining loaders mean different `Class` objects.

**Question 5.** Does changing TCCL change the defining loader of an existing class?

**Answer:** No. TCCL is thread context and does not alter class identity.

**Question 6.** Does Java 10 have `ArchiveClassesAtExit`?

**Answer:** No. Dynamic CDS Archives were introduced in JDK 13 (JEP 350).

**Question 7.** Does AppCDS support custom class loaders on modern JDKs?

**Answer:** Potentially, under matching JDK/VM conditions and class load paths; not guaranteed that every loader and every class will hit.

**Question 8.** What does `source: shared objects file (top)` in the log mean?

**Answer:** That class load retrieved data from the top/dynamic archive.

**Question 9.** Can the same plugin class name loaded by two loaders experience one hit and one miss?

**Answer:** Yes. That is consistent with preserving distinct namespaces and class identities.

**Question 10.** If a JAR changes after dumping an archive, should you reuse the old archive?

**Answer:** Should not. The archive may be invalid; regenerate and retest.

**Question 11.** Why should `-Xshare:on` not be used across all production deployments?

**Answer:** It is a fail-fast mode if the CDS archive is unusable, which can prevent the application from starting.

**Question 12.** Is an archive a standalone artifact portable across all JDK builds?

**Answer:** No. It depends on runtime/build and application data and configuration.

**Question 13.** If the app runs normally with the archive enabled, is a custom plugin guaranteed to have used the archive?

**Answer:** No. You must inspect class loading source logs or archive info.

**Question 14.** What additional consideration does JDK 24+ offer for startup?

**Answer:** AOT cache, a broader optimization mechanism than traditional CDS metadata with its own workflow and conditions.

**Question 15.** If a class from a JAR loads successfully, is it guaranteed to be in the dynamic archive?

**Answer:** No. The JVM only stores eligible classes during archive creation.

**Question 16.** What is the best testing strategy for AppCDS in an app with custom loaders?

**Answer:** Combine class identity/defining loader tests, archive creation with a representative workload, re-running with `class+load` logs, and measuring startup/footprint on the target JDK.

## 22. Official References Still Applicable

1. [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): AppCDS milestone in Java 10.
2. [Oracle JDK 10 — java launcher, AppCDS](https://docs.oracle.com/javase/10/tools/java.htm): reference for **historical limits only**; do not copy old flags.
3. [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): current CDS/AppCDS concepts, built-in/custom loaders, restrictions.
4. [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): class path/module path restrictions, static/dynamic archives, logs, and AOT.
5. [OpenJDK JEP 350 — Dynamic CDS Archives](https://openjdk.org/jeps/350): JDK 13, dynamic archiving.
6. [dev.java — CDS and AppCDS in HotSpot](https://dev.java/learn/jvm/cps-appcds/): CDS/AppCDS workflow, loader support, and examples.
7. [Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): bootstrap/platform/system loaders and delegation.
8. [Java SE 25 — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): loading classes from URLs/JARs.
9. [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache direction in JDK 24.
10. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): applying on modern frameworks; check exact versions.

**Conclusion:** AppCDS extended CDS to application classes starting in Java 10, yet **the scope of classes and class loaders optimized depends on the running JDK**. On newer JDKs, built-in and certain custom loaders can use archived classes; however, class identity, JAR sources, classpath/module path, version/build, and archive creation method determine real outcomes. **Measure and read logs** rather than guessing; on JDK 24+, evaluate AOT cache as well if appropriate.