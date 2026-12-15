# AppCDS Extends Shared Data to Application Classes

**Topic:** AppCDS Foundations — Java 10 and modern JDKs.

**Application Class-Data Sharing (AppCDS)** extends HotSpot's **Class Data Sharing (CDS)** mechanism: instead of primarily reusing class data belonging to the Java platform, the JVM can also place **classes actually used by the application and its libraries** into a **shared class-data archive** (usually a `.jsa` file). On subsequent startups, the JVM can memory-map pre-prepared class data from the archive, reducing part of class reading/formatting work and potentially reducing shared physical memory when multiple JVM processes run on the same machine.

**JEP 310 — Application Class-Data Sharing** introduced AppCDS in **Java 10**. This core idea remains valuable, and CDS/AppCDS mechanisms continue to be described in current JDK documentation. However, **commercial/AppCDS unlock flags that appeared in Java 10 documentation are obsolete** and are not used in today's practical guide. Instead, this lesson uses currently supported HotSpot commands such as `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile`, `-XX:+AutoCreateSharedArchive`, and `-Xlog:class+load`. For newer JDKs, you should also know about the **Ahead-of-Time (AOT) cache** — a broader optimization direction introduced in JDK 24 and improved in subsequent releases.

This lesson explains accurately **what is shared and what is not shared**, how to create and verify an archive for an application JAR, differences between static/dynamic/auto archives, compatibility conditions, and how to decide whether to use it in production. The demonstrated AppCDS commands were tested on **JDK 24.0.2**, with the program compiled using `javac --release 10`.

## 1. How Does CDS Differ From AppCDS?

When running a typical Java application, the JVM must locate, read, verify, link, and use class information. Across different runs of the same application, many of the same classes are loaded repeatedly, especially library classes and classes on the critical startup path.

**CDS** provides an archive containing pre-prepared class data so the JVM can reuse part of the work and map eligible metadata regions. **AppCDS** brings that mechanism to **application classes** rather than just commonly used JDK classes.

| Aspect | Base CDS | AppCDS |
| --- | --- | --- |
| Data focus | Commonly used JDK/runtime classes | **Adds application classes and libraries used by the application** |
| Class sources | Runtime image and sources permitted by the JVM | Can include JARs on the application class path, module path, and eligible sources as supported by the JDK |
| Expected impact | Reduce JDK class loading/preparation work | Further reduce application class loading/preparation work |
| Performance goals | Startup and footprint | Startup and footprint, especially when multiple JVMs share the archive |
| Preserves program semantics | Yes | Yes: the archive is a **startup optimization**, without altering business logic |
| Replacement for Java heap or database cache? | No | **No** |

The key point is that **AppCDS expands class scope**, does not change the Java language, and does not turn objects into data shared across JVMs.

### Processing flow overview

~~~text
               WITHOUT APPLICATION ARCHIVE
demo.jar -> read .class -> JVM processes metadata -> run application
                         (repeated in the next JVM)

               WITH APP CDS ARCHIVE
archive creation run: demo.jar -> actually loaded classes -> demo.jsa
subsequent run:       demo.jsa -> JVM maps stored class data -> run application
                             \-> classes not in archive still load normally
~~~

This diagram simplifies JVM compatibility verification, class loading, and class initialization. **Not every class, bytecode, or piece of data is used directly from the archive**. The JVM only uses eligible entries and continues normal class-loading mechanisms for other parts.

## 2. What Does AppCDS Actually Share?

Information that can be shared is **class data prepared by the JVM in a suitable form**, commonly called **class metadata** and related read-only structures managed by HotSpot. The archive is stored on disk, and eligible memory pages are **memory-mapped** when the JVM runs.

This has two implications:

1. **Startup:** The JVM can avoid part of the reading, parsing, and metadata verification/preparation work otherwise repeated when fetching classes from JARs.
2. **Memory:** Certain read-only archive pages can be shared by the operating system across multiple JVMs on the same host, instead of each process maintaining its own copy of class data.

**However, AppCDS does not by default share:**

- New business objects created with `new` at runtime, such as `Order`, `User`, `ArrayList`, or a private heap cache.
- Mutable values of static fields per application process.
- Threads, sockets, JDBC connections, transactions, HTTP sessions, or file handles.
- Return results of a REST request or data stored in a database.
- All JIT-compiled native code; **traditional AppCDS is not synonymous with an AOT cache containing other types of optimizations**.
- Every class in every dependency JAR: a workload-based archive typically reflects only the classes loaded during archive creation and those eligible.

AppCDS helps the JVM **prepare class structures**, without replacing the responsibility to **run static initializers** or build runtime state according to Java semantics when each process uses a class.

