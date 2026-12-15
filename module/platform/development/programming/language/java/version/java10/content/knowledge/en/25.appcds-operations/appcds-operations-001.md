# Collecting Class Lists with `-XX:DumpLoadedClassList` When Operating AppCDS (Java 10 and Modern JDKs)

## 1. Objective: Knowing Which Classes the JVM Loaded to Optimize Startup Time

Java applications typically load many classes at startup: classes from the Java runtime, dependency libraries, and the application code itself. Loading, reading, and processing class metadata can contribute to **startup** cost and memory consumption, especially for short-lived services or when multiple JVM processes run concurrently.

**Class Data Sharing (CDS)** allows the JVM to store certain class metadata in a reusable archive. **Application Class Data Sharing (AppCDS)** extends this capability to application and library classes when conditions are met. One way to operate a **manual static CDS archive** is:

1. Run a representative application workload with the `-XX:DumpLoadedClassList=<file>` flag to **record which classes were loaded**.
2. Use the class list file as input to **create a `.jsa` archive**.
3. Launch the application with the archive and verify that some classes are loaded from the **shared objects file**.

Command for step 1:

```bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist \
     -cp app.jar demo.App
```

This command **runs the actual application** `demo.App`, writes the class list to `app.classlist`, and **does not generate a `.jsa` file by itself**.

**This is the core point of the lesson:** `-XX:DumpLoadedClassList` collects a **class list**, not the CDS archive itself; the two file types have different purposes and creation methods.

### Scope and Currency

- AppCDS was introduced into OpenJDK via **JEP 310 (Java 10)** and remains valuable operational knowledge.
- The **`-XX:DumpLoadedClassList` flag is still documented in the JDK 26 `java` launcher** for the manual **static CDS archive** workflow.
- Starting with newer JDKs, simpler options such as **dynamic CDS** and **AOT cache** exist for many scenarios. This lesson distinguishes them clearly and **does not recommend the multi-step workflow as the only or always optimal choice**.
- `-XX:+UseAppCDS` is a flag that has been **obsolete since JDK 11**. **Do not use it in modern commands**.
- For the `-XX:AOTCacheOutput` AOT cache instructions at the end of the lesson, **JDK 25+** is required; do not copy those commands to JDK 17 or 24. The class list collection and static CDS creation workflow in the main sections has been verified with JDK 24.

The illustrated commands are intended for **HotSpot/OpenJDK with CDS support**; do not assume every Java implementation or distribution supports this exact set of JVM flags.

## 2. Learning Outcomes

After this lesson, you can:

1. Explain CDS, AppCDS, and the role of a **class list**.
2. Write the correct syntax `-XX:DumpLoadedClassList=app.classlist` and know where to place JVM options in the `java` command.
3. Understand that **the application must actually run** so the JVM can observe the loaded classes.
4. Distinguish between a `.classlist` class list, a `.jar` JAR, a `.jsa` static archive, and an `.aot` AOT cache.
5. Prepare a demo application and package a JAR so the classpath is suitable for creating a static archive.
6. Confirm that the class list contains both runtime classes and application classes.
7. Create a static CDS archive using `-Xshare:dump`, `-XX:SharedClassListFile`, and `-XX:SharedArchiveFile`.
8. Launch with the archive and inspect `-Xlog:class+load=info`.
9. Understand that a class being **collected into the class list** does not guarantee it will be **included in the archive** or **loaded from the archive**.
10. Know the restrictions related to classpath, JAR changes, JDK builds, custom class loaders, and instrumentation agents.
11. Choose an appropriate approach when an application has multiple initialization branches, varying workloads, or dynamic resources.
12. Identify reasons an archive is not used and distinguish that from application logic errors.
13. Avoid applying old obsolete flags in modern Java.
14. Compare manual class list collection with `-XX:ArchiveClassesAtExit`, `jcmd VM.cds`, and JDK 25+ AOT cache.
15. Design a reliable startup measurement instead of claiming "CDS is always X% faster".

## 3. Four Concepts Not to Confuse

| Concept | Contents | Role |
| --- | --- | --- |
| **Application/JAR** `app.jar` | Application bytecode (and libraries on the corresponding classpath) | Program source executed by the JVM |
| **Class list** `app.classlist` | Record of classes and related information observed during a training run | Input for the static CDS creation process |
| **Static CDS archive** `app.jsa` | CDS data built by the JVM for reuse | Loaded via `-XX:SharedArchiveFile` |
| **AOT cache** `app.aot` | Container of ahead-of-time optimization artifacts on supported JDKs | Another modern startup optimization workflow |

Diagram:

```text
                     app.jar
                        |
                        | 1) java -Xshare:off
                        |    -XX:DumpLoadedClassList=app.classlist
                        v
                 app.classlist
                        |
                        | 2) java -Xshare:dump
                        |    -XX:SharedClassListFile=app.classlist
                        |    -XX:SharedArchiveFile=app.jsa
                        v
                    app.jsa
                        |
                        | 3) java -XX:SharedArchiveFile=app.jsa
                        v
               App starts with CDS
```

