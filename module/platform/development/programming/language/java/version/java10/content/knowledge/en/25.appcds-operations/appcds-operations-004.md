# Specifying an AppCDS Shared Archive with `-XX:SharedArchiveFile` in Java

## Lesson Objectives

**Class Data Sharing (CDS)** is a HotSpot JVM capability that stores metadata and optimized representations of classes into a **shared archive**; compatible JVMs can memory-map this data instead of reloading and transforming all classes from scratch. **Application Class Data Sharing (AppCDS)** extends this mechanism to application and library classes in addition to platform classes.

When specifying **which archive the JVM should use**, the central option is:

~~~text
-XX:SharedArchiveFile=<archive-path.jsa>
~~~

In current JDKs, this option remains supported. It is not a command that "automatically enables/creates every archive", but rather **specifies the CDS archive path for the JVM to load or, in an appropriate dump mode, the archive path to create**. Its interpretation depends on the JVM mode and archive type.

This lesson focuses on operating AppCDS with `-XX:SharedArchiveFile` and uses only knowledge still applicable in modern Java. Primary examples target **JDK 17+**; certain enhancements in newer JDKs are clearly distinguished to avoid misusing options on older releases.

After this lesson, you will be able to:

- Distinguish **default archive**, **static archive**, and **dynamic archive**.
- Know where `-XX:SharedArchiveFile` must be placed in the `java` command.
- Create a dynamic archive via `-XX:ArchiveClassesAtExit` and **reload it** in a subsequent run.
- Create a static archive given a suitable class list and classpath.
- Specify **two archive layers** and distinguish `:` on Linux/macOS from `;` on Windows.
- Understand `-Xshare:auto`, `-Xshare:on`, `-Xshare:off`, and how to verify an archive is actually used.
- Handle incompatible archive errors, JAR/classpath changes, access permissions, security risks, and performance measurement.

## 1. CDS, AppCDS, and `.jsa` Archives

**CDS** allows certain class data to be pre-processed by the JVM and saved in an archive file. When a compatible JVM starts, data in the archive can be mapped into memory, reducing part of class loading overhead and enabling sharing of eligible memory pages across JVM processes.

**AppCDS** expands scope beyond platform classes to include application and library classes that the JVM can store in an archive.

In many modern JDK distributions, a **default CDS archive** is bundled and CDS operates automatically when conditions allow. Therefore, there is no need to create a custom archive solely to get CDS for common JDK classes.

The `.jsa` extension is a **common naming convention** for a shared archive, not a JAR. It cannot replace `app.jar`, does not hold Java code the way a normal JAR holds bytecode, and cannot be executed via `java -jar app.jsa`.

| Concept | Role | Example |
| --- | --- | --- |
| Application JAR | Distributes classes and resources used by the application | `app.jar` |
| Default CDS archive | Shared archive containing platform classes provided by the JDK | `classes.jsa` inside the JDK distribution |
| Static CDS archive | Pre-built archive, usually from a defined class list | `app-static.jsa` |
| Dynamic CDS archive | Archive created from classes actually loaded at runtime, layered on a base archive | `app-dynamic.jsa` |
| `-XX:SharedArchiveFile` | Selects the archive at JVM startup or sets the dump output path in dump mode | `-XX:SharedArchiveFile=app-dynamic.jsa` |
| `-XX:ArchiveClassesAtExit` | Specifies the path to **create a dynamic archive when the application exits** | `-XX:ArchiveClassesAtExit=app-dynamic.jsa` |

Do not confuse `SharedArchiveFile` with `ArchiveClassesAtExit`: **the first primarily selects an archive to use; the second creates a dynamic archive after a run**.

Archives contain data **bound to a compatible JDK build, JVM, and environment**, not a neutral Java storage format usable across all JDKs.

## 2. Core Syntax of `-XX:SharedArchiveFile`

When only one archive needs to be loaded:

~~~bash
java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

Note:

1. `-XX:SharedArchiveFile=...` is a **VM option**, placed **before the main class name** or before `-jar`.
2. `app-dynamic.jsa` is the path to an archive that was **validly created** beforehand.
3. `-cp app.jar` is the **classpath containing runnable code**, not the archive path.
4. `ArchiveDemo` is the class name containing `main(String[])`.
5. Merely passing `-XX:SharedArchiveFile=...` does not prove the JVM used the archive, guarantee all classes are inside it, or generate a class list.

Example when running a JAR with `Main-Class` in its manifest:

~~~bash
java -XX:SharedArchiveFile=/opt/cds/app.jsa -jar /opt/app/app.jar
~~~

This command illustrates **loading** an archive at a fixed path. To succeed, the archive must be compatible with the JDK, JAR, classpath, and relevant conditions present when the archive was created.

### 2.1. Use Absolute Paths to Avoid Working Directory Confusion

~~~bash
java -XX:SharedArchiveFile=/srv/myapp/cds/app.jsa -cp /srv/myapp/app.jar ArchiveDemo
~~~

Relative paths like `app-dynamic.jsa` are resolved against the **Java process's current working directory**. Across IDEs, terminals, service managers, and containers, this directory may differ.

If the path contains spaces, use proper shell quoting. In PowerShell:

~~~powershell
java "-XX:SharedArchiveFile=C:\ProgramData\My App\app.jsa" -cp "C:\Apps\My App\app.jar" ArchiveDemo
~~~

Do not embed quote marks inside the **path value stored in the archive itself**; the shell handles grouping a single argument, while the JVM receives the option string and path.

### 2.2. Do Not Place the Option After the Main Class

~~~bash
# CORRECT: the JVM sees the option
java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo

# WRONG PLACEMENT: this argument goes into main(String[] args)
java -cp app.jar ArchiveDemo -XX:SharedArchiveFile=app-dynamic.jsa
~~~

In the second command, `-XX:SharedArchiveFile` is **not processed by the JVM as a VM option**. It is merely an application argument, which may be silently ignored if `main` does not handle it.

## 3. Modern AppCDS Has Two Archive Creation Approaches

On JDK 17+, two common workflows are:

**A. Dynamic archive — suitable when starting with a specific application.**

1. Run the application once with `-XX:ArchiveClassesAtExit=...`.
2. The JVM writes the dynamic archive when the application exits normally, provided dump conditions are valid.
3. On subsequent launches, pass `-XX:SharedArchiveFile=...` to load the archive.
4. Inspect logs to confirm the archive loaded and which classes came from shared regions.

**B. Static archive — suitable when building from a class list.**

1. Run the application to collect a class list using `-XX:DumpLoadedClassList=...`.
2. Use `-Xshare:dump`, `-XX:SharedClassListFile=...`, and `-XX:SharedArchiveFile=...` to build the archive.
3. Load the archive during real runs using a compatible classpath.
4. Inspect logs and measure startup/footprint.

The dynamic approach usually simplifies the workflow because no separate class list step is required. Static archives are useful when build/deployment pipelines require control over the class list and dumping, though specific JDK restrictions must be observed.

## 4. Java 17+ Example Application Used in Both Workflows

Save the following program as **ArchiveDemo.java**:

~~~java
import java.util.List;

public class ArchiveDemo {
    public static void main(String[] args) {
        int sum = List.of(1, 2, 3, 4, 5)
                .stream()
                .mapToInt(Integer::intValue)
                .sum();

        System.out.println("AppCDS demo: sum=" + sum);
        System.out.println("Java 17+ supported: "
                + (Runtime.version().feature() >= 17));

        Service service = new Service();
        System.out.println(service.message());
    }

    static final class Service {
        String message() {
            return "Service ready";
        }
    }
}
~~~

The program uses standard APIs without depending on current time or default charset. Compile to class files and package into a JAR:

~~~bash
mkdir classes
javac -d classes ArchiveDemo.java
jar --create --file app.jar -C classes .
java -cp app.jar ArchiveDemo
~~~

Application output on Java 17+:

~~~text
AppCDS demo: sum=15
Java 17+ supported: true
Service ready
~~~

