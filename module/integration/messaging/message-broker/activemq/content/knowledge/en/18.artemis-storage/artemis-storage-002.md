# NIO, ASYNCIO journals, and runtime environment requirements

> **Chapter:** Artemis Storage  
> **Scope:** Apache ActiveMQ **Artemis 2.57.x** using the *file journal* for persistent message storage. This lesson focuses on the two I/O mechanisms **NIO** and **ASYNCIO**, requirements for Linux/`libaio`/filesystems/containers, how to configure them, detect fallbacks, and verify after restart. Do not confuse this with ActiveMQ Classic's KahaDB or Java/JMS connection protocols.

## 1. Questions to answer before choosing a journal type

In an Artemis broker, an application sending with `DeliveryMode.PERSISTENT` does not mean every byte is safe against every failure. You must know which mechanism the broker uses to write, at what milestone writes are confirmed, and whether the storage device actually honors data sync commands.

Separate three decisions:

1. **Journal backend:** `NIO` or `ASYNCIO` determines the I/O mechanism for writing journal files.
2. **Sync policy:** `journal-sync-transactional`, `journal-sync-non-transactional`, and `journal-datasync` determine the durability flush milestone; do not relax them solely for throughput.
3. **Runtime conditions:** kernel, native libraries, filesystem, volume mounts, write permissions, I/O quotas, and disk behavior determine whether the chosen mechanism actually runs and is reliable.

**Key point:** `<journal-type>ASYNCIO</journal-type>` is a **configuration intent**, not proof that the broker actually uses AIO. If the environment lacks prerequisites, Artemis can **fall back to NIO**. You must inspect the **startup logs**, not just read `broker.xml`.

## 2. What does the Artemis journal write and not write?

Artemis's file journal is an **append-only** structure: the broker appends records for message additions, updates, acknowledgments/deletions, and transaction boundaries. Files are pre-allocated at a fixed size; old records that are no longer live can be reclaimed or compacted to reuse space.

```text
Producer/JMS                                 Artemis broker
       |                                          |
       | send PERSISTENT / commit                 |
       v                                          v
  ┌──────────────┐    append transaction     ┌───────────────┐
  │ Protocol/    │ ────────────────────────▶ │ Message       │
  │ session      │                           │ journal       │
  └──────────────┘                           └──────┬────────┘
                                                  │
                                  ┌───────────────┴───────────────┐
                                  ▼                               ▼
                             NIO writer                     ASYNCIO writer
                             Java NIO                       Linux libaio
                                  │                               │
                                  └───────── disk/volume ─────────┘
```

The file journal **does not represent all Artemis data**:

| Default region (relative to broker instance) | Typical data | Impact when evaluating NIO/ASYNCIO |
|---|---|---|
| `data/journal` | Message records, ACKs, transactions, duplicate-ID cache | **Primary focus** of `journal-type` |
| `data/bindings` | Address/queue metadata, bindings | Separate journal; must be preserved alongside broker data on backup/restore |
| `data/paging` | Page files when an address enters paging | Paging I/O has its own mechanisms and bottlenecks; does not automatically speed up proportionally with AIO |
| `data/largemessages` or corresponding large-message dir | Bodies of large messages | Needs separate benchmarking; not stored wholly inside the message journal |

Besides the file journal, there is also a **JDBC store** as an alternative persistence option; if using JDBC, changing `journal-type` **does not** turn JDBC into NIO/ASYNCIO. This lesson assumes the default file-journal configuration with `persistence-enabled=true`.

## 3. NIO and ASYNCIO: same goal, different write completion paths

