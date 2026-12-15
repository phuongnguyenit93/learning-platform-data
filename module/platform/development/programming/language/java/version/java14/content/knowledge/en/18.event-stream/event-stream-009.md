# Opening Only Trusted JFR Files and Repositories with EventStream

## 1. Lesson Objectives

`jdk.jfr.consumer.EventStream` allows a Java application to receive **Java Flight Recorder (JFR)** events, including reading an existing recording file and monitoring a repository containing JFR data. However, not every `.jfr` file or repository-like directory is data that should be fed straight into a reader.

Current Java API documentation specifies two critical requirements:

- For **`EventStream.openFile(Path file)`**: open only **recording files from trusted sources**.
- For **`EventStream.openRepository(Path directory)`**: open only **trusted disk repositories**.

This is the **safe-usage contract of the API**. When code receives a path from an upload, HTTP parameter, CLI, message queue, or another account, the path itself **does not prove the data source is trustworthy**. A file with a `.jfr` extension or one that parses successfully is **not automatically trusted** either.

**Version:** The `EventStream` API has existed since Java 14, and warnings to open only trusted files/repositories remain in Java 17, 21, and 26 documentation. This lesson uses **Java 17+** examples, without relying on Security Manager as the primary protection mechanism or using obsolete legacy techniques.

**Core idea:** control **data provenance and write permissions on the file/repository before opening**, while bounding processing costs and protecting sensitive information. Do not treat checking extensions or catching `IOException` as a substitute.

## 2. Three Ways to Create EventStream and Trust Boundaries

Factory methods to distinguish:

| API | Data Source | Key Points |
| --- | --- | --- |
| `EventStream.openFile(Path file)` | An existing **JFR recording file** | Stream starts by default at the first event in the file; open only files from trusted sources |
| `EventStream.openRepository(Path directory)` | A **JFR disk repository** specified by `Path` | Open only trusted repositories; starts by default from the next event flushed by Flight Recorder |
| `EventStream.openRepository()` | Repository of the **current JVM** | Takes no external path; starts by default from the next flushed event |

These methods may throw `IOException` if the source cannot be opened or read. After creating the stream, call `onEvent(...)` to register callbacks and `start()` or `startAsync()` to consume events. Use **try-with-resources** to close the stream.

Structural example using a trusted file:

~~~java
// Example inside a method; "trustedFile" is managed by the application.
try (var stream = EventStream.openFile(trustedFile)) {
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEventType().getName());
    });
    stream.start(); // reads until the file source finishes processing
}
~~~

This is an **illustrative snippet**, not a standalone file with `main`. It assumes `trustedFile` was supplied by a trusted configuration source; the code does not accept an arbitrary `Path` from callers. The file might not contain `jdk.CPULoad` events, so the callback will not necessarily run.

### How Does a Recording File Differ from a Repository?

A **recording file** is typically a file exported or dumped from JFR for replay, such as `diagnostic.jfr`. With `openFile`, the reader starts at the beginning of the file by default and ends when data is exhausted.

A **repository** is a storage area holding **JFR chunks** used for ongoing JFR recording/consumption. It does not mean an arbitrary folder containing a few `.jfr` files. When using `openRepository(Path)`, the application may interact with a storage area actively being written and updated. Therefore, **permissions to modify contents inside the repository** matter throughout the stream's lifetime.

Zero-argument `openRepository()` is a natural choice if you want to monitor the **current JVM's** repository. However, it does not automatically turn event fields into validated data for all purposes: the application must still handle values and events per its own contract.

## 3. “Trusted Source” Must Be Understood Concretely

**Trust is not a property of a filename.** When deciding to read JFR data, you must know:

1. **Who created the recording?** A JVM managed by your own system, an authorized operations team, or a stranger uploading a file?
2. **Who can modify the file or repository?** Only a service account/ops team, or a directory writable by many users?
3. **Where did the path come from?** A file ID looked up against a server-side allowlist, or an arbitrary path supplied by a request?
4. **Is there a trusted chain of custody?** Was the file transferred over an authenticated channel and stored in a managed area, or is it a link/attachment of unknown origin?
5. **Can the source change after checking?** If an untrusted process has write access or can replace the path, checking before opening is insufficient.
6. **Is content access appropriate?** Recordings may contain details about classes, methods, threads, paths, configurations, or fields written by the application into JFR events.

A source can generally be considered **appropriate for a demo** when the program **creates** the recording itself in the same process and reads back the file it just produced. In production, trust must rest on **ownership, filesystem controls, access permissions, creation workflow, and transport**, rather than a directory name.