Both `ArchiveDemo.class` and `ArchiveDemo$Service.class` are packaged into the JAR by `jar -C classes .`. Packaging application classes into a JAR makes it easy to control the **classpath** for dump and runtime; with AppCDS on JDK 17, avoid using an unpackaged class directory as the primary target for the static archive flow.

This code does not query CDS status directly (Java SE has no universal `System.out.println(isAppCdsEnabled())` method). To confirm the archive is in use, **read the JVM logs** rather than relying solely on the three stdout lines.

**Testing distinction:** This is a standard Java example with deterministic code output. Archive creation/loading commands are JVM administration commands; their availability and log content depend on the JDK/VM and environment. Do not assume any given terminal already has a pre-built archive.

## 5. Workflow 1: Creating and Loading a Dynamic Archive with `SharedArchiveFile`

### Step 1 — Run Once to Create the Archive

~~~bash
java -XX:ArchiveClassesAtExit=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

During this run:

- The application executes `main` as normal.
- The JVM tracks eligible loaded classes and attempts to write `app-dynamic.jsa` upon exit.
- A dynamic archive **relies on a base archive**. If no custom base is specified, the JDK typically uses its bundled **default CDS archive** as the base layer.
- Write permissions to the archive location and sufficient disk space are required.
- Successful file creation also depends on exit handling and JDK support conditions; do not rely solely on the application's exit code to declare the file complete.

`ArchiveClassesAtExit` is a **dynamic archive creation command**, not a directive declaring a path to reuse across all subsequent runs. After completion, configure the runtime path at actual startup.

### Step 2 — Subsequent Run Using the Created Archive

~~~bash
java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

This is the heart of the lesson: `-XX:SharedArchiveFile` asks the JVM to use the **specified archive**, rather than only using the default archive when possible.

### Step 3 — Inspect CDS Logs

~~~bash
java -Xlog:cds=info -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

To inspect the loading source of each class:

~~~bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

Logs may include details about classes coming from **shared objects file**. Do not treat a full log snippet in documentation as fixed: memory addresses, paths, class counts, line formats, and loading order can vary by JDK version, OS, and application class set.

**How to read it:** only when logs confirm the archive opened and target classes loaded from the shared archive do you have evidence AppCDS is actually in use. **A `.jsa` file existing** or **the program printing expected stdout** is not enough.

### When a Dynamic Dump Produces a Small Archive

Dynamic archives typically only need to store classes **not already in the base archive**, reducing duplication. A tiny program may load mostly standard classes already in the base and add little new data; archive size or added class count does not necessarily scale with source code size.

If an application uses reflection, frameworks, or plugins that trigger classes only in rare branches, **run a representative scenario** during the dump run. An archive cannot reduce costs for classes never discovered and validly stored during creation.

## 6. Workflow 2: Creating a Static Archive with `-Xshare:dump`

Static archives work with `-XX:SharedArchiveFile` through explicit steps.

### Step 1 — Record the List of Loaded Classes

~~~bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar ArchiveDemo
~~~

In this workflow, `app.classlist` is a **text file containing the class list** generated by the JVM; it is **not** a `.jsa` archive.

Note when creating a static archive per JDK 17 guidance: the classpath supplied to the dump process should consist of **JARs**. Do not rely on a directory of compiled classes such as `classes/` to demonstrate this workflow.

### Step 2 — Create the Static Shared Archive

~~~bash
java -Xshare:dump -XX:SharedArchiveFile=app-static.jsa -XX:SharedClassListFile=app.classlist -cp app.jar
~~~

Here:

- `-Xshare:dump` switches the JVM into **static archive creation mode**, without running `ArchiveDemo.main`.
- `-XX:SharedClassListFile` points to the **class list**.
- `-XX:SharedArchiveFile=app-static.jsa` specifies the **output archive to write**.
- `-cp app.jar` helps the JVM locate application classes during dumping.

This is why the statement "`SharedArchiveFile` is only for loading archives" is **incomplete**: in `-Xshare:dump` mode, this same option specifies the **write destination for the static archive**.

### Step 3 — Load the Static Archive at Runtime

~~~bash
java -XX:SharedArchiveFile=app-static.jsa -cp app.jar ArchiveDemo
~~~

