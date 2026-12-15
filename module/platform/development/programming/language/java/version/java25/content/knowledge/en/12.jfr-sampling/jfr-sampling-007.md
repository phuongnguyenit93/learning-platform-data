# Reading Recordings with the JFR Tool and a Compatible JDK Mission Control Version

> **Chapter:** JFR Sampling  
> **Scope:** Java Flight Recorder (JFR) on JDK 25 and recording analysis with JDK Mission Control (JMC).  
> **Outcome:** Create `.jfr` files, inspect them with the `jfr` CLI tool, open them in a compatible JMC release, and trace CPU, allocation, GC, lock, or I/O signals.

## 1. JFR and JDK Mission Control Solve Two Halves of One Workflow

When a Java service suffers from increased latency, high CPU, or abnormal memory growth, application logs alone are rarely sufficient. You need visibility into what the JVM and application were doing during the incident window: which threads were running, which methods dominated CPU samples, whether GC pauses were long, where objects were allocated, and whether threads waited on monitors or sockets.

**Java Flight Recorder (JFR)** is the timestamped event-recording mechanism built directly into the JVM. It writes data to binary `.jfr` files for post-incident analysis.

**JDK Mission Control (JMC)** is a diagnostic and analysis application. JMC reads JFR files and renders timelines, tables, charts, stack traces, and automated analysis rules.

| Component | Role | Included in JDK 25? |
|---|---|---|
| JFR runtime | Collects events from the JVM and application | Yes, built into HotSpot |
| `jfr` CLI | Summarizes, filters, prints, views, and processes `.jfr` files | Yes, in `JDK/bin` |
| `jcmd` | Controls recordings on a running JVM | Yes, in `JDK/bin` |
| JDK Mission Control | Visual JFR analysis and JMX JVM monitoring | Installed separately, not bundled with JDK by default |
| JFR API | Creates recordings and custom events from Java code | Yes, in module `jdk.jfr` |

~~~mermaid
flowchart LR
    A["Java 25 JVM"] --> B["JFR events\nCPU / GC / allocation / locks"]
    B --> C["Recording .jfr"]
    C --> D["jfr CLI"]
    C --> E["JDK Mission Control"]
    D --> F["Summary / JSON / text"]
    E --> G["Timeline / charts / stack traces"]
    F --> H["Isolate root cause"]
    G --> H
~~~

JFR collects data; JMC helps read and analyze it. JMC is not required to create recordings: you can start recordings using JVM options or `jcmd`, then transfer `.jfr` files to an analysis workstation.

## 2. Choosing a JDK Mission Control Version Compatible with Java 25

JDK Mission Control follows a separate release lifecycle from the JDK. Do not assume an older JMC build shipped years ago can cleanly read every newer recording.

At the time of writing, Oracle documentation describes **JDK Mission Control 9.1.2**. Per official installation instructions:

- JMC 9.1.2 requires **Oracle JDK 21 or newer to run the JMC application itself**.
- JMC 9 supports JMX monitoring and JFR profiling on JVMs running JDK 7u40 or newer on supported platforms.
- Because JDK 25 is newer than JDK 21, JDK 25 can be used to launch JMC 9.1.2.
- JMC is a standalone product; installing JDK 25 does not automatically install JMC.

Oracle's What's New documentation notes JMC 9.1.2 is a maintenance update replacing 9.1.1. During installation, check the download page and release notes for the latest stable vendor release rather than pulling snapshot or preview builds for production analysis.

### Choosing Both Versions Correctly

| Task | Version / Requirement |
|---|---|
| Create recording | Use the application's JDK 25 |
| Run JMC | JMC 9.1.2; use JDK 21+ to launch JMC |
| Read JDK 25 recordings | JMC 9 supports JFR from JVMs on JDK 7u40 or newer |
| Use `jfr` CLI | Prefer the `jfr` binary from the same JDK 25 creating the recording |
| Read new or custom events | Check file metadata and JMC rendering support; fall back to CLI/JFR API if the UI lacks a dedicated page |

JMC 9.1.2 can run on JDK 25. If multiple JDKs are installed on your machine, configure the JMC launcher to point to JDK 21+ or JDK 25. In `jmc.ini`, the `-vm` argument must precede `-vmargs`:

~~~text
-vm
C:\Program Files\Java\jdk-25\bin
-vmargs
~~~

