# Selecting Classes Actually Used by the Application When Creating an AppCDS Archive

*Topic: Java 10 — AppCDS Foundations (Application Class-Data Sharing). Focus: selecting the right set of classes **loaded during actual execution flows**, avoiding putting entire unused libraries into the archive; creating, comparing, and verifying archives using HotSpot mechanisms still supported on Java 17+; and understanding the new AOT option on JDK 24/25.*

## 1. The Problem and Short Answer

A Java application may declare hundreds of JARs, each containing thousands of classes. Yet at startup, the application may actually **load** only a small fraction of those classes. AppCDS lets the JVM pre-save processed class information into an archive so subsequent runs reuse it faster. Because archives consume disk space, mapped RAM, and build effort, you should not try to package **every class appearing in the dependency tree**.

**Selection principle:** observe **which classes the JVM loads across one or more representative runs**, prioritizing classes needed on the startup path and early latency-sensitive operations. Do not select merely by package name, JAR count, `.class` files, or a dependency list present on the classpath.

Consider an application with three classes:

- `demo.App` — entry point, guaranteed to run.
- `demo.HotService` — invoked in every typical run.
- `demo.RareService` — invoked only when the `--rare` argument is passed.

When running a representative pass **without `--rare`**, the JVM loads `App` and `HotService`; `RareService` is not loaded in that run. A class list/archiving step based on this run can focus on the observed classes. When a subsequent run needs `RareService`, the program can still load it **normally from the JAR**, even though that class is not in the archive.

**Selecting classes for AppCDS is optimizing the shared scope, not restricting which classes the application is allowed to use.**

## 2. What Is AppCDS and Its Connection to Java 10?

**CDS** (*Class-Data Sharing*) is a HotSpot technique that pre-saves processed class data in a `.jsa` archive. The JVM can memory-map eligible regions of the archive; multiple compatible Java processes can share read-only class metadata. This commonly reduces bytecode reading/parsing and related class-preparation costs at startup.

**AppCDS**, introduced for applications in Java 10 via **JEP 310**, extends CDS scope from core classes to application and library classes loaded in supported contexts. Main purposes:

1. **Shorten startup** when an application needs to load many classes.
2. **Reduce shareable footprint across JVM processes**, especially when running multiple instances on the same host.
3. **Reuse class data** prepared in the archive, instead of each JVM processing everything from JARs at the start of every run.

AppCDS **does not** store arbitrary application objects, automatically persist user database data, guarantee faster execution of CPU-bound algorithms, or replace the JIT compiler. Other AOT optimizations in modern JDKs can do more, but this lesson focuses on **selecting classes actually used** in AppCDS.

Per the JDK 25 `java` guide, class data stored in an archive can be roughly **2–5 times larger** than the corresponding class data in a JAR or JDK runtime image. This is a practical reason to avoid dumping every unused class indiscriminately into the archive. This figure describes how class data is represented, **not** that total archive size is always 2–5 times the entire JAR size.

### 2.1. AppCDS still applies, while the JDK context has evolved

- **Java 10:** JEP 310 introduced Application CDS into HotSpot.
- **Java 13+:** JEP 350 added **dynamic CDS archives**, capable of writing the archive at application exit via `-XX:ArchiveClassesAtExit`; reducing the need to build class lists manually.
- **Java 17+:** static/dynamic AppCDS archive creation and class sharing verification remain usable on common HotSpot distributions.
- **JDK 24:** JEP 483 introduced the **AOT cache** model for ahead-of-time class loading/linking.
- **JDK 25:** JEP 514 simplified AOT cache creation and added further optimizations from JEP 515. For new projects deploying on JDK 25, **evaluate AOT cache alongside AppCDS**, rather than assuming the manual Java 10 approach is always the best choice.

Therefore, do not teach as if Java 10 were the only JDK with AppCDS or as if obsolete legacy flags were still required. Below we provide a **workflow still active on Java 17+** and note the modern AOT approach where appropriate.

## 3. What Does "Actually Used" Mean? Distinguishing Load, Link, Initialize, Execute

Understand precisely what the CDS mechanism observes.

| Concept | Example | Relation to AppCDS |
| --- | --- | --- |
| Class **present** in JAR | `RareService.class` packaged in `app.jar` | Does not prove it is loaded |
| Class **loaded** | JVM builds descriptor for `HotService` when needed | Key signal when collecting class list/training |
| Class **linked/verified** | JVM performs steps per linkage rules | CDS can store data for reuse in compatible JVMs |
| Class **initialized** | Executes static initializer per Java rules | Loading a class does not mean its static initializer has run |
| Method **executed** | `HotService.message()` runs in a request | Usually triggers loading related classes, though loading does not require all methods to run |
| Class **archived successfully** | Load log shows `source: shared objects file` | Must verify separately; not every loaded class is guaranteed eligible for archiving |

A class **loaded** by the JVM might never have been used in terms of real business features—for example, framework classpath scanning, reflection, or service discovery. Conversely, a class unloaded during training may still be needed on a rare execution branch in production.