### Do not misunderstand "shared" as sharing application objects

Suppose a class has a static counter:

~~~java
private static int counter;
static {
    counter++;
}
~~~

This is an **illustrative snippet inside a class**. Each time a new JVM process starts in the example, it runs the initialization according to Java semantics, so `counter==1` is observed **both with and without AppCDS**. The archive does not create a shared region for the counter across JVMs. If processes need to share state, a separate mechanism such as a database, shared service, or IPC is required.

## 3. Class Scope Supported by AppCDS

AppCDS addresses the need of many modern applications that load large numbers of classes from frameworks, libraries, and application code. Common sources include:

- **JDK classes** located in the runtime image (bootstrap/platform).
- **Application classes** in one or more **JARs on the class path**.
- **Library classes** in dependency JARs loaded during workload observation.
- **Application classes on the module path**, in configurations supported by current JDKs.
- **Classes loaded by eligible class loaders**, including certain custom class loader scenarios when archive mechanisms and class identity conditions are compatible.

The exact scope depends on **JDK version, class source, class loader, module configuration, and how the archive was created**. Do not conclude "every class loaded by any class loader will be in the archive."

### Commonly overlooked points

**Only loaded classes are candidates:** if a library contains thousands of classes but the application uses only a few dozen during archive creation, the entire library does not need to be stored. An unrepresentative workload misses rarely used classes; they can still load via the normal path on later runs.

**JARs matter more than `.class` directories:** in AppCDS workflows documented for the modern `java` command, application classes should be packaged into **appropriate JARs**. Documentation also notes restrictions on **non-empty directories** in the class path or module path when creating/using archives. Therefore, this lesson's demo creates `demo.jar`, rather than simply running `java -cp classes demo.DemoApp` and assuming classes are guaranteed to be archived.

**Module path has specific conditions:** current archive/CDS configurations support classes from modular JARs, but do not treat an **exploded module directory** as an equivalent source. When using `--module-path`, constraints and runtime module options must remain consistent.

## 4. AppCDS Approaches Still Relevant Today

| Creation/Usage Method | Minimum Requirement or Context | When to Use |
| --- | --- | --- |
| **Static archive**: `-XX:DumpLoadedClassList` → `-Xshare:dump` | Traditional mechanism still supported in current JDK documentation | When you want explicit control over the class list and dump step |
| **Dynamic archive**: `-XX:ArchiveClassesAtExit` → `-XX:SharedArchiveFile` | Dynamic CDS Archives added in **JDK 13** (JEP 350) | When you want to run a workload once and save loaded classes on JVM exit |
| **Auto-create dynamic archive**: `-XX:+AutoCreateSharedArchive` with `-XX:SharedArchiveFile` | Available since **JDK 19** | When you want a single stable command to create on first run and reuse on subsequent runs |
| **AOT cache**: `-XX:AOTCacheOutput`/`-XX:AOTCache` | AOT cache from **JDK 24**, simplified creation in **JDK 25+** | When newer JDKs support it and broader optimizations beyond traditional CDS are desired |

**Historical note:** Java 10 materials may mention flags like `UnlockCommercialFeatures` or `UseAppCDS`. Those flags **are not current guidance**. With modern JDKs, **do not copy old Java 10 commands verbatim and include those flags**. Instead, use options supported by the deployed JDK and check the corresponding documentation.

Since JDK 12, many JDK distributions ship with a **default CDS archive**; in modern JDKs, base class sharing is typically enabled by default when possible. Thus, "AppCDS can reduce startup" **does not mean** every application starts from a state completely without CDS.

## 5. Practical Example — A Small Application With Three Custom Classes

To prove **classes we wrote** are actually loaded from the archive, let us use a small application packaged as a JAR. Directory structure:

~~~text
project/
  src/
    demo/
      DemoApp.java
      GreetingService.java
      RuntimeState.java
  classes/            (created when compiling)
  demo.jar            (created when packaging)
  demo.jsa            (created after dynamic training run)
~~~

All three files are in package `demo`. No Maven, Gradle, or external libraries are needed.

### `src/demo/DemoApp.java`

~~~java
package demo;

public class DemoApp {
    public static void main(String[] args) {
        System.out.println("greeting=" +
                new GreetingService().greet("AppCDS"));
        System.out.println("loader=" +
                DemoApp.class.getClassLoader().getName());
        System.out.println("counter=" + RuntimeState.count());
    }
}
~~~

### `src/demo/GreetingService.java`

~~~java
package demo;

public final class GreetingService {
    public String greet(String text) {
        return "Hello, " + text;
    }
}
~~~

### `src/demo/RuntimeState.java`

