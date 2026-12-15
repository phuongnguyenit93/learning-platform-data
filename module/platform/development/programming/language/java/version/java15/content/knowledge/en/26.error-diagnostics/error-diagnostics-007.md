# Collecting Logs, JFR, and Environment Data Before Concluding a Java 15+ Fault

## 1. Principle: From Symptoms to Evidence, Not Guessing by Feel

In a Java application, the same visible symptoms—"slow", "hung", "high RAM", "cannot connect", or "failing after deploy"—can stem from many causes: algorithms, synchronization locks, GC, CPU starvation, DNS/network, filesystem, database, configuration, input data, upstream errors, container limits, or JDK changes. **A single exception line or a standalone CPU chart is rarely enough to establish the root cause.**

Before changing JVM flags, increasing heap, mass-restarting, or blaming GC, assemble a **minimum evidence bundle** containing:

1. **Application logs**: timestamps, error types, stack traces/cause chains, request/trace IDs, versions, actions performed, and *safe* contextual data.
2. **Java Flight Recorder (JFR)** when JVM-internal visibility is needed: execution timings, CPU, threads/locks, GC, allocations, I/O, and relevant events.
3. **Environment data**: JDK vendor/build, GC and JVM flags, OS/container/cgroup, CPU and memory limits, service version/commit, network configuration, and resource pressure.
4. **Shared timeline**: *exactly when* the failure began, blast radius, preceding deployment changes, and correlation across logs/JFR/metrics.
5. **Falsifiable hypotheses**: every conclusion should state *supporting evidence*, *missing evidence*, and *which measurement distinguishes it from alternative causes*.

This lesson, **"Collecting Logs, JFR, and Environment Data Before Concluding"**, under the parent topic **"Error Diagnostics"** for **Java 15**, teaches this workflow using official tools and APIs **still supported on modern JDKs**.

### Learning Objectives

After this lesson, you will be able to:

- Prepare an **incident evidence bundle** sufficient to reproduce and analyze an issue.
- Write logs carrying **correlation IDs** and **exception cause chains** without leaking credentials/PII.
- Distinguish **application logs, JVM unified logging, JFR events, and OS/container metrics**.
- Use `jcmd` to inspect a running JVM and control JFR **when properly authorized**.
- Use `jfr summary`/`jfr print` or JDK Mission Control to inspect `.jfr` files.
- Choose **`settings=default`** for long-term observation and **`settings=profile`** for short investigations, with overhead, disk, and retention bounds.
- Capture environment data using an **allowlist** instead of dumping all environment variables and system properties unconditionally.
- Align logs/JFR/metrics on a common timeline and build an *evidence → hypothesis → verification* narrative.
- Run a Java 15-compatible program producing **logs, a custom JFR event, and an environment file**, then read them back for QA.
- Distinguish GC/heap issues, native/container memory issues, thread contention, and network issues using **measurable signals** rather than speculation.

**Scope:** examples target Java 15+ and run on modern HotSpot/OpenJDK JDKs. **Java 15 has passed regular vendor support windows for many distributions**; production deployments should run on a vendor-maintained JDK. Do not teach deprecated logging flags such as `-XX:+PrintGCDetails`, do not rely on `SecurityManager` as a modern security mechanism, and do not recommend internal `sun.*` APIs.

## 2. Four Diagnostic Data Layers That Cannot Replace One Another

| Layer | Typical Data | Questions It Answers Well | Key Limitations |
| --- | --- | --- | --- |
| **Application logs** | Error/warn/info, requestId, route, exception stack/cause, business state | Which request/action failed and what did the app observe? | Events may be missing due to sampling, logger config, or sudden process termination |
| **Unified JVM logs** | GC, safepoint, class loading, JIT/thread events by tag and level | Which internal events did the JVM execute? | Requires choosing tags/levels carefully; verbose logging increases I/O and overhead |
| **JFR** | Timestamped JVM/JDK/app events: CPU, GC, allocations, threads/locks, sockets, method samples | Where did the JVM spend time and what coincided with symptoms? | Event sampling/thresholds can omit events; recording settings/overhead affect data |
| **OS/container/infrastructure** | RSS, cgroup limits/throttling, kernel OOM events, disk latency, network errors, upstream metrics | Did environment resource caps or routing cause the failure? | Host metrics can differ from container namespaces; clocks and granularity differ from the JVM |

**JFR cannot replace logs**: JFR can show a thread waiting on a lock, yet cannot tell *which business request* caused the wait unless the application supplies correlation metadata.

**A single exception stack trace cannot replace JFR**: a stack trace shows the call path to the throw site, not historical CPU contention, GC stalls, allocations, or other waiting threads.

**`-Xmx` cannot replace OS metrics**: heap is only part of process memory; a pod can be OOMKilled by cgroups even while heap usage remains below maximum.

**"Green monitoring dashboards" cannot replace fine-grained evidence**: dashboards may use 1-minute sampling intervals, whereas a 300 ms spike is enough to push P99 latency past SLO. Match granularity to the failure under study.

## 3. Collect Early, While Protecting Data from the Start

### 3.1. When an Incident Occurs: Record *Scope and Time Window*

Evidence disappears quickly during container restarts, log rotation, ring-buffer overwrites, or process kills. Open an incident record with these minimum fields:

| Field | Illustrative Example | Why It Matters |
| --- | --- | --- |
| Incident ID | `INC-2026-042` | Links artifacts and discussions |
| Start/end time | ISO-8601 UTC with offset/verification note | Defines the exact logs/JFR/metrics window |
| Environment | production, region, namespace, pod/service | Prevents reading logs from the wrong environment |
| Application/build | image digest, commit, release ID | Separates post-deploy regressions |
| Runtime version | Java vendor, JDK version/build, GC | Identical code can behave differently across JDKs |
| Observed symptoms | Timeouts, HTTP 5xx, `OutOfMemoryError`, process exit | States facts rather than guessing causes |
| SLO/impact | Request count, affected customers, P99 latency, error rate | Determines priority and collection window |
| Recent changes | Deploy, feature flag, DB migration, autoscaling | Generates testable hypotheses |
| Evidence sources | Log query, `.jfr`, metrics, thread dump, OOM event | Enables independent re-verification |
| Actions taken | Restart, scale, rollback, config change, dump capture | Avoids mixing *pre-* and *post-mitigation* data |

These values are **illustrative formats**, not real learner data.

### 3.2. Timestamps Must Be Consistent

- Application logs should use **ISO-8601 timestamps with timezone/offset**, preferring UTC when aggregating across hosts.
- JFR events carry JVM timestamps alignable with wall-clock time; exact command/log formats vary across JDKs.
- OS/container metrics are typically scraped periodically; know the **sampling interval** and **scrape delay**.
- In code, use `System.nanoTime()` for **elapsed durations**; never treat `nanoTime` as a Unix timestamp or compare it directly across processes.
- Synchronize clocks across infrastructure (NTP or equivalent) and note clock skew if systems differ.
- Record both the **start/end window** and the **time of mitigation**; a JFR taken after restart does not reflect heap/thread state of the terminated process.

