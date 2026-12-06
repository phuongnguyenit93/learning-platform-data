# Measuring Journal, Disk, Network, CPU, Heap, and GC Overhead

> **Chapter:** Performance  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis for asynchronous communication with queues, topics, routing, and JMS; hands-on Java producer/consumer, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Objective:** Build repeatable measurements to determine how much time, I/O, CPU, memory, and bandwidth each message consumes; pinpoint the true bottleneck across journal, disk, network, CPU, heap, or GC; and interpret metrics accurately on both Artemis and Classic without trading durability just for prettier benchmarks.

## 1. Define Costs Before Optimizing

A single `messages/s` figure is insufficient to conclude a broker performs well. A broker may achieve high throughput by batching many messages into a large transaction while p99 commit latency spikes; or consumers may ACK quickly while queue age still rises because producers outpace processing capacity.

For `N` messages processed over `T` seconds, record at minimum:

- **Throughput:** `N / T` messages/second.
- **Payload throughput:** `N × payloadBytes / T` bytes/second.
- **CPU cost/message:** `delta process CPU seconds / N`.
- **Disk write amplification (estimate):** `delta physical bytes written / (N × payloadBytes)`.

The last metric is for relative comparison. Physical bytes written also include journal records, metadata, transactions, ACKs, indexes, compaction, paging, logs, and OS background writes; it is not a fixed broker constant.

### 1.1. Metric Groups That Must Be Measured Together

| Group | Metrics | Question |
| --- | --- | --- |
| Application/JMS | `send()` p50/p95/p99, `commit()` p50/p95/p99 | How long does the client wait on the broker? |
| Messaging | Enqueue/s, ACK/s, queue depth, queue age, delivering/in-flight, redelivery | Is the broker keeping up or building backlog? |
| Journal/disk | IOPS, read/write throughput, await, queue depth, bytes written | Is storage keeping up with journal syncs and ACKs? |
| Network | RTT, throughput, retransmits, packet drops, socket queues | Is client–broker traffic round-trip bound? |
| CPU | Process CPU, system CPU, run queue, context switches, cycles/message | Is CPU saturated or waiting on I/O? |
| Heap/GC | Heap after GC, allocation rate, pause p95/p99, promotion, full GC | Is the broker over-allocating or stalling in GC? |
| Native memory | Direct buffers, Netty allocator, thread stacks, RSS | Is the process/container running out of RAM despite steady JVM heap? |

**Distinguish per-layer latencies.** In a transacted producer, `send()` may only buffer the message client-side; `commit()` is where the client waits for transaction confirmation. Measuring only `send()` can create the illusion of ultra-fast durable writes when the real journal sync cost sits in `commit()`.

```mermaid
flowchart LR
    P["Producer\nserialize + send"] --> N1["Network\nrequest / response"]
    N1 --> B["Broker\nroute + security"]
    B --> J["Journal\nappend + sync"]
    J --> Q["Queue / paging"]
    Q --> N2["Network\ndispatch"]
    N2 --> C["Consumer\nprocess"]
    C --> A["ACK / commit"]
    A --> J
```

One persistent message can generate multiple journal records: storing the message, updating queue references, committing the transaction, and recording the ACK when the consumer finishes. Exact details depend on broker version, delivery mode, transaction mode, persistence adapter, and batching. Never treat payload size as representative of actual journal bytes.

## 2. Designing a Reproducible Benchmark

Before running, fill out a test sheet:

| Variable to Fix | Values to Record |
| --- | --- |
| Broker | Artemis/Classic, version, broker config hash |
| JVM | Vendor/version, heap flags, GC, JFR/GC logging |
| Client | JMS namespace, client version, host, and JVM flags |
| Infrastructure | CPU/vCPU, RAM, disk/volume, filesystem, network, cloud/AZ |
| Message | Payload 256 B / 1 KiB / 16 KiB / 256 KiB, headers, properties |
| Delivery | PERSISTENT vs NON_PERSISTENT, TTL, priority |
| Transaction | Transacted vs auto-ack, batch size, XA vs local |
| Topology | Queue/topic, producer/consumer counts, prefetch/window |
| Security | Authentication, authorization, TLS, cipher |
| Workload | Warm-up, measurement window, producer rate, bursts, consumer delay |

**Minimum matrix:**

1. **Persistent producer-only:** send to a queue with no consumer, letting backlog grow in a controlled manner; measure journal append/sync and producer commit.
2. **Persistent consumer-only:** pre-seed backlog and drain; measure store reads, dispatch, ACK, and journal updates.
3. **Steady state:** producer and consumer run concurrently, ACK/s close to enqueue/s; measure steady latency and resource utilization.
4. **Non-persistent control:** same payload/batch/concurrency with NON_PERSISTENT delivery mode; used to estimate durability cost, not to replace production config when persistence is required.
5. **Payload sweep:** repeat across multiple message sizes to separate fixed per-message overhead from per-byte cost.
6. **Batch sweep:** test transaction batches 1, 10, 100, 500; measure throughput and commit p99 latency together.

**Change only one variable per run.** Changing journal type, batch size, consumer count, prefetch, TLS, and heap simultaneously makes attribution impossible.

### 2.1. Single-Run Measurement Procedure

- Start broker/client; wait for warm-up (JIT, caches, file preallocation, connection pools).
- Capture 1–2 minutes of idle OS, JVM, and broker baseline metrics.
- Run the fixed workload; exclude warm-up from main statistics.
- Collect latency histograms, not just mean logs.
- Snapshot broker counters at the start/end of the window; compute throughput from deltas.
- Capture disk/network/CPU/GC over the same workload window.
- Drain backlog and verify queue depth/delivering counts return to expected state.
- Repeat at least three times; report median and variance.
- When changing one parameter, keep all other conditions invariant.

Never run destructive I/O benchmarks on a volume holding a live journal. If measuring raw device limits with `fio`, use a separate lab volume; the tool generates its own I/O and will contend for IOPS with the broker on the same disk.

