# Testing and Optimization — JFR Events, Metadata, and Incomplete Recordings (Java 11+)

## Learning Objectives

**JDK Flight Recorder (JFR)** helps developers and operations teams investigate JVM behavior using **events**. However, a `.jfr` file opening successfully, containing metadata, or holding some events **does not mean every expected activity was completely captured**.

During a performance investigation, a dangerous logical fallacy is:

> "I do not see `jdk.SocketRead` or custom event `demo.Detail` in the recording, so that activity never happened."

This conclusion can be false because **the event type was not enabled, a threshold or period filtered events out, the recording did not cover the right time window, older data was evicted due to maxage/maxsize, stack info was not collected, overload/write errors occurred, schema versions mismatched, or the recording was corrupted/truncated**.

This lesson belongs to the **Testing and Optimization** group, focusing on **JFR events, metadata, and incomplete recordings**, using standard **Java 11** APIs that remain applicable on modern JDKs. Main topics:

1. Distinguish four levels of data quality: **file readability**, **metadata correctness**, **event presence**, and **coverage sufficiency for the investigation question**.
2. Understand `@Name`, `@Label`, `@Description`, `@Category`, `@DataAmount`, `@StackTrace` metadata and the `EventType`/`ValueDescriptor` APIs.
3. Distinguish **an event type having metadata** from **an event instance actually being recorded**.
4. Know how to use `Recording`, `EventSettings.withThreshold`, `withStackTrace`, and `RecordingFile` to produce and test files.
5. Understand common reasons a recording misses events, fields, stacks, or time ranges.
6. Distinguish **a valid file with insufficient coverage** from **a truncated/corrupted unparseable file**.
7. Write and run `JfrCoverageDemo.java` compatible with **Java 11**, covering a full file, a filtered-events file, and a truncated JFR header.
8. Build a test matrix and runbook when relying on JFR to conclude performance findings or root causes.
9. Optimize JFR collection overhead without blindly sacrificing critical evidence.
10. Clearly separate **what was observed** from **what cannot yet be proven**.

**Special Note:** use only knowledge/practices that remain valid today. The Java code compiles with `javac --release 11`; do not mix in post-Java-11 APIs such as `RecordingFile.write(Path, Predicate)` (added in Java 19), do not rely on legacy commercial JFR flags, and do not assume all CLI/JMC features behave identically across every JDK.

---

## 1. Four Levels of "Completeness" to Distinguish

A JFR file can be **structurally valid** yet **insufficient to answer a business question**. Evaluate across multiple layers:

| Inspection Layer | Question | PASS Example | Limitation |
| --- | --- | --- | --- |
| **1. File integrity / readability** | Is the file valid JFR format and readable by the parser? | `new RecordingFile(file)` reads all events cleanly | Does not prove all expected events were captured |
| **2. Metadata / schema** | Are type names, field names, types, labels, and units as expected? | `demo.Request`, field `bytes` has `@DataAmount(BYTES)` | Schema can appear even when zero instances were recorded |
| **3. Observed events** | Which event instances actually exist in the file? | 1 `demo.Request` and 1 `demo.Detail` present | Does not prove every emitted event reached the file |
| **4. Coverage / fitness for purpose** | Did the file cover **the right process, time, settings, requests, and evidence sources**? | All begin/end/business IDs per contract within the target time window | Requires cross-checking external sources like metrics/traces/logs |

**File parses cleanly ≠ complete recording.** The parser verifies structural/format readability; it cannot know whether a request ran outside the capture window, an event was filtered by threshold, or a parent event was never committed.

**Metadata present ≠ event occurred.** `RecordingFile.readEventTypes()` reports the **event types described in the recording**. To know instance counts, you must **count `RecordedEvent`s** by type name and time window.

**Missing event ≠ no activity.** During incident analysis, use states such as **INSUFFICIENT_EVIDENCE / UNKNOWN_COVERAGE** instead of turning `count=0` into a causal claim.

## 2. What Is Event Metadata and Why Test It?

A custom JFR Event has a **schema** describing the meaning of recorded values:

```java
@Name("demo.Request")
@Label("Business request")
@Description("One completed request, no personal data")
@Category({"Learning", "Coverage"})
@StackTrace(true)
static final class Request extends Event {
    @Label("Request ID")
    String requestId;

    @Label("Payload bytes")
    @DataAmount(DataAmount.BYTES)
    long bytes;

    boolean success;
}
```

This declaration belongs **inside an outer class**. The complete runnable program appears in Section 8.

### Key Annotations

| Annotation | Purpose | Verification |
| --- | --- | --- |
| `@Name("demo.Request")` | Type identifier used when enabling/filtering | `EventType.getName()` |
| `@Label("Business request")` | Human-readable label | `EventType.getLabel()` |
| `@Description` | Describes semantics/recording conditions | `EventType.getDescription()` |
| `@Category` | Groups events by category | `EventType.getCategoryNames()` |
| `@DataAmount(BYTES)` | `long` field carrying byte units | `ValueDescriptor.getContentType()` / `getAnnotation(DataAmount.class)` |
| `@StackTrace(true)` | **Default** for stack capture | Can be overridden via `EventSettings` |

**Note:** metadata is descriptive. `@DataAmount(BYTES)` does **not** convert 4096 bits into 512 bytes; code must record **exact raw values matching the unit**. `@StackTrace(true)` is only a default; a recording can toggle stack capture separately, and `getStackTrace()` can still return `null`.

### Why Validate Metadata Before Reading Fields?

A consumer writing:

```java
long bytes = event.getLong("bytes");
```

works only if that event type has a `bytes` field of type `long`. Reading a nonexistent or wrong-typed field throws `IllegalArgumentException`; if code silently swallows that error, the analysis loses data without warning.

Safeguards:

- Filter by `event.getEventType().getName()`.
- Verify schema via `EventType.getFields()` or `event.hasField("bytes")`.
- Check `ValueDescriptor.getTypeName()`, `getContentType()`, and unit annotations when values drive calculations.
- Never hardcode **numeric event type IDs** as stable identifiers across JVMs or recording files.
- Explicitly version schemas when changing field names, units, or event semantics.

### Do Not Misinterpret Metadata of Filtered Events

A type registered with the JVM can appear in file metadata even when zero instances were recorded due to settings. Thus **never use `readEventTypes()` alone to claim an event occurred**.

