# JVM Parameters, Memory, and Diagnostics When Builds Fail

Building a Java application in GitLab CI/CD can fail due to source code errors, dependency issues, build tool configuration, or runner resource limits. When a JVM runs out of heap, exhausts metaspace, cannot spawn threads, or gets terminated by the OS or container runtime, the logs exhibit distinct symptoms. Knowing how to pass JVM parameters to the right process and collect diagnostic data helps separate ordinary build failures from memory exhaustion while avoiding arbitrary `-Xmx` increases.

This lesson belongs to the **Building Java Applications** chapter of module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. The module covers designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on JVM flags, memory limits, and diagnostic data to collect when Java builds fail.

## Objectives

After this lesson, you will be able to:

- Distinguish heap, metaspace, thread stacks, direct memory, and native memory.
- Set `-Xms`, `-Xmx`, `-XX:MaxMetaspaceSize`, and container-aware JVM flags appropriately.
- Distinguish parameters for the Maven/Gradle JVM from those for forked test JVMs.
- Use `MAVEN_OPTS`, `GRADLE_OPTS`, `org.gradle.jvmargs`, and `JAVA_TOOL_OPTIONS` with proper scope.
- Identify `OutOfMemoryError` variants, exit codes, and signs that a runner/container was OOM-killed.
- Enable heap dumps, GC logs, stack traces, and version reporting to diagnose failures.
- Save diagnostic data as artifacts with short retention and restricted access.

## 1. A Single Java Job May Launch Multiple JVMs

In a Java pipeline, a build command often spawns more than one Java process. With Maven, there can be a JVM running Maven itself, separate JVMs running tests via Surefire/Failsafe, and additional Java processes forked by plugins or compilers. With Gradle, there can be a Gradle client, a Gradle daemon, and multiple test worker JVMs.

This matters because each JVM has its own heap and options. Increasing heap for Maven does not necessarily increase heap for test workers. Conversely, setting global options that apply to every child JVM can push total memory consumption past the container limit.

| Process | Common Configuration | Scope |
| --- | --- | --- |
| Maven JVM | `MAVEN_OPTS` | The Maven process started by the wrapper/script |
| Maven forked test JVM | Surefire/Failsafe `argLine` | Separate JVMs running tests |
| Gradle client | `GRADLE_OPTS` | Client JVM launching the Gradle command |
| Gradle daemon | `org.gradle.jvmargs` in `gradle.properties` | Daemon JVM executing the build |
| Gradle test worker | `maxHeapSize`, `jvmArgs` on `Test` tasks | Dedicated JVMs for test workers |
| Child JVMs in general | `JAVA_TOOL_OPTIONS` or `JDK_JAVA_OPTIONS` per JDK support | May affect multiple JVM launches; scope carefully |

`JAVA_OPTS` is not a standard environment variable read automatically by every Java launcher. Some scripts or tools define it by convention, but do not assume a JVM will honor it unless the build tool explicitly supports it.

## 2. JVM Memory Regions

`-Xmx` only caps the maximum heap size. A Java process also consumes several other memory regions:

| Region | What It Holds | Related Flags or Factors |
| --- | --- | --- |
| Heap | Allocated Java objects | `-Xms`, `-Xmx` |
| Metaspace | Class metadata and class loaders | `-XX:MetaspaceSize`, `-XX:MaxMetaspaceSize` |
| Thread stacks | Per-thread call stack frames | `-Xss` and thread count |
| Direct/native memory | Direct byte buffers, JNI, native libraries, off-heap allocations | `-XX:MaxDirectMemorySize` and library behavior |
| Code cache | Native machine code produced by the JIT compiler | `-XX:ReservedCodeCacheSize` |
| JVM/OS overhead | GC data structures, thread metadata, shared libraries, memory mappings, OS processes | Depends on JDK, workload, and OS |

Consequently, a JVM configured with `-Xmx2g` can still consume well over 2 GiB in total. If a container has a 2 GiB limit and heap is set near 2 GiB, metaspace, stacks, direct buffers, and overhead can push the container over its limit.

### Heap and Garbage Collection

The heap stores Java objects. The garbage collector reclaims unreferenced objects. When an application allocates objects faster than GC can reclaim them, or retains too many live objects, heap usage hits the `-Xmx` ceiling.