## 3. Journal: Measuring Durability Cost Properly

### 3.1. Artemis File Journal Is Append-Only

Artemis defaults to a file journal for persistence. The journal consists of fixed-size files; the broker appends records when adding, updating, or deleting messages. When a file fills, the broker advances to the next file. Garbage collection and compaction reclaim space/files once old records are no longer needed.

Three measurement implications:

- **Disk usage does not equal live data:** journal files are pre-created/padded and reused; directory size does not directly reflect surviving message count.
- **Write throughput is not just payload bytes:** the journal also stores record metadata, transactions, ACKs, indexes, and compaction writes.
- **Shared disks negate append-only benefits:** journal, database, paging, and large messages writing to the same volume contend for I/O.

Artemis supports three journal types:

| Type | Mechanism | Best For |
| --- | --- | --- |
| `NIO` | Java NIO | Cross-platform baseline |
| `ASYNCIO` | Linux native asynchronous I/O, requires `libaio` | Supported Linux environments; often scales I/O well |
| `MAPPED` | Memory-mapped files and OS page cache | Requires careful evaluation of durability and page cache |

If `ASYNCIO` is configured on a host lacking Linux/libaio/filesystem support, Artemis can fall back to `NIO`. **Verify the actual journal type in startup logs**, rather than reading XML and assuming AIO is active.

### 3.2. Artemis: Baseline Preserving Durability

The snippet below goes inside the **existing `<core>`** of `broker.xml` on a lab broker:

```xml
<core>
    <!-- Keep existing acceptor, address, and security configs intact. -->

    <journal-type>ASYNCIO</journal-type>
    <journal-directory>/var/lib/artemis/data/journal</journal-directory>
    <bindings-directory>/var/lib/artemis/data/bindings</bindings-directory>
    <paging-directory>/var/lib/artemis/data/paging</paging-directory>
    <large-messages-directory>/var/lib/artemis/data/large-messages</large-messages-directory>

    <journal-sync-transactional>true</journal-sync-transactional>
    <journal-sync-non-transactional>true</journal-sync-non-transactional>
    <journal-datasync>true</journal-datasync>

    <!-- Baseline values for ASYNCIO; do not copy blindly to NIO. -->
    <journal-buffer-timeout>500000</journal-buffer-timeout>
    <journal-max-io>500</journal-max-io>
</core>
```

This is a **fragment to merge**, do not create a second `<core>`. Paths are illustrative; production needs dedicated volumes/mounts and proper filesystem permissions.

- `journal-sync-transactional=true`: flushes transaction data on commit/prepare/rollback. Setting `false` may raise throughput but alters crash guarantees.
- `journal-sync-non-transactional=true`: syncs non-transacted persistent sends/ACKs per journal policy. Setting `false` risks losing durable messages on broker/host failure.
- `journal-datasync=true`: enforces filesystem data sync, especially critical for NIO/MAPPED to aim for power-loss durability. Disabling relies more heavily on OS page cache.
- `journal-buffer-timeout` is in nanoseconds. With ASYNCIO, `500000` equals 0.5 ms; raising the timeout can coalesce more writes and boost throughput at the expense of higher commit latency.
- `journal-max-io` limits queued write requests. Defaults are typically 500 for ASYNCIO and **1 for NIO**. Do not copy 500 to NIO.
- `journal-min-files` sets minimum pre-created files; `journal-pool-files` sets the reclaim pool size. Size these from durable data volume and write rates rather than arbitrary guesses.

**Do not treat `journal-sync-transactional=false` or `journal-datasync=false` as a "free optimization."** Test them only where reduced RPO/durability is explicitly acceptable, with an approved recovery plan.

### 3.3. Controlled NIO vs. ASYNCIO Comparison

| Run | Journal Type | `journal-max-io` | What to Verify |
| --- | --- | --- | --- |
| A | `NIO` | Keep default 1 | NIO actually used, sync latency, and throughput |
| B | `ASYNCIO` | Keep default 500 initially | `libaio` available, broker confirms AIO, disk/CPU/commit p99 |

Run on the same host, volume, message size, batch, producer/consumer counts, and sync semantics. Never assume ASYNCIO is always faster: SSD/NVMe hardware, filesystem, kernel, VM hypervisor, network storage, and flush behavior can shift results. If ASYNCIO falls back to NIO, the A/B comparison is invalid.

### 3.4. Classic: KahaDB Journal and Disk Sync Strategy

ActiveMQ Classic commonly uses KahaDB as its persistence adapter. KahaDB maintains a data journal and index; the journal disk sync strategy directly governs the durability/throughput trade-off.

Baseline example inside existing `<broker>` in `activemq.xml`:

```xml
<persistenceAdapter>
    <kahaDB
        directory="/var/lib/activemq/data/kahadb"
        journalMaxFileLength="32mb"
        journalDiskSyncStrategy="always"/>
</persistenceAdapter>
```

On Classic versions supporting `journalDiskSyncStrategy`, options include:

| Strategy | Behavior | Trade-off |
| --- | --- | --- |
| `always` | Syncs after every journal write | Safest of the three, typically slowest |
| `periodic` | Syncs periodically if writes occurred and on journal rollover | Higher throughput; unsynced writes can be lost on broker/host failure |
| `never` | Does not actively invoke sync | Potentially faster, highest data-loss risk |

With `periodic`, `journalDiskSyncInterval` defaults to ~1000 ms per KahaDB documentation. This is not a hard guarantee that at most one second of messages can be lost across all crash modes; OS, device caches, and crash timing matter. `never` is unsuitable for production queues requiring durability.

Do not use `enableJournalDiskSyncs` in new configs if your version supports `journalDiskSyncStrategy`; the older attribute has been deprecated since Classic 5.14.0.

### 3.5. Interpreting Journal Results

