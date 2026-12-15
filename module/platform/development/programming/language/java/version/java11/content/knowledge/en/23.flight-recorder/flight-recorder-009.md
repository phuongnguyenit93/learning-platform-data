# Java Flight Recorder: Cost Limits, Sensitive Data, and Retention Time (Java 11+)

## 1. Lesson Objectives

**Java Flight Recorder (JFR)** is the JVM's diagnostic event recorder, providing information on CPU, threads, GC, I/O, allocations, and application-defined events. Since Java 11, the **`jdk.jfr`** module and JVM administration tools have allowed collecting, configuring, exporting, and reading JFR data with standard APIs that remain in use today.

Although JFR generally incurs lower overhead than many other continuous profiling tools, a well-run system must answer three independent questions:

1. **Cost:** which events are recorded, at what frequency, are stack traces captured, how does it affect CPU/GC/latency, and could it fill the disk?
2. **Sensitive data:** a `.jfr` file can contain method names, stack traces, file paths, hostnames, exception metadata, configuration info, or application data depending on the event. Who is allowed to view it, and do fields need minimizing/masking at event creation time?
3. **Retention time:** `maxAge`/`maxSize` cap data **inside the recording's disk repository**, but who deletes **dump files**, uploaded copies, and backups outside JFR?

**Core focus:** establish a safe and measurable JFR policy. Do not run every detailed event indefinitely; do not record customer data or credentials unnecessarily; and do not confuse repository retention with exported file retention.

This lesson covers current Java 11 API explanations, `jcmd` examples, a runnable Java 11 program, verified output, an operational checklist, and exercises.

## 2. Data Flow: From JVM to Repository and `.jfr` Files

```text
             JVM and custom events
                       |
                  Event payload
            (timestamp, thread, fields,
                 optional stack)
                       |
                  JFR buffers
                       |
            +----------+----------+
            |                     |
     recording.disk=true    recording.disk=false
            |                     |
       Disk repository         Memory buffers
          (chunks)           (bounded history)
            |
       maxAge / maxSize
       limits data
       kept in repo
            |
            +------------ dump(Path), JFR.dump
                                     |
                                     v
                             diagnosis.jfr
                                     |
                           +---------+---------+
                           |         |         |
                       download    upload    backup
                           |         |         |
                           +---------+---------+
                                     |
                          Retention & access
                          must be managed separately
```

Commonly confused layers:

| Layer | What Does JFR Manage? | What Does JFR **Not** Guarantee Automatically? |
| --- | --- | --- |
| In-memory buffers | Receives and processes events prior to output | Does not guarantee keeping all events if buffers cannot keep up |
| JFR disk repository | Stores recording chunks when `disk=true`; `maxAge`/`maxSize` can apply | Not a hard quota across total disk usage of all files on the machine |
| `.jfr` dump | Snapshot/export of currently retained data to a file | Does not auto-delete dump files when repository `maxAge` expires |
| Secondary storage | Files sent to analysts, object storage, tickets, backups | JFR does not control permissions or TTLs across all copies |

**Key takeaway:** `recording.setMaxAge(Duration.ofMinutes(30))` does not mean every `.jfr` file vanishes after 30 minutes. It is a policy for **repository data**, not system-wide data governance.

## 3. JFR Cost: Never Apply One Number to Every Application

JFR is designed to collect events at relatively low overhead, yet cost depends on workload and settings. An application emitting custom events hundreds of thousands of times per second with stack traces or large payloads can incur completely different overhead from an app recording only periodic sampled events.

### 3.1. Types of Costs to Measure

| Source | Impact | How to Reduce |
| --- | --- | --- |
| Creating events and timestamps | CPU, allocation | Limit unnecessary events and payloads |
| Stack traces | CPU, size, may expose method names | Enable stacks only when truly needed |
| Too-low duration event threshold | Many short events recorded | Set threshold based on the diagnostic question |
| Dense sampling/period | Higher CPU/metadata/disk usage | Widen sampling interval when appropriate |
| Event schemas with many `String` fields | Formatting/serialization and data sensitivity | Keep schemas minimal, use enum/bucket fields |
| Memory buffers | Memory usage and operational pressure | Pick suitable buffers, measure in practice |
| Disk chunks | Disk read/write, storage usage | `setMaxAge`, `setMaxSize`, monitor disk |
| Dumping/parsing/uploading files | I/O, CPU, network, multiple copies stored | Cap file size, dump frequency, and TTL |
| Deep analytical events | Can noticeably increase pauses or load per event | Enable briefly with a rollback plan |

There is no guarantee that **"JFR is always under X% CPU/latency"** for every JDK and workload. Pick an **observability budget** aligned with service SLOs, test beforehand, and monitor after rollout.