- `-Xms`: initial heap size requested when the JVM starts.
- `-Xmx`: maximum heap size limit.

Example:

```sh
java -Xms256m -Xmx1536m -jar app.jar
```

For build jobs, `-Xms` does not have to equal `-Xmx`. A smaller initial heap prevents the JVM from committing too much memory right at startup; however, the optimal values depend on runtime duration and workload.

### Metaspace and Thread Stacks

`OutOfMemoryError: Metaspace` typically relates to a high number of loaded classes/class loaders or growing metadata. `-XX:MaxMetaspaceSize` caps metaspace, though raising the cap does not cure a class loader leak.

`-Xss` sets the stack size per thread. Large stack sizes combined with high thread counts increase native memory usage; stack sizes that are too small trigger `StackOverflowError` on deep call chains. Do not shrink `-Xss` solely to solve OOM without understanding the application's thread count and call depth.

## 3. Calculating Memory in Containers and Runners

GitLab Runner may execute jobs inside Docker containers, Kubernetes pods, or other environments. Containers can have memory limits independent of the host's physical RAM. Modern JVMs detect container limits when the runtime supports it and container support is enabled; exact behavior depends on JDK version and configuration.

Suppose a job has a 2 GiB limit. Avoid setting `-Xmx2g` because the JVM also needs off-heap memory and the container needs headroom for auxiliary processes. A starting configuration might allocate roughly 1.2–1.4 GiB to the heap, leaving the remainder for metaspace, thread stacks, direct memory, JVM overhead, and co-located job tools. This is merely a baseline for measurement, not a universal ratio for every project.

Example:

```sh
java -Xms256m -Xmx1280m -XX:MaxMetaspaceSize=384m -jar app.jar
```

If the job spawns multiple test worker JVMs, sum the memory footprint of all concurrent processes:

\[
M_{job} \approx \sum_{i=1}^{n}(Heap_i + Native_i) + M_{tools} + M_{overhead}
\]

Where `n` is the number of concurrent JVMs; `Native_i` covers metaspace, stacks, direct buffers, and off-heap regions. Thus, 2 concurrent test workers each configured with `-Xmx1g` can easily require more than 2 GiB in total.

### `MaxRAMPercentage`

On JDKs supporting container awareness, you can specify maximum heap as a percentage of the RAM detected by the JVM:

```sh
java -XX:MaxRAMPercentage=65 -jar app.jar
```

The JVM computes maximum heap from the detected memory and configured percentage. Verify that the runner's JDK actually detects the container limit; do not rely on this flag on older runtimes or when container support is disabled. In build jobs spawning multiple JVMs, per-JVM percentages can add up and exceed the job limit.

### Check Actual Limits

Before tuning heap sizes, check:

- Docker container or Kubernetes pod memory limits.
- Executor and runner host configuration.
- Number of concurrent JVMs, test forks, and workers.
- Memory needed for compilers, Maven/Gradle daemons, and auxiliary processes.
- JDK version and whether the JVM honors cgroup/container memory limits.

Do not size job memory based solely on the runner host's physical RAM. Under the Kubernetes executor, a pod may be capped by `resources.limits.memory`; under the Docker executor, the runner may enforce its own per-container memory limit.

## 4. Setting JVM Parameters for Maven

`MAVEN_OPTS` passes JVM options to the Maven process launched by `mvn` or Maven Wrapper. Example:

```yaml
build_java:
  image: maven:3.9-eclipse-temurin-21
  variables:
    MAVEN_OPTS: "-Xms256m -Xmx1280m -XX:MaxMetaspaceSize=384m"
  script:
    - java -version
    - mvn -version
    - mvn -B -ntp clean verify
```

`-B` enables batch mode and `-ntp` hides dependency download progress bars for cleaner CI logs. `MAVEN_OPTS` does not automatically resize the heap of forked JVMs created by Surefire or Failsafe.

### Configuring Maven Test Forks

When tests run in separate JVMs, configure Surefire/Failsafe options such as `argLine`:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <forkCount>1</forkCount>
    <reuseForks>true</reuseForks>
    <argLine>-Xms128m -Xmx768m -XX:+HeapDumpOnOutOfMemoryError</argLine>
  </configuration>