Conversely, if a file **lacks** an expected type, you cannot conclude the application lacks that class: the recording may not have enabled it, may have run on a different JVM, or no events occurred in that interval.

## 3. Why a Valid Recording Can Still Miss Events

### 3.1. Event Not Enabled

JFR contains many event types; not all are enabled in every profile. A recording might enable custom `demo.Request` while disabling `demo.Detail` or `jdk.SocketRead`.

```java
recording.enable(Request.class).withThreshold(Duration.ZERO);
// If the application wants Detail, enable that type with appropriate settings.
```

This is an illustrative snippet requiring `Recording recording` and class `Request`.

**Consequence:** the business request genuinely ran, yet the event type was disabled → zero instances in the file.

### 3.2. Event Filtered by Threshold

For **duration events**, `EventSettings.withThreshold(Duration)` drops events shorter than the threshold:

```java
recording.enable(Detail.class)
        .withThreshold(Duration.ofDays(1));
```

If a `Detail` runs for 15 ms, it **does not meet the 1-day threshold**, so it is omitted from the fixture. This produces a **well-formed file** with **zero `Detail` event instances**.

**Crucial point:** calling `detail.commit()` in source code **does not guarantee** the event appears in the file. Settings are part of the capture contract.

Similarly, `@Threshold` on the event class sets a default; `Recording.enable(...).withThreshold(...)` governs the recording's active settings and can override that default.

### 3.3. Sampling or Periods Do Not Capture Every Occurrence

Sampled/periodic events such as CPU/execution samples or allocation samples provide only **samples**. A method absent from execution samples is not proven never to have run. Never treat sample counts as **exact method call counts** or total allocated bytes when the event is sampled.

Periodic events depend on the configured `period`; time windows shorter than the period may contain zero samples.

**Do not assume one guessed "sampling rate" applies to all JFR events.** Read each event's metadata, settings, and JDK docs; `commit()` custom events, duration events, periodic events, and sampled events have distinct semantics.

### 3.4. Recording Covers the Wrong Time Window

A common sequence:

```text
12:00:00  Request A starts
12:00:01  Request A finishes
12:00:03  JFR recording starts
12:00:05  JFR recording dumps incident.jfr

File is valid. Request A falls outside the captured window.
```

`RecordingFile` has no way to reconstruct events that happened **before the recording started**. In reports, record the recording's **actual start/stop times** alongside the incident window. For live-recording dump snapshots, never confuse **dump time** with **start time**.

### 3.5. Data Retention Bounded by `maxage`/`maxsize`

JFR supports age- and size-based retention. `Recording.setMaxAge(Duration)` and `setMaxSize(long)` can cause **older chunks to be evicted from the disk repository** when limits are exceeded. The snapshot remains readable, yet omits history beyond retention.

```java
recording.setMaxAge(Duration.ofMinutes(5));
recording.setMaxSize(64L * 1024 * 1024);
```

This snippet uses Java 11 APIs. This is a **retention cap**, not a promise to "retain 5 full minutes of every event under any workload". With high event rates and small `maxsize`, effective history can be much shorter. Never leave retention unbounded in production without managed storage.

### 3.6. Disk/Memory Buffers, Crashes, and Data Loss

JFR collects data through buffers/chunks. During certain failures, data sitting in memory buffers may **not yet be flushed to disk**; crashes, power loss, I/O errors, or repository constraints can leave gaps. Some runtimes/tools can detect or report lost data, yet **do not assume every missing event leaves an exact diagnostic marker**.

When someone sends a file after an incident:
- Ask whether it was produced via **normal dump, dump-on-exit, crash recovery, or manual copy**.
- Check JVM logs, disk write errors, dump timestamp, and remaining repository/chunks.
- Verify whether the file parses and has metadata/events in each interval.
- Cross-check sequences/expected counts against application logs/metrics.
- Never treat a readable file as proof that all buffers flushed.

### 3.7. Event Not Committed

A custom event is recorded only when application logic actually calls **commit** under matching settings. Code example:

```java
Request event = new Request();
event.begin();
doOperation();
event.end();
// Missing event.commit()
```

This is an illustrative snippet (classes/methods to be defined). **Without `commit()`**, expect zero event instances in the file. On failure paths, exiting before `commit` also loses data.

In production, place `end/commit` in `finally` where appropriate, recording outcome/error codes while avoiding sensitive data.

### 3.8. Wrong JVM or Service Instance

A gateway may route a request to a different service instance than the JVM running JFR. Never correlate two recordings solely by thread ID or matching timestamps; **thread IDs are meaningful only within a single JVM**. Always record provenance: service, instance/node, JDK version, PID if relevant, recording ID/name, and time range.

## 4. Three JFR File States Not to Confuse

| State | Example | Consumer Observes | Right Conclusion |
| --- | --- | --- | --- |
| **Readable, has required data** | `demo.Request` + `demo.Detail` present in fixture | Parse PASS, schema PASS, counts PASS | Sufficient for this contract test |
| **Readable, missing event instance** | `demo.Detail` filtered by 1-day threshold | Parse PASS, Request schema PASS, Detail count 0 | File is valid, yet **coverage is insufficient** if Detail is required |
| **Truncated/corrupted file** | Only first 16 bytes of `.jfr` file | Constructor/parser rejects with `IOException` in fixture | Cannot use file as valid recording; obtain another copy/chunks/backup |

**Distinguish clearly:**
- "Missing metadata" is a **schema** question, not automatically a binary file corruption.
- "Missing events" is an **occurrences and coverage** question; the file may still be completely valid.
- "Broken file" is a **format/I/O** readability question. A file truncated elsewhere can fail at a different stage or still yield some readable chunks depending on tool/version; **never claim all truncations fail identically**.

### The Parser Is Not a Full Audit Tool

`RecordingFile.readAllEvents(file)` or `RecordingFile.readEvent()` reads events **present in the file**, with no way to know "the app intended to emit 10,000 events yet only 9,998 arrived" without external expected counts or an application-designed sequence/correlation protocol.

Thus strong tests require an **expected event contract**, not merely "file has > 0 events".

## 5. Java 11 APIs Needed for Testing

### 5.1. Creating a Controlled Recording