**Do not treat the line count of `.classlist` as the number of classes guaranteed to be shared from `.jsa`.** Archiving conditions and class loader handling may cause only a subset of the observed classes to actually be stored or reloaded from the archive.

## 4. Full Syntax of the Class List Collection Step

```bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist \
     -cp app.jar demo.App
```

| Component | Meaning |
| --- | --- |
| `java` | Launches the application with the JVM |
| `-Xshare:off` | Disables using a CDS archive during the **training run** per Oracle's static CDS workflow example |
| `-XX:DumpLoadedClassList=app.classlist` | Sets the file name/path used to record loaded classes |
| `-cp app.jar` | Configures the classpath containing the application JAR |
| `demo.App` | The class containing `main(String[])` to execute |
| `app.classlist` | **Text class list file**, not yet an archive |
| `app.jsa` | The archive to be generated in a **separate** step |

### Place JVM Options Before the Main Class Name

```bash
# Correct: the flag is a JVM launcher option
java -XX:DumpLoadedClassList=app.classlist -cp app.jar demo.App

# Not equivalent:
java -cp app.jar demo.App -XX:DumpLoadedClassList=app.classlist
```

On the second line, values after the main class name are **arguments for the application**. Unless the `main` program interprets them itself, they have no meaning to the JVM; nor will the class list be created as intended.

### Meaning of `-Xshare:off`

In the documented static archive workflow, Oracle uses `-Xshare:off` to run training without using an existing archive. This flag is **not mandatory syntax for every kind of class profiling** and should not be included in a **production run intended to use CDS**, because `-Xshare:off` disables CDS.

In the subsequent step using `app.jsa`, omit `-Xshare:off`; when strict verification is needed, `-Xshare:on` can be used to require archive usage.

### Classlist Path

The value on the right side of `=` can be a path. If it is a relative path like `app.classlist`, the file is written relative to the **working directory** of the `java` command, not necessarily in the same directory as `app.jar` if you run from elsewhere.

Example:

```bash
java -Xshare:off -XX:DumpLoadedClassList=out/app.classlist \
     -cp app.jar demo.App
```

The `out` directory must exist and the process must have write permission. If the path contains spaces, quote the **entire JVM option**:

```bash
java "-XX:DumpLoadedClassList=out dir/app.classlist" \
     -cp app.jar demo.App
```

These examples assume an appropriate JAR and directory already exist. The actual file location is determined by OS/JVM path resolution rules.

## 5. A Java 17+ Program to Observe Class Loading

Create the file **`src/demo/App.java`** with the following content:

```java
package demo;

import java.util.List;

public final class App {
    public static void main(String[] args) {
        var values = List.of("one", "two", "three");
        int total = values.stream().mapToInt(String::length).sum();

        System.out.println("READY total=" + total);
        System.out.println("HELPER=" + Helper.name());
    }
}

final class Helper {
    static String name() {
        return "demo";
    }
}
```

Explanation:

- `package demo;` defines the binary names `demo.App` and `demo.Helper`.
- `List.of(...)` and the stream API create a small workload that uses several Java library classes.
- `Helper.name()` causes the `demo.Helper` class to actually be used.
- Both classes are in the same source file; only `App` is `public`, matching the `App.java` filename requirement.
- The program prints deterministic output without depending on time, network, external files, or the default locale.

When run normally, the exact stdout is:

```text
READY total=11
HELPER=demo
```

The total `11` is the sum of the lengths of `"one"` (3), `"two"` (3), and `"three"` (5). These two lines also appear when the program runs during the class list collection step and when loaded from the static archive.

### Demo Directory Structure

```text
demo-work/
└── src/
    └── demo/
        └── App.java
```

In the commands below, run from the `demo-work` directory. Do not create or modify other project files just to run the example; you can create a temporary working directory if you want to practice safely.

## 6. Compiling and Packaging the JAR

Use JDK 17+ to compile the program:

```bash
javac --release 17 -encoding UTF-8 \
      -d classes src/demo/App.java
jar --create --file app.jar -C classes .
```

In a PowerShell terminal, the two commands can be written one per line without the `\` line-continuation character:

```powershell
javac --release 17 -encoding UTF-8 -d classes src/demo/App.java
jar --create --file app.jar -C classes .
```

Why do we need to create a JAR?

According to Oracle's Java 26 guide for **static CDS archives** using this class list collection workflow, the classpath used in the example contains only **JAR files**. Using `-cp classes` pointing to a directory of `.class` files is not a safe pattern for creating a static archive that includes application classes: **non-empty classpath directories** can cause archive creation to fail or disable archiving for some classes.

With the JAR:

```bash
java -cp app.jar demo.App
```

Result:

```text
READY total=11
HELPER=demo
```

**Test precondition:** `app.jar` must exist and contain `demo/App.class` and `demo/Helper.class`. If compilation fails or the package/main class name differs, fix it before trying AppCDS.

### Why Use `--release 17`?

`--release 17` illustrates compiling with Java 17 API/bytecode compatibility. However, enabling CDS is a **JVM runtime feature at execution time**, not something enabled by `--release 17`.

Compiling with `--release 17` does not guarantee you can use an archive created by a different JDK version. The archive must be compatible with the **JDK and environment** used to load it.

## 7. Collecting the Class List via a Training Run

With `app.jar` in place:

```bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist \
     -cp app.jar demo.App
