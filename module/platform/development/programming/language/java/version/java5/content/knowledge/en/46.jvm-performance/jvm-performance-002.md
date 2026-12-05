# CDS Benefits and Limits for Startup Time and Memory Footprint

## 1. What Problem Does CDS Solve?

Class Data Sharing (CDS) is a HotSpot JVM mechanism that allows class-related data to be prepared ahead of time into an archive so multiple JVM runs can load and reuse it. Instead of each process performing all metadata processing work for the same set of classes, the JVM can map the data stored in the archive into the process's address space.

CDS is most useful when an application needs to start many times or when multiple JVMs run on the same host. It can reduce class loading work at startup and reduce the amount of metadata that must be created separately for each process.

CDS does not automatically make an application run faster in every phase. It is an optimization for class loading and metadata usage; framework initialization time, database connections, reading configuration files, JIT compilation, and business processing still exist.

## 2. At What Level Does CDS Operate?

During archive creation, the JVM writes eligible class data into one or more archive regions. At startup, the JVM maps the archive and uses the prepared data in place of part of the normal class processing work.

Some archive pages can be mapped concurrently by multiple JVMs and shared via the operating system's memory mechanism. Read-only pages are favorable for physical sharing across processes; data modified per process may require copy-on-write or private memory regions.

You can visualize it as:

~~~text
                 CDS archive trên đĩa
                         |
              memory-map khi JVM start
                         |
          +--------------+--------------+
          |                             |
       JVM process A                 JVM process B
          |                             |
   shared archive pages         shared archive pages
          |                             |
   private heap/metaspace       private heap/metaspace
   thread stacks/native         thread stacks/native
~~~

The diagram illustrates the idea of sharing archive pages. The application heap, thread stacks, runtime state, and many other memory areas still belong to each individual process.

## 3. CDS Has Existed Since Java 5 and Is Still Used

CDS appeared in HotSpot starting in Java 5, initially focusing on foundational JDK classes. Later versions expanded the ability to store application classes and how archives are created.

Key milestones:

| Version | Development |
| --- | --- |
| Java 5 | Initial CDS for a set of foundational JVM classes |
| JDK 10 | AppCDS extended to archive application classes and contributed to OpenJDK |
| JDK 12 | Default CDS archive enabled broadly in HotSpot |
| JDK 13 | Dynamic CDS archive allowing an archive to be written from an application run |

These milestones explain why a concept from Java 5 remains useful in modern JDKs. Specific JVM flags and capabilities may differ across vendors; the examples below use HotSpot/OpenJDK.

## 4. What Does a CDS Archive Contain?

An archive stores pre-processed class data, including metadata and related structures that the JVM can share. Depending on the version, the archive may also contain selected heap data, such as archived string literals.

CDS is not a copy of the entire application heap. It does not store request state, mutable business objects, thread stacks, sockets, database connections, or every object created at startup.

Nor should CDS be confused with the JIT code cache. CDS mainly helps class loading and class-related data; it does not replace the JIT process of compiling methods into machine code at runtime.

## 5. Benefits for Startup Time

Part of Java startup consists of finding, reading, verifying, and building runtime metadata for classes. When eligible classes are already in the archive, the JVM can reuse the prepared data and reduce part of that work.

Benefits may be more noticeable for:

- Applications with many foundational or framework classes used repeatedly.
- Services that spawn many new processes per day.
- CLIs or short-lived jobs where startup accounts for a large share of total time.
- Multiple instances running together on the same server or node.
- Serverless/container workloads that frequently create new JVMs, if the archive is packaged and accessed efficiently.

The degree of improvement depends on the number of eligible classes shared, storage speed, CPU, page cache, classpath, and the remaining startup time.

## 6. Benefits for Memory

When multiple JVMs use the same archive, archive pages can be physically shared instead of each process keeping an identical copy of metadata. This can reduce total physical memory when running multiple instances of the same JDK and application.

CDS can also reduce part of the metadata that must be created separately in the class management area. However, private heap, runtime objects, threads, buffers, native allocations, and non-shareable metadata still require private memory.

A single JVM typically sees smaller memory savings than multiple JVMs on the same host. The greatest value usually comes from sharing immutable data across multiple processes.