To observe class loading:

~~~bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app-static.jsa -cp app.jar ArchiveDemo
~~~

The `app.jar` at archive creation and at runtime must align in contents/classpath under JDK rules. Do not replace the JAR while keeping the old archive as if it automatically reflects new code.

### Why Create a Class List?

A static dump needs to know which classes to store. Collecting `DumpLoadedClassList` in a real run captures application and library classes loaded by that scenario; however, it **does not prove** all classes of all features were stored. If application startup behavior changes, the loaded class set may differ.

For complex applications, the classpath and class loading mechanics (class loaders, modules, agents, instrumentation) can affect shareability; consult the guide for your specific JDK and test with the real application.

## 7. Using One or Two Archives: Static Base and Dynamic Top

JDK 17+ supports a model of **up to two archive layers**: a static archive as **base**, and a dynamic archive layered on top.

General form on **Linux/macOS**:

~~~bash
java -XX:SharedArchiveFile=base.jsa:app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

On **Windows**, the separator between two archives is a **semicolon** `;`, not a colon:

~~~powershell
java "-XX:SharedArchiveFile=base.jsa;app-dynamic.jsa" -cp app.jar ArchiveDemo
~~~

This difference easily causes confusion when porting startup commands across operating systems. For example, `C:\cds\base.jsa;C:\cds\app-dynamic.jsa` contains `:` in Windows drive letters, yet **the separator between the two archives remains `;`**.

### 7.1. Layer Order Matters

- **Base** is typically a static archive holding foundational classes.
- **Top** is a dynamic archive holding additional classes.
- A dynamic archive is built against **a specific base**, so you cannot arbitrarily swap the base with another archive and expect compatibility.

Example workflow:

~~~bash
java -XX:SharedArchiveFile=base.jsa -XX:ArchiveClassesAtExit=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

Then run on Linux/macOS:

~~~bash
java -XX:SharedArchiveFile=base.jsa:app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

On Windows:

~~~powershell
java "-XX:SharedArchiveFile=base.jsa;app-dynamic.jsa" -cp app.jar ArchiveDemo
~~~

This assumes `base.jsa` is a **valid pre-built base archive**, not a filename present by default. The example in section 5 needed no separate base because it used the **default CDS archive**.

### 7.2. Why Can You Often Specify Only the Dynamic Archive?

A dynamic archive can record information about the base archive used during creation. Therefore, with a valid dynamic archive built on an appropriate base, in many cases you only need:

~~~bash
java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

The JVM reads the archive metadata to locate the corresponding base. If the dynamic archive was built against the JDK's **default CDS archive**, a matching runtime can automatically use that JDK's default base path.

Do not assume you can move a dynamic archive to any machine/JDK and every base will be found automatically. When using a **custom base**, base path and compatibility remain operational requirements.

## 8. `-Xshare:auto`, `-Xshare:on`, and `-Xshare:off`

`-XX:SharedArchiveFile` **selects the archive**; `-Xshare` controls the **CDS usage policy**.

| Option | Meaning | When to Use |
| --- | --- | --- |
| `-Xshare:auto` | Attempts to use CDS when the environment allows | Default/appropriate behavior for most applications when enforcement is not desired |
| `-Xshare:on` | Requires CDS unconditionally; JVM can exit with an error if unusable | **Testing/diagnostics**, should not be forced in production |
| `-Xshare:off` | Does not use CDS | Baseline measurement, ruling out CDS issues while debugging |
| Omit `-Xshare` | Usually relies on the current JVM's default behavior | Most production runs |

Oracle warns that `-Xshare:on` is **for testing only**: an archive may fail to load due to VM parameter or JDK changes; in enforced mode, the JVM can **terminate right at startup**. Do not use `-Xshare:on` as a default speedup setting in production.

Example baseline without CDS:

~~~bash
java -Xshare:off -cp app.jar ArchiveDemo
~~~

Example using CDS when suitable:

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

Example **for QA only** to detect unshareable configurations:

~~~bash
java -Xshare:on -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

