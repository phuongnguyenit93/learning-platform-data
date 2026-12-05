# File Descriptor Limit: The Hidden Resource Ceiling When Scaling Spring Batch

A Spring Batch job runs fine on a single thread, yet once scaled to 32 concurrent partitions it starts throwing `Too many open files`, failing to open CSV inputs, failing to acquire HTTP connections, or even failing to write logs. Many engineers immediately raise heap size or thread pools, yet the culprit can be **file descriptors (FDs)** — operating-system resources allocated for **files, sockets, pipes, and I/O handles** open inside the process.

The **File Descriptor Limit** lesson belongs to the **Resource pool** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its goals are to explain why multi-threaded steps, parallel steps, local/remote partitioning, and distributed workers can exhaust FDs; how to measure limits and utilization accurately; how to budget connections/files when scaling; and how to recover safely when I/O errors hit mid-job with retries and restarts. Examples focus on **Linux + Java 17+ + Spring Batch 5.x**; operational commands target Linux and should not be applied verbatim to Windows/macOS.

## 1. What Is a File Descriptor?

On Unix-like operating systems, a **file descriptor** is a per-process integer pointing to an open resource. Numbers `0`, `1`, and `2` typically represent stdin, stdout, and stderr; subsequent FDs may be:

- Data files being read by `FlatFileItemReader` or written by `FlatFileItemWriter`.
- TCP sockets to databases, HTTP APIs, RabbitMQ/JMS brokers, Redis, or distributed systems.
- Log files, temporary files, and files opened by compression/decompression libraries.
- Inter-process pipes, eventfd, inotify, epoll, and other internal descriptors.
- Unix domain sockets used for communication between processes on the same host.

**An FD is not a Java object, thread, or byte of heap.** A Java object holding a stream/socket reference can correspond to an open FD, but you cannot infer FD count from object count. Multiple Java threads share **the same file descriptor table of the JVM process**. A TCP connection typically uses one client-side socket FD, but you cannot assume a strict 1:1 ratio across every I/O system when clients support multiplexing or use internal descriptors.

```mermaid
flowchart LR
    subgraph JVM["One worker JVM"]
        T1["Thread / partition 1"] --> R["File reader"]
        T2["Thread / partition 2"] --> W["File writer"]
        T3["Thread / partition 3"] --> HTTP["HTTP client pool"]
        T4["Thread / partition 4"] --> JDBC["JDBC pool"]
        R --> FD["Process FD table"]
        W --> FD
        HTTP --> FD
        JDBC --> FD
        LOG["Logs, broker, pipes..."] --> FD
    end
    FD --> K["Linux kernel"]
```

Threads do not have independent FD budgets: if thread 1 opens too many files, thread 4 can fail to open a database connection even though thread 4's code is completely sound.

## 2. RLIMIT_NOFILE: Soft Limit, Hard Limit, and EMFILE

On Linux, `RLIMIT_NOFILE` is a **per-process** resource limit:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Soft limit** | Level enforced by the kernel when the process opens/duplicates FDs | `1024` |
| **Hard limit** | Ceiling up to which an unprivileged process can raise its soft limit | `8192` |
| `EMFILE` | Process cannot allocate a new FD because it hit its own limit | `Too many open files` |
| `ENFILE` | System exhausted the system-wide open-file table | `Too many open files in system` |
| `/proc/sys/fs/nr_open` | Kernel ceiling for setting `RLIMIT_NOFILE` on Linux | Host-dependent value |
| `/proc/sys/fs/file-max` | System-wide limit on file handles | Host-dependent value |

According to `getrlimit(2)`, `RLIMIT_NOFILE` specifies a value **one greater than the maximum FD number** that can be allocated. If the soft limit is `1024`, no new FD numbered `1024` or higher can be opened; in practice this approximates the concurrent open FD cap, though gaps from closed FDs play a role.

**Do not confuse this with `RLIMIT_NPROC`, `ulimit -u`, or memory limits.** Increasing `-Xmx` will not fix `EMFILE`. Raising the FD limit helps when sizing was too low, yet if a **leak** goes unfixed, the process will keep consuming descriptors up to the new threshold.

### 2.1. Commands to View the Current Shell's Limits

```bash
ulimit -Sn    # soft limit for file descriptors
ulimit -Hn    # hard limit
```

These commands show the **current shell's** limits, not necessarily the running Java service's limits. Containers, `systemd` units, or supervisors may launch the JVM with different settings. During production investigations, **read the limits of the actual JVM process**.

### 2.2. Commands to View the JVM's Actual Limits

```bash
PID=12345  # Replace with the JVM PID to inspect on the host/container
cat /proc/"$PID"/limits | grep "Max open files"
prlimit --pid "$PID" --nofile
```

`prlimit` is a Linux utility that may be absent from minimal images; `/proc/<pid>/limits` is often easier to use when procfs is mounted and readable. Limits inside a container must be observed **from the right namespace/process**.

## 3. "Open Files" Includes Sockets and Pipes

The error message `Too many open files` tricks many into looking only at CSV files, yet for Spring Batch jobs talking over HTTP, JDBC, and brokers, most FDs may be **sockets**.

```text
Spring Batch JVM
├──  64   JDBC connections -> database
├── 128   HTTP client sockets -> API
├──   8   broker connections and auxiliary sockets
├──  48   partition file readers/writers
├──  20   logs/files/temp
├──  30   pipes/eventfd/epoll/other (illustrative)
└──   ?   active libraries/agents/monitoring
```

These numbers are only to illustrate **resource categories**, not real measurements. JDBC/HTTP pools can hold idle connections for a long time, so FDs remain occupied even when active requests are low. Conversely, `maxPoolSize=128` does not mean 128 sockets are open at all times; connection creation depends on implementation, `minIdle`, and load.

In particular, connection pools multiply by **JVM count**:

```text
4 worker JVMs x HTTP max 80 connections/JVM
= up to 320 nominal HTTP connections cluster-wide
```

That is not 320 FDs **inside one process**, yet it creates aggregate pressure on the host node and upstream. Therefore, check both **per-process limits** and node-wide budgets.

## 4. Signs of FD Exhaustion in Logs

Depending on the I/O type, the same `EMFILE` can surface as different exception classes:

```text
java.io.FileNotFoundException: /data/invoices/part-17.csv
    (Too many open files)

java.net.SocketException: Too many open files

java.nio.file.FileSystemException: /tmp/batch-output
    Too many open files

org.springframework.batch.item.ItemStreamException:
    Failed to initialize the reader
```

These are **symptom patterns**, not guaranteed stack traces across every JDK/version. Errors may appear in `ItemStream.open(...)`, writers creating output files, JDBC/HTTP clients opening sockets, broker reconnects, or log rotation. **Failures often cascade:** a process hitting its soft limit may **fail to write logs**, leaving operators seeing JDBC/HTTP errors instead of the original cause. Collect FD metrics **before** hitting the ceiling.

## 5. Why Does Scaling Spring Batch Increase FDs?

| Processing Style | Sources of FD Growth When Scaling | What to Check |
| --- | --- | --- |
| Single-threaded step | One reader/writer, JDBC and HTTP pools, logs | Leaks accumulating across items/chunks |
| Multi-threaded step | Concurrent HTTP/JDBC calls, more sockets | Reader/writer thread safety; pool sizes |
| Parallel steps | Multiple steps opening inputs/outputs and HTTP pools simultaneously | Are pools shared? |
| Local partitioning | Concurrent `StepExecution`s, per-partition readers/writers | How many files does each partition open? |
| Remote partitioning | Each worker JVM has its own FD budget | Active partitions/JVM and cumulative host FDs |
| Remote chunking | Workers handling multiple chunks/messages, broker sockets, HTTP/JDBC | Consumer concurrency and per-worker pools |
| File-per-item writer | Can open a file/stream per item if not closed properly | Bounded open handles and lifecycle |

Logical partition count **does not automatically equal FD count**. If there are 100 partitions but only 8 run concurrently on one worker, concurrent FDs depend on roughly 8 open readers/writers plus pools and overhead, not always 100 readers. If the manager launches **100 separate processes**, FD usage spreads across multiple JVMs/nodes.

### 5.1. File Count Is Not Open-File Count

A job processing 1 million files **does not need 1 million FDs open simultaneously** if processed sequentially or in bounded batches. The right question is **peak number of simultaneously open resources**, not total files in the dataset. A typical `MultiResourceItemReader` advances across resources following the reader lifecycle; it does not open all input files at once by default.

### 5.2. Resource Pools Can Create Double Limits

Suppose `TaskExecutor` has 32 threads, HikariCP max is 32, and the HTTP pool per-route max is 16. An item calls both the database and HTTP; 16 threads may wait on HTTP while several JDBC connections remain held inside open transactions. When the system exhausts FDs, both pools throw errors. Measure **transaction + connection hold duration**, not just each pool's max size.

## 6. Budgeting FDs Per Process

An approximate budget for **one worker JVM**:

```text
FD_budget ≈ baseline_runtime
          + peak_open_input_files
          + peak_open_output_files
          + HTTP_connection_peak
          + JDBC_connection_peak
          + broker_sockets
          + other_network_sockets
          + logs_temp_pipes_watchers
          + safety_headroom
```

This is a **planning heuristic**, not an official Linux formula; some categories may overlap when measured with a profiler. When moving from planning to observation, count real FDs in `/proc/<pid>/fd` to avoid double counting.

### 6.1. Example with a 1024 Soft Limit

| Category | Estimated FDs (Illustrative) |
| --- | ---: |
| JVM/libraries/logs/agent/baseline FDs | 250 |
| HTTP pool to API | 300 |
| JDBC pool | 64 |
| Broker and auxiliary sockets | 12 |
| 32 partitions × 3 FDs/partition | 96 |
| Reserve (~20% of 1024) | 205 |
| **Total** | **927** |

A limit of `1024` leaves roughly `97` FDs in this model. However, if a library opens 200 temporary files during data compression, it will breach the ceiling. A production setup may need a **higher soft limit and/or lower concurrency**, depending on memory, file tables, upstream quotas, and measurements.

**Do not treat 1024/8192/65535 as "universal standards."** Choose based on load tests, peak headroom, and host limits. If peak usage already hits 90–95% of the soft limit, alert early because failures can arrive abruptly during retries/reconnects.

### 6.2. Converting from Partition Concurrency

If each partition holds `F` dedicated FDs while running and a JVM has `C` active partitions:

```text
partition_FD_peak ≈ C × F
available_for_partitions
    ≈ soft_limit - fixed_and_pool_FDs - safety_headroom

C_upper_bound ≈ floor(available_for_partitions / F)
```

If `F=3` and 300 FDs are genuinely available, the FD-only ceiling is about 100 partitions; **CPU, DB, HTTP quotas, memory, or brokers will often impose a lower ceiling**. Never use this number as actual concurrency without measuring the other bottlenecks.

## 7. Observing Current FD Counts via /proc

On Linux, `/proc/<pid>/fd` contains symlinks to the process's open descriptors:

```bash
PID=12345

# Number of entries in the JVM's FD table
find /proc/"$PID"/fd -mindepth 1 -maxdepth 1 -printf '.' 2>/dev/null | wc -c

# View resource groups: socket, pipe, file, anon_inode
ls -l /proc/"$PID"/fd | head -40

# Soft/hard limits of the JVM (not the terminal)
grep "Max open files" /proc/"$PID"/limits
```

