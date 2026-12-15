# Java 10 — Impact of JDK, Architecture, and Application Inputs on the AppCDS Shared Archive

## 1. Objectives and Scope

**Application Class-Data Sharing (AppCDS)** enables the JVM to save part of the information about loaded Java classes into a **shared archive**, so subsequent application startups can reuse pre-prepared class data. This feature was extended to application classes in **Java 10** via **JEP 310 — Application Class-Data Sharing**. The underlying **Class Data Sharing (CDS)** mechanism existed earlier and remains used on modern JDKs.

An AppCDS archive **is not a JAR, not a full memory snapshot, and not an artifact freely copyable across arbitrary JVMs**. Its validity depends primarily on:

1. **The JDK creating and using the archive**: version, build, distribution/runtime image, JVM options affecting data structures;
2. **Operating system and CPU architecture**: binary format, architecture, memory data layout, virtual machine configuration;
3. **Application inputs**: JAR/classpath/module path, list of classes actually loaded, how the application is launched, and options interfering with class loading/linking.

For instance, an archive created with a JDK build on Windows x64 and a specific `app.jar` **must not be treated as a universal valid cache file** to carry over verbatim to Linux ARM64 or an updated JDK. Likewise, modifying a JAR while keeping the same name and path can render the archive unusable.

This lesson answers practical questions:

- Why does **identical Java bytecode** still fail to share a cache across two JDK builds?
- What is the impact of updating a JAR at the **same path**?
- Is having `java -version` share the same FEATURE number enough?
- How do `-cp` and `--module-path` differ in compatibility rules?
- Do different application arguments during **training** invalidate the archive, or merely alter which classes are recorded?
- How can you tell whether classes are loaded from the archive rather than the JAR?
- When an archive is invalid, how should production handle it?
- JDK 24+ has **AOT cache**; what is the relationship between it and traditional AppCDS?

**Era boundary:** only teach mechanisms **still applicable on modern Java**. Clearly distinguish JDK 10 (AppCDS origin), JDK 13+ (dynamic CDS archive), JDK 24+ (AOT cache), and JDK 25/27 (operational ergonomics improvements). Do not use historical flag `-XX:+UseAppCDS` as the main workflow for modern JDKs; always check documentation for the **exact deployed JDK version**.

## 2. CDS, AppCDS, and AOT Cache Are Not Completely One Concept

### 2.1. Basic CDS

Class Data Sharing allows the JVM to save a set of parsed/prepared class information in a format the JVM can map faster at startup. Read-only memory pages can be shared across multiple JVM processes on the same machine, helping:

- Reduce part of class loading and metadata preparation time;
- Reduce physical footprint when multiple JVMs use shareable pages together;
- Especially benefit small applications or services that restart frequently.

**There is no guarantee** every workload gets faster or all memory drops. Archives have disk space costs; gains depend on class count, startup flow, and real configuration.

### 2.2. AppCDS since Java 10

**JEP 310** expanded archivable targets to **application classes**, alongside base classes. Thus an application can save class metadata from dependency JARs and its own classes when those classes are supported by JVM archiving and encountered during archive creation.

The name `AppCDS` does not mean `main()`, every bean, database connection, static data, query result, and the application heap are snapshotted. The **class data** sharing mechanism has very specific limits.

### 2.3. Milestones that remain important today

| JDK Milestone | Relevant Capability | How to Understand |
|---|---|---|
| Before Java 10 | CDS for base classes already supported | Application AppCDS per JEP 310 did not yet exist |
| **Java 10 — JEP 310** | **Application Class-Data Sharing** | Began extending sharing to application classes |
| **JDK 12 — JEP 341** | Default CDS archives | Many JDK distributions ship with a default archive, used automatically |
| **JDK 13 — JEP 350** | Dynamic CDS archives | Can generate a dynamic archive based on classes loaded during a trial run |
| JDK 19+ | Improved auto-creation/regeneration of dynamic archives in supporting JDKs | `-XX:+AutoCreateSharedArchive` is an option documented in modern JDKs |
| **JDK 24 — JEP 483** | Ahead-of-Time Class Loading & Linking | AOT cache expands pre-preparation of class loading/linking |
| **JDK 25 — JEP 514/515** | More convenient cache creation syntax; AOT method profiling | Streamlines cache creation and adds warm-up support data |
| JDK 26 — JEP 516 | AOT object caching compatible with additional GCs | Old GC restrictions cannot be applied blindly to future AOT caches |
| JDK 27 | `-XX:AOTMode=required` as a clearer alias for `on` | Useful when wanting fail-fast confirmation that AOT cache is usable |

These milestones show **AppCDS is not obsolete**, yet in JDK 24–27 projects, **AOT cache** is a modern choice to evaluate alongside or instead of manual AppCDS workflows. Exactly which to use depends on JDK version, framework, workload, and compatibility.

## 3. Why Is the Shared Archive Tied to the JDK?

An archive contains prepared data in a format understood by a specific HotSpot JVM. This **is not a version-independent standard interchange format** like `.class` or `.jar`.

JDK factors that can affect it:
- Internal JVM metadata layout;
- Class set in the runtime image and module graph;
- Pointer representations, object headers, alignment, and internal optimizations;
- How the JVM constructs/loads/links classes in the archive;
- Specific build, runtime updates, vendor, and image packaging.

According to Oracle's `java` command documentation, **CDS archive contents depend on each JDK build**. Therefore, merely checking `Runtime.version().feature() == 21` is **not enough** to assert an archive created with JDK 21.x build A works on 21.x build B.

### 3.1. Distinguishing bytecode compatibility from archive compatibility

These are two separate questions:

**Question A — does bytecode run?**

A `.class` file compiled with `javac --release 17` can usually run on compatible JDKs from Java 17 onward if APIs/dependencies are valid. `.class` has a specified format and Java compatibility rules.

**Question B — can the archive be reused?**

An `app.jsa` created with a specific JVM stores **internal optimization state**, so its constraints are much stricter. **The program may still run normally** after switching JDKs while the archive is no longer used.

