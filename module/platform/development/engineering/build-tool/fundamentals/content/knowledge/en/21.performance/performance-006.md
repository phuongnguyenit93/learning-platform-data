# CPU, RAM, I/O, and Build Machine Resource Limits

Java build performance depends on multiple characteristics of the execution machine. CPU handles compilation, code analysis, and test execution; RAM holds data, JVM heaps, class metadata, and build processes; I/O reads sources and dependencies, and writes class files, reports, and caches. Network also matters when builds download dependencies or access a remote build cache.

A machine with many CPU cores is not guaranteed to build fast if it lacks RAM, has slow storage, or suffers from resource contention across processes. Conversely, increasing heap or worker counts does not always improve speed. When worker counts are too high, processes contend for CPU, RAM, and I/O, lengthening completion time or failing builds due to out-of-memory errors.

To optimize a build machine, identify the bottleneck first, then tune parallelism, memory, caches, storage, and CI limits using real metrics. This lesson focuses on CPU, RAM, I/O, and how resource limits impact Maven, Gradle, and Java build pipelines.

## 1. Three Primary Resource Groups

A build typically uses multiple resources concurrently:

| Resource | Typical Work | Signs of Shortage or Overload |
| --- | --- | --- |
| CPU | Compiling Java, analyzing code, compressing JARs, running tests, annotation processing | Sustained high CPU usage, queued workers, large CPU time |
| RAM | JVM heaps, class metadata, compilers, test JVMs, Gradle/Maven daemons, forked processes | Frequent GC, near-full heap, swapping/pagefile usage, OOMs, or OS killing processes |
| Disk I/O | Reading sources/dependencies, writing class files, archives, reports, caches, and temp files | High disk active time, high read/write latency, long queues, slow build despite idle CPU |
| Network I/O | Downloading dependencies, accessing repositories, remote build caches | High download wait times, request retries, high latency, or low bandwidth |

CPU, RAM, and disk I/O are frequently discussed together because they directly govern on-machine throughput. Network I/O is also critical, especially for clean builds or pipelines without local caches.

Resources interact with one another. For instance, increasing worker counts keeps more CPUs busy while simultaneously increasing active JVMs and RAM demand. If RAM is insufficient, the OS starts swapping or kills processes; the build can become slower even with many CPU cores.

## 2. CPU: Core Counts, Parallelism, and Contention

The CPU performs the computational work of a build. CPU-intensive tasks include:

- Compiling Java sources into bytecode.
- Running annotation processors or compiler plugins.
- Static code analysis, quality checks, and report generation.
- Running unit or integration tests.
- Compressing, signing, and packaging artifacts.
- Running code generators or external tools.

### Core Count Is Not the Optimal Worker Count

A multi-core CPU can run multiple tasks concurrently. However, each worker/task may require its own RAM and I/O. Having 8 logical cores does not mean setting 32 workers will be faster than 8 workers.

Appropriate parallelism depends on:

- Physical and logical core count.
- CPU quota allocated to the container or CI runner.
- Per-task CPU usage.
- Memory footprint per worker or test JVM.
- Read/write intensity of tasks.
- Other processes running on the machine.

A compilation task may consume substantial CPU for a burst; another task may mostly wait on disk or network. Adding workers helps only when spare resources exist and the dependency graph has enough independent tasks.

### CPU Quotas in Containers and CI

VMs or containers may see many host logical CPUs while being allocated only a fractional CPU quota. For example, a host has 32 cores while the container is capped at the equivalent of 4 CPUs. If a build tool detects core counts inaccurately relative to the quota, it may spawn too many workers.

Check actual runner/container limits rather than assuming host specs. On Linux, inspect CPU and cgroup limits; in CI, runner specs are typically documented in job configs or platform docs.

### High CPU Utilization Is Not Automatically a Problem

CPU near 100% during compilation can be a good sign: the machine is utilizing compute capacity. It becomes concerning when paired with abnormally long build times, high temperatures, thermal throttling, long task queues, or contention over critical tasks.

Conversely, low CPU while a build remains slow indicates tasks are waiting on I/O, network, locks, child processes, or a sequential task that cannot yet run in parallel.

## 3. Tuning Parallelism in Gradle

Gradle can run independent tasks concurrently when configured appropriately. Distinguish two concepts:

- **Inter-project parallelism:** allows independent projects in a multi-project build to execute concurrently.
- **Worker/task parallelism:** caps how many workers Gradle can use for concurrent work.

### Enabling Parallel Project Execution