**Prerequisites:** procfs mounted, permission to read `/proc/<pid>/fd`, and the exact PID. In minimal containers lacking `find -printf` or shell utilities, use alternative methods (JMX metrics in Section 11 or host-side inspection). `ls` prints symlinks and may fail on descriptors closing mid-scan; output is a **point-in-time snapshot** in a multi-threaded process.

Counting with `lsof -p "$PID"` is also useful:

```bash
PID=12345
lsof -nP -p "$PID" | head -50
lsof -nP -a -p "$PID" -iTCP | head -50
```

**Do not treat `lsof` line count as the exact FD count:** output includes entries such as current working directory, memory-mapped files, and other metadata. When you need the true open FD count, prefer counting entries in `/proc/<pid>/fd` or `UnixOperatingSystemMXBean`.

### 7.1. Investigating Which Descriptor Group Is Growing

```bash
PID=12345

# Capture state while suspecting a leak
ls -l /proc/"$PID"/fd > /tmp/batch-fd-snapshot.txt

# View TCP sockets associated with the process (requires ss)
ss -tanp | grep "pid=$PID," | head -50

# View open files of the process
lsof -nP -p "$PID" | grep -E 'REG|IPv4|IPv6|unix|FIFO' | head -80
```

`/tmp/batch-fd-snapshot.txt` is only an example path **on a writable host**. Avoid writing to unprotected production filesystems if FD listings expose sensitive file names; `lsof` output can also contain user data paths. If **the JVM itself** has hit `EMFILE`, monitoring commands in **another** process still need FDs and may fail if the entire host is exhausted.

## 8. Do Not Misread Limits Across Shell, systemd, and Containers

`ulimit -n` reflects **the shell executing the command**. A service managed by `systemd` receives its limits when the service process is spawned, and they do not change when an operator opens a new terminal.

| Where Batch Runs | What to Inspect | Notes |
| --- | --- | --- |
| Interactive terminal | `ulimit -Sn` / `-Hn` | Applies only to the shell and child processes |
| `systemd` service | `systemctl show ... -p LimitNOFILE` + `/proc/PID/limits` | Unit changes require restarting the process to take effect |
| Docker container | `/proc/1/limits` or JVM PID; runtime flag `--ulimit` if supported | Host and image entrypoint may differ |
| Kubernetes Pod | `/proc/<pid>/limits` inside container; container runtime/node config | Do not assume a standard `ulimits` field exists in every PodSpec |
| Traditional VM | `/etc/security/limits.conf` when PAM applies, shell/service launcher | PAM config does not necessarily apply to systemd system services |

**Inspecting the actual process is the final source of truth.** Inside a container, PID 1 is sometimes a wrapper/init rather than the JVM. Find the **JVM PID**, as limits are inherited from the launcher but may be adjusted at runtime.

## 9. Setting LimitNOFILE Properly in systemd

Example unit override configuration when holding operational privileges:

```ini
[Service]
LimitNOFILE=8192:16384
```

In `systemd`, this syntax illustrates **soft:hard limits**, and the service must be restarted through a safe stop/deploy procedure to pick up the new limit. Do not edit a unit directly and assume an already running JVM will immediately update its limit.

**Compatibility warning:** systemd documentation notes that older software using `select(2)` with `FD_SETSIZE=1024` may fail to handle descriptors numbered above 1023. Modern Java NIO and poll/epoll usually do not suffer from this, but audit native/JNI/legacy libraries before raising soft limits very high. Never pick a limit blindly and skip testing.

System-level changes may require administrative privileges. In lab environments, only modify authorized services and hosts, record before/after configs, and use dedicated deployment runbooks; never alter host-wide defaults just to patch one job.

## 10. File Descriptor Limits in Docker and Kubernetes

A container does not create a "shared FD pool for all Pods": each process normally has its own FD table and `RLIMIT_NOFILE`, while all processes on the node still share kernel/system-wide resources.

Docker example (test environment):

```bash
docker run --rm --ulimit nofile=8192:8192 \
  my-batch-image:lab
```

This command is only a Docker CLI example. In Kubernetes, ulimit configuration depends on the CRI/runtime and node/platform policies; **there is no universal standard `spec.containers[].ulimits` field** applicable across all manifests. Set limits through the mechanism supported by your cluster, then verify `/proc/<jvm-pid>/limits` **inside the container itself**.

**Do not equate per-process with per-node:** if 30 worker JVMs run on the same node, each with a limit of 8192, that **does not guarantee** the node can sustain 245,760 open FDs; the kernel, memory, sockets, cgroups, and service quotas can all impose lower bounds.

If the scheduler keeps starting more Pods without matching upstream DB/API capacity, raising FD limits only lets the system open more connections and may **push the bottleneck downstream**.

## 11. Collecting FD Metrics with the Java Management API

On many Unix-like JVMs, `com.sun.management.UnixOperatingSystemMXBean` provides:

- `getOpenFileDescriptorCount()`: currently open FDs of the JVM process.
- `getMaxFileDescriptorCount()`: FD limit reported by the MXBean.

Java 17 example:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.UnixOperatingSystemMXBean;

public final class FdDiagnostics {
    public static void printCurrentFdUsage() {
        var operatingSystem = ManagementFactory.getOperatingSystemMXBean();

        if (operatingSystem instanceof UnixOperatingSystemMXBean unixBean) {
            long open = unixBean.getOpenFileDescriptorCount();
            long max = unixBean.getMaxFileDescriptorCount();
            System.out.printf("open_fd=%d max_fd=%d%n", open, max);
        } else {
            System.out.println("FD metrics unavailable on this JVM/OS");
        }
    }
}
```

This is a **HotSpot/JDK extension API in the `jdk.management` module**; not every JVM or OS provides a matching implementation. Use `instanceof` with a fallback. Both numbers observe the **process** level—they do not break down per job/step or reveal which sockets/files are open.

### 11.1. Micrometer Gauges for Spring Boot Actuator

```java
import java.lang.management.ManagementFactory;