Example:

```text
app.jar  --compile target Java 17-->  runs on JDK 24, 25, 27 depending on compatibility
app.jsa  --created by JDK build X-->  NOT guaranteed usable with JDK build Y
```

Placing `app.jar` and `app.jsa` in the same directory **does not** give the two artifacts the same compatibility rules.

### 3.2. A JDK patch is also a change to account for

When updating the JDK for security patches:
- Application `app.jar` might not need recompiling;
- Old AppCDS/AOT archives may be rejected by the JVM;
- Must **rebuild or automatically regenerate the cache** via JDK-supported mechanisms;
- Deployments must prioritize security patches, **never holding back on an old JDK just to keep a cache working**.

Do not copy an archive from one JDK installation to another solely because they share the release name `17` or `21`. With containers, pin the **JDK image digest/build**, not just a mutable tag like `jdk:21` that can shift to a newer build.

### 3.3. A custom runtime image is also an input

Applications using `jlink` can produce a runtime image containing a different module set than the full JDK. This affects the class/module environment and how the JVM loads them. Create and validate caches with the **target runtime image**, rather than assuming a cache generated by a full JDK is guaranteed valid for a trimmed image.

Likewise, do not assume moving caches across JDK distributions of different vendors/VM implementations or builds with different internal configs is safe; use the exact production runtime to create and test.

## 4. Impact of CPU Architecture and Operating System

CDS/AppCDS is a **VM-specific artifact**, not a pure-Java JAR file. Do not transfer archives directly between:

- Linux x86-64 and Linux AArch64;
- Windows x64 and Linux x64;
- macOS ARM64 and Linux ARM64;
- 32-bit JVM and 64-bit JVM;
- Two JVMs differing in layout constraints or VM options required by the archive.

Per the JDK 24+ AOT cache guide, a cache is tied to **a specific application, a specific JDK release, and a specific OS/CPU architecture**. If any of these factors change, **the AOT cache must be regenerated**.

### 4.1. "Portable Java bytecode" does not imply "portable archive"

Java source/bytecode provides program portability. The JVM still needs machine-specific data structures; the archive is generated by the JVM to **optimize that exact JVM**. Therefore:

```text
Portable bytecode:           Java class/JAR
Non-arbitrarily portable:    AppCDS .jsa / AOT .aot
```

Do not put `.jsa` into a shared artifact and reuse it across Linux/Windows/macOS or x64/ARM64.

### 4.2. Multi-architecture containers

In pipelines building Docker/OCI images for multiple architectures:
- Linux x64 image needs a cache built/verified with the corresponding Linux x64 JDK;
- Linux ARM64 image needs a cache built/verified with the corresponding Linux ARM64 JDK;
- Building on a Windows developer machine does not yield a portable archive for Linux containers just because `app.jar` is identical;
- If the build system uses emulation/QEMU, still verify against the exact **target architecture and runtime JDK**; do not infer from the host machine.

**Proper practice:** create the cache in a build stage sharing the exact runtime/JDK/architecture as the final production image, or regenerate via supported runtime mechanisms on deploy. Store the cache **inside the matching artifact image**, rather than using an unkeyed cross-architecture cache store.

### 4.3. Does every GC option always invalidate the cache?

**Do not state such an absolute rule.** Archive usability may depend on specific JVM options affecting layout or class linking; yet newer optimizations, such as JEP 516 in JDK 26, extend AOT object caching to multiple GCs.

Therefore, do not claim "G1 is mandatory" or "changing any GC invalidates every archive" across all JDKs. Instead:
1. Read documentation for the specific JDK version;
2. Record key flags used during cache creation;
3. Use VM logs to confirm the archive/cache is genuinely accepted;
4. Test under production-matching GC/heap configs when those flags affect optimization.

## 5. Impact of Classpath — Order, Paths, and JAR Contents

For **traditional CDS/AppCDS archives**, the classpath is a critical part of the cache-creation environment.

`java` documentation in modern JDKs specifies:
- **Classpath at archive creation** must match or be a **prefix** of the runtime classpath;
- JARs on which the archive depends must not be modified after archive creation;
- Entries that are **non-empty directories** on the classpath are unsupported for creating/using archives under corresponding CDS rules;
- For module path, rules **differ** from classpath (no prefix requirement), though modified module JARs also invalidate the archive.

**Caution:** These restrictions apply to **CDS/AppCDS**, not to normal `java -cp` behavior. Normal Java can load `.class` files from a directory; just **do not assume** CDS can archive whole directories like valid JARs.

### 5.1. Classpath is an ordered list

Example:

```text
Training classpath:  lib/core.jar ; lib/service.jar
Production:          lib/core.jar ; lib/service.jar ; lib/optional.jar
```

Under traditional CDS rules, the training classpath can be a prefix of the runtime classpath. Classes from the appended section may have to load normally.

Conversely:

```text
Training:  lib/core.jar ; lib/service.jar
Runtime:   lib/service.jar ; lib/core.jar
```

**Not the same ordered classpath**, even though the set of filenames is identical. JVM class loading may also pick different classes if two JARs contain duplicate class names. Thus do not treat classpath as an unordered `Set<String>` and sort it arbitrarily.

**Different OSes use different separators:** on Windows classpath typically uses `;`, on Linux/macOS `:`. For single-JAR examples, `-cp app.jar` avoids separator differences.

### 5.2. Wildcard classpath and dependency order

`-cp "lib/*"` is expanded by the Java launcher into a JAR list, yet **wildcard JAR ordering is not guaranteed like a sorted dependency lockfile**. If order shifts between training and production, the effective classpath can differ.

For reliable deployment:
- Use a launcher/framework mechanism with a deterministic classpath list;
- Preserve dependency versions and ordering;
- Regenerate cache when changing the dependency graph;
- Inspect classpath/CDS logs rather than looking solely at an identical wildcard string.

### 5.3. JAR changed bytes while keeping the filename?

**Can invalidate the archive.** The JVM does not check path strings alone: it validates class source integrity, including JAR file data. A new JAR sharing the name `app.jar` and path `/app/app.jar` **is not automatically compatible** with an old cache.