If the archive is missing or incompatible, `-Xshare:on` makes the error obvious through a **failed startup**; do not predict exact error wording or exit codes across all JDKs. With `-Xshare:auto`, depending on error type and runtime policy, the JVM may run without the archive; **always check actual logs and status** rather than assuming fallback occurs for every misconfiguration.

## 9. Verifying That the Archive Is Actually Used

Do not confirm success solely based on:

- `app-dynamic.jsa` existing on disk.
- `java` printing `AppCDS demo: sum=15` correctly.
- The `-XX:SharedArchiveFile` flag appearing in the startup script.
- Logs merely stating CDS is enabled in config without showing the archive loaded properly.

**Better evidence** is JVM logging for CDS and class loading.

### 9.1. High-Level CDS Logging

~~~bash
java -Xlog:cds=info -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

`-Xlog:cds=info` uses **JVM Unified Logging**. Depending on the JDK, logs indicate the archive file, data regions, and mapping activity or rejection reasons.

### 9.2. Class Loading Logging

~~~bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo
~~~

JDK versions can print class loading lines containing forms like:

~~~text
[class,load] ... source: shared objects file
~~~

This is an **identification pattern**, not strictly formatted full stdout. Not every loaded class must show as coming from the shared archive, because only eligible classes stored during the dump are included.

### 9.3. Comparing Against the Same Application with CDS Disabled

~~~bash
java -Xshare:off -Xlog:class+load=info -cp app.jar ArchiveDemo
~~~

When CDS is off, classes do not load from the shared archive, even though business logic and `main` output must still match. Comparing both runs isolates **CDS effects** from **functional output**.

When logs are noisy, filter by application class or `cds` tag; do not stream full class-load logs into default production telemetry because it increases I/O and log volume.

## 10. Mandatory Compatibility Conditions to Keep in Mind

A CDS archive is not a cache usable across arbitrary environments. Creation/loading conditions can be affected by:

| Factor | Impact | Operational Practice |
| --- | --- | --- |
| **JDK build/runtime** | Archive may be rejected when changing JDK builds | Treat archive as bound to a specific runtime; rebuild on JDK upgrades |
| **Architecture and JVM** | Shared data depends on implementation/platform | Do not copy arbitrarily across different OS/CPU/JVMs |
| **Classpath/JAR** | Classpath at dump and runtime must be compatible | Keep classpath stable; regenerate archive after JAR updates |
| **Modified JAR** | Stored classes may no longer match | Update the archive alongside the application version |
| **Module/classpath options** | Some options disable CDS or limit shareable classes | Read constraints for the target JDK |
| **Base archive** | Dynamic top depends on the base used during creation | Release base/top consistently |
| **File/dir permissions** | JVM must read archive at runtime, write at dump | Configure sensible ownership and permissions |
| **Container images** | Paths, JDK/JAR, or filesystem may change across images | Build archive in matching image/build and check paths after deploy |

Specifically, the JDK 17 `java` guide lists several restrictions:

- **Do not** use a classpath/module path containing **non-empty directories** in ways unsupported by CDS in the documented workflow.
- When building a static archive for an application, the classpath should use **JARs**.
- The runtime classpath must equal or have as a prefix the dump-time classpath per JDK rules.
- Modifying a JAR on the classpath or module path after dumping can prevent the archive from loading.
- Options such as `--upgrade-module-path`, `--patch-module`, and `--limit-modules` disable CDS in cases documented by JDK 17.

**Do not turn JDK 17 restrictions into immutable claims for all future JDKs**: newer releases can adjust rules. Always consult documentation for the **actual JDK** to decide flags, classpaths, and archive loading behavior.

### Avoid Unintended Classpath Wildcard Variations

~~~bash
java -cp "lib/*" ArchiveDemo
~~~

Wildcards may be expanded by the launcher into a JAR list in an unspecified order. If dump time and runtime observe different JAR sets or orders, the archive may be rejected or fail to provide expected benefits.

To keep AppCDS reliable in production, pin **JAR/classpath artifacts** per release version and synchronize them with the archive.

## 11. Container and Multi-Process Deployment Scenarios