import com.sun.management.UnixOperatingSystemMXBean;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FileDescriptorMetricsConfiguration {

    @Bean
    MeterBinder processFileDescriptorMetrics() {
        return registry -> {
            var osBean = ManagementFactory.getOperatingSystemMXBean();
            if (!(osBean instanceof UnixOperatingSystemMXBean unix)) {
                return;
            }

            Gauge.builder("batch.process.fd.open", unix,
                            bean -> bean.getOpenFileDescriptorCount())
                    .register(registry);

            Gauge.builder("batch.process.fd.limit", unix,
                            bean -> bean.getMaxFileDescriptorCount())
                    .register(registry);
        };
    }
}
```

These meter names are **custom application names**, not Spring Batch default metrics. Spring Boot Actuator/JVM instrumentation may already provide equivalent metrics depending on version; check to avoid **double registration** when adding custom names.

With Prometheus, alert on the ratio **`open_fd / limit_fd`**, combined with sustained duration and growth rate. Never attach `stepExecutionId`/`jobExecutionId` labels across millions of partitions; keep those identities in logs/traces instead of high-cardinality metric labels.

## 12. What Is an FD Leak, and How to Distinguish It from Valid Load

A **resource leak** occurs when a program retains descriptors that are no longer needed, preventing FD counts from dropping after work finishes. However, a high FD count during a heavy job **is not necessarily a leak**: HTTP/JDBC pools retaining idle connections for reuse and readers keeping files open across a `StepExecution` are valid behavior.

| Signal | Suspected Leak | Valid Pool / Load |
| --- | --- | --- |
| Open FDs every 10,000 items | Climbs steadily without returning to baseline | Reaches a stable plateau |
| After step `COMPLETED`, zero traffic | FDs keep rising or retain stale streams unreasonably | FDs drop or stay at configured pool idle counts |
| `lsof` shows many individual files per item | Likely unclosed streams | Only active partition files remain open |
| HTTP pool `leased=max` forever, few active requests | Response stream leak / hung calls | `leased` drops after responses finish |
| On process restart, FDs start low then climb over time | Suspected workload-driven leak | Pool warms up then stabilizes |

**Inspect trends over time, not a single snapshot.** Collect metrics before/during/after the job under identical concurrency, then group open resources. If FD count scales with **items already processed** rather than concurrently processed items, that is a strong leak indicator.

## 13. Java: Closing Resources with try-with-resources

Two common patterns:

```java
// DO NOT: stream not closed per proper lifecycle
Stream<String> rows = Files.lines(path);
long count = rows.filter(s -> !s.isBlank()).count();
// Missing rows.close() on exception or completion
```

And the proper version:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public final class FileScan {

    public long countNonBlank(Path path) throws IOException {
        try (Stream<String> rows = Files.lines(path)) {
            return rows.filter(s -> !s.isBlank()).count();
        }
    }

    public long countFiles(Path directory) throws IOException {
        try (Stream<Path> paths = Files.walk(directory)) {
            return paths.filter(Files::isRegularFile).count();
        }
    }
}
```

`Files.lines(...)` and `Files.walk(...)` return streams backed by I/O resources; `try-with-resources` guarantees closing even if processing throws an exception. The same applies to `BufferedReader`, `InputStream`, `OutputStream`, `DirectoryStream`, `ZipFile`, or `Socket` instances **owned by your code**.

**Do not recklessly close resources you do not own:** if using a Spring-managed singleton `DataSource`/`HttpClient`, never call `close()` per item or chunk. Distinguish **per-operation resources** from **process-wide shared connection managers**.

## 14. Spring Batch ItemStream Manages Opening and Closing Resources

File-backed readers/writers typically implement `ItemStream` with these lifecycle methods:

```java
void open(ExecutionContext executionContext);
void update(ExecutionContext executionContext);
void close();
```

In a chunk-oriented step, the framework calls `open` to prepare the reader/writer, `update` to save state/checkpoints before commit per contract, and `close` when the stream lifecycle ends. `close` is designed to release held files, sockets, and resources.

**Do not treat `close` as proof of safe restart after `kill -9` or OOM:** when a process dies abruptly, `close` callbacks may never run. The kernel normally reclaims the process's FDs upon exit, yet **transactions/checkpoints/external side effects** still require dedicated recovery logic.

### 14.1. Warning on Delegate ItemStreams

If a custom `CompositeItemWriter` or another reader/writer wraps an `ItemStream`, ensure the lifecycle-managed delegates are **properly registered with Spring Batch**. If a delegate is hidden inside a component not registered as a stream, `open/close` may not be invoked as expected.

Never implement a wrapper `ItemReader` that skips calling `ItemStream.close` on a file-backed delegate. That causes both an FD leak and checkpoint/restart corruption.

## 15. Per-Partition File Readers with @StepScope

In local or remote partitioning, each `StepExecution` may need to read **a different file**. Use `@StepScope` to avoid sharing a stateful reader across partitions.

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;

@Configuration
public class PartitionFileReaderConfiguration {