~~~java
package demo;

public final class RuntimeState {
    private static int counter;

    static {
        counter++;
    }

    public static int count() {
        return counter;
    }
}
~~~

The three classes have distinct roles:

- `DemoApp` is the entry point, itself an application class.
- `GreetingService` is an application-created service class, not part of the Java standard library.
- `RuntimeState` has simple `static` state to prove each JVM process maintains its own initialization state.

### Compile and package JAR

From the `project` directory containing the three `src/demo/*.java` files as shown above, run:

~~~bash
mkdir classes
javac --release 10 -d classes src/demo/DemoApp.java src/demo/GreetingService.java src/demo/RuntimeState.java
jar --create --file demo.jar -C classes .
~~~

Commands run directly with a JDK providing `javac` and `jar`; `mkdir classes` can be skipped if the directory already exists. **`javac --release 10`** ensures the Java example uses syntax/public APIs compatible with Java 10. The AppCDS flags below are **JDK runtime flags** with their own support milestones; do not infer from `--release 10` that every flag exists on JDK 10.

### Baseline run, disabling CDS solely for control measurement

~~~bash
java -Xshare:off -cp demo.jar demo.DemoApp
~~~

**Application stdout on the tested HotSpot JDK:**

~~~text
greeting=Hello, AppCDS
loader=app
counter=1
~~~

`loader=app` is the class loader name observed in HotSpot in this example. Do not rely on this name as a universal contract across every JVM vendor. `counter=1` will continue to appear in every process running this sample. `-Xshare:off` **is not an option to make the application run faster**: it disables CDS to create a control baseline.

## 6. Dynamic AppCDS: Creating an Archive From an Application Run

**Dynamic CDS archives** reduce the number of practical steps. Since **JDK 13**, `-XX:ArchiveClassesAtExit` lets the JVM collect eligible classes loaded during a run and create an archive when the JVM exits normally.

### Step 1 — Training and writing `demo.jsa`

~~~bash
java -XX:ArchiveClassesAtExit=demo.jsa -cp demo.jar demo.DemoApp
~~~

The application still runs and prints:

~~~text
greeting=Hello, AppCDS
loader=app
counter=1
~~~

When the run completes successfully, the JVM creates `demo.jsa` in the current directory (given eligible configuration and runtime). In testing on JDK 24.0.2, the archive file was created successfully. For a long-running service, a **training run with a clean exit point** is needed; if the process is killed abnormally, you cannot assume the archive will always be generated.

### Step 2 — Restart, requesting to use the archive

~~~bash
java -XX:SharedArchiveFile=demo.jsa -cp demo.jar demo.DemoApp
~~~

The application still prints **the same three lines as before**. That is the semantically correct result, but **not yet sufficient proof** that the JVM actually loaded classes from the archive. Class loading logging must be enabled.

### Step 3 — Verify application classes themselves have source `shared objects file`

~~~bash
java -Xlog:class+load=info:file=appcds-load.log:tags,level -XX:SharedArchiveFile=demo.jsa -cp demo.jar demo.DemoApp
~~~

Open `appcds-load.log` and search for lines containing `demo.DemoApp`, `demo.GreetingService`, `demo.RuntimeState`. On the tested HotSpot JDK 24.0.2, the relevant lines look like:

~~~text
[info][class,load] demo.DemoApp source: shared objects file (top)
[info][class,load] demo.GreetingService source: shared objects file (top)
[info][class,load] demo.RuntimeState source: shared objects file (top)
~~~

`(top)` indicates the class was loaded from the **dynamic archive layer** sitting atop the base CDS archive in the tested JVM mechanism. Use the `source: shared objects file` line itself to confirm application classes are archived; do not rely solely on seeing `demo.jsa` or an incidentally faster run time as proof.

**`-Xshare:on` is not needed in production**. Current JDK documentation notes that this flag is **fail-fast for testing**: if the archive is incompatible, the JVM may exit immediately. For normal deployments, `auto`-style sharing allows the JVM to continue running if the cache cannot be used, albeit losing performance benefits.

## 7. Static AppCDS: Generating a Class List Then Dumping the Archive

Static archives are another workflow still supported by the JVM and current JDK documentation. The main difference: you **explicitly record a class list from a run**, then feed that list to the dump command to create the archive.

### Step 1 — Capture the list of classes actually used

~~~bash
java -Xshare:off -XX:DumpLoadedClassList=classes.lst -cp demo.jar demo.DemoApp
~~~

`classes.lst` records information on classes loaded during the run. `-Xshare:off` is used to record the class list per the static workflow, not as a recommended production run command.

### Step 2 — Dump the static archive