Enable via command line:

    ./gradlew build --parallel

Or in `gradle.properties`:

    org.gradle.parallel=true

This option helps in multi-project builds where projects can be processed independently. Gradle still obeys dependency relationships; tasks with incomplete dependencies cannot run early.

Not every build speeds up with parallel enabled. If projects have heavy cross-dependencies, tasks are not independent, or the machine is already saturated on CPU/RAM, gains may be small or negative.

### Limiting Worker Count

Set a worker cap:

    ./gradlew build --max-workers=4

Or in `gradle.properties`:

    org.gradle.workers.max=4

This limit controls how many workers Gradle uses for parallel work. It does not mean every task runs in a separate process, nor does it replace heap limits for individual JVMs or forked processes.

Start near the actual CPU quota, then measure time and RAM. For memory-heavy tasks, the optimal worker count may be below the CPU core count.

### Worker API and Separate Processes

Plugins can use the Gradle Worker API to execute work in-process, in isolated classloaders, or in separate worker processes. Each choice carries different CPU, RAM, and startup costs. A plugin spawning many child processes can push total resource consumption far past what a simple worker limit suggests.

When investigating a high count of Java processes, check the Gradle daemon, any compiler daemon, test workers, and plugin-spawned processes.

## 4. Tuning Parallelism in Maven

Maven supports parallel reactor builds via `-T`:

    mvn -T 1C clean verify

Here `1C` expresses parallelism relative to the core count Maven detects. You can also specify a fixed thread count:

    mvn -T 4 clean verify

The parallel reactor helps when modules are independent or dependencies are accurately declared. Maven still honors reactor dependency ordering. Certain plugins or goals may not be thread-safe; review plugin docs and build results before enabling broadly.

### Parallelism in Surefire

Maven Surefire can fork JVMs and run tests in parallel. Example:

    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
        <configuration>
            <forkCount>2</forkCount>
            <reuseForks>true</reuseForks>
        </configuration>
    </plugin>

`forkCount` controls the number of forked test JVMs per plugin configuration. Core-relative expressions like `1C` are supported in compatible Surefire versions.

Combining reactor `-T` with high `forkCount` multiplies total test JVMs. For example, 4 modules building concurrently with 2 test forks each can spawn many simultaneous test processes. Sum total resources rather than looking at a single parameter in isolation.

## 5. RAM: Heap, Metaspace, and Build Processes

Java builds typically execute across one or more JVMs. RAM is consumed by:

- Heap of the Gradle daemon or Maven process.
- Metaspace holding class metadata.
- JIT code cache.
- Thread stacks.
- Native memory for compilers, ZIP, TLS, and native libraries.
- Heaps of test JVMs or forked processes.
- Memory of external processes such as Node, Docker, or analysis tools.

Hence, total RAM needed exceeds configured heap values. If 5 JVMs run concurrently with 2 GB heap each, max heap alone can reach 10 GB before counting metaspace, native memory, and the OS.

### Heap Is Not Total Process Memory

`-Xmx` caps maximum JVM heap:

    -Xmx2g

It does not cap total resident memory of the process at 2 GB. Processes also use metaspace, stacks, code cache, and native memory. Setting `-Xmx` too high on a memory-tight machine can force JVMs to compete, triggering OS swapping or process termination.

### Signs of Insufficient RAM

Common symptoms:

- JVM throws `java.lang.OutOfMemoryError: Java heap space`.
- JVM reports `Metaspace` errors when class metadata space is exhausted.
- Build processes are killed by the OS or container OOM killer.
- The machine swaps/pages continuously and turns sluggish.
- GC runs constantly with rising pause times.
- Test forks fail intermittently when multiple modules run concurrently.

Not every `OutOfMemoryError` is solved by raising `-Xmx`. Identify the error type, which process ran out of memory, and whether a memory leak or excessive worker count is involved.

## 6. Configuring Memory for the Gradle Daemon

The Gradle daemon is the JVM running Gradle builds and can be reused across runs. Configure JVM arguments in `gradle.properties`:

    org.gradle.jvmargs=-Xmx3g -XX:MaxMetaspaceSize=1g -Dfile.encoding=UTF-8

This example sets a 3 GB max heap and 1 GB metaspace cap. These are illustrative values only; tune for available RAM, worker count, and build type.

Do not raise heap indefinitely. Monitor GC, memory usage, and build duration. If the daemon uses little heap while test JVMs or compiler processes run out of memory, changing `org.gradle.jvmargs` will not fix the true problem.