Examples that are **insufficient as proof of trust**:

- Having a `.jfr` extension or a JFR-like header.
- `Files.isRegularFile(path)` and `Files.isReadable(path)` succeeding.
- Having a path starting with a string prefix such as `"/opt/jfr"`.
- The file being smaller than a size limit.
- Running `EventStream.openFile(path)` without seeing an exception.
- Renaming or copying the file into a directory named `trusted` while external writers can still modify it.
- Having a SHA-256 hash downloaded **alongside the file from the very same untrusted source**. Such a hash only confirms contents match a value declared by that same sender; it does not authenticate the source.

Those checks may serve as **supporting safeguards**, but they do not establish a trust boundary. In particular, a JFR file is **binary data** decoded by a parser; ingesting untrusted binary data must be evaluated like any other unvalidated external input.

## 4. Threat Model: What Can Happen When Opening Untrusted Sources?

You do not need to assert that a specific file exploits a known vulnerability to treat an untrusted source as dangerous. Risks to design defenses against include:

| Risk to Consider | Scenario |
| --- | --- |
| Altered/corrupted data | File is truncated, byte-modified, or malformed; reading may fail or misrepresent expectations |
| Resource exhaustion | Oversized files, excessive events, complex metadata, or long-lived streams can exhaust CPU, RAM, or I/O |
| Path redirection | User-supplied path points elsewhere via `..`, symbolic links, or equivalent filesystem mechanisms |
| Repository with untrusted writer | Chunks/contents can be added, deleted, or replaced while the consumer is reading |
| Event data misinterpreted by the app | Callbacks read fields/events with mismatched schemas; event contents flow into logs, queries, or uncontrolled APIs |
| Observation data leakage | Recordings can reveal sensitive runtime information; unrestricted user reading is also an access-control issue |
| Unsafe callback behavior | Callbacks perform complex processing, I/O, or log arbitrary event contents, exposing the application |

These are **risk classes to address in design**, not a claim that every untrusted file exploits a specific JVM vulnerability. The foundational rule remains: **do not pass untrusted data into APIs whose documentation requires trusted sources**.

For business workflows that **must** accept externally supplied JFR files, do not hand them directly to a high-privilege consumer. Build a dedicated, security-reviewed **ingestion pipeline**: source control, access control, isolation, resource quotas, and retention policies. No single `normalize()` call or extension check turns arbitrary external recordings into safe parser input.

## 5. Java 17+ Program #1: Create a Recording Yourself and Reopen Your Own File

In this example:

- The Java process itself creates a test directory and file.
- `jdk.jfr.Recording` records a custom event.
- `recording.dump(ownFile)` exports the JFR file.
- `EventStream.openFile(ownFile)` reads **the exact file just created**.
- A named callback verifies the `sequence=7` field.
- `try-with-resources` closes both recording and stream; `finally` cleans up demo files.