- `commit()` p95 rises, disk await rises, CPU has headroom: suspect storage sync/queue depth.
- `commit()` p95 rises, disk latency steady, network RTT rises: suspect network round trips or broker/client backpressure.
- Throughput increases with batch size while commit p99 rises: round-trip cost is amortized across more messages, traded for longer batch wait and larger transactions.
- Journal directory grows rapidly while queue depth is steady: inspect ACK journal records, compaction, file pool, and background activity; do not immediately assume a message leak.
- NIO/AIO change alters throughput alongside sharp CPU rise: inspect process CPU and system CPU for I/O completion, copying, or kernel path overhead.

## 4. Measuring Disk: IOPS, Throughput, Latency, and Queue Depth

### 4.1. Map Directories to Exact Block Devices

Identify which block devices back journal, paging, large messages, KahaDB, and filesystems:

```bash
lsblk -o NAME,TYPE,SIZE,ROTA,MOUNTPOINTS
df -hT /var/lib/artemis/data/journal
findmnt /var/lib/artemis/data/journal
```

If journal and paging share a volume, burst backlogs can cause paging I/O to contend with journal syncs. For persistent workloads, measure the journal volume separately; isolate paging and large-message directories onto separate volumes when infrastructure permits.

### 4.2. Linux Measurement Commands

```bash
# Monitor each block device every second
iostat -xz 1

# I/O attributed to the broker process
pidstat -d -p "$BROKER_PID" 1

# Overview of memory, run queue, and swap
vmstat 1

# Per-device disk utilization
sar -d 1
```

| `iostat` Field | Meaning | Interpretation |
| --- | --- | --- |
| `r/s`, `w/s` | Read/write requests per second | Device IOPS |
| `rkB/s`, `wkB/s` | Read/write throughput | Is bandwidth hitting device limits? |
| `await` | Average request wait + service time (ms) | Rising alongside commit p99 usually signals storage latency |
| `aqu-sz` | Average I/O queue length | Requests queued at the device |
| `%util` | Percentage of time device had outstanding I/O | Useful, but not the sole saturation indicator on NVMe/RAID |

**Do not treat `%util=100%` as a universal saturation rule for all SSDs/NVMe drives.** Multi-queue devices execute requests in parallel; examine `await`, `aqu-sz`, IOPS, throughput, and application latency together.

`pidstat -d` reports broker process reads/writes, though OS page cache and writeback can delay physical disk writes or decouple them from the PID in the exact second observed. For comparisons, take device deltas over the exact workload window while holding background activity steady.

### 4.3. Journal Size Is Not Bytes Actually Written

Artemis pre-creates journal files; KahaDB also manages data logs and indexes. Consequently:

- `du -sh journal/` may reflect file preallocation/pooling rather than live messages.
- `df -h` shows filesystem space used, not write rate.
- `wkB/s` measures device writes in the window, not payload bytes alone.
- Compaction, file rollover, index updates, page stores, and ACKs cause write amplification to vary over phases.

Useful comparison practice: record committed messages, total payload bytes, device bytes written in the window, IOPS, `await`, and commit p95/p99. Repeat runs and record pre-run queue/journal state.

## 5. Measuring Network: Throughput, RTT, Retransmits, and JMS Round Trips

### 5.1. Contributors to Network Cost

Every message carries payload, JMS headers/properties, protocol framing, and TLS records; wire size exceeds raw payload. Additionally there is:

- Producer send/commit requests and responses.
- Consumer dispatch and ACK/commit traffic.
- Heartbeats, reconnects, topology updates, and security handshakes.
- Replication traffic between HA primary/backup or cluster forwarding.
- TLS encryption/decryption and Netty/event-loop context switches.

If producers and the broker sit in different AZs or data centers, higher RTT can leave small transactions round-trip bound. Batching lowers commit round trips per message at the expense of larger transactions and higher batch-wait latency.

### 5.2. Linux Measurements

```bash
# NIC throughput, TCP retransmits, and errors
sar -n DEV,TCP,ETCP 1

# Interface byte/error/drop counters
ip -s link

# Basic RTT to broker
ping -c 20 broker.internal.example

# Socket TCP state/RTT/retransmissions
ss -ti dst broker.internal.example
```

`ping` measures ICMP RTT, which does not necessarily equal TCP/TLS/JMS RTT. Combine `ss -ti`, broker/client logs, and `send()/commit()` latency. If retransmits/drops climb concurrently, inspect NIC, MTU, routing, firewalls, congestion, and network virtualization.

### 5.3. Bandwidth-Delay Product (BDP)

An estimate of "in-flight" data needed to fill a link:

`BDP = bandwidth (bytes/s) × RTT (s)`

For example, a 1 Gbit/s link (~125 MB/s) at 20 ms RTT:

`BDP ≈ 125 × 0.020 = 2.5 MB`

This is a theoretical estimate, not a value to blindly force onto socket buffers. Artemis transports often default to 32 KiB TCP send/receive buffers; docs suggest tuning for bandwidth and RTT, yet modern Linux performs TCP autotuning. Measure baseline values before overriding buffers, as misconfigured manual settings can disable autotuning benefits.

**Do not raise TCP buffers simply because throughput is low.** If the disk journal is saturated, larger buffers merely queue more data inside sockets/Netty.

### 5.4. Comparing Network Paths

Hold broker, queue, payload, persistence, batch, and producer count constant across two cases:

- Client and broker on the same host/loopback.
- Client on a separate host over a production-like network path.

If loopback is fast while remote is slow, examine RTT, TLS, NICs, and network congestion. If both are slow, suspect broker journal, CPU, or client serialization. When testing TLS, compare with/without TLS **in the lab** using identical ciphers/certificates; never disable TLS in production to take benchmarks.

## 6. CPU: Separating Busy Brokers from Waiting Brokers

### 6.1. Measuring Process and Per-Core Usage