You can stop daemons to free processes or reset state:

    ./gradlew --stop

This stops Gradle daemons associated with the current Gradle user home. The next build starts a fresh daemon.

## 7. Memory for Test JVMs and Worker Processes

Tests may run in separate JVMs. If test suites handle large datasets, large mocks, heavy frameworks, or application context initialization, test JVMs may need dedicated heap sizing.

Gradle:

    tasks.withType(Test).configureEach {
        maxHeapSize = "1g"
    }

This applies the heap cap to test processes managed by the task. When running multiple test workers in parallel, total memory approaches worker count times max heap, plus overhead.

Maven Surefire:

    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
        <configuration>
            <argLine>-Xms256m -Xmx1g</argLine>
            <forkCount>1</forkCount>
            <reuseForks>true</reuseForks>
        </configuration>
    </plugin>

`argLine` passes JVM arguments to forked test processes. This configuration does not alter the heap of the main Maven process.

When running tests in parallel, balance `forkCount`, concurrent modules, and each test JVM's heap. Raising `forkCount` when RAM is full typically destabilizes the build.

## 8. Estimating a RAM Budget

A simple planning approach is estimating peak total memory:

    Total RAM needed
      ≈ Gradle/Maven process
      + worker count × average RAM per worker
      + test JVMs / child processes
      + OS and background services
      + headroom

For example, consider a CI machine with 16 GB RAM. If the OS and agent need roughly 3 GB, about 13 GB remain for the build. If the Gradle daemon uses up to 3 GB, three test JVMs may each take 2 GB, and other processes need 1 GB, the total already nears 10 GB before native overhead. Launching more workers could push the machine to its limit.

Do not treat this formula as an exact measurement. Max heap does not mean full heap is always allocated, and native memory varies with load. Calibrate using peak metrics from CI or the OS.

## 9. Disk I/O: Reading Sources and Writing Outputs

Builds perform extensive file operations:

- Scanning source trees and resources.
- Reading JARs, POMs, and dependency metadata.
- Writing class files and generated sources.
- Creating JAR/WAR files and temporary archives.
- Writing test reports, logs, and analysis outputs.
- Reading/writing local build caches and Gradle/Maven caches.

SSDs typically offer lower latency and better random I/O throughput than HDDs. However, actual speed depends on SSD class, free space, filesystem, controller, encryption, antivirus, and concurrent I/O load.

### Signs Disk Is the Bottleneck

- CPU is largely idle yet the build remains slow.
- Disk active time or queue length is high.
- Many tasks read/write build and cache directories concurrently.
- Builds slow noticeably on HDDs or network volumes.
- Unpacking dependencies or archiving consumes a large fraction of time.

If disk is the bottleneck, adding workers can worsen performance because more tasks contend over the same storage device.

### Free Space Also Matters

Builds need space for:

- Sources and checkouts.
- Local dependency caches.
- Gradle user home and Maven local repository.
- Module build directories.
- Temporary files, reports, and artifacts.
- Docker layers or images if pipelines use containers.

When free space runs low, writes can fail or performance degrades. Shared CI runners need workspace and cache cleanup policies, without deleting data actively needed by running jobs.

## 10. Filesystems, Antivirus, and Workspaces

File performance depends on the filesystem and workspace placement.

Factors to check:

- Whether the workspace sits on a local drive or network share.
- Whether the filesystem handles fast metadata operations.
- Whether antivirus or endpoint security scans every `.class`, JAR, and temp file.
- Whether file watchers or indexing services run aggressively.
- Whether caches and workspaces sit on encrypted or cloud-synced volumes.

On Windows, antivirus software may scan newly created files in build or cache directories. Do not unilaterally disable organizational security protections; collaborate with administrators to evaluate safe exclusion policies for build/cache directories if measurements show this is a bottleneck.

Avoid placing temporary build directories on high-latency network drives when builds generate thousands of small files. On CI, local workspaces and deliberate caching are usually more predictable.

## 11. Network I/O and Repositories

Clean builds often need to download:

- Plugins and dependencies.
- POMs, Gradle Module Metadata, and repository metadata.
- Sources or Javadoc if requested.
- Toolchains or Gradle/Maven Wrapper distributions.
- Artifacts from remote build caches.

If network speed is low, DNS is slow, TLS handshakes lag, or the repository manager is overloaded, builds wait even with spare CPU and RAM.

### Local Dependency Cache

Gradle stores its dependency cache in Gradle User Home; Maven defaults to the local repository under `~/.m2/repository`. When dependencies are already present and valid, tools avoid re-downloading contents.