### 3.2. `default` and `profile` Serve Different Purposes

JFR generally supplies two built-in configurations:

- **`default`:** suitable starting point for lightweight or continuous capture, though you still must check event lists and measure overhead on your service.
- **`profile`:** collects finer-grained data for performance investigations; can increase CPU/I/O cost and expose more metadata, so prefer bounded durations and monitoring.

You can use `Configuration.getConfiguration("default")` in the Java API or `settings=default` with `jcmd`. Do not leave `profile` running 24/7 just because it collects more information.

### 3.3. Enable Only Events Needed to Answer the Question

Example Java configuration snippet:

```java
recording.enable("jdk.CPULoad")
         .withPeriod(Duration.ofSeconds(1));

recording.enable("jdk.FileWrite")
         .withThreshold(Duration.ofMillis(20))
         .withoutStackTrace();
```

This is an **illustrative snippet inside a method**, assuming an existing `Recording recording` and `java.time.Duration` import. `withPeriod` fits periodic events, whereas `withThreshold` applies to duration events supporting thresholds. Not every event accepts every setting with the same semantics.

When investigating blocking, a monitor event threshold helps cut noise: 20 ms behaves very differently from 1 ms under heavy contention. Any threshold adjustment should be verified against events/s, CPU, and file size.

### 3.4. `shouldCommit()` Avoids Building Unused Payloads

A custom JFR event might involve expensive payloads such as JSON, stack strings, queries, or complex mappings. Do not perform costly formatting only to discover the event will not be recorded.

```java
SafeWork event = new SafeWork();
event.begin();
doWork();
event.end();

if (event.shouldCommit()) {
    event.operationGroup = "catalog-read";
    event.latencyBucket = "10-50ms";
    event.outcome = "OK";
    event.commit();
}
```

This is an **illustrative snippet**, requiring definitions of `SafeWork` and `doWork()` in your app. It shows building non-sensitive, expensive payload fields **after** `shouldCommit()` whenever possible. Still, allocating the event, calling begin/end, and executing the real work consume resources; `shouldCommit()` **does not eliminate all overhead**. You can use `isEnabled()` to skip preparation work early when the event is disabled.

## 4. How to Measure Overhead Methodically

Compare the exact same application under production-like load with sufficient warm-up and multiple runs:

1. **Baseline:** no recording during the measurement phase, or a clearly defined control config.
2. **Light JFR:** `default` + essential events and repository bounds.
3. **Detail JFR:** `profile` or additional events over a short measurement window.

Metrics to observe:

- **CPU:** process CPU time and utilization at the same throughput.
- **Latency:** p50, p95, p99, especially tail latency.
- **Throughput:** requests/s, batch jobs/s, or completed tasks.
- **GC/allocation:** pauses, GC count, allocation rate, memory.
- **I/O:** disk writes/s, IOPS, dump write/read duration.
- **JFR event rate:** events/s, bytes/minute, repository growth rate, file sizes.
- **Stability:** timeout/error rate, back-pressure, and disk-full behavior.

Formula simply to express relative delta:

```text
relative_change_% = 100 * (observed_with_jfr - observed_baseline) / observed_baseline
```

For p99 latency and CPU, increases typically warrant evaluation. For throughput, drops indicate negative impact. **Never conclude JFR is safe for production from an unwarmed microbenchmark.**

A sound test plan compares identical loads across multiple runs with identical resources and JDK version, separating startup from steady state, and also checks `dump` moments since dumping can cause I/O bursts.

## 5. Where Does Sensitive Data in JFR Come From?

JFR events can contain class, package, method, and thread names, timestamps, stack traces, durations, byte counts, filenames, network endpoints, exception metadata, and JVM arguments/system properties depending on event type and template. With custom events, apps can add any JFR-supported field.

**Do not assume JFR automatically masks user data or secrets.** Even without raw request bodies, metadata can still expose:
- Paths containing usernames, tenants, or project names.
- Internal hosts/IPs, service endpoints, topology.
- Exception messages containing URLs/queries/customer identifiers.
- Thread names containing request/customer IDs.
- Custom event fields such as emails, session IDs, access tokens, cookies, phone numbers.
- Package/method names revealing internal business details not meant for broad sharing.

### 5.1. Data Minimization Starts at the Schema

| Generally Safer Fields When Appropriate | Fields to Avoid Recording Raw |
| --- | --- |
| Approved operation groups: `catalog-read`, `search` | `Authorization` headers, cookies, API keys |
| Outcome `OK`/`ERROR` | Passwords, refresh tokens, session tokens |
| Latency bucket `10-50ms` | Request/response bodies, credentials |
| Error code from a safe catalog | Verbatim `Throwable.getMessage()` |
| Result counts, aggregated data sizes | Emails, phone numbers, addresses, national IDs |
| Approved component name | Full URLs with sensitive query strings |
| Random, short-lived observation ID under dedicated policy | Long-lived customer IDs/tenant IDs unless required |