Timeline diagram:

```text
10:00:00Z  Deploy build A
10:01:10Z  Error rate starts rising
10:01:15Z  Request traceId=... times out
10:01:15Z  JFR: group of threads blocked / socket wait / GC event
10:01:15Z  Cgroup CPU throttling increases
10:02:00Z  Capture JFR + VM flags + thread snapshot
10:03:00Z  Rollback build A (mitigation event)
10:04:00Z  Error rate recovers
```

This is an **illustrative timeline only**. Co-occurrence **does not automatically prove causation**; if CPU throttling and latency rise together, you still must inspect the throttling source, request volume, and other bottlenecks.

### 3.3. Protect and Bound Data at Collection Time

Logs, JFR files, thread/heap dumps, and command-line records can contain **internal paths, user identifiers, URLs, headers, SQL, tokens, JVM arguments, or customer data**.

Rules:

1. Use an **allowlist of required fields**, avoiding logging request/response bodies or whole objects.
2. **Redact or omit from the start** credentials, private keys, session cookies, Authorization headers, bearer tokens, passwords, and PII.
3. Restrict read/write permissions on diagnostic directories; encrypt at rest and in transit, and enforce retention/deletion policies.
4. Never paste raw `VM.system_properties`, `VM.command_line`, `printenv`, or heap dumps into public tickets or chat. Those sources can hold secrets in arguments or environment variables.
5. Bound log/JFR volume, especially for continuous recordings; configure `maxage`/`maxsize`, log rotation, and quotas.
6. Avoid running heavy diagnostic tools during peak traffic if doing so risks a second outage; prefer lightweight operations first and assess impact before heavy ones.
7. Label every artifact as **captured before or after mitigation/restart** to avoid conflating different system states.

**Redaction in logs does not guarantee copies inside JFR or heap dumps are safe.** Evaluate each artifact independently.

## 4. Application Logging: Recording Enough Context Without Leaking Data

### 4.1. Which Fields Are Needed?

A useful log event for analysis should contain:

| Field | Example | Notes |
| --- | --- | --- |
| `timestamp` | `2026-11-08T02:00:00Z` | Includes timezone/offset |
| `level` | `ERROR` / `WARN` / `INFO` | Separates failures from operational behavior |
| `service` | `orders-api` | Managed service name |
| `instance` | `pod-...` or instance ID | Distinguishes replicas |
| `release` | build/commit hash | Correlates code changes |
| `requestId` / `traceId` | `req-...` | Ties events belonging to the same request/trace |
| `operation` / `stage` | `validate`, `db-query` | Identifies which phase failed |
| `errorType` | `java.net.SocketTimeoutException` | Exception class, not just message |
| `message` | Behavioral description | Free of credentials/PII |
| `elapsedMs` | Monotonic-clock duration | Do not confuse with wall-clock timestamp |
| `retryAttempt` | Attempt count if applicable | Reveals timeouts across retry chains |
| `downstream` | Logical service/DB name | Avoids logging URLs containing secrets |

In multi-service production environments, **JSON lines with a consistent schema** are usually easy to query. In this Java SE-only demo, `java.util.logging` with key-value messages avoids external libraries; **it is not a full structured JSON logger**. Logging frameworks like SLF4J/Logback, Log4j 2, or OpenTelemetry instrumentation can be used per system policy. What matters is **schema, security, and correlation**, not mandating a single framework.

### 4.2. Why Do `requestId`, `traceId`, and Exception Cause Chains Matter?

- `requestId` ties together log lines within a service for a single request.
- `traceId`/`spanId` correlate across service boundaries when distributed tracing is configured; **W3C Trace Context** is widely used for propagation.
- **Stack traces** identify the throw site and call stack at failure; **cause chains** separate outer API wrappers from deeper underlying causes.
- Structured `errorType`/error codes support aggregation; filtering purely on the text `"timeout"` easily conflates unrelated causes.
- Client-supplied correlation IDs must be **validated for length and character set** before logging; forbid newlines/control characters to prevent log injection.
- Trace/request fields are not **proof of caller authentication**. Clients can fabricate IDs; identity and authorization must be verified by dedicated security mechanisms.

A log line reading only `"Something went wrong"` without operation, version, timestamp, exception class, or correlation ID is rarely reproducible.

### 4.3. Log the Full Stack Trace, Not Only `getMessage()`

Illustrative example using `java.util.logging`:

```java
try {
    processRequest();
} catch (IllegalStateException ex) {
    logger.log(Level.WARNING,
            "requestId=lab-001 stage=validate outcome=failed", ex);
}
```

This is a **code fragment** assuming `processRequest()`, `logger`, and imports exist; not a standalone program. Passing the `Throwable` lets the logging formatter preserve the stack trace and *Caused by* chain instead of recording only `ex.getMessage()` and losing error structure.

However, **stack traces and cause messages can contain sensitive data**, especially when libraries embed inputs, SQL, or URLs in exception text. Apply classification/redaction policies and avoid re-logging the same exception at every layer. Log an error with full context once at the **responsible handling/reporting boundary**, not in every intermediate method.

### 4.4. Log Levels, Sampling, and Overflow

- **ERROR:** failure impacting a request/operation or needing attention; do not mark every handled retry as ERROR.
- **WARN:** degradation, fallback, timeout, or abnormal condition where the system can still proceed.
- **INFO:** lifecycle events, deploys, permitted config changes, start/stop, incident markers.
- **DEBUG/TRACE:** use sparingly under control; avoid dumping full request bodies or hot-path logs that create CPU/I/O pressure.

Caveats to keep in mind:

- Async logging queues can **drop events** under overload; a missing log does not prove an event never occurred.
- Sampling can drop rare failing requests; prioritize error-trace retention where appropriate within privacy bounds.
- Overly short log rotation/retention can delete evidence before incident triage completes.
- Excessive logging increases disk, CPU, and network egress and can **worsen an active outage**.
- For accurate correlation, include **deployment/build instance** metadata in logs or resource attributes, not only request IDs.
- Synchronize log timestamps, metric timestamps, and JFR event times; do not infer ordering blindly across log ingestion delays.

## 5. Java Flight Recorder (JFR): JVM-Level Evidence

**JFR** records **timestamped events** from the JVM, JDK, and application. It provides the official `jdk.jfr` module/API and the `jfr`/`jcmd` JDK CLI tools. Events can cover **GC, CPU, class loading, compilation, thread scheduling, lock contention, socket/file I/O, heap/allocations, and exceptions**—but **only event types that are enabled and meet threshold/sampling criteria** are recorded.

JFR is especially valuable when application logs say "request timeout" without showing whether threads were **waiting on sockets, waiting on locks, burning CPU, or stalled by GC/OS**.

### 5.1. `default` vs. `profile` Is Not "Low Overhead vs. Zero Overhead"

Two standard built-in configurations:

| Template | Purpose | Appropriate Usage |
| --- | --- | --- |
| `settings=default` | Relatively conservative event set suited for continuous/long-term recording per JDK guidance | Maintain a rolling window and dump on incident |
| `settings=profile` | Captures richer profiling data, generally more detailed | Short, controlled investigations while monitoring overhead and storage |

**Never claim JFR always has zero overhead.** Impact depends on enabled events, thresholds, stack traces, sampling periods, application workload, and storage. Enabling very verbose events or dense stack captures can perturb performance during the very investigation.

Event names, field layouts, and default settings can change across JDK versions. Use `jfr summary`, `jfr metadata`, or JDK Mission Control to **verify which events an actual recording contains**, rather than assuming a template captured everything needed.

### 5.2. Starting JFR at Launch

Example recording with a **fixed-duration profiling window**, suitable for sufficiently long-running apps:

```bash
java -XX:StartFlightRecording=name=incident,settings=profile,duration=2m,filename=incident.jfr -jar service.jar
```

`service.jar` is a hypothetical app name; the command will not run standalone without the file. If the process exits before 2 minutes, output behavior may differ from expectations: align duration with process lifetime and ensure dumping occurs before termination.

Example **rolling recording** configuration at startup:

```bash
java -XX:StartFlightRecording=name=baseline,settings=default,disk=true,maxage=30m,maxsize=256m,dumponexit=true -jar service.jar
```

- `maxage=30m` retains events for the configured rolling time window.
- `maxsize=256m` caps stored recording data per JFR policy; it is not an overall quota for all logs/JVM diagnostics.
- `dumponexit=true` requests dumping on normal JVM shutdown as supported; **do not expect a dump if the OS sends `kill -9` or cgroup OOMKills the process**.
- `settings=default` is a relatively light baseline choice; measure overhead and disk budget under real workloads.

In containers, ensure writable output paths and permissions, bound file sizes, and prevent recordings containing secrets from being uploaded automatically to untrusted destinations.

### 5.3. Starting JFR on a Running JVM via `jcmd`

When permitted to attach to the target process (same host/namespace and supported environment), first confirm the PID. PID **12345** below is purely illustrative; **never** copy it literally—verify the PID of your target service.

```bash
jcmd -l
jcmd 12345 help JFR.start
jcmd 12345 JFR.start name=incident settings=profile duration=2m filename=incident.jfr
jcmd 12345 JFR.check
```

These commands generally work on compatible HotSpot/JDK builds, though `jcmd -l` may **not list processes inside a separate Docker PID namespace**. If attach fails, inspect user/process ownership, container namespaces, and OS policies; do not blindly run as root or disable security controls.

To capture a snapshot while a recording **keeps running**:

```bash
jcmd 12345 JFR.dump name=incident filename=incident-snapshot.jfr
```

In modern JDKs, `JFR.dump` writes a file while **the recording can continue running**. To stop a named recording explicitly (if it has not stopped via `duration`):

```bash
jcmd 12345 JFR.stop name=incident
```

Depending on startup flags, recording name, and JDK version, inspect exact `JFR.stop`/dump behavior via `jcmd 12345 help JFR.stop`. **Never stop an unrelated production recording outside your investigation scope.** Stop recordings cleanly when finished and retain dumps per policy.

### 5.4. Inspecting `.jfr` Files

Current JDK commands:

```bash
jfr summary incident-snapshot.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause incident-snapshot.jfr
jfr metadata incident-snapshot.jfr
```

- `jfr summary` lists **event types, counts, and byte sizes**, quickly verifying whether the recording captured expected data.
- `jfr print --events ...` filters events by name; GC/pause event names vary by collector and JDK version. Seeing zero `jdk.GCPhasePause` events does not prove "zero GC pauses": check template settings, thresholds, recording duration, and event names first.
- `jfr metadata` inspects event schemas inside the recording.
- JDK Mission Control (JMC) supports interactive analysis: timelines, GC/CPU/memory, lock contention, method samples, and event browsers, depending on available events.

**Distinction:** `jfr summary` counts recorded events, not **every occurrence** in the JVM. Disabled events, sub-threshold events, and unsampled events will not appear.

### 5.5. Custom JFR Events: Linking Application Context to the JVM

When an application annotates a subclass of `jdk.jfr.Event` with `@Name("demo.DiagnosticCheckpoint")`, you can record designed fields such as:

- `requestId` (validated and non-sensitive).
- `stage`/`operation`.
- `outcome`/error category.
- Relevant durations or lengths using JFR-supported types.

Advantage: when inspecting the `.jfr` file, application checkpoints align directly with JVM events on the same timeline.

However, **never put raw request bodies, auth tokens, or private customer data into custom JFR fields**. `String` fields on custom events are written as plain diagnostic values, not automatically encrypted as secrets. Version event names and schemas if long-term analysis is required.

## 6. `jcmd`: Reading JVM State from the Right Process at the Right Impact Level

`jcmd` sends diagnostic commands to a JVM supporting the attach mechanism. Available commands depend on JDK/vendor/build; **always verify with `jcmd 12345 help` or `help <command>`** before running critical commands.

| Illustrative Command | Collected Data | Caveat |
| --- | --- | --- |
| `jcmd 12345 VM.version` | Full HotSpot/JDK build | Reads the actual JVM process, not the shell's `java -version` |
| `jcmd 12345 VM.uptime` | JVM uptime | Reveals recent startups/restarts near an incident |
| `jcmd 12345 VM.flags` | Active JVM flags | Some values may be sensitive |
| `jcmd 12345 VM.info` | Comprehensive VM and environment summary | Output volume depends on runtime |
| `jcmd 12345 GC.heap_info` | Summary of heap/GC state | Current snapshot, not heap history or exact live-set size |
| `jcmd 12345 Thread.print -l` | Thread stack traces and lock info | Can take time with huge thread counts; output can be sensitive |
| `jcmd 12345 VM.native_memory summary` | JVM-tracked native memory breakdown | Requires NMT enabled at startup; excludes non-JVM native allocations |
| `jcmd 12345 JFR.check` | Active recordings | Does not output the recorded events themselves |

**Process rule:** run low-impact read commands first. For deadlocks or thread starvation, thread snapshots are appropriate. For memory leaks, class histograms or heap dumps may be needed, yet carry higher overhead, stop-the-world pauses, or very large files; **never** treat heap dumps as the default first step for every error.

### 6.1. The Running JVM Is the Source of Truth for Flags

Running `java -version` in a terminal may reflect only the **shell's** JDK, not the JVM running the service. For a specific Java process, verify:

- PID/JVM build from `jcmd PID VM.version`.
- Active JVM flags from `VM.flags`.
- Command line/process metadata **after scrubbing secrets**, if truly needed.
- Container image ID/tag/digest and service launcher config.
- Actual GC collector and `-Xms`/`-Xmx`/soft max heap values, not merely what you assume deployment applied.

