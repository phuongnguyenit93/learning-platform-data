# Processing Large JFR Recordings Without Loading Everything into Memory in Java 11

**Parent topic:** Reading JFR Recordings  
**Topic:** Processing large recordings without reading everything into memory  
**Scope:** `jdk.jfr.consumer.RecordingFile` API, filtering `RecordedEvent`, streaming aggregation, row-by-row CSV export, bounded Top-K, file errors, and memory requirements. Content relies strictly on knowledge **still applicable today**; examples use exact Java 11 APIs without putting Java 14+ APIs into Java 11 programs.

A Java Flight Recorder (`.jfr`) recording can contain millions of events from the JVM and application: GC, CPU, threads, allocations, I/O, locks, stack traces, and custom events. Each event has a type, timestamps, custom fields, and metadata. Calling `RecordingFile.readAllEvents(path)` returns a `List<RecordedEvent>` containing **all events** before you have a chance to filter or aggregate. Java SE 11 Javadoc explicitly states this method is for simple cases and **not intended for large files**.

The solution is to read **event-by-event** with `RecordingFile`, process, and discard each event inside the loop. For count/min/max/total, only a few variables are needed; for Top-K, retain K summaries; for CSV, write each record via a buffered writer. Do not collect all events into a `List`, an unbounded-key `Map`, or a `StringBuilder` holding the entire file.

**Limitation to understand accurately:** Reducing **application-retained memory proportional to event count** does not mean the JVM/JFR decoder always uses an absolutely constant amount of RAM: the parser holds buffers, chunk metadata, and intermediate objects. Control input sources, file sizes, concurrent reader counts, and measure heap/RSS on real data.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why `RecordingFile.readAllEvents` creates heap pressure on large files.
2. Use `try (RecordingFile file = new RecordingFile(path))`, `hasMoreEvents()`, and `readEvent()` for sequential reading.
3. Filter by `event.getEventType().getName()` before calling `getInt/getLong/getString`.
4. Inspect metadata with `RecordingFile.readEventTypes()` and `EventType.getFields()`.
5. Design `O(1)` aggregations, `O(G)` group-bys, bounded histograms, and `O(K)` Top-K.
6. Export CSV incrementally with `BufferedWriter`, handling quotes/commas/newlines and spreadsheet formula injection.
7. Distinguish a synthetic latency field from JFR duration obtained via `RecordedEvent.getDuration()`.
8. Handle `EOFException`, `IOException`, and missing/corrupted files without reporting success for partial results.
9. Bound event retention in queues, futures, logs, caches, and temporary data.
10. Run Java 11 examples that create recordings, read them back, and verify exact results.

## 2. Comparing Reading Strategies

| Requirement | Approach | Application-Accumulated Memory |
|---|---|---|
| Load all events | `RecordingFile.readAllEvents(path)` | `O(N)` events |
| Count/sum/min/max | Update scalar variables | `O(1)` |
| Count by a few fixed statuses | One counter per status | `O(1)` |
| Group-by known types | Map type → count | `O(G)`, must bound G |
| Top-K events | Min-heap of K entries only | `O(K)` |
| Finite histogram | Fixed array of bins | `O(B)` |
| Write CSV/JSON Lines per record | Buffered writer | Does not retain full output |
| Using `Collectors.toList()` or whole-file `StringBuilder` | Materializes everything | `O(N)` or `O(output bytes)` |
| Grouping by unbounded unique `requestId` | Map grows with cardinality | Can become `O(N)` |

N is event count, K is retained items, G is group count, and B is bin count. These bounds apply to **application state**, excluding parser buffers, JFR chunk internals, GC, very large strings/stacks, file outputs, and native memory.

### 2.1 `readAllEvents` Is Not Wrong, Just Wrong for Large Files

`readAllEvents` is completely useful for small tests or interactive tools handling a handful of events. However, calling it and then running `stream().filter(...).count()` still retains the full list because filtering happens **after reading everything**. Increasing `-Xmx` may postpone OOM errors rather than fixing complexity.

Example of an approach not to use on multi-million-event files:

```java
List<RecordedEvent> all = RecordingFile.readAllEvents(path);
long errors = all.stream()
        .filter(e -> "training.jfr.PayloadEvent".equals(
                e.getEventType().getName()))
        .count();
```

This is an **anti-pattern illustrative snippet**, not a complete program. It retains a list of N events before filtering.

## 3. Java 11 `RecordingFile` API

| Method | Meaning | Note |
|---|---|---|
| `new RecordingFile(Path)` | Opens a JFR recording file | May throw `IOException` if corrupted/missing/unreadable |
| `hasMoreEvents()` | Returns true while unread events remain | Standard loop guard |
| `readEvent()` | Reads the next event | Returns `RecordedEvent` or throws `IOException`/`EOFException` |
| `readEventTypes()` | List of `EventType` metadata | Not a list of all events |
| `close()` | Closes reader, releases resources | Use try-with-resources |
| `readAllEvents(Path)` | Reads all and returns `List<RecordedEvent>` | Avoid for large files |