In an actual OpenJDK 24 test:
1. Built `app.jsa` from `app.jar` containing a class returning string `V1`;
2. Rebuilt `app.jar` at the **exact same path** with the class returning `V2_NEW`;
3. Ran with `-Xshare:auto` and the old archive;
4. JVM warned the JAR was no longer the file used when building the archive, timestamp/size changed;
5. Dynamic archive was not used; the application still ran from the new JAR.

Therefore, caches must be keyed by **application content**, not merely filename, pipeline timestamp labels, or unchanged release tags.

### 5.4. Should metadata-only JAR changes be cared about?

Yes, treat them as **artifact changes** as well. For example, a build tool repackaging a JAR and changing timestamps, manifest, or ZIP entries even with mostly identical bytecode; do not assume the JVM will ignore the difference.

**Release rule:** whenever rebuilding/replacing JARs, dependencies, or classpaths, **treat the old archive as needing verification and usually regeneration**, unless the specific JDK and mechanism guarantee otherwise.

## 6. Module Path and Launch Options Are Also Inputs

With the Java Platform Module System, runtime configuration may include:

```text
--module-path
--module
--add-modules
--enable-native-access
```

JDK 25/27 documentation states that module-related values **should remain consistent** between creation and usage of CDS archives. If misaligned, the archive may be **partially or wholly invalidated**; with specific AOT-linking optimizations, discrepancies can render the archive unusable.

- **Module path does not share classpath's prefix rule**, yet modified module JARs after archive creation can invalidate the cache.
- Modern CDS supports **modular JARs**, not all exploded module trees.
- Options like `--upgrade-module-path`, `--patch-module`, `--limit-modules` render CDS unavailable per `java` documentation.
- Options like `--add-modules` or flags altering the module graph can affect archived optimizations.

Do not copy a JDK 17 compatibility table verbatim onto JDK 27 as an immutable contract. When using AOT class linking, read the **exact AOT documentation of the current JDK** because constraints can be stricter than traditional CDS.

### 6.1. `-jar` and `-cp`

`java -jar app.jar` and `java -cp app.jar demo.App` are not completely equivalent command strings in how the launcher resolves the entry point and classpath; `-jar` uses the manifest and its own classpath rules.

When building caches:
- Use the **exact same launch mode** as production;
- Record main class / main module / fat-JAR / extracted layout;
- Do not switch `-jar` to `-cp` or change working directory without re-verifying;
- For Spring Boot, Quarkus, and custom launchers, follow the framework's specific CDS/AOT guide because custom class loaders and JAR layouts affect sharing levels.

**An archive does not replace application artifacts.** You must still ship the real JARs, class files, modules, resources, and configs required by the program.

## 7. Application Inputs Affect Which Classes Are Recorded in the Cache

This is a **different** concept from binary compatibility conditions.

During a **training run**, the JVM observes **classes actually loaded** rather than automatically storing every class across all dependencies. Typically only used and eligible classes are selected for archiving.

Flow example:

```text
app.jar
  |
  +-- main() ----> CommonService             [loaded in every run]
  |
  +-- if args[0] == "REPORT"
          |
          +--> ReportService                 [loaded only when REPORT branch runs]
          +--> PdfFormatter                  [loaded only when REPORT branch runs]
```

If training always uses inputs that do not trigger `REPORT`, classes confined to that branch may **not appear in the dynamic archive**. Running production with `REPORT` does not break program functionality: the JVM can still load missing classes **the normal way**.

### 7.1. Changing args does not always make an archive "invalid"

Distinguish between:

**Case A — runtime input only shifts code paths:**
- JARs, classpath, module graph, and compatible options do not change;
- A command argument picks a different branch;
- The archive can remain compatible, though shared-class hit ratio is lower if training was unrepresentative.

**Case B — input changes classpath/modules/class definitions:**
- Arguments trigger loading extra JARs, switching plugin folders, swapping class loaders, or javaagent bytecode transformation;
- This can **break compatibility conditions or cause classes to be skipped**;
- Must verify via logs and test with real inputs.

Do not claim "any different args invalidate the archive." Nor claim the opposite, "args never affect CDS." What matters is **whether input changes class-loading environment/contents or merely which code paths are traversed**.

### 7.2. Training must be representative

For a large service, training should cover frequent paths:
- Start DI/container and genuinely used subsystems;
- Issue requests simulating critical APIs;
- Load services appearing on the critical startup path;
- Exercise code paths reflecting reasonable production configs.

Do not force training to hit **every** code path or every dependency solely to archive maximum classes. Archives incur memory/disk costs and may only pay off for early-loaded classes. Measure startup/warmup effectiveness to design training scenarios.

### 7.3. Environment data and feature flags

The environment can affect which classes load:
- `-Dapp.mode=...` or environment variables selecting plugins;
- Spring, Quarkus, or other framework profiles;
- Config choosing JDBC drivers or HTTP clients;
- Dynamically constructed class paths from `plugins/`;
- Agents and instrumentation.

Not every property change is a **reason for the VM to reject the archive**. Yet if a property alters **class definitions, module graph, or classes actually used**, reuse outcomes can change. Record behavior-determining settings across training and production configs.

## 8. Class Loaders, Instrumentation, and Dynamically Generated Classes

Features like reflection, dependency injection, service discovery, dynamic proxies, `javaagent`, bytecode transformation, and custom class loaders affect which classes the JVM sees and whether they can be archived.

What must be stated precisely:
- **Not** every reflective class is unshareable;
- **Not** every custom class loader is forbidden by AppCDS;
- Yet **there is no guarantee** every class from every loader/agent becomes a shared class.

Cases requiring extra verification:
1. Classes generated at runtime via dynamic code generation;
2. Agents transforming bytecode differently between training and production;
3. Class definitions sharing a name but loaded from different JARs/loaders;
4. Libraries using nested/fat JARs or custom loaders with distinct paths;
5. Programs modifying classpath or module resolution between runs.