AppCDS is useful when a system launches multiple JVMs running the same application version, or when optimizing startup of a Java service. Practical guidelines:

1. **Create the archive during build or rollout preparation** using the same JDK and JARs as the runtime environment.
2. Place the archive at a **read-only** path for production application processes if runtime generation is unnecessary.
3. Ensure multiple instances see an archive compatible with their runtime.
4. Keep the startup command explicit, for example:
   ~~~bash
   java -XX:SharedArchiveFile=/opt/app/cds/app.jsa -cp /opt/app/app.jar ArchiveDemo
   ~~~
5. When upgrading the JDK or JAR, release a new versioned archive; avoid modifying an archive file currently in use.
6. Measure startup and memory before/after; do not treat "having an archive" as a guarantee for every workload.

When using container images, a shared archive is tied to the **specific JDK build** inside the image. If a deployment switches to another JDK update while still mounting an old archive from a shared volume, the JVM may fail to load it. Version archives alongside the JDK/application or regenerate them as part of the release pipeline.

**Creating a dynamic archive at container shutdown** with `ArchiveClassesAtExit` can be impractical when container filesystems are ephemeral, processes are killed abruptly, or write permissions are absent. For stable deployments, prefer preparing archives via controlled pipelines rather than expecting every new pod to generate its own archive on first exit.

## 12. How to Measure Performance Properly

AppCDS is designed to improve **startup time** and can reduce shared **footprint** across JVMs. Actual gains depend on the application, classpath size, number of loaded classes, OS page cache, memory, JDK, and packaging method.

A minimal measurement setup:

| Case | Command | Purpose |
| --- | --- | --- |
| No CDS | `java -Xshare:off -cp app.jar ArchiveDemo` | Baseline |
| Default CDS | `java -Xshare:auto -cp app.jar ArchiveDemo` | Effect of built-in JDK archive |
| Custom AppCDS | `java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo` | Effect of application archive |
| AppCDS + logs | `java -Xlog:cds=info -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar ArchiveDemo` | Confirm archive loading; do not use for main timing |

Best practices:

- Run multiple iterations, distinguishing **cold filesystem cache** from **warm cache**, keeping JDK/JVM options identical.
- Measure until the process reaches **application ready** if optimizing service startup, not just a trivial `main` runtime.
- For memory, inspect RSS/PSS and **pages shared across processes**, not just `heap used`.
- Disable `class+load=info` logging during primary benchmarks, because logging adds overhead.
- Keep data, JAR paths, and I/O conditions identical across groups.
- Verify the archive actually loaded before interpreting benchmark differences.

An archive consumes extra disk space and adds build/deploy cost; performance gains are not always significant. Base AppCDS adoption decisions on measurements of the **real application**, not toy examples.

## 13. Troubleshooting and Frequently Asked Questions

### Error: Archive Not Found

Cause: relative path resolved against a different working directory; file not yet created; mount/volume missing.

Resolution: verify the file is in the expected place with read permissions and check the actual working directory; use absolute paths when needed. **Do not** create an empty `.jsa` file to "fix" the error.

### Error: Archive Created by a Different JDK

Cause: the archive contains data tied to a JVM build. Using an archive created by another JDK, even just a different update release, can cause loading to fail.

Resolution: rebuild the archive on the currently deployed JDK/application; do not patch archive bytes or rename files to mask the mismatch.

### Error: JAR/Classpath Changed

Cause: classpath entries, JARs, or JAR contents differ from dump time; CDS constraints are no longer met.

Resolution: build the archive as an artifact of the exact application version and verify a consistent startup command. Do not reuse old archives unconditionally.

### Error: Base for Dynamic Archive Not Found

Cause: the dynamic archive references a base that is no longer compatible or accessible.

Resolution: recreate the dynamic archive from a valid base and control base path moves/renames; with a custom base, both archives can be specified together using the OS separator.

### Error: `-Xshare:on` Prevents Application Startup

This can be **intentional behavior of strict mode** when CDS cannot be used. Do not resolve this by moving every production service to `-Xshare:on`; use `-Xshare:auto` or default JVM policy and logs to diagnose.

