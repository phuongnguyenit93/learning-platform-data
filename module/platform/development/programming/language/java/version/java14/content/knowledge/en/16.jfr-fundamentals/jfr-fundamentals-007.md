# Collection Overhead and Potentially Sensitive Data in Java Flight Recorder (JFR)

## 1. Goal: Observing an Application Without Adding Unnecessary Risk

**Java Flight Recorder (JFR)** is a diagnostic event-recording mechanism for the JVM/JDK and Java applications: GC activity, CPU, threads, allocation, I/O, latency, stack traces, and application-defined custom events. Recordings are commonly exported to **`.jfr`** files for analysis via `jfr`, Java Mission Control (JMC), or the `jdk.jfr.consumer` API.

JFR is designed to **provide system observability with relatively low overhead**, especially with the `default` configuration. However, JFR is **neither completely free** nor **safe to share by default**. Two independent questions must be answered before enabling or exporting a recording:

1. **Operational overhead:** how much CPU, buffer memory, disk bandwidth, storage space, and processing time does recording extra events consume, and how might it affect application latency or pauses?
2. **Information security:** which events are collected, and do they include class/method names, file paths, network addresses, arguments, system properties, thread names, or sensitive data written by custom events? Who is permitted to read, extract, upload, forward, and retain those recordings?

**Do not assume "low overhead" = no measurement needed, or "debug support file" = contains no internal data.** Instead, pick minimal events, bound duration and size, verify access permissions, and measure on realistic workloads.

JFR and the `jdk.jfr` API are built into modern JDKs; this lesson uses **Java 17+** capabilities that remain valid on Java 21/25 and current releases, without relying on legacy licensing rules or outdated JFR syntax from earlier JDKs.

## 2. What Does JFR "Collection Overhead" Consist Of?

The JFR mechanism records **events**: data containing timestamps, event types, and corresponding fields. When an event is enabled, the JVM or application code may have to perform extra work to produce/record it. Common sources of overhead:

| Overhead category | Why it arises | Signals to monitor |
| --- | --- | --- |
| **CPU** | Checking event enabled/threshold status, capturing timestamps, writing data, sampling or capturing stack traces | Process CPU, throughput, p95/p99 latency |
| **Buffer memory** | Thread-local and global buffers for event recording | Memory consumption and overall resource pressure |
| **Disk I/O** | Flushing chunks and writing/dumping recordings | Disk write throughput, disk space consumption |
| **Storage size** | Event volume grows with high event rates or long-running recordings | `.jfr` file size, bytes/minute, event count |
| **Latency / pauses** | Certain deep measurements require extra JVM work; collecting paths to GC roots can cause pauses | Tail latency, GC pauses, dump duration |
| **Post-collection processing** | Parsing, JSON export, file transfer, report generation, storing multiple copies | Analysis tool CPU, storage, network |

**Total cost depends on workload and configuration**: event types, frequencies, thresholds, whether stack traces are enabled, thread count, concurrent recordings, duration, disk vs. memory storage, I/O speed, and OS/container limits.

Never claim that every application using JFR loses "exactly 1% CPU" or has "zero p99 impact." Percentage figures are meaningful only when measured under a **specific configuration, workload, and environment**.

### Low overall overhead does not mean every event is cheap

A very rare event, such as one reporting a GC cycle, can be far cheaper than a custom event committed by the application **on every request** with many string fields. Requesting stack traces on every high-frequency event, increasing stack depth, collecting extensive heap statistics, or enabling paths to GC roots can noticeably change the impact.

JFR also incurs overhead **inside the data-producing code itself**: if a developer computes heavy payloads or concatenates strings with sensitive content before checking whether the event will be recorded, that work still consumes CPU and allocates memory. Not all cost lives inside the JFR library.

## 3. `default` vs. `profile` Configurations: Differences in Collection Level

The JDK ships two common event configurations in `JAVA_HOME/lib/jfr`:

| Configuration | Purpose | Cost and selection |
| --- | --- | --- |
| `default.jfc` (`settings=default`) | Collects basic diagnostic events with low overhead | Reasonable starting point for continuous/long-running production observation |
| `profile.jfc` (`settings=profile`) | Collects more detailed profiling data over a bounded period | Can generate significantly more events and higher overhead; use short-term when needed |
| `custom.jfc` | Specifies event types, thresholds, stack traces, and periods tailored to the question | Effective when requirements are understood and tested; not automatically cheaper than `default` |