Example of a proper reading method:

```java
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.io.IOException;
import java.nio.file.Path;

public class JfrCounter {
    public static long count(Path input, String wantedType)
            throws IOException {
        long count = 0;
        try (RecordingFile file = new RecordingFile(input)) {
            while (file.hasMoreEvents()) {
                RecordedEvent event = file.readEvent();
                if (wantedType.equals(event.getEventType().getName())) {
                    count = Math.addExact(count, 1L);
                }
            }
        }
        return count;
    }
}
```

This is a **compilable Java 11 class**, without `main`: call `JfrCounter.count(path,name)` from a driver program. `Math.addExact` detects when the counter exceeds `long` instead of silently overflowing. The loop retains no reference to each event after processing.

### 3.1 Event Type and Fields

`RecordedEvent` extends `RecordedObject`, offering:

- `event.getEventType().getName()`: type name such as `jdk.CPULoad` or `training.jfr.PayloadEvent`.
- `event.getInt("id")`, `getLong("latencyMicros")`, `getString("status")`: typed getters.
- `event.hasField("field")`: checks field existence.
- `event.getStartTime()`, `getEndTime()`, `getDuration()`: actual event timing.
- `event.getStackTrace()`: may be null when stacks are not recorded, and need not be accessed when merely counting.
- `event.getEventType().getFields()`: field descriptor metadata.

Always **filter by type before reading fields**. Event `jdk.CPULoad` lacks the custom event's `requestId` field; calling `getInt` for a missing or mistyped field can throw `IllegalArgumentException`. For inputs from other JDKs, verify `hasField` and versioned type schemas.

### 3.2 Type Name Differs from Label

`getName()` is the identifier, e.g., `"training.jfr.PayloadEvent"`. `@Label` is a display label that can vary by tool/language; do not use it as a compatibility key. `EventType.getId()` should also not be hardcoded across JVMs/files since IDs are runtime-assigned.

### 3.3 Metadata Is Not All Events

`readEventTypes()` returns the recording's list of event types, useful once to inspect schemas. It does not materialize all events like `readAllEvents`, though metadata still takes memory. Do not call `readEventTypes()` inside a multi-million-iteration loop.

## 4. Pipeline Pattern for Processing Large Files

```text
Input .jfr (validate trusted source, size and policy)
      |
      v
try (RecordingFile file = new RecordingFile(path))
      |
      v
while (file.hasMoreEvents()):
      |
    event = file.readEvent()
      |
    if wrong type: continue
      |
    validate schema and extract required fields
      |
      +--> update counters/histogram
      +--> maintain bounded Top-K heap
      +--> BufferedWriter.write(one record)
      |
      v
 next event
      |
      v
close reader, close writer, verify and publish output
```

The reader still has to parse data to find needed events, so filtering type/time in the loop **reduces retained state/output**, rather than creating a random-access index to skip file bytes. If the source has thousands of event types, avoid calling `event.toString()` or building full stack traces when you only need a counter.

## 5. Demo 1 — Reading 12,000 Events with `O(1)` Aggregation

The program creates a temporary recording, enables custom `training.jfr.PayloadEvent`, writes **12,000** events with IDs 0 through 11999, `payloadBytes` `i % 100`, status ERROR if `i % 4 == 0` else OK. The consumer iterates sequentially and keeps only a few counters, total bytes, and min/max IDs; it builds no `List<RecordedEvent>`.

Save as **`JfrLargeSummaryDemo.java`**:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Files;
import java.nio.file.Path;

public class JfrLargeSummaryDemo {
    @Name("training.jfr.PayloadEvent")
    @StackTrace(false)
    @Threshold("0 ms")
    static class PayloadEvent extends Event {
        int id;
        int payloadBytes;
        String status;
    }