~~~bash
java -Xshare:dump -XX:SharedClassListFile=classes.lst -XX:SharedArchiveFile=static.jsa -cp demo.jar
~~~

The dump command may print diagnostic details and **does not run `main` like a normal application run**. The JVM processes the list and creates `static.jsa` if compatibility conditions are met.

### Step 3 — Run with the static archive and verify

~~~bash
java -Xlog:class+load=info:file=static-load.log:tags,level -XX:SharedArchiveFile=static.jsa -cp demo.jar demo.DemoApp
~~~

**Application stdout** remains the three lines for greeting, loader, and counter. Inspecting the log on the tested JDK 24.0.2, the three application classes have source:

~~~text
[info][class,load] demo.DemoApp source: shared objects file
[info][class,load] demo.GreetingService source: shared objects file
[info][class,load] demo.RuntimeState source: shared objects file
~~~

The minor difference in log strings between **static** and **dynamic** archives is a diagnostic detail and does not change program meaning. Both test paths **prove AppCDS extended reuse to the `demo.*` classes themselves**, rather than appearing only on `java.*` classes.

### Choosing static or dynamic?

- **Dynamic** is suitable when simple deployment is desired and you want to archive classes traversed in a training run.
- **Static** is suitable when you want control over the class list or have a separate archive creation pipeline.
- **Both** depend on compatibility with the JDK build, JARs, and classpath/module configuration; you cannot carry an arbitrary `.jsa` file across every JVM and expect it to work.

## 8. Creating and Using an Archive With One Command on JDK 19+

Another useful enhancement in modern JDKs is **`-XX:+AutoCreateSharedArchive`** (since JDK 19). On the first startup if no archive exists, the JVM can create it on exit; subsequent runs reuse a compatible archive, while handling certain cases requiring regeneration per the flag's contract.

~~~bash
java -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=demo-auto.jsa -cp demo.jar demo.DemoApp
~~~

Invoke the **same command** a second time to see reuse benefits. To verify, add logging:

~~~bash
java -Xlog:class+load=info:file=auto-load.log:tags,level -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=demo-auto.jsa -cp demo.jar demo.DemoApp
~~~

In an independent test on JDK 24.0.2 with a small JAR, the first invocation **created the archive**, and the second log confirmed application classes were loaded from `shared objects file (top)`. Multiple processes should **not simultaneously write to the same archive**. Having a single process create the archive and then deploying a read-only file for other JVMs is an easier-to-control model.

### Standalone example of a single auto-archived class

To test the single-command mechanism without using the three classes above, you can create **`AutomaticApp.java`**:

~~~java
public class AutomaticApp {
    public static void main(String[] args) {
        System.out.println("ready=" +
                String.join(",", "A", "B"));
    }
}
~~~

Build and run with JDK 19+:

~~~bash
mkdir automatic-classes
javac --release 10 -d automatic-classes AutomaticApp.java
jar --create --file auto.jar -C automatic-classes .
java -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=auto.jsa -cp auto.jar AutomaticApp
java -Xlog:class+load=info:file=auto.log:tags,level -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=auto.jsa -cp auto.jar AutomaticApp
~~~

Stdout on both runs:

~~~text
ready=A,B
~~~

Log check result on the second run:

~~~text
[info][class,load] AutomaticApp source: shared objects file (top)
~~~

**Version note:** `--release 10` is only the compilation source/API level. `-XX:+AutoCreateSharedArchive` requires **JDK runtime 19+**; do not put this command into scripts meant exclusively for an old Java 10 HotSpot.

## 9. When Can an Archive Not Be Used or Provide No Benefit?

The JVM verifies whether an archive matches the classpath, JDK, and runtime conditions. Situations that commonly cause an archive to be rejected, partially invalidated, or lack desired application classes:

| Situation | Why It Affects AppCDS | How to Handle |
| --- | --- | --- |
| Using an archive from a **different JDK build** | Archive is bound to class data/format and specific JVM build | Regenerate the archive with the **actual JDK used to run** |
| Modifying `demo.jar` contents after archive creation | Classes may have changed and no longer match the archive | Build and archive immutable artifacts together; regenerate on release |
| Training classpath differs from runtime classpath | Class sources no longer satisfy CDS conditions | Maintain compatible classpath; docs allow identical classpath or prefix relation under documented rules |
| Non-empty class directory where archive expects JAR | Restriction of the dump/archive workflow | Package classes into a JAR as in the demo |
| Different module flags or module graph | Archived module graph or classes may be unusable | Keep module configuration consistent and check logs |
| Class loaded after training but absent from archive | No entry to reuse | Expand training workload; class can still load normally |
| Using custom class loaders/bytecode transformation | Class identity/lifecycle may not qualify | Check class loader/agent compatibility and logs |
| Using `-Xshare:off` | JVM is instructed **not to use** shared class data | Remove that flag on runs meant to measure AppCDS |
| Using `-Xshare:on` with an incompatible archive | JVM may fail-fast at startup | Use for testing only; do not force in production |
| Archive exists but benefit is small | Few classes loaded on critical path, other overhead dominates | Measure startup/footprint; do not force optimization if negligible |
| Starting multiple JVMs sharing an archive, each still needing large heap | Only part of class data is shared | Do not advertise AppCDS as a mechanism reducing total heap |