</plugin>
```

This example caps the test fork JVM's heap at 768 MiB. If the project uses JaCoCo or another plugin that also configures `argLine`, combine parameters according to that plugin's documentation so you do not overwrite existing agents or options. Setting `forkCount` above 1 multiplies total worker memory by the number of concurrent forks.

When Surefire runs tests in-process inside the Maven JVM (e.g., no-fork mode), `MAVEN_OPTS` governs that process. Check the active fork configuration before changing options.

## 5. Setting JVM Parameters for Gradle

Gradle separates the client JVM, daemon JVM, and test worker JVMs. `GRADLE_OPTS` applies to the client JVM; `org.gradle.jvmargs` in `gradle.properties` configures the daemon JVM executing the build.

Example `gradle.properties`:

```properties
org.gradle.jvmargs=-Xms256m -Xmx1280m -XX:MaxMetaspaceSize=384m -XX:+HeapDumpOnOutOfMemoryError
org.gradle.workers.max=2
```

`org.gradle.workers.max` caps the number of Gradle workers that can run concurrently where supported by the build. Lowering worker count relieves RAM pressure, though it may lengthen build time.

Test tasks can set dedicated heap sizes for test workers. Example using Kotlin DSL in `build.gradle.kts`:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    maxHeapSize = "768m"
    jvmArgs("-XX:+HeapDumpOnOutOfMemoryError")
}
```

If multiple test tasks run in parallel, sum maximum heap across workers and Gradle concurrency. `--no-daemon` does not mean Gradle avoids launching a JVM; Gradle still requires a JVM to run the build and may spawn processes matching the requested options.

## 6. Comparing Common JVM Environment Variables

| Variable | Purpose | Notes |
| --- | --- | --- |
| `MAVEN_OPTS` | JVM options for the Maven process | Does not apply by default to Surefire forks |
| `GRADLE_OPTS` | JVM options for the Gradle client | Daemon reads `org.gradle.jvmargs` |
| `JAVA_TOOL_OPTIONS` | Automatically picked up by supporting JVMs at startup | Can affect multiple child processes and inflate total RAM |
| `JDK_JAVA_OPTIONS` | Appends options to the Java launcher on supporting JDKs (Java 9+) | Unsupported on Java 8; scoped to the `java` launcher |
| `JAVA_OPTS` | Convention used by various scripts/tools | Not a standard variable read directly by Java launchers |

Do not set a large `-Xmx` globally via `JAVA_TOOL_OPTIONS` alongside separate heap settings for Maven, Gradle, and test workers without calculating the combined impact. Global settings cause every child JVM to inherit the same flags, risking container OOM kills.

## 7. Recognizing Common Memory Errors

Error messages usually identify which resource region hit a bottleneck:

| Message | Common Meaning | Investigation Focus |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | JVM cannot allocate objects on the heap | Inspect heap dump, allocation patterns, object retention, and `-Xmx` |
| `OutOfMemoryError: GC overhead limit exceeded` | JVM spends nearly all time in GC while reclaiming very little memory | Inspect heap dump, GC logs, and retained data structures |
| `OutOfMemoryError: Metaspace` | Insufficient metaspace for class metadata | Inspect class loading, class loaders, and `MaxMetaspaceSize` |
| `OutOfMemoryError: unable to create native thread` | Cannot spawn a thread due to OS limits or native memory exhaustion | Check thread count, `-Xss`, process/thread ulimits, and available RAM |
| `OutOfMemoryError: Direct buffer memory` | Cannot allocate direct byte buffers | Check NIO/direct buffers and `MaxDirectMemorySize` |
| `StackOverflowError` | Thread stack exhausted by call depth | Check recursion/call stack; adjust `-Xss` only after analysis |

### Exit Codes Do Not Always Reveal the Root Cause

If a job terminates with exit code `137`, the process typically received `SIGKILL` (128 + 9). This often happens when the kernel or container runtime OOM-kills the process, though another mechanism sending `SIGKILL` can also produce 137. Exit code `143` usually corresponds to `SIGTERM` (128 + 15), which may occur on job cancellation, timeout, or runner shutdown signals.