For example, a service on JDK 24 runs generational ZGC by default with `-XX:+UseZGC`, unlike JDK 15 ZGC; you cannot attribute a latency shift solely to app code if the JVM collector mode also changed. **Since JDK 24, non-generational ZGC has been removed**: never instruct learners to pass the removed `ZGenerational` flag.

### 6.2. `VM.system_properties` and `VM.command_line` Carry Exposure Risk

These two commands aid debugging, yet **can expose passwords, API keys, or internal secrets** if the application passed secrets via `-D...` properties or command-line arguments:

```bash
jcmd 12345 VM.system_properties
jcmd 12345 VM.command_line
```

These are **examples of sensitive sources that must be controlled**, not commands to run and upload blindly. Prefer:

- Collecting with authorized access over controlled channels/hosts.
- Redacting at the source or via review before sharing.
- Extracting an **allowlist** of relevant properties when an internal summary is needed.
- Avoiding pasting raw tokens into tickets, CI logs, or unauthenticated diagnostic stores.

### 6.3. Native Memory Tracking Is Not a "Total Memory Monitor"

HotSpot can enable NMT at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

Then inspect:

```bash
jcmd 12345 VM.native_memory summary
```

This works only if the JVM was launched with NMT, and NMT adds **overhead**. NMT tracks HotSpot-managed native memory categories; **it does not measure all native allocations from external libraries**. Combine it with process RSS, cgroup memory, and OS tools.

**Never add up reserved virtual address space and call it RSS.** Some collectors—especially ZGC—reserve virtual address ranges far larger than committed or OS-charged physical memory.

### 6.4. Heap Dumps, Thread Dumps, and Crash Files Carry Different Risks

- **Thread dumps:** can be slow with thousands of threads; reveal stacks and locks, yet capture only one instant rather than a full history of requests.
- **Heap dumps:** can consume significant disk/time and impact latency; can hold passwords, tokens, customer data, and cached payloads. Do not collect without clear justification and protection.
- **Fatal error logs (`hs_err_pid*.log`):** typically contain build details, threads, native stacks, and environment info on JVM crashes; protect as sensitive artifacts.
- **OS core dumps:** can contain virtually all process memory; generate only when needed and authorized.
- **JFR:** generally manageable overhead but never zero; includes operational details and any values written to custom events.
- **Application logs:** high privacy risk if raw payloads or headers are logged.

Prefer the **artifact with the highest diagnostic value and lowest operational/privacy impact**, instead of capturing everything upfront.

## 7. Minimal Yet Useful Environment Snapshot

### 7.1. JVM + Application

Record controlled metadata:

- JVM vendor, version, build, and architecture.
- GC collector/mode and key flags (`-Xms`, `-Xmx`, container awareness, GC logging).
- Service name, build hash, git commit/image digest, and **non-sensitive** feature flags.
- Startup time/uptime, PID within namespace, replica/instance ID.
- Classpath/module path *when relevant*, vetted so no secrets or sensitive paths enter tickets.
- Thread count, heap used/committed/max, request concurrency, allocation rate; record a **timestamp** for every measurement.
- Active agents/instrumentation, as they can add overhead or alter stack traces and JFR events.

### 7.2. OS and Container

- OS/kernel version, architecture, and CPU model when relevant.
- CPU count visible to the JVM (e.g., `Runtime.availableProcessors()`) **is not enough** to describe effective CPU quota/limits in every container; also inspect CPU limits and throttling.
- Container memory limit, current/peak usage, OOM kill counters/events.
- Process RSS/working set, page faults, swap pressure.
- Disk free space/latency, file descriptors, connection limits.
- Network: DNS results, retries/timeouts, interface/route/MTU, upstream status, packet loss—when symptoms involve networking.
- NTP/clock synchronization and timezone for timeline alignment.
- Deployment timestamps, node migrations, autoscaling, liveness/readiness probes, and restart counts.

Cgroup file names and OS commands **differ across cgroup v1/v2, Windows, and container runtimes**; never hard-code one file path as "the only portable measurement." Use your runtime/orchestrator observability and appropriate OS tools.

### 7.3. Choosing Evidence Based on Symptom

| Symptom | Priority Evidence | Additional Checks Required |
| --- | --- | --- |
| **Rising request P99** | Traces, app logs, JFR CPU/thread/I/O events, GC/safepoint logs | CPU throttling, request rate, DB/upstream latency, queues |
| **`OutOfMemoryError: Java heap space`** | JVM heap flags, GC logs, occupancy trends, JFR allocations, controlled heap dump | Live-set/cache retention, memory leaks, load shape |
| **Container OOMKilled** | Cgroup events, RSS, memory limit, native/direct memory, `-Xmx` | Kernel/container logs; Java may have no OOME |
| **Deadlock or thread hang** | Multiple thread dumps, JFR monitor/thread park events, request logs | Lock ordering, blocked vs. waiting vs. I/O |
| **Socket timeouts** | Request/trace logs, JFR socket events, connection pool metrics | DNS, network policy, upstream servers, queueing |
| **High CPU** | Process CPU, JFR execution samples, JIT/GC CPU, OS scheduler | Hot user code paths, GC pressure, background agents |
| **Post-deploy failures** | Before/after build hashes and dependency/runtime versions, release flags, schema/config diffs, error stack traces | Before–after comparison under equivalent workload |
| **Suspected long GC pauses** | GC `-Xlog`, JFR GCPhasePause/GC events, application latency | Separate stop-the-world pauses vs. concurrent cycles vs. OS scheduling |
| **Slow file I/O** | JFR file read/write events, disk metrics, thread states | Disk throughput, storage limits, antivirus/network mounts |
| **Environment-specific behavior** | JDK/build, OS/kernel, cgroups, CPU arch, enabled modules | Container image, allowlisted system properties, timezone |

This is a **collection priority guide**, not a rule that "looking at one event proves the cause." Verify actual workload and system characteristics.

## 8. Runnable Example: Producing Logs, JFR, and Environment Data in Java 15

The program below uses only **standard JDK libraries**, requiring no external dependencies:

1. Writes **pre-selected** environment fields into `environment-demo.txt`.
2. Creates a `java.util.logging.FileHandler` and logs an illustrative failure carrying `requestId`, `stage`, and a **cause chain**.
3. Starts a `jdk.jfr.Recording` using the `default` configuration, enabling the **custom JFR event** `demo.DiagnosticCheckpoint`.
4. Commits the checkpoint alongside the application log, then stops and dumps JFR to `incident-demo.jfr`.
5. Reads back the small JFR file via `RecordingFile.readAllEvents(...)` and confirms the event was recorded.
6. Prints **stable boolean checks**, avoiding hard-coding machine-dependent file sizes, timestamps, or stack line numbers.

**Purpose:** produce a *small verifiable evidence bundle*. This is not a full production logging architecture; real services need structured JSON loggers, trace propagation, log rotation, security/retention controls, managed JFR lifecycles, and infrastructure metadata.

### 8.1. File `DiagnosticEvidenceDemo.java`

Create the file with the exact name:

```java
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.logging.FileHandler;
import java.util.logging.Level;
import java.util.logging.Logger;
import java.util.logging.SimpleFormatter;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Configuration;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class DiagnosticEvidenceDemo {
    @Name("demo.DiagnosticCheckpoint")
    @Label("Diagnostic checkpoint")
    public static final class DiagnosticCheckpoint extends Event {
        @Label("Request ID") public String requestId;
        @Label("Stage") public String stage;
        @Label("Outcome") public String outcome;
    }

    private static void writeAllowlistedEnvironment(Path path)
            throws IOException {
        String summary = "capturedAtUtc=" + Instant.now() + "\n"
                + "javaVersion=" + System.getProperty("java.version") + "\n"
                + "javaVendor=" + System.getProperty("java.vendor") + "\n"
                + "vmName=" + System.getProperty("java.vm.name") + "\n"
                + "osName=" + System.getProperty("os.name") + "\n"
                + "osArch=" + System.getProperty("os.arch") + "\n"
                + "availableProcessors="
                + Runtime.getRuntime().availableProcessors() + "\n"
                + "maxHeapBytes=" + Runtime.getRuntime().maxMemory() + "\n"
                + "gcBeans="
                + ManagementFactory.getGarbageCollectorMXBeans().size() + "\n";
        Files.writeString(path, summary, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        Path log = Path.of("incident-demo.log");
        Path recordingFile = Path.of("incident-demo.jfr");
        Path environment = Path.of("environment-demo.txt");

        Logger logger = Logger.getLogger("demo.DiagnosticEvidenceDemo");
        logger.setUseParentHandlers(false);
        FileHandler fileHandler = new FileHandler(log.toString(), false);
        fileHandler.setFormatter(new SimpleFormatter());
        logger.addHandler(fileHandler);

        try {
            writeAllowlistedEnvironment(environment);
            try (Recording recording = new Recording(
                    Configuration.getConfiguration("default"))) {
                recording.setName("incident-demo");
                recording.enable(DiagnosticCheckpoint.class)
                        .withThreshold(Duration.ZERO);
                recording.start();

                logger.info(
                    "requestId=lab-001 stage=validate outcome=started");

                DiagnosticCheckpoint checkpoint =
                        new DiagnosticCheckpoint();
                checkpoint.requestId = "lab-001";
                checkpoint.stage = "validate";

                try {
                    throw new IllegalStateException(
                            "demo validation failed",
                            new IllegalArgumentException("bad demo input"));
                } catch (IllegalStateException exception) {
                    checkpoint.outcome = "failed";
                    logger.log(Level.WARNING,
                            "requestId=lab-001 "
                            + "stage=validate outcome=failed",
                            exception);
                } finally {
                    checkpoint.commit();
                }
                recording.stop();
                recording.dump(recordingFile);
            }
        } finally {
            logger.removeHandler(fileHandler);
            fileHandler.close();
        }

        long checkpoints = 0;
        for (RecordedEvent event :
                RecordingFile.readAllEvents(recordingFile)) {
            if (event.getEventType().getName()
                    .equals("demo.DiagnosticCheckpoint")) {
                checkpoints++;
            }
        }

        String savedLog =
                Files.readString(log, StandardCharsets.UTF_8);
        String savedEnvironment =
                Files.readString(environment, StandardCharsets.UTF_8);

        System.out.println("logNonEmpty=" + (Files.size(log) > 0));
        System.out.println("requestIdLogged="
                + savedLog.contains("requestId=lab-001"));
        System.out.println("exceptionChainLogged="
                + savedLog.contains(
                    "Caused by: java.lang.IllegalArgumentException"));
        System.out.println("jfrNonEmpty="
                + (Files.size(recordingFile) > 0));
        System.out.println("customCheckpointRecorded="
                + (checkpoints == 1));
        System.out.println("environmentAllowlistWritten="
                + (savedEnvironment.contains("javaVersion=")
                    && savedEnvironment.contains("maxHeapBytes=")));
    }
}
```

### 8.2. Compile and Run

Use a JDK supporting `jdk.jfr` and target Java 15 (such as JDK 17/21/25 from an appropriate vendor):

```bash
javac --release 15 -encoding UTF-8 DiagnosticEvidenceDemo.java
java DiagnosticEvidenceDemo
```

**Exact stdout on a successful run with JFR supported:**

```text
logNonEmpty=true
requestIdLogged=true
exceptionChainLogged=true
jfrNonEmpty=true
customCheckpointRecorded=true
environmentAllowlistWritten=true
```

This program was **compiled with `javac --release 15` and run successfully on OpenJDK 21**; all six boolean checks returned true. `jfr summary incident-demo.jfr` also confirmed exactly **one `demo.DiagnosticCheckpoint` event** in the test recording.

`incident-demo.log` contains timestamps and the stack/cause chain; `environment-demo.txt` contains the allowlisted properties. **Specific values** such as timestamps, JDK version, CPU count, maximum heap, file sizes, and stack line numbers vary across machines, which is why the example does not hard-code them in stdout.

To inspect the recording afterward:

```bash
jfr summary incident-demo.jfr
jfr print --events demo.DiagnosticCheckpoint incident-demo.jfr
```

In PowerShell, `javac`, `java`, and `jfr` above also run directly when the JDK `bin` directory is on `PATH` and the current directory is writable.

### 8.3. Why Not Dump All Environment Variables?

`writeAllowlistedEnvironment(...)` intentionally collects only:

- UTC timestamp via `Instant.now()`.
- Java runtime version/vendor/VM name.
- OS name/architecture.
- CPU count visible to the JVM.
- Maximum heap reported by `Runtime.maxMemory()`.
- Number of `GarbageCollectorMXBean` instances present.

It **does not** call `System.getenv()` or `System.getProperties()` and dump everything. Those two APIs are valid, yet **their return values can contain sensitive data** (especially variables holding tokens, secrets, or endpoint credentials). When expanding the summary, add each field to a **reviewed allowlist**; never ship raw env vars in artifacts sent to third parties.

### 8.4. Why Use `FileHandler` and `logger.log(..., exception)`?

- `FileHandler(log.toString(), false)` creates a fresh log file in the lab directory.
- `logger.setUseParentHandlers(false)` prevents duplicate console output in the demo; production requires proper logger hierarchies, rotation, and centralized collection.
- `SimpleFormatter` writes human-readable logs; messages include `requestId` and `stage` to illustrate correlation. **It does not replace structured JSON logging in production.**
- `logger.log(Level.WARNING, ..., exception)` preserves the exception class, stack trace, and `Caused by`.
- The program uses only **synthetic exceptions containing no secrets**. In real applications, verify whether exception messages/stacks could carry sensitive data.
- `FileHandler.close()` in `finally` flushes and closes the resource after the recording finishes.
- The full log is not printed to stdout to avoid depending on timestamps, locale, or stack line numbers.

### 8.5. Why Configure `Recording` Before `start()`?