### Error: Archive Exists but Performance Does Not Improve

Possible causes: only classes with little startup impact were stored; application is network-, database-, JIT-, or initialization-bound; warm/cold cache conditions were uncontrolled; or the archive was not actually loaded.

Resolution: inspect logs, check the classlist/dynamic dump scenario, and re-measure startup with a representative workload and clear baseline.

### Error: Application Classes Do Not Appear in Shared Archive Logs

Not all classes are saved/shared. A class might not have been loaded at dump time, might sit on an unsupported classpath entry, or might face class loader/agent constraints. Inspect `-Xlog:class+load=info` and JDK CDS details rather than concluding the archive is completely broken from a single unshared class.

## 14. Archive Security and Trustworthiness

A shared archive is an artifact read by the JVM at a critical phase of startup. Do not treat it as a harmless cache that untrusted users are allowed to modify.

- Accept archives only from **trusted build/deploy sources**.
- Set proper read/write permissions; service processes usually do not need **write/modify access to released archives**.
- Verify checksums/signatures at release time when supply-chain security is required.
- Do not rely on `-XX:+VerifySharedSpaces` as a cryptographic security mechanism: it performs **CRC32** integrity checks useful for catching accidental corruption, not proving who built the archive.
- If an archive is invalid, do not force the JVM to use it to "preserve performance"; prioritize correctness, startability, and operational stability.

When an archive is shared across multiple JVMs, do not overwrite an active file arbitrarily. Release a new archive with a versioned name/path and switch startup scripts in a controlled deployment.

## 15. Features in Newer JDKs: Do Not Confuse with Java 17 Guidance

`-XX:SharedArchiveFile` remains documented in the **JDK 25** `java` manual. Newer JDKs also add conveniences around startup caching/optimization:

- On JDKs supporting `-XX:+AutoCreateSharedArchive`, it can be paired with `-XX:SharedArchiveFile=...` to automatically create/load a dynamic archive under corresponding conditions. **Do not include this flag in JDK 17 examples**, as it is not part of the standard Java 17 documented workflow.
- Newer JDKs have dedicated **AOT cache** mechanisms with different capabilities and goals. Choose according to documentation for the **exact JDK version**; do not assume all CDS archives and AOT caches share the same format or startup flags.

Example from JDK 25 docs (use only if supported by the current JDK):

~~~bash
java -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=app-auto.jsa -cp app.jar ArchiveDemo
~~~

Per JDK 25 documentation, if a suitable archive already exists, the JVM uses it; if not, the JVM can create one at application exit; if the JDK build changes, regeneration rules also apply regarding prior archive versions. Do not project this behavior onto JDK 17.

**Takeaway for the Java 10 lesson:** the stable, current, and clearly demonstrable option on Java 17+ remains **`-XX:SharedArchiveFile` to load a pre-built archive**, paired with dynamic dump (`ArchiveClassesAtExit`) or static dump (`-Xshare:dump`) as needed.

## 16. Self-Check Exercises

### Exercise 1 — Identify the Correct Option

Choose the command that loads a validly created dynamic archive:

~~~bash
# A
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar ArchiveDemo

# B
java -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveDemo

# C
java -cp app.jar ArchiveDemo -XX:SharedArchiveFile=app.jsa
~~~

**Answer: B.** A is the mode to **create** an archive at exit, and C places the option after the main class so it becomes only an application argument.

### Exercise 2 — What Does Static Dump Need?

~~~bash
java -Xshare:dump -XX:SharedClassListFile=app.classlist -XX:SharedArchiveFile=app-static.jsa -cp app.jar
~~~

Question: How do `app.classlist` and `app-static.jsa` differ?

**Answer:** `app.classlist` is the **input class list**, whereas `app-static.jsa` is the **archive generated by the JVM** in `-Xshare:dump` mode.

### Exercise 3 — Which Separator Does Windows Use?

You need to load base `base.jsa` and dynamic `top.jsa` in Windows PowerShell.

**Answer:**

~~~powershell
java "-XX:SharedArchiveFile=base.jsa;top.jsa" -cp app.jar ArchiveDemo
~~~

