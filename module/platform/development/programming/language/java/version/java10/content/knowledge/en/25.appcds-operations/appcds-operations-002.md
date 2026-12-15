# Creating a Static AppCDS Archive with `-Xshare:dump` (Java 10+)

## 1. Problem and Lesson Objective

When starting a Java application, the JVM must locate classes, read bytecode from JARs/modules, verify them, and build internal structures before those classes can be used. For applications with many classes or workloads that start repeatedly, part of this work can be done **ahead of time** and stored in a **CDS archive**.

**Application Class-Data Sharing (AppCDS)** extends the Class Data Sharing (CDS) mechanism to store class metadata for application and library classes, not just a core set of JDK classes. AppCDS appeared in **Java 10 via JEP 310**, and the workflow for creating a **static CDS archive** using the **`-Xshare:dump`** option is still described in current Java documentation.

Crucially: `-Xshare:dump` is an **archive creation command**, not a command to launch the application using an archive. To create an archive containing application classes, you typically need to:

1. **Compile/package** the program into a JAR.
2. **Test-run** the application to record the loaded class list (`classlist`).
3. **Dump** the classes in that list into a static archive file (`.jsa`) using `-Xshare:dump`.
4. **Launch** the application with `-XX:SharedArchiveFile=...`.
5. **Inspect class loading logs** to prove application classes are genuinely loaded from the archive, rather than relying merely on the file's existence.

The goal is to understand the mechanism accurately, know how to create and verify an archive, detect when it is not being used, handle classpath/JDK constraints, and know when this static workflow should be weighed against more modern AOT/cache solutions.

**Version note:** Java 10 is the landmark AppCDS milestone, but this lesson uses syntax compatible with JDK 17+ to provide a runnable example. Since **JDK 24+** introduces **AOT cache**, `-Xshare:dump` is neither the only option nor necessarily the best choice for every new application. There is no compelling reason to run an old unsupported JDK 10 solely to use AppCDS mechanisms that still exist in modern JDKs.

## 2. What Are CDS, AppCDS, and `.jsa` Files?

### 2.1. Without CDS

In a run that does not leverage an archive, the JVM must perform class-related steps such as reading bytecode, verification, and building runtime structures. These steps repeat across launches of the same application.

CDS **pre-stores some processed class data** so the JVM can map or load it faster on subsequent runs. It can help reduce startup time and, depending on the environment, benefit footprint/shared memory.

**CDS is not**:

- a mechanism for persisting a database or business state across runs;
- a dump of a live application's Java heap;
- a new JAR file containing all source/bytecode to distribute in place of the original JAR;
- full native compilation like a GraalVM Native Image executable;
- a guarantee of a fixed percentage speedup across every workload.

### 2.2. Default CDS and Application AppCDS

Many modern HotSpot distributions ship with a **default CDS archive**, commonly named `classes.jsa`, containing common JDK classes. Enabling default CDS **does not automatically ensure that business classes in `hello.jar` are in the archive**.

AppCDS targets an application's set of classes. For the archive to actually include `demo.Hello`, an appropriate class list and corresponding archive are required; afterward, verify that `demo.Hello` loads from `shared objects file`.

### 2.3. Static Archive vs. Dynamic Archive

| Criterion | Static Archive with `-Xshare:dump` | Dynamic Archive with `-XX:ArchiveClassesAtExit` |
| --- | --- | --- |
| Creation method | Collects a classlist, then the JVM performs a static dump | JVM writes additional class data when the application exits |
| Class list | Passed via `-XX:SharedClassListFile` | No manual classlist required |
| Relationship to base archive | Static archive can be used standalone with proper config | Dynamic archive builds on top of a base static archive |
| Support in modern JDKs | Still documented in Java 27 | Still supported |
| Operational effort | Explicit control over class list and dump phase | Usually simpler when fine-grained control is unnecessary |

**JDK 13** added dynamic CDS archive creation; **JDK 19** added `-XX:+AutoCreateSharedArchive` to automatically create/recreate archives under certain conditions. Starting with **JDK 24**, the AOT cache has its own training/assembly/runtime model, and newer JDKs add further AOT optimizations. Therefore, when deploying new systems on JDK 25+, **evaluate AOT cache** rather than applying an older AppCDS tutorial by default to every case.