```java
try (Recording recording = new Recording()) {
    recording.setToDisk(true);
    recording.enable(Request.class)
            .withThreshold(Duration.ZERO)
            .withStackTrace();
    recording.enable(Detail.class)
            .withThreshold(Duration.ZERO)
            .withoutStackTrace();

    recording.start();
    // Emit events via begin/end/commit.
    recording.stop();
    recording.dump(file);
}
```

This is an illustrative snippet requiring `Request/Detail` classes and `Path file`. The complete program in Section 8 defines all of them.

- `setToDisk(true)` configures the recording to persist to the disk repository; requires write permission and disk space.
- `enable(Class)` selects the specific custom event type.
- `withThreshold(Duration.ZERO)` reduces the risk of short fixtures being filtered out.
- `withStackTrace/withoutStackTrace` toggles stack capture per type.
- `start/stop/dump` bounds a controlled time window and writes the file.

**Do not equate** `Recording.dump(file)` with stopping a recording: the API allows dumping while active; in the fixture, we intentionally call `stop` before `dump` to capture a stable snapshot.

### 5.2. Reading Metadata via `readEventTypes()`

```java
try (RecordingFile reader = new RecordingFile(file)) {
    for (EventType type : reader.readEventTypes()) {
        if ("demo.Request".equals(type.getName())) {
            System.out.println(type.getLabel());
            for (ValueDescriptor field : type.getFields()) {
                System.out.println(field.getName());
            }
        }
    }
}
```

Illustrative snippet requiring `Path file` and imports. `readEventTypes()` lists only **schemas described in the file**. **To determine instance counts, you must read events**.

### 5.3. Reading Events One by One and Counting

```java
try (RecordingFile reader = new RecordingFile(file)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent e = reader.readEvent();
        String name = e.getEventType().getName();
        if ("demo.Request".equals(name)) {
            // Safely read fields, increment request count.
        }
    }
}
```

Never call `readEvent()` when `hasMoreEvents() == false`, as the API may throw `EOFException`. `IOException` can also occur if the file is corrupted or hits an I/O error mid-read.

### 5.4. When to Use `readAllEvents()`?

`RecordingFile.readAllEvents(Path)` is convenient for **small** test files. The Java 11 Javadoc warns it is **not intended for reading large files**. Multi-gigabyte files can exhaust the consumer's heap if loaded entirely into a `List`.

For large files, use `hasMoreEvents/readEvent`, filter by type and time window, and retain counters/aggregates; if indexing is needed, build a memory-bounded structure. **If a streaming loop still adds every event to a `List`, the memory risk remains.**

### 5.5. `RecordedEvent` and Null Fields

Current methods:
- `getEventType().getName()` — event type name.
- `getStartTime()/getEndTime()/getDuration()` — time interval.
- `getThread()` — may be `null`.
- `getStackTrace()` — may be `null` if stack capture was disabled.
- `getString("requestId")` / `getLong("bytes")` / `getBoolean("success")` — only when schema defines fields of matching types.
- `hasField("name")` — check before reading fields across schema versions.

**Null stack differs from missing event.** A `demo.Request` event can be recorded with full payload yet lack a stack trace if stack capture was disabled. In tests, never turn "stack unavailable" into "event missing"; track two separate quality indicators.

## 6. Validating Metadata and Units with `ValueDescriptor`

Given field:

```java
@Label("Payload bytes")
@DataAmount(DataAmount.BYTES)
long bytes;
```

Metadata API can verify:

```java
for (ValueDescriptor field : type.getFields()) {
    if ("bytes".equals(field.getName())) {
        DataAmount annotation = field.getAnnotation(
                DataAmount.class);
        boolean unitOkay =
                "jdk.jfr.DataAmount".equals(field.getContentType())
                && annotation != null
                && DataAmount.BYTES.equals(annotation.value());
    }
}
```

This is an illustrative snippet requiring `EventType type` and imports. The complete program verifies these conditions.

### Why Validate Units?

A dashboard might format bytes as **MiB** or Mbps as **bits**; if an event schema switches `bytes` to `bits` while keeping the same field name or stale metadata, numbers will be misread even though the file parses cleanly.

Similarly:
- `@Timespan(Timespan.MILLISECONDS)` for durations stored in a custom field.
- `@Timestamp(Timestamp.MILLISECONDS_SINCE_EPOCH)` for epoch-millisecond timestamps.
- `@Percentage` for fractional ratios, e.g., 0.75 = 75%.

**Annotations do not auto-convert raw values.** This is a **data-quality** check that must be tested independently of event counts.

### Schemas Can Change Across JDK/App Versions

Built-in JVM event types and fields can vary across JDKs/vendors/versions. Never assume a Java 11 field exists identically in every newer release. For custom events, renaming/retyping/redefining a field breaks the application contract.

When a consumer reads multiple files:
1. Identify types by **name**.
2. Inspect the actual fields present in the file.
3. Use `hasField/getFields` to validate schema.
4. Map type/version into the analysis model.
5. If a required field is missing, report **SCHEMA_MISMATCH** rather than silently defaulting to 0 or empty string.
6. For optional fields, handle null/absence deliberately.
7. Include JDK/vendor/app version in analysis outputs.

## 7. Turning "Sufficient Recording" Into a Test Contract

Before writing a parser or dashboard, define the **minimum coverage contract** for each use case.

Fixture example:
- Every valid recording contains exact **one** `demo.Request` with `requestId="test-001"`.
- The request has `bytes=4096` and `success=true`.
- Schema `demo.Request` carries `@Label("Business request")`.
- Field `bytes` carries `@DataAmount(BYTES)`.
- Request stack traces are enabled and contain frames in the fixture.
- In **full** mode, there is exactly **one** `demo.Detail`.
- In **filtered** mode, there are exactly **0** `demo.Detail` events because the recording sets a 1-day threshold.
- A truncated-header file must be rejected by the parser in the negative test.
- Never use counts of unrelated built-in JVM events as invariants; they vary across JDKs.

**Note:** "filtered" here is **intentional omission** to test the mechanism, not corruption. What the analysis proves is that **Detail was not recorded in the file**. We know **the cause in the fixture** because our code set the threshold; on an external file, you cannot infer that cause without settings/logs proving it.

### Statuses to Use in an Analysis System