```

The application runs and prints:

```text
READY total=11
HELPER=demo
```

After the program exits normally, inspect `app.classlist`. The JVM records information about the classes that were actually loaded during execution.

**Do not equate a training run with scanning an entire JAR:** the JVM does not load all classes in libraries by default. A class inside the JAR that was not used on that execution path may **not appear** in the collected list.

### Why Does Training Need to Be Representative of Production?

If an application has multiple paths:

- Starting the server and initializing dependency injection.
- Endpoints that generate reports, write logs, and process JSON.
- Loading plugins or optional features.
- Lazy-loading paths that only execute after the first request.

then a training run only loads classes from the branches actually triggered. If you terminate immediately after the "server started" line without representative requests, the list will be skewed toward bootstrap.

**Designing proper training:**

1. Use the same application artifact and a JVM environment compatible with deployment.
2. Exercise startup flows and typical use cases.
3. Let the application exit in a controlled manner so the JVM finishes writing the class list.
4. Inspect the resulting file and any JVM error messages.
5. Tie the artifact/JDK/configuration version to the class list to avoid accidental reuse in later builds.

Do not try to load every JDK class or every class on the classpath to make the "most complete" list: an overly large class list can produce a bloated archive, increase dump time, and deliver no proportional benefit.

## 8. Reading the Classlist: What You See and What Not to Assume

In the generated file, binary class names typically use internal form with `/` instead of dots `.`:

```text
java/lang/Object
java/lang/String
...
demo/App
demo/Helper
...
```

This is a **abbreviated illustration**, not a complete classlist file or an immutable output. The real file may contain metadata depending on JDK version, class loader, JAR source, IDs, and supporting records for other classes.

**Do not manually edit a JVM-generated classlist as an ordinary text file without understanding the format the JVM uses.** Do not strip metadata or change `demo/App` to `demo.App`: doing so can cause archive creation to fail.

### Quick Check on Linux/macOS

```bash
test -s app.classlist
grep -E '^demo/(App|Helper)([[:space:]]|$)' app.classlist
```

`test -s` checks that the file is non-empty; `grep` finds lines containing the demo class names. `grep` matches may include additional metadata on the same line, so **do not hardcode the entire line**.

### Quick Check in PowerShell

```powershell
Test-Path .\app.classlist
(Get-Item .\app.classlist).Length
Select-String -Path .\app.classlist -Pattern '^demo/(App|Helper)(\s|$)'
```

These commands **read** the generated file; `Test-Path` only tells whether the file exists, while `Length` confirms it has data. `Select-String` finds class names without guessing all loaded classes.

### Do Not Assert a Fixed Classlist Line Count

Even for the same program, the number of loaded classes can vary by:

- JDK build and class libraries.
- Class loader and module configuration.
- Workload, runtime flags, and framework version.
- Lazy initialization, logging, instrumentation, and code paths.
- Differences between the training run and production.

Good tests verify:

- The class list file is created and non-empty.
- Certain application classes known to be used are present.
- Archive creation and loading steps succeed.
- Application behavior does not change.

Do not write unit tests requiring "the classlist must have exactly 1,486 lines" or "every `.class` file in the JAR appears".

## 9. Next Step: Creating a Static CDS Archive from the Class List

Once `app.classlist` exists:

```bash
java -Xshare:dump \
     -XX:SharedArchiveFile=app.jsa \
     -XX:SharedClassListFile=app.classlist \
     -cp app.jar
```

This is a **dump command**, not a command to run `demo.App.main`. The JVM reads the list and creates a **static CDS archive**.

Distinguish the flags:

| Flag | Role |
| --- | --- |
| `-XX:DumpLoadedClassList=...` | **Writes the classlist** while running the application |
| `-XX:SharedClassListFile=...` | **Reads the classlist** to create the archive |
| `-XX:SharedArchiveFile=...` | Specifies the `.jsa` archive path |
| `-Xshare:dump` | JVM mode to **create** a CDS archive |
| `-Xshare:on` | Enables CDS and requires the archive to be usable; useful for QA |
| `-Xshare:off` | Disables CDS, commonly used during class list collection in the documented workflow |

**A very common mistake:** running:

```bash
java -Xshare:dump -XX:DumpLoadedClassList=app.classlist \
     -XX:SharedArchiveFile=app.jsa -cp app.jar