| Criterion | `NIO` | `ASYNCIO` |
|---|---|---|
| Mechanism | Java NIO accessing the filesystem, using sync when durability is requested | Native wrapper calling **Linux asynchronous I/O (`libaio`)**, receiving completions when I/O finishes |
| Platform dependency | Runs on operating systems supported by Artemis/JVM | Requires **Linux** and compatible native libraries/dependencies |
| Outstanding I/O | `journal-max-io` should be **1** | Allows multiple pending write requests; subject to queue limits and kernel limits |
| Main advantage | Simple deployment, easy to reproduce, few native dependencies | Can increase throughput / lower I/O wait overhead when storage and workload suit it |
| Trade-off | Synchronous writes incur I/O latency; throughput may be lower under heavy load | Depends on `libaio`, filesystem/kernel support, native ABI, and host AIO limits |
| When unsupported | Operates via Java NIO | Artemis may **automatically fall back to NIO** |
| When to use | Cross-OS labs, native Windows/macOS, environments without `libaio`, safe fallback | Linux hosts/containers supporting AIO, suitable volumes, and actual measurements showing benefit |

**ASYNCIO does not mean "send without waiting for confirmation".** It describes the broker's internal I/O technique, distinct from JMS producer async send or `blockOnDurableSend` on the Core client. With proper sync policies, Artemis can still **wait for durable I/O completion** before confirming a send/commit.

### 3.1. What happens to a persistent message?

Example: a producer sends a persistent message **outside a transaction**:

```text
Producer           Broker/Journaling               Storage
    | SEND                 |                          |
    | ------------------>  | append record            |
    |                      | ---- NIO/AIO write ----> |
    |                      |     sync/completion      |
    |                      | <----------------------- |
    | <---- confirmation -- |                          |
```

When `journal-sync-non-transactional=true` and provider/transport acknowledgment behavior is configured to wait for the broker, confirmation is tied to the journal sync rule. With transactions, the critical milestone shifts to `commit()` and `journal-sync-transactional=true`.

**Three important limitations:**

- `send()` returning **does not always** mean data has been synced, especially if the producer/Core client enables non-blocking sends or the transaction has not committed yet.
- `journal-type=ASYNCIO` cannot fix durability if the device/VM fakes flush success, the volume is lost, the journal is configured without sync, or data is deleted outside the broker.
- Process restart, broker crash, and **real power loss** are three different test scenarios. `kill -9` leaves the OS page cache intact; you cannot use it to prove data preservation on power loss.

## 4. Environment requirements for ASYNCIO

According to Artemis documentation, ASYNCIO uses **Linux native AIO** and requires Linux kernel 2.6+ along with `libaio`. It is not `io_uring`, and it is not enabled simply because Java is running on a modern JDK version.

### 4.1. Platform checklist

| Layer | What to verify | Common mistakes |
|---|---|---|
| Operating system | Broker **actually runs on a Linux kernel**; not just a dev machine on Windows/macOS | Running Artemis natively on Windows with `ASYNCIO` configured; ends up using NIO |
| Libraries | Runtime/container has `libaio` and a native library compatible with the Artemis/JVM/CPU architecture | Installing `libaio` on the host only, **not** inside the container image |
| Architecture and ABI | CPU architecture, distro, libc/native ABI match the image and library | Slim/Alpine images differing from tested base images |
| Filesystem | Volume/data path uses a filesystem supporting AIO; docs list ext2/ext3/ext4/JFS/XFS/NFSv4 | Incompatible overlay, network filesystem, or mount options; I/O fails to meet expectations |
| Permissions & capacity | Broker UID is permitted to create/write and lock files; sufficient space and inodes | Root-owned volume mounts, read-only mounts, exhausted quotas |
| Kernel AIO resources | `fs.aio-max-nr`, `fs.aio-nr`, total outstanding I/O across **all processes** | Multiple brokers/apps sharing kernel quota, preventing AIO from acquiring enough request slots |
| Device & durability | SSD/NVMe/SAN, `fdatasync` behavior, write cache, real IOPS/latency | High storage latency, volatile cache on power loss, ephemeral volumes losing data on pod recreate |

The filesystem list above reflects the scope published in Artemis documentation, **not a blanket guarantee that every NFSv4/CSI/SAN setup is suitable**. Network storage and container overlay filesystems must be tested directly on the exact deployment volume; verify both file-locking stability and durable write semantics.

### 4.2. *Read-only* inspection commands on Linux/containers

Run **inside the environment actually running the broker** (if containerized, use a shell inside the container to check libraries and user; for kernel/volume, also inspect on the host):