| Status | Description | Action |
| --- | --- | --- |
| `READABLE_COMPLETE_FOR_CONTRACT` | File parses PASS, schema/expected events/interval PASS | Proceed with analysis |
| `READABLE_INCOMPLETE_COVERAGE` | File parses PASS yet lacks required events/time span/sequence | Warn and seek additional sources |
| `SCHEMA_MISMATCH` | Required fields/types/units mismatch | Version-map or fix producer |
| `INVALID_OR_UNREADABLE` | Parser throws `IOException`/unsupported format | Find reliable snapshot/chunks/backup |
| `UNKNOWN_COVERAGE` | Missing expected counts/settings/recording interval | Do not assert completeness |
| `PARTIAL_EVIDENCE` | Data exists for a subset, missing some types | Attach confidence level and bound conclusions |

No single Java 11 API `recording.isCompleteForMyBusinessQuestion()` exists; these statuses are **application conventions** you must implement yourself.

## 8. Complete Java 11 Program: Two Valid Files + One Corrupted Header

`JfrCoverageDemo.java` uses **standard Java 11 JFR APIs**. It:

1. Defines `demo.Request` and `demo.Detail`.
2. Creates a **full** file: enables both types with threshold 0.
3. Creates a **filtered** file: Request threshold 0, Detail threshold **1 day**, while code still commits a short Detail.
4. Opens each file via `RecordingFile`; checks Request metadata, byte unit, business fields, stack trace, and instance counts.
5. Creates a third file from the **first 16 bytes** of the full file as an incomplete JFR header.
6. Verifies the parser rejects the corrupted file with `IOException`.
7. Prints **10 deterministic result lines** after all assertions pass.
8. Deletes temporary files on exit; uses `deleteOnExit()` on the corrupted input to avoid transient Windows file-locking errors after parse failure.

**Run only in a test environment.** The code contains no personal data, requires no database/network, and uses no external libraries.

### 8.1. File `JfrCoverageDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Arrays;
import jdk.jfr.Category;
import jdk.jfr.DataAmount;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.ValueDescriptor;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class JfrCoverageDemo {
    @Name("demo.Request")
    @Label("Business request")
    @Description("One completed request, no personal data")
    @Category({"Learning", "Coverage"})
    @StackTrace(true)
    static final class Request extends Event {
        @Label("Request ID") String requestId;
        @Label("Payload bytes")
        @DataAmount(DataAmount.BYTES) long bytes;
        boolean success;
    }

    @Name("demo.Detail")
    @Label("Optional detail")
    static final class Detail extends Event {
        String stage;
    }

    static final class Check {
        int requests;
        int details;
        boolean schema;
        boolean stack;
    }

    private static void record(Path file, boolean includeDetails)
            throws Exception {
        try (Recording recording = new Recording()) {
            recording.setToDisk(true);
            recording.enable(Request.class)
                    .withThreshold(Duration.ZERO).withStackTrace();
            recording.enable(Detail.class)
                    .withThreshold(includeDetails
                            ? Duration.ZERO : Duration.ofDays(1))
                    .withoutStackTrace();
            recording.start();

            Request request = new Request();
            request.requestId = "test-001";
            request.bytes = 4096L;
            request.begin();

            Detail detail = new Detail();
            detail.stage = "decode";
            detail.begin();
            Thread.sleep(15);
            detail.end();
            detail.commit();

            request.success = true;
            request.end();
            request.commit();
            recording.stop();
            recording.dump(file);
        }
    }

    private static Check inspect(Path file) throws IOException {
        Check check = new Check();
        try (RecordingFile reader = new RecordingFile(file)) {
            for (EventType type : reader.readEventTypes()) {
                if (!"demo.Request".equals(type.getName())) continue;
                boolean fieldOkay = false;
                for (ValueDescriptor field : type.getFields()) {
                    if (!"bytes".equals(field.getName())) continue;
                    DataAmount amount = field.getAnnotation(DataAmount.class);
                    fieldOkay = "jdk.jfr.DataAmount".equals(
                            field.getContentType())
                            && amount != null
                            && DataAmount.BYTES.equals(amount.value());
                }
                check.schema = "Business request".equals(type.getLabel())
                        && fieldOkay;
            }
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                String name = event.getEventType().getName();
                if ("demo.Request".equals(name)) {
                    check.requests++;
                    if (!"test-001".equals(event.getString("requestId"))
                            || event.getLong("bytes") != 4096L
                            || !event.getBoolean("success")) {
                        throw new AssertionError("Wrong event payload");
                    }
                    check.stack = event.getStackTrace() != null
                            && !event.getStackTrace().getFrames().isEmpty();
                } else if ("demo.Detail".equals(name)) {
                    check.details++;
                }
            }
        }
        return check;
    }

    public static void main(String[] args) throws Exception {
        Path full = Files.createTempFile("jfr-full-", ".jfr");
        Path filtered = Files.createTempFile("jfr-filtered-", ".jfr");
        Path broken = Files.createTempFile("jfr-short-header-", ".jfr");
        broken.toFile().deleteOnExit();
        try {
            record(full, true);
            record(filtered, false);
            Check a = inspect(full);
            Check b = inspect(filtered);
            if (a.requests != 1 || a.details != 1
                    || !a.schema || !a.stack
                    || b.requests != 1 || b.details != 0
                    || !b.schema || !b.stack) {
                throw new AssertionError("Coverage test failed");
            }

            Files.write(broken, Arrays.copyOf(Files.readAllBytes(full), 16));
            boolean rejected = false;
            try (RecordingFile reader = new RecordingFile(broken)) {
                while (reader.hasMoreEvents()) reader.readEvent();
            } catch (IOException expected) {
                rejected = true;
            }
            if (!rejected) throw new AssertionError("Invalid JFR accepted");

            System.out.println("full.requests=" + a.requests);
            System.out.println("full.details=" + a.details);
            System.out.println("full.schemaValid=" + a.schema);
            System.out.println("full.stackPresent=" + a.stack);
            System.out.println("filtered.requests=" + b.requests);
            System.out.println("filtered.details=" + b.details);
            System.out.println("filtered.schemaValid=" + b.schema);
            System.out.println("filtered.fileReadable=true");
            System.out.println("truncatedHeaderRejected=" + rejected);
            System.out.println("allChecks=PASS");
        } finally {
            Files.deleteIfExists(full);
            Files.deleteIfExists(filtered);
            // Invalid-header input can remain briefly locked on Windows.
            // deleteOnExit handles it after the JVM exits.
        }
    }
}
```

### 8.2. Compiling and Running

Save the file with the exact name `JfrCoverageDemo.java`, then run in a dedicated directory:

```bash
java -version
javac --release 11 -encoding UTF-8 JfrCoverageDemo.java
java JfrCoverageDemo
```

**Verified exact output** (after compiling with `--release 11` on a modern JDK):

```text
full.requests=1
full.details=1
full.schemaValid=true
full.stackPresent=true
filtered.requests=1
filtered.details=0
filtered.schemaValid=true
filtered.fileReadable=true
truncatedHeaderRejected=true
allChecks=PASS
```

**Tests executed successfully.** Every assertion runs before `allChecks=PASS`. If metadata, counts, payload, stack trace, or parser behavior violate fixture expectations, the program throws instead of printing fake results.

**Verification scope:** `javac --release 11` proves the code uses Java-11-compatible APIs and classfile targets. The test run executed on a **modern JDK**; if your system commits to a Java 11 runtime, run separately on an **actual JDK 11** in CI. Do not cite a newer JDK runtime pass as proof of running on JDK 11.

### 8.3. Why Is the Filtered File Still Readable?

In `record`, both Request and Detail are created and committed. However:

```java
recording.enable(Detail.class)
        .withThreshold(Duration.ofDays(1));