This path is illustrative. Point to your machine's actual JDK directory, not an old JRE or an unverified Java executable.

**Distinction:** JDK Mission Control is an analysis/monitoring client. JFR is the JVM's event recording system. You do not need to embed any JMC agent into an application just to open an existing `.jfr` file.

## 3. Creating Recordings at Application Startup

First verify the JDK toolchain:

~~~bash
java --version
jfr --version
jcmd --version
~~~

`java`, `jfr`, and `jcmd` should come from the same JDK 25 installation to avoid differences in command options and event metadata.

### 3.1. Short Recording with profile.jfc

Example launching a service and recording for two minutes:

~~~bash
mkdir -p recordings

java \
  -XX:StartFlightRecording:filename=recordings/order-service-profile.jfr,duration=2m,settings=profile.jfc \
  -jar build/libs/order-service.jar
~~~

Parameters:

- `filename`: destination path for the recording.
- `duration=2m`: two-minute duration before stopping.
- `settings=profile.jfc`: profile configuration collecting richer data than the default.

`profile.jfc` fits short profiling runs needing extra insight into CPU, allocations, locks, and other events. It generates more data and higher performance overhead than `default.jfc`; avoid leaving heavy profiles enabled continuously without measuring overhead.

### 3.2. Default Recording for Long-Term Observation

For continuous recordings, the JDK provides `default.jfc` with a lower-overhead event set:

~~~bash
java \
  -XX:StartFlightRecording:name=continuous,settings=default.jfc,disk=true,maxage=6h,maxsize=500m,dumponexit=true,filename=recordings/order-service-continuous.jfr \
  -jar build/libs/order-service.jar
~~~

`maxage` and `maxsize` bound retained data when `disk=true`. This helps maintain a recent observation window. Older data is evicted when limits are exceeded.

The default recording suits continuous monitoring. It does not capture detailed allocation/heap statistics at profiling granularity; when deep diagnosis is needed, create a shorter recording with `profile.jfc`.

### 3.3. Running a Reproducible Workload

Do not record an idle application. During the recording window, drive a representative workload:

- Read requests.
- Write/update requests.
- Integration flows calling downstream dependencies.
- Controlled high-load scenarios.
- Scenarios reproducing latency or allocation spikes.

Record workload start/end timestamps and test request IDs. When inspecting in JMC, you can zoom straight into the matching incident window.

Do not run arbitrary heavy benchmarks in production just to generate a recording. Use staging or a controlled investigation window.

## 4. Creating Recordings on a Running JVM with jcmd

JFR can be started after an application is already running. This is valuable when unexpected issues arise and restarting the service to add JVM options is not an option.

List JVMs:

~~~bash
jcmd -l
~~~

Pick the target application's PID and inspect active recordings:

~~~bash
jcmd <PID> JFR.check
~~~

Start a recording:

~~~bash
jcmd <PID> JFR.start name=incident settings=profile.jfc duration=2m filename=recordings/incident.jfr
~~~

Replace `<PID>` with the real process ID. After two minutes, the recording stops automatically and writes to `filename`.

You can check command help on the target JVM beforehand:

~~~bash
jcmd <PID> help JFR.start
jcmd <PID> help JFR.dump
jcmd <PID> help JFR.stop
~~~

### Dumping Data Without Stopping the Recording

If a recording is running and you need an immediate snapshot:

~~~bash
jcmd <PID> JFR.dump name=continuous filename=recordings/incident-snapshot.jfr
~~~

`JFR.dump` writes current data to a file while **keeping the recording running**. This helps preserve data before older chunks are overwritten by max age or max size limits.

### Stopping a Recording and Saving the File

~~~bash
jcmd <PID> JFR.stop name=continuous filename=recordings/continuous-final.jfr
~~~

If `JFR.stop` omits `filename`, the recording data is discarded. Always provide a file path when you want to retain results.

### Requirements When Using jcmd

- Run on the same host as the target JVM.
- Run under the same effective user/group ID that launched the JVM.
- Inside separate containers, container PIDs may differ from host PIDs; resolve the PID inside the matching namespace.
- If the JVM does not appear in `jcmd -l`, check permissions, user identity, and container isolation first.

## 5. Inspecting a .jfr File Before Opening JMC

`.jfr` files are binary and should not be opened directly in a text editor. Start with JDK 25's `jfr` CLI tool.

### 5.1. Verify the File Was Created

~~~bash
ls -lh recordings/incident.jfr
~~~