**The selection criterion is not "has a method executed yet?"** but rather "is this class loaded by the JVM in the target workload, eligible for archiving, and helpful for startup or early workload paths?". Final eligible classes remain subject to HotSpot, class loader, JAR, module, and runtime configuration constraints.

### 3.1. Classpath is not a list of loaded classes

Example:

~~~text
app.jar
  demo/App.class
  demo/HotService.class
  demo/RareService.class

Typical run:
  demo.App            loaded
  demo.HotService     loaded
  demo.RareService    not loaded
~~~

Classes present on the classpath are **candidates**; the JVM is not required to open and process every `.class` inside JARs at startup. Running `jar tf app.jar` and stuffing every class into a class list creates unnecessary effort and bloat while failing to reflect the workload.

### 3.2. A class list is evidence from one run, not a truth for all runs

If you run:

~~~bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar demo.App
~~~

that run reflects **the code paths and conditions triggered at that time**. It does not automatically trigger every branch in the system. If you need to optimize startup of a specific REST endpoint or job, choose a training workload matching reality.

**Do not misunderstand:** the generated class list may also contain standard JDK classes and loaded library classes; it **does not contain only classes written by your team**, and a line in the class list does not automatically guarantee the JVM will archive that class successfully.

## 4. Class Selection Goals Must Stem From the Workload

A good AppCDS archive should serve **operational goals**, not "archive as many classes as possible."

### 4.1. Short-lived CLI or serverless startup apps

Prioritize classes loaded from:

- Entry point and basic configuration.
- Mandatory framework classes to begin task processing.
- Necessary DI/serialization/HTTP client initialization.
- Code paths present in a **typical command invocation**.

There is no need to force-load unused providers/formats simply because they sit in dependencies.

### 4.2. Long-running HTTP server services

Define the target clearly: reducing **time until the process is ready to accept requests**, reducing **first-request latency**, or optimizing **multiple JVMs on the same host**?

Training may need to traverse:

1. Real startup with identical JVM flags, classpath/module path, and target config profile.
2. Framework/container initialization.
3. System-accurate readiness/health checks.
4. A few **representative, safe, non-mutating requests** to load serialization/validation/providers or classes needed on the first request.
5. Clean shutdown to finish writing the dynamic archive if using `ArchiveClassesAtExit`.

Do not issue batches of dangerous business requests just to load more classes; use test fixtures, mock databases, harmless staging data, and bounded workloads.

### 4.3. Applications with many optional features

If a feature is used by only a small fraction of users or does not lie on the startup path being optimized, its classes **do not necessarily need to appear in the default archive**. However, if a rare feature has a strict "first-use latency" SLA, you can build a dedicated archive profile or include that scenario in training **after measuring the trade-off**.

With plug-in architectures, classes loaded via specialized class loaders must be checked against **the active implementation's archiving conditions**; do not assume loading via reflection/custom loader makes everything shareable.

## 5. Minimal Example: Frequently Used Class vs Branch-Only Class

Create `src/demo/App.java` with the full code below:

~~~java
package demo;

public final class App {
    public static void main(String[] args) {
        HotService hot = new HotService();
        System.out.println("HOT=" + hot.message());

        if (args.length > 0 && args[0].equals("--rare")) {
            RareService rare = new RareService();
            System.out.println("RARE=" + rare.message());
        }
    }
}

final class HotService {
    String message() {
        return "ready";
    }
}

final class RareService {
    String message() {
        return "optional";
    }
}
~~~

This is **one complete Java file**, valid for Java 17. `HotService` and `RareService` are two package-private classes declared in the same source file as `App`; the compiler still emits three separate `.class` files.

Create the directory tree and package the JAR. Example on bash (Linux/macOS/Git Bash):

~~~bash
mkdir -p src/demo out
# Save the Java content above into src/demo/App.java
javac --release 17 -d out src/demo/App.java
jar --create --file app.jar --main-class demo.App -C out .
~~~

On Windows PowerShell, create `src\demo`/`out` with `New-Item -ItemType Directory` and run the same `javac` and `jar` commands. This is a **normal build step**: Maven/Gradle pipelines can be used in real projects, as long as the resulting JAR and classpath satisfy CDS constraints.

Test both execution paths:

~~~bash
java -cp app.jar demo.App
java -cp app.jar demo.App --rare
~~~

Exact stdout:

~~~text
# Run without --rare:
HOT=ready

# Run with --rare:
HOT=ready
RARE=optional
~~~

Both cases use the **same JAR**. Yet `RareService` only needs to be loaded on the second run. This is the intuitive basis for the rule: **a class available in the JAR was not necessarily used during the training run**.

## 6. Static AppCDS Workflow: Collecting Loaded Classes Then Creating the Archive

This workflow continues to be supported by JDK 17/25 `java` documentation for HotSpot. It clearly exposes how classes are selected from a representative run.

### Step 1 — Collect the class list