    @Bean
    @StepScope
    FlatFileItemReader<String> partitionFileReader(
            @Value("#{stepExecutionContext['inputFile']}") String inputFile) {
        if (inputFile == null || inputFile.isBlank()) {
            throw new IllegalArgumentException("Missing partition inputFile");
        }

        return new FlatFileItemReaderBuilder<String>()
                .name("partitionFileReader")
                .resource(new FileSystemResource(inputFile))
                .lineMapper((line, lineNumber) -> line)
                .strict(true)
                .saveState(true)
                .build();
    }
}
```

This example assumes the manager/partitioner placed the `inputFile` key in `ExecutionContext` and each worker has file access. Never accept paths from untrusted sources without canonical-path/allowed-directory validation. This bean is created **per `StepExecution`**; the framework manages the lifecycle to open/close the reader at the right times.

**Concurrent file-reader FDs** typically scale with currently executing step executions that hold open readers, **not** the total partition count across the job. However, if active partitions are raised too high and each also opens output/temporary files, the total can still hit the limit.

### 15.1. Why @StepScope Does Not Solve Everything

`@StepScope` scopes state per step execution; it **does not grant extra FDs** and does not make that reader thread-safe if **multiple threads run inside a single `StepExecution`**. Multi-threaded steps must audit stateful readers/writers separately; avoid sharing unprotected cursors or file positions.

## 16. File Writers and the Rule "Never Open One File Per Item and Keep It Open Forever"

An anti-pattern:

```java
// DO NOT: retain output streams in an unbounded global map
Map<Long, BufferedWriter> writersByCustomer = new ConcurrentHashMap<>();
// Every new customer may open another file and never close it
```

With 200,000 customers, the map can hold thousands of `BufferedWriter` instances open simultaneously even if the job uses only a few threads. `ConcurrentHashMap` only provides partial thread safety for the map itself; **it does not solve FD caps, atomic file writes, or close lifecycles**.

Better alternatives:

- Write to a **bounded number of files** keyed by partition/shard.
- Use `ItemStream` writers with explicit lifecycles and resource naming.
- If file-per-key is mandatory, use a **bounded cache** whose eviction closes streams safely, paired with clean formatting/append/restart design.
- Stage writes in a DB and export files in controlled batches, opening one file at a time.
- If multiple processes target the same directory, use unique output paths per `jobInstance/partitionKey` or a designed synchronization/atomic publish mechanism.

**Do not open/close a file on every single item as a default workaround:** that avoids holding many FDs, yet can crush throughput, introduce append/truncate errors, and corrupt output formatting. Design writers per chunk/partition and benchmark both performance and restart correctness.

## 17. JDBC Connection Pools Also Consume FDs

HikariCP, Tomcat JDBC Pool, or JDBC drivers open sockets to the DB server. A `maximumPoolSize=50` can occupy around 50 socket FDs in the JVM once all connections are open and retained. Actual usage also depends on the driver, local/TLS connections, and additional internal resources.

```text
12 worker JVMs
Hikari maxPoolSize per JVM = 40
=> up to roughly 480 JDBC connections per cluster config
```

This creates **two simultaneous limits**:

1. **Client per-process FD limit** and pool capacity.
2. **Server max connections**, CPU/locks/I/O, and DB limits.

Raising `LimitNOFILE` on workers does not make the database capable of handling 480 more connections. When DB pool waits or connection acquisition timeouts spike, measure `open_fd`, `active/idle/pending JDBC`, and DB server sessions together to isolate the bottleneck.

## 18. HTTP Connection Pools and FDs

HTTP client pools keep idle sockets open for reuse. In Apache HttpClient 5, `maxConnTotal` and `maxConnPerRoute` cap connections. Raising `maxConnTotal` only helps if route counts, concurrency, and upstream quotas match.

```text
16 processor threads/JVM
maxConnPerRoute=8
maxConnTotal=32
```

If 16 threads call one HTTP/1.1 route in blocking mode, at most around 8 connections serve that route; remaining threads **wait for a lease**. Raising per-route to 16 may lower pool wait time, yet consumes more socket FDs and can overload the API.

When `open_fd` climbs alongside `HTTP leased`, check whether there are valid concurrent requests or a **response leak**. If `leased=max` while upstream sees few active requests, suspect unclosed streams or hung requests.

**Close at the proper ownership layer:** low-level response bodies/streams must be consumed/closed; shared `CloseableHttpClient`/managers should close **at application shutdown**. Never instantiate a new HTTP client per `ItemProcessor.process()`.

## 19. Broker Sockets and Remote Workers

RabbitMQ/JMS connections, channels, consumer sockets, and internal networking all draw from the FD budget. Broker **channel** count does not necessarily equal socket FD count (e.g., multiple AMQP channels can multiplex over one TCP connection), so **never multiply channel counts directly into FD counts**.

In remote chunking:

- The manager maintains network connections to send `ChunkRequest` and receive `ChunkResponse`.
- Workers maintain connections/consumers to receive messages and send replies.
- Scaling worker instances raises socket counts **cluster-wide**.
- Continuous retry storms/reconnects can trigger FD spikes during incidents.

In remote partitioning:

- The manager sends `StepExecutionRequest`; workers read data sources themselves.
- Workers may hold DB/HTTP/file connections across long `StepExecution` lifetimes.
- Broker requests may stay unacknowledged during long executions; broker socket retention depends on client/pool lifecycles.

**FD exhaustion in a worker can cause broker redelivery** if the process crashes or the consumer drops its connection. Therefore, connect FD investigations with `JobRepository`, business idempotency, and queue status rather than blindly raising limits and restarting workers.

## 20. Thread Count, FD Count, and "Too Many Files" Are Not the Same Unit

A JVM with 200 threads **does not necessarily hold 200 socket FDs**; 200 threads might be computing on CPU or reading from one source. Conversely, a single thread can open tens of thousands of file descriptors if code retains handles in a map or list.

```text
threads = execution threads
FDs     = I/O handles held by the process
items   = logical data units
files   = files existing on the filesystem
```

**Correlated, not identical.** Raising `TaskExecutor` concurrency often increases FDs because more requests/readers/writers open simultaneously; still, measure real FDs and categorize by file vs. socket.

Never use `ulimit -u` (OS-level process/thread count) to explain an `EMFILE` error, and never use `ulimit -n` to explain every `OutOfMemoryError: unable to create native thread`.

## 21. File Descriptor Exhaustion vs. Ephemeral Port Exhaustion

Two conditions with similar network symptoms yet distinct causes:

| Indicator | FD Exhaustion | Ephemeral Port / Socket Exhaustion |
| --- | --- | --- |
| Typical Linux errors | `EMFILE`, `ENFILE` | `EADDRNOTAVAIL`, `EADDRINUSE` depending on call |
| Mechanism | Exceeding per-process FD cap or system file table | Running out of available source ports/tuples for new connections |
| Observation | `/proc/PID/fd`, `RLIMIT_NOFILE`, `file-nr` | `ss`, `TIME_WAIT`, `ip_local_port_range` |
| Remediation | Close resources/leaks, cap concurrency, size FDs | Connection reuse, curb connection churn, valid network/NAT tuning |
| Will raising `ulimit -n` definitely help? | Possibly if the limit was too low | Does not solve it directly |

For instance, creating a new HTTP client per item both spikes FDs transiently and leaves many `TIME_WAIT` sockets after closing. Raising FD limits can expose ephemeral port exhaustion more starkly; **reusing connections and curbing churn** is usually the foundational fix.

## 22. Monitoring System-Wide Limits

On Linux, inspect:

```bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
cat /proc/sys/fs/nr_open
```

`/proc/sys/fs/file-nr` typically reports allocated file handles, an "unused" field (usually `0` on modern kernels), and the maximum—**not the FDs of one specific JVM**. `file-max` is system-wide, while `nr_open` caps configurable `RLIMIT_NOFILE` values.

**Distinguish:**

- `EMFILE`: inspect the **process's** `open_fd` and `RLIMIT_NOFILE` first.
- `ENFILE`: inspect **host-wide handles** and workloads of other processes.
- `EADDRNOTAVAIL`: inspect sockets/ports/NAT before touching `file-max`.

In containers, nodes share file tables and memory across Pods; the root cause may lie in a process outside your worker. Host-level investigation requires operational privileges; never alter `sysctl` before pinpointing the bottleneck.

## 23. What Should Alerting and Dashboards Include?

| Category | Metrics / Observations | Suggested Alerts |
| --- | --- | --- |
| Process FDs | `open_fd`, `max_fd`, ratio | Sustained high ratio, continuous rise without plateauing |
| JDBC pool | active, idle, pending, max | Rising pending paired with high FDs |
| HTTP pool | leased, available, pending, max; per-route | Saturated `leased`, response leaks |
| File writers | Active files/streams; FDs by resource type | Opening proportional to items rather than concurrency |
| Broker | connections, consumer count, ready/unacked queues | Reconnect storms or redeliveries |
| OS/container | host file handles, systemd limits, container restarts | Node saturation; crash-looping processes |
| Batch correctness | `JobExecution` status, failures/retries/rollbacks | Reconcile inputs/outputs and side effects |

Example monitoring rules **without hardcoding universal thresholds**:

```text
FD utilization = open_file_descriptors / max_file_descriptors