## 7. Distinguishing RSS, PSS, and Private Memory

When measuring memory, do not look only at RSS:

- RSS (Resident Set Size) counts pages resident in the process; shared pages can be counted in the RSS of multiple processes.
- PSS (Proportional Set Size) divides shared pages proportionally among the processes using those pages.
- Private clean/dirty reflects pages belonging solely to the process or that have become private copies.
- Heap committed/used and Metaspace are JVM metrics, not identical to process RSS/PSS.

If two JVMs map the same archive, adding the RSS of the two processes can double-count shared pages. When evaluating total physical memory, PSS or an OS tool that reports shared pages is usually more useful.

On Linux you can check `/proc/<pid>/smaps` or a tool like `smem`; on other operating systems use equivalent tools. Do not compare metrics with different definitions across environments.

## 8. CDS Does Not Guarantee Higher Throughput

CDS primarily affects startup and metadata footprint. Once the application has started, throughput usually depends on workload, JIT, allocation, GC, lock contention, I/O, and application design.

If startup accounts for only 2% of the total runtime of a service that lives for many days, reducing part of startup may not make a noticeable difference in long-term throughput. For a CLI running for a few seconds, the same startup savings can be highly significant.

Evaluate CDS against specific goals: startup latency, time-to-ready, memory per instance, or total host memory. Do not use a single generic "performance" metric for every case.

## 9. Default CDS, AppCDS, and Dynamic CDS

Three common terms:

| Type | Content |
| --- | --- |
| Default CDS | Archive provided by the JDK for eligible foundational classes |
| AppCDS | Archive adding selected application classes from eligible classpath/module path |
| Dynamic CDS | Archive created by the JVM from classes loaded during an application run |

Default CDS is usually available in modern HotSpot builds. AppCDS is useful when you want to share application/framework classes. Dynamic CDS reduces the effort of manually creating a class list because the JVM writes the archive when the process exits.

Not every Java distribution has the same archive, flags, or behavior. Confirm with the exact JDK vendor/version used in production.

## 10. Selecting the Sharing Mode with -Xshare

HotSpot provides the main modes:

| Option | Meaning |
| --- | --- |
| `-Xshare:auto` | Use the archive if the JVM can; otherwise, continue in the appropriate non-shared mode |
| `-Xshare:on` | Require sharing to be enabled; if the archive cannot be used, the JVM may refuse to start |
| `-Xshare:off` | Disable CDS for baseline comparison or diagnostics |

On many modern HotSpot JDKs, `auto` is the default. Do not rely on defaults when you need a repeatable benchmark; specify the mode explicitly in each run.

`-Xshare:off` is useful for measuring a baseline, while `-Xshare:on` is useful for verifying mandatory archive configuration. In flexible deployments, `auto` allows the JVM to continue running when the archive is unavailable, but logs are needed to know whether sharing was actually used.

## 11. Creating a Class List with a Representative Run

For static AppCDS archives, you can record classes loaded during a representative run using `-XX:DumpLoadedClassList`:

~~~text
java -XX:DumpLoadedClassList=app.classlist -cp app.jar com.example.Main
~~~

This run needs to exercise representative startup flows. If a class is only loaded in a rarely used feature, that class may not appear in the list and will not be archived.

An application with multiple profiles or plugins may need to run different representative scenarios and merge class lists per JDK guidance. Do not put arbitrary classes into the list without checking archiveability.

## 12. Creating a Static AppCDS Archive

Once you have a class list, create the archive using the same JDK and classpath expected at runtime:

~~~text
java -Xshare:dump ^
  -XX:SharedClassListFile=app.classlist ^
  -XX:SharedArchiveFile=app.jsa ^
  -cp app.jar
~~~

The example uses the Windows Command Prompt line-continuation character. In POSIX shells, use a backslash to continue lines or write the command on a single line.

The `-Xshare:dump` command tells the JVM to create the archive rather than running the application's main as a normal startup. Package the archive alongside the application artifact and record the JDK build, classpath, module path, and configuration used to create it.

Do not use a class list/archive created by an incompatible runtime without checking. If dump fails, read the JVM messages; do not treat the existence of an archive file as proof of a valid archive.

## 13. Running the Application with an AppCDS Archive