Create the file **`TrustedJfrFileDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class TrustedJfrFileDemo {
    @Name("lesson.TrustedInput")
    static class TrustedInput extends Event {
        int sequence;
    }

    public static void main(String[] args) throws Exception {
        Path ownDirectory = Files.createTempDirectory("jfr-owned-demo-");
        Path ownFile = ownDirectory.resolve("created-locally.jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.enable(TrustedInput.class).withoutThreshold();
                recording.start();

                TrustedInput event = new TrustedInput();
                event.sequence = 7;
                event.commit();

                recording.stop();
                recording.dump(ownFile);
            }

            AtomicInteger received = new AtomicInteger();
            AtomicReference<Throwable> callbackFailure = new AtomicReference<>();

            try (EventStream stream = EventStream.openFile(ownFile)) {
                stream.onEvent("lesson.TrustedInput", event -> {
                    if (event.getInt("sequence") != 7) {
                        throw new AssertionError("Unexpected sequence");
                    }
                    received.incrementAndGet();
                });
                stream.onError(callbackFailure::set);
                stream.start();
            }

            if (callbackFailure.get() != null) {
                throw new AssertionError(
                        "Callback failed", callbackFailure.get());
            }
            if (received.get() != 1) {
                throw new AssertionError(
                        "Unexpected count " + received.get());
            }
            System.out.println("recordingOwnedByThisProcess=true");
            System.out.println("trustedEvents=" + received.get());
            System.out.println("verifiedSequence=7");
        } finally {
            Files.deleteIfExists(ownFile);
            Files.deleteIfExists(ownDirectory);
        }
    }
}
~~~

Compile and run on JDK 17+ with JFR:

~~~bash
javac --release 17 -encoding UTF-8 TrustedJfrFileDemo.java
java TrustedJfrFileDemo
~~~

**Stdout verified on Java 17:**

~~~text
recordingOwnedByThisProcess=true
trustedEvents=1
verifiedSequence=7
~~~

### Explaining the Example's Trustworthiness

**Origin:** the file comes from a `Recording` controlled by the code itself; it is **not** an uploaded file or an arbitrary request-supplied path. This test illustrates building a data source with traceable **provenance**.

**Demo limitation:** `Files.createTempDirectory(...)` here creates a test file and cleans it up automatically, rather than recommending that **every temp directory** is a trusted production storage zone. Depending on OS, directory ACLs/permissions, runtime accounts, and other processes, protection must be evaluated separately. In real systems, choose a service-managed directory with appropriate permissions.

**`Recording.dump(ownFile)`** generates a recording from the process's own data, and **`EventStream.openFile(...)`** feeds that recording into the reader. Thus we know who created the file and when it is used. `onEvent("lesson.TrustedInput", ...)` processes only the defined custom event type. `stream.start()` runs synchronously to the end of the file; afterward, the program verifies count and field value.

**`onError(...)`** captures errors thrown in stream callbacks so callback failures are reported clearly instead of silently leaving a missing count. The program also checks `received == 1` and throws `AssertionError` if mismatched.

**Do not misinterpret:** this example running successfully **does not prove** arbitrary `.jfr` files are safe. It only proves a **create → record → dump → open → verify** flow with a self-controlled test source.

## 6. Do Not Accept Arbitrary Paths: Use Approved Identifiers

In an application handling requests such as:

~~~text
GET /recordings/view?id=baseline
~~~

a better design than `GET /recordings/view?path=/arbitrary/location/file.jfr` is:

1. The caller sends a **logical identifier** such as `baseline` or `incident`.
2. The server checks that identifier against an **approved list**.
3. The server maps the identifier to a known filename inside an **operationally controlled directory**.
4. The server verifies the caller's authorization for that specific recording.
5. Only then does it invoke the consumer on valid file contents inside the trusted zone.

This **does not automatically make the file safe**; it mitigates one critical risk class: clients controlling raw paths. Trust must still be established in the filesystem and recording-creation workflow.

### Java 17+ Program #2: Restricting File Selection with an Allowlist

Create the file **`ApprovedRecordingSelectionDemo.java`**:

~~~java
import java.nio.file.Path;

public class ApprovedRecordingSelectionDemo {
    static Path approvedFile(Path operatorOwnedDirectory, String id) {
        String name = switch (id) {
            case "baseline" -> "baseline.jfr";
            case "incident" -> "incident.jfr";
            default -> throw new IllegalArgumentException(
                    "Unknown recording identifier");
        };
        return operatorOwnedDirectory.resolve(name);
    }

    public static void main(String[] args) {
        Path configuredRoot = Path.of("operator-owned-jfr").toAbsolutePath();
        System.out.println("baselineFile="
                + approvedFile(configuredRoot, "baseline").getFileName());
        System.out.println("incidentFile="
                + approvedFile(configuredRoot, "incident").getFileName());

        String[] unapproved = {
                "../external.jfr",
                "uploaded.jfr",
                "/tmp/other.jfr"
        };
        int rejected = 0;
        for (String id : unapproved) {
            try {
                approvedFile(configuredRoot, id);
                throw new AssertionError("Should be rejected: " + id);
            } catch (IllegalArgumentException expected) {
                rejected++;
            }
        }
        System.out.println("rejectedUnapprovedIds=" + rejected);
        System.out.println("configuredRootIsAbsolute="
                + configuredRoot.isAbsolute());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 ApprovedRecordingSelectionDemo.java
java ApprovedRecordingSelectionDemo
~~~

**Verified stdout:**

~~~text
baselineFile=baseline.jfr
incidentFile=incident.jfr
rejectedUnapprovedIds=3
configuredRootIsAbsolute=true
~~~

**Meaning and limits:**

- Clients can send only two **IDs**: `baseline` or `incident`. Traversal-style inputs like `../external.jfr` or arbitrary paths are not valid IDs and are **rejected before any file is opened**.
- `operatorOwnedDirectory` is a **parameter that in a real system must come from trusted server configuration**, never from user requests.
- `Path.of("operator-owned-jfr").toAbsolutePath()` in the demo merely constructs an absolute path to illustrate the API. `configuredRootIsAbsolute=true` **does not prove** the directory is actually operator-owned, that files exist, that permissions are locked down, or that file contents are trusted.
- This program **does not invoke `EventStream.openFile()`**, because it tests only the **approved file selection** layer without pretending demo files already exist. The complete open/read file example is in Section 5.
- In production, also check caller identity and authorization, file ownership, provenance, integrity, filesystem state, and whether files can be replaced. A path allowlist is one layer of defense, not the whole policy.

An **illustrative service integration snippet**, with `id` already authorized and `configuredTrustedRoot` an admin-controlled directory:

~~~java
Path selected = approvedFile(configuredTrustedRoot, id);
try (EventStream stream = EventStream.openFile(selected)) {
    stream.onEvent(event -> handleEvent(event));
    stream.start();
}
~~~

`handleEvent` here is an **undefined** application function. More importantly, the code assumes **file trust verification** already occurred outside this method; never copy it into a public endpoint skipping authorization and provenance checks.

## 7. Why Checking `Path.normalize()`, Extensions, or File Size Alone Is Insufficient

### 7.1. `normalize()` Is Path Processing, Not Checking Who Wrote the File

Example:

~~~java
Path normalized = incoming.normalize();
~~~

`normalize()` removes redundant components like `.` or `..` syntactically. It **does not prove** the file is server-managed, does not validate where the file originated, and does not eliminate all effects of symbolic links or filesystem link mechanisms.

Even if `path.startsWith(trustedRoot)` returns `true` structurally, if a path component can point elsewhere or be swapped between checking and opening, the trust boundary can still break. Do not treat string prefix comparisons like `startsWith("/opt/jfr")` as a security boundary; string checks also mis-match sibling names like `/opt/jfr-backup`.

### 7.2. Checking and Opening a File Can Be Separated in Time

Naive workflow:

~~~text
1. Check path is inside allowed region
2. Call Files.isRegularFile(path)
3. Another process swaps the file / changes a link
4. Call EventStream.openFile(path)
~~~

This is a **time-of-check to time-of-use (TOCTOU)** scenario. If an untrusted principal has permission to modify the file or a parent directory, prechecks do not guarantee the contents opened afterward match what was checked.

Real solutions must rely on **filesystem ownership and write permissions**, storage areas where untrusted actors cannot substitute files, upload/copy pipeline controls, and open/read mechanisms matched to the threat model. No single `Files.isReadable(...)` or `Path.normalize()` eliminates races completely.

### 7.3. Size Limits and Checksums Are Supplementary Defenses

A file size limit aids **resource management**, yet small size does not make parser input safe. Hashes/checksums help verify **integrity** only when the expected digest comes from an **independent trusted source** (such as a verified manifest issued by the ops system). If an attacker produces both the file and the checksum, matching proves nothing about trustworthiness.

Conversely, a file with a valid checksum can still hold **sensitive data** or event values that downstream processing must sanitize. Integrity is one component of trust, not the entirety of trust.

## 8. Repositories Require Stronger Trust Boundaries Because They Can Be Updated

For:

~~~java
EventStream.openRepository(trustedRepositoryPath)
~~~

the API reads from a **JFR disk repository**, starting by default with the next flushed event. If a JVM is actively writing chunks into the repository, new data can appear after the stream starts. Therefore:

- Configure `trustedRepositoryPath` only from a **trusted administrative source**.
- Allow only authorized JVMs/processes to write or modify chunks inside the repository area.
- Never point to an upload folder, a shared directory writable by untrusted users, or a location external callers can alter.
- Do not treat a repository as an “arbitrary JFR folder.” Chunk contents and lifecycles must be created and managed by JFR.
- Monitor read errors, disk space, stream lifecycle, and permission changes.
- Close `EventStream` and handle errors when the service stops or source configuration becomes invalid.

How to **open the current JVM's repository** with no input path:

~~~java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("jdk.GarbageCollection", event -> {
        System.out.println(event.getEventType().getName());
    });
    stream.start();
}
~~~

This is an **illustrative snippet**, not a finite program with `main`. `start()` can block waiting for upcoming events; design an appropriate stop/close strategy. Having `onEvent("jdk.GarbageCollection", ...)` does not enable that JFR event automatically. When monitoring the current JVM itself, you can also consider `RecordingStream` if you want to both configure recording and consume live events.

**Do not infer:** zero-argument `openRepository()` **eliminates all risks**. It merely avoids having the caller pick an external directory; the application still needs to restrict who can invoke the API, administer the JVM's repository, protect collected information, and handle event values carefully.

### Choosing `openFile` or `openRepository`?

| Task | Choice |
| --- | --- |
| Analyze an exported and approved recording | `EventStream.openFile(trustedFile)` |
| Monitor a repository actively written by a trusted system | `EventStream.openRepository(approvedDirectory)` |
| Monitor the current JVM's repository without taking external paths | `EventStream.openRepository()` |
| App configures and receives JFR events of the current JVM itself | Consider `RecordingStream` with `enable(...)` and `onEvent(...)` |
| `.jfr` file just uploaded by an unknown user | **Do not open directly** in a privileged process; route through a dedicated security-reviewed ingestion pipeline |

## 9. Protecting Resources and Data Inside Callbacks

Even when recordings come from approved sources, a robust system must still prevent operational failures:

**Resource bounds.** Bound file count, size, processing duration, concurrent streams, and load capacity. For live repositories, have a strategy to close the stream when an observation session ends. A large recording can hold vast numbers of events; do not load everything into RAM just to count one event type when streaming works.

**Filter by event type.** If you only care about `jdk.CPULoad`, use:

~~~java
stream.onEvent("jdk.CPULoad", event -> {
    // Process data needed for CPU reporting.
});
~~~

This is illustrative code with an existing `stream` variable. Named registration avoids invoking a catch-all callback on unrelated types; however, it **does not turn an untrusted file into safe data**, because the parser still has to read the source.

**Do not use event values directly as privileged input.** Thread names, class names, stack frames, or custom fields may contain strings placed into JFR by the application. When passing them to SQL, HTML, logs, shell commands, or APIs, sanitize/handle them appropriately for the output context (parameterized SQL, escaping, authorization, etc.). Never trust field values merely because they appeared in a recording.

**Sensitive information.** Recordings may contain internal operational details; restrict who can read them, where they are stored, how long they are retained, and sharing permissions. Do not return raw recordings or stack traces to unauthorized users merely because the API can read them.

**Error handling.** `openFile`/`openRepository` can throw `IOException` due to I/O or inability to open the source; callbacks can fail on data or schema issues. Log enough detail for investigation while avoiding leaking sensitive paths or unauthorized content. `IOException` is not a reliable “malicious input” classifier; a trusted source on a failing disk can throw too, while untrusted input might not throw an obvious error.

**Lifecycle.** Prefer try-with-resources. With `startAsync()`, callbacks run asynchronously: use thread-safe structures for shared state and proper wait/stop mechanisms; never rely on `Thread.sleep(100)` to conclude a file finished reading.

## 10. Source Review Workflow in Applications

A deployment pipeline can be divided into verification gates:

| Step | Mandatory System Check |
| --- | --- |
| 1. Confirm source | Accept recordings only from authorized processes/teams or a dedicated import pipeline |
| 2. Reader permissions | Is the user/service authorized to view this recording and its contents? |
| 3. Identifier selection | Use IDs from a server-side allowlist/config/metadata; never accept uncontrolled raw paths |
| 4. Storage controls | Govern directory/file ownership, ACLs, write permissions, and path-substitution risks |
| 5. Integrity checks when needed | Verify manifests/signatures or digests from a trusted source, not self-supplied hashes |
| 6. Resource limits | Bound size, event counts, duration, and concurrent streams to fit infrastructure |
| 7. Open stream | Call `openFile` or `openRepository` only after trust requirements are satisfied |
| 8. Safe consumption | Keep callbacks short; validate schema/fields and isolate untrusted values from dangerous sinks |
| 9. Close/record errors | `close()`/try-with-resources; access-controlled logs, operational metrics, resource cleanup |

**Step 1 and Step 4 are core.** Scanning extensions, calling `normalize()`, checking `Files.isReadable`, or test-parsing **cannot** replace establishing **who has permission to create and modify what is opened**.

If a product must accept JFR files from external users, that is a different product requirement from reading trusted JFR. Design a least-privilege import environment, assess parser risk for the JDKs in use, enforce time/resource controls, and promote only sanitized outputs. Do not treat a self-created-file demo as an endpoint template for parsing public uploads.

## 11. Common Mistakes

1. **“Having a `.jfr` extension means it is trusted.”** Wrong. An extension is only part of a filename, not a provenance signature or safety guarantee.
2. **“`openFile` running without throwing means the file is safe.”** Wrong. Successful parsing does not verify who created or modified the file.
3. **“`Path.normalize()` and `startsWith` block all path traversal.”** Wrong if sources/directories can still be altered, symlinked/junctioned, or checked without filesystem semantics.
4. **“Just confirm the file is small.”** Wrong. Size limits mitigate resource exhaustion; they do not authenticate sources or block all malformed inputs.
5. **“Both the file and SHA-256 came from the sender, so the source is trusted.”** Wrong. Hashes verify integrity only when the expected digest comes from an independent trusted channel.
6. **“`openRepository(Path)` can point straight at an upload folder for convenience.”** Inconsistent with API guidance. A repository must be a JFR storage area administered by a trusted source.
7. **“Zero-argument `openRepository()` is always completely safe.”** Wrong. It avoids external paths, yet still depends on the JVM environment, access permissions, and how collected data is handled.
8. **“Just catching `IOException` solves security.”** Wrong. Catching handles open/read errors; it cannot certify source integrity or trustworthiness.
9. **“Any user can view recordings because JFR is just metrics.”** Wrong. Events can contain operational data, method/class names, stack traces, or sensitive custom fields.
10. **“Every event field can be treated as a safe string.”** Wrong. Fields can come from application-supplied data; validate/escape for each sink.
11. **“Checking a file once suffices even when storage has untrusted writers.”** Wrong. Files/repositories can change between check and read, especially for live repositories.
12. **“Adding `onEvent("name", ...)` makes external sources safe.”** Wrong. It only filters which events invoke the callback, not how the recording is validated.

## 12. Self-Check Questions

**Question 1.** What source principle does `EventStream.openFile(Path)` documentation state?  
**Answer:** Open only **JFR recording files from trusted sources**.

**Question 2.** What is the trust difference between `openRepository()` and `openRepository(Path)`?  
**Answer:** The first uses the current JVM's repository without accepting a path; the second takes a specific disk repository path, so you must ensure that directory is administered by a trusted source. Both still require access control and careful content handling.

**Question 3.** A client sends `?path=../../unrelated.jfr`. Should you join the path to the base directory and call `openFile` after `normalize()`?  
**Answer:** No. Avoid letting clients control raw paths; use IDs for approved recordings from server config/metadata alongside filesystem controls.

**Question 4.** Does checking `Files.isRegularFile(path)` prove a recording is safe?  
**Answer:** No. It checks filesystem object type, not source provenance or who can modify its contents.

**Question 5.** Can you rely on a hash sent along with the file by the uploader to prove provenance?  
**Answer:** No. Using a hash to verify integrity requires an **expected digest from a trusted source**; provenance is an even broader contract.

**Question 6.** If a stream is reading a repository and an untrusted account has permission to write chunks, what is the main risk?  
**Answer:** Consumed contents can be altered while the stream runs; the repository is no longer guaranteed to be a trusted storage area.

**Question 7.** In `TrustedJfrFileDemo`, where does the recording come from?  
**Answer:** The Java code itself creates the event, records and dumps the file, and then reopens it; it does not accept external client-specified files.

**Question 8.** If an approved file contains a custom field with dangerous content when rendered in HTML, do you still need to escape it?  
**Answer:** Yes. **Trusted recording provenance** does not replace safely handling values when outputting them to another context.

## Official Java Documentation

- **Oracle Java SE 17 — EventStream:** both `openFile(Path)` and `openRepository(Path)` warn to open only trusted sources; includes details on behavior, `IOException`, `start()`, and `close()`. https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- **Oracle Java SE 26 — EventStream:** modern API documentation still specifies trusted recording files/repositories and the three factory methods. https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html
- **Oracle Java SE 17 — Recording:** creating and dumping application-controlled recordings, used in the runnable example. https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html
- **Oracle Java SE 17 — jdk.jfr.Event:** defining and committing custom events. https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Event.html
- **Oracle Java SE 17 — jdk.jfr.consumer.RecordedEvent:** reading event data and metadata from a stream. https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html
- **Dev.java — JFR command / repository:** explains how JFR data is written as chunks, repositories, and how `jfr assemble` builds a file from chunks. https://dev.java/learn/jvm/monitoring-troubleshooting/monitoring/jfr/
- **Oracle Java SE 17 — Path / Files API:** understanding the limits of `Path.normalize()`, `Files.isRegularFile`, and filesystem source controls. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html