A semicolon `;` separates the two archives. On Linux/macOS, use `base.jsa:top.jsa`.

### Exercise 4 — Missing Archive with `-Xshare:on`

A service runs with `-Xshare:on` and the archive is replaced with an incompatible one. Can you expect the JVM to always skip the archive and start up anyway?

**Answer:** No. `-Xshare:on` requires CDS; if it cannot be used, the JVM can report an error and exit. Use it for testing/diagnostics, not as a safe enforcement mode in production.

### Exercise 5 — Verifying Success

A command prints:

~~~text
AppCDS demo: sum=15
Java 17+ supported: true
Service ready
~~~

Is this sufficient proof that AppCDS is enabled and an application class was loaded from the archive?

**Answer:** No. That is functional stdout; you must inspect **CDS logging** and class-loading logs or appropriate measurements. An application prints the exact same output when CDS is disabled.

### Exercise 6 — Changing JDK or JAR

An archive is dumped during image build with JDK A and `app.jar` version X. After deployment, the image runs JDK B and `app.jar` version Y while keeping the old archive. What must be done?

**Answer:** Treat the archive as an **artifact bound to the JDK and application**, and regenerate/re-verify it for the new image. Old class data is not guaranteed valid even if both JDKs share the same feature version.

### Exercise 7 — Classes Not Yet Loaded

During a dynamic dump run, an admin screen only opens after login, so its classes were not loaded. Can you claim all admin screen classes are already in `app-dynamic.jsa`?

**Answer:** No. Dynamic dumping is based on classes loaded and eligible during the archive-creation run. To expand class coverage, you need a representative class-loading scenario or another supported archive preparation approach.

## 17. Quick Recap and Standard References

- **`-XX:SharedArchiveFile=<path>`** selects the CDS archive path; in static dump mode it also specifies the **write destination**.
- **Dynamic**: prepare with `-XX:ArchiveClassesAtExit=...`, run afterward with `-XX:SharedArchiveFile=...`.
- **Static**: `DumpLoadedClassList` → `-Xshare:dump` with `SharedClassListFile` and `SharedArchiveFile` → run with `SharedArchiveFile`.
- When using two layers: **static base + dynamic top**. Use `:` on Linux/macOS, `;` on Windows.
- **`-Xshare:auto`** allows CDS when suitable; **`-Xshare:on`** is for strict testing; **`-Xshare:off`** is for baseline/debugging.
- Verify using `-Xlog:cds=info` and `-Xlog:class+load=info` instead of merely checking file existence.
- Archives are tied to a **compatible JDK build, JAR/classpath, and environment**; changing them requires verification or regeneration.
- Newer features like `AutoCreateSharedArchive` must be used according to the **actual JDK**, not added blindly to Java 17 commands.
- AppCDS is an **operational optimization**, not a security mechanism, not a JAR replacement, and not a promise of faster startup in every application.

Official and actively maintained sources:

1. [Java SE 17 — The java Command, Application Class Data Sharing](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html#application-class-data-sharing): `SharedArchiveFile` syntax, static/dynamic dump, classpath, logging.
2. [Java SE 17 — Class Data Sharing](https://docs.oracle.com/en/java/javase/17/vm/class-data-sharing.html): CDS goals and `-Xshare` modes.
3. [Java SE 25 — The java Command, AppCDS/AutoCreateSharedArchive](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#application-class-data-sharing): enduring APIs/options and improvements across newer JDKs.
4. [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): foundation of AppCDS.
5. [OpenJDK JEP 350 — Dynamic CDS Archives](https://openjdk.org/jeps/350): foundation of dynamic archives.
6. [dev.java — Java launcher, Dynamic CDS archive](https://dev.java/learn/jvm/tools/core/java/): workflow guidance from the official Java learning site.

**Conclusion:** `-XX:SharedArchiveFile` is how you specify **the exact AppCDS/CDS archive the JVM will use**. To operate it successfully, providing a filename alone is not enough: you must **create the archive properly, keep the JDK/JAR/classpath compatible, place the option before the main class, verify logs at runtime, and manage the archive lifecycle across deployments**.