Per Javadoc, configuring settings and event types **before starting** keeps the recording consistent and avoids mid-flight configuration changes.

- `Configuration.getConfiguration("default")` uses the standard template for baseline recordings.
- `recording.enable(DiagnosticCheckpoint.class).withThreshold(Duration.ZERO)` ensures the custom event is recorded even when its duration is tiny.
- `checkpoint.commit()` writes the event with `requestId`, `stage`, and `outcome`, linking it with application logs.
- `recording.stop()` followed by `recording.dump(...)` produces an analyzable `.jfr` file.
- `try-with-resources` closes the recording and releases JFR resources.
- `RecordingFile.readAllEvents(...)` is convenient for **small demo files**, **not for loading every event of a multi-GiB production recording into memory**. For large recordings, stream with `RecordingFile`, use `jfr`/JMC, or use bounded analysis pipelines.

**If the runtime lacks JFR** or lacks permission to create recordings/repositories/files, the program may throw an exception. Report that environment condition clearly rather than treating it as a successful capture.

### 8.6. What the Demo Deliberately Does Not Claim

- A recorded custom checkpoint **does not mean** the full request trace was automatically captured in JFR.
- A log file containing `requestId` **does not mean** the request came from an authenticated caller.
- An existing recording file **does not mean** every GC/I/O event was captured; verify enablement, thresholds, and templates.
- `maxHeapBytes` in the environment summary **does not mean** process RSS equals the Java heap maximum.
- The demo exception **does not prove** a real application failed at the same stack.
- Successfully writing the three files **is not** a root-cause diagnosis; it confirms only that **evidence collection** works.

## 9. Properly Capturing and Reading GC Logs in a Performance Incident

When suspecting GC involvement, use **Unified JVM Logging**:

```bash
java -Xlog:gc*,safepoint:file=gc-safepoint.log:time,uptime,level,tags:filecount=5,filesize=20M -jar service.jar
```

`service.jar` is a hypothetical app. This configures rotating GC/safepoint log files as supported by the JDK. Choose tags and levels matching the question at hand, test overhead/disk impact, and protect output files. **Never turn on unbounded debug/trace logging across everything** while the system is already short on CPU or disk.

Analysis questions:

1. **Did a GC cycle/pause coincide with the latency spike?**
2. What was the **pause duration**? Separate stop-the-world pause phases from **concurrent cycle duration**.
3. What were heap used/capacity before and after GC, and is the live-set trend growing abnormally?
4. Are there **allocation stalls** or back-to-back cycles showing the collector cannot keep up?
5. Did CPU/cgroup throttling occur simultaneously? Was GC starved for CPU?
6. Do request latency spikes also occur **outside** GC events?
7. If comparing across a JDK or collector change, are the two configurations genuinely comparable?

**Never infer P99 request latency directly from P99 GC pause times.** Requests also experience I/O, lock contention, queueing, and OS scheduling outside GC. Conversely, short pauses alone do not prove the JVM did not contribute to tail latency.

### Note on JFR GC Events

`jdk.GarbageCollection` records GC operations; `jdk.GCPhasePause` variants describe pause phases when enabled/recorded. Exact event names, fields, and emission depend on JDK, collector, and settings. **Missing events in a JFR file do not prove zero GC occurred**; inspect event settings, recording windows, sampling/thresholds, and GC logs.

## 10. Investigating CPU, Locks, Threads, and I/O Without Blaming Everything on GC

### 10.1. High CPU

**Hypothesis:** hot application code or GC is consuming heavy CPU.

Collect:

- OS/process CPU and cgroup throttling on the same timeline.
- JFR `jdk.ExecutionSample` (if enabled in settings), stack samples, JIT compilation/safepoint events as appropriate.
- Application request rates and top-loaded endpoints.
- GC CPU/cycles/logs to determine collector share.
- Representative CPU profiling if feasible, factoring in overhead.

**Do not conclude "memory leak" solely from high CPU.** High CPU can come from serialization, regexes, cryptography, spin locks, or tight polling loops; a memory leak requires separate evidence of object retention and heap growth.

### 10.2. Thread Hangs / Deadlocks

**Hypothesis:** threads are waiting on locks or deadlocked.

Collect:

```bash
jcmd 12345 Thread.print -l
```

Combine with JFR monitor enter/park events and request logs. If a snapshot shows a thread in `WAITING`, **that alone is not a deadlock**: thread pool workers, queue consumers, and timers wait normally. Inspect interacting threads, lock owners, blocked durations, and **multiple snapshots** to distinguish transient waits from stuck states.

Do not conclude from a single `SocketInputStream.read` frame that the network is "broken": the app may be waiting normally for a slow upstream response or routing issue.

### 10.3. Socket Timeouts and Network Errors

**Hypothesis:** requests fail due to network or upstream issues.

Collect:

- Exception classes/messages/causes, **vetted** hostnames/endpoints, request IDs, and retry counts.
- JFR socket read/write durations when corresponding events are enabled.
- Connection pool occupancy/queueing, DNS lookup latency, and caching behavior.
- Upstream service logs/metrics, server-side latency, firewall/routing, and TCP retransmissions from OS metrics if available.
- Distinguish `connect timeout`, `read timeout`, `pool acquisition timeout`, and application deadlines.

**Never simply bump timeouts** after seeing a `SocketTimeoutException`; locate which hop is slow and evaluate latency/throughput impact.

### 10.4. Heap OOM vs. Container OOMKilled

Two conditions often confused:

- **`OutOfMemoryError: Java heap space`:** the JVM could not allocate within heap bounds under current GC/heap constraints. Inspect GC/heap logs, live set, object retention, allocation rate, and `-Xmx`; take a controlled heap dump when authorized.
- **Container/OOMKilled by cgroup/OS:** total memory charged to the container exceeded its limit; Java may emit no OOME or stack trace because the OS killed the process. Inspect cgroup events, RSS, direct buffers, metaspace, code cache, thread stacks, native allocations, sidecars, and container limits.

**Never assume raising `-Xmx` fixes every OOM.** Increasing heap can trigger container OOMKills even sooner if native overhead remains high.

### 10.5. Failures Appearing Right After a Deploy

Collect:

- Before/after build hashes and dependency/runtime versions.
- Feature flags and configuration diffs **stripped of secrets**.
- Request mix, traffic volume, and deployment/canary split.
- GC/JFR/logs from both the healthy version and the failing version **under comparable workloads**.
- Any changes to OS/container limits, node placement, or JVM builds.

**A rollback reducing errors is strong evidence of correlation with the change**, yet does not pinpoint *which exact line* caused it; investigate code, configs, dependencies, data migrations, and resource quotas.

## 11. Separating Evidence, Hypotheses, and Conclusions

A disciplined diagnostic workflow:

| Step | Question | Example |
| --- | --- | --- |
| **Observe** | What happened, and when? | 5xx rose 10:01–10:03Z |
| **Gather evidence** | Which logs/JFR/metrics confirm it? | 150 request timeouts, CPU throttling increased |
| **Formulate hypothesis** | Which mechanism could explain it? | Overloaded GC, slow upstream, or lock contention |
| **Seek falsification** | What would contradict the hypothesis? | If GC were primary, pauses/stalls should align with the timeline |
| **Test controlled change** | Can one factor vary while holding others steady? | Hold traffic constant, compare CPU quota in staging |
| **Evaluate result** | Is the effect repeatable and above noise? | P99 drops alongside throttling when CPU increases across runs |
| **State bounded conclusion** | What is known vs. unknown? | In environment X, CPU throttling contributed; upstream still needs checking |
| **Remediate and prevent** | How to prevent recurrence? | Quota alerts, load tests, bounded queues, evidence runbook |

### "Same Time" Does Not Mean "Caused By"

Suppose JFR shows a GC event at `10:01:15Z` and a request timed out in the same second. That is not enough to claim "GC caused the timeout":

- The request may already have waited 2 seconds on a DB before GC occurred.
- Throttled CPU can slow **both GC and application threads**.
- A timeout can coincide with GC purely by probability under heavy load.
- JFR event settings/sampling may record only part of the picture.
- Clock skew or log ingestion delays can make separate events appear simultaneous.

To substantiate the hypothesis, inspect **actual pause/stall durations, request span timelines, and CPU/I/O/lock metrics**, verify across multiple events/runs, or run controlled tests.

### "Facts / Inference / Unknowns" Summary Format

In incident reports, clearly separate:

```text
Observed facts:
  - 10:01:10Z–10:03:00Z: timeout rate climbed to 8%.
  - Over the same window: cgroup CPU throttling rose.
  - JFR thread samples show CPU busy in component X.

Hypothesis:
  - CPU starvation contributed to longer request processing times.

Unknowns:
  - Whether upstream DB latency also contributed.
  - Whether raising CPU quota eliminates timeouts at identical load.

Next steps:
  - Compare identical workload and build with higher CPU quota in staging.
  - Inspect DB span durations and JFR CPU/thread samples.
```

This is an **illustrative report structure**, not an actual incident.

## 12. Designing a Sufficient, Non-Bloated "Incident Evidence Bundle"

A logical **bundle** structure for an incident:

```text
incident-042/
  manifest.txt               # incidentId, UTC window, service/version, hashes
  app-logs-redacted.txt      # eventId/requestId/traceId, errors, stack/cause
  jvm-gc.log                 # selected GC/safepoint data
  flight-recording.jfr       # time-bounded recording
  thread-snapshot.txt        # if symptoms involve threads
  environment-allowlist.txt  # JDK, OS, GC flags, resource limits (vetted)
  metrics-summary.csv        # timestamps + latency/CPU/RSS/cgroup metrics
  timeline.txt               # changes, deploys, mitigations, outcomes
  notes.txt                  # hypotheses, evidence, unknowns, safe next actions
```

This is a **logical layout**, not a command to create folders or a mandate to collect every artifact. If an incident is clearly an input validation bug with a clear stack trace, JFR and heap dumps are unnecessary. If you suspect a JVM crash or OOM, heap/native/`hs_err` evidence matters most.

### 12.1. A Reliable Manifest

Record:

- Incident ID, creation timestamp, and UTC window.
- Service/instance/container/pod ID; release/image digest.
- JDK vendor/build, OS/architecture; heap/GC mode and essential configuration.
- File sources, exporting tool versions, and applied redaction rules.
- For each file: **byte size and checksum** (e.g., SHA-256) to detect corruption during transfer.
- Authorized viewers, retention deadline, and storage location.
- **Missing evidence** and reasons: process died, logs rotated, JFR disabled, attach denied.
- Any actions that changed system state during collection.

Checksums verify **copy integrity** against a trusted source; **they do not prove** content accuracy or authorship. When strict chain-of-custody is needed, apply appropriate signing, storage, and audit controls.

### 12.2. Collect Low-Impact Evidence First

A sensible sequence:

1. Confirm PID/instance/release and incident window from monitoring.
2. Save available logs/timestamps and metrics without immediately restarting the process.
3. Check VM version/flags and any active JFR recordings if permitted.
4. Dump a **rolling JFR** or start a short targeted recording.
5. Take thread snapshots when hangs/locks are suspected, mindful of thread counts and overhead.
6. Only when still needed, consider allocation profiling, heap histograms, heap dumps, or native diagnostic ops based on impact.
7. Once core evidence is secured, apply authorized mitigation and log its exact timestamp.
8. Redact, verify permissions, checksum, enforce retention, and share with incident responders.

A **terminated process** cannot be attached to by `jcmd` afterward. When rare errors are anticipated, enabling safe rolling JFR and log rotation proactively is far more effective than trying to start JFR after an incident ends.

## 13. Security Guidance per Artifact

| Artifact | Potential Sensitive Data | Protection Controls |
| --- | --- | --- |
| Application log | Request IDs, user data, URLs, exception messages | Allowlisted fields, redaction, ACLs, retention, access logs |
| GC/safepoint log | Paths, JVM info, memory/CPU patterns | Restricted internal access, bounded volume |
| JFR recording | Command line/JVM props, stack traces, class/thread names, custom event values | Protect as diagnostic dump; no public URLs |
| Thread dump | Class/method names, stack traces, locked monitors, internal state | Authorized readers only |
| Heap dump | Secrets, tokens, private data, cached payloads | Encryption, strict access controls, short retention |
| `VM.command_line` | JVM args/`-D` properties may expose secrets | Do not collect/share unconditionally |
| `VM.system_properties` | Properties may include credentials/paths | Extract only approved properties |
| Environment snapshot | OS/container IDs, internal endpoints, quotas | Allowlist, review, restrict access |
| OS core dump | Full process memory/native internals | Highest sensitivity handling |
| Metrics/traces | Resource attributes, spans, service names/labels | Control cardinality and user data |

When data must be shared externally, prepare a **reviewed and sanitized copy** while keeping originals in access-controlled storage. Even "scrubbed" artifacts can leak details via stack names or metrics; review the resulting output carefully.

Never run `jfr print --json` and ingest the unvetted output into a centralized store if the recording contains protected information.

## 14. Common Mistakes in Java Diagnostics

