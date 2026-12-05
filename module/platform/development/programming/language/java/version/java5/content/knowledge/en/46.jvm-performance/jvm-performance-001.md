# Class Data Sharing (CDS) and Shared Class Metadata

## 1. Context and Goals

Class Data Sharing (CDS) is a HotSpot JVM mechanism that helps reduce startup cost and part of the memory footprint by preparing class data ahead of time into an archive. When the JVM starts, it can map the archive into memory and use the prepared class metadata instead of repeating all the work of loading, parsing, and building runtime structures for those classes.

CDS was introduced in HotSpot starting in Java 5. The first version had a very narrow scope: it only supported the HotSpot Client VM and Serial GC on supported platforms at the time. These historical limitations are not how CDS is used on a modern JDK.

CDS has been expanded across multiple releases:

- **AppCDS (JDK 10):** extends the archive to include application and library classes.
- **Dynamic CDS Archives (JDK 13):** creates an archive from the classes actually loaded during a run, reducing manual preparation steps.
- **Default CDS archive (JDK 12 on eligible 64-bit builds):** the JDK ships a prebuilt base archive and enables CDS by default on many modern distributions.
- **AutoCreateSharedArchive (JDK 19):** automatically creates or refreshes a dynamic archive as configured when needed.

CDS remains a useful HotSpot feature. It is not a portable Java SE API, but a capability of a specific JVM and launcher options. Therefore, you should check the actual JDK/vendor before adding CDS flags to deployment configurations.

After this lesson, you will be able to:

- Explain what data a CDS archive contains and why it can reduce startup cost.
- Distinguish base CDS, AppCDS, dynamic archives, and the AOT cache.
- Understand the differences between Java 5 CDS and how it is used on a modern JDK.
- Use the default archive and `-Xshare` options.
- Create, load, and verify a dynamic AppCDS archive.
- Select a representative class workload to include in an archive.
- Identify conditions that make an archive incompatible.
- Measure startup and footprint benefits using appropriate metrics.
- Protect archives and handle cases where the JVM skips an archive.

## 2. What Does CDS Store and Share?

When the JVM starts, it needs to load foundational classes and build many metadata structures to manage classes, methods, constant pools, and related information. This work is repetitive across application runs.

CDS prepares a set of class data into an archive ahead of time. At runtime, HotSpot can map the appropriate part of the archive into memory in read-only mode. On the same machine, multiple compatible JVMs can map and share those read-only data pages.

~~~text
                  CDS archive trên đĩa
                           |
              +------------+------------+
              |                         |
              v                         v
         JVM process A              JVM process B
              |                         |
              +-----------+-------------+
                          |
                          v
              Read-only mapped pages
              dùng chung trên cùng host
                          |
              +-----------+-----------+
              |                       |
              v                       v
       Runtime state A         Runtime state B
       heap/thread riêng       heap/thread riêng
~~~

The shared portion is the eligible archive data, not the entire runtime state of the application. Each JVM still has its own heap, threads, mutable objects, connections, sessions, and business state.

CDS can provide two benefits:

1. **Startup:** the JVM uses prepared class data, reducing part of the class loading and class metadata processing work.
2. **Footprint on the same host:** read-only archive pages can be mapped concurrently by multiple JVMs, reducing duplication of part of the metadata in physical RAM.

Do not think of CDS as a snapshot of the entire application. It does not store request state, user data, running transactions, or the entire heap of a process to restore on the next run.

## 3. CDS Is Not a Conventional JIT Bytecode Cache

CDS focuses on class metadata and related data supported by the JVM for storage in an archive. It is not simply a cache of JIT-compiled methods so that subsequent runs no longer need to compile them.

Distinguishing the concepts:

| Mechanism | Primary purpose |
| --- | --- |
| CDS | Share and reuse prepared class data, reducing startup cost and part of the footprint. |
| AppCDS | Extend CDS to store eligible application/library classes. |
| Dynamic CDS archive | Collect classes loaded during a run and create a supplementary archive. |
| JIT compilation | Compile bytecode into machine code at runtime to improve execution speed. |
| AOT cache (JDK 24+) | Cache ahead-of-time optimization artifacts; scope may be broader than CDS and depends on the JDK version. |