```bash
# Linux kernel and architecture.
uname -srm

# Kernel maximum / currently used AIO requests.
cat /proc/sys/fs/aio-max-nr
cat /proc/sys/fs/aio-nr

# Debian/Ubuntu/RHEL with ldconfig: does the loader see the native library?
ldconfig -p 2>/dev/null | grep -E 'libaio\.so' || true

# Exact configured journal path, for example:
JOURNAL_DIR=/var/lib/artemis-instance/data/journal
df -hT "$JOURNAL_DIR"
findmnt -T "$JOURNAL_DIR" -o TARGET,SOURCE,FSTYPE,OPTIONS

# Run as the exact broker UID, do not rely on root results.
id
test -w "$JOURNAL_DIR" && echo "journal writable" || echo "not writable"
```

On some minimal images, `ldconfig` or `findmnt` may **not exist**; in that case use equivalent host tools and check installed packages in the image. `ldconfig` only shows that the loader finds the library, **not** that the native journal initializes successfully. The broker remains the final source of truth.

**Install packages in the right place:** on Debian/Ubuntu distros, the runtime package may be `libaio1` or another name depending on release; on RHEL/Fedora it is typically `libaio`. Do not hardcode one distro's package name into another's Dockerfile. In containers, **build the image** with the appropriate library and pin the image version; installing directly into a running container will be lost upon recreation.

### 4.3. Kernel quota and concurrency

`journal-max-io` limits the number of write requests Artemis queues/submits to the I/O subsystem; for ASYNCIO it must fit within the Linux `/proc/sys/fs/aio-max-nr` quota **and the needs of other processes**.

For example, on a machine with `aio-max-nr=65536`, three brokers configured with `journal-max-io=500` each: 1500 is only the **theoretical journal total**; actual quota is also consumed by other subsystems, other processes, and how Artemis manages queues. **Do not** arbitrarily raise kernel limits or set `journal-max-io=65536` per broker; test and tune based on I/O statistics, broker count, and OS administrative policies.

Artemis 2.57 reference documentation has sections for `journal-max-io` that publish different AIO default values. To avoid relying on default interpretations across releases/docs, in this lab we explicitly set **AIO to `500`** and **NIO to `1`**, then verify via logs and benchmarks. Do not copy example tuning into production without testing.

### 4.4. Docker, Kubernetes, and virtual machines

- A Linux container **shares the host/VM Linux kernel** but has its own **filesystem and libraries inside the image**. Having `libaio` installed on the host does not mean the container can load it.
- Docker Desktop on Windows/macOS uses a Linux VM for Linux containers; ASYNCIO **can work** if the image, VM kernel, and volume all support it. Do not decide based solely on the laptop's OS.
- Volume mounts must **persist data across recreates**. A `data/journal` path pointing to a container's writable layer will vanish if the container is deleted, even if the journal writes synchronously.
- Kubernetes PVC/CSI drivers vary in sync semantics and IOPS; benchmark on the exact storage class, with matching requests/limits, `fsGroup`/UID, replica count, and topology. `emptyDir` is **ephemeral per pod**.
- When using shared-store HA, adhere to Artemis's locking/ownership mechanisms; never let two independent brokers write to the same journal. Switching between NIO and ASYNCIO does not turn a volume into a distributed transactional store.

## 5. Configuring `broker.xml`: two verifiable options

The fragments below are **only elements directly inside `<core>`** of `etc/broker.xml`. Edit the corresponding elements in your existing broker file; **do not** insert a second `<core>` or duplicate journal elements. Changing the journal type should be done in a maintenance window when the broker is stopped and data is backed up consistently.

### 5.1. Option A: Linux + native libaio (ASYNCIO)

```xml
<!-- Edit existing elements inside <core>. -->
<persistence-enabled>true</persistence-enabled>
<journal-type>ASYNCIO</journal-type>
<journal-directory>data/journal</journal-directory>
<journal-file-size>10485760</journal-file-size>
<journal-min-files>4</journal-min-files>
<journal-max-io>500</journal-max-io>
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
<journal-datasync>true</journal-datasync>
```