For framework applications, first identify which packaging modes the framework supports for CDS/AOT; prioritize the framework's official build plugins and AOT workflow rather than guessing how to archive classes from nested JARs.

### 8.1. "Loaded the JAR" does not prove classes were archived

A class appearing in `-Xlog:class+load` logs may report source:
- `shared objects file` or `shared objects file (top)`: loaded from the corresponding archive;
- A normal JAR path: class is loading from the JAR file;
- Runtime image/module: core class loaded via JDK mechanisms.

To properly verify AppCDS, inspect **class load sources on the production run**, not just that training opened an archive file.

## 9. Complete Illustrative Program: Creating JAR and Dynamic AppCDS Archive

This example uses **JDK 17+**, verified on **OpenJDK 24.0.2 (Windows x64)**. We choose a modern JDK because creating a **dynamic CDS archive** remains supported and is easier to use than the historical JDK 10 class-list workflow.

Save the code in **`src/demo/CdsDemo.java`**:

```java
package demo;

import java.nio.charset.StandardCharsets;

public class CdsDemo {
    public static void main(String[] args) {
        Helper helper = new Helper();

        System.out.println("message=" + helper.message());
        System.out.println("feature=" + Runtime.version().feature());
        System.out.println("args=" + args.length);
    }
}

final class Helper {
    String message() {
        return new String(
                "CDS_OK".getBytes(StandardCharsets.US_ASCII),
                StandardCharsets.US_ASCII);
    }
}
```

This is a **standalone Java program** with no dependencies outside the JDK. Both `demo.CdsDemo` and `demo.Helper` compile from the same source file. `Helper` loads at runtime, providing an easy AppCDS observation scenario.

### 9.1. Building the application into a JAR

On Linux/macOS, from the project directory:

```bash
mkdir -p classes
javac --release 17 -encoding UTF-8 -d classes src/demo/CdsDemo.java
jar --create --file app.jar -C classes .
```

The command uses `jar` included with the JDK, needing no Maven/Gradle. On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force classes | Out-Null
javac --release 17 -encoding UTF-8 -d classes src/demo/CdsDemo.java
jar --create --file app.jar -C classes .
```

**Note:** this creates the **JAR input**. There is no `app.jsa` yet. `javac --release 17` sets target bytecode/API; it **does not** make a subsequently created archive automatically compatible across every JDK 17+.

### 9.2. Creating the dynamic archive

```bash
java -Xshare:auto -XX:ArchiveClassesAtExit=app.jsa -cp app.jar demo.CdsDemo
```

Run the application with the same classpath you intend to use later. When the JVM exits normally and archive creation succeeds, you will have `app.jsa`.

**Verified stdout on JDK 24:**

```text
message=CDS_OK
feature=24
args=0
```

The `feature=24` line depends on the **running JDK**. When running on JDK 17, 21, 25, or 27, the feature number matches that runtime; **do not hardcode 24 in tests meant for all environments**.

To confirm the archive was created, check the file exists and is non-zero size. In testing on OpenJDK 24.0.2 on a Windows x64 environment, the file was created with size **262,144 bytes**; that figure **is not a standard size** and varies by application/JDK.

### 9.3. Reusing the archive

```bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -cp app.jar demo.CdsDemo extra
```

**Verified stdout on JDK 24:**

```text
message=CDS_OK
feature=24
args=1
```

Here `args=1` because an extra argument `extra` was supplied. Adding a simple argument **does not** prevent the program from utilizing the archive if compatibility conditions still hold.

### 9.4. Proving classes loaded from the archive

To check, run:

```bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -Xlog:class+load=info -cp app.jar demo.CdsDemo
```

Output contains many class load lines. In the OpenJDK 24.0.2 test, the relevant lines are:

```text
demo.CdsDemo source: shared objects file (top)
demo.Helper source: shared objects file (top)
message=CDS_OK
feature=24
args=0
```

This is an **abridged excerpt**, omitting timestamp prefixes/log formatting and unrelated JDK classes. It proves **application classes were loaded from the dynamic archive** during the test run.

If logs instead show `demo.CdsDemo source: file:/.../app.jar`, the class is loading from the JAR file. This is not necessarily a program error, but you should investigate why the archive was not applied.

### 9.5. Distinguishing logs and stdout

The `-Xlog:class+load=info` option can emit hundreds of diagnostic lines. Do not compare full output against the three `message/feature/args` lines while logging is enabled. Use `grep`, `Select-String`, or log tools to inspect only relevant classes.

## 10. Key Experiment: Modifying the JAR After Archive Creation

This is the classic scenario for **"how do application inputs affect the archive?"**.

### 10.1. Procedure

1. Using Section 9's program, build `app.jar` with `Helper.message()` returning `"CDS_OK"`.
2. Use `-XX:ArchiveClassesAtExit=app.jsa` to create the dynamic archive.
3. Keep the exact same path and name `app.jar`, but modify `Helper.message()` source to return a different string, e.g., `"CDS_CHANGED"`.
4. Recompile and **recreate the JAR** at the same path.
5. Run `-Xshare:auto -XX:SharedArchiveFile=app.jsa` with the new JAR, enabling `-Xlog:cds=info`.

Illustrative command after rebuilding the JAR:

```bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -Xlog:cds=info -cp app.jar demo.CdsDemo
```

**Do not** edit the archive with a hex editor or patch bytecode into `.jsa`. It is a JVM artifact that must be regenerated with proper tools.

### 10.2. Observed results

On OpenJDK 24.0.2, testing with a class changed from `V1` to `V2_NEW` inside the JAR at the same path yielded these signals:

```text
This file is not the one used while building the shared archive file: ...app.jar
... app.jar timestamp has changed.
... app.jar size has changed.
Unable to use shared archive. The top archive failed to load: ...app.jsa
```

This is a **log excerpt**, not complete lines/timestamps. Application exit code in `-Xshare:auto` mode remained **0**; the program continued running and loaded the new class from the JAR instead of the stale dynamic archive.

Key points:

- JVM detected a **different JAR input**;
- The **dynamic top archive** could no longer be reused;
- JVM could still use the **default/base CDS archive** for base classes;
- `-Xshare:auto` allowed fallback and prevented business failure solely from top archive rejection;
- To regain AppCDS benefits for the new JAR, you must **regenerate the archive**.

### 10.3. Do not draw false conclusions from exit code 0

An application can start successfully in both situations:
1. Dynamic AppCDS was used;
2. Dynamic AppCDS was skipped and classes loaded from the JAR.

Both can print **identical business results**. Therefore, **passing functional tests does not prove the cache was used**. You must inspect class load logs or startup metrics.

## 11. Unusable Archive: Understanding `-Xshare:auto` and `-Xshare:on`

Common CDS options:

| Option | Meaning | When to Use |
|---|---|---|
| `-Xshare:auto` | Try CDS when possible, fall back if unavailable | Sensible for production needing availability |
| `-Xshare:off` | Disable CDS for comparison/investigation | Baseline benchmarks or debugging |
| `-Xshare:on` | Require CDS; exit with error if impossible | **QA/debug only**, should not be production default |

Modern JDK documentation notes `-Xshare:on` can make the JVM exit when an archive is invalid, such as after changing JDK or classpath. For applications prioritizing **running reliably first, optimizing second**, `-Xshare:auto` makes more sense.

### 11.1. Do not hide warnings just because fallback works

If production routinely skips the archive:
- The application may still be functionally correct;
- Startup/footprint may degrade relative to expectations;
- CI/CD cache generation may be misconfigured;
- Published caches may not match runtime JDK/JARs.

Therefore, monitor cache reuse rates and warning logs after deployments. Do not let fallback persist unmonitored without metrics.

### 11.2. Diagnostic steps

```bash
java -version
java -Xlog:cds=info -XX:SharedArchiveFile=app.jsa -cp app.jar demo.CdsDemo
```

On supporting JDKs, add `-Xlog:class+load=info` to see whether application classes report source `shared objects file (top)`.

If logs report a mismatch, check:
1. Is the JDK build/distribution/runtime image exact?
2. Are OS and CPU architecture exact?
3. Was `app.jar` or any dependency JAR replaced?
4. Did classpath order/values or launch mode change?
5. Did module options or agent/VM options affecting linking change?
6. How and with which JDK was the archive created?
7. Did expected classes appear in the training path?

**Do not hand-edit caches** or disable JVM validations to force using an incompatible archive.

## 12. JDK 24+ — AOT Cache as the Next Evolution

Starting in JDK 24, **JEP 483** introduced the AOT cache, enabling saving additional optimization artifacts related to **class loading and linking**. This is an evolution from the CDS/AppCDS foundation, not evidence that bytecode/JARs have become unconditionally shareable archives.

An AOT cache is bound to:
- **Application**: represented by `-classpath`, `-jar`, or `--module-path` and related components;
- **Matching JDK release/build**;
- **OS and CPU architecture**;
- **Options/configurations that must match** across training, assembly, and production phases.

If these factors change, the **AOT cache must be regenerated**.

### 12.1. Three phases

```text
1. Training
   Application runs with representative workload
   -> generates statistics/config