Even so, **static CDS dumping with `-Xshare:dump` remains practical and applicable** when you need controlled static archive creation. That is the scope of this lesson.

## 3. JVM Options Involved in the Workflow

### 3.1. `-Xshare:off`

```bash
java -Xshare:off -cp hello.jar demo.Hello
```

Disables CDS usage for this run. When **recording the loaded class list**, JDK documentation recommends combining `-Xshare:off` to observe the classes actually loaded during the workload.

Do not use `-Xshare:off` in production just because "the archive file already exists." Disabling CDS defeats the purpose of utilizing the archive.

### 3.2. `-XX:DumpLoadedClassList=hello.classlist`

```bash
java -Xshare:off -XX:DumpLoadedClassList=hello.classlist \
     -cp hello.jar demo.Hello
```

This command **runs the actual application** and writes the list of classes loaded by the JVM to `hello.classlist`. This list typically contains both platform classes and application classes.

**Note:** the trailing `\` in the examples is POSIX shell line-continuation syntax. In PowerShell or Windows CMD, put it on a single line:

```powershell
java -Xshare:off -XX:DumpLoadedClassList=hello.classlist -cp hello.jar demo.Hello
```

Only classes loaded during the **collection workload** have a chance to enter the classlist. If a code branch only executes on a specific request or condition, a trivial startup test may omit those branch classes.

### 3.3. `-XX:SharedClassListFile=hello.classlist`

This option specifies the **input classlist for the dump phase**. Normally you do not type all class names by hand: use the file generated by `DumpLoadedClassList` or a reliable profiling workflow with the same format.

A classlist is not a script for the JVM to execute. It describes classes eligible for inclusion in the archive, containing internal names like `demo/Hello` and additional JVM-generated information when needed.

### 3.4. `-Xshare:dump`

```bash
java -Xshare:dump \
     -XX:SharedClassListFile=hello.classlist \
     -XX:SharedArchiveFile=hello.jsa \
     -cp hello.jar
```

This is the **static archive creation phase**. The JVM reads the classlist and suitable class sources and writes `hello.jsa`. The command has no `demo.Hello` at the end because it is **not an invocation of the application's `main`**.

In current JDKs, `-Xshare:dump` defaults to interpreter-only mode during dumping to support archive content determinism. The `java` documentation also notes that `-Xmixed` can shorten dump time for large classlists if the same level of determinism is not needed. That is a **creation-time optimization option**; it does not mean the archive becomes JIT-compiled native code.

### 3.5. `-XX:SharedArchiveFile=hello.jsa`

```bash
java -XX:SharedArchiveFile=hello.jsa \
     -cp hello.jar demo.Hello
```

This is an application run **requesting to use the archive**. The JVM locates and uses eligible classes from `hello.jsa` according to CDS rules.

**Two different roles of the same option:**

- During **dump**, `-XX:SharedArchiveFile` is the **output file path**.
- At **runtime**, `-XX:SharedArchiveFile` is the **archive path to load**.

Do not confuse their meanings just because the option name is identical.

### 3.6. `-Xshare:auto` and `-Xshare:on`

`-Xshare:auto` uses CDS when possible; if the archive cannot be used, the JVM falls back to the normal path. This is the default mode on most modern HotSpot JDKs.

`-Xshare:on` requires CDS to be usable; otherwise, the JVM **exits with an error**. JDK documentation advises using `-Xshare:on` only for testing/diagnostics and **not as a production option**, because a corrupted or incompatible archive can prevent the application from starting.

```bash
# Option used only when testing the archive:
java -Xshare:on -XX:SharedArchiveFile=hello.jsa \
     -cp hello.jar demo.Hello