Purpose:

- `journal-type=ASYNCIO` instructs Artemis to attempt using Linux AIO.
- `journal-file-size=10485760` sets each journal file's size to **10 MiB**, not a total journal capacity limit.
- `journal-min-files=4` pre-creates at least four files to reduce runtime expansion overhead; this is a **lab** value, not a recommendation for every broker.
- `journal-max-io=500` caps outstanding AIO requests and must match device and kernel capacity.
- All three sync/datasync flags are kept **true** to preserve durability policy.

If the broker logs "Using NIO Journal", the ASYNCIO configuration **did not take effect as intended**. Trace the kernel, `libaio`, native library, filesystem, and startup warnings; do not arbitrarily disable sync flags just for speed.

### 5.2. Option B: broadly compatible NIO

```xml
<!-- Replaces Option A values; do not enable both in parallel. -->
<persistence-enabled>true</persistence-enabled>
<journal-type>NIO</journal-type>
<journal-directory>data/journal</journal-directory>
<journal-file-size>10485760</journal-file-size>
<journal-min-files>4</journal-min-files>
<journal-max-io>1</journal-max-io>
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
<journal-datasync>true</journal-datasync>
```

For NIO, **`journal-max-io=1` is the value required by documentation**; do not keep ASYNCIO's `500` with NIO and assume 500 async operations are happening. For correctness, NIO still supports durable transactions. The primary differences lie in the I/O path and performance characteristics.

### 5.3. Tuning knobs you should not change randomly

| Property | Unit / effect | Risk when misconfigured |
|---|---|---|
| `journal-buffer-timeout` | **Nanoseconds**, timeout to flush buffer when not full | Too large increases acknowledgment latency; `0` disables buffering |
| `journal-buffer-size` | Size of timed buffer | Increases memory/buffering without benefiting the workload |
| `journal-file-size` | **Bytes** per journal file | Too small causes frequent rotation/compaction; too large increases preallocation and disk usage |
| `journal-min-files` | Number of pre-created files | Creating many large files consumes startup/preallocation space; too few increases runtime allocations under peak load |
| `journal-max-io` | Max pending I/O requests | NIO must be 1; AIO too high can hit OS limits or increase latency |
| `journal-sync-transactional` | Waits for flush on transactions (commit/prepare/rollback) | Disabling can reduce durability across crashes/power loss |
| `journal-sync-non-transactional` | Waits for flush on non-transacted sends/ACKs | Disabling can turn confirmed sends into lost data on failure |
| `journal-datasync` | Uses durable sync mechanism for journal writes, especially NIO/MAPPED | `false` weakens guarantees on power loss |

Per Artemis documentation, reference standard buffer timeouts are around **3,333,333 ns for NIO** and **500,000 ns for ASYNCIO**. These are tuned by implementation; to change them, measure p99 send/commit latency as well as throughput before and after. You do not need to tweak timeouts to prove NIO/ASYNCIO works.

## 6. Verifying which journal is actually in use

**The most authoritative source is the broker startup log.** Artemis logs messages such as:

```text
AMQ221012: Using AIO Journal
AMQ221013: Using NIO Journal
```

These are **two mutually exclusive examples**, not logs from the same startup. Search in the logs of the **current process and current startup**:

```bash
# Adjust to the actual log path of your running instance/image.
grep -E 'AMQ221012|AMQ221013|Using (AIO|NIO) Journal' \
  /var/lib/artemis-instance/log/artemis.log
```

If logs go to container stdout, use the appropriate tool such as `docker logs` or `kubectl logs` and filter for the **exact startup timestamp**. An NIO fallback may be accompanied by native library warnings; check for `libaio` load errors, `UnsatisfiedLinkError`, I/O permission errors, or unsupported filesystem messages.