When there is no Java stack trace or `OutOfMemoryError`, inspect runner logs, container/pod status, kernel OOM events, or Kubernetes pod events. Never draw conclusions from the exit code alone.

## 8. Capturing Heap Dumps on OutOfMemoryError

You can tell the JVM to write a heap dump automatically upon encountering `OutOfMemoryError`:

```sh
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=reports
```

The `reports` directory must already exist and be writable before the JVM starts. Maven pipeline example:

```yaml
build_java:
  image: maven:3.9-eclipse-temurin-21
  variables:
    MAVEN_OPTS: >-
      -Xms256m
      -Xmx1280m
      -XX:MaxMetaspaceSize=384m
      -XX:+HeapDumpOnOutOfMemoryError
      -XX:HeapDumpPath=reports
  script:
    - mkdir -p reports
    - java -version
    - mvn -version
    - mvn -B -ntp -e clean verify
  artifacts:
    when: on_failure
    access: maintainer
    paths:
      - reports/
    expire_in: 1 day
```

This example passes `MAVEN_OPTS` to the Maven JVM. If OOM happens inside a test fork, add the heap dump flags to Surefire/Failsafe `argLine`. `artifacts:when: on_failure` saves diagnostic files when the job fails, provided the runner reaches the upload step. Support for `access` depends on your GitLab version; if unsupported by your instance, apply appropriate project/artifact access controls.

Heap dumps can be very large, consume extra disk space, and contain sensitive data from live objects, requests, configs, or tokens. Restrict download access, set a short expiration, never attach dumps to public issues, and delete them after investigation per organizational policy. If the container runs out of memory before the JVM finishes writing the dump, the file may not appear.

## 9. Collecting GC Logs

GC logs show how heap occupancy grows, how often and how long garbage collection pauses occur, and whether the JVM stays near its ceiling.

On JDK 9 and newer, use unified logging:

```sh
-Xlog:gc*,safepoint:file=reports/gc.log:time,uptime,level,tags
```

On JDK 8, the syntax differs, for example:

```sh
-Xloggc:reports/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
```

Do not mix JDK 8 logging flags with newer JDKs where unsupported. Confirm `java -version` in the actual job runner before choosing flags.

Review GC logs alongside heap dumps, job duration, and JDK version. A single slow GC pause is not enough to prove a memory leak; examine the sequence of events and post-GC live heap trend.

## 10. Collecting Stack Traces and Process Information

When a job hangs, slows down, or spawns too many threads, a thread dump reveals what each thread is executing or waiting on. Where permissions and JDK tools are available, run:

```sh
jcmd <pid> Thread.print
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

Or:

```sh
jstack <pid>
```

These commands must run in an environment with visibility into the target process and permission to attach. Inside containers, process IDs and attach permissions may differ from the host. Build jobs do not keep processes alive after a command exits; to capture a dump mid-run, collect it before the container terminates.

For Maven, pass `-e` to print plugin/build error stack traces. `-X` enables verbose debug output, which can expose repository URLs, variables, or credentials depending on the plugin. Enable `-X` only in access-controlled pipelines and review logs before sharing.

For Gradle, use `--stacktrace` to inspect stack traces and `--info` to raise log verbosity. `--debug` can expose sensitive environment details; use it only when strictly necessary and protect the logs.

## 11. Separating Build Errors from Resource Errors

Not every build failure is solved by adding heap.

| Symptom | Possible Cause Category | Initial Step |
| --- | --- | --- |
| `cannot find symbol`, `Compilation failure` | Source code or classpath error | Read compiler diagnostics; check source and dependencies |
| `Could not resolve dependencies` | Repository, network, credentials, or dependency version | Check Maven/Gradle repositories and connectivity |
| `Unsupported class file major version` | JDK/toolchain incompatible with bytecode | Compare build JDK, compile target, and runtime |
| `Java heap space` | Insufficient heap or excessive object retention | Collect heap dump/GC logs; analyze allocations and `-Xmx` |
| `Metaspace` | Growing class metadata or class loaders | Inspect plugins/class loading and metaspace limit |
| Exit 137, no Java exception | Container/host OOM kill or `SIGKILL` | Check memory limits, OOM events, and runner/pod state |
| Timeout during compile/test | Slow build, contention, network/dependencies, or heavy GC | Compare phase timings, GC logs, and runner metrics |

Start investigating from the first meaningful error in the log, not just the final `BUILD FAILURE` line. The root cause usually appears well before the summary.

## 12. Diagnostic Workflow in GitLab CI/CD

When a Java build fails, gather enough context to reproduce it:

1. **Record the environment:** commit SHA, branch/tag, image, JDK, Maven/Gradle version, and runner/executor.
2. **Read the root error:** determine whether it is a compile error, dependency error, test failure, JVM OOM, or container kill.
3. **Identify the failing JVM:** Maven/Gradle process, test fork, worker, or application launched by the job.
4. **Check limits:** container memory, runner concurrency, fork/worker count, and other process memory.
5. **Collect diagnostics:** stack traces, heap dumps, GC logs, thread dumps, and runner logs as needed.
6. **Test systematically:** change one parameter or reduce concurrency, then compare against the baseline pipeline.
7. **Fix the root cause:** adjust configuration, dependencies, object-retaining code, worker count, or runner limits appropriately.
8. **Store evidence:** upload needed logs/reports with restricted permissions and short retention.

Do not raise `-Xmx`, `MaxMetaspaceSize`, worker counts, and container limits all at once. Changing one variable at a time isolates which adjustment actually helped.

## 13. Example Maven Pipeline with Diagnostics

The example below runs Maven on JDK 21, creates the reports folder before the JVM starts, enables heap dumps and GC logging for the Maven process, and archives diagnostics on failure:

```yaml
stages:
  - build