2. Assembly
   JVM uses config to build AOT cache
   -> .aot file

3. Production
   JVM uses AOT cache to speed up
   -> application still has real JAR/runtime inputs
```

This is an AOT workflow, unlike creating a standalone native executable. The `.aot` file does not replace `java`, does not replace `app.jar`, and is not a complete container image.

### 12.2. Verified JDK 24 commands

With the same `app.jar` and `demo.CdsDemo` from Section 9, you can run:

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -cp app.jar demo.CdsDemo

java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -cp app.jar demo.CdsDemo

java -XX:AOTMode=auto -XX:AOTCache=app.aot -cp app.jar demo.CdsDemo
```

**This is a JDK 24 syntax example**. In OpenJDK 24.0.2 testing with a small JAR:
- `record` run executed the app and created `app.aotconfig`, exit 0;
- `create` run produced `app.aot`, exit 0;
- Production run executed the program, exit 0.

Do not hardcode `.aot` file sizes or log prefixes for all JDKs; these values depend on runtime and workload.

### 12.3. JDK 25+ offers a more convenient workflow

**JEP 514** in JDK 25 simplifies certain scenarios with `-XX:AOTCacheOutput=...`: during training, the JVM can invoke the appropriate assembly step automatically without requiring operators to type two separate record/create commands as in JDK 24.

Example per JDK 25/27 documentation:

```bash
java -XX:AOTCacheOutput=app.aot -cp app.jar demo.CdsDemo
java -XX:AOTCache=app.aot -cp app.jar demo.CdsDemo
```

This is a **JDK 25+ template**, and does not run on Java 10/17/21. Handling of `auto`, `record`, `create`, `on/required` modes varies by release; use the documentation of **your deployed JDK** as the authoritative source.

**JDK 27** adds `-XX:AOTMode=required` as a clearer alias for `-XX:AOTMode=on`. This mode fits **fail-fast QA** when you intentionally require the cache; for production needing fallback, `auto` mode is usually more suitable.

### 12.4. Do not mix recommendations of JDK 24, 25, and 27

- **Java 10:** AppCDS is JEP 310; understand principles and history, but do not copy every flag from old docs to new ones.
- **Java 17/21:** dynamic CDS with `ArchiveClassesAtExit` / `SharedArchiveFile` is a practical workflow.
- **Java 24:** AOT cache arrived via JEP 483, record/create/production.
- **Java 25+:** JEP 514 simplifies cache creation; further optimizations such as method profiling may apply.
- **Java 27:** `AOTMode=required` expresses mandatory policy more clearly.

Do not use `-Xlog:aot` as a diagnostic option **guaranteed on every JDK 24**: OpenJDK 24.0.2 testing showed the JVM warning that tag `aot` was unrecognized. On JDK 24, `-Xlog:cds=info` is the verified option for CDS/AOT-related data; on JDK 25/27, use tags and options documented in that release's man page.