```

expecting `DumpLoadedClassList` to be the option that reads the list. Incorrect; **the input to the dump step is `SharedClassListFile`**.

### Archive Compatibility

Oracle emphasizes:

- The classpath/module path must be compatible between creation time and runtime; for static archives, the creation-time classpath must be the **same classpath or a valid prefix** of the runtime classpath under the documented restrictions.
- JARs used to create the archive **must not be modified** afterward while expecting the old archive to load normally.
- The JDK build and VM options must match; do not copy archives across different releases/JDK builds expecting the JVM to use them.
- Certain module/classloader arrangements or JVMTI instrumentation can prevent classes from being archived or render the archive unusable.

Treat `app.classlist` and `app.jsa` as **artifacts bound to a build and environment**, not generic resources to share arbitrarily across application versions.

### A Static Archive Does Not Necessarily Contain Every Class in the Classlist

CDS has restrictions regarding array classes, classloaders, JAR sources, and metadata validity. A class observed during training is not a **guarantee** that it will be archived. You must verify using logs on replay.

## 10. Running the Application Again with the Archive

```bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar demo.App
```

Business stdout remains:

```text
READY total=11
HELPER=demo
```

The goal of CDS is to improve operational behavior such as startup/memory, **not to change the output of `main`**.

### Enabling Strict Diagnostic Mode

```bash
java -Xshare:on -XX:SharedArchiveFile=app.jsa \
     -cp app.jar demo.App
```

`-Xshare:on` is useful in testing because the JVM can report an error if the archive cannot be used, instead of silently falling back to another path. In actual production, however, the decision to fail-fast or fall back should depend on operational policy. Do not blindly apply `-Xshare:on` to every deployment if a missing archive should not stop the application from starting.

### Verifying Classes Are Loaded from the Shared Archive

```bash
java -Xshare:on -XX:SharedArchiveFile=app.jsa \
     -Xlog:class+load=info \
     -cp app.jar demo.App
```

You will see many class loading log lines. When a demo class is used from the archive, the log may contain lines like:

```text
[...][info][class,load] demo.App source: shared objects file
[...][info][class,load] demo.Helper source: shared objects file
```

**This is an illustrative excerpt**: timestamps, tag formatting, and other log lines vary by runtime. Therefore tests should search for **class identifiers and source strings** rather than comparing the entire log byte-by-byte.

Note the distinction:

- **Line present in `app.classlist`** → the class was observed during training.
- **`app.jsa` file exists** → the archive was created.
- **`source: shared objects file` for the relevant class** → runtime evidence that the class is being loaded from the shared archive.

A test that only checks whether `app.jsa` exists is not sufficient to prove the production application is actually using it.

## 11. Full-Cycle Commands for Linux/macOS

Assuming you have created `src/demo/App.java` and are in the demo directory:

```bash
# 1. Compile
javac --release 17 -encoding UTF-8 -d classes src/demo/App.java

# 2. Package
jar --create --file app.jar -C classes .

# 3. Verify business output
java -cp app.jar demo.App

# 4. Run training and collect class list
java -Xshare:off -XX:DumpLoadedClassList=app.classlist \
     -cp app.jar demo.App

# 5. Check generated file
test -s app.classlist
grep -E '^demo/(App|Helper)([[:space:]]|$)' app.classlist

# 6. Create static archive
java -Xshare:dump -XX:SharedArchiveFile=app.jsa \
     -XX:SharedClassListFile=app.classlist -cp app.jar

# 7. Require archive usage and log class loading
java -Xshare:on -XX:SharedArchiveFile=app.jsa \
     -Xlog:class+load=info -cp app.jar demo.App
```

These commands illustrate **reading/writing build files in an isolated demo directory**. They are not meant to be run at the root of an active project without clearly separating artifacts and write permissions.

### What Not to Do

Do not switch JDK versions between steps 4, 6, and 7 while keeping the old archive; do not modify `app.jar` and only re-run step 7; do not collect the classlist with one classpath and dump the archive with a completely different classpath.

## 12. Equivalent Commands in Windows PowerShell

PowerShell does not use trailing `\` for line continuation. You can enter each command on a single line:

```powershell
javac --release 17 -encoding UTF-8 -d classes src/demo/App.java
jar --create --file app.jar -C classes .

java -cp app.jar demo.App

java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar demo.App

Test-Path .\app.classlist
(Get-Item .\app.classlist).Length
Select-String -Path .\app.classlist -Pattern '^demo/(App|Helper)(\s|$)'

java -Xshare:dump -XX:SharedArchiveFile=app.jsa -XX:SharedClassListFile=app.classlist -cp app.jar