~~~bash
java -Xshare:off \
  -XX:DumpLoadedClassList=app.classlist \
  -cp app.jar demo.App
~~~

The command uses bash line-continuation `\`. On PowerShell, write it on one line to avoid line-continuation differences:

~~~powershell
java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar demo.App
~~~

Program output:

~~~text
HOT=ready
~~~

Meaning of options:

| Option | Effect |
| --- | --- |
| `-Xshare:off` | Disables archive use during collection; this is how the `java` guide demonstrates obtaining the load list |
| `-XX:DumpLoadedClassList=app.classlist` | Records the list of classes loaded by the JVM during the run |
| `-cp app.jar` | Tells the JVM which JAR holds the application |
| `demo.App` | Runs the entry point to generate the real loading flow |

**Actual observation when tested on JDK 24:**

~~~text
app.classlist contains demo/App:          true
app.classlist contains demo/HotService:   true
app.classlist contains demo/RareService:  false
~~~

The class list also contains many Java runtime classes: in one specific test run, it had **1,358 lines**. **This number depends on the JDK and workload**, not a mandatory Java standard.

What matters is not the absolute line count, but that classes on the **hot branch** appeared while classes on the **untriggered rare branch** did not.

### Step 2 — Generate static archive from the class list

~~~bash
java -Xshare:dump \
  -XX:SharedArchiveFile=app-static.jsa \
  -XX:SharedClassListFile=app.classlist \
  -cp app.jar
~~~

Single-line PowerShell:

~~~powershell
java -Xshare:dump -XX:SharedArchiveFile=app-static.jsa -XX:SharedClassListFile=app.classlist -cp app.jar
~~~

Explanation:

- `-Xshare:dump` tells HotSpot to generate the CDS archive.
- `-XX:SharedClassListFile` supplies the class list recorded during training.
- `-XX:SharedArchiveFile` specifies the destination archive file.
- `-cp app.jar` supplies the classpath compatible with the classes to archive.

**Important:** the classpath used to build a static archive per this guide should consist of **JARs**, not a class-filled `out` directory as a non-empty classpath entry. In testing, the archive was built successfully from `app.jar`.

The dump process processes and stores class information so subsequent JVMs can load faster. **Do not claim every class in the class list is guaranteed to be stored**: HotSpot may skip some classes due to technical constraints or ineligibility.

### Step 3 — Re-run with the archive

~~~bash
java -Xshare:on \
  -XX:SharedArchiveFile=app-static.jsa \
  -cp app.jar demo.App
~~~

Application stdout:

~~~text
HOT=ready
~~~

`-Xshare:on` is used in **test exercises** to require sharing to work; if the archive is unusable, the JVM will error out rather than silently falling back. In production environments, evaluate HotSpot startup options/modes and appropriate fallback policies, without assuming every deployment shares identical support for all `-X`/`-XX` flags.

### Step 4 — Verify classes are actually shared

~~~bash
java -Xshare:on \
  -XX:SharedArchiveFile=app-static.jsa \
  -Xlog:class+load=info \
  -cp app.jar demo.App
~~~

Search for the corresponding entry in the log:

~~~text
demo.HotService source: shared objects file
~~~

The snippet above is the **meaningful part of the log**, not a full log line with timestamps/tags. Seeing `source: shared objects file` for a specific class is evidence that class was loaded from the CDS archive in that run.

For the sample program, experimental results:

~~~text
HotService recorded in class list: true
HotService loaded from archive:    true
RareService loaded in normal run:  false
~~~

### Step 5 — Run the rare branch with the same archive

~~~bash
java -Xshare:on \
  -XX:SharedArchiveFile=app-static.jsa \
  -Xlog:class+load=info \
  -cp app.jar demo.App --rare
~~~

Stdout:

~~~text
HOT=ready
RARE=optional
~~~

JDK 24 testing showed `demo.RareService` **was loaded in this run** but **did not come from shared objects file**. The application still ran correctly because HotSpot loaded the unarchived class from the JAR via the normal class-loading path.

**Practical conclusion:** AppCDS does not require you to build an archive containing every class that might ever be called. If a class is absent from the archive, the program can load it normally. However, if that class appears on a latency-critical startup workload, leaving it unarchived forfeits optimization opportunities for that path.

## 7. Dynamic AppCDS Workflow: Selecting Classes Loaded at Runtime

Since JDK 13 (JEP 350), dynamic CDS reduces steps: run the application for a training pass and create the archive on JVM exit.

~~~bash
java -XX:ArchiveClassesAtExit=app-dynamic.jsa \
  -cp app.jar demo.App
~~~

On PowerShell:

~~~powershell
java -XX:ArchiveClassesAtExit=app-dynamic.jsa -cp app.jar demo.App
~~~

After the JVM **exits normally**, the dynamic archive can be written out:

~~~text
app-dynamic.jsa
~~~

Then run:

~~~bash
java -Xshare:on \
  -XX:SharedArchiveFile=app-dynamic.jsa \
  -Xlog:class+load=info \
  -cp app.jar demo.App
~~~

In the tested example, `HotService` loaded from `shared objects file` and the program printed:

~~~text
HOT=ready
~~~

Dynamic archives primarily store classes **not already present in the base CDS archive**. They are usually smaller than a static archive containing extensive base class data. **Do not treat a smaller dynamic archive size as a guarantee that the application runs faster than with a static archive**: methods must be measured.

In the specific test environment:

| Created Artifact | Result |
| --- | --- |
| Static archive from class list | `app-static.jsa` created |
| Dynamic archive from training run | `app-dynamic.jsa` created |
| `demo.HotService` from static archive | Yes |
| `demo.HotService` from dynamic archive | Yes |
| `demo.RareService` in normal run | Not loaded |
| `demo.RareService` in `--rare` run | Loaded successfully via non-shared path |

One file size snapshot in testing was **10,092,544 bytes** for the static archive and **262,144 bytes** for the dynamic archive. These are only specific observations on that JDK/OS/workload; **not** standard sizes or numbers for predicting production.

### 7.1. When to choose a static class list?

Use the static workflow when you need to:

- Audit **the exact class list** collected and store it as a build artifact.
- Understand why a class was or was not selected.
- Combine training from controlled scenarios and execute reproducible dumps.
- Deliberately tune the class set and compare diffs across builds.

### 7.2. When to choose a dynamic archive?

Use the dynamic workflow when you:

- Want to avoid manually generating and managing class lists.
- Can run a **realistic training workload** until JVM exit.
- Need to create an overlay archive atop the default CDS archive in a build/deploy pipeline.
- Are using a HotSpot release supporting this feature and compatible with your JAR/runtime config.

Dynamic archives do not magically know every class that will appear in production: **they also depend on classes loaded during training**.

## 8. Selecting Classes Through Representative Scenarios

A training workload should **represent the code paths you want to optimize**. It does not have to execute every business feature.

### 8.1. Minimal startup level

Simply launch the application, initialize the framework, and exit. This selects classes needed for bootstrap. It fits when the goal is reducing short-CLI startup or JVM preparation time.

Risk: in a server, classes like serializers or controller handlers may be loaded **late, on the first request**, so a boot-only training run will miss classes affecting "first request latency."

### 8.2. Startup + first requests level

Include representative endpoints or tasks:

~~~text
boot application
  -> dependency injection initialization
  -> HTTP/router ready
  -> health/readiness endpoint
  -> a typical /orders/{id} request
  -> JSON serialization
  -> graceful shutdown
~~~

Do not call endpoints that charge payments, delete data, or mutate production state solely to load classes. Use staging/training environments and test fixtures.

Pros: captures extra classes genuinely needed right after startup. Cons: archive may grow larger and require maintenance when APIs/features change.

### 8.3. Multi-scenario level

If multiple code paths have strict SLAs, you can design separate **training profiles** or a combined scenario, depending on HotSpot features and archive storage budgets. Measure runtime startup and first-use latency for each option.

Do not manually edit class lists by merging lines across multiple classloaders/runs without respecting the class list file's grammar/ID/source metadata: class lists can contain auxiliary metadata for archived classes. The safe path is using official tools, build pipelines, or a single training run covering the needed scenarios.

### 8.4. Loading every single class — usually unnecessary

Do not walk the entire classpath calling `Class.forName(...)` on every class just to force them into the list:

- Can trigger unintended side effects or class initialization.
- Can touch classes requiring unready environments/data regions.
- Archive size grows while startup does not improve.
- Frameworks/plugins may contain classes unsuitable for archiving.
- Can blur the distinction between **classes needed for real workloads** and **classes merely sitting in dependencies**.

`Class.forName` by default can trigger class initialization, making it even less suitable as a "harmless scanner" forcing all classes to load.

## 9. Building Class Lists From Measurements Instead of Guesses

When evaluating a candidate class, ask:

| Question | Evaluation Hint |
| --- | --- |
| Is the class loaded in a representative run? | `DumpLoadedClassList`, `-Xlog:class+load=info` |
| Is the class on startup/early requests or a rare branch? | Scenario tracing, startup profiling |
| Is the class eligible / actually archived? | Class load log `shared objects file`, CDS log |
| Which JAR/module does the class come from? | Class loader and source in logs |
| Does adding classes bloat the archive excessively? | Compare file size and genuinely useful class count |
| Does running with the archive shorten startup? | Multi-run A/B benchmarks |
| Does it reduce footprint when multiple JVMs share a host? | Measure OS-appropriate PSS/RSS and shared pages |
| Do classpath/JARs/JDK change frequently? | Archive rebuild policy |
| Does production have branches absent from training? | Fallback plan and first-use latency measurement |

Do not use the line count of `app.classlist` as the sole KPI. It can include many core JDK classes and framework-scanned classes. KPIs must align with real startup/footprint goals.

### 9.1. How to inspect `classlist`

Class list contents do not just use ordinary package dot notation; class names use `/`:

~~~text
demo/App
demo/HotService
~~~

Filter with OS text tools:

~~~bash
grep 'demo/' app.classlist
~~~

Or PowerShell:

~~~powershell
Select-String -Path app.classlist -Pattern 'demo/'
~~~

**Note:** The output examples here show only application classes. Real class lists can contain thousands of lines including standard class info and other metadata. Only filter to inspect the list; **do not** delete all other lines before dumping unless you understand the format and dependencies.

### 9.2. How to verify the archive is loaded

~~~bash
java -XX:SharedArchiveFile=app-static.jsa \
  -Xlog:class+load=info \
  -cp app.jar demo.App
~~~

Look for the class of interest:

~~~text
demo.HotService source: shared objects file
~~~

A line showing only `demo.HotService source: file:/.../app.jar` (or an equivalent JAR source) **does not** prove the class is being shared. It shows the class was loaded normally from the JAR.

You can also add:

~~~bash
java -Xlog:cds=info \
  -XX:SharedArchiveFile=app-static.jsa \
  -cp app.jar demo.App
~~~

This is diagnostic logging supporting CDS; inspect logs appropriate for your JDK version. Do not rely on a verbatim log sentence remaining unchanged across every HotSpot release.

## 10. Archive Limitations and Compatibility Conditions

Even when classes were loaded during training, reusing an AppCDS archive remains constrained by the environment.

### 10.1. Same JDK build and compatible architecture

CDS archives hold internal JVM data. An archive generated by a **specific JDK build** is not a portable file across arbitrary vendors/versions/OSes/CPUs. When upgrading the JDK or changing the runtime image, you generally must **regenerate the archive using the exact target environment**.

Do not release `app.jsa` once and reuse it indefinitely across all Java versions and platforms. In containers, build the archive inside an image/build chain matching the runtime the image will execute.

### 10.2. JAR/classpath must match

Current `java` documentation imposes constraints on classpath/module path and JAR contents:

- For static/dynamic AppCDS using the demonstrated workflows, classpath/module path should not include **non-empty class directories** unsupported for archiving.
- Use stably packaged JARs; e.g., `-cp app.jar` instead of `-cp out`.
- Classpath at archive creation time must match runtime; per the JDK 25 guide, archive-creation classpath must be the **same as or a prefix** of the runtime classpath in permitted scenarios.
- A JAR modified after archive creation can prevent the archive from loading. Do not look only at matching filenames and conclude contents are still compatible.
- Module path and custom classloaders carry separate constraints; check the Javadoc/launch documentation of your JDK.

**Safety check:** test with `-Xshare:on` in CI for that runtime configuration; if the archive is unusable, fix the build/training pipeline rather than assuming the JVM used it.

### 10.3. Do not rely on an archive to hide missing dependencies

A class residing in the archive does not mean the application can drop the JAR containing it from deployment artifacts. CDS is not a standalone class publishing mechanism or a replacement for dependency declarations/classpath. Keep the classpath accurate for the application.

### 10.4. Protect artifact integrity

An archive is also a deployment artifact. Build it from trusted code/JDK, restrict write permissions, and prevent unauthorized modification. HotSpot offers integrity checks like `-XX:+VerifySharedSpaces` in some contexts; however, checksum checks **do not replace** build origin verification, file access controls, and secure software supply-chain mechanisms.

## 11. Choosing Static vs Dynamic Archive: Pros/Cons

| Criterion | Static AppCDS | Dynamic AppCDS |
| --- | --- | --- |
| Class selection method | Collect class list via representative run | JVM records eligible loaded classes during training run |
| Main stages | Classlist → archive → runtime | Training/exit builds archive → runtime |
| Inspecting candidates | Very transparent via `.classlist` | Must rely on logs/tracing for detailed list |
| Default CDS base dependency | Can produce a standalone static archive | Dynamic is usually a top-layer over base archive |
| Size | May include many base classes | Usually leaner by avoiding duplicating base classes |
| Customization level | Suits build pipelines needing explicit class lists | Suits lower-touch workflows |
| Risk of missing branches | Present if training is unrepresentative | Present if training is unrepresentative |
| Verification method | `-Xlog:class+load=info`, `-Xshare:on` | Same |
| Platform | Supported on modern HotSpot JDKs | JDK 13+ HotSpot |

In a new application on JDK 25, consider **AOT cache** as a primary option for deeper class loading/linking optimizations. It **does not erase the core lesson**: an archive/cache still needs a training workload exercising the classes and code paths actually used.

## 12. Modern Context: JDK 24/25 AOT Cache

Because the Special Note requires only currently applicable knowledge, place AppCDS in modern JDK context:

- JDK 24 introduced **Ahead-of-Time Class Loading & Linking** via JEP 483. An AOT cache can store loaded and linked classes based on training.
- JDK 25 introduced **Ahead-of-Time Command-Line Ergonomics** via JEP 514: creating an AOT cache with one command on supported runtimes, instead of manually orchestrating multiple steps.
- Other optimizations like **Ahead-of-Time Method Profiling** (JEP 515) target improved warmup. This goes beyond traditional static AppCDS.

Example **on JDK 25+ supporting the corresponding options**, after packaging `app.jar`:

~~~bash
java -XX:AOTCacheOutput=app.aot -cp app.jar demo.App
java -XX:AOTCache=app.aot -cp app.jar demo.App
~~~

The first command uses the application run for training and creates cache `app.aot` under the JDK 25 model. The second command uses the cache. **These two commands are not claimed to work on Java 17**, because the newer AOT cache feature does not exist in JDK 17. The Java program in this lesson still compiles with `--release 17`, whereas JVM flags depend on the **running JDK**.

When choosing between AppCDS and AOT cache, measure actually:

- Startup latency.
- Warmup/first-response latency.
- Archive/cache size.
- RAM footprint (especially when shared across multiple JVMs).
- Cache reproducibility after changing JDK/image.
- Compatibility with classpath/module path and application characteristics.

**Do not mix** an AppCDS `.jsa` archive with a `.aot` file and assume both mechanisms take the same flags. Pick a clear workflow matching the deployed JDK.

## 13. Meaningful Benchmarking for Class Selection

Merely seeing a "shared objects file" log **does not prove** startup became significantly faster. An appropriate benchmark should:

1. Define the endpoint/task and completion criterion (e.g., "HTTP ready" or "command completed").
2. Use the **same JDK, same JAR, same environment, same CPU/RAM resources**.
3. Run multiple iterations with and without the archive/cache; do not draw conclusions from a single run.
4. Control warm/cold OS file cache if relevant to the target.
5. Separate JVM bootstrap, framework start, DB/network connections, and first request when possible.
6. Compare median/p50, p95, and variance, not just means.
7. For footprint, measure OS-appropriately, such as shared pages/PSS when multiple JVMs run concurrently.
8. Compare both **archive size** and **improvement**, avoiding accepting a huge archive for negligible gains.
9. Re-run after changes to dependencies, JDK, container image, or classpath.

Conceptual exploration example:

~~~text
Profile A: startup only
  archive size = smaller
  startup time = measured over multiple runs
  first request = may be slower because some classes are unarchived

Profile B: startup + first request
  archive size = may be larger
  startup time = needs measurement
  first request = may be faster

Profile C: load all features
  archive size = may be very large
  benefit = not guaranteed to beat A/B
~~~

No profile is "always best" without a workload and measurements. The purpose of **selecting classes actually used** is finding a sensible balance for the product.

## 14. Debugging When AppCDS Does Not Deliver Expected Results

### 14.1. Class is in JAR but missing from class list

**Possibility:** the corresponding code path was not triggered during training, the class loads only on requests/reflection/plugins, or startup conditions differed.

**How to handle:** reproduce the expected workload in a safe training environment; enable `-Xlog:class+load=info`, locate the class, and observe when it loads. Do not manually copy all class names into the list as a substitute for investigation.

### 14.2. Present in class list but not loaded from archive

**Possibility:** class is ineligible for archiving, path/JAR error, incompatible classloader, archive lacks the class, JDK/build mismatch, or archive was not actually used.

**How to handle:** inspect CDS and class-load logs, verify command line, JDK build, JAR contents, classpath/module path. If needed, use `-Xshare:on` in CI/tests to catch skipped archives; do not assume having the name in classlist suffices.

### 14.3. Archive rejected at runtime

**Possibility:** different JDK build, modified JAR, incompatible paths, JVM config differing from dump-time constraints.

**How to handle:** read the specific error message; regenerate the archive from the exact artifact/runtime to be deployed, keeping paths/configs within the chosen JDK's limits.

### 14.4. Sharing active but startup does not improve

**Possibility:** application is too small, startup is dominated by network/DB I/O, JVM already leverages default CDS well enough, archived classes are not on the critical path, or archive size increases I/O.

**How to handle:** benchmark/profile with clear criteria. You may narrow/expand training scope depending on the bottleneck; do not assume AppCDS always wins.

### 14.5. Classloaders or instrumentation transforming bytecode

Certain frameworks, agents, reflection, bytecode generation, dynamic proxies, or custom class loaders exhibit special class loading/transformation behavior. They can limit archivable classes or make runtime diverge from training. In those cases:

- Keep agent/instrumentation configuration compatible between train and run.
- Verify which classes are actually shared, not just names.
- Do not rely on the archive as a mandatory execution mechanism for the application.
- Prefer framework/JDK compatibility documentation for the specific class loader type.

## 15. Mistakes to Avoid

| Misconception | Accurate Fact |
| --- | --- |
| "Present in `app.jar` means already used." | The class may never have been loaded during a run. |
| "Archiving the whole dependency tree is always fastest." | Huge archives and unused classes create overhead with no benefit. |
| "`DumpLoadedClassList` only contains classes we wrote." | It can include JDK and third-party library classes. |
| "Being a line in the class list means the class was archived." | Check eligibility rules and runtime shared class logs. |
| "Only executing methods triggers class loads." | JVM can load classes for linkage, reflection, or frameworks. |
| "Unarchived classes will fail to run." | JVM loads them normally from the JAR when needed. |
| "One training run covers all requests." | It only reflects the code paths traversed. |
| "Forcing all classes to load via `Class.forName` is harmless." | Can trigger initialization and side effects, bloating the archive. |
| "Archive classlist can be built directly from `jar tf`." | JAR inventory is not the list of actually loaded/eligible classes. |
| "AppCDS only optimizes JDK classes." | AppCDS extends to eligible application/library classes. |
| "Creating a static archive requires keeping classes in the `out` directory." | With this CDS workflow, use a stable JAR; non-empty classpath directories are restricted. |
| "`-Xshare:on` must always be used in production." | Useful for strict tests; production choice depends on fallback policy and HotSpot. |
| "A small `.jsa` size proves fast startup." | Must measure actual startup/first request/memory. |
| "Reuse an archive across any JDK build." | Archives are tied to runtime/JDK build; usually require regeneration. |
| "JAR changed but filename stayed the same so archive stays valid." | JAR contents and classpath configuration must be compatible. |
| "Dynamic archive automatically discovers every runnable class." | It relies on loaded classes from the training run. |
| "AppCDS saves heap objects or DB state." | AppCDS saves class data per HotSpot mechanics, not arbitrary business state. |
| "JDK 25 AOT cache is identical to AppCDS `.jsa`." | Different workflow/capabilities with broader optimizations. |
| "Seeing `HOT=ready` means classes were shared." | Application output only proves correctness; need `source: shared objects file` log. |
| "Must pass deprecated `-XX:+UseAppCDS` to enable sharing." | On modern JDKs this flag is obsolete; use the corresponding `-XX:SharedArchiveFile` workflow. |

## 16. Practical Exercises With Answers

### Exercise 1 — Class exists but unloaded

`app.jar` has `App`, `HotService`, and `RareService`. Training only runs `demo.App` without `--rare`. Which classes belong to the hot path?

**Answer:** `App` and `HotService`. `RareService` is in the JAR but was not loaded in the sample run, so it is not necessarily in that class list.

### Exercise 2 — Why does it still run?

After creating an archive without `RareService`, you run `demo.App --rare` and get `RARE=optional`.

**Answer:** Class loading still works normally. When a matching class is not found in the archive, the JVM loads the class from the JAR via the normal mechanism.

### Exercise 3 — How to verify a class is shared?

A run prints `HOT=ready` accurately. Is that enough to conclude `HotService` came from the archive?

**Answer:** Not yet. Enable `-Xlog:class+load=info` and check for `demo.HotService source: shared objects file`.

### Exercise 4 — Why not archive every class?

**Answer:** Archives carry overhead, and unused classes do not help the startup critical path. The set of classes actually needed in a representative run is usually much smaller than the full dependency tree.

### Exercise 5 — How many stages are in the static workflow?

**Answer:** Collect class list via training (`DumpLoadedClassList`) → dump archive (`-Xshare:dump` with `SharedClassListFile`) → re-run with `SharedArchiveFile` and verify.

### Exercise 6 — Since when has the dynamic workflow been supported?

**Answer:** Since JDK 13 via JEP 350. `-XX:ArchiveClassesAtExit=app-dynamic.jsa` can create a dynamic archive on JVM exit; then pass `-XX:SharedArchiveFile=app-dynamic.jsa`.

### Exercise 7 — Why does `.classlist` have more classes than the code you wrote?

**Answer:** The JVM also loads standard Java runtime classes and library/framework classes. The class list is based on what the JVM observed, not solely your application package classes.

### Exercise 8 — HTTP server optimizing the first request

Training only goes up to "server ready." The first request is still slow due to loading a serializer. What should you do?

**Answer:** If SLAs require it, include a safe representative request in training and re-measure. You do not necessarily force-load every class in the system.

### Exercise 9 — Archive created with a different JDK

An archive was generated with one JDK build, but the runtime container upgraded to another build. Is reusing it safe?

**Answer:** Compatibility cannot be assumed. Regenerate the archive with the matching runtime/JDK build, and verify via logs/strict tests.

### Exercise 10 — Class is in the list but not shared

**Answer:** Several possibilities: class ineligible, jar/classpath mismatch, loader/instrumentation, or runtime skipped the archive. Investigate CDS/class load logs and build config; the class list is a **candidate**, not a sharing certificate.

### Exercise 11 — Dynamic archive smaller than static archive

Measured dynamic at 262,144 bytes and static at 10,092,544 bytes. Can you conclude dynamic is always faster?

**Answer:** No. Those numbers are from an illustrative environment; dynamic usually only stores supplementary classes atop the base archive. Performance must be measured on real workloads.

### Exercise 12 — What should JDK 25 use?

A new app running JDK 25 needs startup optimization. Should you default exclusively to the Java 10 workflow?

**Answer:** No. AppCDS can still be used, but you should evaluate JDK 24/25 **AOT cache** (JEP 483, JEP 514), measure results, and select the workflow fitting your system.

### Exercise 13 — Can you drop the JAR once you have an archive?

**Answer:** No. An archive is not a standard dependency replacement. Keep artifacts and classpath compatible, as the app may still need to load other classes normally.

### Exercise 14 — Optimization in a multi-user service

Should you swap different dynamic classpaths/CDS archives per user request?

**Answer:** No. Archives are tied to process/runtime and deployment workflows. Choose a representative profile for a deployment, rather than altering the whole JVM per user mid-request.

### Exercise 15 — `Class.forName` over every name in the JAR

You write a loop scanning all classes and calling `Class.forName(className)` during training. Is this the best approach?

**Answer:** No. It can trigger initialization/side effects, load unnecessary classes, bloat the archive, and fail on classes requiring different environments. Prefer exercising **actual usage paths**.

### Exercise 16 — Performance measurement

Why must you measure multiple runs rather than running `java -Xshare:on` once?

**Answer:** Startup is affected by OS file cache, CPU load, JIT, container/filesystem, network, and many other factors. Use baselines and repeated measurements under equivalent environments/configs to conclude.

## 17. Checklist for Deploying AppCDS Focused on Actually Used Classes

- [ ] Defined whether the target is startup, first-request, or memory sharing?
- [ ] Does the training workload traverse **truly critical** code paths?
- [ ] Distinguished classes present in JARs from classes loaded during a run?
- [ ] Avoided force-loading unused classes just to make the archive fuller?
- [ ] If using static workflow, generated `classlist` with `DumpLoadedClassList` from a representative run?
- [ ] Are classpaths across list/dump/runtime steps compatible, with JARs unmodified?
- [ ] Understood the class list includes JDK and framework classes, not just application classes?
- [ ] Verified classes are actually shared via `-Xlog:class+load=info`?
- [ ] Used `-Xshare:on` in tests/CI when needed to detect unusable archives?
- [ ] Ensured unarchived classes still load normally from JARs?
- [ ] If using dynamic workflow, does training exit cleanly to write the archive?
- [ ] Checked matching JDK build, OS/CPU architecture, and runtime image?
- [ ] Regenerating the archive after JDK/JAR/dependency/container changes?
- [ ] Analyzed classes loaded via reflection, agents, plugins, custom loaders where relevant?
- [ ] Avoided using `Class.forName` to scan and initialize all classes?
- [ ] Controlled archive write permissions and trusted build sources?
- [ ] Benchmarked multiple runs with/without the archive on identical workloads?
- [ ] Evaluated archive size vs startup effectiveness rather than maximizing class count?
- [ ] Considered first-request latency for classes only loaded when requests arrive?
- [ ] If using JDK 25+, evaluated the new AOT cache and benchmarked against AppCDS?
- [ ] Avoided obsolete CDS flags from very old guides?
- [ ] Documented training scenarios and archive regeneration triggers in the deployment pipeline?

## 18. Official References Still Valid

- [JDK 25 `java` launcher — Application Class Data Sharing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#application-class-data-sharing): explains why only actually used classes should be archived, static/dynamic archives, creation and verification via `class+load`, classpath constraints.
- [JDK 17 `java` launcher — Application Class Data Sharing](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html#application-class-data-sharing): `DumpLoadedClassList`, `SharedClassListFile`, `SharedArchiveFile`, `ArchiveClassesAtExit` workflows applicable on Java 17.
- [JEP 310 — Application Class-Data Sharing (Java 10)](https://openjdk.org/jeps/310): context of AppCDS extending CDS to application classes.
- [JEP 350 — Dynamic CDS Archives (Java 13)](https://openjdk.org/jeps/350): creating a dynamic CDS archive on application exit.
- [JEP 483 — Ahead-of-Time Class Loading & Linking (JDK 24)](https://openjdk.org/jeps/483): evolution step for AOT class loading/linking.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics (JDK 25)](https://openjdk.org/jeps/514): `-XX:AOTCacheOutput` and `-XX:AOTCache` workflow.
- [JEP 515 — Ahead-of-Time Method Profiling (JDK 25)](https://openjdk.org/jeps/515): additional warmup optimization on newer JDKs.
- [JDK 25 `java` launcher — Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache): new command syntax, compatibility conditions, and cache lifecycle.
- [JDK 25 `java` launcher — Restrictions on Class Path and Module Path](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#restrictions-on-class-path-and-module-path): JAR/classpath/module path restrictions when using CDS archives.

**Conclusion:** To select classes **actually used by the application**, run a **representative training workload**, collect loaded classes or create a dynamic archive, and verify key classes are loading from the shared archive in the real runtime. Do not stuff every class from all JARs into the archive simply because they exist. Unarchived classes can still load normally from JARs; optimizations must be measured across startup, first-request, and footprint. On JDK 25+, evaluate modern AOT cache as well, while keeping workload-driven selection at the core.