**The mere presence of `demo.jsa` does not mean AppCDS is active.** Useful confirmation signals are the `class,load` log for the application classes themselves with source `shared objects file`, combined with controlled performance measurements.

### Classpath/module path constraints

Per current JDK `java` documentation:

- The class path used during archive creation must be **identical to or a proper prefix** of the runtime class path within the constraints published by the JVM.
- Modifying a JAR after archive creation can render the archive unusable.
- Module parameters like `--module-path`/`--module`/`--add-modules` should remain consistent between creation and runtime; changing them can invalidate part or all of the benefit.
- Options like `--patch-module`, `--upgrade-module-path`, or `--limit-modules` can disable CDS according to JDK 25 documentation.
- Documentation distinguishes path separators on Windows and Unix. If explicitly specifying **two archives** in `-XX:SharedArchiveFile`, the separator is **`;` on Windows** and **`:` on Unix-like systems**. With **one** archive like `demo.jsa` in the example, no separator is needed.

Do not copy `-XX:SharedArchiveFile=base.jsa:dynamic.jsa` verbatim onto Windows: when two archives are needed, use `base.jsa;dynamic.jsa` per launcher syntax.

## 10. Things AppCDS Does Not Do for the Application

### Does not alter logic execution order

`main` methods, constructors, class initialization, exception handling, and requests retain their Java semantics. In the demo, class `RuntimeState` increments the counter to 1 each time a new JVM starts using it. The archive only helps **reuse class representation**; it does not "pre-run main" or remember results from a previous run.

### Does not replace business data caches

If an application wants to persist SQL queries, HTTP responses, or domain objects across restarts, a corresponding storage/cache mechanism is needed. AppCDS **does not create a persistent Java heap** to store every instance.

### Does not guarantee every JVM will be faster

Effectiveness depends on startup patterns, class reuse level, filesystem/page cache speed, CPU, memory, GC, container, and number of concurrent processes. Long-running applications spending most time on business processing may see startup benefits only, with negligible throughput impact.

### Does not make the JAR file disappear from deployment

The archive must be validated against real code/classpath; it is not a distribution replacing the JAR. Do not delete the source JAR and run `.jsa` alone. Deploy the archive **together with the exact application/JDK version** used to create it.

### Not a security mechanism

An archive is a JVM input artifact and must be protected from unauthorized modification; do not place it in a world-writable location and treat it as a harmless cache. Building, signing/verifying artifacts where required, and restricting file permissions on the archive are part of secure deployment practices.

## 11. Measuring Benefits Properly: Startup, Footprint, and Classes Actually Reused

A rigorous experiment should compare at least:

1. **Baseline:** same application, same JDK, same parameters, **without CDS** (e.g., `-Xshare:off`) or baseline with default CDS **without a custom AppCDS archive**, depending on goal.
2. **Default CDS:** if the JDK includes a base archive, measure the default state as a realistic product baseline.
3. **AppCDS:** same startup workload and artifacts, loading the created application archive.
4. **Actual sharing level:** use `-Xlog:class+load=info` in diagnostic runs to confirm application classes from the archive.
5. **Measured metrics:** wall-clock startup to actual readiness, class load count, startup CPU, single/multi-JVM footprint, and stability.
6. **Repeat multiple times:** remove noise from disk cache, CPU thermals, background processes, and run order.
7. **Do not use `.jsa` size as a performance metric:** a larger archive does not prove the app runs faster.

### Minimal control command set

~~~bash
java -Xshare:off -cp demo.jar demo.DemoApp
java -cp demo.jar demo.DemoApp
java -XX:SharedArchiveFile=demo.jsa -cp demo.jar demo.DemoApp
~~~

This trio separates **all CDS disabled**, **default CDS**, and **custom AppCDS**. Do not run once and conclude an optimization percentage; measure repeatedly with OS-appropriate tools. Note that `-Xlog:class+load` also introduces I/O overhead, so **do not enable verbose logging during standard startup measurement runs**.