Warn:     utilization sustained > 70% under normal workload
Alert:    utilization sustained > 85% or climbing steeply toward ceiling
Critical: EMFILE/ENFILE in logs, regardless of measured utilization
```

The `70/85%` thresholds are only a **lab starting point**, not universal Linux recommendations for every production system. Base thresholds on peaks, growth velocity, headroom, and observability coverage. If the OS/JVM reports an invalid `max_fd`, skip the ratio instead of dividing by 0.

Tag logs/traces with `jobExecutionId`, `stepExecutionId`, and `workerInstance`, yet **avoid individual execution IDs as metric labels** because cardinality explodes on large workloads.

## 24. Detecting Leaks Over Time

During a long run, capture FD counts before/during/after:

```bash
PID=12345

# Run manually at three checkpoints or collect via a dedicated monitor
date -Is
find /proc/"$PID"/fd -mindepth 1 -maxdepth 1 -printf '.' 2>/dev/null | wc -c
```

Suppose the results show:

```text
T0 before job:         220 FDs
T1 after 10,000 items: 390 FDs
T2 after 20,000 items: 560 FDs
T3 after 30,000 items: 730 FDs
T4 step COMPLETED:     725 FDs
```

If the same JVM has no new workloads and pools are not intentionally expanding, this is a **leak signal requiring investigation**, not a final verdict. Compare open file paths and sockets, check `lsof`, thread dumps, and custom reader/writer/HTTP response lifecycles.

Control comparison:

```text
T0 before job:         220 FDs
T1 after warmup:       360 FDs
T2 after 20,000 items: 365 FDs
T3 after 30,000 items: 359 FDs
T4 completed:          245 FDs
```

This looks like normal pool/reader lifecycle behavior. Keep **concurrency, input, and environment identical** when comparing; changing worker counts or JDBC/HTTP max settings mid-test naturally shifts the curve.

## 25. FD Errors in Chunk Transactions and Restarts

For example, `FlatFileItemWriter` or the JDBC pool throws an `EMFILE` exception at the end of a chunk:

1. The chunk transaction may roll back if outputs participate in that transaction.
2. Output files or external side effects **do not automatically roll back** just because Spring Batch rolls back the database.
3. Reader checkpoints may be only partially updated depending on transaction/resource behavior and failure timing.
4. `StepExecution` may transition to `FAILED`, though an abrupt JVM crash can leave metadata in `STARTED`.
5. Restarting the same `JobInstance` must rely on metadata/checkpoints, confirm old workers stopped, and ensure writers are idempotent.

**Never manually delete output files or edit `BATCH_STEP_EXECUTION`** just to force a job onward. For file writers, enforce consistent output rules: per-partition/execution staging files, atomic publishing upon completion, or idempotent merges by business key. For HTTP POST/payments/emails, downstream idempotency keys remain mandatory.

### 25.1. Cascading Recovery Failures

When FDs are exhausted, managers/workers may fail to send replies; the broker redelivers requests after reconnect even though earlier business writes already committed. Simply raising the limit and restarting workers can make **the same items execute again**. Recovery must evaluate both **resources** and **idempotency**.

## 26. Runbook When "Too Many Open Files" Occurs

### Step 1 — Confirm Scope

Record `jobExecutionId`, step, process PID, worker/pod, failure timestamp, OS/container, and concurrency. Distinguish whether one JVM failed or multiple processes on the node are affected.

### Step 2 — Measure Before Restarting

Inspect `/proc/<pid>/limits`, `/proc/<pid>/fd` counts, `lsof`, or JVM metrics. Gather file/socket groupings, HTTP/JDBC pool stats, and thread dumps if permitted. If the process already crashed, pull historical metrics and logs instead of guessing.

### Step 3 — Diagnose

| Observation | Interpretation |
| --- | --- |
| `open_fd` near soft limit, climbing with item count | Resource leak or unclosed file-per-item handles |
| `open_fd` climbs with active workers/partitions then stabilizes | FD budget or concurrency mismatch |
| HTTP `leased=max`, high pending | Saturated HTTP pool or response leak |
| JDBC active/max and DB waits high | DB pool/downstream bottleneck; FDs are one of several ceilings |
| `EMFILE` despite ample `file-max` | Per-process `RLIMIT_NOFILE` |
| `ENFILE` and high host `file-nr` | Host/system-wide pressure |
| `EADDRNOTAVAIL` / high `TIME_WAIT` | Inspect ephemeral ports / reconnection churn |

### Step 4 — Relieve Pressure Safely

Lower active partitions, worker concurrency, API fan-out, or simultaneously open files. You may temporarily raise soft/hard limits for **new processes** once host headroom is verified, but never treat that as a substitute for fixing leaks.

### Step 5 — Fix the Root Cause

Close `Files.lines/Files.walk` streams via try-with-resources, ensure `ItemStream.close` on custom delegates, reuse HTTP/JDBC clients, prevent unbounded file-handle caches, and align pools/concurrency with SLAs.

### Step 6 — Recover the Job Safely

Confirm old workers stopped or lost write privileges; inspect `JobRepository`/`ExecutionContext`, pending requests/replies, and business outputs. Once the execution is in a restartable state, restart the **same `JobInstance`** using supported workflows. Never create a new `JobInstance` with a random timestamp just to "resume."

### Step 7 — Reconcile

Compare business IDs, output files/chunks, checksums/aggregates, and external side effects; verify zero missing or duplicate items. Monitor `open_fd` across multiple post-fix job cycles to confirm no regression.

## 27. Failure Injection and Load Testing

Run labs on Linux/containers with a **controlled** `RLIMIT_NOFILE`—never on production hosts. Use fixed inputs, multiple partitions, HTTP mocks, test DBs, and `/proc/PID/fd` access.

1. **Baseline:** run one worker, 1 partition, logging `open_fd` before/during/after.
2. **Scale local partitioning:** 1→2→4→8→16 active partitions; measure FDs and throughput to determine true FDs/partition.
3. **Scale HTTP pool:** hold partitions constant, raise HTTP `maxConnTotal/perRoute`; observe sockets and wait times.
4. **Scale JDBC pool:** observe JVM FDs and DB server connections, not just pool max settings.
5. **File-per-item leak:** in the lab, intentionally omit closing streams to observe FDs climbing with items; fix and rerun to verify a plateau.
6. **Reader ItemStream lifecycle:** intentionally throw an exception mid-step; confirm `close` runs on normal failure paths.
7. **Kill worker:** send an abrupt kill to verify the OS reclaims descriptors while checkpoints/idempotency still govern recovery.
8. **Small soft limit:** set e.g. `256` **for the test process** and ramp concurrency until failure without altering host-wide settings.
9. **HTTP response leak:** leave low-level response streams unclosed in a mock test; watch `leased/pending` and FDs.
10. **Broker reconnect storm:** restart the test broker and watch socket/FD spikes and retry/backoff behavior.
11. **Split workload across Pods:** keep concurrency/Pod constant while adding Pods; measure host-wide handles and upstream quotas.
12. **Restart after EMFILE:** fix the resource issue, restart the same `JobInstance`, and reconcile input/output business keys for zero missing/duplicates.
13. **Soak test:** run 2–4 hours across multiple jobs, checking whether FDs plateau or drift upward over time.

### Experiment Results Table

| Case | Workers | Active Partitions/Worker | Open FD Peak | FD Limit | Throughput | Output Missing/Duplicate |
| --- | ---: | ---: | --- | --- | --- | --- |
| A | 1 | 1 | Measure | Measure | Measure | Measure |
| B | 1 | 8 | Measure | Measure | Measure | Measure |
| C | 4 | 8 | Measure per JVM and node | Measure per JVM | Measure | Measure |
| D: leak simulation | 1 | 8 | Measure | Test limit | Measure | Measure |

This table is a **measurement template**, not executed results. When testing `EMFILE` failures, ensure an isolated environment and explicit permission to adjust limits.

### Data Invariants

```text
Input unique business IDs               = 10,000
Output unique business IDs              = 10,000
Missing IDs                             = 0
Duplicate committed business operations = 0
Unexpected partition overlap            = 0
No unclosed resources after job close   = per baseline/pool policy
```

**Ultimate goal:** avoid exhausting FDs while **preserving correctness under retries/restarts**. A sizing change succeeds only when throughput, FD headroom, and output correctness all meet requirements.

## 28. Common Mistakes

| Mistake | Why It Is Wrong | Right Practice |
| --- | --- | --- |
| "Too many open files = CSV error only" | Sockets/pipes/logs also consume FDs | Categorize JVM FDs |
| "Raising heap will eliminate EMFILE" | Heap and `RLIMIT_NOFILE` are separate resources | Measure/adjust FDs or fix leaks |
| "`ulimit -n` in my terminal is the Java service's limit" | Processes inherit limits from their launcher | Inspect `/proc/PID/limits` |
| "Each thread gets 1024 FDs of its own" | `RLIMIT_NOFILE` is per process | Sum across all threads |
| "Raising system `file-max` stops EMFILE" | `EMFILE` is usually a per-process limit | Check JVM soft/hard limits first |
| "Raising `LimitNOFILE` fixes everything" | Leaks, port exhaustion, and upstream limits remain | Fix lifecycles and sizing |
| "`lsof` line count = open FDs" | `lsof` includes non-FD entries | Use `/proc/PID/fd` or JVM metrics |
| "100 partitions = 100 FDs" | Partitions vary in open resources and concurrency | Calculate peak active × FDs/partition |
| "One DataSource bean means 1 socket" | Pools hold multiple JDBC connections | Measure actual active/idle/sockets |
| "One AMQP channel = one socket" | Channels can share a connection | Measure actual sockets |
| "Close HTTP client after each item" | Breaks pool reuse and causes socket churn | Singleton client, close at shutdown |
| "Using `@StepScope` prevents leaks" | Scope does not auto-close custom resources | `ItemStream` lifecycle / try-with-resources |
| "`EMFILE` means resend every request" | Business side effects may already have committed | Idempotency + checkpoint/reconciliation |
| "Kubernetes has a standard `ulimits` field like Docker" | Not true across generic PodSpecs | Follow runtime/node policy, verify the process |
| "Just add workers, the node can take it" | Host-wide handles and DB/API quotas still bind | Budget cluster and node capacity |

## 29. Self-Check Questions

**Question 1.** A Spring Batch worker has 24 threads and a soft limit of `1024`. Does each thread get 1024 file descriptors of its own?

**Answer:** No. All threads share the FD table and `RLIMIT_NOFILE` of **one JVM process**.

**Question 2.** Running `ulimit -n` in a terminal shows 8192, yet the Java service still throws `Too many open files`. Why?

**Answer:** The terminal and service can have different soft/hard limits. Read `/proc/<jvm-pid>/limits` and the JVM's actual FD count.

**Question 3.** `open_fd` climbs from 200 to 500 during the job, plateaus at 500, and drops to 250 afterward. Is this definitely a leak?

**Answer:** No. It may reflect normal pool/reader warmup and lifecycle behavior. Correlate against concurrency, pool sizes, and trends across multiple runs.

**Question 4.** Is `lsof -p PID | wc -l` an exact count of the JVM's FDs?

**Answer:** No; `lsof` outputs lines that do not map 1:1 to FDs (cwd, memory maps, etc.). Use `/proc/PID/fd` or MXBean metrics.

**Question 5.** There are 8 worker JVMs, each with an HTTP pool max of 40. Is the cluster-wide HTTP socket limit 40?

**Answer:** No. If each process opens its full pool, the cluster can reach roughly 320 sockets, excluding other resources and real-world limits.

**Question 6.** When a `StepExecution` is killed, is `ItemStream.close()` guaranteed to run?

**Answer:** No. An abrupt crash can skip callbacks; the kernel reclaims FDs when the process terminates, yet the job still needs checkpoints/restarts/idempotency.

**Question 7.** Why can a `@StepScope` reader still cause file descriptor limit errors?

**Answer:** Many simultaneously active partitions mean many open readers/file handles. Scope prevents sharing state across executions; it does not create extra FDs.

**Question 8.** Are `EMFILE` and `ENFILE` the same?

**Answer:** No. `EMFILE` relates to per-process file descriptor limits; `ENFILE` relates to the system-wide open-file handle table.

**Question 9.** You raised `LimitNOFILE` from 1024 to 8192, yet FD counts still climb steadily per item and never drop after the job. Is the bug fixed?

**Answer:** Not yet; a resource leak is very likely still present. Raising the ceiling only postpones failure. Locate unclosed resources and fix their lifecycle.

**Question 10.** Why must you verify business outputs after a `Too many open files` error instead of merely restarting the worker?

**Answer:** Some chunks or HTTP side effects may have committed before the manager received results, causing replays upon restart. Reconciliation and idempotency are required to avoid missing or duplicate records.

## 30. References

- [Linux `getrlimit(2)` — `RLIMIT_NOFILE`, soft/hard, and `EMFILE`](https://man7.org/linux/man-pages/man2/getrlimit.2.html): specification of per-process resource limits.
- [Linux `proc(5)`](https://man7.org/linux/man-pages/man5/proc.5.html): `/proc/<pid>/fd`, `/proc/<pid>/limits`, and process inspection.
- [Linux `proc_sys_fs(5)`](https://man7.org/linux/man-pages/man5/proc_sys_fs.5.html): `file-nr`, `file-max`, `nr_open`.
- [systemd.exec — `LimitNOFILE=`](https://www.freedesktop.org/software/systemd/man/260/systemd.exec.html): per-service limits and `select(2)` warnings.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open`, `update`, `close` lifecycle and restarts.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, and concurrency management.
- [Spring Batch 5.2 — FlatFileItemReaderBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/file/builder/FlatFileItemReaderBuilder.html): configuring `resource`, `lineMapper`, `saveState`.
- [JDK — UnixOperatingSystemMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/UnixOperatingSystemMXBean.html): JVM open FD and FD limit metrics.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `lines`, `walk`, and stream-closing requirements.

**Remember:** The **file descriptor limit** is a **process-level I/O budget** shared across file readers/writers, HTTP/JDBC/broker sockets, logs, and other handles. Scaling Spring Batch safely requires **measuring actual FDs per JVM, calculating peak usage from active partitions and pool sizes, managing `ItemStream`/try-with-resources, setting limits in the right launcher/container, alerting before `EMFILE`, and protecting restarts with checkpoints + idempotency**. Raising the limit is only a sizing step; it never replaces fixing leaks or relieving real bottlenecks.