java -Xshare:on -XX:SharedArchiveFile=app.jsa -Xlog:class+load=info -cp app.jar demo.App
```

When run from the working directory containing the JAR and classlist, the relative filenames above must point to the created files.

**Windows warning:** if a `-XX:...=<path>` flag contains spaces, quote the entire JVM argument with `"..."`. If multiple archives are needed in `-XX:SharedArchiveFile`, the Windows delimiter is `;`, whereas Unix-like systems use `:` — do not use another OS's classpath/archive separator.

## 13. A Complete Java Program Does Not "Collect Its Own Classlist"

The `App.java` file in section 5 only executes business logic. It does **not** call any Java API to generate the classlist itself:

```java
System.out.println("READY total=" + total);
System.out.println("HELPER=" + Helper.name());
```

This is the right design: classlist collection belongs in the **JVM launch command**, not in business code.

Do not write a class named `DumpLoadedClassList` or look for a `ClassLoader.dumpLoadedClassList()` method in the Java standard API; this flag is a **HotSpot JVM launcher option**.

### When You Need to Collect Classes Without Modifying Application Code

You typically just add the flag to the startup command in a training environment, such as a container configuration file or test runner script. **Do not enable the classlist collection flag by default in every production session** unless you genuinely need continuous file generation: it is a separate observation/profiling task with overhead and I/O impact.

If you want to identify loaded classes **during an active run**, `-Xlog:class+load=info` can help with diagnostics, but the log **differs in format and purpose** from the classlist that `SharedClassListFile` accepts as input for dumping.

## 14. Choosing a Representative Training Workload: Which Classes Are Useful to Record?

Suppose a service has three groups of classes:

- `BootstrapConfig` and container startup classes.
- `HttpHandler` and JSON serializers that only run when requests arrive.
- `ReportEngine` that only runs when a user requests report generation.

If the training run only starts up and exits, `ReportEngine` may not enter the classlist. That **does not mean the JVM lacks AppCDS support for that class**, only that the workload never caused it to load.

A reasonable testing workflow:

1. Define a **representative workload**: startup + typical requests.
2. Run integration tests that exercise real code paths.
3. Collect the class list from the training JVM process.
4. Check that key classes were observed.
5. Create the archive and rerun with the same compatible artifact/configuration.
6. Measure cold/warm startup and memory.
7. If benefits are lacking, inspect the classlist, archive logs, paths, class loaders, and training representativeness.

**Note:** stuffing a bunch of workloads that never occur at startup into the archive can increase size without delivering practical startup-time benefits. Optimization should be based on measured application behavior, not "the more classes in the file, the better".

## 15. Difference Between Classlist and Class Loading Log Metrics

A classlist helps **create an archive**. Conversely, `-Xlog:class+load=info` helps observe loaded classes and their sources while the JVM runs:

```bash
java -Xlog:class+load=info -cp app.jar demo.App
```

In a normal log, a class may come from a JAR or the runtime image, for example:

```text
[...][info][class,load] demo.App source: file:/.../app.jar
```

When using an archive, the same class may come from:

```text
[...][info][class,load] demo.App source: shared objects file
```

Do not use `-Xlog:class+load` output in place of `app.classlist` for `SharedClassListFile`: the two files are not automatically compatible. Likewise, a classlist is not a startup timing report and does not tell you whether a class **was loaded from the archive on any given run**.

### With Large Logging Output

A single run can print thousands of class loading lines. If you need to save the log:

```bash
java -Xshare:on -XX:SharedArchiveFile=app.jsa \
     -Xlog:class+load=info:file=class-loading.log \
     -cp app.jar demo.App