Once the archive has been created, specify the archive and keep the corresponding classpath:

~~~text
java -Xshare:on ^
  -XX:SharedArchiveFile=app.jsa ^
  -cp app.jar com.example.Main
~~~

Use `-Xshare:on` when you want to verify that the archive is actually accepted by the JVM. If you want flexible execution, use `-Xshare:auto` and verify the logs.

An archive does not automatically cause every class in the application to be shared. The JVM only uses archive data for eligible classes that match the relevant runtime/class loader/classpath.

## 14. Dynamic CDS Archive

Starting in JDK 13, HotSpot supports creating a dynamic archive when the application exits using `-XX:ArchiveClassesAtExit`:

~~~text
java -XX:ArchiveClassesAtExit=app-dynamic.jsa ^
  -cp app.jar com.example.Main
~~~

After the archive-creation run, use the archive on subsequent runs:

~~~text
java -Xshare:on ^
  -XX:SharedArchiveFile=app-dynamic.jsa ^
  -cp app.jar com.example.Main
~~~

A dynamic archive collects eligible classes that were loaded during the archive-writing run. Therefore, the training run must represent important startup flows.

If the archive is created from a workload missing commonly used plugins or features, the sharing benefits for those classes will not be present. Recreate the archive when changing the JDK or application contents according to runtime compatibility requirements.

## 15. Archive Compatibility Conditions

An archive is tied to the JVM environment that created it. Factors that must be kept consistent or verified include:

- JDK vendor, version, and build.
- CPU architecture and operating system platform.
- Classpath and classpath entry order.
- Module path and module configuration if relevant to the archive.
- JVM options affecting layout or sharing mode.
- Actual JAR/class contents at the paths referenced by the archive.

Especially with AppCDS, changing the classpath, JAR order, or artifact contents can cause classes to no longer match the archive. Create the archive in the build/release pipeline for the exact final artifact rather than using an uncontrolled shared archive.

## 16. Class Loaders and Eligible Classes

CDS cannot share every class regardless of class loader. Archiveability depends on the loader, class source, and implementation conditions.

Foundational classes and application classes loaded via built-in class loaders are the primary target group of CDS/AppCDS. Classes created by custom class loaders, dynamically generated bytecode, framework proxies, or plugin loaders may not be archived as desired.

Do not assume that a class inside a JAR is guaranteed to be shareable. Verify class load logs and archive results on the target JDK. With plugin systems or custom loaders, real benchmarks may show a low sharing ratio.

## 17. Impact of Java Agents and Bytecode Transformation

A Java agent can transform class bytes via `ClassFileTransformer`. When a class is modified during loading, the ability to use archive data can be affected depending on ordering and JVM/provider behavior.

Some classes may not be shared or may not be able to use the archive as expected when transformers, class redefine/retransform, or specialized instrumentation are present. Agents themselves can also increase startup time because they must initialize helpers and process classes.

If production uses APM, coverage, tracing, or security agents, you must create the archive and benchmark with that exact set of agents. Do not benchmark CDS in an agent-free environment and extrapolate the results to production.

## 18. CDS Does Not Replace Other Startup Optimizations

CDS only addresses part of the startup cost. Other factors can still dominate:

- Initializing dependency injection containers and frameworks.
- Classpath, annotation, or resource scanning.
- Reading configuration, secrets, and files.
- Connecting to databases, brokers, DNS, or service discovery.
- JIT compilation and warm-up.
- Creating threads, caches, and business objects.
- I/O, CPU quota, and host contention.

If startup is mainly blocked by network connections or framework initialization, CDS may yield only a small improvement. Measure the time of each phase before investing in creating and operating archives.

## 19. Verifying Whether Classes Are Shared

Do not just check that the JVM starts successfully. Use unified logging on JDK 9+:

~~~text
java -Xshare:on ^
  -XX:SharedArchiveFile=app.jsa ^
  -Xlog:cds=info,class+load=info ^
  -cp app.jar com.example.Main
~~~

Class loading logs can indicate the class load source, including the shared archive when a class is taken from the archive. Log tags and contents may vary across JDK builds; check your specific runtime documentation.

If the JVM falls back to normal class loading, find out why the archive could not be used: mismatched classpath, incompatible archive, ineligible classes, or invalid configuration options.