Prefer **not collecting** risky data at all rather than collecting everything and trying to redact afterward. Even seemingly benign fields can be joined with external datasets to identify users.

In particular, **unsalted hashes** of emails/IDs do not guarantee anonymity because they are vulnerable to dictionary attacks. When correlation by user or tenant is required, evaluate formal pseudonymization policies, key lifecycles, TTLs, and access controls instead of treating any hashed string as safe.

### 5.2. Stack Traces Are One Component, Not Complete Privacy

`recording.enable(MyEvent.class).withoutStackTrace()` or `@StackTrace(false)` **only adjusts stack traces for that specific event**. It does not:
- Strip `String` fields from the event.
- Turn off stack traces for all built-in JVM events.
- Change `.jfr` file permissions.
- Encrypt metadata or delete copies.
- Guarantee other events in the same recording lack sensitive data.

If stack traces are needed for investigation, limit capture time and viewer access; if not needed, disable them on high-frequency events to cut both overhead and exposure.

### 5.3. Avoid Recording Verbatim Exceptions

**Do not:**

```java
// Anti-example — do not add these fields to a JFR event:
// event.requestBody = rawBody;
// event.accessToken = bearerToken;
// event.errorText = exception.toString();
```

**Use categorized metadata instead:**

```java
event.operationGroup = "catalog-read";
event.outcome = "ERROR";
event.latencyBucket = "50-100ms";
```

These are illustrative snippets assuming an appropriate event schema is defined. To explain errors, use codes/categories from a reviewed catalog. Allow exception messages only after evaluating the risk of leaking PII, credentials, or proprietary business data.

## 6. Bounding Repository Retention Time and Size

`jdk.jfr.Recording` in Java 11 provides:

```java
recording.setToDisk(true);
recording.setMaxAge(Duration.ofMinutes(30));
recording.setMaxSize(128L * 1024 * 1024);
```

This is an illustrative snippet inside a method, assuming an active `recording` and `Duration` imported. Each setting enforces a different bound.

### 6.1. `setToDisk(true)` and `setToDisk(false)`

- **`true`:** JFR can write chunks to the **disk repository**, preserving a history window ready to dump on incidents.
- **`false`:** data stays bounded inside **memory buffers** without continuously writing recording data to the disk repository. History may be brief and old data can be overwritten.

**Do not interpret `disk=false` as "JFR will never create a file."** Explicit dumps and administrative tools can still create artifacts independently. `maxAge`/`maxSize` govern the disk repository and do not replace memory-buffer planning when disk is disabled.

### 6.2. `setMaxAge(Duration)`

`setMaxAge(Duration.ofMinutes(30))` limits the age of data retained by the recording **in the disk repository**; JFR discards older data via chunk management.

- `getMaxAge()` returns the active setting.
- `setMaxAge(null)` means no age limit at the recording level.
- Do not assume chunks are deleted to millisecond precision or that old bytes vanish immediately from physical storage.
- If an incident is noticed after data has already been evicted, there may no longer be enough data left to dump.

Repository age limits **do not apply to dump files already copied to other paths**.

### 6.3. `setMaxSize(long)`

`setMaxSize(128L * 1024 * 1024)` sets the retained repository data size in **bytes**, not event count.

- `getMaxSize()` returns the configured byte count.
- `setMaxSize(0)` means **unlimited** size for this parameter.
- `setMaxSize(-1)` is invalid and throws `IllegalArgumentException`.
- When exceeded, the JVM drops older **chunks** to make room for new data.
- Because retention works in chunks, do not treat `maxSize` as a **strict instantaneous quota** for the whole disk; multiple recordings, dumps, logs, and core/heap dumps can still fill the disk.
- With CLI/JVM options, `maxsize` must satisfy the configured maximum chunk size (`maxchunksize`).

When both `maxAge` and `maxSize` are unbounded, the repository can keep growing over time. Set both an **age limit** and a **size limit** for long-term capture, paired with OS-level filesystem/quota alerts.

### 6.4. `setDuration(Duration)` Is Not `setMaxAge(Duration)`

```java
recording.setDuration(Duration.ofMinutes(5));
```

**`duration`** answers "how long does the recording run?". **`maxAge`** answers "how far back in time does the repository retain?". **`maxSize`** answers "how many bytes of repository data are retained?". They are not interchangeable.

For example:
- Record for 5 minutes then auto-stop: `duration=5m`.
- Record continuously while keeping roughly the last 30 minutes: `maxAge=30m`.
- Cap repository data size: `maxSize=128m`.