On Windows PowerShell:

~~~powershell
Get-Item .\recordings\incident.jfr
~~~

Confirming the file exists and is non-empty is only the first check; it does not prove the file is complete or contains the target events.

### 5.2. Read the Summary

~~~bash
jfr summary recordings/incident.jfr
~~~

The summary shows recording overview details, including event counts per type and byte sizes. Use it to answer:

- How many events does the recording contain?
- Which event types dominate?
- Does the file span the expected time range?
- Are the events needed for analysis present?

If the summary shows almost no events, re-check recording duration, settings, and whether the workload ran during that period.

### 5.3. Inspect Event Lists and Metadata

~~~bash
jfr metadata recordings/incident.jfr
~~~

Filter metadata for the CPU sample event:

~~~bash
jfr metadata --events jdk.ExecutionSample recordings/incident.jfr
~~~

Metadata reveals event names, categories, and field layouts stored in the file. This is handy when JMC lacks a dedicated view for custom or newly introduced events.

### 5.4. Print Events Selectively

~~~bash
jfr print --events jdk.ExecutionSample --stack-depth 20 recordings/incident.jfr
~~~

You can print multiple events:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.CPULoad recordings/incident.jfr
~~~

Or filter by category:

~~~bash
jfr print --categories GC recordings/incident.jfr
~~~

For machine-readable output:

~~~bash
jfr print --json --events jdk.ExecutionSample recordings/incident.jfr
~~~

`jfr print` supports filtering by event/category and limiting stack depth. Avoid printing every event from a large recording to the terminal; filter to the relevant types to keep output readable.

### 5.5. View Aggregated Data

~~~bash
jfr view all-views recordings/incident.jfr
jfr view types recordings/incident.jfr
jfr view all-events recordings/incident.jfr
~~~

After inspecting the list, select a matching view or event:

~~~bash
jfr view <view-name> recordings/incident.jfr
~~~

View names can differ by JDK release and file content. Take actual names from `all-views` or `types` rather than guessing from a different JDK version.

## 6. Opening JFR Files in JDK Mission Control

Once you have a recording file:

1. Install JMC 9.1.2 or a newer compatible stable release.
2. Launch JMC using JDK 21+ (JDK 25 works).
3. In JMC, choose **File → Open File...**.
4. Select `recordings/incident.jfr`.
5. Wait for JMC to parse the file and open the Flight Recording overview.
6. Save analysis notes or record key timestamps and stack traces to share with your team.

JMC also supports dragging and dropping `.jfr` files onto the application window on supported platforms. For large files, parsing may take time and require extra memory for the JMC process itself.

### Areas to Check First

| JMC Area | Questions to Answer |
|---|---|
| Overview | When did the recording start/end? Which JVM, JDK, and duration were captured? |
| Event Browser | Which events are present, in what counts, and which fields stand out? |
| Java Application | How did CPU, heap, GC, and application state change? |
| Threads | Which threads were running, waiting, blocked, or parked during the incident? |
| Memory | Are heap, allocation, or object pressure abnormal? |
| Garbage Collections | Were GC cycles frequent or were pauses long? |
| Method Profiling / Code | Which stack traces appear most often in CPU or allocation samples? |
| Lock Instances / Synchronization | Was there contention or prolonged monitor waiting? |

Exact page names and availability depend on the JMC version, event settings, and recording content. An empty page does not guarantee there was no issue; required events might not have been enabled or the recording might not have covered the incident window.

## 7. Reading Sampling Data: CPU Samples Are Not Exact Method Call Counts

JFR has several event kinds: instant events, duration events, periodic events, and custom application events. Sampling events capture state snapshots at discrete instants to estimate behavior over a period.

For example, `jdk.ExecutionSample` records the stack of an executing thread at sampling time. If a method appears in many samples, it indicates that the method or its callees accounted for significant relative CPU time during the recording.

**Do not interpret sample counts as method call counts.** A method appearing 500 times in sampling events does not mean it was called exactly 500 times. Sampling can skip brief methods or reflect sampling/safepoint characteristics.

### How to Read a Stack Trace

A stack trace may look like:

~~~text
jdk.ExecutionSample
  com.example.orders.PricingService.calculate
  com.example.orders.OrderService.create
  com.example.orders.OrderController.submit
  ...
~~~

Read upward from the specific frame to its callers:

1. Find methods appearing frequently across samples.
2. Identify whether they belong to business code, libraries, or frameworks.
3. Trace upward through caller frames to find the execution path reaching the method.
4. Compare within the same window against CPU load, GC, and thread states.
5. Inspect the actual source code before deciding to optimize.

If most samples fall inside a CPU-bound calculation, optimizing the algorithm can help. If threads mostly wait on I/O or monitors, optimizing method CPU will not fix the root cause.

## 8. Reading Commonly Used Event Groups

| Investigation Area | Typical Events / Data | Signals to Look For |
|---|---|---|
| CPU sampling | `jdk.ExecutionSample` | Which stack traces dominate sample counts |
| CPU load | `jdk.CPULoad` | Whether JVM and machine CPU utilization spiked |
| Native execution sampling | `jdk.NativeMethodSample` if recorded | Time spent in native methods |
| Allocation sampling | `jdk.ObjectAllocationSample` | Allocated object types and allocation stack traces |
| Garbage collection | `jdk.GarbageCollection`, `jdk.GCPhasePause` | Frequency, duration, and pause lengths |
| Monitor contention | `jdk.JavaMonitorEnter` | Threads waiting on monitors and their stack traces |
| Thread park | `jdk.ThreadPark` | Threads waiting on locks/conditions or synchronizers |
| Socket I/O | `jdk.SocketRead`, `jdk.SocketWrite` | Data size and duration of socket operations |
| Thread lifecycle | `jdk.ThreadStart`, `jdk.ThreadEnd` | Excessive thread creation or abnormal lifecycles |

Event names and recording settings vary by JDK/provider. Use `jfr metadata` or `jfr view types` on actual files to verify which events and fields were recorded.

### High CPU

- Locate stack traces appearing frequently in Execution Samples.
- Compare JVM CPU load against overall machine CPU load.
- Check whether multiple threads execute the same code or one thread dominates CPU.
- Inspect loops, serialization, regexes, collection processing, and repeated calculations.

### Rising Allocation/GC

- Inspect allocation sample events and allocation stack traces.
- Correlate with the heap/GC timeline.
- Check whether heavily allocated objects can be reused or if boxing/copying can be avoided.
- Never diagnose a memory leak from a single allocation spike; inspect live-object/heap trends across time.

### Lock Contention

- Inspect monitor enter/park events and thread states.
- Identify which lock has many waiting threads.
- Find stack traces holding the lock and stack traces waiting on it.
- Check whether critical sections perform I/O or lengthy work.

### I/O Latency

- Inspect socket read/write durations and executing threads.
- Correlate timestamps with application logs and trace IDs if logged by the application.
- JFR records JVM-level data; it does not automatically capture business context like order IDs or users unless the application instruments custom events.

## 9. Comparing default.jfc and profile.jfc

JDK 25 provides two standard configurations in `$JAVA_HOME/lib/jfr`:

| Configuration | Purpose | Characteristics |
|---|---|---|
| `default.jfc` | Continuous recording | Captures useful events with low overhead, suitable for long-term observation |
| `profile.jfc` | Short-term profiling | Captures more data; may increase overhead and impact performance |

You can inspect or copy a configuration file:

~~~bash
jfr configure --input "$JAVA_HOME/lib/jfr/default.jfc" --output custom.jfc
~~~

To adjust an event setting, pass the event and setting to `jfr configure`:

~~~bash
jfr configure --input "$JAVA_HOME/lib/jfr/profile.jfc" --output custom-profile.jfc jdk.ExecutionSample#enabled=true
~~~

Event settings follow `<event-name>#<setting-name>=<value>`. Check help for your specific JDK:

On Windows PowerShell, use paths such as `"$env:JAVA_HOME\lib\jfr\profile.jfc"`. If your JDK is installed elsewhere, adjust the path to match the running JDK directory.

~~~bash
jfr help configure
~~~

Do not edit the JDK's `default.jfc` or `profile.jfc` directly. Create a custom file, keep it with your pipeline/configuration, and track settings versions so recordings stay reproducible.

## 10. From Data to Conclusions: A Repeatable Analysis Workflow

A recording can contain thousands or millions of events. Effective analysis starts with a hypothesis, not by opening every table hoping a number jumps out.

### 7-Step Workflow