```bash
# CPU, memory, disk I/O, and context switches by PID
pidstat -u -r -d -w -p "$BROKER_PID" 1

# Per-core CPU and run queue
mpstat -P ALL 1

# Process threads
top -H -p "$BROKER_PID"

# CPU hardware/software counters over 60 seconds
perf stat -p "$BROKER_PID" \
  -e task-clock,cycles,instructions,context-switches,cache-misses \
  -- sleep 60
```

`perf` may require appropriate kernel/perf privileges; never alter server security policies solely to run a benchmark.

### 6.2. Reading CPU Symptoms

| Observation | Hypothesis | Verification Test |
| --- | --- | --- |
| Process CPU near quota, disk/network idle | Serialization, routing, security, protocol, GC, or thread contention | JFR CPU profile, `perf`, thread dumps |
| High system CPU, modest process CPU | Kernel I/O, networking, softirq, filesystem | `mpstat`, `sar` network, disk metrics |
| High `commit()` p99, high disk `await`, idle CPU | Broker waiting on storage sync | `iostat`, journal type, sync strategy |
| High `commit()` p99, high RTT | Network round trips / packet retransmits | `ss -ti`, `sar` TCP |
| CPU climbs while ACK/s stalls as consumers scale | Contention, context switches, downstream lock | `pidstat -w`, DB pool, per-consumer metrics |
| One core saturated while other cores idle | Hot event loop, lock, or serialized execution | `top -H`, JFR, `perf top` |

### 6.3. CPU Cost per Message

If the OS reports process CPU time, divide the delta CPU seconds over the measurement window by ACKed messages. For example, 24 CPU-seconds to complete 120,000 messages:

`CPU/message = 24 / 120000 = 0.0002 CPU-second`

That is ~**0.2 ms CPU per message**; it does not equal 0.2 ms wall-clock latency. Measure both broker and client; if producer/consumer share the broker host, attribution can be skewed.

## 7. Heap, Native Memory, and GC

### 7.1. Heap Is Not All of Broker RAM

A JVM process uses several memory regions:

- **Java heap:** message objects, routing metadata, collections, temporary objects.
- **Direct/native buffers:** Netty, socket buffers, native AIO, and system libraries.
- **Metaspace/code cache/thread stacks:** class metadata, JIT compiled code, thread stacks.
- **OS page cache:** filesystem cache for journal/page files; outside Java heap yet still consumes machine RAM.
- **Container/cgroup accounting:** container limits may charge page cache and direct memory against the cgroup limit.

`-Xmx` must never equal total node RAM. Leave headroom for OS page cache, direct memory, native libraries, thread stacks, and the OS itself.

### 7.2. JVM Flags for Measuring GC

On JDK 17, enable unified GC/safepoint logging:

```bash
-Xms4g
-Xmx4g
-Xlog:gc*,safepoint:file=/var/log/artemis/gc-%t.log:time,uptime,level,tags:filecount=5,filesize=20M
```

`-Xms`/`-Xmx` are set equal in this example to prevent heap resizing during measurements; `4g` is illustrative—size for your actual workload and RAM. Never copy blindly to smaller machines/containers.

Inspect:

- GC pause p50/p95/p99 and total stop-the-world time.
- Allocation rate (bytes/s) and promotion rate.
- Old generation / live heap after GC cycles.
- Concurrent/full GC counts and safepoint durations.
- Whether heap continues climbing after load stops or returns to a steady baseline.

**High heap is not automatically a leak:** the JVM may retain committed heap for reuse. Investigate when post-GC live data climbs over multiple cycles while workload and queue depth stay flat, or when old generation never returns to baseline.

### 7.3. JDK 17 Diagnostic Tools

```bash
# Java broker PID
jcmd -l

# Heap summary
jcmd "$BROKER_PID" GC.heap_info

# 5-minute JFR profile
jcmd "$BROKER_PID" JFR.start \
  name=broker-perf settings=profile duration=5m \
  filename=/tmp/broker-perf.jfr
```

Open `broker-perf.jfr` in Java Mission Control to inspect CPU hotspots, allocations, GC, thread contention, and socket/I/O events depending on JFR configuration.

For Native Memory Tracking, start the JVM with `-XX:NativeMemoryTracking=summary` (or `detail`), then query:

```bash
jcmd "$BROKER_PID" VM.native_memory summary
```

NMT incurs overhead and cannot be enabled retroactively on a running JVM. Heap dumps and forced full GCs cause pauses and consume disk; run them only deliberately, never inside routine throughput benchmarks.

### 7.4. Artemis Metrics for JVM and Broker

Artemis integrates with Micrometer. Inside the **existing `<metrics>`** block of `broker.xml`, enable additional metric groups:

```xml
<metrics>
    <jvm-memory>true</jvm-memory>
    <jvm-gc>true</jvm-gc>
    <jvm-threads>true</jvm-threads>
    <netty-pool>true</netty-pool>
    <file-descriptors>true</file-descriptors>
    <processor>true</processor>
</metrics>
```

This block sits inside the existing `<core>`; do not create a second `<metrics>` block. Several groups—JVM GC, threads, Netty pool, file descriptors, and processor—are disabled by default. Key broker/queue metrics:

| Metric | Scope | What to Read |
| --- | --- | --- |
| `artemis.connection.count` | Broker | Current connections |
| `artemis.disk.store.usage` | Broker | Store space used |
| `artemis.address.memory.usage` | Address | Per-address memory usage |
| `message.count` | Queue | Backlog |
| `persistent.size` | Queue | Persistent message bytes |
| `delivering.message.count` | Queue | Messages currently delivering |
| `messages.added` | Queue | Total messages added |
| `messages.acknowledged` | Queue | Total messages ACKed |
| `consumer.count` | Queue | Current consumers |
| JVM GC/memory gauges | JVM | Heap/memory pools, GC pauses/allocations per registry |

Exact time-series names depend on the Micrometer registry/exporter and naming normalization. **Artemis does not automatically turn `LoggingMetricsPlugin` into a Prometheus endpoint.** Default plugins log or store in-memory for demos/tests; production scraping requires an `ActiveMQMetricsPlugin` producing the target `MeterRegistry`.