CDS can support other JVM startup optimizations, but you should not equate a CDS archive with a compiled machine-code cache or a cache of the entire object graph.

## 4. History and Version Boundaries

The name CDS appeared in Java 5, but its implementation scope has changed significantly:

| Version | Milestone | Practical meaning |
| --- | --- | --- |
| Java 5 | Initial CDS in HotSpot | Narrow support, only HotSpot Client VM and Serial GC on supported platforms. This is historical context, not a current deployment configuration. |
| Java 10 | AppCDS extended to applications (JEP 310) | Can archive application and library classes, not just foundational classes. |
| Java 12 | Default CDS archive on eligible 64-bit builds | Many JDKs ship a prebuilt base archive and enable CDS automatically. |
| Java 13 | Dynamic CDS Archives (JEP 350) | Can create an archive from loaded classes when the application exits. |
| Java 19 | AutoCreateSharedArchive | Automatically creates or replaces an unsuitable archive according to runtime rules. |
| Java 24 | AOT cache | Adds a separate AOT caching mechanism; not identical to traditional CDS archives. |

CDS is a HotSpot feature, and options such as `-XX:SharedArchiveFile` are not a guarantee that every JVM implementation supports them. Different JDK vendors, architectures, or builds may have different behavior and support levels.

When reading older documentation about Java 5, avoid applying the Client VM/Serial GC limitations, archive locations, class lists, or archive creation workflows of that era as-is to modern JDKs.

## 5. Default CDS Archive on Modern JDKs

On many modern JDK distributions, a base CDS archive is provided out of the box with the JDK and enabled automatically unless disabled. For Oracle JDK 25, the documentation describes a pre-packaged default archive that is used by default.

Example of running an application with automatic configuration:

~~~text
java -Xshare:auto -jar service.jar
~~~

`-Xshare:auto` allows the JVM to use the archive if the archive is suitable and can be loaded. This is the default mode on many modern JDKs; stating the option explicitly can be helpful in operational scripts so readers understand the intent.

The default archive path is usually located under the JDK directory, for example:

~~~text
$JAVA_HOME/lib/server/classes.jsa
~~~

On Windows, a common location is:

~~~text
%JAVA_HOME%\bin\server\classes.jsa
~~~

Do not hard-code this path into your application. The actual location depends on the distribution, platform, architecture, and how the runtime is packaged.

The default archive typically contains a set of foundational classes chosen to serve most applications. If an application has many framework and custom library classes, the default archive does not necessarily cover most of that application's class loading cost. AppCDS addresses this extension.

## 6. Meaning of the -Xshare Options

Common values:

| Option | Meaning |
| --- | --- |
| `-Xshare:auto` | Use CDS when the archive is suitable and loadable; otherwise, the JVM can continue loading classes normally. |
| `-Xshare:on` | Require CDS to be enabled; the JVM may abort startup if the archive cannot be used. |
| `-Xshare:off` | Disable CDS for that run. |
| `-Xshare:dump` | Create a static archive using HotSpot's dump process and class list. |

Example of disabling CDS to establish a comparison baseline:

~~~text
java -Xshare:off -jar service.jar
~~~

`-Xshare:on` is useful for testing to confirm whether an archive can actually be loaded. Current JDK documentation warns against using it as a routine production configuration, because a JDK/VM option change or an incompatible archive can cause the JVM to exit immediately at startup.

In production, keep the safe fallback behavior of `-Xshare:auto` unless there is a clear, verified reason for a different policy.

## 7. AppCDS: Extending the Archive to Application Classes

AppCDS extends CDS to include classes beyond the JDK's foundational classes, such as:

- Classes in framework libraries.
- Application classes inside JARs.
- Classes on the runtime image or module path when requirements are met.
- Certain classes loaded by custom class loaders if the loader and classes meet the JVM's archive rules.