    public static void main(String[] args) throws Exception {
        final int expectedEvents = 12000;
        Path path = Files.createTempFile("jfr-large-summary-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(PayloadEvent.class)
                         .withoutThreshold()
                         .withoutStackTrace();
                recording.start();
                for (int i = 0; i < expectedEvents; i++) {
                    PayloadEvent event = new PayloadEvent();
                    event.id = i;
                    event.payloadBytes = i % 100;
                    event.status = i % 4 == 0 ? "ERROR" : "OK";
                    event.commit();
                }
                recording.stop();
                recording.dump(path);
            }

            long count = 0L, ok = 0L, error = 0L, totalBytes = 0L;
            int minId = Integer.MAX_VALUE, maxId = Integer.MIN_VALUE;
            boolean metadataFound = false;
            try (RecordingFile file = new RecordingFile(path)) {
                metadataFound = file.readEventTypes().stream()
                        .anyMatch(type -> "training.jfr.PayloadEvent"
                                .equals(type.getName()));
                while (file.hasMoreEvents()) {
                    RecordedEvent event = file.readEvent();
                    if (!"training.jfr.PayloadEvent".equals(
                            event.getEventType().getName())) {
                        continue;
                    }
                    int id = event.getInt("id");
                    count++;
                    totalBytes += event.getInt("payloadBytes");
                    minId = Math.min(minId, id);
                    maxId = Math.max(maxId, id);
                    if ("ERROR".equals(event.getString("status"))) {
                        error++;
                    } else if ("OK".equals(event.getString("status"))) {
                        ok++;
                    } else {
                        throw new AssertionError("Unexpected status");
                    }
                }
            }
            System.out.println("metadata-found=" + metadataFound);
            System.out.println("events=" + count);
            System.out.println("ok=" + ok);
            System.out.println("error=" + error);
            System.out.println("bytes-total=" + totalBytes);
            System.out.println("id-range=" + minId + ".." + maxId);
            System.out.println("retained-event-list=false");
            if (!metadataFound || count != expectedEvents || ok != 9000
                    || error != 3000 || totalBytes != 594000
                    || minId != 0 || maxId != 11999) {
                throw new AssertionError("Streaming aggregation mismatch");
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
```

Compile/run:

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrLargeSummaryDemo.java
java --add-modules jdk.jfr JfrLargeSummaryDemo
```

**Verified stdout:**

```text
metadata-found=true
events=12000
ok=9000
error=3000
bytes-total=594000
id-range=0..11999
retained-event-list=false
```

**Explaining the output:**

- `metadata-found=true` confirms `readEventTypes()` contains the custom type.
- `events=12000` is the count of events **of the exact custom type**, not total system events in the file.
- `ok=9000`, `error=3000` follow the data-generation formula.
- `bytes-total=594000` is the deterministic mathematical sum over 120 cycles of `0..99`, independent of timestamps.
- `id-range=0..11999` verifies no endpoints were dropped in the fixture.
- `retained-event-list=false` describes the **demo algorithm**, not an absolute heap measurement or proof that the parser uses zero buffers.

To test a real program on user-provided files, separate recording generation from reading; the loop-based reader remains identical. Use `long` for counters/totals whenever event counts can exceed `int` range.

## 6. Demo 2 — Row-by-Row CSV Export Without Retaining Full Output

Beyond counters, a practical requirement is exporting selected JFR fields to CSV for analysis in other tools. Do not use a `StringBuilder` to assemble the entire output and call `Files.writeString` once, as output can grow to gigabytes.

The next program:

1. Records 4 `ExportEvent`s and 1 `IgnoredEvent` into a test recording.
2. Uses one `RecordingFile` and one `BufferedWriter` in the same `try-with-resources`.
3. Writes rows only from exact type `training.jfr.ExportEvent`.
4. Escapes commas, double quotes, and CR/LF per CSV rules.
5. Demonstrates **formula neutralization** for values like `=2+2` when CSV will be opened in spreadsheets. This is consumer-specific defense-in-depth; test against target software and security policy.
6. Closes reader/writer before checking the file, and deletes temp files.

Save as **`JfrCsvStreamingDemo.java`**:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class JfrCsvStreamingDemo {
    @Name("training.jfr.ExportEvent")
    static class ExportEvent extends Event {
        int id;
        String status;
        String message;
    }

    @Name("training.jfr.IgnoredEvent")
    static class IgnoredEvent extends Event {
        String note;
    }

    static String csvCell(String input) {
        String value = input == null ? "" : input;
        int start = 0;
        while (start < value.length()
                && Character.isWhitespace(value.charAt(start))) {
            start++;
        }
        if (start < value.length()
                && "=+-@".indexOf(value.charAt(start)) >= 0) {
            value = "'" + value;
        }
        if (value.indexOf(',') >= 0 || value.indexOf('"') >= 0
                || value.indexOf('\n') >= 0 || value.indexOf('\r') >= 0) {
            return "\"" + value.replace("\"", "\"\"") + "\"";
        }
        return value;
    }

    static void commit(int id, String status, String message) {
        ExportEvent event = new ExportEvent();
        event.id = id;
        event.status = status;
        event.message = message;
        event.commit();
    }

    public static void main(String[] args) throws Exception {
        Path recordingFile = Files.createTempFile("jfr-csv-source-", ".jfr");
        Path csv = Files.createTempFile("jfr-csv-export-", ".csv");
        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(ExportEvent.class)
                        .withoutThreshold().withoutStackTrace();
                recording.enable(IgnoredEvent.class)
                        .withoutThreshold().withoutStackTrace();
                recording.start();
                commit(1, "OK", "plain");
                commit(2, "WARN", "hello,\"friend\"");
                commit(3, "OK", "multi\nline");
                commit(4, "WARN", "=2+2");
                IgnoredEvent extra = new IgnoredEvent();
                extra.note = "skip";
                extra.commit();
                recording.stop();
                recording.dump(recordingFile);
            }

            long scanned = 0L, written = 0L;
            try (RecordingFile input = new RecordingFile(recordingFile);
                 BufferedWriter out = Files.newBufferedWriter(
                         csv, StandardCharsets.UTF_8)) {
                out.write("id,status,message");
                out.newLine();
                while (input.hasMoreEvents()) {
                    RecordedEvent event = input.readEvent();
                    scanned++;
                    if (!"training.jfr.ExportEvent".equals(
                            event.getEventType().getName())) {
                        continue;
                    }
                    out.write(Integer.toString(event.getInt("id")));
                    out.write(',');
                    out.write(csvCell(event.getString("status")));
                    out.write(',');
                    out.write(csvCell(event.getString("message")));
                    out.newLine();
                    written++;
                }
            }

            System.out.println("scanned-events=" + scanned);
            System.out.println("exported-rows=" + written);
            System.out.println("csv-file-nonempty=" + (Files.size(csv) > 0L));
            System.out.println("csv-comma-and-quote="
                    + "\"hello,\"\"friend\"\"\"".equals(
                            csvCell("hello,\"friend\"")));
            System.out.println("csv-newline-quoted="
                    + "\"multi\nline\"".equals(csvCell("multi\nline")));
            System.out.println("csv-formula-neutralized="
                    + "'=2+2".equals(csvCell("=2+2")));
            if (scanned != 5 || written != 4
                    || Files.size(csv) == 0L) {
                throw new AssertionError("Streaming CSV export mismatch");
            }
        } finally {
            Files.deleteIfExists(csv);
            Files.deleteIfExists(recordingFile);
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrCsvStreamingDemo.java
java --add-modules jdk.jfr JfrCsvStreamingDemo
```

**Verified stdout:**

```text
scanned-events=5
exported-rows=4
csv-file-nonempty=true
csv-comma-and-quote=true
csv-newline-quoted=true
csv-formula-neutralized=true
```

CSV is a quoted record format: a field containing a newline can span multiple **physical lines** in the file. Therefore, do not treat `BufferedReader.readLine()` as an accurate CSV parser. Fields starting with `=`/`+`/`-`/`@` can be evaluated as formulas by spreadsheets; the demo prepends an apostrophe when detected, though optimal protection depends on the consumer. User-supplied fields must also be **redacted/allowlisted** if they contain PII or secrets.

**Ensure partial exports are never published:** in production, write to a temporary file, close successfully, and only then rename/publish; on filesystems that support it, `Files.move` with `ATOMIC_MOVE` can be used, handling cases where atomic move is unsupported. If the writer fails on the 100,000th event, do not report that as a complete CSV file.

## 7. Demo 3 — Top-K Highest-Scoring Requests Retaining Only K Elements

If you want to find the 3 requests with the largest `latencyMicros` across 10,000 events, do not call `readAllEvents` and sort 10,000 objects. A **K-bounded min-heap** using `PriorityQueue`:

- While fewer than K items: add candidate.
- Once K items are held: compare against `peek()` (the smallest in Top-K), replacing only when strictly newer/better.
- At the end, copy the K candidates into a small list to sort descending for display.

Algorithmic cost: `O(N log K)` time and `O(K)` memory for candidates, excluding reader internals. The demo does not retain `RecordedEvent` in the heap, keeping only a small DTO holding `requestId` and `latencyMicros`. The `latencyMicros` field is generated via `(i*37L)%1000` for deterministic output, **not actual JFR-measured duration**; when processing real duration events, use `event.getDuration()` after checking event type.

Save as **`JfrTopKDemo.java`**:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class JfrTopKDemo {
    @Name("training.jfr.LatencyEvent")
    static class LatencyEvent extends Event {
        int requestId;
        long latencyMicros;
    }

    static final class Candidate {
        final int requestId;
        final long latencyMicros;

        Candidate(int requestId, long latencyMicros) {
            this.requestId = requestId;
            this.latencyMicros = latencyMicros;
        }

        @Override
        public String toString() {
            return requestId + ":" + latencyMicros;
        }
    }

    public static void main(String[] args) throws Exception {
        final int totalEvents = 10000;
        final int k = 3;
        Path path = Files.createTempFile("jfr-topk-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(LatencyEvent.class)
                        .withoutThreshold().withoutStackTrace();
                recording.start();
                for (int i = 0; i < totalEvents; i++) {
                    LatencyEvent event = new LatencyEvent();
                    event.requestId = i;
                    event.latencyMicros = (i * 37L) % 1000L;
                    event.commit();
                }
                recording.stop();
                recording.dump(path);
            }

            Comparator<Candidate> smallestFirst =
                    Comparator.comparingLong(
                            (Candidate c) -> c.latencyMicros)
                            .thenComparingInt(c -> c.requestId);
            PriorityQueue<Candidate> best =
                    new PriorityQueue<>(k, smallestFirst);
            long count = 0L;
            try (RecordingFile file = new RecordingFile(path)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent event = file.readEvent();
                    if (!"training.jfr.LatencyEvent".equals(
                            event.getEventType().getName())) {
                        continue;
                    }
                    count++;
                    Candidate current = new Candidate(
                            event.getInt("requestId"),
                            event.getLong("latencyMicros"));
                    if (best.size() < k) {
                        best.add(current);
                    } else if (smallestFirst.compare(
                            current, best.peek()) > 0) {
                        best.poll();
                        best.add(current);
                    }
                }
            }

            List<Candidate> sorted = new ArrayList<>(best);
            sorted.sort(smallestFirst.reversed());
            StringBuilder output = new StringBuilder();
            for (Candidate c : sorted) {
                if (output.length() != 0) output.append(',');
                output.append(c);
            }
            System.out.println("scanned-events=" + count);
            System.out.println("retained-candidates=" + best.size());
            System.out.println("top3=" + output);

            if (count != totalEvents || best.size() != k
                    || !"9027:999,8027:999,7027:999"
                            .equals(output.toString())) {
                throw new AssertionError("Top-K mismatch");
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrTopKDemo.java
java --add-modules jdk.jfr JfrTopKDemo
```

**Verified stdout:**

```text
scanned-events=10000
retained-candidates=3
top3=9027:999,8027:999,7027:999
```

The same score 999 occurs on multiple IDs. The comparator compares score then ID to pick the **top three highest IDs** (9027, 8027, 7027) tied at 999, independent of read order on ties. If a requirement says "keep all events tied at rank K", result count can exceed K and needs a different policy; picking exactly K via tie-breaking is clearest.

**If K is unbounded**, Top-K can become `O(N)`. Validate `K>0` and a sensible quota before creating the heap in real applications. To compute exact percentiles across arbitrary data, counters/Top-K are insufficient: use bounded-resolution histograms, quantile sketches with defined error bounds, external sorting, or an appropriate analytics engine.

## 8. Demo 4 — EOF Errors, Missing Files, and Corrupted Files

`RecordingFile.readEvent()` throws `EOFException` if called when no events remain. `hasMoreEvents()` is the proper guard for sequential reads, while the constructor and read calls can throw `IOException` when a file is not valid JFR or unreadable.

This demo creates a recording with a single custom event, verifies the reader reads it completely, and then intentionally reads past EOF. It also attempts to open a non-JFR text file and a missing path to prove errors must not be treated as valid empty recordings.

Save as **`JfrReadFailuresDemo.java`**:

```java
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;
import java.io.EOFException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class JfrReadFailuresDemo {
    @Name("training.jfr.SingleEvent")
    static class SingleEvent extends Event {
        int value;
    }

    public static void main(String[] args) throws Exception {
        Path valid = Files.createTempFile("jfr-readable-", ".jfr");
        Path invalid = Files.createTempFile("jfr-invalid-", ".jfr");
        Path missing = invalid.resolveSibling("jfr-no-such-file-302.jfr");
        try {
            Files.deleteIfExists(missing);
            Files.write(invalid, "not a JFR file".getBytes(
                    StandardCharsets.UTF_8));
            try (Recording recording = new Recording()) {
                recording.setToDisk(true);
                recording.enable(SingleEvent.class)
                        .withoutThreshold().withoutStackTrace();
                recording.start();
                SingleEvent event = new SingleEvent();
                event.value = 42;
                event.commit();
                recording.stop();
                recording.dump(valid);
            }

            long count = 0;
            boolean eofRejected = false;
            try (RecordingFile input = new RecordingFile(valid)) {
                while (input.hasMoreEvents()) {
                    if ("training.jfr.SingleEvent".equals(
                            input.readEvent().getEventType().getName())) {
                        count++;
                    }
                }
                try {
                    input.readEvent();
                } catch (EOFException expected) {
                    eofRejected = true;
                }
            }
            System.out.println("single-event-count=" + count);
            System.out.println("eof-is-checked=" + eofRejected);

            boolean invalidRejected = false;
            try (RecordingFile ignored = new RecordingFile(invalid)) {
                throw new AssertionError("Unexpected success");
            } catch (IOException expected) {
                invalidRejected = true;
            }
            System.out.println("invalid-jfr-rejected=" + invalidRejected);

            boolean missingRejected = false;
            try (RecordingFile ignored = new RecordingFile(missing)) {
                throw new AssertionError("Missing file unexpectedly opened");
            } catch (IOException expected) {
                missingRejected = true;
            }
            System.out.println("missing-file-rejected=" + missingRejected);

            if (count != 1 || !eofRejected || !invalidRejected
                    || !missingRejected) {
                throw new AssertionError("Read failure tests mismatch");
            }
        } finally {
            Files.deleteIfExists(valid);
            Files.deleteIfExists(invalid);
        }
    }
}
```

```bash
javac --release 11 --add-modules jdk.jfr -encoding UTF-8 JfrReadFailuresDemo.java
java --add-modules jdk.jfr JfrReadFailuresDemo
```

**Verified stdout:**

```text
single-event-count=1
eof-is-checked=true
invalid-jfr-rejected=true
missing-file-rejected=true
```

**Portability note:** Java 11 Javadoc may specifically mention `NoSuchFileException` for missing files. On one test runtime, the same case threw `FileNotFoundException` (also an `IOException`). Therefore, at file-handling boundaries catch `IOException` when a unified failure branch is needed; do not depend strictly on a single subclass if supporting multiple JDKs/providers/filesystems. If exact error messages are required, map per target runtime without exposing sensitive paths.

Do not catch `IOException` and return count 0. "Invalid file" differs from "valid file with 0 events"; mid-stream errors must be flagged `FAILED`/`PARTIAL`, temporary output cleaned up, and governed by a retry/idempotency policy.

## 9. Important Reminders on Schemas, Filters, and Time Ranges

### 9.1 Filter First, Read Fields Afterward

A file can contain `jdk.CPULoad`, `jdk.ExecutionSample`, `jdk.GarbageCollection`, `jdk.JavaMonitorEnter`, and custom types. Do not call `event.getInt("id")` on every type.

```java
if (!"training.jfr.PayloadEvent".equals(
        event.getEventType().getName())) {
    continue;
}
if (!event.hasField("payloadBytes")) {
    throw new IllegalArgumentException("Expected field is absent");
}
long bytes = event.getInt("payloadBytes");
```

This is a **snippet** inside a loop with `event` already declared, not a standalone program. For inputs across JDK versions or varying custom event schemas, check field names and types and apply an explicit skip, translate, or fail policy. Do not assume `@Label` is the event identifier.

### 9.2 Time Filtering Does Not Provide Random Access

`RecordedEvent.getStartTime()` and `getEndTime()` return `Instant`. You can check a time interval:

```java
Instant t = event.getStartTime();
if (t.isBefore(fromInclusive) || !t.isBefore(toExclusive)) {
    continue;
}
```

This is a **snippet**; variables `event`, `fromInclusive`, `toExclusive` must be in scope and `Instant` imported. The filter reduces exported/retained events, yet `RecordingFile` still reads sequentially until finding the target events. There is no timestamp index/seek API on Java 11's `RecordingFile`; do not assume the timeline is strictly ordered to match every consumer's query needs.

### 9.3 Stack Traces and Nested Metadata

`RecordedEvent.getStackTrace()` may be `null` and can hold many frames. Do not stringify all stack traces if your goal is simply counting events. `RecordedObject.getValue("thread.group.name")` can access nested fields, though each level can be absent/null or change across JDKs. For unstable data, validate metadata, bound dereferencing, and avoid logging entire objects.

## 10. Real Memory Usage: Where Can Memory Grow?

Even when the reader uses `readEvent()` one at a time, memory can include:

1. JFR internal buffers/chunk metadata and decoder objects.
2. Current event, strings, `RecordedClass`/`RecordedThread`/`RecordedStackTrace`.
3. Application state: counters, histograms, maps, Top-K heaps.
4. Queues, futures, task captures, and incomplete network writes.
5. Serializer output buffers or `StringBuilder`.
6. Heap/GC/JIT overhead and native memory in the JVM.

| Anti-pattern | Issue |
|---|---|
| `list.add(event)` for all events | O(N) retained objects |
| `Map<Id,RecordedEvent>` by request ID | Can be O(N) |
| `collect(Collectors.toList())` | Materializes stream |
| `StringBuilder allCsv` | O(total output size) |
| `PriorityQueue` with user-supplied unbounded K | K can approach N |
| `Map<String,Long>` by userId / high cardinality | Map is no longer bounded |
| `System.out.println(event)` on every line | High CPU/I/O cost and potential data leak |
| `CompletableFuture` per event, held until `allOf` | Retains futures/outputs |
| Unbounded `BlockingQueue` | Buildup when sink is slow |
| Reading back all exported CSV just to verify | Recreates O(output size) in a later step |

A single event or string field can be very large, so saying counters are `O(1)` does **not** mean process peak heap is independent of event/chunk size. Test multi-chunk files, files with large metadata/stack traces, many event types, and incomplete inputs, measuring actual heap/GC/RSS rather than relying purely on theory.

### 10.1 Bounded Queues and Backpressure

If the reader outpaces the writer/database, an unbounded queue will accumulate more and more event objects. Use a bounded `BlockingQueue` or bounded executor, throttling the reader when the queue fills. Convert from `RecordedEvent` into a small DTO holding only required fields before crossing thread boundaries, avoiding keeping full unnecessary object graphs.

### 10.2 Merging Multiple Files

Reading each file and closing it before moving to the next keeps active reader counts small. When running in parallel, each reader keeps its own buffers: memory scales with concurrency and chunk count; set limits on workers/file counts/file sizes. For resuming, `RecordingFile` has no arbitrary seek by event index; design per-file checkpoints with an idempotent sink, or build an external index if truly needed.

### 10.3 Time, Counters, and Aggregation

Event counts/total bytes should use `long`, checking overflow with `Math.addExact` if at risk. Finite histograms have bounded memory if bin counts are fixed; group-by maps are memory-bounded only when group counts are capped too. Computing exact percentiles over arbitrary data cannot be approximated arbitrarily with an average; use an appropriate algorithm with known error bounds or external analytics.

### 10.4 Streaming Output and Commits

`BufferedWriter` reduces small write syscalls but does not guarantee atomic output. Production should write to a temp file on the same filesystem, close completely, validate counts/checksums/schemas, and publish via `Files.move` where filesystem/policy permits. On failure, clean up temp files and report incomplete. With databases, use fixed-size batches and clear; avoid holding N rows in a single transaction and implement retries/backpressure/idempotency.

## 11. Security and Operations

Oracle Java SE 11 `RecordingFile` Javadoc explicitly states **only read recording files from trusted sources**. JFR is a binary format rich in metadata; untrusted sources can cause resource exhaustion in the parser or leak data via logs/output. Establish:

- Accept JFR files only from authorized sources; validate path, ownership, file size, and read permissions.
- Run ingestion in an isolated environment when handling uploaded data, bounding CPU/RAM/disk and concurrency.
- Do not log full `RecordedEvent.toString()`, stack traces, or request payloads unnecessarily.
- Redact/allowlist fields, especially PII, access tokens, hostnames, paths, and business data.
- Limit field lengths, exported record counts, output size, group counts, and processing time.
- Protect `.jfr` files and resulting CSVs with ACLs/encryption/retention per policy.
- If CSVs are opened in spreadsheets, ensure a formula-injection mitigation plan tested on the target consumer.
- Clearly report malformed files, partial exports, and disk-full errors; never mix partial numbers into complete reports.
- Use a patched JDK with a supported JFR module.

**Do not treat the `.jfr` extension as a format safety check.** The constructor validates structure, yet does not replace source trust, sandboxing, or quotas. Application-customized events can still carry sensitive data even when stack traces are disabled.

## 12. Tests to Include in CI and Integration Environments

| Test Case | Expected Result |
|---|---|
| Create/read 12,000 custom events | Exactly 12,000, no retained list |
| Status aggregation | OK 9000, ERROR 3000 |
| Total `payloadBytes` | 594000 |
| Metadata | `readEventTypes` finds the type |
| Mixed types | Filters before calling getters |
| CSV with 5 events | Scans 5, exports 4 |
| CSV commas/quotes | Properly quoted |
| CSV newlines | Properly quotes fields containing newlines |
| CSV formulas | Neutralized per policy |
| Top-K 10,000 events | Heap size=3, exact Top-3 |
| Top-K ties | Deterministic tie-break rule |
| EOF | `readEvent` after EOF throws `EOFException` |
| Missing path | `IOException`, does not report count 0 |
| Invalid JFR | `IOException`, does not publish output |
| Absent field | `hasField` and skip/fail policy |
| Large stack metadata | Measured heap, quotas, parser limits |
| CSV sink failure / disk full | Temp cleanup and failure reported |
| High-cardinality groups | No unbounded memory growth |
| Concurrency | Bounded queues, bounded readers |
| Multi-chunk files | Throughput/GC within budget |
| JDK baseline | `javac --release 11 --add-modules jdk.jfr` |

**Testing "no OOM" on small files is not enough.** Test realistic-scale inputs, measure peak heap, GC pauses, throughput, and output bytes, and compare aggregated results against known sources/fixtures. Estimating read time cannot rely solely on file byte size: event field/stack decoding and sink I/O also contribute.

## 13. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| `readAllEvents` on very large files | Heap O(N), potential OOM | `readEvent` loop |
| Filtering after loading list | Peak heap unchanged | Filter immediately while reading |
| Unbounded group-by over all `requestId`s | Map O(N) | Quota/cardinality policy |
| Sorting all events to find top 10 largest | O(N) RAM | Min-heap K=10 |
| Appending every event to `StringBuilder` | Retains whole output | Row-by-row `BufferedWriter` |
| Not escaping CSV | Broken records / injection risk | CSV quoting + consumer policy |
| Treating `readEvent` past EOF as null | Violates contract | `hasMoreEvents` + `EOFException` |
| Catching `IOException` and reporting empty | Inaccurate metrics | `FAILED`/`PARTIAL` |
| Holding `RecordedEvent` in unbounded async queue | OOM when worker lags | DTO + bounded queue |
| Calling getters for nonexistent fields | `IllegalArgumentException` | Filter type, `hasField` |
| Retaining full stack traces | Large retained object graph | Extract only needed fields |
| Treating streaming as absolute JVM O(1) | Forgets parser buffers/metadata | Measure actual heap |
| Mixing labels with type names | Wrong filter | `getEventType().getName()` |
| Reading files from untrusted sources | Parser risks and sensitive data | Trusted source/sandbox/quotas |
| Ignoring output atomicity | Partial file mistaken as complete | Temp + publish after close |
| Using `EventStream` API in Java 11 | Compile error | `RecordingFile` |
| Assuming time filter seeks directly | Still must scan | External index or pre-split files |
| Spawning many file readers without quotas | RAM/IO scales with concurrency | Bounded parallelism |

## 14. Exercises with Answers

**1.** Reading a 3 GB JFR file with `RecordingFile.readAllEvents` and keeping only 1% of events—is that true streaming?  
**Answer:** No. That method materializes 100% before filtering; switch to `hasMoreEvents/readEvent` and filter inside the loop.

**2.** To count 50 million events of one type without keeping a list, what is kept in memory?  
**Answer:** One `long` counter and the open `RecordingFile`, plus the JFR decoder's required buffers/metadata.

**3.** What algorithm finds the 5 slowest among 10 million events?  
**Answer:** A `PriorityQueue` min-heap of size 5, `O(N log 5)` time on matching events and `O(5)` algorithm state.

**4.** Why does reading `event.getString("status")` before filtering event type easily throw errors?  
**Answer:** Each `EventType` has its own schema; system events do not necessarily have that field.

**5.** How are CSV field `hello,"friend"` and newlines handled?  
**Answer:** Enclose the field in double quotes, replace every double quote with two double quotes, and keep newlines inside the quoted field; CSV parsers interpret the record properly.

**6.** What issue can user-entered `=SUM(A1:A10)` in CSV cause?  
**Answer:** Spreadsheets may execute it as a formula when opened. Neutralize according to the target consumer; the demo uses an apostrophe prefix as one layer of defense.

**7.** A producer pushes `RecordedEvent` into an unbounded queue; the DB consumer writes slowly. Is memory bounded?  
**Answer:** No. Use a bounded queue, block/throttle, and use small DTOs.

**8.** The parser throws `IOException` after exporting 90% of rows. Can this CSV file be published as a complete report?  
**Answer:** No. Report partial/failed, clean up or resume/retry via a clear mechanism.

**9.** Is `readEventTypes()` an API for reading all `RecordedEvent` instances?  
**Answer:** No; it returns `EventType` metadata, not the list of events.

**10.** Can you trust that a streaming reader always consumes under 1 MB of RAM?  
**Answer:** No. Parser buffers, chunk metadata, single-event sizes, string fields, and JVM GC still require memory; benchmark it.

**11.** Is `EventStream.openFile` available on Java 11?  
**Answer:** No. `EventStream` was added in Java 14; Java 11 uses `RecordingFile`.

**12.** Why is "missing file" status not the same as "valid file with zero events"?  
**Answer:** Missing/corrupted files are input errors; returning zero as success fabricates metrics and can hide missing telemetry.

**13.** To get accurate p99, are keeping sum and count enough?  
**Answer:** No. You need a histogram/sketch or external sorting/analytics matching accuracy/error requirements and memory budgets.

**14.** If event fields contain access tokens, does merely choosing streaming protect you?  
**Answer:** No. You must redact/allowlist, protect storage, audit access permissions, and restrict logs/outputs.

## 15. Official Documentation

- [Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): `readEvent`, `hasMoreEvents`, `readEventTypes`, `close`, warning that `readAllEvents` is not for large files, and trusted file sources.
- [Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): type, start/end, duration, stack/thread.
- [Java SE 11 — RecordedObject](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): `hasField` and typed getters.
- [Java SE 11 — EventType](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventType.html): name, fields, metadata.
- [Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): enabling events, start/stop/dump.
- [Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): custom JFR events.
- [Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withoutThreshold`/`withoutStackTrace`.
- [Java SE 11 — jdk.jfr.consumer package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): API for reading recording files.
- [Java SE 14 — EventStream](https://docs.oracle.com/en/java/javase/14/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): later API, not part of the Java 11 baseline.
- [OpenJDK — Flight Recorder](https://openjdk.org/jeps/328): background on the JFR feature in OpenJDK.

**Conclusion:** For large `.jfr` files on Java 11, use `RecordingFile` + `while(hasMoreEvents())` + `readEvent()` and process each event immediately. Maintain counters, finite histograms, Top-K heaps, or buffered writers instead of an entire-file `List<RecordedEvent>`. This bounds **application-accumulated memory**; real-world operations must also control parser/chunk memory, trusted file sources, data permissions, backpressure, quotas, and partial outputs.