### 7.5. Classic: Correlating JMX and JVM

Classic exposes JMX MBeans for broker/destination inspection:

| MBean Scope | Useful Attributes |
| --- | --- |
| Broker | `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage`, `CurrentConnectionsCount`, `TotalEnqueueCount`, `TotalDequeueCount` |
| Destination | `EnqueueCount`, `DequeueCount`, `DispatchCount`, `InFlightCount`, `QueueSize`, `AverageEnqueueTime`, `MemoryPercentUsage` |
| Persistence adapter | `Size`, `Transactions` depending on adapter/version |

Classic JMX reveals resource pressure and queue behavior, yet lacks disk syscall latencies or detailed GC pauses. Combine JMX with OS `iostat`/`pidstat` and JDK GC/JFR. Never enable unauthenticated/plaintext remote JMX just to collect numbers.

## 8. Java/JMS Code for Generating Measurable Workloads

This example uses **Java 17, Jakarta JMS, and the Artemis client**. It holds payload, delivery mode, and transaction batch steady while measuring `send()` and `commit()` separately on the producer, and ACK commits on the consumer.

### 8.1. Lab Queue

Inside the existing `<addresses>` section of Artemis `broker.xml`, provision a durable ANYCAST queue:

```xml
<addresses>
    <address name="lab.performance.messages">
        <anycast>
            <queue name="lab.performance.messages">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
</addresses>
```

This is a fragment to merge; do not create a second `<addresses>`. Use a lab broker with persistence enabled. Ensure the user has SEND/CONSUME permissions and the queue holds no business data. Between comparison runs, drain the queue first or use a dedicated destination per run.

### 8.2. Maven

```xml
<!-- pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-performance-probe</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`2.38.0` is pinned for this example; pick a client compatible with your running broker version. This client uses `jakarta.jms`—do not mix with ActiveMQ Classic 5.x `javax.jms`.

### 8.3. `JournalBench.java`

Create `src/main/java/example/messaging/JournalBench.java`:

```java
package example.messaging;

import java.util.Arrays;