```

For production, the safer choice is default/`auto` mode paired with appropriate performance monitoring and logging. **Requiring** the archive with `on` differs from **verifying archive usage** via logs: prefer independent verification over turning an optimization into a hard survival condition for the service.

## 4. Complete Operation Diagram

```text
src/demo/Hello.java
       |
       | javac, jar
       v
    hello.jar
       |
       | java -Xshare:off
       | -XX:DumpLoadedClassList=hello.classlist
       v
 hello.classlist
       |
       | java -Xshare:dump
       | -XX:SharedClassListFile=hello.classlist
       | -XX:SharedArchiveFile=hello.jsa
       v
    hello.jsa              (static archive)
       |
       | java -XX:SharedArchiveFile=hello.jsa
       | -Xlog:class+load=info -cp hello.jar demo.Hello
       v
demo.Hello loaded from shared objects file
```

Three common pitfalls:

1. You must have a **JAR for the JVM to load application classes** in both the classlist collection and dump steps. Directly running a single `.java` file is not a good way to demonstrate static AppCDS.
2. Keep the **classpath and JAR sources compatible** between archive creation and archive usage.
3. The archive is only an **optimization resource**. Do not delete the original JAR after creating `.jsa`; the JVM still needs the application classpath and may need to load additional classes not in the archive.

## 5. Standalone Java 17+ Example: Compile, JAR, Dump, and Load Archive

This example uses only Java SE and JDK tools. Create the directory structure:

```text
appcds-demo/
└── src/
    └── demo/
        └── Hello.java
```

Save the code into **`src/demo/Hello.java`**:

```java
package demo;

public final class Hello {
    public static void main(String[] args) {
        System.out.println("AppCDS OK");
    }
}
```

### 5.1. Step A: Create `hello.jar`

From the `appcds-demo` directory, run:

```bash
mkdir -p classes
javac --release 17 -encoding UTF-8 -d classes src/demo/Hello.java
jar --create --file hello.jar -C classes .
```

The `mkdir -p` command is for POSIX shells. If using PowerShell:

```powershell
New-Item -ItemType Directory -Path classes -Force
javac --release 17 -encoding UTF-8 -d classes src/demo/Hello.java
jar --create --file hello.jar -C classes .
```

Check that the JAR contains the class:

```bash
jar --list --file hello.jar
```

The listing includes `demo/Hello.class`. Since we run with `-cp hello.jar demo.Hello`, a `Main-Class` attribute in the JAR manifest is **not needed**. If switching to `java -jar hello.jar`, you must have an appropriate manifest and control the application's classpath properly; do not switch launch modes arbitrarily between phases.

### 5.2. Step B: Collect the Classlist

```bash
java -Xshare:off -XX:DumpLoadedClassList=hello.classlist \
     -cp hello.jar demo.Hello
```

Application stdout:

```text
AppCDS OK
```

The file `hello.classlist` is created. It contains JVM class information and a line referencing `demo/Hello`. You can inspect it using your OS text search tool (e.g., `grep` on POSIX or `Select-String` in PowerShell).

**Why run the application before dumping?** The JVM needs to know **which classes the application actually uses**. For real applications, collect the classlist over a workload representative of startup and critical paths; a classlist generated from too narrow a path will miss classes needing optimization.

### 5.3. Step C: Create the Static Archive with `-Xshare:dump`

```bash
java -Xshare:dump \
     -XX:SharedClassListFile=hello.classlist \
     -XX:SharedArchiveFile=hello.jsa \
     -cp hello.jar
```

Or on a single line usable in PowerShell/CMD/POSIX:

```text
java -Xshare:dump -XX:SharedClassListFile=hello.classlist -XX:SharedArchiveFile=hello.jsa -cp hello.jar
```

**Success indicators:** `hello.jsa` is created with a size greater than 0. **The dump command does not print `AppCDS OK`**, because it does not run `demo.Hello`'s `main`. Exact size and JVM status messages are not constants predictable across JDK versions.

**Actual observation tested on OpenJDK 24.0.2:** the static archive was created successfully with a size of around 10 MB in the test environment. This is only the size for **that example and JDK**, not a required size for AppCDS.

### 5.4. Step D: Launch with the Archive

```bash
java -XX:SharedArchiveFile=hello.jsa \
     -cp hello.jar demo.Hello