AppCDS can be useful for services with many dependencies, large frameworks, or applications launched as multiple identical JVMs on the same host.

Not every class can be archived. Archiveability depends on the class loader, class source, module/class path configuration, class kind, and HotSpot conditions. Unsuitable classes are still loaded by the JVM through the normal process.

### 7.1. Why Is a Representative Workload Needed?

An archive can only contain classes discovered or selected during archive creation. With a dynamic archive, the JVM records the classes actually loaded during the archive-creation run.

If you only run the application in health-check mode without exercising framework initialization flows, routes, serializers, or plugins, the archive may miss classes used in real workloads.

The archive creation process should include:

1. Starting the application with an equivalent production configuration.
2. Running important initialization flows.
3. Exercising commonly used features and modules.
4. Running a representative set of requests if doing so helps load the required classes.
5. Stopping the application in a controlled way so the JVM completes archive creation.

There is no need to force every class that might exist into the archive. Selecting the set of classes that are actually useful keeps the archive smaller and reduces creation, storage, and deployment costs.

## 8. Creating a Dynamic CDS Archive with ArchiveClassesAtExit

Dynamic CDS is a simple starting point for many applications. The JVM writes the archive when the application exits normally.

Example of creating an archive:

~~~text
java -XX:ArchiveClassesAtExit=service.jsa -jar service.jar
~~~

During this run, the JVM uses the base CDS archive if available and writes an additional dynamic archive containing eligible loaded classes that are not already in the base archive.

After the archive is created, run the application with the archive:

~~~text
java -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

A dynamic archive stores information about the base archive it depends on. In typical cases, specifying the dynamic archive is sufficient for HotSpot to locate the corresponding base archive. When you need to use a specific static archive as the base, you can specify both archives according to the JDK's syntax.

On Windows, the separator between the static and dynamic archives in the `-XX:SharedArchiveFile` value is a semicolon (`;`), not a colon (`:`).

### 8.1. The Archive Is Created When the JVM Exits

`-XX:ArchiveClassesAtExit` does not create the archive immediately when the application starts. The JVM creates the archive during shutdown. If the process is forcefully killed, crashes, or does not go through a proper shutdown path, you should not assume the archive was written completely.

Archive creation can add overhead during startup and shutdown. Therefore:

- Do not enable archive creation on every production startup without a clear plan.
- Create the archive during a build/training pass or in a staging environment with a representative workload.
- Only include completed and verified archives in images/deployments.
- Do not let multiple processes write to the same archive file concurrently.

## 9. Automatically Creating Archives with AutoCreateSharedArchive

Since JDK 19, HotSpot has the `-XX:+AutoCreateSharedArchive` option to automate creating and using dynamic archives.

Example:

~~~text
java -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

When the archive file does not yet exist or is invalid according to the rules of a JDK supporting this option, the JVM can create the archive on exit. If the archive was created by a different JDK build, the runtime may ignore it and recreate it according to version rules.

A CDS archive is tied to a specific JDK build. Do not treat a `.jsa` file as a shared artifact across all JDKs, vendors, or CPU architectures. When changing JDK builds, let the mechanism recreate it or build a new archive in the corresponding pipeline.

Compatibility note: according to JDK 25 documentation, archives created prior to JDK 19 may be ignored by `AutoCreateSharedArchive` without being automatically loaded or replaced. When using this automatic option with an existing archive, verify the archive's origin and version.

## 10. Creating a Static AppCDS Archive with a Class List

Dynamic archives are usually simpler, but static archives remain useful when you want explicit control over the class set or want to share one archive across multiple applications with compatible class paths.

General process:

1. Run the application with CDS disabled to record loaded classes.
2. Use the class list to create a static archive.
3. Run the application with the newly created archive.
4. Check the logs to confirm classes are loaded from the shared archive.

Example of generating a class list:

~~~text
java -Xshare:off -XX:DumpLoadedClassList=service.classlist -cp service.jar com.example.Main
~~~

Create the static archive:

~~~text
java -Xshare:dump -XX:SharedArchiveFile=service-static.jsa -XX:SharedClassListFile=service.classlist -cp service.jar
~~~