Caching reduces network load, though it should not be viewed as guaranteeing reproducibility. Dynamic versions, `SNAPSHOT` artifacts, or changing modules may still trigger metadata checks per update policies.

### Internal Repository Managers

Organizations may run a repository manager as a proxy/cache for Maven Central and public sources. This cuts outbound Internet requests, manages access, and controls dependency sources.

If many runners download the same dependency concurrently, a proxy cache reduces external network load. Still, the repository manager needs sufficient CPU, RAM, disk, and bandwidth so it does not become a shared bottleneck.

### Remote Build Cache

A remote build cache can cut compute work while adding network I/O. If task outputs are large or networks are slow, downloading cached outputs can take longer than re-running the task locally.

Compare cache lookup/download times against task execution time. A cache hit does not automatically mean faster builds in every case.

## 12. Combined Impact of CPU, RAM, and I/O

Resources do not operate independently.

Example of raising worker count:

    Worker count increases
        |
        +--> More tasks run concurrently
        |       |
        |       +--> CPU utilization rises
        |       +--> RAM for processes/threads rises
        |       +--> Disk I/O rises
        |
        +--> Can reduce wait time if spare resources exist
                |
                +--> If overloaded: GC/swap/I/O queues rise
                         |
                         +--> Total build time increases

A build can shift from CPU-bound to memory-bound as parallelism increases. For example, 4 workers may run well on an 8 GB RAM machine, while 12 workers spawn too many test JVMs and force swapping. As a result, CPU goes underutilized while processes wait on memory and I/O.

Therefore, tuning parallelism must consider core counts, RAM, disk, and network together.

## 13. Identifying Bottlenecks with Data

Do not change multiple parameters at once and infer causes from a single run. Measure a baseline, change one factor, then re-measure under equivalent conditions.

### Recording Build Timing

With Gradle:

    ./gradlew clean build --profile

Depending on Gradle version, profiling generates a configuration and task timing report in the build reports directory. Build Scans can also provide detailed data if enabled by the organization.

With Maven, enable timing logs or use appropriate plugins/CI timings. Debug logs:

    mvn -X clean verify

provide extensive detail, though they are not always ideal for timing measurements because verbose logging alters load and output volume.

### Monitoring CPU and RAM on Windows

PowerShell can list Java processes:

    Get-Process java,javaw -ErrorAction SilentlyContinue |
      Select-Object Id,CPU,WorkingSet64,PrivateMemorySize64

`WorkingSet64` shows RAM currently in the process's working set; `PrivateMemorySize64` shows private process memory. These values are not identical to JVM heap.

You can open Task Manager or Resource Monitor to view:

- CPU per process.
- Memory/commit.
- Disk active time, response time, and queue depth.
- Network throughput.

### Monitoring on Linux

Common commands:

    top
    htop
    free -h
    vmstat 1
    iostat -xz 1
    df -h

These show CPU, RAM, swap, block device activity, I/O latency, and free disk space. Depending on the distro, `iostat` may require the `sysstat` package.

### Monitoring the JVM

With a suitable JDK installed, you can use:

    jcmd <pid> GC.heap_info
    jcmd <pid> VM.flags
    jstat -gc <pid> 1000

These commands inspect heap, JVM flags, and GC activity of a Java process. Identify the right PID for the Gradle daemon, Maven process, or test worker; processes may carry different configurations.

## 14. Distinguishing CPU-Bound, Memory-Bound, and I/O-Bound

### CPU-Bound

Signs:

- CPU stays continuously busy.
- RAM and disk have sufficient headroom.
- Raising workers within sensible limits reduces time.
- Compiler or code analysis tasks dominate duration.

Resolution direction:

- Align parallelism with CPU quota.
- Leverage independent task graphs.
- Enable incremental compilation and caching where appropriate.
- Reduce unnecessary analysis or code generation work.
- Avoid running heavy background workloads simultaneously.

### Memory-Bound

Signs:

- Heap approaches limits or GC runs frequently.
- Swapping/paging or container OOMs occur.
- Builds succeed with few workers yet fail when parallelized.
- Test forks crash when process counts increase.

Resolution direction:

- Reduce `max-workers`, Maven `-T`, or test `forkCount`.
- Tune heap for the specific process running short of memory.
- Increase runner RAM if feasible.
- Check for memory leaks and oversized test datasets.
- Avoid allocating huge max heaps to every JVM.

### I/O-Bound