| Desired config | Startup log | Conclusion |
|---|---|---|
| `ASYNCIO` | `AMQ221012: Using AIO Journal` | AIO was selected at runtime |
| `ASYNCIO` | `AMQ221013: Using NIO Journal` | **Fallback**, investigate if AIO is a mandatory requirement |
| `NIO` | `AMQ221013: Using NIO Journal` | Matches NIO plan |
| `NIO` | No matching log entry found | Insufficient evidence; check the right log, process, and broker version |

**Warning:** reading `journal-type` from the file only shows **configuration**, whereas `AMQ221012`/`AMQ221013` confirms the **actual runtime implementation**. MBeans and client send/receive results also **do not** reliably distinguish the two implementations without runtime logs/config.

### Is a fallback a performance change or a durability change?

In a deployment where both sync flags remain true and storage honors sync commands, an AIO → NIO fallback **typically changes performance/latency rather than the transactional guarantee model**. However, fallback is not harmless to SLOs:

- Throughput may drop; producers may observe higher latency.
- The broker may hit paging/backpressure sooner under the same load.
- Set `journal-max-io=1` for NIO or let Artemis apply the implementation default when falling back; do not force AIO tuning onto NIO.
- An unexpected fallback may reflect **libraries/volumes differing from the tested environment**. Mark it degraded and resolve the root cause before finalizing production.

Do not compare based only on startup time. Measure under persistent send/ack/commit load matching your system.

## 7. Java/JMS: verifying data survives a broker restart

This is a persistence **smoke test**, not an NIO vs. ASYNCIO benchmark. It intentionally creates no consumer during sending so messages remain pending, then uses a `QueueBrowser` to inspect IDs **without acknowledging** after restart.

### 7.1. Initial conditions

On the **lab broker**, ensure the durable queue is created. For example, add the following inside `<addresses>` in `broker.xml`:

```xml
<address name="lab.journal.survival">
  <anycast>
    <queue name="lab.journal.survival"/>
  </anycast>
</address>
```

Use only one broker, one fresh queue, and no other consumers. The broker must have `persistence-enabled=true` and the journal directory on a **persistent volume**. `JMSContext.createQueue` only creates a client-side handle; it does not by itself guarantee the broker queue exists and is durable.

**Maven dependency (Java 17, Artemis Jakarta Core):**

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
  </dependency>
</dependencies>
<properties>
  <maven.compiler.release>17</maven.compiler.release>
</properties>
```

In a real `pom.xml`, `<properties>` must be placed at the **project level**, not inside `<dependencies>`. The snippet above provides fragments to insert into a valid existing Maven structure, **not a complete pom.xml**.

### 7.2. `JournalSurvivalProbe.java`

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Enumeration;

public final class JournalSurvivalProbe {
    private static final String QUEUE = "lab.journal.survival";

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 ||
                (!"send".equals(args[0]) && !"check".equals(args[0]))) {
            throw new IllegalArgumentException(
                "Usage: JournalSurvivalProbe send|check <runId>");
        }

        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");
        String url = System.getenv().getOrDefault(
            "BROKER_URL", "tcp://127.0.0.1:61616");
        String runId = args[1];

        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);
        try {
            if ("send".equals(args[0])) {
                try (JMSContext tx = factory.createContext(
                        user, password, JMSContext.SESSION_TRANSACTED)) {
                    Queue queue = tx.createQueue(QUEUE);
                    TextMessage message = tx.createTextMessage("DATA-" + runId);
                    message.setStringProperty("runId", runId);
                    tx.createProducer()
                      .setDeliveryMode(DeliveryMode.PERSISTENT)
                      .send(queue, message);

                    tx.commit();
                    System.out.println("COMMIT_CONFIRMED " + runId);
                }
            } else {
                try (JMSContext ctx = factory.createContext(user, password)) {
                    QueueBrowser browser = ctx.createBrowser(ctx.createQueue(QUEUE));
                    try {
                        Enumeration<?> entries = browser.getEnumeration();
                        boolean found = false;
                        while (entries.hasMoreElements()) {
                            Message m = (Message) entries.nextElement();
                            if (runId.equals(m.getStringProperty("runId"))) {
                                System.out.println("FOUND runId=" + runId
                                    + " messageId=" + m.getJMSMessageID());
                                found = true;
                            }
                        }
                        if (!found) {
                            throw new IllegalStateException(
                                "Message missing: " + runId);
                        }
                    } finally {
                        browser.close();
                    }
                }
            }
        } finally {
            factory.close();
        }
    }
}
```