```

Stdout:

```text
AppCDS OK
```

This confirms **the program still runs correctly**, but it is **not enough to prove `demo.Hello` was loaded from the archive**. A JVM without CDS enabled can still print that exact same line.

### 5.5. Step E: Verify Classes Actually Load from the Archive

```bash
java -XX:SharedArchiveFile=hello.jsa \
     -Xlog:class+load=info \
     -cp hello.jar demo.Hello
```

This command produces **many log lines**, so do not compare stdout character-by-character. Search for lines containing `demo.Hello` and `source: shared objects file`.

**Key verified log/output excerpt:**

```text
[info][class,load] demo.Hello source: shared objects file
AppCDS OK
```

Actual logs may have a time prefix such as `[0.036s]`. Do not pin timestamps or the order of platform logs in tests. Check only the **target class**:

- class name: `demo.Hello`;
- source: `shared objects file`;
- application: `AppCDS OK`.

On a POSIX shell, you can filter:

```bash
java -XX:SharedArchiveFile=hello.jsa \
     -Xlog:class+load=info -cp hello.jar demo.Hello \
     | grep -E 'demo.Hello|AppCDS OK'
```

In PowerShell:

```powershell
java -XX:SharedArchiveFile=hello.jsa -Xlog:class+load=info -cp hello.jar demo.Hello |
    Select-String -Pattern 'demo.Hello','AppCDS OK'
```

Testing in the OpenJDK 24.0.2 environment confirmed both `hello.classlist` and `hello.jsa` were created, and the line `demo.Hello source: shared objects file` appeared. If the log only says the class came from `file:/.../hello.jar`, investigate because **the class was not actually loaded from the archive** in that run.

## 6. Classpath and JAR File Restrictions

### 6.1. Static AppCDS Requires Proper Class Sources

For the static archive workflow containing application classes, the latest `java` documentation specifies that **the classpath used during collection/dump must contain JARs**, not rely on non-empty `classes/` directories.

**Valid:**

```bash
java -Xshare:dump -XX:SharedClassListFile=hello.classlist \
     -XX:SharedArchiveFile=hello.jsa -cp hello.jar
```

**Not suitable for the static AppCDS exercise:**

```bash
# A non-empty classes/ directory is not a JAR source.
java -Xshare:dump -XX:SharedClassListFile=hello.classlist \
     -XX:SharedArchiveFile=hello.jsa -cp classes/