**Memory impact:** a memory-mapped shared archive can appear in each process's address space and some RSS/working-set metrics. To evaluate savings across **multiple JVMs**, use measurements appropriate for shared memory pages, avoiding simply summing RSS and concluding all pages were duplicated.

## 12. AppCDS and Modern AOT Cache: Proper Connection, No Equating

In newer JDKs, AppCDS knowledge remains useful, though you should not stop at the Java 10 model. **JDK 24** introduced the **Ahead-of-Time Cache** via JEP 483, broadening optimizations that can be prepared before startup. JDK 25 adds improvements such as a simpler cache creation workflow and pre-prepared method profiling.

| Feature | Traditional AppCDS | Modern JDK AOT Cache |
| --- | --- | --- |
| Central goal | Reuse class data/metadata via `.jsa` | Hold a broader set of AOT optimization artifacts based on JDK config |
| Key milestones | Java 10 AppCDS; JDK 13 dynamic archive | AOT cache from JDK 24; multiple enhancements in JDK 25+ |
| Control examples | `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile` | `-XX:AOTCacheOutput`, `-XX:AOTCache` |
| Typical output | `demo.jsa` | `demo.aot` |
| Compatibility scope | Tied to application, JDK build, and config | Also tied to app, JDK, OS/CPU, config/training |
| Recommendation | Good for understanding/improving AppCDS, still present in newer JDKs | **Should be considered on supported JDKs** when broader startup/warm-up optimization is needed |

**Example for JDK 25+** using current AOT cache commands (not commands runnable on Java 10 or on JDK 24 where single-step mode is unsupported):

~~~bash
java -XX:AOTCacheOutput=demo.aot -cp demo.jar demo.DemoApp
java -XX:AOTCache=demo.aot -cp demo.jar demo.DemoApp
~~~

This is a **workflow illustration per JDK 25 documentation**, not something executed in the JDK 24 test suite. In real applications, preparing the training workload, assembly, and checking cache compatibility depend on the JDK version. **Do not ascribe the properties of the new AOT cache to a traditional AppCDS `demo.jsa`**: they are related mechanisms with different scopes.

When using newer JDKs and new deployments, consult the runtime's documentation to decide among **default CDS**, **dynamic AppCDS**, **auto-create archive**, and **AOT cache**. That AppCDS dates back to Java 10 does not make the feature irrelevant, nor does it mean manual Java 10 workflows are the sole optimal choice today.

## 13. Production Deployment Scenario

A system with multiple Java services can adopt the following process:

1. **Pin artifacts**: select the tested JDK build and JAR version. Ideally use an immutable image, using the same artifact to train and run.
2. **Define goals**: need to reduce startup time, optimize multi-JVM footprint, or improve warm-up? CDS/AppCDS fits the first two goals, while newer AOT caches may better fit broader goals.
3. **Package appropriate JARs**: do not rely on non-empty `.class` directories as sources for dumping archives.
4. **Representative training**: start up and traverse application components commonly exercised during startup/critical paths before the JVM creates the archive.
5. **Create archive**: use dynamic or static workflow per JDK. In CI/CD systems, store the archive as an artifact paired with the corresponding JAR/build.
6. **Verify**: check exit code, archive existence, application classes loading from archive, and that startup tests still PASS.
7. **Put into runtime**: pass `-XX:SharedArchiveFile` in the launch command for the matching build; do not let multiple JVMs attempt to dump into a single shared file concurrently.
8. **Monitor post-deploy**: measure startup/footprint before and after, watch fallback/compatibility logs and application behavior.
9. **Regenerate on change**: when JDK build, JAR, classpath, or important module configuration changes, trigger archive evaluation/regeneration.
10. **Have a fallback path**: if the archive is incompatible, the application can still run without using the archive under an appropriate policy; do not force `-Xshare:on` in production.

### For containers

Creating the archive from the **exact JDK image and JAR to be deployed** is the safe option. If the image/runtime build changes across stages, re-verify the archive. Do not assume an archive created from a developer's Windows JDK is compatible with a Linux production runtime. Test on the exact target OS, architecture, and build.

In systems scaling across many replicas, sharing memory-mapped pages on the same host **can** help footprint, but containers on separate hosts do not automatically share the same RAM pages. Actual impact depends on the deployment model and measurement methodology.