**Why does this example test the right target?**

- `send` uses a transaction and calls `commit()` explicitly; the message is `PERSISTENT`. If `commit()` fails due to a network error, **do not** assume data was definitely lost: inspect the broker and retry with a stable event ID.
- `check` uses `QueueBrowser` and does not call `receive`/`acknowledge`, so the lab data stays in the queue. A browser is not a consistent snapshot on a system with concurrent consumers; this test is isolated to avoid interference.
- Before and after restart, use the **same broker instance/volume**. Accidentally initializing a new broker with a new data directory does not test the old journal's durability.

### 7.3. Execution procedure and evidence

1. Set `journal-type=NIO`, keep sync flags true, start the lab broker, and capture log `AMQ221013`.
2. Run `JournalSurvivalProbe send nio-001`; verify `COMMIT_CONFIRMED nio-001`.
3. Stop the broker **gracefully**, then restart it with the **same data and configuration**.
4. Run `JournalSurvivalProbe check nio-001`; verify `FOUND` and the message ID.
5. On a **clean lab broker / independent volume**, switch to `ASYNCIO`, verify `libaio`/filesystem, start and capture log `AMQ221012`; repeat send → restart → check with `aio-001`.
6. Measure latency/throughput matching your real workload after both modes pass the smoke test. Do not compare results from two machines or volumes of different speeds and attribute the difference solely to journal type.

**Acceptance table:**

| Test case | NIO | ASYNCIO |
|---|---|---|
| Broker startup on volume with proper permissions | PASS when logging `AMQ221013` | PASS when logging `AMQ221012` |
| Persistent send + confirmed commit | `COMMIT_CONFIRMED` | `COMMIT_CONFIRMED` |
| Graceful restart without changing volume | `FOUND runId=...` | `FOUND runId=...` |
| Process kill then restart on lab broker | Message preserved if committed and storage intact | Message preserved if committed and storage intact |
| Power loss / device failure | **Not** proven by smoke test alone | **Not** proven by smoke test alone |

**Caution:** `kill -9` / `docker kill` is destructive fault injection on the process; use only in an **isolated, backed-up** environment, never on production brokers. Killing a process does not flush away the kernel page cache, so it cannot replace real power-loss durability testing.

## 8. Benchmarking properly without conflating NIO/ASYNCIO with message tuning

A benchmark must hold everything else equal:

- Same machine/VM, CPU/RAM/JDK, storage class, volume IOPS/latency, Artemis version, and broker configuration.
- Same message sizes (e.g., 1 KiB and 64 KiB), producer concurrency, ACK rate, transaction batch size, and queue/consumer counts.
- Same `PERSISTENT` mode and sync/datasync flags; if one side disables sync, the comparison is **no longer fair on durability**.
- Same warmed-up journal state and backlog/compaction state. Initial preallocation can skew measurements.

**Metrics to report:**

| Metric | Meaning |
|---|---|
| Producer publish throughput (msg/s) | Confirmed message ingestion rate under workload |
| p50/p95/p99 latency of `send` / `commit` | How long producers/consumers wait for durability |
| Disk write throughput, IOPS, fsync/datasync latency | Evidence of actual I/O bottlenecks |
| Broker CPU and iowait | Distinguishes processing cost from storage wait |
| Queue depth / paging / blocked producer count | Detects when the system falls behind load |
| Journal errors, AIO quota exhaustion, startup fallback | Detects incompatible or degraded environments |

**Do not assume ASYNCIO is always faster:** on fast SSDs with small batches, low load, or network volumes, gains may be minor or variable. Measure p99 latency, sustained load, and recoverability—not just peak throughput. If NIO meets the SLA and is simpler to operate, choosing NIO is a valid decision.

## 9. Typical incidents and diagnostic workflow