```

For this reason, the example **compiles and packages into a JAR before collecting the classlist**, rather than stopping at `java -cp classes demo.Hello`.

For applications using multiple JARs, the classpath may look like:

```text
app.jar:lib/a.jar:lib/b.jar        (POSIX)
app.jar;lib\a.jar;lib\b.jar        (Windows)
```

The separator depends on the OS; each classpath entry is a path to a JAR. Use a build tool or deployment script to generate a **stable** classpath instead of relying on expansion with unclear ordering.

### 6.2. Classpath at Dump vs. Runtime

According to Oracle/OpenJDK documentation:

- The classpath used during archive creation must be **identical to or a prefix of** the classpath used at runtime.
- JARs included in the archive **must not have their contents modified** after dumping.
- If the archive and runtime are incompatible, the JVM may ignore the archive or fail to start in strict test mode; check the specific logs.

Example:

```text
DUMP: app.jar:lib/a.jar
RUN : app.jar:lib/a.jar:lib/b.jar
```

A runtime classpath extended with elements at the end can satisfy the **prefix** rule; this does not allow reordering or replacing JARs already present in the prefix segment.

**Do not** use an archive created with `app.jar` and launch by default against a modified `app.jar` assuming the JVM still uses old metadata. In build/deploy pipelines, keep the archive bound to the **exact same artifact set that was dumped**.

### 6.3. Regarding the Module Path

Newer Java versions support CDS for **modular JARs** on the module path; JDK 11 expanded some capabilities beyond the initial AppCDS release. However, **exploded modules** and module options may carry specific restrictions.

If your project runs with `--module-path`/`-m`, consult the **Restrictions on Class Path and Module Path** section of the `java` documentation for the JDK in use; do not mechanically apply `-cp hello.jar demo.Hello` commands to a complex modular application.

## 7. Archive Compatibility with JDK and Environment

### 7.1. A `.jsa` File Is Not a JDK-Independent Artifact

A CDS archive is tied to a **specific JDK build** and carries architecture/OS and creation-time configuration constraints. Therefore, do not:

- create `hello.jsa` on one JDK and move it freely to another JDK;
- upgrade a JDK from an older update to a newer one assuming the archive still fits;
- share a single archive across Windows, Linux, x64, and ARM64 without verification;
- rely solely on `java -version` sharing the same feature number (e.g., both being 25) to conclude compatibility.

**Operational rule:** build the archive in an environment matching where it will run, using the **exact same JDK build and application JARs**, then verify the archive in the real pipeline/deployment. Whenever the JDK binary, patch release, classpath, or JAR contents change, **regenerate and retest the archive**.

### 7.2. Containers and Images

For containers:

1. Pin a base image from a clear source that meets security policy.
2. Build the JAR and CDS archive in an environment using the exact same JDK build.
3. Ensure the archive and JAR are copied into the image at appropriate paths.
4. Use a consistent classpath for both dump and run steps.
5. After updating the base image or JDK, **rebuild the archive** and run a smoke test verifying classes load from the shared archive.
6. Evaluate startup, memory, and archive storage cost compared to an image without AppCDS.

Do not bake an unverified archive into a fixed image and forget to update it after JDK patches.

### 7.3. Access Permissions and Integrity

A CDS archive contains data the JVM uses to speed up class loading. It is an **artifact that needs protection**, not a file for users to edit freely.

- Place the file in a directory with appropriate permissions.
- Do not download untrusted `.jsa` files externally and feed them directly into production.
- Publish archives only through the same release pipeline that verifies JAR/JDK provenance.
- You can use `-XX:+VerifySharedSpaces` when CRC32 checking is needed to detect **accidental corruption** of the archive file; CRC32 is **not a cryptographic signature** and does not replace integrity/provenance verification.

Current Javadoc/launcher guides emphasize that users must prevent unauthorized modification of the archive.

## 8. Failure Scenarios and Root-Cause Analysis

### 8.1. Missing `hello.classlist` File

Check:

- Did the classlist collection run actually start the JVM and exit normally?
- Did the `-XX:DumpLoadedClassList=...` option appear before the main class name?
- Is the destination directory writable?
- Does the classpath have the right JAR and main class?

Note on option placement:

```bash
# Correct: JVM option precedes main class.
java -XX:DumpLoadedClassList=hello.classlist -cp hello.jar demo.Hello
```

If `-XX:DumpLoadedClassList=...` is placed **after** `demo.Hello`, it becomes an **argument to `main(String[] args)`**, no longer a JVM option.

### 8.2. Classlist Exists but Misses Application Classes

Check whether the classlist contains `demo/Hello`. If not, the profiling run may not have loaded the classes needing optimization, or the program uses a launcher/classloader with different behavior.

For real applications, collect the classlist under a **representative workload**, not merely running `--help` or a splash screen. Lazily loaded classes only appear after that feature is actually triggered.

### 8.3. Dump Fails Due to Classpath, Classlist, or Artifacts

Check:

- Does the dump classpath contain only valid JARs?
- Is `hello.classlist` properly formatted and generated in the right environment?
- Was the source JAR modified since the classlist was created?
- Do class names and paths match?
- Is the JVM reporting an unsupported/prohibited classpath or module option?
- Is `hello.jsa` located in a writable directory?

**Do not manually edit an unfamiliar classlist format by blindly deleting metadata lines** without understanding the cause. For normal projects, the safer path is to **re-collect the classlist from the right artifact** and re-dump.

### 8.4. Archive File Exists but Runtime Does Not Use It

This is the most critical failure because **application stdout can still look right**.

Run:

```bash
java -XX:SharedArchiveFile=hello.jsa \
     -Xlog:class+load=info \
     -cp hello.jar demo.Hello