## 20. Designing a Fair Startup Benchmark

A CDS benchmark needs to measure actual process startup, not just a method inside a running JVM. A reliable procedure:

1. Choose the same JDK build, application artifact, and configuration.
2. Prepare two modes: CDS enabled and CDS disabled.
3. Run multiple independent processes for each mode.
4. Measure from process start to a meaningful readiness signal.
5. Use the same data, dependencies, and startup workload.
6. Record both cold-ish and warm page-cache conditions if production experiences both.
7. Compare median, p90/p95, and distribution, not just a single run.
8. Check logs to confirm the archive was actually used.

Do not use the time of `java -version` as a proxy for application startup. Do not use JMH as the primary tool to measure process startup; JMH is suited for benchmarking code running inside a JVM, whereas startup requires a harness that spawns new processes.

## 21. Measuring Memory Properly

To evaluate memory, run multiple instances on the same host with the same heap configuration and workload. Collect:

- RSS, PSS, and shared/private pages at the OS level.
- Heap used/committed.
- Metaspace or appropriate class metadata metrics.
- Number of JVMs and sampling timestamps.
- Load level and warm-up state.
- Native memory, thread stacks, and direct buffers if relevant.

Compare the total PSS of all processes and the per-instance memory level. If you only sum RSS, shared archive pages may be double-counted.

Separate startup time from steady state. An archive may reduce initial footprint while application heap or caches grow once the workload is active.

## 22. Deployment in Containers and Multiple Instances

CDS can be useful when multiple containers/JVMs run on the same node and use the same JDK/application archive. If the archive resides inside an image or volume, ensure the path exists, read permissions are appropriate, and the artifact matches the running image.

The ability to share physical pages depends on how the archive is stored/mounted and the host's page cache. Two containers using two separately copied archive files should not be assumed to achieve the same level of physical sharing.

In autoscaling environments, weigh archive creation cost, image size, rollout time, and invalidation risk during deployment. Archives must be versioned alongside the application artifact; do not reuse an old archive just because the filename has not changed.

## 23. When an Archive Cannot Be Used

Common causes:

- Incompatible JDK build or architecture.
- Changed classpath/module path.
- JAR contents modified after archive creation.
- Missing, corrupted, or unreadable archive.
- Ineligible class loader or class.
- JVM options altering sharing conditions.
- Transformers/agents preventing certain classes from using the archive as expected.

With `-Xshare:auto`, the JVM can proceed without using the archive. With `-Xshare:on`, startup can fail when a required archive cannot be used. Choose the behavior according to availability requirements and observe logs rather than ignoring warnings.

## 24. Operational Limits and Trade-Offs

| Potential benefit | Limit/trade-off |
| --- | --- |
| Reduced class loading work | Applies only to eligible classes present in the archive |
| Reduced private metadata | Heap, threads, and native memory remain private |
| Sharing archive pages across JVMs | PSS/RSS must be measured properly to see the benefit |
| Reduced startup latency | Does not reduce every application initialization phase |
| AppCDS shares application classes | Classpath, JDK, and class loader constraints apply |
| Dynamic CDS reduces class list effort | Requires a representative run and archive writing overhead |
| Archive can be packaged with release | Must be versioned, regenerated, and checked for compatibility |
| Can be used with agents | Transformers and agents may reduce sharing ratio or increase startup |

There is no universal improvement percentage for all applications. Benefits must be measured on the actual workload, JDK, host, and deployment topology.

## 25. Process for Adopting CDS in a Project

A controlled adoption workflow:

1. Measure baseline startup and memory with CDS disabled.
2. Identify the HotSpot/vendor JDK and available archive types.
3. Choose static AppCDS or dynamic CDS if application classes are significant.
4. Run a representative workload to create the class list/archive.
5. Package the archive with the exact application artifact and JDK build.
6. Run with `-Xshare:on` in tests to detect incompatibilities.
7. Use logs to verify the proportion of classes loaded from the archive.
8. Benchmark multiple processes and multiple instances on the same host.
9. Test with production-like agents, plugins, module paths, and containers.
10. Monitor startup, PSS, fallbacks, and archive errors after rollout.