Use it:

~~~text
java -XX:SharedArchiveFile=service-static.jsa -cp service.jar com.example.Main
~~~

These examples illustrate the modern HotSpot workflow; options, classpath, and support must be verified on the exact target JDK. JDK 25 documentation states that the classpath for the dump step may only include suitable JARs. For modular applications, the specific rules of the module path must be followed.

A static archive can contain base and application class sets differently from a dynamic archive. Only choose a static archive when there is a specific operational need; do not increase pipeline complexity if a dynamic archive already meets your needs.

## 11. Verifying That Classes Are Loaded from the Archive

Successfully creating an archive file does not prove that all desired classes are being used from the archive. You need to verify via class loading logs or CDS logs.

On modern JDKs, you can use unified logging:

~~~text
java -Xlog:class+load=info -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

In the output, classes loaded from the archive usually show a source similar to `shared objects file`. CDS logs can help determine whether the archive was loaded and which classes were accepted by the archive:

~~~text
java -Xlog:cds=info -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

`-Xlog` belongs to the logging system of newer JDKs, not Java 5 syntax. On older runtimes, `-verbose:class` can be used for observation, though log format and detail level vary by version.

Do not leave verbose class loading logging enabled long-term in production if the overhead and log volume are unnecessary. Use it during testing, staging, or a controlled diagnostic window.

## 12. Archive Compatibility Conditions

A CDS archive is not an independent file that can be arbitrarily moved to another runtime. Some important conditions per JDK 25:

| Condition | Impact |
| --- | --- |
| Different JDK build | The archive may not be loaded; archive contents depend on the JDK build. |
| Different OS/CPU architecture | The archive may be incompatible with the target platform. |
| JAR on class path or module path modified | The archive may be rejected. |
| Creation class path differs from runtime class path | The archive creation class path must match or be a prefix of the runtime class path per current rules. |
| Class path or module path contains a non-empty directory | Does not meet JDK 25 CDS requirements; the archive may not be created or loaded. |
| Module path uses exploded modules | JDK 25 requires modular JARs for an archived module path. |
| Module options changed | Part or all of the archive/module graph may not be used. |
| Using `--patch-module`, `--upgrade-module-path`, or `--limit-modules` | According to JDK 25 documentation, CDS is disabled in these cases. |

These are the rules of the modern runtime referenced in this lesson, not a contract applying to every Java version since 5. Read the launcher documentation for the exact JDK you are deploying, as conditions have changed over time.

### 12.1. Tying the Archive to the Artifact and JDK Build

A deployment pipeline should treat the archive as an artifact dependent on:

- JDK vendor and version/build.
- Operating system and CPU architecture.
- Application version.
- Set of dependency JARs.
- Class path/module path and related options.
- Workload used during archive creation.

When any component changes, evaluate whether the archive is still valid or must be recreated. Do not reuse an old archive just because the file name still exists.

## 13. Custom Class Loaders and Non-Archiveable Classes

AppCDS can support classes loaded by custom class loaders under conditions permitted by HotSpot. However, not every class loader or every class is automatically archived.

Factors that can affect this:

- How the class loader locates and defines classes.
- The bytecode source and the stability of that source.
- Delegation relationships between loaders.
- Dynamically generated classes or bytecode generated at runtime.
- Modules, packages, protection domains, and JVM constraints.

Classes generated by proxies, bytecode generation, or runtime plugins may not be suitable for a static archive if they do not exist or are not loaded during archive creation. In that case, the JVM continues using normal class loading.

Do not change class loaders just to force every class into the archive. First measure startup, identify which classes account for significant cost, and check HotSpot support for that exact loader type.

## 14. Performance Benefits and Limits

CDS can significantly improve startup for small applications or applications where base class initialization accounts for a large proportion of total runtime. For large applications where startup is dominated by I/O, dependency injection, service connections, migrations, or business work, the relative benefit may be smaller.

Do not assume CDS always reduces the displayed RSS of each individual process. Memory-mapped archive pages may appear in each process's memory metrics even though they are physically shared. When analyzing footprint, distinguish:

- RSS (resident set size) of each individual process.
- PSS (proportional set size) or an equivalent metric to apportion shared pages.
- Actual total physical memory of the JVMs on the host.
- Heap committed/used, metaspace, and native memory.

CDS does not replace heap, GC, thread, classpath, or framework initialization tuning. It optimizes a portion of the cost related to classes and archivable JVM data.

### 14.1. Measuring the Right Target

To evaluate CDS, you should measure:

1. Startup time from process creation to actual readiness.
2. Time until the first request meets target latency.
3. CPU time during the startup phase.
4. RSS/PSS and total host memory when running multiple JVMs.
5. The proportion of desired classes actually loaded from the archive.
6. The time and cost of creating the archive.

Compare multiple runs, keep configuration/JDK/workload equivalent, and distinguish cold start from warm filesystem cache. Do not draw conclusions from a single run or a Hello World number.

## 15. Protecting and Managing Archives

A CDS archive is an input to the JVM. Anyone who can replace the archive can affect the data the runtime uses when loading classes. Therefore:

- Only allow authorized pipeline/build identities to create and replace archives.
- Place archives in directories with restricted write permissions.
- Do not load archives of unknown origin from users or untrusted sources.
- Verify integrity during storage/transfer according to organizational mechanisms.
- Deploy the archive alongside the JDK version and artifact that created it.
- Do not allow multiple jobs to write to the same archive path concurrently.

The `-XX:+VerifySharedSpaces` option can check CRC32 to detect accidental corruption in an archive. CRC32 is not a digital signature and does not authenticate the archive's origin; access permissions and supply chain processes still need to be protected.

## 16. Practical Deployment Workflow

~~~text
Chọn JDK build và artifact ứng dụng
                 |
                 v
       Chạy workload đại diện
                 |
                 v
      Tạo dynamic CDS archive
                 |
                 v
     Kiểm tra archive được tạo
                 |
                 v
   Chạy lại với SharedArchiveFile
                 |
                 v
 Xác minh class loading và log CDS
                 |
                 v
 Đo startup / latency / PSS / CPU
                 |
          +------+------+
          |             |
          v             v
      Có lợi ích     Không có lợi ích
          |             |
          v             v
 Đưa vào deployment  Bỏ archive hoặc
 và version hóa       thử cấu hình khác
~~~

In CI/CD, the archive should be created using the same JDK image and dependency set that will be deployed. You can store the archive alongside the application artifact or build it inside the image build depending on your packaging architecture. Do not create an archive with a different JDK and assume the runtime will accept it.

If the workload changes significantly, such as adding modules or enabling new plugins, recreate the archive so the necessary classes are collected. Monitor the ratio of archived classes used and archive creation cost per release.

## 17. When Should You Use CDS/AppCDS?

CDS is worth trying when:

- The application starts frequently or scales out across many processes.
- Startup latency directly impacts time to serve.
- Multiple identical JVMs run on the same host.
- The application uses large frameworks/dependencies and has a stable class set.
- You have a pipeline that ties archive creation to JDK and dependency versions.

CDS may offer little benefit when:

- Processes are long-lived and startup is not an issue.
- The application mainly waits on external services or I/O work during startup.
- The class path changes constantly, forcing frequent archive recreation.
- Most classes are dynamically generated and unsuitable for archiving.
- The cost of creating, storing, and verifying the archive exceeds the measured benefit.

Do not enable advanced CDS options simply because they exist. Start with default CDS, then measure whether AppCDS improves your specific application.

## 18. Common Mistakes