## 14. Common Troubleshooting

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| `demo.jsa` created, but startup did not improve | Startup dominated by network/DB, few classes reused, or noisy measurement | Inspect class load log and profile startup |
| `demo.DemoApp` still reports loading from JAR | Archive not used or class ineligible | Check `SharedArchiveFile`, CDS log, JDK/build/classpath |
| Archive missing after `ArchiveClassesAtExit` command | JVM did not exit normally, path/write permission issue, unsupported flag | Check exit code, permissions, logs, exact JDK |
| Archive rejected after JDK upgrade | Archive bound to JDK build | Regenerate from the new production JDK |
| Archive rejected after updating JAR | Classpath/JAR differs from archive creation time | Regenerate against the new JAR artifact |
| Dumping from `classes/` directory hits restrictions | AppCDS archive supports JAR sources under specific constraints | Package into JAR and run with `-cp demo.jar` |
| Error when setting `-Xshare:on` | Flag requires archive to be usable | Use for testing only; remove in production |
| Some classes shared, some not | Training did not load all or class ineligible | Expand workload, inspect per-class logs |
| Static data not preserved across runs | Static state lives in the JVM process, not shared like a data cache | Use other storage/IPC if needed |
| Using code from old Java 10 article causes unrecognized VM option | Some previously used flags are obsolete/removed | Follow current JDK docs, do not copy historical flags |
| Archive file written by multiple replicas | Race/contention when creating archive | Build once separately and distribute read-only artifact |
| Faster startup but total memory did not drop | Memory-mapped pages and heap still depend on workload/measurement | Measure multiple processes and separate shared/private memory |

**Diagnostic tools:** `-Xlog:class+load=info` is a simple way to view class sources; specific CDS/AOT log options depend on the JDK. Do not filter logs solely by `java.*` names: we are looking for evidence that **the application's `demo.*` classes** used the archive.

## 15. Misconceptions to Avoid

**Misconception 1 — "AppCDS only holds Java core classes."** This is precisely what JEP 310 expanded: application and library classes can be archived.

**Misconception 2 — "Shared means two JVMs share static fields and objects."** False. The archive shares eligible class data; heap/mutable runtime state belongs to each JVM.

**Misconception 3 — "Having `.jsa` guarantees the JVM loads every class from it."** False. You must consider compatibility, archive creation method, and class eligibility. Confirm via logs.

**Misconception 4 — "AppCDS will make all applications faster by a fixed percentage."** False. Benefits depend on workload, configuration, measurement, and many underlying factors.

**Misconception 5 — "Dynamic archive automatically saves every class in every JAR."** False. The class set depends on classes loaded and eligible during archive creation.

**Misconception 6 — "Must enable Java 10 commercial AppCDS unlock flags on modern JDKs."** False and obsolete. Do not use removed/obsolete Java 10 flags in new scripts.

**Misconception 7 — "CDS works like a JIT machine code cache."** Not true for traditional AppCDS; newer AOT optimizations have a different scope.

**Misconception 8 — "One archive runs on every JDK version, OS, and classpath."** No such guarantee. JDK build, JARs, classpath/modules, and environment must be compatible.

**Misconception 9 — "Static archives were removed from modern Java."** No. The static workflow is still described in modern `java` documentation, even though dynamic/auto/AOT cache are often more convenient for different needs.

**Misconception 10 — "To verify AppCDS, `-Xshare:on` must be enabled in production."** No. `-Xshare:on` is a test mode requiring the cache; use logs and safer configurations for operations.

## 16. Testing Checklist

A lab exercise is considered to prove **AppCDS extends to application classes** when it satisfies:

1. Code has at least one **application-created class**, such as `demo.GreetingService`, not just calling `java.lang.String`.
2. Classes are compiled with an appropriate JDK, packaged in a **JAR**, and run normally via `-cp demo.jar demo.DemoApp`.
3. Archive creation command completes with a success exit code, producing a `.jsa` file.
4. Subsequent startup command passes `-XX:SharedArchiveFile=demo.jsa`.
5. **Logs for `demo.DemoApp`/`demo.GreetingService` themselves** show `source: shared objects file` (with `(top)` if a top layer is used).
6. Application stdout is identical between baseline and replay, proving business semantics are unchanged.
7. Static state is initialized per process, without treating the archive as a shared heap.
8. A verification branch handles missing/incompatible archives, without setting `-Xshare:on` unconditionally in production.
9. Classpath/JAR, JDK build, and module configuration match between training and replay.
10. Training workload traverses the measured classes, not merely loading the entry point.
11. Performance results are measured repeatedly under identical conditions, not based on a single random number.
12. For JDK 24/25+, **AOT cache** has been considered when goals encompass more optimization types than AppCDS.
13. Obsolete AppCDS/UnlockCommercialFeatures flags are not used.
14. The archive is protected against unauthorized modification and released alongside its matching artifact.

## 17. Self-Check Questions