## 13. A Compatibility Decision Table

| Change Between Creation and Run | Traditional CDS/AppCDS | JDK 24+ AOT Cache | Reasonable Action |
|---|---|---|---|
| JDK build update | Archive tied to JDK build, may become invalid | Must regenerate for matching JDK | Build new cache per production JDK |
| Switch vendor/JDK image | Not compatible by default | Not compatible by default | Regenerate, verify on target image |
| Windows x64 → Linux x64 | Cannot assume portable | Different OS: regenerate | Build on target OS/arch |
| Linux x64 → Linux ARM64 | Cannot assume portable | Different CPU arch: regenerate | Separate cache per architecture |
| Rebuild `app.jar` with same name | May be rejected by JVM | App identity changed, regenerate | Key cache by application digest |
| Change dependency JAR | Can invalidate archive or disable classes | Must treat as new application | Regenerate/verify |
| Reorder classpath | Can break prefix/consistency rules | May be incompatible | Keep launcher/classpath fixed |
| Append JAR at end of classpath | Can satisfy prefix rule, though appended classes are unarchived | Do not assume automatic compatibility | Test thoroughly, usually regenerate AOT |
| Change module graph | Can invalidate partially/wholly | Can break AOT-linked graph | Check options and regenerate |
| Change args picking code branch | Does not necessarily invalidate archive; alters class coverage | Can alter training effectiveness | Representative training workload, test reuse |
| Change `-javaagent`/instrumentation | Can affect class definitions/optimization | May be incompatible | Verify empirically and regenerate if needed |
| Change resource settings like heap | Depends on specific flags and version | Depends on compatible configuration | Read logs, avoid absolute rules |
| Missing archive / wrong permissions | Cannot use that archive | Cannot load cache | Fall back, emit alert, fix pipeline |

**Read this table as a verification guide**, not an exhaustive guarantee across every JDK. Invalidation scope can be **the entire archive, part of an archived graph, or merely certain classes not being shared**. VM logs are the authoritative source for the running version.

## 14. Designing Cache Keys in CI/CD

When creating AppCDS/AOT caches in pipelines, avoid **cache collisions** across different builds. A deployment cache key can include components like:

```text
cache-key-inputs:
  jdk_image_digest
  jdk_vendor_and_build
  os_and_cpu_architecture
  application_jar_digest
  dependency_jar_digests_in_order
  launch_mode_and_classpath_or_modulepath
  jvm_options_affecting_class_loading
  training_recipe_version
```

This is a **pipeline cache-key design sketch**, **not** HotSpot's internal hashing algorithm or a YAML file read by the JVM.

### 14.1. Why use digests instead of just names/versions?

Filename `app.jar` can stay unchanged across many deploys; `tag:latest` can also point to a new image. Using digests detects **artifact content changes** independent of names.

Examples:
- `SHA-256` of each application/dependency JAR;
- Immutable digest of the JDK container image;
- Actual JVM build ID and version;
- Target architecture (e.g., `linux/amd64`, `linux/arm64`);
- Training recipe version.

Not every input needs to become a hash field if the organization already has equivalent provenance/manifests; the goal is **never reusing a cache in the wrong environment**.

### 14.2. Store cache alongside release artifacts

A reliable pipeline:

```text
Source commit
   |
   v
Compile/Package -----> app.jar + dependency lock
   |
   v
Select exact JDK image, OS/arch, and startup configuration
   |
   v
Run representative training -> create archive
   |
   v
Verify archive reuse with EXACT packaged app
   |
   v
Publish {app.jar, dependencies, JDK image reference, archive, metadata}
   |
   v
Deploy on matching runtime and monitor fallback logs
```

If the JAR changes after creating the cache, loop back to the cache creation step. **Never sign/publish an archive** and then rebuild the JAR while keeping the old cache.

### 14.3. Do not merge all architectures into one cache file

A registry can store multiple distinct artifacts, but keys must separate OS/CPU and runtime build. On OCI multi-platform images, build a cache per image variant rather than "one archive shared across all layers."

Also never allow multiple processes to overwrite the same `.jsa` or `.aot` concurrently on a shared volume without coordination. In production pipelines, build the complete cache and **publish atomically** or use documented runtime mechanisms.

## 15. QA Before Releasing an Archive to Production

Three test layers should be separated:

### 15.1. Functional testing

Run the application with **CDS disabled**:

```bash
java -Xshare:off -cp app.jar demo.CdsDemo
```

Run the same application with **archive enabled**:

```bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -cp app.jar demo.CdsDemo
```

Compare business results. In the demo, `message=CDS_OK` must match. Metadata lines like `feature` depend on the runtime; tests should recognize those as environment values.

### 15.2. Archive usage testing

Run:

```bash
java -Xlog:class+load=info -XX:SharedArchiveFile=app.jsa -cp app.jar demo.CdsDemo
```

Look for target classes and the line `source: shared objects file (top)`. You can add `-Xlog:cds=info` to inspect compatibility warnings.

**Do not use** `java -version` succeeding or the `.jsa` file existing as sole proof. An archive may exist yet fail to load.

### 15.3. Incompatible cache testing

Create a dedicated test scenario:
- Rebuild the JAR, modify one class, and run with the old archive;
- Or use a mismatched JDK/runtime in a lab environment;
- Observe `-Xshare:auto` falling back while the program continues running;
- Verify production monitoring **reports a cache miss**.

Never test breaking an archive on real production data. Use a disposable temporary workspace.

With JDK 27 AOT, you can use `-XX:AOTMode=required` during **QA** to fail-fast if the cache is unavailable. On versions supporting `-XX:AOTMode=on`, fail-fast behavior is similar; pick flags per the exact runtime version and documentation.

## 16. Measuring Real Effectiveness, Not Archive Size

AppCDS/AOT cache is an optimization. Seeing a few MB or tens of MB in `app.jsa` **does not mean the application will run faster**.