| False assumption | Reality |
| --- | --- |
| CDS stores the entire application heap. | CDS focuses on class metadata and supported related data; it is not a snapshot of the entire application state. |
| CDS is a portable Java SE API. | Archives and flags like `-XX:SharedArchiveFile` are JVM-specific features/options, primarily HotSpot. |
| Java 5 limitations apply to newer JDKs. | Java 5 CDS had very narrow support; AppCDS and dynamic archives were expanded in later JDK releases. |
| The default archive contains all application classes. | The base archive mainly contains foundational classes; AppCDS adds eligible application classes. |
| Every class is archived. | Class loaders, class sources, modules, and runtime conditions can prevent classes from being archived. |
| An archive works on any JDK. | Archives depend on the JDK build, platform, and class/module path configuration. |
| Creating a dynamic archive needs no workload. | The archive only collects loaded classes; an incomplete workload misses important classes. |
| `ArchiveClassesAtExit` writes the archive immediately at startup. | The JVM creates the archive on exit; a process crash may fail to produce a complete archive. |
| `-Xshare:on` is the safest production choice. | This flag can cause the JVM to exit if the archive cannot be used; use it for testing. |
| `-Xshare:auto` always makes the application faster. | Benefits depend on the workload; you must measure startup, CPU, and memory. |
| Per-process RSS increasing means CDS increases actual memory. | Shared memory-mapped pages can be counted in multiple processes' RSS; check PSS/host total. |
| CRC32 verifies an archive comes from a trusted source. | CRC32 only detects certain corruptions; it does not replace signatures or origin control. |
| Old archives still work after changing the JDK or JARs. | Archives may be rejected or invalidated; recreate them for the new artifact/JDK. |

## 19. Self-Check Exercises

**Question 1.** What problem does CDS solve?

**Answer:** Reduces part of the startup cost by archiving prepared class data and allowing read-only pages to be shared across compatible JVMs on the same host.

**Question 2.** How does AppCDS differ from base CDS?

**Answer:** AppCDS extends the archive to include eligible application and library classes, not just the JDK's foundational classes.

**Question 3.** At what stage is a dynamic CDS archive created?

**Answer:** With `-XX:ArchiveClassesAtExit`, the JVM creates the archive when the application exits.

**Question 4.** Why is a representative workload needed when creating an archive?

**Answer:** A dynamic archive is based on classes actually loaded during the run; an incomplete workload will fail to record important classes.

**Question 5.** How do `-Xshare:auto` and `-Xshare:on` differ?

**Answer:** `auto` allows fallback when the archive cannot be used; `on` requires CDS and can cause the JVM to exit if the archive is invalid.

**Question 6.** Why can't a single archive be used across all JDKs?

**Answer:** The archive depends on the JDK build, platform, class path/module path, and archive creation options.

**Question 7.** Why can per-process RSS be misleading when measuring CDS?

**Answer:** Multiple processes can map the same read-only pages; RSS may count those pages toward each process even though physical memory is shared.

**Question 8.** Does CDS replace JIT compilation?

**Answer:** No. CDS prepares and shares class data; JIT compiles bytecode into machine code at runtime to speed up execution.

## Key Takeaways

CDS is a HotSpot mechanism that uses an archive of prepared class data to reduce startup cost and share part of the read-only metadata across compatible JVMs on the same host. Java 5 only had very limited CDS; AppCDS arrived in JDK 10, dynamic archives in JDK 13, and a default archive is enabled out of the box on many modern JDKs. Start with `-Xshare:auto`; use AppCDS when startup of application classes is a significant cost. Dynamic archives require a representative workload and are created when the JVM exits. Archives depend on the JDK build, OS/CPU, JARs, and class/module path; you must verify class loading, measure startup/PSS/CPU, and protect archive write permissions before deploying to production.

### References

- [OpenJDK — JEP 310: Application Class-Data Sharing](https://openjdk.org/jeps/310): extending CDS to application classes starting in JDK 10.
- [OpenJDK — JEP 350: Dynamic CDS Archives](https://openjdk.org/jeps/350): creating dynamic archives on application exit.
- [Dev.java — CDS and AppCDS in HotSpot](https://dev.java/learn/jvm/other-tools/cds-appcds/): history, archive creation, verification, and troubleshooting.
- [Oracle JDK 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): default archive, AppCDS, and CDS controls.
- [Oracle JDK 25 — java command: Using CDS Archives](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): dynamic/static archives, AutoCreateSharedArchive, and compatibility conditions.