1. **Pinpoint the time:** use logs/metrics to narrow down when latency or errors occurred.
2. **Validate the recording:** run `jfr summary` to confirm the file covers that time window.
3. **Verify events:** use `jfr metadata` or Event Browser to confirm target events were recorded.
4. **Pick data categories:** CPU, allocation, GC, locks, threads, or I/O.
5. **Filter time window:** select a span starting shortly before the incident and ending after recovery.
6. **Inspect stacks/context:** trace threads, stack traces, and correlated events.
7. **Cross-check hypothesis:** verify against logs, metrics, distributed traces, and recent deployments before concluding.

~~~mermaid
flowchart TD
    A["Latency / CPU / memory incident"] --> B["Identify time window"]
    B --> C["jfr summary / metadata"]
    C --> D["Select events and JMC pages"]
    D --> E["Filter timeline + stack traces"]
    E --> F["Correlate logs / metrics / traces"]
    F --> G["Root-cause hypothesis"]
    G --> H["Build reproducible workload and verify"]
~~~

### Example: Create-Order API Latency Spike

Suppose p95 latency jumps from 120 ms to 900 ms. JFR shows:

- CPU load did not rise noticeably.
- Many threads show prolonged `jdk.JavaMonitorEnter` events.
- Stack traces waiting on the same monitor point to a cache update path.
- GC pauses did not change significantly.

A reasonable hypothesis is contention on the cache lock rather than insufficient CPU or GC. Next steps are inspecting the critical section, reducing lock hold time, or switching synchronization structures; then capture a new JFR under the same workload to compare.

This example illustrates reasoning, not a universal conclusion for every recording.

## 11. Scrubbing Recordings Before Sharing

Depending on settings and application code, JFR recordings can contain sensitive data: file paths, thread names, network addresses, environment variables, query strings, or custom event fields.

Before sending a recording outside your organization:

1. Inspect event content and metadata.
2. Identify fields that must not be shared.
3. Use `jfr scrub` to strip unnecessary events, categories, or threads where appropriate.
4. Re-open the scrubbed file with `jfr summary` and JMC to verify required diagnostic data remains intact.
5. Share files under organizational access and retention policies.

Example retaining only CPU and GC events (writing to a separate output file):

~~~bash
jfr scrub \
  --include-events jdk.ExecutionSample,jdk.CPULoad \
  --include-categories GC \
  recordings/incident.jfr \
  recordings/incident-scrubbed.jfr
~~~

`scrub` filters which events are retained; it does not understand enterprise-specific sensitive data rules. Never assume scrubbing a set of events removes all sensitive info from remaining events. Inspect the output file before sharing.

## 12. Creating Reproducible Recordings and Archiving with Incident Reports

A JFR file is far more valuable when accompanied by metadata explaining how it was captured.

You can store a text manifest alongside the recording:

~~~text
application=order-service
application-version=2.7.4
jdk-vendor=Eclipse Temurin
jdk-version=25.0.x
jmc-version=9.1.2
recording-file=incident.jfr
settings=profile.jfc
duration=2m
environment=staging
workload=checkout-readwrite-v3
incident-window=2026-11-27T10:00:00Z/2026-11-27T10:02:00Z
~~~

These values are examples. Never record secrets, tokens, or user identifiers in manifests.

Record:

- JDK version that generated the recording.
- JMC version used for analysis.
- `.jfc` settings file.
- Duration and capture timestamps.
- Workload executed.
- Commands used to start/dump the recording.
- Hypotheses confirmed or ruled out.

If the application emits custom JFR events, archive the corresponding code/schema version so readers understand field semantics.