```

Unified Logging options allow writing logs to a file; business output on stdout can remain strictly the program's two lines. In practice, manage disk usage, access permissions, and retention for diagnostic logs.

## 16. Practical Errors and Limitations

### 16.1. Missing `app.classlist` File

Check the following:

- Was the JVM flag placed **before** the main class name or `-jar`?
- Does the target directory exist and is it writable?
- Did the application actually launch and exit properly?
- Was the process killed or did a JVM warning prevent the file from completing?
- Is a relative path being resolved against a different working directory?
- Does the current JVM support the flag?

**Do not conclude** "no classlist means no classes were loaded" — the application almost certainly had to load classes to run; the error lies in the collection workflow, path, or runtime.

### 16.2. Classlist Missing Expected Classes

Possible reasons:

- The class was not used in the workload.
- The feature is lazy-loaded.
- A custom class loader has special loading mechanics.
- Configuration conditions, reflection, plugins, or application branches were not triggered.
- Certain kinds of classes are not represented/archived the way you expect.

**Do not solve this by assuming every class in the JAR must appear.** Instead, design proper training and observe real execution paths.

### 16.3. Creating the `.jsa` Archive Fails

Common causes:

- `-XX:SharedClassListFile` points to the wrong file.
- The classlist file was generated by an incompatible JDK.
- The classpath contains a non-empty directory in a restricted case.
- The JAR was modified or no longer exists.
- The archive path is not writable.
- JVM options or environment differ from training time.

Read the **actual JVM error** rather than deleting classlist lines you don't understand and retrying; the classlist contains metadata the JVM uses to build the archive.

### 16.4. Archive Exists but Application Still Loads Classes from JAR

The archive may be invalid or skipped, some classes may be ineligible for archiving, paths/flags may mismatch, or a framework classloader may generate a different class copy.

**How to check:** enable `-Xshare:on` in a QA environment and read JVM messages; use `-Xlog:class+load=info` to confirm the **exact target classes** show source `shared objects file`.

### 16.5. Modifying the JAR After Dumping

Do not treat `app.jsa` as an artifact independent of `app.jar`. Changing JAR contents makes the old archive incompatible under the CDS contract. Rebuild the classlist/archive after every change affecting bytecode, classpath, or JDK.

### 16.6. Performance Does Not Improve

CDS optimizes part of class loading, metadata, and memory sharing costs. An application may be dominated by:

- Network/database latency.
- Class initialization and DI framework overhead.
- Configuration I/O and authentication.
- JIT compilation and application warmup.
- Container startup, DNS, and disk cache.

If those other factors dominate, having more shared classes **does not guarantee** a noticeable startup reduction. Measure with an appropriate benchmark rather than calling a classlist "bigger is faster".

## 17. Classpath, Module Path, and Class Loader Restrictions

The JDK 26 `java` launcher documentation describes CDS archive constraints:

- **Classpath and module path must not contain non-empty directories** in the corresponding archive workflow where restricted.
- For the module path, only **modular JARs** are supported; exploded modules have limitations.
- The archive creation classpath must be compatible with runtime; changing a JAR or classpath order can result in non-use or partial use.
- Some options such as `--patch-module`, `--upgrade-module-path`, and `--limit-modules` can disable CDS or cause dump errors.
- Classes loaded via custom class loaders, generated bytecode, or bytecode-transforming agents must be tested for practical compatibility; do not assume all will be archived.
- When integrating frameworks, follow the framework/JDK distribution guidance for packaging and class loading.

**Do not hardcode "just add the flag and it works with any fat JAR".** Many executable/nested JAR packagings have custom class loaders and path layouts; the `-cp app.jar demo.App` example workflow is intentionally simplified and suited for learning the core mechanism.

If you need AppCDS for Spring Boot or another framework, verify the actual JAR paths seen by the JVM, exploded/extracted layouts supported by the framework, and that framework's current documentation.

## 18. Modern CDS Alternatives Without Manual Class List Collection

The `-XX:DumpLoadedClassList` flag **still exists**, though doing all three steps manually is not always worthwhile. Current options:

### 18.1. Dynamic Archive with `-XX:ArchiveClassesAtExit`

In modern HotSpot JDKs:

```bash
java -XX:ArchiveClassesAtExit=app-dynamic.jsa -cp app.jar demo.App
```

The JVM runs the program and can generate a **dynamic CDS archive** upon process exit without requiring you to prepare `app.classlist` and run `-Xshare:dump` manually.

Usage:

```bash
java -XX:SharedArchiveFile=app-dynamic.jsa -cp app.jar demo.App
```

This is a different workflow; do not swap `app-dynamic.jsa` with the text file `app.classlist`. Dynamic archives are typically built on top of a compatible static base archive and have their own limitations/trade-offs.

### 18.2. Creating an Archive with `jcmd VM.cds`

In situations where startup scripts are hard to edit, the `jcmd` tool can instruct a running JVM to dump an archive:

```bash
jcmd <pid> VM.cds static_dump app-static.jsa
```

This is illustrative syntax: `<pid>` must be replaced with the actual process ID, not typed literally. Depending on the dump type, the JVM has additional conditions/flags, especially for dynamic dumps. This approach fits connecting to an already running process; it is not a direct replacement for `-XX:DumpLoadedClassList` in all cases.

### 18.3. Auto-Creating Shared Archives on Supported JDKs

Modern releases like JDK 26 also document:

```bash
java -XX:+AutoCreateSharedArchive \
     -XX:SharedArchiveFile=app-auto.jsa \
     -cp app.jar demo.App
```

This option aims to make archive management more convenient without requiring a manual classlist pass, though it has rules around existing archives, JDK builds, and updates. Only use it when the specific runtime supports it and you have read that deployment version's contract.

**How to choose:** for a focused exercise on "collecting a class list", understanding `DumpLoadedClassList` is essential. For a new project, evaluate automatic/dynamic CDS archive creation or AOT cache depending on your JDK and performance goals.

## 19. JDK 25+ AOT Cache: A New Option Worth Considering

On JDK 25/26, the **Ahead-of-Time (AOT) cache** is documented with:

```bash
# Run only on a JDK that supports -XX:AOTCacheOutput (JDK 25+)
java -XX:AOTCacheOutput=app.aot -cp app.jar demo.App