```

causes **Detail's 15 ms duration** to fall below the threshold. Consequently:

- `filtered.requests=1`: Request is saved.
- `filtered.details=0`: Detail fired in code, yet was filtered out of the recording.
- `filtered.schemaValid=true`: Request metadata remains valid.
- `filtered.fileReadable=true`: the file still parses cleanly.

**What you CANNOT do:** look solely at `filtered.details=0` and conclude "the decode stage never ran". In the fixture it ran and called `commit()`, yet was filtered out by the threshold.

### 8.4. Why Is Passing Metadata Insufficient?

`full.schemaValid=true` and `filtered.schemaValid=true` check:
- Type `demo.Request` has label `Business request`.
- Field `bytes` has content type `jdk.jfr.DataAmount`.
- Annotation specifies unit `BYTES`.

That proves **Request's schema is right**, not that the whole recording is complete. The filtered file still lacks Detail. Thus run **two independent assertion groups**: schema and event coverage.

### 8.5. Why Is Stack Presence Checked Separately?

`full.stackPresent=true` and the matching flag in the filtered file confirm Request captured a stack trace. Yet a valid event can have `getStackTrace()==null` when stacks are disabled or unavailable. In production, an **absent stack** may be a gap for call-path analysis without being a missing event.

Never hardcode **stack frame counts** or line numbers: they vary with JDK, compiler optimizations, and runtime call stacks.

### 8.6. What Does the Corrupted File Simulate?

The code executes:

```java
Files.write(broken,
        Arrays.copyOf(Files.readAllBytes(full), 16));