If the archive does not bring meaningful improvement or operational cost outweighs the benefit, you can keep default CDS or not use AppCDS for that application.

## 26. Common Mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Treating CDS as a JIT cache | Wrong expectations of what is shared | Distinguish class metadata/archive from compiled code |
| Thinking CDS shares the whole heap | Incorrect memory estimates | Heap and application state remain private |
| Measuring RSS and summing across JVMs | Double-counting shared pages | Use PSS/shared-page metrics |
| Benchmarking only once | Noisy results | Run multiple processes and report distributions |
| Using a class list from an incomplete workload | Missing classes that need archiving | Train with representative startup paths |
| Replacing JARs while keeping the old archive | Archive mismatches artifact | Recreate archive for each new release |
| Ignoring class loaders | Lower sharing ratio than expected | Verify loaders and class load logs |
| Benchmarking without agents | Does not reflect production | Test with the exact set of agents |
| Assuming CDS increases throughput | Choosing the wrong evaluation metric | Measure startup, readiness, and memory separately |
| Using `-Xshare:auto` without checking logs | Not knowing whether the archive was used | Check unified logging |
| Assuming an existing archive file is valid | JVM may fall back or reject it | Test with `-Xshare:on` in CI |
| Not versioning the archive | Deploying the wrong old archive | Tie archive to JDK and application build |

## 27. Hands-On Exercises

**Exercise 1 — Identify default CDS.** Run a small application with CDS/class loading logs on the target JDK. Record which classes are loaded from the shared archive.

**Exercise 2 — Baseline.** Run the same application with `-Xshare:off` and `-Xshare:on`. Measure process startup to readiness across multiple runs.

**Exercise 3 — AppCDS class list.** Generate a class list with `-XX:DumpLoadedClassList`, then create a static archive with `-Xshare:dump`. Verify that the classpath and JDK are kept consistent.

**Exercise 4 — Dynamic CDS.** Create an archive using `-XX:ArchiveClassesAtExit` on JDK 13+. Start the next run with the archive and verify the logs.

**Exercise 5 — Representative workload.** Compare an archive created from a minimal startup with an archive created after running critical startup flows. Note the difference in class coverage.

**Exercise 6 — Multiple JVMs.** Run multiple processes sharing the archive on one host. Compare total RSS, PSS, and shared pages to avoid double-counting.

**Exercise 7 — Class loaders.** Test an application using plugins/custom class loaders. Identify which classes are not archived and why according to logs/runtime.

**Exercise 8 — Java agents.** Benchmark CDS with and without an APM/tracing agent. Compare startup overhead and actual class sharing.

**Exercise 9 — Compatibility.** Change the JDK build or JAR contents, then run with `-Xshare:on`. Observe archive errors and the recreation process.

**Exercise 10 — Container rollout.** Package the archive with the application image, run multiple replicas on the same node, and measure PSS. Try rolling out a new version with a new archive.

## 28. Key Takeaways

- CDS stores prepared class data in an archive to reduce part of class loading work and allow memory page sharing across JVMs.
- CDS has existed since Java 5; AppCDS expanded to application classes in JDK 10, default CDS was enabled broadly in JDK 12, and dynamic CDS arrived in JDK 13.
- Primary benefits are startup and metadata footprint, especially with multiple JVMs on the same host; it does not inherently increase steady-state throughput.
- CDS does not share the entire heap, thread stacks, native allocations, or application state.
- Distinguish default CDS, AppCDS, and dynamic CDS; choose the appropriate archive creation approach.
- Archives depend on the JDK/runtime, classpath/module path, class loaders, and artifacts; recreate them when the release or environment changes.
- Classes loaded by custom loaders, dynamically generated bytecode, or processed by transformers may not be shared as desired.
- Use `-Xshare:off` as a baseline, `-Xshare:on` for mandatory verification, and `-Xshare:auto` for flexible mode.
- Verify class sharing via unified logging; the existence of an archive file does not mean all classes were shared.
- Measure startup to readiness across multiple processes; measure memory with PSS/shared pages when multiple JVMs use the same archive.
- Benchmark with the exact production JDK, agents, classpath, container, and workload.
- CDS is a conditional optimization; only deploy AppCDS/dynamic CDS when measured benefits outweigh archive creation, versioning, and operational costs.