import jakarta.jms.BytesMessage;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class JournalBench {
    private static final String QUEUE = "lab.performance.messages";

    private JournalBench() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            throw new IllegalArgumentException(
                "Usage: send <count> <payloadBytes> <batch> persistent|nonpersistent"
                + " | drain <maxCount> <batch>");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(url)) {
            switch (args[0]) {
                case "send" -> {
                    if (args.length != 5) {
                        throw new IllegalArgumentException(
                            "send <count> <payloadBytes> <batch> persistent|nonpersistent");
                    }
                    int count = Integer.parseInt(args[1]);
                    int bytes = Integer.parseInt(args[2]);
                    int batch = Integer.parseInt(args[3]);
                    boolean persistent = switch (args[4]) {
                        case "persistent" -> true;
                        case "nonpersistent" -> false;
                        default -> throw new IllegalArgumentException(
                                "delivery mode must be persistent|nonpersistent");
                    };
                    validate(count, bytes, batch);
                    send(factory, user, password, count, bytes,
                         batch, persistent);
                }
                case "drain" -> {
                    if (args.length != 3) {
                        throw new IllegalArgumentException(
                                "drain <maxCount> <batch>");
                    }
                    int max = Integer.parseInt(args[1]);
                    int batch = Integer.parseInt(args[2]);
                    validate(max, 1, batch);
                    drain(factory, user, password, max, batch);
                }
                default -> throw new IllegalArgumentException(
                        "Unknown mode: " + args[0]);
            }
        }
    }

    private static void validate(int count, int bytes, int batch) {
        if (count < 1 || count > 1_000_000
                || bytes < 1 || bytes > 1_048_576
                || batch < 1 || batch > 10_000) {
            throw new IllegalArgumentException("Invalid benchmark bounds");
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment: " + key);
        }
        return value;
    }

    private static void send(ConnectionFactory factory, String user,
                             String password, int count, int bytes,
                             int batch, boolean persistent) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(QUEUE);
            var producer = context.createProducer();
            producer.setDeliveryMode(
                    persistent ? DeliveryMode.PERSISTENT
                               : DeliveryMode.NON_PERSISTENT);

            byte[] payload = new byte[bytes];
            Arrays.fill(payload, (byte) 'x');

            long[] sendLatency = new long[count];
            long[] commitLatency = new long[(count + batch - 1) / batch];
            int commitSamples = 0;
            long started = System.nanoTime();

            try {
                for (int i = 0; i < count; i++) {
                    BytesMessage message = context.createBytesMessage();
                    message.writeBytes(payload);
                    message.setIntProperty("sequence", i);

                    long sendStart = System.nanoTime();
                    producer.send(queue, message);
                    sendLatency[i] = System.nanoTime() - sendStart;

                    if ((i + 1) % batch == 0) {
                        long commitStart = System.nanoTime();
                        context.commit();
                        commitLatency[commitSamples++] =
                                System.nanoTime() - commitStart;
                    }
                }

                if (count % batch != 0) {
                    long commitStart = System.nanoTime();
                    context.commit();
                    commitLatency[commitSamples++] =
                            System.nanoTime() - commitStart;
                }
            } catch (RuntimeException failure) {
                try {
                    context.rollback();
                } catch (JMSRuntimeException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }

            double elapsed = (System.nanoTime() - started) / 1_000_000_000.0;
            double rate = count / elapsed;
            double mibPerSecond =
                    (count * (double) bytes) / elapsed / (1024.0 * 1024.0);

            System.out.printf(
                "SEND count=%d payloadBytes=%d batch=%d persistent=%s "
                + "elapsed=%.3fs throughput=%.1f msg/s payload=%.2f MiB/s commits=%d%n",
                count, bytes, batch, persistent, elapsed, rate,
                mibPerSecond, commitSamples);

            printPercentiles("producer send()", sendLatency, sendLatency.length);
            printPercentiles("producer commit()", commitLatency, commitSamples);
        }
    }

    private static void drain(ConnectionFactory factory, String user,
                              String password, int maxCount, int batch) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED);
             JMSConsumer consumer =
                context.createConsumer(context.createQueue(QUEUE))) {

            long[] commitLatency = new long[(maxCount + batch - 1) / batch];
            int commitSamples = 0;
            int received = 0;
            int pending = 0;
            long started = System.nanoTime();

            try {
                while (received < maxCount) {
                    Message message = consumer.receive(2000);
                    if (message == null) {
                        break;
                    }
                    if (!(message instanceof BytesMessage bytesMessage)) {
                        throw new IllegalStateException(
                                "Expected BytesMessage");
                    }

                    byte[] buffer = new byte[8192];
                    while (bytesMessage.readBytes(buffer) != -1) {
                        // Drain entire body to include materialization cost.
                    }

                    received++;
                    pending++;

                    if (pending == batch) {
                        long commitStart = System.nanoTime();
                        context.commit();
                        commitLatency[commitSamples++] =
                                System.nanoTime() - commitStart;
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    long commitStart = System.nanoTime();
                    context.commit();
                    commitLatency[commitSamples++] =
                            System.nanoTime() - commitStart;
                }
            } catch (RuntimeException failure) {
                try {
                    context.rollback();
                } catch (JMSRuntimeException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }

            double elapsed = (System.nanoTime() - started) / 1_000_000_000.0;
            double rate = received / Math.max(elapsed, 0.000001);

            System.out.printf(
                "DRAIN received=%d batch=%d elapsed=%.3fs ackRate=%.1f msg/s commits=%d%n",
                received, batch, elapsed, rate, commitSamples);
            printPercentiles("consumer commit()", commitLatency, commitSamples);
        }
    }

    private static void printPercentiles(String label, long[] samples,
                                         int length) {
        if (length == 0) {
            System.out.println(label + ": no samples");
            return;
        }
        long[] sorted = Arrays.copyOf(samples, length);
        Arrays.sort(sorted);
        System.out.printf(
            "%s: n=%d p50=%.3fms p95=%.3fms p99=%.3fms%n",
            label, length,
            percentileMs(sorted, 50),
            percentileMs(sorted, 95),
            percentileMs(sorted, 99));
    }

    private static double percentileMs(long[] sorted, int percentile) {
        int index = (int) Math.ceil(sorted.length * percentile / 100.0) - 1;
        index = Math.max(0, Math.min(index, sorted.length - 1));
        return sorted[index] / 1_000_000.0;
    }
}
```

### 8.4. What the Code Measures and Does Not Measure

- `send()` latency inside a transaction is **not** durable journal write time per message; sends may be buffered client-side until commit.
- `commit()` latency measures batch completion time from the client's perspective, covering network, broker processing, and persistence/ACK per provider semantics.
- `send()` throughput in this code includes the final commit duration; payload MiB/s uses raw payload, not wire bytes or journal bytes.
- Consumer `drain` reads the full `BytesMessage` and commits in batches. `ackRate` is computed from consumer-received-and-committed messages, not raw `receive()` speed.
- `System.nanoTime()` is strictly for durations within the same JVM; never compare monotonic timestamps across machines.
- The code stores sample arrays on the heap, suitable for bounded lab `count` values. Longer benchmarks should use a bounded histogram (e.g., HdrHistogram/Micrometer) so measurement does not distort heap/GC.
- Each producer/consumer process uses one transacted `JMSContext`; for multiple workers, run multiple processes or extend the code with a separate Session per worker. Never share one `JMSContext` across threads.
- If `commit` throws due to network/failover, transaction outcome can be indeterminate; this lab benchmark has no business side effects. Real applications require stable `eventId`s and idempotency.

## 9. Running Workloads and Collecting Synchronized Metrics

### 9.1. Environment Preparation

Set `BROKER_USER`, `BROKER_PASSWORD`, and `BROKER_URL` for your lab broker. Ensure `lab.performance.messages` is empty before each new run or use a separate queue. Example broker URL:

```text
tcp://127.0.0.1:61616
```

Build the project:

```bash
mvn -q package
```

Build commands here are instructions for learners running the sample benchmark project; **this does not claim the sample project was built/tested inside the lesson repository**.

### 9.2. Run A — Persistent Producer-Only

```bash
mvn -q exec:java -Dexec.mainClass=example.messaging.JournalBench -Dexec.args="send 100000 1024 100 persistent"
```

Record producer throughput and payload MiB/s; `send()`/`commit()` p50/p95/p99; disk write IOPS/throughput/await; broker `messages.added` delta, queue persistent size, and disk store usage. No consumer is running so queue backlog grows; do not let the volume fill up.

### 9.3. Run B — Drain Persistent Queue

```bash
mvn -q exec:java -Dexec.mainClass=example.messaging.JournalBench -Dexec.args="drain 100000 100"
```

Record ACK/s, consumer commit p95/p99, disk reads/writes, CPU, and queue delivering/message counts. After draining, confirm the queue has 0 messages in the lab state with no competing consumers or scheduled messages.

### 9.4. Run C — Non-Persistent Control

Use an empty lab queue with the same payload/batch:

```bash
mvn -q exec:java -Dexec.mainClass=example.messaging.JournalBench -Dexec.args="send 100000 1024 100 nonpersistent"
```

The persistent vs. non-persistent delta reveals durability overhead for that workload. **Never report non-persistent results as equivalent durability performance.** State delivery mode, transactions, and queue state in the report.

### 9.5. Run D — Batch Sweep

Repeat the persistent workload with batches `1`, `10`, `100`, `500`, keeping count/payload/producer/volume fixed:

| Batch | msg/s | send p95 | commit p95 | commit p99 | disk await | CPU/msg | Notes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | — | — | — | — | — | — | One transaction per message |
| 10 | — | — | — | — | — | — | |
| 100 | — | — | — | — | — | — | |
| 500 | — | — | — | — | — | — | |

Larger batches can raise throughput by amortizing round trips/syncs across many messages, but larger transactions increase wait time, rollback scope, and redelivery windows. Choose batch size by **p99/SLO and recovery**, not peak msg/s.

### 9.6. Concurrent Broker, OS, and JVM Collection

```text
Broker:
  messages.added / messages.acknowledged
  message.count / delivering.message.count
  persistent.size / disk.store.usage