Signs:

- CPU is low or underutilized.
- Disk queues/latency are high or network is slow.
- Downloading dependencies, unpacking, or writing many files dominates time.
- Adding workers worsens disk contention.

Resolution direction:

- Use local SSDs and appropriate workspaces.
- Leverage dependency caches and repository proxies.
- Place remote caches near runners and measure actual benefit.
- Cut repetitive file operations or excess temporary files.
- Check antivirus exclusions, network shares, and free disk space.

A build can suffer from multiple bottlenecks simultaneously. Address the largest time consumer first before tuning secondary areas.

## 15. Optimizing CI Runners and Containers

CI typically runs jobs in resource-limited VMs or containers. A build job may be constrained by:

- CPU quota or vCPU count.
- Maximum RAM.
- Disk quota and volume throughput.
- Network throughput.
- Process or thread limits.
- Maximum job timeout.

### Avoid Configuring for the Host Instead of the Quota

If a container is allocated 4 CPUs and 8 GB RAM, do not configure the build as though it had 32 CPUs and 64 GB RAM. Verify whether tools accurately detect container limits. When needed, set `max-workers` and JVM heaps explicitly to fit job limits.

### Do Not Stack Too Many Parallelism Layers

A pipeline can simultaneously:

- Run multiple modules/projects in parallel.
- Run forked test JVMs in parallel.
- Run multiple test threads inside each fork.
- Run multiple CI jobs on the same host.

Every layer of concurrency carries overhead. Sum the total processes and threads that can run simultaneously. On small runners, moderate parallelism is generally more reliable.

### Splitting Jobs by Resource Profile

You can separate:

- Compile/static analysis jobs, which tend to be CPU-bound.
- Integration test jobs, which may require RAM and external services.
- Packaging/signing jobs, which may need I/O or CPU.
- Dependency/cache warm-up jobs, which may be network-bound.

Splitting jobs helps only if checkout, startup, and artifact-transfer overhead do not outweigh the benefit. Measure total pipeline duration rather than individual job durations alone.

## 16. Impact of the Gradle Daemon and Maven Processes

### Gradle Daemon

The Gradle daemon is a long-lived JVM process that reuses state and avoids JVM startup overhead across runs. It retains heap, class metadata, and cached data between builds.

Daemons speed up repeated builds, though on tightly memory-constrained runners, multiple daemons or concurrent jobs can raise memory pressure. You can inspect Java processes and stop daemons when needed:

    ./gradlew --stop

Do not disable the daemon by default merely because a Java process remains active. Weigh workload patterns, job counts, and restart penalties.

### Maven Processes

Maven typically runs in one JVM per invocation unless a wrapper/daemon mechanism from the ecosystem is used. Test plugins may fork additional JVMs. The Maven JVM and test JVMs have separate heaps, so both must be controlled.

Maven JVM options can be supplied via `MAVEN_OPTS` or appropriate environment settings. Example:

    MAVEN_OPTS="-Xmx2g -XX:MaxMetaspaceSize=768m"

On Windows PowerShell, set the environment variable for the terminal session:

    $env:MAVEN_OPTS = "-Xmx2g -XX:MaxMetaspaceSize=768m"

These values are examples only; choose based on available RAM and active process counts.

## 17. Measuring Before and After Configuration Changes

A practical optimization workflow:

1. Record runner specs: CPU quota, RAM, disk type, and container limits.
2. Run a baseline build under stable conditions.
3. Record total time, task times, peak CPU, peak RAM, disk/network, and process count.
4. Identify the primary bottleneck.
5. Adjust one parameter, such as `max-workers` or heap.
6. Re-run on the same commit and under the same cache conditions.
7. Compare both speed and stability.
8. Iterate across a few sensible values and document the best configuration.

Do not compare a clean build with a warm-cache build without noting it. A build might run faster because the dependency cache, Configuration Cache, or Build Cache was reused rather than due to CPU/RAM tuning.

Distinguish between:

- Clean build, cold cache.
- Incremental build, warm cache.
- Build with remote cache.
- Build after modifying a single source file.
- Separate test or integration test runs.

## 18. Example Gradle Tuning for Resource-Limited Runners

Suppose a CI runner has 4 CPUs and 8 GB RAM. A conservative starting configuration could be:

    # gradle.properties
    org.gradle.workers.max=3
    org.gradle.parallel=true
    org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=768m -Dfile.encoding=UTF-8
    org.gradle.caching=true

If the build is compatible, you can also enable:

    org.gradle.configuration-cache=true