Configurations are **bundles of event settings**, not promises that "overhead = a fixed number." A `.jfc` file can tune:

- **`enabled`**: whether an event type is collected.
- **`threshold`**: for duration events, records only occurrences meeting the duration threshold.
- **`period`**: emission interval for periodic events (if supported by the event).
- **`stackTrace`**: whether to record stack traces for that event.
- **`cutoff`, `throttle`, and specific settings**: available only on supporting event types/JDKs; check actual metadata.

Do not assume **all events** support the same list of settings or behave identically. Consult `jfr metadata`, event documentation, and actual configuration to decide.

**Practical rule:** general latency/GC investigations can start with `default`; switch to `profile` or enable heavy events only when existing data cannot answer the question. Avoid leaving a high-detail configuration running indefinitely simply because someone was debugging.

## 4. Reducing Overhead Starting with Event Selection

### 4.1. Enable fewer events

Each event type provides a different perspective. If you only need GC pauses and overall CPU, there is no default reason to enable custom events logging every transaction, query parameter, or request body.

List **specific diagnostic questions** and pick the necessary event groups, rather than enabling everything and filtering later. Filtering **during analysis** only reduces displayed data; it does not undo collection overhead or remove data from the original file.

### 4.2. Use thresholds on duration events

For example, when investigating slow I/O operations, a sensible threshold cuts event volume compared to recording every short operation. However, a higher threshold also means **skipping operations below the threshold**; balance coverage against cost.

If events occur millions of times per second, raising thresholds on duration events or measuring only critical events reduces size and noise. Do not apply thresholds to instant or periodic events without verifying support.

### 4.3. Sampling and periods

Some events sample or run periodically. Higher frequency provides finer signal detail but increases overhead and recording size. Lower frequency cuts cost but can miss brief spikes.

Do not interpret sampling as recording **every exact method invocation**: it is sampled data and must be interpreted probabilistically according to sampling frequency.

### 4.4. Stack traces

Stack traces provide class/method context and call paths, which are invaluable for locating bottlenecks, yet they increase overhead and expose internal structure.

For a custom event merely counting requests per group, **stack traces are usually unnecessary**. You can disable them in event settings or use `@StackTrace(false)` as the default on the event declaration. Avoid capturing stack traces "just to have more data" if they do not serve the diagnostic question.

### 4.5. Avoid payload construction cost

Custom events should avoid gathering heavy data before checking whether a commit is needed. Practical pattern:

~~~java
MyEvent event = new MyEvent();

if (event.shouldCommit()) {
    event.count = count;
    event.commit();
}
~~~

This is an **illustrative fragment**, assuming `MyEvent extends jdk.jfr.Event` with a `count` field. It only helps when expensive data is computed **inside** the `shouldCommit()` branch; formatting sensitive strings or performing large allocations **before** the branch still wastes work and risks data exposure.

For duration events, the usual sequence is `begin()` → work → `end()` → `shouldCommit()` → `commit()`. If actual execution time is needed, do not replace it with an instant event holding a `count` and guess at duration.

## 5. Bounding Duration, Buffers, and Disk Space

JFR provides options controlling **recording lifecycle**. They help mitigate resource risks and narrow how long data is retained.

### 5.1. Starting a short recording with `jcmd`

On HotSpot JDK, after identifying the application's exact PID with `jcmd`, for example:

~~~bash
jcmd -l
jcmd 12345 JFR.start name=triage settings=default duration=60s filename=/secure/jfr/triage.jfr
~~~

Here `12345` is an **illustrative PID** that must be replaced with the real PID. The path `/secure/jfr/triage.jfr` exemplifies a restricted-permission directory on Unix; on Windows, use an appropriate path. **Never run these commands on production** without operational approval and appropriate access permissions.

- `settings=default` selects the lower-overhead template.
- `duration=60s` limits the run time.
- `filename=...` specifies the dump target; the operator must have write access and secure the resulting file.
- `JFR.start` can attach to a running JVM without a restart if diagnostic commands/attach are supported and authorized.

When deep profiling is necessary, use `settings=profile` over a **defined and monitored duration**:

~~~bash
jcmd 12345 JFR.start name=profile-brief settings=profile duration=60s filename=/secure/jfr/profile-brief.jfr
~~~

Do not simultaneously switch to `profile` and enable dozens of unrelated events, then blame JFR's overhead on a single setting.

### 5.2. Bounded continuous recording