```

Look for `demo.Hello source: shared objects file`. If the class loads from the JAR, inspect CDS logs and check:

- Is the running JDK build identical to the dump build?
- Was the JAR modified, renamed, or moved?
- Does the classpath still have the same order/prefix?
- Did another JVM option disable or restrict CDS?
- Is the archive corrupted or missing read permissions?

You can add `-Xlog:cds=info` or a higher log level while investigating. Do not enable verbose class loading logs by default in production if they generate excessive log volume/noise.

### 8.5. `-Xshare:on` Prevents the JVM from Starting

That is expected for **strict mode**: when the archive cannot be used, startup fails. Do not "fix" this by forcing production to use `on` just to guarantee AppCDS. Use `on` for deliberate fail-fast tests; production should choose a sensible fallback policy and monitor optimization outcomes.

### 8.6. Startup Is Not Significantly Faster

Possible reasons:

- Archived classes represent only a small fraction of total startup cost;
- Workload is dominated by I/O, network, framework initialization, DB connections, TLS, JIT, DI, or business initialization;
- Classlist is too small because the app did not load key classes during the profile run;
- The archive is not actually being used;
- The measurement platform is unstable or results are skewed by OS file cache/JIT warmup.

**Do not claim** that creating an archive automatically reduces startup by 30% or any fixed percentage. Measure under proper **cold startup**, **warm startup**, memory, and process-count scenarios; choose enough iterations for a meaningful comparison.

## 9. Comparing Operational Approaches in Modern JDKs

| Approach | Typical Options | When to Consider |
| --- | --- | --- |
| **Static CDS/AppCDS** | `-Xshare:dump`, `-XX:SharedClassListFile` | Explicitly building a static archive from a classlist; need clear dump control |
| **Dynamic CDS** | `-XX:ArchiveClassesAtExit` | Want to create a supplementary archive at app exit without maintaining a manual classlist |
| **Auto-create CDS** | `-XX:+AutoCreateSharedArchive` | Want the JVM to manage creating/recreating a dynamic archive under supported conditions |
| **JDK AOT cache (JDK 24+)** | `-XX:AOTCacheOutput` and `-XX:AOTCache` | When newer AOT optimizations are needed; review target JDK and build/framework docs |
| **Default CDS** | No custom AppCDS archive needed on many JDKs | Leveraging core JDK classes already in the default CDS archive |

**Compatibility note:** the listed options reflect mechanisms still documented in current Java releases, though **support level and best choice depend on the specific JDK**. Static dump remains a **valid option**, not the default optimal choice for every project.

### 9.1. Why Should AOT Cache Be Considered?

The JDK 27 `java` documentation notes that the AOT cache (introduced in JDK 24) can contain more types of optimization data than traditional CDS, such as pre-prepared classes and heap objects. Newer JDKs continue expanding AOT cache data types and optimizations.

For a new application on JDK 25+, AOT cache may deliver better startup/warm-up. Evaluate it through benchmarks, framework requirements, GC/agent compatibility, and training workflows. However, this is **not** a reason to call `-Xshare:dump` "removed" or non-functional in modern JDKs.

### 9.2. Do Not Transplant New Runtime Configurations Straight Back to Java 10

`-XX:ArchiveClassesAtExit`, `-XX:+AutoCreateSharedArchive`, and AOT cache were added **after Java 10**. If an exercise specifically requires **JDK 10** compatibility, focus on the **classlist → `-Xshare:dump` → `SharedArchiveFile`** flow introduced in JEP 310. On JDK 17+ or 24+, you can consider more convenient options where applicable.

Java 10 is not recommended as a new production runtime in 2026 without a clear active maintenance channel. Studying Java 10 mechanisms on a maintained JDK remains appropriate because the core APIs/flags still exist.

## 10. Operational QA: Exactly What to Check

A solid QA suite does not just check whether `hello.jsa` exists.

| Check | Meaning |
| --- | --- |
| `java --version` / build metadata | Confirms the exact JDK in use |
| `jar --list --file hello.jar` | JAR contains expected classes |
| `hello.classlist` contains `demo/Hello` | Profiling phase actually loaded the application class |
| `-Xshare:dump` exits with code 0 | Archive creation completed |
| `hello.jsa` size is greater than 0 | Artifact was generated |
| Running app with `SharedArchiveFile` prints `AppCDS OK` | Example functionality is intact |
| Log shows `demo.Hello source: shared objects file` | **Proves target class loaded from the archive** |
| Compare startup with/without archive on same workload | Estimates real performance gain |
| Change JDK/JAR and test regeneration | Prevents using stale archives |

### 10.1. Automated Testing Suggestions

In CI:

1. Build the application and record the full JDK version.
2. Run a representative workload to generate the classlist.
3. Dump the archive and check exit code/file size.
4. Run a smoke test with the archive and capture class loading logs.
5. Assert only that **target classes** actually load from `shared objects file`.
6. If the archive is invalid, **mark the optimization job failed** instead of publishing it.
7. Publish the JAR, archive, and JDK build/image metadata as a single artifact set.
8. Regenerate the archive when the pipeline updates the base image/JDK or JAR.

Do not force CI to match the entire `-Xlog:class+load` output verbatim: the log includes many system classes with varying order/timing across JDKs.

### 10.2. Performance Must Be Measured Purposefully

A meaningful conclusion should include:

- median and percentile startup across multiple runs;
- warm vs. cold cache separation where applicable;
- CPU load, I/O, and container memory state;
- identical JDK/JAR, arguments, and workload;
- RSS memory or appropriate footprint metrics if footprint is the goal.

Also account for **build cost, archive size, generation time, and management overhead**. For applications that rarely restart and run long workloads, startup gains may not justify added operational complexity.

## 11. Common Misconceptions

**Misconception 1 — "Calling `java -Xshare:dump` runs the app with AppCDS."**  
False. `dump` creates the archive; the application runs using the archive in a separate command with `-XX:SharedArchiveFile`.

**Misconception 2 — "You only need `hello.jar`, no classlist needed."**  
For the **static AppCDS workflow selecting application classes**, a proper classlist is needed so the JVM knows which classes were loaded. Omitting the classlist may only build a default archive for platform classes without your target business classes.

**Misconception 3 — "Seeing `AppCDS OK` guarantees the archive was used."**  
False. An application running without an archive prints the exact same line. Check class logs for `source: shared objects file`.

**Misconception 4 — "A `.jsa` file can replace the JAR."**  
False. A CDS archive contains optimized class data; the JVM still needs the proper class sources/classpath and may load classes not in the archive.

**Misconception 5 — "An archive built with JDK 24 works with any JDK 25/27."**  
False. Archives depend on the JDK build and environment. Regenerate and retest after relevant changes.

**Misconception 6 — "A classpath with a `classes/` directory is equivalent to a JAR during static dump."**  
False in the workflow described in current launcher docs: non-empty directories have restrictions; use an appropriate JAR for the application.

**Misconception 7 — "`-Xshare:on` is the safest production setting."**  
False. It makes CDS availability a hard startup condition. Documentation recommends using it only for testing.

**Misconception 8 — "CDS is an AOT native compiler."**  
False. CDS reduces class metadata processing work; it does not turn the whole application into a native executable or store all JIT-optimized machine code.

**Misconception 9 — "AppCDS always speeds up startup by a fixed percentage."**  
False. Benefits depend on workload, number of archived classes, mapped data, I/O performance, and many runtime factors.

**Misconception 10 — "Static archives were removed in JDK 27."**  
False. JDK 27 still documents `-Xshare:dump`. However, newer AOT options should be evaluated where appropriate.

## 12. Self-Check Exercises

**Question 1.** To create a static archive from `hello.jar`, what are the two primary input files in the dump step?  
**Answer:** The application JAR containing the classes and `hello.classlist` collected from an appropriate run. `-Xshare:dump` uses `-XX:SharedClassListFile` and `-cp` to reference them and writes `hello.jsa`.

**Question 2.** Why does the classlist collection step include `-Xshare:off`?  
**Answer:** Disables CDS during data collection so classes are genuinely loaded in the workload, allowing a proper classlist to be created for the program.

**Question 3.** Should the main class name `demo.Hello` be added at the end of the `-Xshare:dump` command?  
**Answer:** No. Dump is a JVM archive creation mode; it does not invoke `main()`.

**Question 4.** `hello.jsa` exists and running the app prints `AppCDS OK`. Is that sufficient proof that AppCDS is active?  
**Answer:** Not yet. You must verify the class loading log shows `demo.Hello source: shared objects file` or equivalent CDS signals.

**Question 5.** Should `-Xshare:on` be enabled on every production JVM?  
**Answer:** No. If the archive cannot be used, it can cause the JVM to exit. Use `on` for deliberate testing, while production should have an appropriate fallback policy.

**Question 6.** After updating `hello.jar` or the JDK build, is the old archive guaranteed to work?  
**Answer:** No. You must regenerate and test the archive with the matching JDK/JAR.

**Question 7.** Why package into a JAR before running `-Xshare:dump`?  
**Answer:** Static AppCDS has restrictions on non-empty classpath directories and requires an appropriate JAR source for application classes.

**Question 8.** What is the difference between `SharedClassListFile` and `SharedArchiveFile`?  
**Answer:** `SharedClassListFile` is the **input class list for dumping**; `SharedArchiveFile` is the archive path **written during dump** and **read at runtime**.

**Question 9.** Does AppCDS save every Java object alive during profiling?  
**Answer:** No. Static AppCDS focuses on class data; do not treat it as a snapshot of the entire heap or application state.

**Question 10.** Why should JDK 25+ applications also consider AOT cache?  
**Answer:** The newer AOT cache can store more kinds of optimization data than traditional CDS and aligns with modern tools/frameworks, though it still requires benchmarking and compatibility checks.

## 13. Short Deployment Checklist

- **Build:** Does `hello.jar` contain the right runnable classes?
- **Profile:** Was `hello.classlist` collected with a representative workload and does it include target classes?
- **Dump:** Did `-Xshare:dump` create `hello.jsa` successfully?
- **Run:** Does `-XX:SharedArchiveFile` point to the right archive with the right classpath?
- **Verify:** Does the class load log show `source: shared objects file` for application classes?
- **Compatibility:** Do the JDK build, OS/CPU, JAR, and JVM options align between dump and run?
- **Security:** Does the archive have appropriate access permissions and provenance?
- **Performance:** Do startup/footprint metrics prove a benefit on the real workload?
- **Lifecycle:** Is the archive rebuilt after upgrading the JDK or dependencies?
- **Alternatives:** Have dynamic CDS or AOT cache been considered if running on a newer JDK?

## 14. Key Takeaways

1. **AppCDS debuted in Java 10 (JEP 310)**; the **static archive workflow with `-Xshare:dump` remains in current JDK documentation**.
2. Create an application archive via **JAR → run to collect `classlist` → `-Xshare:dump` writes `.jsa` → run with `SharedArchiveFile`**.
3. `-XX:DumpLoadedClassList` writes loaded classes; `-XX:SharedClassListFile` reads the list at dump time; `-XX:SharedArchiveFile` specifies the archive file at dump/runtime.
4. **Do not equate "archive exists" with "archive is used".** Inspect `-Xlog:class+load=info` and `source: shared objects file` for application classes.
5. Static AppCDS depends on JDK build, JAR/classpath, OS/architecture, and relevant JVM options; **if any change, rebuild and retest**.
6. `-Xshare:on` is for mandatory test verification; production should avoid hard startup dependencies on the archive.
7. AppCDS benefits are **workload-dependent**, with no guarantee of a fixed speedup percentage.
8. JDK 24+ offers **AOT cache**; static AppCDS remains supported as one option among several modern startup optimization mechanisms.

## Official Applicable References

- **OpenJDK JEP 310 — Application Class-Data Sharing**, implemented in JDK 10: https://openjdk.org/jeps/310
- **Java SE 27 — The `java` Command, Application Class Data Sharing**, static archive workflow with `-Xshare:dump`, dynamic archive, classpath restrictions, logging: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **OpenJDK JDK source — `java.md`**, launcher documentation maintained alongside OpenJDK source: https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md
- **Dev.java — CDS and AppCDS in HotSpot**, guide distinguishing static/dynamic CDS: https://dev.java/learn/jvm/cps-appcds/
- **Java SE 27 — Ahead-of-Time Cache**, see the AOT cache section in the `java` manual: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking**, newer optimizations: https://openjdk.org/jeps/483
- **Oracle Java SE 27 — `-XX:+VerifySharedSpaces`**, archive integrity check: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