build_java:
  stage: build
  image: maven:3.9-eclipse-temurin-21
  variables:
    MAVEN_OPTS: >-
      -Xms256m
      -Xmx1280m
      -XX:MaxMetaspaceSize=384m
      -XX:+HeapDumpOnOutOfMemoryError
      -XX:HeapDumpPath=reports
      -Xlog:gc*,safepoint:file=reports/gc.log:time,uptime,level,tags
  script:
    - mkdir -p reports
    - java -version
    - mvn -version
    - mvn -B -ntp -e clean verify
  artifacts:
    when: on_failure
    access: maintainer
    paths:
      - reports/
      - target/surefire-reports/
    expire_in: 1 day
```

Key takeaways:

- `MAVEN_OPTS` applies to the Maven JVM; test forks require separate settings in Surefire/Failsafe.
- `-Xmx1280m` illustrates a container whose limit exceeds this heap while reserving room for native memory, runner processes, and overhead.
- `-Xlog` uses JDK 9+ syntax; the JDK 21 image in this example supports unified logging.
- `target/surefire-reports/` holds test reports if Surefire created them.
- Artifacts upload only on job failure; `maintainer` access and short expiration limit exposure of sensitive dumps/logs.
- If the runner is killed abruptly or the container runs out of disk space, the upload step may not execute.

If the project uses Gradle, replace `MAVEN_OPTS` with `org.gradle.jvmargs` for the daemon and configure `Test` workers separately. Never copy Maven options verbatim into Gradle without checking which JVM will receive them.

## 14. Checklist Before Changing JVM Parameters

- [ ] Identify which JVM is failing: Maven/Gradle, daemon, test fork, or another process.
- [ ] Verify the JDK and build tool versions inside the runner.
- [ ] Confirm the container/pod's actual memory limit.
- [ ] Sum the heaps of all concurrent JVMs and leave headroom for native memory and overhead.
- [ ] Set `-Xms`, `-Xmx`, and metaspace deliberately.
- [ ] Do not confuse `MAVEN_OPTS`, `GRADLE_OPTS`, `org.gradle.jvmargs`, and `JAVA_TOOL_OPTIONS`.
- [ ] Collect heap dumps, GC logs, or thread dumps when helpful.
- [ ] Protect diagnostic artifacts because heap dumps/logs may contain sensitive data.
- [ ] Check OOM events and runner state if a job exits abnormally.
- [ ] Change one parameter at a time and compare duration, RAM usage, and errors across runs.

By sizing parameters accurately per JVM and interpreting memory symptoms properly, you can resolve Java build failures systematically, reduce investigation time, and keep runners from overloading due to uncontrolled heap settings.