# Use the cache after successful creation
java -XX:AOTCache=app.aot -cp app.jar demo.App
```

These commands are **examples for JDK 25+**, **not part of the workflow tested on JDK 24**. The `-XX:AOTCacheOutput` flag may report `Unrecognized VM option` on JDK 24, even though AOT caching began rolling out under related JEPs in JDK 24. Always check the exact documentation for your runtime version.

### Why Might an AOT Cache Be More Suitable?

According to JDK 26 documentation, an AOT cache can contain additional optimization artifacts beyond class metadata and is designed for a **training → assembly → production** flow. Static CDS is an earlier mechanism that remains supported, but it does not cover all optimizations the new AOT cache can provide.

**Deployment constraints:**

- The AOT cache depends on JDK release/build, application classpath/JAR configuration, and supported OS/architecture.
- Training must be sufficiently representative with JVM options matching production.
- Rebuild the cache as instructed whenever the application, JDK, or environment changes.
- Use `-Xlog:aot` and appropriate modes when diagnosing whether the cache was used.
- If the runtime lacks `AOTCacheOutput`, **do not hardcode this flag**; use a compatible CDS mechanism or upgrade the JDK in a controlled way.

**Do not confuse `app.aot` with `app.classlist` or `app.jsa`**: they do not share the same format and cannot be used interchangeably by renaming files.

### Quick Selection Table

| Situation | Approach to Consider |
| --- | --- |
| Need to learn class collection using the assigned flag | `-XX:DumpLoadedClassList` then static CDS |
| Need to debug the exact recorded classlist | `DumpLoadedClassList` + inspect contents |
| Need to create a CDS archive without keeping an intermediate classlist | `-XX:ArchiveClassesAtExit` if supported |
| Need to dump an archive from a running process | `jcmd VM.cds` on a suitable JDK and configuration |
| Deploying on modern JDK 25/26 wanting broader AOT optimizations | AOT cache `-XX:AOTCacheOutput` / `-XX:AOTCache` |
| Just need the app to run, haven't measured benefits yet | Can use the JDK's default CDS, measure before customizing |

## 20. Security, File Permissions, and Artifact Reproducibility

Class lists and archives are **operational artifacts** that may reveal information about:

- Application class names and package structure.
- JAR paths/sources and class loader metadata.
- Which modules or features were touched during training.

Do not publish these files openly if they expose internal system structure. Restrict read/write permissions appropriately for build directories and distribute artifacts through a trusted pipeline.

For `.jsa` archive files:

- **Do not allow untrusted sources to modify the archive file** and have production load it.
- Use file permission policies, checksums, and artifact pipeline integrity checks as needed.
- Store the archive and JAR in a versioned location tied to the JDK build and relevant commit/release.
- Remove temporary classlists/archives when no longer needed to prevent confusion and wasted space.

The `java` documentation also covers integrity-checking options such as `-XX:+VerifySharedSpaces`, though these **do not replace** trusted artifact provenance, write permissions, or software supply-chain controls.

## 21. How to Measure AppCDS Effectiveness Accurately

To know whether AppCDS helps your product, define concrete metrics:

1. **Startup latency**: time from invoking the JVM until the application is ready.
2. **Memory footprint**: resident memory, memory mapping/shared pages, and total memory across multiple processes.
3. **Warmup/throughput**: when needed, measure separately to avoid conflating JIT or data-loading costs.
4. **Archive size** and archive build time: build/deploy cost.
5. **Proportion of relevant classes actually loaded from the archive**: verify via Unified Logging.

A sound experiment:

- Use the **same JDK build, classpath, config, and workload** for baseline and archive runs.
- Run enough iterations to reduce noise from disk cache, background processes, or JIT.
- Distinguish **cold start** and **warm start**.
- Do not add `.jsa` creation time to production startup time, but factor it into total pipeline cost.
- Examine distribution metrics (median/p95) rather than just a single fastest run.
- To measure memory sharing across multiple JVMs, measure concurrent processes rather than just a single JVM's heap.

`-XX:DumpLoadedClassList` is **not a performance measurement flag**. It is the class metadata collection step for the static archive workflow; enabling it in a startup benchmark baseline can add overhead and skew the comparison.

## 22. Symptom-Based Troubleshooting

| Symptom | What to Check |
| --- | --- |
| `Unrecognized VM option DumpLoadedClassList` | JVM type, version, HotSpot CDS support |
| `app.classlist` not found | Working directory location, permissions, exit process, flag placed before main |
| `app.classlist` is empty | Did JVM/training error out? Read stderr and process status |
| `demo/App` missing | Did main class run the right JAR? Was file created from the right training run? |
| Classlist has many unfamiliar lines | Normal: includes loaded JDK and dependency classes; do not hardcode line count |
| `-Xshare:dump` reports classpath error | JAR/path, non-empty directories, module flags, classlist metadata |
| `app.jsa` file does not appear | Was `SharedClassListFile` used and archive path writable? Dump exit code? |
| JVM uses JAR instead of `shared objects file` | Was archive loaded, were classes archived, did the JAR change? |
| Running `-Xshare:off` in production sees no benefit | `-Xshare:off` disabled CDS; remove this flag in the usage step |
| After JDK upgrade, app ignores archive | Archive/JDK build mismatch; needs regeneration |
| Fat JAR/framework class loader differs from demo | Check framework docs and actual runtime packaging |
| Startup is not faster | Workload missing key classes, archive not loaded, bottleneck outside class loading |
| `-XX:AOTCacheOutput` unrecognized on JDK 24 | This flag is for JDK 25+, not part of the manual AppCDS workflow |

## 23. Hands-On Exercises and Self-Check

**Question 1.** What kind of file does `-XX:DumpLoadedClassList=app.classlist` generate? Does it create `app.jsa` automatically?

**Question 2.** Which command in this workflow **reads the classlist** to create the static archive?

**Question 3.** Why run the application with a representative workload instead of just scanning every `.class` file in the JAR?

**Question 4.** What does `-Xshare:off` mean in the list collection step? Should this flag be kept when running with the archive?

**Question 5.** `app.classlist` has the line `demo/App`; does that prove `demo.App` was loaded from the shared archive in production?

**Question 6.** How do you confirm a class was loaded from the archive?

**Question 7.** If the classpath contains a non-empty `classes` directory, should it be assumed valid for the static CDS workflow in Oracle's example?

**Question 8.** When the bytecode of `app.jar` changes, should the old `app.jsa` be reused?

**Question 9.** Why shouldn't you assert that a classlist has a fixed number of lines?

**Question 10.** Should `-XX:+UseAppCDS` be added to commands on modern JDKs?

**Question 11.** Which flag creates a dynamic archive without an intermediate classlist on supported runtimes?

**Question 12.** Distinguish `-XX:SharedClassListFile` and `-XX:SharedArchiveFile`.

**Question 13.** Why is `-XX:DumpLoadedClassList` not a startup benchmark metric?

**Question 14.** Should `-XX:AOTCacheOutput` be used in JDK 24?

**Question 15.** Does `java -cp app.jar demo.App -XX:DumpLoadedClassList=...` collect the classlist as intended?

**Question 16.** If `-Xlog:class+load=info` shows `source: file:/.../app.jar`, can you conclude that class loaded from the shared archive?

**Question 17.** When testing AppCDS, why check JVM stderr/exit code instead of only checking if `.jsa` exists?

**Question 18.** Does `-XX:DumpLoadedClassList` record every class inside `app.jar`, even classes that are never loaded?

**Question 19.** Can an archive created on JDK 24 be copied as-is and reliably used on JDK 26?

**Question 20.** When should you consider JDK 25+ AOT cache instead of the manual static CDS workflow?

**Answers:**

1. Generates a **text class list file**; it does not automatically create `.jsa`.
2. `java -Xshare:dump -XX:SharedClassListFile=app.classlist -XX:SharedArchiveFile=app.jsa -cp app.jar`.
3. Because the list is meant to reflect classes **actually loaded** along the execution path; unused classes may not appear.
4. Disables CDS during training to observe classes per the documented workflow; **do not keep it in production** if you want to load the archive.
5. No; that only proves the class was observed during training.
6. Use `-Xlog:class+load=info` and look for `demo.App source: shared objects file` along with archive confirmation logs.
7. No; due to static CDS restrictions, package into a JAR as shown in the example.
8. No; you must regenerate the archive matching the new application build.
9. Because the class count varies by JDK build, workload, framework, and flags.
10. No; that flag has been obsolete since JDK 11+ and is unnecessary for this workflow.
11. `-XX:ArchiveClassesAtExit=app-dynamic.jsa`.
12. `SharedClassListFile` is the **text input**; `SharedArchiveFile` is the **archive path** used during dump or runtime.
13. Because it collects metadata and writes a file, adding overhead; benchmarks should measure baseline/production separately.
14. No. `AOTCacheOutput` does not exist on JDK 24; use a supported JDK such as 25/26.
15. No. Flags after the main class name are application arguments.
16. No; that is the JAR source, not the shared archive.
17. Because the file might be stale/invalid or the dump may have partially failed; confirm exit status and runtime loading.
18. No; only classes loaded during training.
19. No; archives are bound to the JDK release/build, configuration, and JAR.
20. When running on JDK 25/26 and needing a modern AOT workflow with optimization artifacts beyond class metadata, per current documentation.

## 24. Summary and Official References

**Key Takeaways:**

- `-XX:DumpLoadedClassList=<file>` is used **while running the application** to collect classes loaded by the JVM.
- A `.classlist` file is the **input for the archive creation step**; it is not yet a CDS archive and does not guarantee every listed class will be archived.
- Manual flow: **JAR → training/classlist → `-Xshare:dump`/`SharedClassListFile` → `.jsa` → load archive**.
- Run `-Xshare:on` and `-Xlog:class+load=info` for QA to see if classes load from `shared objects file`.
- Check compatibility of JDK, JAR, classpath, and workload, handling archiving errors according to JVM output.
- The flag remains in JDK 26 documentation, though **AOT cache on JDK 25+** and dynamic/auto CDS creation mechanisms are also worth considering depending on needs.
- Do not use `-XX:+UseAppCDS` (obsolete since JDK 11) in new commands.
- Measure startup/memory with separate benchmarks, rather than guessing speed from class list line counts.

**Official and Current Sources:**

1. [Oracle Java SE 26 — The `java` Command / Application Class Data Sharing](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html#application-class-data-sharing): describes classlists, static archives, dynamic archives, logging, classpath restrictions, and AOT cache.
2. [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): Java 10 context and AppCDS goals.
3. [Oracle Java SE 26 — Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html#ahead-of-time-cache): `AOTCache`/`AOTCacheOutput` in current JDKs.
4. [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache background and compatibility conditions.
5. [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simpler AOT cache workflow in JDK 25.
6. [Dev.java — The Java Launcher](https://dev.java/learn/jvm/tools/core/java/): explains `DumpLoadedClassList` and obsolete AppCDS flags in modern JDKs.