For test tasks:

    tasks.withType(Test).configureEach {
        maxHeapSize = "1g"
        maxParallelForks = 1
    }

This is an initial baseline for measurement, not a universal formula for every runner. If tasks are RAM-heavy, lower workers or forks. If CPU headroom remains and RAM is stable, try increasing workers. If the build is I/O-bound, adding parallelism usually fails to solve the root cause.

## 19. Example Maven Tuning for Resource-Limited Runners

On a runner with roughly 4 CPUs, you can start with:

    mvn -T 2 clean verify

Then monitor CPU and RAM before trying:

    mvn -T 1C clean verify

For Surefire:

    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
        <configuration>
            <forkCount>1</forkCount>
            <reuseForks>true</reuseForks>
            <argLine>-Xmx1g</argLine>
        </configuration>
    </plugin>

When multiple modules build concurrently, each module's `forkCount` multiplies total test JVMs. Start with low fork counts and raise them only when RAM headroom exists and test suites run independently.

## 20. Disk Space, Caches, and Cleanup

Dependency caches and build outputs can occupy substantial disk space. Continuously purging caches raises network I/O and dependency download times. Conversely, letting caches grow unchecked can fill the disk.

A sensible policy should:

- Retain caches needed for fast repeated builds.
- Apply suitable cache cleanup or retention policies.
- Monitor workspace and Gradle/Maven user home disk usage.
- Clean outputs of completed jobs per CI policy.
- Never delete caches actively in use by other jobs.
- Use remote caches where beneficial and backed by reliable infrastructure.

Gradle's `clean` typically deletes project build outputs, not the entire Gradle dependency cache or remote Build Cache. Maven `clean` deletes a project's `target` directory, not `~/.m2/repository`.

## 21. Common Mistakes

### Setting Workers Equal to CPU Cores Without Measuring RAM

Tasks and test JVMs can consume substantial RAM. Matching worker count to core count does not guarantee sufficient memory.

### Raising Heap to Fix Every Build Failure

Failures can stem from metaspace, native memory, container limits, memory leaks, or too many processes. Raising `-Xmx` can make things worse.

### Enabling Parallel Everywhere

Some tasks are not independent or plugins are not thread-safe. Increasing concurrency can cause race conditions, file conflicts, or flaky failures.

### Confusing Low CPU with Weak CPU

Low CPU usage may indicate the build is waiting on disk, network, locks, or unready dependencies. Measure wait times and I/O.

### Ignoring Disk Space

Builds can fail when workspaces, caches, or temp directories run out of space. Monitor free space alongside RAM and CPU.

### Comparing Two Builds Under Different Conditions

Warm build caches, dependency caches, daemons, and Configuration Cache can skew timings. Always document measurement conditions.

## 22. Build Machine Evaluation Checklist

| Item | What to Verify |
| --- | --- |
| CPU | Core count, CPU quota, utilization, and throttling |
| RAM | Allocated RAM, per-JVM heap, metaspace, native memory, swap, and OOMs |
| Workers | Gradle `max-workers`, parallel project execution, Maven `-T` |
| Test processes | Gradle `maxParallelForks`, Surefire `forkCount`, and test JVM heap |
| Disk | SSD/HDD, latency, queue depth, free space, and filesystem |
| Network | Repository latency, bandwidth, proxy, and remote cache |
| Caches | Dependency cache, up-to-date, Build Cache, Configuration Cache |
| CI/containers | CPU/RAM/disk quotas, process limits, and concurrent job counts |
| Measurement | Baseline, peak resource usage, task times, and cache state |

## 23. Optimization Principles

- Measure before changing configuration.
- Tune parallelism to CPU quota and RAM, not core count alone.
- Cap workers and test forks to avoid spawning too many JVMs.
- Allocate heap to the specific process short on memory.
- Watch metaspace, native memory, and swap, not just heap.
- Use local SSDs for workspaces/caches whenever possible.
- Check network and repository managers when builds stall downloading dependencies.
- Maintain caches under policy and avoid unnecessary cache deletion.
- Split jobs by resource profile when total pipeline duration benefits.
- Compare builds under identical conditions and verify stability across repeated runs.

Build machines perform best when CPU, RAM, disk, and network are balanced with task characteristics. Raising concurrency helps only when spare resources exist; raising heap helps only when the right JVM is heap-starved; caching helps only when results are reusable and cache lookup costs less than redoing the work. Measure the true bottleneck and tune one factor at a time for faster, more reliable builds.