```

This creates a file retaining only the first 16 bytes, short of a complete JFR header. In the fixture, `RecordingFile` rejects it with `IOException`, yielding `truncatedHeaderRejected=true`. This tests **the parser rejecting corrupted input**.

**Do not assume:** that every 16-byte/16-KiB truncation or tail corruption throws **the exact same exception**, or that a truncated file can be "repaired" by appending zero bytes. JFR uses chunks and structural metadata; recovery depends on surviving valid chunks and version-matched tooling.

**Windows note:** on corrupted JFR headers, a parser path can briefly keep the file locked after an exception in the same process. The demo calls `deleteOnExit()` on the corrupted test file to avoid failing immediate cleanup; running in a dedicated test directory and cleaning up on process exit remains good practice.

### 8.7. Why Not Print File Paths, Byte Counts, or JVM Events?

The program deliberately prints **stable invariants** and avoids asserting:
- Exact JFR file size.
- Current PID or timestamps.
- Ordering of all JVM background events.
- Counts of `jdk.CPULoad`/GC/ThreadSleep outside fixture control.
- Stack frame contents or line numbers.
- Bytes buffered to disk prior to dump.

This is a sound pattern for reliable, repeatable tests on JDK 11+.

## 9. Truncated/Corrupted JFR Files and Recoverability

When an `incident.jfr` fails to open, never immediately **patch bytes** by guessing. Distinguish:

1. File does not exist or read permission denied.
2. File starts with non-JFR bytes or is truncated inside the header.
3. File format/version is unsupported by the current JDK's parser.
4. File contains some complete chunks plus an incomplete trailing chunk.
5. File is readable yet **misses older chunks** due to retention or a partial snapshot window.
6. JVM/process crash left buffers/chunks unflushed.

**Action plan:** obtain extra snapshots/backups if available, keep the original **read-only**, check JDK/tool versions, inspect GC/JFR/JVM logs, and check whether the repository still holds chunk files.

### The `jfr` CLI Tool for File Inspection

For valid files:

```bash
jfr summary incident.jfr
jfr metadata incident.jfr
jfr print --events demo.Request incident.jfr
```

- `summary`: aggregated event types and occurrence counts.
- `metadata`: schema/type/field annotations in tool format.
- `print`: instances matching the event filter.

A file lacking `demo.Request` may simply mean the app did not define that type. Never mistake an empty filter output for a parser error.

### `jfr assemble` and Chunk Recovery

JDK versions shipping `jfr assemble` can **assemble complete JFR chunks** from a repository into an analyzable file:

```bash
jfr assemble /path/to/jfr-repository recovered.jfr
```

**Precondition:** compatible **chunk files must actually still exist**. This command cannot resurrect events dropped by threshold, uncommitted, sampled out, or overwritten by retention. Incomplete chunk files like `.part` may be skipped during assembly depending on tool/version behavior.

Check `jfr help assemble` or your JDK's CLI docs; never assume identical syntax or recovery capabilities across versions. **Never overwrite the original** while attempting recovery.

### Security

JFR recordings can contain stack traces, class/method names, paths, thread names, and custom event fields. Open files only from **trusted sources**, bound file size/I/O/memory, and avoid sharing raw recordings containing secrets/PII. The Java 11 `RecordingFile` Javadoc advises using only trusted files. Never upload customer incident recordings to third-party tools if policy forbids it.

## 10. Detecting Missing Data Using a Business Contract

If a request passes through three stages A → B → C, custom events can record:

```text
demo.RequestStart(requestId=req-42)
demo.Stage(requestId=req-42, stage=A, seq=1)
demo.Stage(requestId=req-42, stage=B, seq=2)
demo.Stage(requestId=req-42, stage=C, seq=3)
demo.RequestEnd(requestId=req-42, success=true)
```

This is **an illustrative schema**, not built-in JFR event names or output from the program in Section 8.

If a file holds only `seq=1` and `seq=3`, there is a **coverage gap** against the contract. Possible causes include:
- Event B was never committed due to a code path or exception.
- B was filtered by threshold/settings.
- B was emitted in **another JVM**.
- Recording was interrupted at that moment.
- B genuinely did not execute due to business branching.
- Consumer filter missed B's schema/type.
- Event resided in a chunk evicted by retention.

**Separate two questions:** "Are events missing relative to the **expected protocol**?" and "Why are they missing?". A sequence gap proves missingness relative to the contract **if the protocol guarantees every sequence**, yet **does not by itself identify root cause**.

### Provenance Manifest to Aid Analysis

Attach to the file or record in the collection system:

| Field | Example | Why |
| --- | --- | --- |
| Application/service version | `reservation-api 2.5.1` | Identifies custom schema |
| JVM vendor/build | `OpenJDK ...` | Built-in JFR event schemas can change |
| JVM/process identity | Instance/node/process identifier | Prevents mixing files |
| Recording ID/name | `Incident-2026-...` | Identifies snapshot |
| Start/stop/dump interval | UTC instants | Verifies time coverage |
| Event settings | enabled/threshold/period/stack trace | Explains missing events |
| Retention | maxage/maxsize, disk mode | Signals older data may be evicted |
| File size/hash | SHA-256 + byte length | Verifies transport/storage integrity |
| Expected counts/IDs | Business-level counters | Cross-checks coverage |
| Privacy classification | Data sensitivity / retention owner | Access control and retention limits |

**A file hash verifies integrity during storage/transfer when you have the reference hash.** It does not prove events filtered prior to dumping were captured. Storing expected business counters must also avoid sensitive IDs.

## 11. Checking Recording Time Window, Thresholds, and Retention

### Time

JFR events expose `getStartTime()/getEndTime()` as `Instant`. When analyzing:
- Filter events to the exact incident range in UTC.
- Distinguish **event duration** from when the snapshot file was dumped.
- An event can start before a dump and end after a filter cutoff; use **overlap** rules rather than comparing `startTime` alone.
- When merging files across JVMs, clock skew can make display order differ from causal order.
- Never use chunk file order to conclude sequential business execution.

### Retention

- `Recording.setMaxAge(Duration)`: limits data age in the disk repository.
- `Recording.setMaxSize(long)`: limits retained data size.
- `setToDisk(false)` may retain only data bounded by memory buffers/runtime rolling policies; do not mistake it for guaranteed full history.
- In production, `maxage/maxsize` are resource safeguards, not a "100% complete" promise.
- If an incident fell outside the retained window, consult other logs/metrics rather than extrapolating from the file.

### Threshold/Period/Stack

- Type enabled with a large threshold → many duration events omitted.
- Periodic event with bounded sampling interval → does not observe every instant.
- Stack trace disabled → events keep payloads yet lack call paths.
- Changing settings mid-recording creates time spans with differing detail levels.
- Multiple concurrent recordings on one JVM have separate settings; save context and understand effective active settings.
- In performance tests, increasing detail/stack capture adds overhead and can perturb the latency being measured.

**Do not apply the same completeness criteria to all event types.** For `demo.Request`, where every request emits an event, compare against business counters. For `jdk.ExecutionSample`, check sample coverage/period and statistical sufficiency rather than matching samples 1:1 to method calls.

## 12. Optimizing Recording Without Losing Critical Evidence

The goal is not "enable every event, threshold 0, unlimited full stacks"; that spikes CPU, disk, overhead, and data-exposure risks.

A tiered strategy:

### Tier 1 — Low-Overhead Baseline

- Choose appropriate settings such as `default`.
- Keep core JVM health/GC/CPU events needed for monitoring.
- Emit business events at reasonable rates with compact fields and bounded cardinality.
- Enforce explicit retention/disk quotas.
- Record a minimal metadata contract.

### Tier 2 — Incident Sampling / Thresholds

- When symptoms appear, enable extra event types/thresholds targeting the active question.
- For lock/I/O durations, use meaningful thresholds to curb volume overhead.
- For tail latency, attach safe IDs to **custom slow-request events**.
- For CPU sampling, treat results as **statistical evidence**.
- Enable stack traces only for event types and phases that truly need them.

### Tier 3 — Time-Boxed Deep Diagnostics

- Use `profile` or targeted configurations for short windows.
- Monitor recorder overhead (CPU/disk/memory) against baseline.
- Store raw files per policy with restricted access.
- Revert to baseline settings after the incident.
- Run QA on file integrity and coverage before acting on findings.

### Optimizing Producer Code

Avoid computing expensive payload fields when an event is disabled or below threshold:

```java
Request event = new Request();
event.begin();
doOperation();
event.end();