Measure:
- **Cold start** and **warm start** across multiple repetitions;
- Time until the service accepts its first request/health check ready;
- `p50`, `p95` of startup latency in an equivalent environment;
- Actual memory footprint of multiple concurrent JVMs (preferring appropriate physical metrics like PSS on Linux when needed);
- `.jsa`/`.aot` size and cache build cost;
- Percentage of classes loaded from the archive;
- Cache validity rate after JDK/app rollouts.

**Do not look only at one JVM's RSS** and claim memory sharing "has no effect" because mapped pages can be accounted differently by measurement tools. Understand the metrics and measure across multiple processes.

### 16.1. Designing fair benchmarks

To compare:
1. Use the same JDK/OS/arch and exact same application build;
2. Keep GC/heap/flags identical unless they are the tested variable;
3. Verify the cache is actually used in the enabled test branch;
4. Run enough iterations to dampen noise from OS, filesystem cache, JIT, and containers;
5. Measure a user-meaningful metric, such as time to ready or first request.

**Never build the cache with one JAR and measure the application with another JAR**. Results may merely reflect the fallback path.

### 16.2. Do not archive every class at all costs

Archived data can occupy more space than compressed classes in a JAR. Broader training is not always better. Measure the trade-off between startup improvement, disk/memory footprint, and cache operational effort.

## 17. Difference Between a Valid Cache, a Useful Cache, and an Operationally Safe Cache

Three concepts:

- **Valid:** the JVM accepts the archive without violating compatibility conditions.
- **Useful:** the workload genuinely uses many archived classes and gains startup/memory benefits.
- **Operationally safe:** the cache is built from trusted artifacts, does not mask security updates, and has fallback plus provenance.

An archive can be **valid yet minimally useful** if training missed core classes. It can also be **invalid yet functionally safe** if `-Xshare:auto` falls back properly.

Treat caches as **derived artifacts**. Do not make them the sole source of truth for deployed code; the primary sources remain the approved JDK/runtime image and application/JAR/dependencies.

### 17.1. Integrity and supply chain

An archive can contain internal JVM data and class-related information. Do not download and use an unverified cache file simply because its filename matches your application.

Practices:
- Build archives from CI/CD-verified artifacts;
- Retain metadata on JDK, architecture, and JAR digests;
- Restrict archive write permissions in production;
- Do not let untrusted users control cache paths/sources;
- Regenerate caches after patching the JDK or dependencies, rather than trying to keep caches from old builds.

## 18. Common Misconceptions

| Misconception | Accurate Fact |
|---|---|
| "CDS only existed in Java 10." | CDS came earlier; **AppCDS** was extended in Java 10 and remains in use today. |
| "If a JAR runs on a new JDK, the archive works too." | Bytecode compatibility **differs** from archive compatibility. |
| "Matching `java -version` major release is enough." | Archives can be tied to **specific JDK builds/runtime images**. |
| "Can copy `.jsa` from Windows x64 to Linux ARM64." | Do not treat archives as portable; build on the target OS/CPU runtime. |
| "Changing JAR contents while keeping `app.jar` name is safe." | JVM may reject the archive because the JAR changed. |
| "`-cp a.jar;b.jar` and `-cp b.jar;a.jar` are identical." | Classpath is ordered; archive conditions and class loading can differ. |
| "Putting `classes/` on the classpath lets AppCDS archive all classes inside." | Traditional CDS restricts non-empty directories; use supported JARs. |
| "Module path also has the same prefix rule as classpath." | No: module path has separate rules. |
| "Different args in training invalidate every archive." | Not necessarily. It can alter **coverage** without breaking compatibility. |
| "One training run loads every class in every dependency JAR." | No. Classes must actually be loaded and eligible. |
| "Every `javaagent` is completely harmless to CDS." | Instrumentation can alter class definitions/optimizations; must test. |
| "App exiting with code 0 proves the archive was used." | No. `-Xshare:auto` can fall back. |
| "`-Xshare:on` should be used in production to force optimization." | Can prevent the JVM from starting; generally for debug/QA. |
| "If `-Xshare:auto` skips AppCDS, all CDS is lost." | Dynamic top archive may be skipped while base/default archive can still be used. |
| "AOT cache is a native executable replacing the JAR." | No. It is supplementary optimization data requiring the runtime and application. |
| "JDK 24 and JDK 27 use identical AOT syntax." | Do not assume; JDK 25 has JEP 514, JDK 27 has `AOTMode=required`. |
| "AOT cache is only valid with G1 on all future JDKs." | No. GC support evolves; JDK 26 has JEP 516. |
| "A larger archive file is always better." | No. Disk cost, build time, and effectiveness must be measured. |
| "An archive is a sufficient backup of the application." | No. You must deploy real JARs/modules/resources/configs. |
| "Use one cache across all nodes/containers without distinguishing builds." | Must key by runtime, OS/CPU, and application inputs. |

## 19. Code Review and Release Engineering Checklist

- [ ] Distinguished **CDS**, **AppCDS**, and **AOT cache** for the specific JDK?
- [ ] Does the JDK/runtime image building the archive match the production image (build/digest)?
- [ ] Do OS and CPU architecture match?
- [ ] Are JAR/dependency digests pinned and verified before publishing?
- [ ] Does classpath keep exact order/paths and prefix rules where applicable?
- [ ] Using modular JARs instead of exploded module directories where CDS requires?
- [ ] Are `--module-path`, `--module`, `--add-modules`, and startup flags consistent?
- [ ] Could agents/classloaders/plugins alter class definitions or classpath?
- [ ] Does the training workload traverse critical startup branches?
- [ ] Distinguished changing **args** from changing **classpath/class definitions**?
- [ ] Re-running archive generation after rebuilding JARs or patching the JDK?
- [ ] Verified the application behaves identically under `-Xshare:off` and archive mode?
- [ ] Checked `-Xlog:cds` and/or class load sources to prove archive usage?
- [ ] Does production use appropriate fallback instead of unintended fail-fast?
- [ ] Do alerts/metrics detect skipped caches after rollouts?
- [ ] Avoided turning `.jsa/.aot` into cross-architecture artifacts or sole sources of truth?
- [ ] Restricted write permissions, ensured cache provenance, and controlled cache keys?
- [ ] Do benchmarks compare identical JDK/app and measure meaningful startup latency?