| Mistake | Why the Conclusion Is Wrong or Risky | Correction |
| --- | --- | --- |
| Seeing `OutOfMemoryError` and raising `-Xmx` immediately | May be growing live set/leak, native/container pressure, or non-heap OOM | Check exact OOME type, heap/GC, cgroups/NMT first |
| Seeing a GC event near a timeout and blaming GC | Correlation is not causation | Compare pause/stall durations, request spans, and CPU/I/O |
| Logging only `ex.getMessage()` | Loses stack trace and cause chain | Log exception objects safely at the boundary |
| Logging raw request bodies / `Authorization` headers | Leaks credentials/PII | Allowlist/redact and test against log injection |
| Printing all of `System.getenv()` | Environment variables may hold secrets | Collect an allowlist and review |
| Running `java -version` and assuming it is the service's JVM | Shell and service may use different JDKs | Capture `jcmd PID VM.version` and deployment evidence |
| Having a `.jfr` file and assuming it has all events | Settings, thresholds, and windows may omit events | Run `jfr summary`/`metadata` and cross-check logs |
| Omitting recording timestamps | Cannot align with the incident window | Record UTC window and process uptime |
| Enabling trace-level `-Xlog` everywhere | Heavy I/O/disk overhead and data bloat | Choose specific tags/levels, rotation, and load-test impact |
| Taking `GC.heap_dump` by default | Heavy memory/disk/pause impact and leaks private data | Use only with a clear hypothesis and authorization |
| Pasting `VM.system_properties` directly into tickets | Can expose `-Dsecret` properties | Vet and allowlist first |
| Treating missing JFR events as "event never happened" | Sampling, disabled events, thresholds, or process exit | Check settings, duration, and GC/app logs |
| Running `jcmd` on the wrong process/container | Captures wrong artifact or impacts wrong service | Verify PID/namespace/service before running |
| Using 1-minute metrics to conclude no 300 ms spike occurred | Coarse sampling hides brief spikes | Use event-level/JFR/tracing with matching granularity |
| Restarting before collecting anything | Destroys heap, threads, and JFR ring buffers | Capture available evidence safely before mitigation |
| Calling any `WAITING` thread a deadlock | Thread pools and queues wait normally | Check lock owners, multiple snapshots, and JFR |
| Equating RSS with `-Xmx` | Native memory and virtual reservations differ from heap | Combine OS/cgroup metrics with heap/NMT |
| Comparing JDK 15 and JDK 24 ZGC without noting mode | Collector changed; JDK 24 has only generational ZGC | Document build/flags/collector mode |
| Discarding bad runs or outliers | Selection bias hides rare failures | Keep raw data and investigate anomalies |
| Changing JVM flags while rolling back code simultaneously | Cannot tell which change fixed the issue | Record actions and verify cleanly |
| Deleting JFR/logs right after triage | Prevents re-verifying RCA | Retain per policy with checksums/manifests |
| Presenting a hypothesis as a proven fact | Ignores alternative explanations | State evidence, uncertainty, and next verification test |

## 15. Pre-Conclusion Checklist

- [ ] Identified **incident ID, environment, service/instance, UTC start/end**, and impact?
- [ ] Recorded **JDK vendor/build**, application version/commit/image, and GC mode/flags of the **actual process**?
- [ ] Preserved logs with error classes, stacks, cause chains, and request/trace IDs without leaking secrets?
- [ ] Do log files have rotation, retention, and source timestamps covering the incident window?
- [ ] If JFR is used, chose `default` vs. `profile` intentionally with awareness of thresholds/sampling and cost?
- [ ] Verified recording contains expected event types via `jfr summary`/`metadata`, not merely file existence?
- [ ] Aligned **JFR timestamps, application logs, and metrics** to the same clock/window?
- [ ] Collected CPU quota/throttling, process RSS/container limits, and heap/GC data when symptoms involve resources?
- [ ] Verified PID/container namespace and attach permissions before running `jcmd`?
- [ ] Avoided collecting unvetted `VM.system_properties` / `VM.command_line`?
- [ ] Distinguished **GC pauses**, **concurrent GC work**, **thread blocking**, **I/O waits**, and **request latency**?
- [ ] Tagged evidence **before vs. after restart/rollback/deploy** to avoid mixing states?
- [ ] Documented **missing evidence** and limits of conclusions whenever an artifact was unavailable?
- [ ] Considered at least **one competing hypothesis** and a measurement to distinguish it from the primary one?
- [ ] Assessed operational impact, access controls, and retention for thread dumps, heap dumps, JFR, and crash files?
- [ ] Stated conclusions with confidence calibrated to the evidence, avoiding "certain" without proof?
- [ ] Recorded **remediation actions, verification results, and recurrence prevention**?
- [ ] Considered staging with equivalent CPU/memory/traffic if the issue reproduces only under production load?
- [ ] Confirmed all tools and JVM flags are supported on the target JDK rather than copied from legacy docs?
- [ ] Stored the evidence bundle **securely**, shared strictly by authorization with proper retention?

## 16. Official and Current Documentation

- **Oracle JDK 25 — Diagnostic Tools**: overview of `jcmd`, JFR, and troubleshooting workflow: https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html
- **Oracle JDK 25 — `jcmd` command**: `VM.version`, `VM.flags`, `Thread.print`, `GC.heap_info`, `JFR.start/dump/check/stop`, and impacts: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html
- **Oracle JDK 25 — `jfr` command**: `summary`, `metadata`, `print`, `scrub`, and handling recordings: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html
- **Oracle JDK 25 — Java command**: `-XX:StartFlightRecording` and Unified Logging `-Xlog`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle JDK 15 — `jdk.jfr.Recording`**: `enable/start/stop/dump/close` API: https://docs.oracle.com/en/java/javase/15/docs/api/jdk.jfr/jdk/jfr/Recording.html
- **Oracle JDK 15 — `jdk.jfr.Event`**: custom event types, fields, `commit`, and `shouldCommit`: https://docs.oracle.com/en/java/javase/15/docs/api/jdk.jfr/jdk/jfr/Event.html
- **Oracle JDK 15 — `jdk.jfr.consumer.RecordingFile`**: reading small recordings / streaming: https://docs.oracle.com/en/java/javase/15/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html
- **Oracle JDK 15 — `java.util.logging.Logger` / `FileHandler`**: logging with `Throwable` and file handler: https://docs.oracle.com/en/java/javase/15/docs/api/java.logging/java/util/logging/Logger.html and https://docs.oracle.com/en/java/javase/15/docs/api/java.logging/java/util/logging/FileHandler.html
- **Oracle JDK 25 — Flight Recorder API Programmer's Guide**: recording configurations, custom events, and data: https://docs.oracle.com/en/java/javase/25/jfapi/
- **Oracle JDK 25 — Troubleshooting Guide**: evidence collection workflow, crashes, memory, and diagnostic tools: https://docs.oracle.com/en/java/javase/25/troubleshoot/
- **OpenJDK JEP 377 — ZGC production since JDK 15**: https://openjdk.org/jeps/377
- **OpenJDK JEP 490 — Remove Non-Generational ZGC in JDK 24**: https://openjdk.org/jeps/490
- **W3C Trace Context**: standard for propagating trace identity across distributed components: https://www.w3.org/TR/trace-context/

**Conclusion:** before attributing a Java fault to GC, the JVM, application code, or infrastructure, **collect application logs with correlation and cause chains, JFR covering the target window, real-process JVM/OS/container metadata, and an aligned incident timeline**. Protect evidence with **appropriate access controls, retention, and redaction**. Then formulate **testable hypotheses, cross-check sources, and state remaining unknowns**. This discipline prevents guesswork "fixes" and remains directly applicable to Java 15+ and all actively maintained JDKs.