1. In which **class scope** do CDS and AppCDS primarily differ?
2. Why can an application class inside `demo.jar` be reloaded faster when using AppCDS?
3. Does AppCDS automatically share `ArrayList` objects, mutable static fields, or JDBC connections between two JVMs?
4. When does `-XX:ArchiveClassesAtExit=demo.jsa` execute? At what time is `-XX:SharedArchiveFile=demo.jsa` used?
5. Why must you read `-Xlog:class+load` instead of merely checking whether the `.jsa` file exists?
6. What does the line `demo.GreetingService source: shared objects file (top)` prove?
7. In which preparation step does a static archive differ from a dynamic archive?
8. Which JDK introduced `-XX:+AutoCreateSharedArchive`? Can it be used on Java 10 itself?
9. If you replace the JAR after creating an archive, can you assume the archive is still reusable?
10. Why should you use a JAR instead of loose class directories in the guided archive workflow?
11. When two JVMs share an archive, what memory can be shared and what memory remains private?
12. Why should you not compare a single startup run and claim AppCDS reduces startup by exactly N percent?
13. On newer JDKs, how does AOT cache differ from traditional AppCDS?
14. Should `-Xshare:on` be a default setting in production?
15. When upgrading the JDK or deploying to a different OS/architecture, what must be checked or regenerated?

**Answers:**

1. AppCDS allows additionally archiving **application/library classes**, beyond core JDK classes.
2. The JVM can reuse the pre-prepared class representation in the archive, reducing part of loading/preparation work.
3. No; the heap and per-process mutable state do not automatically become a shared cache.
4. `ArchiveClassesAtExit` creates the archive when the JVM exits appropriately; `SharedArchiveFile` specifies the archive to use on subsequent startups.
5. File existence alone does not prove application classes were loaded from the file or that the archive is compatible.
6. The application class was loaded from the dynamic archive in the tested environment.
7. Static has a separate step to write a class list and then dump; dynamic creates the archive from a run that loaded classes.
8. JDK 19; **not** available in Java 10.
9. No; JAR modification is a key reason to evaluate/regenerate the archive.
10. Current AppCDS workflows have constraints regarding JAR sources and non-empty directories.
11. Eligible read-only metadata/archive pages can be memory-mapped and shared; heap/runtime state remains private.
12. Many variables such as disk cache, JIT, GC, CPU, workload, and default CDS introduce noise; controlled benchmarks are required.
13. AOT cache can hold more types of optimization artifacts, not only class data following the AppCDS model.
14. No; it is a fail-fast mode intended for testing, not recommended for production.
15. Compatibility of JDK build, artifacts, classpath, OS/CPU, and configuration; regenerate cache/archive when needed.

## 18. Current Source References

- **OpenJDK — JEP 310, Application Class-Data Sharing (Java 10 milestone):** https://openjdk.org/jeps/310
- **Oracle — `java` command, Application Class Data Sharing, static/dynamic/auto archives, classpath restrictions, and AOT cache (JDK 25):** https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle — Java Virtual Machine Guide, Class Data Sharing and AppCDS (JDK 25):** https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html
- **Oracle — `java` command AppCDS in JDK 10 (for historical milestone context only, do not use obsolete flags):** https://docs.oracle.com/javase/10/tools/java.htm
- **OpenJDK — JEP 350, Dynamic CDS Archives (JDK 13):** https://openjdk.org/jeps/350
- **Oracle — JDK 19 Release Notes, Automatic Generation of the CDS Archive:** https://www.oracle.com/java/technologies/javase/19all-relnotes.html
- **OpenJDK — JEP 483, Ahead-of-Time Class Loading & Linking (JDK 24):** https://openjdk.org/jeps/483
- **OpenJDK — JEP 514, Ahead-of-Time Command-Line Ergonomics (JDK 25):** https://openjdk.org/jeps/514
- **OpenJDK — JEP 515, Ahead-of-Time Method Profiling (JDK 25):** https://openjdk.org/jeps/515
- **Dev.java — CDS and AppCDS in HotSpot:** https://dev.java/learn/jvm/cps-appcds/

**Conclusion:** AppCDS from **Java 10** makes **application classes** eligible to be included in a CDS archive, helping the JVM start from pre-prepared class data and potentially share read-only metadata across processes. With modern JDKs, you can create **static**, **dynamic**, or **auto-create** archives; verification must rely on class load logs of the application classes themselves, not merely the presence of a `.jsa` file. AppCDS **does not share business objects, does not preserve static state across runs, does not guarantee every workload is faster**, and does not replace newer **AOT cache** optimizations. Choose the mechanism suited to your JDK, keep artifacts/classpath aligned, test real startup, and **do not use obsolete Java 10 commercial/AppCDS flags**.