A rolling recording example:

~~~bash
jcmd 12345 JFR.start name=rolling settings=default disk=true maxage=10m maxsize=64m
~~~

When you need to retrieve captured data:

~~~bash
jcmd 12345 JFR.dump name=rolling filename=/secure/jfr/incident.jfr
~~~

Stop when no longer needed:

~~~bash
jcmd 12345 JFR.stop name=rolling
~~~

**Understand the bounds accurately:**

- `maxage` limits the age of data **retained in the recording's disk repository**; `maxsize` limits the size of data **retained in that repository**. Both apply properly when `disk=true`.
- Bounds operate at the **chunk** level and depend on JVM conditions; they are not byte-exact hard caps at every single instant.
- `maxsize` must be compatible with minimum chunk size and JVM JFR settings. In the example, 64 MiB is an illustrative value to verify in your real environment.
- Setting 0 or omitting limits can mean **unbounded** depending on the option. Leaving both age and size unbounded can cause unintended data growth.
- `JFR.dump` produces an **exported file copy**; recording repository limits **do not automatically delete** dump files, uploaded copies, archive copies, logs, or backups.
- `disk=false` keeps data in memory buffers and changes history retention/readability; it is **not an "anonymization" setting** and does not eliminate data-governance requirements.

Monitor both JFR's **temporary repository filesystem** and exported `.jfr` files. Do not let the repository fill up the disk or cause unexpected data eviction because limits were left unconfigured.

## 6. How Sensitive Can Data Inside a Recording Be?

A `.jfr` file does not necessarily contain the payload of every request. Still, depending on **enabled event types, JVM/JDK, custom events, and the application**, it can expose significant information:

| Information group | Examples that may appear | Why caution is needed |
| --- | --- | --- |
| Class, method, package names, and stack traces | Call paths in application or library code | Reveals code structure, internal modules, and processing behavior |
| Thread metadata | Thread names/IDs, threads associated with events | Applications sometimes embed tenant IDs or request data into thread names |
| JVM/OS/process context | Version info, launch command, arguments, or JVM/system config when relevant events are enabled | May contain internal endpoints, sensitive configuration, or environment info |
| I/O metadata | File paths, host/address/port, and I/O duration/status when enabled | Exposes internal systems, user paths, and network topology |
| Custom event names/values | `customerId`, `requestUri`, `sql`, `errorText`, `authorizationHeader` if written by developers | Can contain PII, personal data, tokens, or access secrets |
| Allocation/profiling data | Allocated classes, call sites, frequencies | Can reveal business logic and activity patterns |
| Recording metadata | Timestamps, JVM/runtime, app name, or settings | Can reveal operational schedules and system characteristics |

**Do not assert that every JFR file always logs passwords, environment variables, or SQL queries.** Whether they appear depends on enabled events and what the application emits. Precisely because it is hard to know what a file contains without inspecting it, **treat unreviewed JFR files as potentially sensitive internal diagnostic data**.

Some event types may carry only metadata (such as address/port or class names) rather than network packet payloads. Even so, that metadata can still be sensitive in internal architectures or enterprise data-protection regimes.

### Special risks from thread names, SQL, and URLs

A team might inadvertently write:

~~~java
Thread.currentThread().setName("tenant-" + tenantId);
~~~

Or define a JFR custom event with fields:

~~~java
String requestUri;
String queryText;
~~~

These two snippets are examples of **data sources to audit**, not collection instructions. If thread names, URIs, or queries contain emails, tokens, user IDs, or sensitive parameters, recording those fields can copy them into the file.

Do not treat "sanitizing sensitive data after upload" as your primary defense. Minimize or omit sensitive data **at event creation time**.

## 7. Example of a Safer Custom Event

Instead of logging details for every individual request, an event describing **counts processed by group** may suffice to diagnose throughput issues:

~~~java
@jdk.jfr.Name("demo.SafeBatch")
@jdk.jfr.StackTrace(false)
static class SafeBatch extends jdk.jfr.Event {
    String stage;
    int itemCount;
}
~~~

This is a **nested class declaration fragment** (not a standalone program). It carries no emails, request bodies, JWTs, session IDs, raw URLs, or SQL text. That **reduces the sensitive-data surface** from custom events, though the recording may still contain other JVM/JDK events.

Notes:

- Use fixed/allowlisted group names such as `"aggregate"` rather than values containing user data.
- Record **aggregated metrics** where possible instead of per-individual events.
- Consider `withoutStackTrace()` when call paths are not needed.
- If values are only for debugging, consider thresholds or sampling rather than committing every time.
- Do not interpret `@Label` or annotations as meaning data is encrypted, redacted, or protected; annotations primarily describe metadata.
- **Disabling an event** reduces future collection; it **does not sanitize** previously exported recordings.

## 8. Standalone Java 17+ Program with Verified Results

The following example was **compiled and run on OpenJDK 21** using APIs available in Java 17. It demonstrates how to:

1. Open a recording using the `default` configuration.
2. Bound age and size in the disk repository.
3. Enable only a custom event containing **non-personally-identifying** fields.
4. Disable stack traces for the custom event.
5. Dump the recording to a temporary file and read back events by exact type name.
6. Print only aggregate numbers and delete the temporary file at the end.

Save as **`JfrCostPrivacyDemo.java`** (UTF-8):

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrCostPrivacyDemo {
    @Name("demo.SafeBatch")
    @Label("Safe Batch")
    @Category({"Demo", "Aggregates"})
    @StackTrace(false)
    static class SafeBatch extends Event {
        @Label("Stage") String stage;
        @Label("Item Count") int itemCount;
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("jfr-safe-demo-", ".jfr");
        try {
            try (Recording recording =
                    new Recording(Configuration.getConfiguration("default"))) {
                recording.setName("safe-demo");
                recording.setToDisk(true);
                recording.setMaxAge(Duration.ofMinutes(3));
                recording.setMaxSize(32L * 1024 * 1024);
                recording.enable(SafeBatch.class)
                         .withoutThreshold()
                         .withoutStackTrace();
                recording.start();

                for (int count : new int[] {10, 20, 30}) {
                    SafeBatch event = new SafeBatch();
                    event.stage = "aggregate";
                    event.itemCount = count;
                    if (event.shouldCommit()) {
                        event.commit();
                    }
                }

                recording.stop();
                recording.dump(file);
            }

            int eventCount = 0;
            int total = 0;
            boolean onlyAggregate = true;
            try (RecordingFile recordingFile = new RecordingFile(file)) {
                while (recordingFile.hasMoreEvents()) {
                    RecordedEvent event = recordingFile.readEvent();
                    if ("demo.SafeBatch".equals(event.getEventType().getName())) {
                        eventCount++;
                        total += event.getInt("itemCount");
                        onlyAggregate &=
                            "aggregate".equals(event.getString("stage"));
                    }
                }
            }
            System.out.println("safe-events=" + eventCount);
            System.out.println("total-items=" + total);
            System.out.println("only-aggregate-stage=" + onlyAggregate);
            System.out.println("jfr-written=" + (Files.size(file) > 0));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 JfrCostPrivacyDemo.java
java JfrCostPrivacyDemo
~~~

**Verified output on OpenJDK 21:**

~~~text
safe-events=3
total-items=60
only-aggregate-stage=true
jfr-written=true
~~~

**Why does it produce this output?**

- Three `SafeBatch` instances were created with `itemCount` values `10`, `20`, and `30`; their sum is `60`.
- The event name `demo.SafeBatch` is fixed with `@Name`, so the reader counts only the example's events and ignores other JVM events that the default configuration may emit.
- `event.shouldCommit()` avoids committing if the event would not be recorded by configuration; with the event enabled and threshold removed, all three events are recorded.
- `withoutStackTrace()` disables stack traces for **this custom event**, without disabling stack traces on other events.
- `setMaxAge(Duration.ofMinutes(3))` and `setMaxSize(...)` cap retention in the repository; they **do not limit the size of external dump files** and do not guarantee the file omits other metadata.
- The recording is `stop()`ped and `dump(file)`d while data is still retained; afterward, `Recording.close()` releases resources.
- The temporary `.jfr` file is deleted in `finally`; this is a local demo cleanup, **not** a production recording or backup retention policy.

### Sensitivity checks must still inspect the entire recording

This example proves only that **our custom event** contains no PII fields. It **does not prove the entire `.jfr` file is anonymized**, because the `default` configuration still collects JVM/JDK events and environment metadata. If a real file must be shared externally, perform full data classification and content review at the recording level.

## 9. Inspecting Recordings with `jfr` and Understanding Command Limits

With the JDK's `jfr` tool installed, you can inspect:

~~~bash
jfr summary incident.jfr
jfr metadata incident.jfr
jfr print --events jdk.CPULoad incident.jfr
~~~

- `jfr summary` displays file size, event types, counts, and summary statistics.
- `jfr metadata` shows event names and field schemas in the recording.
- `jfr print` can print **specific event values**; restrict printing to consoles, shared logs, or CI systems if sensitive data may be present.

**Important:** run these commands only in authorized environments and on appropriately classified files. Exported text/JSON output can also contain sensitive information—and is even easier to copy/paste than the original binary file.

### Display filtering vs. filtering file contents

~~~bash
jfr print --events jdk.CPULoad incident.jfr
~~~

This command selects **which events are printed**; it does not modify the original file and **does not remove** other events from `incident.jfr`.

Modern JDKs may also provide `jfr scrub` to filter out event types, categories, or threads from a recording:

~~~bash
jfr scrub --exclude-events demo.RawPayload incident.jfr reviewed.jfr
~~~

This command **illustrates** filtering out an event type named `demo.RawPayload` if present. Check `jfr help scrub` on **your target JDK**, as subcommands and options depend on tool version.

**`scrub` is not an automatic security guarantee**: it can filter by event/thread/category, and does not necessarily redact or clear a sensitive field inside **remaining events**. After scrubbing, review the output file per sharing policies; the original file must also be protected and handled separately.

## 10. Policies for Protecting `.jfr` Files

A recording file can reveal system details and application-emitted data. Apply data governance similar to other internal diagnostic artifacts:

### 10.1. Before collection

1. **Define the purpose:** e.g., "find p99 latency during disk reads," not "capture everything just in case we need it later."
2. **Inventory event types:** built-in and custom events. For custom events, review names, fields, and data flows from business objects.
3. **Minimize personal data:** do not record raw request/response bodies, credentials, cookies, access tokens, personal identifiers, or query parameters containing private data unless strictly necessary.
4. **Bound time and size:** start with `default`, set appropriate duration/maxage/maxsize limits, and use `profile` briefly when justified.
5. **Prepare secure storage:** use directories with least-privilege permissions, adequate disk space, and retention policies. Do not treat `/tmp` or shared volumes as safe by default.
6. **Control who can attach/dump:** diagnostic tools can extract sensitive data; restrict access to authorized personnel/automation.

### 10.2. During collection

- Monitor **CPU, p95/p99 latency, throughput, GC pauses, disk I/O, and repository space**.
- Watch event counts and file growth rate; narrow the scope if event volume is too dense.
- Do not inject request payloads or secrets into custom events just to ease short-term debugging.
- Keep `jcmd` and JVM attach access within strict authorization boundaries; attach tools have deep inspection capabilities.
- Write/transfer files only to secure storage, avoiding public folders or unauthenticated download links.

### 10.3. When exporting and transferring files

- Treat dumps as **sensitive artifacts until classified**; inspect event types, fields, and metadata.
- If sharing is required: prefer low-sensitivity summary reports over raw files. Share reviewed recordings only with authorized recipients.
- Use encrypted transport in transit and access-controlled, appropriately encrypted storage at rest.
- Record recipients, justification, scope, and retention window per organizational policy.
- Do not routinely attach raw `.jfr` files to issue trackers, public group chats, source repositories, or external emails.
- **Data minimization at the source** is always better than collecting everything and hoping export tools can "hide" it.

### 10.4. After analysis

- Stop temporary recordings once sufficient information has been gathered.
- Delete or manage the lifecycle of original files, scrubbed files, JSON/text exports, copies, uploads, and backups according to retention policies.
- Do not treat JFR's `maxage`/`maxsize` as an expiration policy for external copies.
- Avoid logging JFR filenames and sensitive operational details to public logs.
- For incidents requiring evidence preservation, follow authorized preservation procedures; do not delete legally/policy-mandated records merely because they contain sensitive data.

## 11. Measuring Actual JFR Overhead on Workloads

Performance impact cannot be answered with a universal overhead percentage. A credible benchmark requires:

**Controlled baseline:** keep JDK/vendor, heap/GC flags, container/CPU/memory limits, load level, test dataset, and reporting points identical. Do not change application version, database, and event settings at the same time while measuring.

Measure across at least three states:

1. **Baseline:** workload without the recording under test.
2. **Default:** equivalent workload with `settings=default`.
3. **Profile/custom:** equivalent workload with `settings=profile` or the intended custom configuration.

Track in each state:

| Metric | Meaning |
| --- | --- |
| Throughput (requests/second or items/second) | Did processing capacity change? |
| Latency p50/p95/p99 | Was there user-facing impact, especially on tail latency? |
| Process CPU and host/container CPU | Did JVM collection consume extra CPU? |
| Heap/GC pauses, allocation | Were allocation, garbage, or pauses affected? |
| Disk write bytes/second and file size | Does recording write throughput fit quotas? |
| JFR event count/size via `jfr summary` | Which event types produce the most data? |
| Stability over time and repetitions | Are results repeatable or load noise? |

Run enough iterations to reduce noise, warm up the application before comparing, and use realistic data to avoid time-of-day spikes. When testing heavy profiling events, bound test duration and define abort criteria if latency or disk exceeds safe thresholds.

### Reference formula

For a metric where **higher means costlier** (such as CPU or latency), the relative change is:

~~~text
deltaPercent = (measuredWithJfr - baseline) / baseline * 100
~~~

If baseline is 0, do not divide directly. For throughput (where higher is usually better), interpret the direction inversely. Never report "JFR overhead = 2%" without stating **2% of which metric**, at what load, and how it was measured.

**Do not use `.jfr` file size as a direct proxy for CPU overhead.** A large file relates to event volume and I/O bandwidth, not directly to application slowdown.

## 12. High-Risk Case: Custom Events on the Hot Path

Suppose backend code handles a request and wants to record an event:

~~~java
// Do not put secrets into events.
event.requestBody = rawBody;
event.authorizationHeader = authHeader;
event.sqlWithParameters = queryText;
event.commit();
~~~

This is an **illustrative anti-pattern fragment**, not a complete event declaration. Multiple consequences can occur together:

- **Privacy:** request bodies, headers, or SQL containing PII/tokens end up in the recording.
- **CPU/heap:** potentially large strings or data copies must be constructed/retained.
- **Storage:** event count scales with request traffic.
- **Lifetime:** data may linger in the repository, dumps, and exported copies.
- **Operational risk:** analysts may assume the file holds only technical metrics while it actually contains sensitive data.

A better approach:

~~~java
if (event.shouldCommit()) {
    event.routeGroup = "catalog-read";
    event.itemCount = itemsProcessed;
    event.commit();
}
~~~

Fields `routeGroup` and `itemCount` only make sense if you **have defined the corresponding custom event**. Never put raw URLs with query strings or user IDs into `routeGroup`; use a static allowlisted route category. When investigating a specific transaction, use tracing/logging systems with proper data controls and access permissions instead of casually dumping arbitrary parameters into JFR.

**Warning:** even aggregate events can leak sensitive statistical data when groups are too small or labels allow re-identification. Evaluate from a domain perspective.

## 13. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "JFR has zero overhead." | JFR is optimized for low overhead, yet impact must still be measured per event settings and workload. |
| "`settings=profile` is always safe to run continuously." | Profile collects more data and can consume significant resources; typically used short-term. |
| "Setting `maxsize` makes filling the disk impossible." | Bounds apply per chunk in the repository, not to external dump files and copies. |
| "`disk=false` means the recording contains no sensitive data." | Data still resides in memory buffers and can be dumped/processed; it is not an anonymization mechanism. |
| "`jfr print --events ...` sanitizes the original file." | It only filters printed output; the original file is untouched. |
| "`jfr scrub` automatically removes all tokens/PII." | Event/thread filtering does not guarantee field-level redaction inside retained events. |
| "Every recording always contains request bodies/passwords." | Only if matching events/metadata/settings collect them; conversely, never assume a file is safe without checking. |
| "Custom events are just free logging." | High-frequency commits and heavy payload construction also cost CPU/heap/disk. |
| "Disabling an event deletes old data." | It only affects future collection; already exported files must still be managed. |
| "Stack traces contain only line numbers." | They also include class/method names and call paths, which can be sensitive. |
| "`.jfr` files are binary so nobody can read them." | `jfr print`, APIs, and JMC can extract highly detailed contents. |
| "Overhead can be measured directly from file size." | Compare CPU/latency/throughput/GC/disk against baseline, not just file size. |
| "Every JDK has identical subcommands and settings." | Check the version, implementation, and actual `jfr help`/`jcmd PID help` output. |
| "Having filesystem read access means it's fine to upload JFR externally." | Operational access does not override data classification and sharing policies. |

## 14. Pre-Production Checklist Before Enabling JFR

1. **Goal:** which diagnostic question needs an answer?
2. **Load:** is the app under load where extra CPU/disk could trigger an outage?
3. **Configuration:** start with `default` or is `profile` needed? Are heavy events or GC roots enabled?
4. **Event cost:** are thresholds, periods, stack traces, and custom events tuned and bounded?
5. **Limits:** are `duration`, `maxage`, `maxsize`, or explicit manual stop procedures defined?
6. **Storage:** do the repository and output paths have restricted permissions, sufficient capacity, and retention governance?
7. **Data:** could events contain thread names, class paths, hosts, process arguments, custom fields, or PII?
8. **Access:** who is authorized to run `jcmd`, inspect `.jfr` files, export/share, and delete recordings?
9. **Measurement:** do you have baseline CPU, p99 latency, throughput, GC, and disk metrics for comparison?
10. **Monitoring & stop:** are there stop conditions if overhead crosses thresholds or once diagnostics conclude?
11. **Post-review:** is there a step to inspect metadata/event types, classify, and review before sharing files?
12. **Lifecycle:** is there a policy governing dumps, scrubbed files, exports, and backups outside the repository?

## 15. Practice Exercises

### Exercise 1 — Choosing an appropriate configuration

**Scenario:** a production service experiences abnormal p99 latency spikes twice a day; the team wants continuous JFR collection to inspect the last 10 minutes whenever an error occurs.

**Hint:** start with `settings=default` using a rolling recording `disk=true maxage=10m maxsize=...` sized to measured capacity, and dump when needed. Monitor overhead and manage storage locations. Enable `profile` short-term only if information is insufficient.

### Exercise 2 — Identifying sensitive data

A custom event has fields `routeGroup`, `durationMs`, `userEmail`, and `rawAuthorizationHeader`. Choose which fields to keep if the goal is solely measuring latency by route group.

**Suggested answer:** keep `routeGroup` using a static category and `durationMs`; drop `userEmail` and `rawAuthorizationHeader` because they are unnecessary for the goal and risk exposing personal data/tokens.

### Exercise 3 — Display filtering vs. removing data

You run `jfr print --events jdk.CPULoad incident.jfr`, then email the original `incident.jfr` file. Can the recipient read other events in the file?

**Answer:** yes. `print` only filters terminal output and **does not alter the original file**. Review and process the artifact before sharing, preferring summary reports.

### Exercise 4 — Measuring overhead

Baseline p99 is 120 ms; with JFR `profile`, p99 measures 132 ms under the same workload. Compute the relative increase:

~~~text
(132 - 120) / 120 * 100 = 10%
~~~

**Answer:** p99 increased by **10%** in this illustrative measurement. You cannot conclude this is a fixed overhead of JFR; repeat runs, check load noise, GC, environmental factors, and workload representativeness.

### Exercise 5 — Repository limits

A recording has `maxage=10m` and `maxsize=64m`, yet someone dumps 3 files per day into a shared folder and nobody deletes them. Why does the disk still fill up?

**Answer:** `maxage`/`maxsize` control data retained in the recording's repository, not **independent dump files**. You must manage the lifecycle of exported files.

### Exercise 6 — Java hands-on

Using `JfrCostPrivacyDemo` in Section 8:

1. Run the original sample and verify `safe-events=3`, `total-items=60`.
2. Change the three counts to `5`, `10`, `15` and predict the total `30`.
3. Enable `@StackTrace(true)` or matching event settings in a test environment and observe metadata/size changes without assuming fixed numbers.
4. Do not add fields containing personal information. Write a short explanation of why recording `requestBody` changes both security risk and collection overhead.

## 16. Official, Still-Applicable Documentation

- [Oracle JDK 25 — Diagnostic Tools / Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): event groups, `default`/`profile` configurations, and overhead principles.
- [Oracle JDK 25 — jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`, `maxage`, `maxsize`, `path-to-gc-roots`.
- [Oracle JDK 25 — jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `summary`, `metadata`, `print`, `scrub`, and filtering limits.
- [OpenJDK Dev.java — Configuring JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): configuring recordings, event settings, thresholds, stack traces, and JFR options.
- [Oracle JDK 17 — Recording API](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): `Recording(Configuration)`, `setMaxSize`, `setMaxAge`, `enable`, `stop`, `dump`.
- [Oracle JDK 17 — jdk.jfr Package](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event settings and custom event APIs.