if (event.shouldCommit()) {
    event.requestId = safeId;
    event.bytes = computeObservedBytes();
    event.success = true;
    event.commit();
}
```

This is an **illustrative snippet**, with `doOperation/safeId/computeObservedBytes` defined by the application. Never use `shouldCommit()` to replace mandatory audit logging: JFR is a performance diagnostic system, not a sole source of truth for compliance/audit/business transactions.

**Caution:** high thresholds create coverage gaps if downstream analytics expect an event per request. For 100% business-level auditing, use a reliable transactional/logging system with suitable semantics rather than custom JFR events alone.

## 13. Common Pitfalls and How to Handle Them

| Assumption / Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| "The file parses, so the recording is complete." | Parser does not verify all expected events | Define coverage contract and expected counts |
| "The type is in metadata, so the event occurred." | Type descriptor differs from event instance | Count matching `RecordedEvent`s |
| "No event means no activity." | Could be disabled/threshold/period/out-of-window | Check settings and external sources |
| "Calling `commit()` guarantees the event is present." | Settings can filter it, or recording wasn't running | Verify enable/threshold/interval |
| "Null stack means the event is missing." | Stack capture may be disabled | Separate payload and stack coverage |
| "`getThread()==null` means file corruption." | JVM-wide events can lack a thread | Null-safe parsing |
| "`hasField` is unneeded because schemas never change." | JDK/app versions evolve schemas | Validate metadata/version |
| "GC event type exists, so GC paused." | Metadata is not an occurrence | Inspect actual GC pause events and durations |
| "CPU sample count = method call count." | Sampling is not full tracing | Interpret statistically, not as exact counts |
| "Missing events mean the recording is corrupted." | File can be valid yet filtered | Classify as readable-incomplete |
| "Corrupt headers can be fixed by padding zero bytes." | JFR binary/chunk metadata is complex | Preserve original, look for chunks/backups |
| "All truncated files throw the exact same error." | Error depends on truncation point/tool | Assert only on controlled fixtures |
| "`jfr assemble` recovers threshold-filtered events." | Only assembles surviving chunks | Never promise recovery of unrecorded data |
| "Recording stopped because we dumped it." | Dump does not stop recording | Check lifecycle and intervals |
| "`maxage=5m` always keeps a full 5 minutes." | `maxsize`, churn, and chunks can shorten history | Monitor actual retention |
| "Just call `readAllEvents` on large files." | Can OOM the consumer | Stream with `hasMoreEvents/readEvent` |
| "Numeric type IDs match across JVMs." | Type IDs can vary | Key off event name/schema |
| "A stack trace reveals the entire distributed request." | Stack shows one thread/event call path | Propagate explicit trace IDs/context |
| "JFR always flushes everything on JVM crash." | In-memory data/chunks can be lost | Cross-check repository/logs |
| "Turn on all stacks/events just to be safe." | CPU/disk/privacy overhead | Configure by hypothesis and budget |
| "JFR can replace a business audit trail." | JFR lacks transactional exactly-once semantics | Use proper audit/logging |
| "Seeing correlation means root cause." | Overlapping time does not prove causation | Correlate threads/stacks/metrics/traces |

## 14. Investigation Workflow for a Suspected Incomplete JFR Recording

**Step 1 — Verify the source.** Correct service JVM, process, node/container, JDK build, incident window? You may be opening a file from another replica.

**Step 2 — Verify format.** Use `jfr summary` or `RecordingFile`. On parse failure, keep the original read-only and search repository chunks/backups. Never open untrusted files.

**Step 3 — Inspect metadata.** `jfr metadata`/`readEventTypes()`; are expected types, fields, and units present? Note JDK/vendor/app schema versions.

**Step 4 — Count instances.** Filter by `getEventType().getName()`, time window, and correlation IDs if available. Build an expected vs. observed table.

**Step 5 — Check settings.** Enabled state, threshold, period, stack setting, recording start/stop, maxage/maxsize, disk mode, and JFC profile.

**Step 6 — Separate missing schema from missing occurrences.** A type can appear in metadata with 0 events; the two gaps require different fixes.

**Step 7 — Inspect the writer/producer.** Did the custom Event run begin/end/commit? Do exception paths skip commit? `isEnabled`/`shouldCommit`? Did other threads/JVMs emit it?

**Step 8 — Check gaps.** Timestamps, sequence numbers, request IDs, chunk intervals; data may be missing due to filtering, retention, or crashes. Flag insufficient data instead of filling in zeros.

**Step 9 — Correlate external systems.** Distributed tracing, structured logs, counters, metrics, GC logs, incident timelines. JFR is one source of evidence, never the sole source.

**Step 10 — State confidence-scoped conclusions.** Record observed facts, missingness hypotheses, verified settings, and data limits. On incomplete files, state **which questions can still be answered** and which remain UNKNOWN.

**Step 11 — Optimize safely.** Change thresholds/periods/stacks only once you know which events are needed; re-measure overhead and coverage in load tests.

**Step 12 — Security and retention.** `.jfr` files can hold internal/sensitive details; enforce permissions, delete test/backup files per policy, and keep versions/hashes/traces needed for reproduction.

## 15. Automated Testing and CI Strategy

Test across multiple layers rather than merely asserting `Files.exists("result.jfr")`:

### A. Positive Recording

- Custom event type enabled with threshold 0.
- Producer calls `commit()`.
- File parses completely.
- Metadata labels/units match the contract.
- Exact event counts and raw field values match.
- Stack trace present if required by fixture.
- Timestamps fall within the recording interval.

### B. Valid File with Filtered Event

- Event type `Detail` enabled with a very high threshold.
- Producer still commits `Detail`.
- Recording dumps into a valid JFR file.
- Business `Request` is still recorded.
- `Detail` count equals 0.
- Consumer reports **READABLE_INCOMPLETE_COVERAGE** if `Detail` is contract-required.
- Never reports `INVALID_OR_UNREADABLE`.

### C. Binary Corrupted Input

- Create a truncated-header file in a sandbox.
- `RecordingFile` must reject per fixture.
- Code never turns `IOException` into an empty event list.
- Never modifies original files or fabricates missing data.
- Test cleanup must work on Windows/Linux after parser errors.

### D. Schema Mismatch

- Rename or retype a field in a newer event version (deliberate separate test).
- Parser must detect the missing required field.
- Never silently substitute 0 or empty string.
- For optional fields, consumer enforces a clear default policy and metadata validation.
- Never misassign bytes/milliseconds/percentage units.

### E. Coverage / Time-Window Test

- Emit events before start, during recording, and after stop — require only in-window events.
- When `maxage/maxsize` are set, verify against the effective retention window.
- Across multiple JVMs, never join solely on thread ID.
- Across async boundaries, propagate correlation IDs through custom stages; never expect built-in JVM events to carry request IDs automatically.

### F. Performance Test

- Measure overhead with stack/threshold/event-type settings toggled under identical workload.
- Track CPU, RSS, file size, disk I/O, and dropped-event signals if exposed by runtime.
- Ensure JFR collection itself does not distort P99 beyond measurement tolerance.
- Under high load, verify percentiles/coverage rather than trusting averages alone.

### G. Cross-JDK Test

- Compile targeting `--release 11` and run on JDK 11 runtime if that is a supported baseline.
- Also test on the production JDK.
- Avoid events/JFR tools added only in newer versions when targeting Java 11.
- Built-in event schemas can differ, so check them upfront.
- Newer JFR binary formats may be unreadable by older readers; verify producer/consumer version compatibility.

## 16. Practice Exercises

**Exercise 1.** `readEventTypes()` includes `demo.Detail`. Is that enough to conclude Detail was recorded at least once? **No.** Read instances and count them.

**Exercise 2.** File has 1 Request and 0 Detail, with no parser errors. Is the binary file definitely corrupted? **No.** Detail could have been thresholded/disabled or uncommitted.

**Exercise 3.** Code calls `detail.commit()` while the recording uses a 1-day threshold and the event lasted 15 ms. Outcome? **No Detail recorded** in the fixture.

**Exercise 4.** Does `full.schemaValid=true` prove the file contains all business events? **No.** Schema validation is independent of coverage.

**Exercise 5.** Does `getStackTrace()==null` mean the entire event is missing? **No.** The event may be recorded without stack capture.

**Exercise 6.** Is `getLong("bytes")` safe on an event type lacking a `bytes` field? **No**; check type/`hasField`/metadata.

**Exercise 7.** Does `@DataAmount(BYTES)` convert bits to bytes automatically? **No.**

**Exercise 8.** A file truncated to its first 16 bytes is rejected by the parser. Can you fix it by appending zeros and trusting zero data loss? **No**; find a valid snapshot or surviving chunks.

**Exercise 9.** Should you call `RecordingFile.readAllEvents` on multi-GB files? **No**; use streaming/aggregation.

**Exercise 10.** A recording sets `maxage=5m` and a tiny `maxsize`. Are you guaranteed all 5 minutes of events? **No.** Retention depends on size and event volume.

**Exercise 11.** A request finished before `recording.start()`. Can it be found in this file? **No**, unless another recording started earlier.

**Exercise 12.** A file contains event metadata yet 0 instances. Can you conclude the activity never occurred? **No.**

**Exercise 13.** Does `jfr assemble` recover events dropped by a threshold? **No.**

**Exercise 14.** Does `JFR.dump` stop a recording? **No.** `JFR.stop` ends it.

**Exercise 15.** A custom event carries `requestId` from service A; does built-in `jdk.ThreadSleep` automatically carry that `requestId`? **No.** Correlate via thread/time and propagated context.

**Exercise 16.** If CPU sampling never captures method X, can you conclude X never ran? **No**, sampling is not exhaustive counting.

**Exercise 17.** When schema switches `bytes` to `payloadBits` while the dashboard still reads bytes, what should happen? **Detect `SCHEMA_MISMATCH`**, handling versioning and units explicitly.

**Exercise 18.** Why might a post-crash recording miss final events? Data may still sit in unflushed buffers or incomplete chunks.

**Exercise 19.** Why avoid enabling unbounded full stacks on all production events? CPU/disk/overhead/privacy costs and retention pressure.

**Exercise 20.** What must be confirmed before claiming `0` GC events means the JVM performed no GC? **Correct JVM, recording interval, enabled events, settings, thresholds, retention, and file integrity**.

### Checklist Before Trusting a JFR Recording

1. Right JDK build and JVM/process/node/time window?
2. File parses cleanly with no I/O or corruption errors?
3. Type metadata/fields/units match the contract?
4. Event instance counts and IDs counted from events, not inferred from type list?
5. Enabled/threshold/period/stack settings verified?
6. Recording start/stop/dump and retention window valid?
7. Checked for null `getThread()/getStackTrace()`?
8. Treated missing events as UNKNOWN rather than no-activity?
9. Handled corrupted/truncated-header files?
10. Controlled `readAllEvents` vs. streaming and memory/I/O quotas?
11. Cross-checked external counters/traces/business events?
12. Audited writer commit/failure paths?
13. Monitored dropped/lost data signals if supported by runtime?
14. Handled multi-JVM/cross-version differences and schema evolution?
15. Collected JFR within acceptable overhead and security budgets?
16. Preserved original file, manifest, and provenance for the incident?
17. Tested on an actual Java 11 runtime if the app targets Java 11?

## 17. Official References

- [Oracle Java SE 11 — jdk.jfr package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): custom events, metadata, recording settings.
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): enable/start/stop/dump, maxage/maxsize/toDisk.
- [Oracle Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): threshold, stack, period.
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): begin/end/commit/shouldCommit.
- [Oracle Java SE 11 — EventType](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html): event names/labels/categories/field metadata.
- [Oracle Java SE 11 — ValueDescriptor](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/ValueDescriptor.html): field types/content types/annotations.
- [Oracle Java SE 11 — DataAmount](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/DataAmount.html): BYTES/BITS content type.
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): `readEventTypes`, `hasMoreEvents`/`readEvent`, `readAllEvents`, I/O/format errors, and trust warning.
- [Oracle Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): start/end/duration/thread/stack/fields.
- [Oracle Java SE 11 — RecordedObject](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `hasField`/`getString`/`getLong` and typed field access.
- [Oracle Java SE 25 — JFR consumer package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): recording reader API remains current.
- [Oracle Java SE 25 — jfr command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): summary/metadata/print/assemble/disassemble, modern tool documentation.
- [Dev.java — JFR parse/print/chunk tools](https://dev.java/learn/jvm/monitoring-troubleshooting/monitoring/jfr/): chunk files, assemble, and incomplete fragment limits.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR in OpenJDK since Java 11.
- [JDK Mission Control](https://openjdk.org/projects/jmc/): inspecting event timelines, stacks, CPU, GC, and schemas.
- [Oracle Java SE 24 — RecordingFile](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reference for newer API differences (`write(...)` added in Java 19; not used in Java 11 examples).

**Conclusion:** **Valid JFR file ≠ complete events ≠ accurate metadata ≠ sufficient coverage for a conclusion**. When using JFR for testing/optimization or incident investigation, independently verify **file structure, schema, event instances, settings, and time windows**. A threshold-filtered event yields a completely valid file lacking evidence; a truncated header makes the file unreadable. Establish a coverage contract, verify with `RecordingFile/EventType/ValueDescriptor`, correlate producer behavior with external data, and manage sampling, retention, overhead, and privacy.