## 13. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| JMC fails to start | JMC launcher is using an older JDK than required | Configure `jmc.ini` to use JDK 21+ |
| JMC opens file without expected analysis pages | Recording lacked those events or JMC has no dedicated page | Check `jfr metadata`, Event Browser, and settings |
| `jfr` rejects file | File still being written, wrong path, or corrupted | Check active recording, file size, and summary |
| `jfr summary` reports invalid file | Truncated file, copied mid-write, or damaged chunk | Re-dump via `JFR.dump`/`JFR.stop`; check repository/chunks if JVM crashed |
| Recording tiny with almost no events | Too short or workload never ran | Increase duration, drive representative workload, check settings |
| Recording huge | Heavy event profile, long duration, or unbounded disk | Use duration/maxsize/maxage and filter needed events |
| Missing CPU samples | Sampling disabled in settings or recording missed workload | Inspect event metadata and use profile settings briefly |
| Stack traces too short | `jfr print` defaults to limited depth | Increase `--stack-depth`; inspect full stack traces in JMC |
| Missing object allocations | `default.jfc` lacks needed allocation profiling granularity | Create a short recording with `profile.jfc` or custom settings |
| `jcmd` cannot find JVM | Different user, host/container, or PID namespace | Run as matching user on matching host/namespace |
| JMC cannot connect to remote JVM | JMX unconfigured or network/permissions blocked | Check JMX agent and firewall; local JFR files do not need remote JMX |
| File exists but misses incident window | Recording started too late or stopped too early | Align timestamps with logs/metrics and re-capture target window |
| JMC takes too long to parse large file | Too many events or analysis machine lacks RAM | Filter with `jfr scrub`, analyze via CLI, or allocate more RAM to JMC |
| Custom event unrecognized | JMC lacks dedicated plugin/metadata view or event not emitted | Inspect with `jfr metadata`, `jfr print`, and the JFR API |

## 14. Practice Checklist

- [ ] Use JDK 25 to create recordings and run `jfr`/`jcmd`.
- [ ] Select JMC 9.1.2 or a compatible stable release; run JMC on JDK 21+.
- [ ] Distinguish `default.jfc` for continuous observation from `profile.jfc` for short profiling.
- [ ] Create startup recordings using `-XX:StartFlightRecording`.
- [ ] Start, check, dump, and stop runtime recordings using `jcmd`.
- [ ] Inspect files using `jfr summary`, `metadata`, `print`, and `view`.
- [ ] Open `.jfr` files in JMC and read timelines/stack traces.
- [ ] Remember Execution Samples are sampled observations, not exact method call counters.
- [ ] Cross-check CPU, allocation, GC, locks, and I/O against investigation hypotheses.
- [ ] Document JDK/JMC versions, settings, workload, and time window.
- [ ] Check for sensitive data and scrub files before sharing.

### Comprehensive Exercise

An API `POST /orders` experiences p95 latency jumping from 100 ms to 800 ms after a deployment.

1. Create a two-minute recording using `profile.jfc`.
2. Send a workload combining normal requests and requests contending to update the same resource.
3. Run `jfr summary` and confirm CPU, thread, and lock events are present.
4. Open the file in JMC 9.1.2.
5. Locate the window where p95 spikes and filter threads with monitor wait durations.
6. Read stack traces to identify where the lock is held.
7. Compare against the GC timeline to rule out GC pauses.
8. Propose a fix, re-run the workload, and capture a new recording to verify.

**Self-check questions:**

1. Why are JFR and JMC two separate components?
2. Which JDK does JMC 9.1.2 require to run, and which JVM versions can it analyze?
3. When should you use `default.jfc` versus `profile.jfc`?
4. How does `JFR.dump` differ from `JFR.stop`?
5. Why do 500 Execution Samples not mean a method was called exactly 500 times?
6. If JMC has no dedicated page for a custom event, which tools can inspect its metadata and events?
7. Why must a recording be checked before sharing outside the organization?

## 15. Official Documentation

- [Oracle JDK 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `summary`, `print`, `view`, `metadata`, `configure`, `scrub`, `assemble`, and `disassemble`.
- [Oracle JDK 25 — The java Command: StartFlightRecording](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): starting recordings at JVM launch, setting duration, filename, and settings.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`.
- [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): reading recordings via the JFR CLI, JFR API, and JMC.
- [Oracle — JDK Mission Control 9 Installation Instructions](https://www.oracle.com/java/technologies/javase/jmc9-install.html): JDK 21+ requirement to run JMC 9.1.2 and JFR support from JDK 7u40+.
- [Oracle — What's New in JDK Mission Control 9](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/whats-new-jdk-mission-control.html): changes in JMC 9.1.2 and 9.1.x.
- [Oracle JMC 9 — Flight Recorder User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html): recording types, templates, creating and analyzing JFR data.
- [Oracle Java SE 25 — JFR API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/module-summary.html): JFR API and custom event recording capabilities.

> **Remember:** JFR collects events and writes `.jfr` files; `jfr` inspects and filters data, while JMC provides visual analysis. For Java 25, JMC 9.1.2 runs on JDK 21+ and supports JFR on JVMs from JDK 7u40 onward. Start with `jfr summary`, then open JMC and focus on the exact time window, events, and stack traces tied to your incident hypothesis.