Once dumped externally, a `.jfr` file can persist for days even if `duration=5m` or `maxAge=30m`.

### 6.5. `setDumpOnExit(false)` Is Not an Anti-Dump Policy

`setDumpOnExit(false)` prevents automatic dumping on JVM exit **for that configured recording**. It does not block authorized users from calling `recording.dump(path)` or `jcmd JFR.dump` while the JVM is running, nor does it revoke previously created files.

In environments requiring strict data restriction, govern who can access diagnostic interfaces and monitor exported files rather than relying on a single boolean.

## 7. Recording Lifecycle vs. File Lifecycle

| API | Meaning | Retention Notes |
| --- | --- | --- |
| `new Recording(Configuration...)` | Creates a recording with a JFR preset | Has not started capturing for this recording yet |
| `enable/disable` | Selects event types and settings | Enabling many/detailed events raises cost/privacy exposure |
| `start()` | Starts collecting data | Best configured before `start()` |
| `stop()` | Stops the recording | Does not delete files |
| `dump(Path)` | Writes retained data to a `.jfr` file | Output file needs its own permissions/TTL |
| `setDestination(Path)` | Sets dump destination on stop | Auto-closes recording upon successful export per API |
| `setDumpOnExit(boolean)` | Dump policy on JVM exit | Does not block manual dumps or external tools |
| `close()` | Releases resources/data attached to recording | Does not delete external files/copies outside repository |

**Separate these three states:**

```text
Recording RUNNING
       |
       v
Recording STOPPED
       |
       +---- dump(path) ----> standalone .jfr file
       |
       v
Recording CLOSED             .jfr file still exists
                                   |
                              separate TTL/cleanup
```

`Recording.dump(Path)` can also be called while the recording **has started and is still running**; `stop()` is not required beforehand. Factor in dump overhead and file size to avoid giant files or frequent dump bursts.

**`close()` does not securely wipe all copies.** If a file was uploaded to object storage or attached to a ticket, the Java Recording API has no control over those external copies.

## 8. Using `jcmd` for Bounded Capture on a Running JVM

First confirm you have operational permissions for the target Java process:

```bash
jcmd -l
jcmd <PID> help JFR.start
jcmd <PID> help JFR.dump
```

`<PID>` is only a placeholder; substitute the application's actual PID. `jcmd` runs in an environment with matching permissions, usually the same host/user per the JVM's attach mechanism.

### 8.1. Lightweight Continuous Capture Keeping a Recent Window

```bash
jcmd <PID> JFR.start name=ops-window settings=default disk=true maxage=30m maxsize=128m dumponexit=false
```

Meaning:
- `name` identifies the recording for check/dump/stop.
- `settings=default` is a common lighter-weight preset, still requiring measurement on real workloads.
- `disk=true` enables the disk repository.
- `maxage=30m` keeps only an appropriate history window in the repository.
- `maxsize=128m` caps repository data by size/chunks.
- `dumponexit=false` avoids auto-dumping this recording on JVM exit.

If continuous recording is intended, omit `duration`. On each JVM/JDK, run `jcmd <PID> help JFR.start` to check version-specific syntax and option limits. Do not attempt a `maxsize` smaller than the chunk size requirement.

### 8.2. Check, Dump, Stop

```bash
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=ops-window filename=/secure/jfr/ops-window.jfr
jcmd <PID> JFR.stop name=ops-window
```

`/secure/jfr` is an **illustrative Unix path**. On Windows, use appropriate path syntax/quoting and a directory with restricted permissions.

**Once `JFR.dump` creates a file**, its contents **are not deleted** when the recording evicts older data due to `maxage`, when `JFR.stop` runs, or when the JVM exits. Before uploading, treat the file as a classified artifact with a TTL.

### 8.3. Short-Term `profile` Capture

```bash
jcmd <PID> JFR.start name=incident-profile settings=profile disk=true duration=5m maxsize=128m dumponexit=false
```

This is a 5-minute profiling example to investigate a specific incident. Before and during capture, monitor CPU, p95/p99 latency, disk I/O, and JFR event rate. Afterward, stop/hand off the file only to the right team and clean it up per retention policy.

Never turn "record just in case" into unbounded retention of sensitive data.

## 9. Complete Java 11 Program: Minimal Event, Bounded Repository, Dump, and Read Back

The following self-contained example uses **`jdk.jfr`** and **`jdk.jfr.consumer.RecordingFile`** without Internet access. It:

1. Creates a recording from `Configuration.getConfiguration("default")`.
2. Sets `disk=true`, `maxAge=5 minutes`, `maxSize=32 MiB`, `duration=1 minute`, and `dumponexit=false`.
3. Defines a custom event with only three approved fields: `operationGroup`, `latencyBucket`, `outcome`.
4. Disables stack traces **specifically on the custom event** and sets a 1 ms threshold.
5. Emits three duration events long enough to exceed the threshold.
6. Stops, dumps to a file, reads events back via the streaming API, and validates schema and values.
7. Prints metrics and deletes the illustrative `.jfr` file.

**Important warning:** the program checks the schema of the **custom event** and its recorded fields; it does not perform a security audit of **every built-in event** in the file. Because `default` is used, the file may still contain other JVM events. `sensitiveFieldPresent=false` **does not prove the entire JFR file contains zero sensitive data**.

### 9.1. File `JfrRetentionPrivacyDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrRetentionPrivacyDemo {
    @Name("lesson.SafeWork")
    @Label("Safe work summary")
    @Category({"Application", "Operations"})
    @StackTrace(false)
    public static class SafeWork extends Event {
        @Label("Operation group")
        public String operationGroup;

        @Label("Latency bucket")
        public String latencyBucket;

        @Label("Outcome")
        public String outcome;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected trusted .jfr output path");
        }
        Path output = Path.of(args[0]);
        int recorded = 0;
        boolean sensitiveFieldPresent = false;

        try (Recording recording =
                new Recording(Configuration.getConfiguration("default"))) {
            recording.setName("bounded-safe-demo");
            recording.setToDisk(true);
            recording.setMaxAge(Duration.ofMinutes(5));
            recording.setMaxSize(32L * 1024 * 1024);
            recording.setDuration(Duration.ofMinutes(1));
            recording.setDumpOnExit(false);
            recording.enable(SafeWork.class)
                    .withThreshold(Duration.ofMillis(1))
                    .withoutStackTrace();

            System.out.println("toDisk=" + recording.isToDisk());
            System.out.println("maxAgeMinutes=" + recording.getMaxAge().toMinutes());
            System.out.println("maxSizeMiB=" + recording.getMaxSize() / (1024 * 1024));
            System.out.println("dumpOnExit=" + recording.getDumpOnExit());

            recording.start();
            for (int i = 0; i < 3; i++) {
                SafeWork event = new SafeWork();
                event.begin();
                Thread.sleep(12);
                event.end();
                if (event.shouldCommit()) {
                    event.operationGroup = "catalog-read";
                    event.latencyBucket = "10-50ms";
                    event.outcome = "OK";
                    event.commit();
                }
            }
            recording.stop();
            recording.dump(output);
        }

        try (RecordingFile rf = new RecordingFile(output)) {
            while (rf.hasMoreEvents()) {
                RecordedEvent event = rf.readEvent();
                if (!event.getEventType().getName().equals("lesson.SafeWork")) {
                    continue;
                }
                recorded++;
                Set<String> names = new HashSet<>();
                event.getEventType().getFields()
                        .forEach(f -> names.add(f.getName()));

                if (names.contains("password") || names.contains("accessToken")
                        || names.contains("customerId")
                        || names.contains("requestBody")) {
                    sensitiveFieldPresent = true;
                }

                if (!"catalog-read".equals(event.getString("operationGroup"))
                        || !"10-50ms".equals(event.getString("latencyBucket"))
                        || !"OK".equals(event.getString("outcome"))) {
                    throw new AssertionError("Unexpected event payload");
                }
            }
        }

        System.out.println("safeEvents=" + recorded);
        System.out.println("sensitiveFieldPresent=" + sensitiveFieldPresent);
        System.out.println("dumpCreated=" + (Files.size(output) > 0));

        Files.delete(output);
        System.out.println("demoDumpDeleted=" + !Files.exists(output));

        if (recorded != 3 || sensitiveFieldPresent) {
            throw new AssertionError("Missing or sensitive demo events");
        }
    }
}
```

### 9.2. Run Commands

Run **in a separate test directory** with a fresh target filename; do not point at an important file because the example deletes `demo.jfr` after verification:

```bash
javac -encoding UTF-8 --release 11 JfrRetentionPrivacyDemo.java
java JfrRetentionPrivacyDemo demo.jfr
```

**Output verified on JDK 24 when compiled with `--release 11`:**

```text
toDisk=true
maxAgeMinutes=5
maxSizeMiB=32
dumpOnExit=false
safeEvents=3
sensitiveFieldPresent=false
dumpCreated=true
demoDumpDeleted=true
```

### 9.3. Result Analysis

- `toDisk=true`: recording was configured to use the disk repository.
- `maxAgeMinutes=5` and `maxSizeMiB=32`: JFR accepted the configuration values; this brief test **does not prove** old chunk eviction when limits are actually hit.
- `dumpOnExit=false`: automatic JVM exit dump is disabled for this recording; the program calls `dump(output)` explicitly.
- `safeEvents=3`: three `lesson.SafeWork` events with matching payloads were recorded and read back. Other JVM events are not counted.
- `sensitiveFieldPresent=false`: the four field names `password`, `accessToken`, `customerId`, and `requestBody` do not appear in the inspected custom event schema. It is **not a safety proof for the entire file**.
- `dumpCreated=true`: the target file contains data.
- `demoDumpDeleted=true`: the code deletes the test dump file. `Files.delete` is not physical secure erasure on SSDs/disks and does not delete external copies/backups.

In production, paths should come from trusted configuration and enforce ownership, file existence checks, ACLs, and cleanup policies. The example is designed for **a fresh temporary file**, not arbitrary user-supplied paths to delete.

### 9.4. Why Read Events as a Stream?

`RecordingFile.readAllEvents(path)` is handy for a small file, yet keeps the entire event list in memory. For large files, prefer:

```java
try (RecordingFile rf = new RecordingFile(path)) {
    while (rf.hasMoreEvents()) {
        RecordedEvent event = rf.readEvent();
        // Only classify/count and retain approved fields.
    }
}
```

This is an illustrative snippet requiring `Path path` and imports for `RecordingFile` and `RecordedEvent`. Java 11 documentation advises reading **recordings only from trusted sources**. Never feed untrusted files into a production parser without size limits and validation workflows.

## 10. Retaining Data Outside the Repository: TTLs and Copies

As soon as a file is dumped, external storage needs **its own policy**:

| Storage Location | What Must Be Configured |
| --- | --- |
| JFR repository | `maxAge`, `maxSize`, monitoring, disk quota |
| Local dump directory | Retention TTL, file count/size caps, ACLs, audited cleanup |
| Analyst laptop | Temporary storage policy, encryption, delete on finish, disable uncontrolled cloud sync |
| Ticket/incident system | Least-privilege access, attachment TTL, access logs |
| Object storage | Private bucket, encryption-at-rest, lifecycle/TTL, versioning control |
| Backups/snapshots | Backup retention and expiration handling when data ages out |
| External teams | Purpose agreement, allowed scope, expiration date, and data deletion procedure |

**Never bulk-delete all `*.jfr` files on a machine without clear ownership.** Good cleanup relies on dedicated directories, creator/incident metadata, explicit TTLs, and authorized exception handling.

### 10.1. Retention Is Not Secure Deletion

JFR evicting old chunks or calling `Files.delete(path)` does not prove all data was purged from SSDs, filesystem snapshots, backups, or recipients. If regulatory or organizational data deletion is required, apply retention and destruction **at the actual storage layer** with confirmation logs and backup handling.

### 10.2. What Happens When Data Ages Out?

If a continuous recording retains the most recent 30 minutes and an error is noticed hours later, earlier data will already have been evicted from the repository. Thus you must balance **history depth** against **resource cost and sensitive data exposure**. You can cut unnecessary events, lengthen the window within budget, or use aggregated telemetry for early detection—never simply set unlimited `maxsize=0`.

### 10.3. Disk Full Even With `maxSize` Set?

Possible causes:
- Multiple recordings sharing the same JVM or repository.
- Chunk granularity and repository management.
- Multiple standalone dump files created repeatedly.
- Heap dumps, logs, backups, or other files on the same volume.
- Missing OS-level quotas/alerts.

Measure **actual total usage** per directory and filesystem rather than reading `recording.getMaxSize()` and assuming the disk is safe.

## 11. Access Permissions and Sharing `.jfr` Files

JFR is a powerful diagnostic tool, carrying data-exposure risks if permissions are too broad. Sound controls include:

- Grant `jcmd`, JFR APIs, management endpoints, or remote process tools only to authorized accounts/roles.
- Restrict read access to repository and dump directories. Never place `.jfr` files in a public webroot or public bucket.
- Use **encryption at rest** for volumes/storage and transfer files over protected channels; the `.jfr` format itself **is not a security encryption mechanism**.
- Store files only in approved locations; never attach them to public tickets or chats.
- Avoid putting emails, customer IDs, tokens, or sensitive queries in filenames.
- Audit who starts recordings, who dumps, who downloads/views, and who deletes files.
- Set explicit deletion deadlines, accounting for copies, object versions, and backups.
- Never let end users arbitrarily control backend JFR parameters or dump paths.

**Lowering retention afterward does not undo an exposure that already happened.** If credentials are discovered inside a shared recording, track down and restrict all copies, follow incident response procedures, and rotate/revoke affected secrets.

## 12. Practical Deployment Scenarios

### 12.1. 24/7 Service Wanting the Last 30 Minutes for Investigation

Starting configuration:
- `settings=default` with only truly needed built-in/custom events.
- `disk=true`, `maxage=30m`, `maxsize=128m` or benchmark-derived values.
- Dump only on incidents/anomalies into a restricted directory.
- Cap dump file count and TTL per file, with clear ownership and audit logging.
- Alert on CPU, p99 latency, disk I/O, free disk space, and event rate.

Under very high throughput, a 30-minute window may require higher capacity or lower event density. Prioritize diagnostically useful data over capturing everything.

### 12.2. 5-Minute Allocation / Lock Contention Analysis

- Enable `profile`/detailed events only for a **controlled window**, never indefinitely.
- Lower thresholds on targeted events after reviewing overhead.
- Record baseline p95/p99 and throughput; roll back if exceeding budget.
- Dump to a secure location; share only with authorized responders.
- Afterward, stop detailed capture and clean up files per policy.

### 12.3. Discovering Customer Data in a Custom Event

- Stop the risky event and fix the schema to **stop emitting** sensitive data.
- Audit existing recordings and dump files, including external copies.
- Restrict download/view access and notify data-security teams per process.
- If credentials were present, assess revocation/rotation.
- Add schema tests/reviews to prevent regressions.

Do not treat `withoutStackTrace()` or shortening `maxAge` to 5 minutes as adequate if the payload already logs raw tokens.

## 13. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| "JFR always has zero overhead." | Still creates events, buffers, processes, and writes | Measure CPU, p95/p99, throughput, GC, and I/O |
| "Running `profile` continuously gives better visibility." | Raises load and sensitive data exposure | Run `profile` only in targeted diagnostic windows |
| "Smaller thresholds are always better." | Can flood event volume | Base thresholds on need and load tests |
| "Disabling stack traces means no PII." | Payloads/hosts/paths/other events still hold data | Audit event schemas and files |
| "Hashed IDs are always anonymous." | Can be guessed or dictionary-reversed | Omit IDs if unneeded; govern pseudonymization properly |
| "`maxAge` auto-deletes dump files." | It governs repository retention | Enforce TTL/cleanup at every export location |
| "`maxSize` is a host-wide hard disk quota." | Chunks, multiple recordings, dumps/logs sit outside it | Set filesystem quotas and monitoring |
| "`duration` and `maxAge` are the same." | One bounds runtime; the other bounds history depth | Configure both for their distinct purposes |
| "`disk=false` prevents any `.jfr` files from existing." | Dumps/copies can still occur | Govern permissions, destinations, and retention |
| "`dumponexit=false` blocks everyone from dumping." | It only disables auto-dump-on-exit for that recording | Enforce access control on diagnostic tools |
| "`stop()`/`close()` deletes exported files." | The API does not track external copies | Track and clean up artifacts everywhere |
| "`sensitiveFieldPresent=false` in the demo proves the whole file is secret-free." | It only checks specific custom event field names | Audit all event types/values per policy |
| "Any JFR file sent by anyone is safe to parse." | Files can be untrusted or gigantic | Parse only trusted sources with resource limits |
| "`readAllEvents` is always better." | Can spike memory on large files | Stream events with `RecordingFile` |
| "Retention expiry means secure erasure." | Snapshots/backups may still remain | Enforce storage-layer policies and verified cleanup |

## 14. Checklist Before, During, and After Capture

**Before starting**
- [ ] Clear diagnostic goal, owner, and timeframe.
- [ ] Sensible `default`/`profile`, event types, periods, and thresholds.
- [ ] Reviewed custom event fields and potentially sensitive metadata.
- [ ] No unnecessary tokens/passwords/request bodies/emails/IDs.
- [ ] Selected `disk`, `maxAge`, `maxSize`, `duration` within budget.
- [ ] Repository and dump directories have ACLs, encryption, and quotas/alerts.
- [ ] TTL, owner, backup handling, and external cleanup defined.
- [ ] Defined how to measure p95/p99, CPU, GC, and I/O against baseline.

**While recording**
- [ ] Monitor event rate, disk growth, latency, and CPU.
- [ ] Do not casually turn on every event with stack traces.
- [ ] Verify status with `JFR.check` or Recording API state.
- [ ] Restrict dump permissions and classify output locations.
- [ ] Have a stop trigger ready if overhead exceeds thresholds.

**After analysis**
- [ ] Stop or revert to baseline configuration.
- [ ] Share files only with authorized personnel who need access.
- [ ] Delete local dumps, copies, and external versions per retention.
- [ ] Log audit records for dump and cleanup actions.
- [ ] Capture lessons learned on cost, schemas, and data quality.

## 15. Self-Check Exercises and Answers

**Question 1.** Does `setMaxAge(Duration.ofMinutes(30))` automatically delete an `incident.jfr` uploaded to cloud storage?

**Answer:** No. That only bounds **data inside the recording's disk repository**. Object storage requires its own lifecycle/TTL policy.

**Question 2.** Does `setMaxSize(0)` mean zero events are collected?

**Answer:** No. `0` means no size cap is set on the repository for that option.

**Question 3.** How does `duration=5m` differ from `maxAge=5m`?

**Answer:** `duration` limits **recording runtime**; `maxAge` limits **the history window retained in the repository**.

**Question 4.** Why can a JFR file be sensitive even without a `password` field?

**Answer:** It can hold paths, hosts, stack traces, exception messages, thread names, and other metadata identifying systems or users.

**Question 5.** Does `@StackTrace(false)` remove all sensitive information?

**Answer:** No. It only disables stack trace capture for the annotated event.

**Question 6.** Why is `shouldCommit()` useful?

**Answer:** It avoids computing expensive payload fields when the event won't be recorded, though it does not eliminate event allocation or business work overhead.

**Question 7.** Should `profile` run indefinitely to catch every unusual error?

**Answer:** Not by default. Weigh cost and privacy, use bounded recording times, protect SLOs, and enable only truly needed events.

**Question 8.** Why doesn't a 128 MiB limit guarantee total JFR disk usage stays strictly under 128 MiB?

**Answer:** Because of chunk granularity, multiple recordings, disk repository layout, dump files, and other resources; filesystem-level monitoring/quotas are required.

**Question 9.** After `recording.close()`, is the `demo.jfr` created by `recording.dump` deleted?

**Answer:** Not automatically. The demo code calls `Files.delete` explicitly.

**Question 10.** With `disk=false`, is 24 hours of data guaranteed to stay available?

**Answer:** No guarantee; history is limited by memory buffers. Choose the mode fitting the investigation requirements.

**Question 11.** Why doesn't `sensitiveFieldPresent=false` in the demo prove the entire recording is clean?

**Answer:** Because the check inspects only specific **custom event field names**, not all built-in events or other metadata values.

**Question 12.** Which metrics must be measured to determine overhead?

**Answer:** CPU, p95/p99 latency, throughput, allocation/GC, I/O, event rate, and disk usage under an equivalent workload.

**Question 13.** How should you respond if a dump contains an access token?

**Answer:** Restrict permissions and copies, follow security incident procedures, evaluate rotating/revoking the token, and fix the event schema to stop collecting it.

**Question 14.** Is `RecordingFile.readAllEvents` suitable for very large files?

**Answer:** Avoid it by default because it keeps all events in memory; stream sequentially with `hasMoreEvents()/readEvent()`.

**Question 15.** Which is better: storing raw user IDs and hashing later, or storing only an anonymous operation group?

**Answer:** When identity is unneeded, store only the anonymous operation group. Minimizing data at the source lowers risk the most.

**Question 16.** Does `dumponexit=false` guarantee nobody can export a JFR file?

**Answer:** No. Anyone permitted to run `JFR.dump` or `Recording.dump(Path)` can still export; enforce operational permissions.

## 16. Summary and Official Documentation

- JFR is a Java 11+ diagnostic tool with typically low overhead, yet real cost depends on workload, event rate, sampling, thresholds, stack traces, and I/O. **Measure rather than guess.**
- **Data minimization:** keep credentials, PII, and raw bodies out of custom events; review built-in events and stack traces. `withoutStackTrace()` is not a file-wide redaction tool.
- **`setMaxAge`, `setMaxSize`, `setToDisk`** govern recording data in the repository; **`setDuration`** governs recording runtime.
- `dump(Path)` creates a standalone file. `stop()`, `close()`, and repository retention **do not manage external dumps, copies, or backups**.
- Every `.jfr` file needs ACLs, encryption, an owner, a TTL, auditing, and a deletion workflow matching its use.
- The tested Java 11 sample creates three minimal custom events, reads the file via `RecordingFile`, and deletes the test file. It does not prove every built-in event is non-sensitive or that repository bounds were hit during a short test.

Current official documentation:
- [Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html).
- [Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html).
- [Java SE 11 — Configuration](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html).
- [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [Java SE 11 — Package `jdk.jfr`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html).
- [Java SE 11 — `jcmd`](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html).
- [Java SE 11 — `java` launcher, JFR options](https://docs.oracle.com/en/java/javase/11/tools/java.html).
- [Java SE 11 — `FlightRecorderMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management.jfr/jdk/management/jfr/FlightRecorderMXBean.html).
- [JEP 328 — Flight Recorder](https://openjdk.org/jeps/328).