A well-grounded review comment:

> "The archive was built from `app.jar` before the repackaging step. The pipeline then overwrote the JAR at the same filename. The JVM may view the JAR as incompatible with the archive. Generate the archive **after final packaging** and verify reuse against the exact artifact being released."

Another comment:

> "The pipeline publishes one shared `app.jsa` for `linux/amd64` and `linux/arm64`. Archives are not portable across architectures; build separate caches for each runtime image/architecture."

Do not suggest:

> "Silence warnings by forcing `-Xshare:on` in production; having a cache guarantees speed."

Forcing an incompatible archive can prevent the JVM from starting.

## 20. Review Questions With Answers

**Question 1.** Which Java version introduced AppCDS?

**Answer:** Java 10, JEP 310. The underlying CDS mechanism existed earlier.

**Question 2.** Does an `app.jar` compiled targeting Java 17 running on JDK 24 mean an `app.jsa` created by JDK 17 works on JDK 24?

**Answer:** No. Bytecode/JAR compatibility and archive compatibility differ. An archive is bound to the JDK that created it.

**Question 3.** Can two JDKs sharing the same FEATURE number but different builds share an archive?

**Answer:** Cannot be assumed. Documentation states archives depend on the JDK build; regenerate and verify.

**Question 4.** Can an AppCDS archive on Windows x64 be copied verbatim to Linux ARM64?

**Answer:** Should not. OS/architecture differ; create the archive on the target runtime.

**Question 5.** What can modifying a class inside `app.jar` while keeping the same path cause?

**Answer:** The JVM may reject the dynamic archive because the JAR changed, then fall back to normal loading.

**Question 6.** Why does classpath order matter?

**Answer:** Order affects class resolution and is part of CDS compatibility conditions; identical JAR sets in a different order are not equivalent by default.

**Question 7.** Does classpath's prefix rule apply identically to module path?

**Answer:** No. Module path has different rules, though modified module JARs can still invalidate the archive.

**Question 8.** Training only ran the BASE branch; production runs REPORT. Is the archive necessarily invalid?

**Answer:** Not solely due to different args. The cache can still be used, though classes loaded only in the REPORT branch may not be in the archive.

**Question 9.** What can `-Xlog:class+load=info` be used to verify?

**Answer:** Class loading source, e.g., `source: shared objects file (top)` for classes in a dynamic archive.

**Question 10.** How does `-Xshare:auto` differ from `-Xshare:on` in an important way?

**Answer:** `auto` can fall back if CDS cannot be used; `on` can cause the JVM to exit when conditions are unmet. Production usually prioritizes availability.

**Question 11.** If the program prints exact expected stdout, do you know the archive was used?

**Answer:** No. Inspect logs and class load sources.

**Question 12.** What related technology did JDK 24 add?

**Answer:** JEP 483 AOT Class Loading & Linking and AOT cache, expanding class preparation mechanics.

**Question 13.** How do JDK 25 and JDK 27 differ in certain AOT options?

**Answer:** JDK 25 has JEP 514 to simplify cache creation; JDK 27 adds `-XX:AOTMode=required` for clearer expression of fail-fast requirement.

**Question 14.** Why should cache keys include JDK image digest and JAR digest?

**Answer:** Because tags and filenames can remain unchanged even when runtime or application contents have changed.

**Question 15.** Does an AOT cache completely replace the application's JAR?

**Answer:** No. It is an optimization artifact dependent on application/JDK/OS/CPU.

**Question 16.** Should JDK security patches be delayed to keep an old archive usable?

**Answer:** No. Update the JDK and regenerate the corresponding cache.

**Question 17.** Is a non-empty directory valid on a normal classpath? Is it automatically valid for traditional CDS archives?

**Answer:** Normal Java launcher can use directories, whereas traditional CDS has specific restrictions when creating/accepting archives.

**Question 18.** If an archive is large yet does not reduce startup time, what could the issue be?

**Answer:** Unrepresentative training, classes not reused, startup bottleneck elsewhere, archive overhead, or unmet compatibility conditions. Measure and check logs.

## 21. Official Documentation and Updated Sources

- [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): Java 10 milestone extending CDS to applications.
- [OpenJDK JEP 341 — Default CDS Archives](https://openjdk.org/jeps/341): default archives since JDK 12 in corresponding distributions.
- [OpenJDK JEP 350 — Dynamic CDS Archives](https://openjdk.org/jeps/350): dynamic archive mechanism from JDK 13.
- [Oracle JDK 21 — The java Command: Application Class Data Sharing](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): classpath/module path restrictions, `ArchiveClassesAtExit`, `SharedArchiveFile`, `AutoCreateSharedArchive`.
- [Oracle JDK 27 — The java Command: Application Class Data Sharing & Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): modern compatibility rules, AOT modes, and logging.
- [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): `-XX:AOTMode=required` and JVM changes affecting configuration.
- [Oracle Java SE 26 — Class Data Sharing Guide](https://docs.oracle.com/en/java/javase/26/vm/class-data-sharing.html): still-supported CDS/AppCDS mechanics.
- [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache from JDK 24.
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): more convenient CLI workflow from JDK 25.
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): extending AOT info for warm-up.
- [OpenJDK JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): JDK 26 context to avoid applying old GC constraints to all cache generations.
- [Dev.java — The java Command: Application Class Data Sharing](https://dev.java/learn/jvm/tools/core/java/): explains class locations and CDS limits.

**Remember:** **An AppCDS archive is an environment-dependent cache, not a portable Java artifact**. Validity is tied to **JDK/build, OS/CPU, and JAR/classpath/module path**. Application inputs also determine **which classes are actually trained and recorded into the cache**. When changing JDK, architecture, or application build, regenerate or explicitly verify cache regeneration mechanisms; use logs to confirm, retain suitable production fallback, and do not confuse caches with JARs or original release artifacts.