Operating system:
  iostat -xz 1
  pidstat -u -r -d -w -p BROKER_PID 1
  sar -n DEV,TCP,ETCP 1

JVM:
  GC unified logs
  jcmd PID GC.heap_info
  JFR recording
```

Synchronize timestamps across tools using the same clock/timezone; log start/end marks for each run. If the broker runs in a container, capture PID/metrics in the proper host/cgroup namespace and measure the underlying disk volume rather than just the container overlay filesystem.

## 10. Interpreting Results by Correlation

| Symptom | Likely Cause | Next Check |
| --- | --- | --- |
| Commit p99 climbs with `await` and `aqu-sz` | Journal disk latency / queue depth | Dedicated volume, sync strategy, journal type, storage QoS |
| Commit p99 climbs while disk stays steady, RTT/retransmits rise | Network round trip or packet loss | `ss -ti`, `sar -n TCP,ETCP`, client/broker network path |
| Broker CPU near 100%, disk/network have headroom | Routing/serialization/security/GC/lock contention | JFR CPU profile, `perf`, thread dumps |
| Low CPU, high disk `await` | Broker waiting on journal/paging I/O | `iostat`, queue depth, volume contention |
| Post-GC heap and GC pauses keep rising | Retained objects/leak or large in-memory backlog | JFR allocations, controlled heap histogram, queue memory/paging |
| Heap steady while RSS/container memory climbs | Direct buffers, Netty, thread stacks, page cache/native | NMT, Netty pool metrics, cgroup memory |
| High producer throughput while queue age climbs | Consumer ACK rate slower than enqueue | `messages.added` vs `messages.acknowledged`, consumer handler, prefetch |
| Larger batch boosts throughput yet hurts commit p99 | Transaction batching latency/throughput trade-off | Pick batch by SLO, not peak msg/s |
| Journal directory grows while device writes stay modest | Preallocation/pooling/compaction or wrong volume observed | `df`, `du`, file pool, and block-device counters |
| Disk/network/CPU all low yet sends block | Flow control/quotas/producer window or broker limits | Artemis address-full policy, Classic producer flow control, quotas/logs |

### 10.1. Example Calculation of CPU Cost/Message and Disk Amplification

A run processes 120,000 messages of 1 KiB payload over 30 seconds:

- Throughput: `120000 / 30 = 4000 messages/s`.
- Payload throughput: `120000 × 1024 / 30` ≈ **3.91 MiB/s**.
- Process CPU increased by 18 seconds: `18 / 120000` = **0.15 ms CPU/message**.
- Block device wrote 180 MiB: `180 / (120000 KiB)` ≈ **1.54 disk bytes written per payload byte**.

These numbers illustrate the calculation method only; disk amplification varies with metadata, ACKs, compaction, filesystem, and background load. Reports must state window, device, process, queue, delivery mode, and batch size.

## 11. Changes That Commonly Invalidate Benchmarks

1. **Disabling durability for speed:** results no longer represent persistent messaging. Keep production-matching sync semantics when comparing configs.
2. **Comparing async producer sends against sync sends:** `send()` latencies no longer mean the same thing. Document send mode and commit/ACK guarantees.
3. **Running disk benchmarks on the journal volume:** both workloads contend for I/O, distorting broker numbers.
4. **Running `du` and concluding the journal holds that many messages:** journal preallocation/pooling and compaction break that assumption.
5. **Looking only at total machine CPU:** one core/event loop can be 100% saturated while aggregate CPU looks low.
6. **Looking only at heap:** misses direct memory, Netty buffers, native AIO, and OS page cache.
7. **Reporting only average latency:** p99 tail latency can violate SLAs behind a clean average.
8. **Failing to drain queues between runs:** subsequent runs inherit stale backlog and disk state.
9. **Changing multiple variables at once:** makes it impossible to attribute differences to journal, batch, prefetch, or network.
10. **Load-testing on a broker shared with business traffic:** introduces noise and risks filling disk/queues.
11. **Disabling security/TLS for production-like benchmarks:** underreports true CPU/network cost and breaks the security model.
12. **Comparing persistent vs. non-persistent by msg/s alone:** must also compare commit p99, disk writes, queue durability, and failure guarantees.

## 12. Verification Exercises

### Exercise A — Is Journal Sync the Bottleneck?

A persistent producer reports `commit p99=80 ms`, disk `await` 60 ms, broker CPU 25%, RTT 2 ms. No consumer is running.

**Task:** State your primary hypothesis and the next three measurements to collect.

*Guidance:* Storage/journal sync is the prime suspect. Collect IOPS, `aqu-sz`, and write throughput on the exact volume; verify journal type, sync flags, and whether other processes contend for the disk.

### Exercise B — Batch 1 or Batch 100?

Batch 1 yields 1,000 msg/s with commit p99 = 4 ms; batch 100 yields 9,000 msg/s with commit p99 = 75 ms.

**Task:** Pick batch sizes for two different SLOs and identify large-transaction risks.

*Guidance:* When low latency matters, batch 1 or a small batch fits better; when throughput dominates and 75 ms fits the SLA, batch 100 is viable. Evaluate rollback/redelivery scope, in-flight memory, and recovery time.

### Exercise C — Low CPU Yet Low Throughput

Broker CPU 20%, disk `await` 3 ms, network RTT 90 ms, client and broker in different geographic regions.

**Task:** Why won't adding CPU help much? Which experiment separates network from broker limits?

*Guidance:* Round-trip/RTT overhead can limit small transactions. Run identical workloads over loopback vs. remote path, measure commit p95, retransmits, and socket RTT; run a controlled batch sweep.

### Exercise D — Heap Growth or Page Cache Growth?

Process RSS grew by 3 GiB while post-GC Java heap grew by only 100 MiB; host `Cached` grew by 2 GiB.

**Task:** Can you conclude there is a heap leak? What must you measure?

*Guidance:* Not yet. Check direct/native memory, Netty allocator, NMT (if enabled), and page cache/cgroup accounting; inspect GC live sets and JFR allocations.

### Exercise E — Artemis AIO No Faster Than NIO

Configured `journal-type=ASYNCIO`, but logs show fallback to NIO; `journal-max-io=500` remains in XML.

**Task:** Why is this benchmark not testing AIO? How should you fix the experiment?

*Guidance:* The host lacked Linux/`libaio`/filesystem prerequisites so the broker fell back. Inspect logs and install proper lab dependencies or run a proper NIO baseline; never leave `journal-max-io=500` for NIO.

### Exercise F — Classic KahaDB Periodic Sync

KahaDB switches `journalDiskSyncStrategy` from `always` to `periodic` and throughput doubles. During a power outage, the last several messages vanish after restart.

**Task:** Why is this outcome unsurprising? What must the report disclose?

*Guidance:* Periodic sync leaves recent writes unflushed; throughput rose by skipping syncs. Document strategy, interval, delivery mode, transaction semantics, and accepted RPO; never claim equivalent durability.

### Exercise G — Disk Amplification

Total payload 500 MiB, journal volume wrote 1.4 GiB during the measurement window, consumers ACKed all messages.

**Task:** Compute the write/payload ratio and explain why the full 1.4 GiB cannot be attributed to message bodies alone.

*Guidance:* ~2.8x. Includes journal records, metadata, transactions, ACKs, indexes, compaction, and writeback; isolate background load and use device deltas to estimate cleanly.

### Exercise H — Writing a Benchmark Report

Compare Artemis NIO vs. ASYNCIO on the same device with persistent messages, batch 100, and 1 KiB payload. Capture throughput, commit p95/p99, IOPS, `await`, CPU/message, post-GC heap, and ACK/s.

**Task:** Write a conclusion covering bottlenecks, speedup, latency/durability trade-offs, and the recommended config.

*Guidance:* Conclude only after confirming actual journal type in logs, matching sync semantics, and equivalent workloads/baselines; pick the configuration meeting SLO/reliability, not just peak msg/s.

## 13. Performance Measurement Report Checklist

- [ ] Broker/client versions, JVM, OS/kernel, and hardware documented.
- [ ] Journal type/persistence adapter, sync strategy, and durability mode documented.
- [ ] Payload size, message rate, transaction batch, consumer count, and prefetch/window fixed.
- [ ] Warm-up, measurement window, repetition count, and queue baseline recorded.
- [ ] Throughput, payload MiB/s, and p50/p95/p99 send/commit/ACK latencies reported.
- [ ] Disk IOPS/throughput/await/queue depth collected on the exact backing volume.
- [ ] RTT, NIC throughput, retransmits/drops, and TLS mode recorded.
- [ ] Process CPU, system CPU, CPU/message, and context switches recorded.
- [ ] Post-GC heap, allocation rate, GC pauses, direct/native memory, and cgroup usage recorded.
- [ ] Broker metrics `messages.added`, `messages.acknowledged`, queue depth, delivering, and paging/store usage recorded.
- [ ] Errors, redeliveries, DLQ counts, and post-drain queue state documented.
- [ ] Reliability/SLO trade-offs and configuration selection rationale explained.

## 14. Official References

1. Apache ActiveMQ Artemis — [Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html): journal, batching, JMS, transport, heap, and anti-patterns.
2. Apache ActiveMQ Artemis — [Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): file journal, NIO/ASYNCIO/MAPPED, sync semantics, journal files, and JDBC store.
3. Apache ActiveMQ Artemis — [Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): Micrometer plugin, broker/queue/JVM metrics, and exporter integration.
4. Apache ActiveMQ Artemis — [Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): address memory limits, global max size, and address-full policies.
5. Apache ActiveMQ Artemis — [Configuring Transports](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): TCP send/receive buffers, bandwidth-delay product, and transport options.
6. Apache ActiveMQ Classic — [Performance Tuning](https://activemq.apache.org/components/classic/documentation/performance-tuning): persistent/async publishing, prefetch, optimized ACK, and file persistence.
7. Apache ActiveMQ Classic — [KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): journal files, `journalDiskSyncStrategy`, index, and preallocation.
8. Apache ActiveMQ Classic — [JMX](https://activemq.apache.org/components/classic/documentation/jmx): Broker/Destination MBeans and resource metrics.
9. Oracle — [Java 17 java command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): unified logging and GC log syntax.
10. Oracle — [Java 17 jcmd command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `JFR.start`, heap/native memory, and diagnostic commands.
11. Linux sysstat — [iostat manual](https://man7.org/linux/man-pages/man1/iostat.1.html), [pidstat manual](https://man7.org/linux/man-pages/man1/pidstat.1.html), [sar manual](https://man7.org/linux/man-pages/man1/sar.1.html): disk, process, and network measurements.

> **Remember:** Broker performance measurement is a **controlled end-to-end measurement**. Journal sync, disk latency, network RTT, CPU, heap, native memory, and GC interact continuously; you cannot draw conclusions from a single throughput figure. Hold durability and workload constant, collect p95/p99 alongside IOPS/await/retransmits/CPU/GC, and change only one variable at a time. A good configuration is one that meets SLAs with the **message guarantees and recoverability required by the business**, not the benchmark configuration with the highest `msg/s`.