| Symptom | Likely cause | Proper check |
|---|---|---|
| Configured `ASYNCIO` but logs `Using NIO Journal` | Missing `libaio`/native library or unsupported filesystem | Runtime/container OS, loader, startup warnings, mount filesystem |
| Native `UnsatisfiedLinkError` in logs | Library mismatches CPU/ABI or missing load path | Image architecture, native libraries in container |
| `journal-max-io` too large, AIO submission errors | Exceeds `fs.aio-max-nr` / OS queue | `aio-nr`, `aio-max-nr`, and number of brokers on same host |
| Broker fails to start, permission error | Broker UID cannot write/lock data directory | `id`, `test -w`, volume ownership/mount options |
| NIO works but sync latency is very high | Storage/FS too slow or noisy neighbors | I/O latency, quota, queue length, journal buffer |
| Send succeeds but restart loses messages | Ephemeral volume, non-durable queue, non-persistent message, or relaxed sync | Check `persistence-enabled`, `DeliveryMode`, journal path/volume, sync flags |
| Journal healthy yet broker still pages slowly | Paging/large-message I/O is an independent bottleneck | Measure paging/large-messages directories and address settings |
| Two brokers collide on journal lock | Pointing to same path without proper shared-store HA | Check topology, node manager, storage ownership |

**Triage order:** identify the **exact broker/version and process** → inspect journal type log → check active `broker.xml` → verify kernel/library/filesystem/UID → compare sync settings → run persistence smoke test → benchmark. Never delete `data/journal` to work around a startup error; doing so can destroy unconsumed messages, transactions, and the duplicate-ID cache.

## 10. Selection and handoff checklist

- [ ] Confirmed file journal (not JDBC), message journal directory, and corresponding volume path.
- [ ] If selecting ASYNCIO: running on Linux, `libaio`/native dependencies present, supported filesystem, sufficient kernel AIO quota, verified from **inside the broker runtime**.
- [ ] Startup logs confirm **`AMQ221012` for ASYNCIO** or **`AMQ221013` for NIO**; if mismatched, flag as fallback/degraded.
- [ ] NIO uses `journal-max-io=1`; AIO uses an outstanding count suited to OS limits and measurements, not raised arbitrarily.
- [ ] Keep `journal-sync-transactional=true`, `journal-sync-non-transactional=true`, and `journal-datasync=true` when data must survive crashes/power loss.
- [ ] Durable queues, persistent messages, and committed sends/ACKs verified; test recovery on the same volume, not confusing restart with storage recreation.
- [ ] Benchmarked under identical conditions including throughput, p99, journal errors, and paging/compaction behavior.
- [ ] Backup/restore and safe broker shutdown procedures exist; never modify/delete journal files while the broker is running.

**Conclusion:** NIO and ASYNCIO are **two filesystem journal implementations**. NIO is the broadly compatible Java path; ASYNCIO uses Linux `libaio` to leverage asynchronous I/O when the environment genuinely supports it. Choosing ASYNCIO must be paired with verifying **runtime logs, libraries, filesystem, kernel quota, storage durability, and measured performance**; journal type selection **cannot substitute for** sync policies or backup/restore procedures.

## Official documentation

1. [Apache Artemis 2.57.0 — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): file journal, NIO/ASYNCIO/MAPPED, fallback, Linux `libaio`, filesystems, `journal-max-io`, and sync flags.
2. [Apache Artemis 2.57.0 — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): `journal-type`, `journal-sync-*`, `journal-datasync`, `journal-buffer-timeout` attributes, and defaults.
3. [Apache Artemis — Examples](https://artemis.apache.org/components/artemis/documentation/latest/examples.html): actual startup log `AMQ221012: Using AIO Journal`.
4. [Apache Artemis — Network Isolation](https://artemis.apache.org/components/artemis/documentation/latest/network-isolation.html): `AMQ221013: Using NIO Journal` log at startup.
5. [Apache Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): paging I/O as a separate mechanism from the message journal.
6. [Apache Artemis — Large Messages](https://artemis.apache.org/components/artemis/documentation/latest/large-messages.html): large message data stored outside the message journal.
