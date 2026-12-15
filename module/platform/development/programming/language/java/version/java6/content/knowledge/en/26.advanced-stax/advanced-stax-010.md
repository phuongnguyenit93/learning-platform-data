# Advanced StAX: Evaluating Memory, Speed, and Resource Lifecycle

## Learning Objectives

**StAX (Streaming API for XML)** is the streaming XML read/write API in the standard **`java.xml`** module. Using **`XMLStreamReader`** or **`XMLEventReader`**, a program can process XML events sequentially instead of materializing an entire DOM tree. Yet **"streaming" does not automatically mean low RAM, fastest speed, or zero resource leaks**.

To evaluate StAX accurately in a Java system, you must answer three groups of questions together:

1. **Memory:** How much heap does the JVM use, how many objects are allocated, how much data is retained, and what do peak heap and GC look like? Does the application accidentally collect all XML into a `String`, DOM, or collection?
2. **Speed:** How many XML documents/items/MB per second are processed? What are p50/p95/p99 latencies? Does the measured time cover only the parser, or also file reads, network I/O, XML validation, object mapping, and output?
3. **Resource lifecycle:** Are `InputStream`/`Reader`, `XMLStreamReader`/`XMLEventReader`, `XMLStreamWriter`/`XMLEventWriter`, `OutputStream`/`Writer`, and temporary files properly owned, closed, and released on success, errors, timeouts, and cancellation?

This lesson focuses on **measuring and reasoning**, not merely demonstrating a single parser call. After this lesson, you will be able to:

- Understand the **streaming characteristics** of `XMLStreamReader` and `XMLEventReader`, as well as scenarios that accidentally materialize the whole document.
- Distinguish **latency, throughput, heap used snapshot, peak heap, allocation rate, GC pauses, RSS/native memory, and open resource counts**.
- Design a fair comparison between **cursor-based `XMLStreamReader`** and **event-based `XMLEventReader`** with identical input, semantic results, and run conditions.
- Recognize the limits of **`System.nanoTime()`** and **`MemoryMXBean.getHeapMemoryUsage().getUsed()`**: helpful for demos, insufficient for conclusive benchmarks.
- Understand the roles of **OpenJDK JMH**, **Java Flight Recorder (JFR)**, **JDK Mission Control (JMC)**, and OS/resource metrics in modern performance profiling.
- Know when **`getElementText()`, `getText()`, `getTextCharacters()`, `isCoalescing`, DOM, and `StringWriter`** allocate or copy more data than intended.
- Manage ownership/close/flush across StAX parsers/writers and underlying streams without relying on providers to close sources automatically.
- Build an **`XMLInputFactory`** configured to deny DTDs and external entities, paired with quotas for bytes, elements, depth, attributes, and text.
- Compile and run a Java 17+ example that writes **5,000 XML items** to a temporary UTF-8 file, reads them with both StAX styles, compares checksums/stats, checks cleanup, and records timing/heap snapshots.
- Separate **deterministic** program outputs from **environment-dependent** metrics, avoiding treating a single measurement as a universal rule.

**Current scope:** All APIs in the examples remain applicable on **Java 17+**, inside **`java.xml`** and **`java.management`**. The program was compiled and run on **OpenJDK 24.0.2** with **`javac --release 17`**. Profiling tools discussed are current best practices, using no obsolete/legacy mechanisms.

## 1. Why Can StAX Save Memory?

Given an XML document with millions of records:

~~~xml
<items>
  <item id="0">
    <name>Đà Nẵng &amp; Việt Nam 😀</name>
    <qty>0</qty>
  </item>
  <item id="1">
    <name>Đà Nẵng &amp; Việt Nam 😀</name>
    <qty>1</qty>
  </item>
</items>
~~~

A DOM parser typically builds a **tree of node objects** for the document, keeping elements/attributes/text in memory until the application drops references. For large data, that tree can consume much more heap than the XML's size on disk due to object overhead, strings, nodes, references, and metadata.

StAX enables a different approach:

~~~text
File / InputStream / Reader
             │
             ▼
XMLInputFactory → XMLStreamReader
             │
             ▼
     next() / getElementText()
             │
             ▼
  Process one item / one event
             │
             ├── Counter / aggregate / sink
             │
             └── Drop reference to processed item
             │
             ▼
       Next item
~~~

If the program keeps only **parser buffers + element-level state + current item data + a few counters**, retained memory **need not grow linearly with total document size**.

However, claiming "StAX has O(1) memory" is **an overstatement**. Actual memory also depends on:

- XML depth and namespace/element contexts tracked by the parser.
- Size of a single **text node/leaf element**: `getElementText()` can build a massive `String`.
- Buffers in `InputStream`/`Reader`/charset decoder/provider.
- Whether coalescing, entity replacement, or validation is enabled.
- Whether the app keeps a `List`/`Map` of every item or a long `StringBuilder`.
- Downstream buffer sizes, e.g., message queues or network sinks.
- JDK/provider, GC, concurrency, streaming transformations, and XML schema semantics.

**The accurate mental model: streaming can bound the amount of data held simultaneously by the application, provided the entire pipeline is designed to stream.**

### 1.1. Comparing Options

| Reading Approach | Representation | Potential Memory Footprint | Speed Characteristics |
| --- | --- | --- | --- |
| **`XMLStreamReader`** | Cursor, `next`/getters | Parser buffers + current processing data | Low-level; avoids creating `XMLEvent` objects in app code, though must be measured |
| **`XMLEventReader`** | Iterator of `XMLEvent` objects | Parser buffers + event objects and app-retained data | Convenient for event transformations; may add allocations |
| **DOM `DocumentBuilder`** | `Document`/`Node` tree | Can scale with total node count across document | Convenient random access; carries tree overhead |
| **Reading XML into `String` then parsing** | Whole-document `String` + parser data | Must hold at least the `String` content (plus buffers) | Simple for small XML; easily spikes peak heap |
| **Streaming Reader + `List` of all items** | StAX yet retains DTOs | Grows with number of items read | Loses bounded-retention benefit |
| **Streaming Reader + bounded sink** | StAX; downstream handles each item | Heap bounded by in-flight data | Suits large data when I/O and backpressure are right |

Never conclude `XMLStreamReader` is **always** faster than `XMLEventReader` or DOM for every payload and provider. For tiny XML, factory startup, JIT, and I/O overhead can dominate. DOM can be appropriate when repeated random traversals over a small tree are needed.

### 1.2. Data Scales to Evaluate

A 5 KB XML test does not represent a 5 GB payload. Prepare datasets with diverse characteristics:

- **Many tiny elements**: checks event-object overhead and per-node processing.
- **One element with very long text**: surfaces `getElementText`/`StringBuilder` memory pressure.
- **Deep nesting**: tests parser stacks, application recursion, and depth limits.
- **Many attributes/namespaces**: checks lookup and metadata cost.
- **CDATA/entities/Unicode/emoji**: checks correctness, decoders, and text splitting.
- **Valid/invalid XML**: mid-stream errors must still close resources cleanly.
- **Disk vs. memory vs. network input**: exposes different bottlenecks.

## 2. Measuring the Right Metrics, Avoiding Misinterpretation

### 2.1. Latency and Throughput

**Latency:** time to process a single document or request. Track distributions (**p50/p95/p99**), not just averages.

**Throughput:** documents/s, items/s, or MB/s over a sufficiently long measurement window. When reporting MB/s, state explicitly whether **decimal MB (base 10) or binary MiB (base 2)** is used and whether size counts **actual input bytes** or decoded XML characters.

Example:

~~~text
Input bytes:          50_000_000 bytes
Completed items:      1_000_000 items
Elapsed wall time:    2.5 seconds

Throughput bytes/s = 50_000_000 / 2.5 = 20_000_000 bytes/s
Throughput items/s = 1_000_000 / 2.5 = 400_000 items/s
~~~

These are **illustrative arithmetic numbers**, not measured StAX benchmarks. When XML arrives compressed over a network, specify whether bytes are measured pre- or post-decompression.

### 2.2. Heap Used, Peak Heap, and Allocation Differ

| Metric | Meaning | What It Does Not Prove Alone |
| --- | --- | --- |
| **Heap used snapshot** | Heap used reported by the JVM at one instant | Not peak heap, not total bytes allocated |
| **Before-after heap delta** | Difference between two snapshots | Can be small or negative due to GC despite heavy allocation |
| **Peak heap during run** | Maximum observed via a sampling method | Depends on sampling interval and GC |
| **Allocated bytes/op** | Bytes of objects allocated per operation | Does not equal retained heap |
| **Allocation rate** | Bytes allocated/s | High rate does not necessarily mean a leak |
| **Retained live set** | Objects kept alive by references | Cannot be inferred from two arbitrary snapshots |
| **GC pauses** | Time spent paused in GC | Must be analyzed alongside workload and collector |
| **Process RSS/native/direct** | OS memory held by process and native buffers | Not just Java heap |

For instance, a parser might allocate 500 MB of short-lived objects that GC reclaims before the final snapshot: **`heapAfter - heapBefore` could be 0 or negative**, even though the allocation rate was high.

Conversely, a +20 MB heap delta after one read does not prove a memory leak; those may simply be temporary live objects or uncollected garbage before the next GC cycle. Inspect **retained references**, live set across multiple work cycles, allocation profiling, and GC trends.

### 2.3. Using `System.nanoTime` Properly

~~~java
// Illustrative snippet; operation supplied by caller.
long start = System.nanoTime();
performXmlWork();
long elapsedNanos = System.nanoTime() - start;
double milliseconds = elapsedNanos / 1_000_000.0;
~~~

**`System.nanoTime()`** is appropriate for measuring **elapsed time** inside the same JVM. It is not a wall-clock timestamp and must not be compared as an absolute value across processes or machines.

**A single measurement is not a reliable benchmark.** JIT warmup, GC, OS scheduling, CPU frequency scaling, disk caches, and provider initialization can cause runs to vary substantially.

### 2.4. `MemoryMXBean` for Quick Observation

~~~java
long before = java.lang.management.ManagementFactory
        .getMemoryMXBean().getHeapMemoryUsage().getUsed();

// Run workload.

long after = java.lang.management.ManagementFactory
        .getMemoryMXBean().getHeapMemoryUsage().getUsed();

long snapshotDelta = after - before;
~~~

`before` and `after` are **two heap-used snapshots**. Never use `snapshotDelta` to rank which parser uses "the least RAM" or present it as **peak memory**. Use JFR/heap profilers/OS counters when real evidence is needed.

### 2.5. How to Report a Benchmark Result

A meaningful report states:

~~~text
JDK:                 version + vendor + GC flags
OS / CPU / RAM:      machine description
StAX provider:       implementation/version
Input:               XML dataset, size bytes, depth, item count
XML settings:        DTD/entities/coalescing/namespace
I/O mode:            bytes in RAM, local SSD, network...
Warmup:              iterations/duration
Measurement:         iterations/forks, concurrency
Latency:             median, p95/p99 + units
Throughput:          docs/s, items/s, MiB/s
Allocations:         bytes/op and/or bytes/s
Heap/GC:             peak/live set/GC pause evidence
Resources:           open handles, closure on success/failure
Correctness:         same semantic result for compared methods
~~~

Without input/provider context, merely saying "`XMLStreamReader` took 2 ms" is hard to reproduce and even harder to compare against alternatives.

## 3. Resource Lifecycle in StAX

### 3.1. Different Resource Owners

A pipeline can hold multiple resources:

~~~text
Files.newInputStream(path) ──── InputStream (owner: application)
          │
          ▼
XMLInputFactory.createXMLStreamReader(input)
          │
          ▼
XMLStreamReader (owner: parser scope)
          │
          ▼
Process events / item
          │
          ▼
XMLStreamReader.close()   <─ closes reader per API
          │
          ▼
InputStream.close()       <─ application closes its own source
~~~

An output pipeline:

~~~text
Files.newOutputStream(path) ─── OutputStream (owner: application)
          │
          ▼
XMLOutputFactory.createXMLStreamWriter(output, "UTF-8")
          │
          ▼
XMLStreamWriter (owner: writer scope)
          │
          ▼
writeStartDocument → elements → writeEndDocument
          │
          ▼
XMLStreamWriter.flush() / close()
          │
          ▼
OutputStream.close()      <─ application closes its own sink
~~~

**Ownership rule:** whoever opens the **`InputStream`/`OutputStream`** must ensure it is closed, even if the parser/writer calls close or a provider closes the source under certain states.

### 3.2. Does `Parser.close` Close the Underlying Source?

Per current Java SE Javadocs, **`XMLStreamReader.close()` and `XMLEventReader.close()` free parser resources and are not responsible for closing the underlying input source**. Therefore, **never rely on `parser.close()` to substitute for `InputStream.close()`**.

Practical note: a provider may release or close the underlying stream upon reaching EOF, on error paths, or during internal resource cleanup. During testing on OpenJDK 24.0.2, the stream wrapper observed `close()` being called before the owner scope ended. Hence, **the exact moment a stream closes should never be hardcoded in cross-provider logic**. Whether the provider closed it early or not, **the application's try-with-resources still guarantees calling `close` on the stream it owns**.

Never write production tests requiring `sourceStillOpenAfterParserClose=true` across every provider; the important test is that **the source is cleanly closed upon exiting the owner scope**, with zero leaked handles.

### 3.3. `Writer.close` Does Not Mean Closing the Output Sink

`XMLStreamWriter.close()` frees writer resources; the interface documentation states it **does not close the underlying output stream**. Likewise, never assume `XMLEventWriter.close()` replaces closing an application-owned `Writer`/`OutputStream`.

Example:

~~~java
// Illustrative snippet with Path path.
try (java.io.OutputStream output =
        java.nio.file.Files.newOutputStream(path)) {
    XMLStreamWriter xml = XMLOutputFactory.newFactory()
            .createXMLStreamWriter(output, "UTF-8");
    try {
        xml.writeStartDocument("UTF-8", "1.0");
        xml.writeStartElement("report");
        xml.writeCharacters("Xin chào");
        xml.writeEndElement();
        xml.writeEndDocument();
        xml.flush();
    } finally {
        xml.close();
    }
}
~~~

**Two resource layers are released in order: writer, then stream.** If XML output is huge, do not hold a `StringWriter` in heap just to write it to a file later.

### 3.4. `XMLStreamReader`/`XMLEventReader` Are Not `AutoCloseable` When Targeting Java 17

In Java 17, the StAX reader/writer interfaces used in the examples **do not implement `AutoCloseable` for direct use in try-with-resources**. Thus you can use:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    XMLStreamReader xml = inputFactory.createXMLStreamReader(input, "UTF-8");
    try {
        // Read all needed data.
    } finally {
        xml.close();
    }
}
~~~

This is an **illustrative snippet** requiring matching imports/variables. One drawback above: if the body throws `XMLStreamException` and `xml.close()` also throws, `finally` can mask the initial error. In production, use an **`AutoCloseable` adapter** so try-with-resources preserves the primary failure and attaches close failures as suppressed:

~~~java
// Illustrative helper snippet in Java 17+.
final class StaxReaderOwner implements AutoCloseable {
    private final XMLStreamReader reader;

    StaxReaderOwner(XMLStreamReader reader) {
        this.reader = reader;
    }

    @Override
    public void close() throws XMLStreamException {
        reader.close();
    }
}

// Illustrative usage snippet.
try (InputStream input = Files.newInputStream(path);
     StaxReaderOwner owner = new StaxReaderOwner(
             factory.createXMLStreamReader(input, "UTF-8"))) {
    // Parser calls via a reference retained by caller if needed.
}
~~~

With that helper, the application still holds a reference to `XMLStreamReader` to read, while the wrapper handles closing at the right time. In production code, you can design an owner that both exposes the reader and implements `AutoCloseable`, though not every lesson demo needs the extra abstraction.

**Never call `System.gc()` to "free an `InputStream`."** GC is not a deterministic mechanism for closing I/O resources. Closing properly on all execution paths is the application's responsibility.

### 3.5. Critical Failure Paths

Test cleanup when:

- Malformed XML throws `XMLStreamException` mid-parse.
- A DTD is rejected.
- Underlying file/network reads throw `IOException` or time out.
- The downstream consumer stops mid-stream.
- `parser`/`writer.close()` also throws.
- The writer fails due to a full disk or client disconnect.
- The task is canceled or interrupted.
- The XML document is oversized or exceeds depth/text quotas.

Never test only the happy path and conclude there are no handle leaks.

## 4. Optimizing Allocations and Data Retention

### 4.1. `XMLStreamReader`: Cursor Reading, Avoiding Unnecessary DTOs

With `XMLStreamReader`, you can iterate:

~~~java
while (xml.hasNext()) {
    int event = xml.next();
    if (event == XMLStreamConstants.START_ELEMENT) {
        // Process structure from current event.
    } else if (event == XMLStreamConstants.CHARACTERS) {
        // Read text only when actually needed.
    }
}
~~~

The cursor API lets you inspect attributes at the current event without allocating an `XMLEvent` object in application code. The Javadoc describes `XMLStreamReader` as an efficient low-level choice, though **exact allocation numbers depend on the implementation**.

### 4.2. `XMLEventReader`: Convenient for Event Transformations

`XMLEventReader.nextEvent()` returns an event object. `XMLEventFactory` and `XMLEventWriter` form very clean event-oriented pipelines:

~~~java
while (events.hasNext()) {
    XMLEvent e = events.nextEvent();
    if (e.isStartElement()) {
        String local = e.asStartElement().getName().getLocalPart();
        // Handle event per application logic.
    }
}
~~~

There **may** be extra allocations or virtual dispatch compared to the cursor API, yet **never hardcode "slower by X times."** Internal/provider optimizations and business logic complexity both matter. If an application needs to transform or copy events, an event reader can reduce conversion code and yield better overall efficiency.

### 4.3. `getElementText()` Allocates a `String` for the Entire Leaf

`XMLStreamReader.getElementText()` is convenient when the cursor is at `START_ELEMENT` and the element holds only text:

~~~java
String text = xml.getElementText();
// On success, the cursor stands at the matching END_ELEMENT.
~~~

It returns the **entire leaf text** as a coalesced `String`. If a `<blob>` holds 200 MB of text, you end up allocating one giant `String` even while the rest of the program uses StAX.

For long text, use `next()` and handle `CHARACTERS`/`CDATA` events sequentially (while maintaining proper depth/element scope). **Never assume each leaf has only one `CHARACTERS` event.**

### 4.4. `getTextCharacters()` and Buffer Lifetime

`XMLStreamReader.getTextCharacters()` can return an internal `char` array. `getTextStart()`/`getTextLength()` mark the valid slice. That buffer is **valid only during the current event**—never mutate it or keep a reference to it after `next()` advances the parser.

~~~java
// Illustrative snippet at a CHARACTERS event.
char[] chars = xml.getTextCharacters();
int offset = xml.getTextStart();
int length = xml.getTextLength();

for (int i = offset; i < offset + length; i++) {
    // Process chars[i] immediately within the event; do not cache the array.
}
~~~

UTF-16 note: a non-BMP Unicode code point such as **😀** can occupy **two Java `char` units**. When measuring "character count," specify whether you count **UTF-16 code units**, **Unicode code points**, or **grapheme clusters**; they differ. The demo uses **UTF-16 `char` units and a sum of `char` values** solely to check consistent results, not as a cryptographic checksum or sufficient proof of XML semantic equality in production.

### 4.5. How `IS_COALESCING` Affects Workloads

`XMLInputFactory.IS_COALESCING` can merge adjacent text/CDATA segments. That can simplify application logic, yet can also enlarge text buffers. You should:

- Clearly define your workload and XML data.
- Measure with coalescing on/off on the real provider when relevant.
- Still handle text fragmentation per the API contract.
- Never assume coalescing is always faster.
- Remember `getElementText` always returns coalesced text regardless of `IS_COALESCING`.

A performance test that changes provider, coalescing, and application logic all at once cannot isolate which factor caused the difference.

### 4.6. Do Not Let `StringBuilder`/`List` Turn Streaming into Materialization

Example defeating streaming:

~~~java
// Illustrative anti-pattern to avoid on large data.
List<String> allNames = new ArrayList<>();
while (xml.hasNext()) {
    int event = xml.next();
    if (event == XMLStreamConstants.START_ELEMENT
            && "name".equals(xml.getLocalName())) {
        allNames.add(xml.getElementText());
    }
}
// allNames retains all the data.
~~~

If you only need total items, total quantities, checksums, or an output stream, keep counters and drop item references once processed. If deduplication or large joins are required, use a bounded cache, database index, or external storage by design rather than accumulating unboundedly on the JVM heap.

## 5. Fair and Sound Comparison Methodology

### 5.1. Same Input, Same Semantic Work

To compare **`XMLStreamReader` vs. `XMLEventReader`**, both must:

- Read the **same XML file/bytes**.
- Use equivalent security policies.
- Extract the **same business data** (item counts, name chars, quantity sum, etc.).
- Not let one branch merely count tags while the other validates and maps everything.
- Close resources properly.
- Not include input generation time in one branch while excluding it from the other.
- Assert **equal results** before comparing timings.

A fast benchmark producing wrong results is useless. That is why this article requires both readers' summaries to match before printing metrics.

### 5.2. Separating Parser-Only from End-to-End

**Parser-only:** input bytes in memory or a controlled I/O source; less affected by disk caches or networks. However, if you load an entire file into `byte[]` to feed the parser, the **pipeline's total memory footprint** already includes the file, so it cannot be called a bounded-memory end-to-end measurement.

**End-to-end:** opening files, decoding charsets, parsing, mapping data, pushing to sinks, and closing resources. This is the key metric for optimizing production systems, yet timings include file I/O/caches, OS scheduling, potential network latency, and downstream backpressure.

If an application reads XML from a remote HTTP response, throughput may be dominated by the network rather than the parser. Do not prioritize switching from `XMLStreamReader` to `XMLEventReader` when the real bottleneck is a slow upstream.

### 5.3. Warmup, GC, JIT, Forks

A short single-shot test is easily skewed by:

- Unwarmed JIT compilation.
- Class loading and provider discovery.
- Cold filesystem caches.
- GC occurring during one branch.
- CPU thermal throttling or thread scheduling.
- One branch consistently running second and benefiting from warm caches.

**JMH (Java Microbenchmark Harness)**, from the **OpenJDK Code Tools** project, suits microbenchmarks because it manages warmup, measurement iterations, forks, and a controlled harness. Project docs recommend using its Maven archetype to configure JMH properly while emphasizing sound benchmark design.

**Never treat `System.nanoTime()` in a short `main()` as a formal statistical experiment.** The demo uses it to teach measurement and observe variability; for architectural performance decisions, move the parser operation into JMH and report distributions across multiple forks on controlled datasets.

### 5.4. Never Omit CPU/JVM Flags

Record:

- Java version/vendor, JDK/JRE mode, and StAX provider version.
- JVM heap limits `-Xms`, `-Xmx`, GC collector, and logging.
- CPU, core count, topology, OS, and filesystem.
- XML input sizes and content distribution.
- Warmup/measurement cycles and thread counts.
- XML factory security properties.
- Text-handling approach (`getElementText` vs. event text accumulation).
- Whether JFR/profilers or heavy logging were active during measurement.

Comparing two runs under different flags may reflect GC or JIT differences rather than the choice of StAX reader.

## 6. Java Flight Recorder, GC Logs, and Real Memory

### 6.1. JFR/JMC for "Where Did RAM Go?"

**Java Flight Recorder** captures JVM events covering CPU, allocations, GC, I/O, threads, and pauses. **JDK Mission Control** lets you inspect recordings to pinpoint hotspots, heavily allocated types, and I/O waits.

For StAX workloads, inspect:

- **Allocations:** `XMLEvent` objects, `String`s, `char[]`/`byte[]`, DTOs, caches.
- **GC:** collection counts/frequency, pause times, old-gen pressure.
- **File read/write:** disk wait times, total bytes/files.
- **Socket read/write:** network-bound XML consumption.
- **CPU samples:** parser hot methods, XML validation, charset decoding.
- **Memory:** used heap trends, native buffers, and RSS.

**JFR has overhead**, depending on recording settings and workload. Oracle notes that certain heap-statistics options can trigger major GCs that distort timings, so do not blindly enable every profiling option during latency benchmarks.

### 6.2. JFR Command Example

~~~bash
java -XX:StartFlightRecording=filename=stax-run.jfr,settings=profile -cp . StaxResourceMetricsDemo
~~~

This command snippet **illustrates running JFR on a Java program**. `stax-run.jfr` appears in the working directory if supported by the runtime and collection finishes; for longer workloads, configure duration, dump policies, and file size limits.

You can inspect with the JDK's `jfr` tool:

~~~bash
jfr summary stax-run.jfr
~~~

With the demo's few thousand items finishing almost instantly, JFR may not gather enough samples to diagnose hotspots. For real profiling, use a sufficiently long workload or a JMH/integration load test with controlled duration and concurrency. Never write JFR files containing sensitive data into public directories.

### 6.3. Monitoring GC

Use JDK unified logging:

~~~bash
java -Xlog:gc* -cp . StaxResourceMetricsDemo
~~~

When testing with a small heap:

~~~bash
java -Xms64m -Xmx64m -Xlog:gc* StaxResourceMetricsDemo
~~~

GC flags are illustrative only; never claim 64 MiB fits every payload or GC algorithm. For benchmarking, pick a sensible configuration, keep it constant across branches, and document versions and flags.

**Never force `System.gc()` before/after each iteration and think you measured allocations accurately.** Explicit GC alters the workload, does not reflect production behavior, and invalidates pure parser timing comparisons.

### 6.4. Measuring Allocated Bytes/Op with Dedicated Tools

For reliable **allocated bytes/op**, use:

- **JMH GC profiler** for allocation benchmarks when supported.
- **JFR allocation profiling** to find allocating classes and call sites.
- **Java Mission Control** to inspect allocation hotspots.
- **JVM-specific `ThreadMXBean` allocation counters** where supported (not mandatory portable information across every JVM).

Never substitute two calls to **`getHeapMemoryUsage().getUsed()`** for **allocated bytes**.

## 7. Complete Java 17+ Example: Writing 5,000 Items, Reading Both Styles, Measuring Resources

**`StaxResourceMetricsDemo.java`** uses **only JDK standard libraries**, needing no Maven, Gradle, database, or external XML files.

Workflow:

1. Creates a system-managed temporary file.
2. Uses **`XMLOutputFactory` + `XMLStreamWriter`** to write 5,000 `<item>` elements as UTF-8 XML; `<name>` contains Vietnamese accents, `&`, and emoji.
3. Uses `TrackedOutput` to verify `writer.close()` does not replace the owner closing `OutputStream`.
4. Runs two warmup reads with **`XMLStreamReader`** and **`XMLEventReader`**; warmups are not treated as benchmarks.
5. Uses `System.nanoTime()` to record elapsed time per parse operation.
6. Calls `MemoryMXBean` before and after each operation to observe **heap snapshots**, without inferring peak memory.
7. Reads via **cursor**: `getElementText()` for leaf `name`/`qty`, keeping counters without storing all items.
8. Reads via **events**: collects `Characters` events per current element without retaining the whole document; reuses a small `StringBuilder` for `qty`.
9. Verifies both return the exact same `Summary` for item count, total UTF-16 units, sum of char values, and quantity sum.
10. Closes XML readers and application-owned `InputStream`s, even on parse errors.
11. Prints deterministic results alongside two runtime-dependent metric lines.
12. Deletes the temporary XML file in `finally` without leaving leftovers.

**Intentional limitations:** This is a **pedagogical micro-experiment**, not a formal JMH benchmark. `getHeapMemoryUsage` provides snapshots only, elapsed time includes factory creation and file reads, and GC/OS caching are not isolated. Correctness and cleanup are tested independently from speed rankings.

### 7.1. File StaxResourceMetricsDemo.java

~~~java
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.Locale;
import javax.xml.XMLConstants;
import javax.xml.stream.*;
import javax.xml.stream.events.XMLEvent;

public final class StaxResourceMetricsDemo {
    static final int ROWS = 5000;
    static final String NAME = "Đà Nẵng & Việt Nam 😀";
    record Summary(int rows, long nameUnits, long nameUnitSum, long qtySum) {}
    record ReadResult(Summary summary, boolean inputClosedAtScopeEnd) {}
    record WriteResult(boolean outputOpenAfterWriterClose,
                       boolean outputClosedAtScopeEnd) {}
    record Trial(ReadResult read, long nanos, long heapBefore, long heapAfter) {
        double ms() { return nanos / 1_000_000.0; }
        long heapDelta() { return heapAfter - heapBefore; }
    }

    static final class TrackedInput extends FilterInputStream {
        boolean closed;
        TrackedInput(InputStream raw) { super(raw); }
        @Override public void close() throws IOException {
            closed = true;
            super.close();
        }
    }
    static final class TrackedOutput extends FilterOutputStream {
        boolean closed;
        TrackedOutput(OutputStream raw) { super(raw); }
        @Override public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    static XMLInputFactory safeInputFactory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setXMLResolver((publicId, systemId, base, namespace) -> {
            throw new XMLStreamException("External entity denied");
        });
        return f;
    }

    static WriteResult generate(Path path) throws Exception {
        TrackedOutput out = new TrackedOutput(Files.newOutputStream(path));
        boolean openAfterWriterClose;
        try (out) {
            XMLStreamWriter xml = XMLOutputFactory.newFactory()
                    .createXMLStreamWriter(out, "UTF-8");
            try {
                xml.writeStartDocument("UTF-8", "1.0");
                xml.writeStartElement("items");
                for (int i = 0; i < ROWS; i++) {
                    xml.writeStartElement("item");
                    xml.writeAttribute("id", Integer.toString(i));
                    xml.writeStartElement("name");
                    xml.writeCharacters(NAME);
                    xml.writeEndElement();
                    xml.writeStartElement("qty");
                    xml.writeCharacters(Integer.toString(i % 7));
                    xml.writeEndElement();
                    xml.writeEndElement();
                }
                xml.writeEndElement();
                xml.writeEndDocument();
                xml.flush();
            } finally {
                xml.close();
            }
            openAfterWriterClose = !out.closed;
        }
        return new WriteResult(openAfterWriterClose, out.closed);
    }

    static long codeUnitSum(String value) {
        long total = 0;
        for (int i = 0; i < value.length(); i++) total += value.charAt(i);
        return total;
    }

    static ReadResult cursor(Path path) throws Exception {
        TrackedInput in = new TrackedInput(Files.newInputStream(path));
        int rows = 0;
        long units = 0, sum = 0, qty = 0;
        try (in) {
            XMLStreamReader xml = safeInputFactory()
                    .createXMLStreamReader(in, "UTF-8");
            try {
                while (xml.hasNext()) {
                    int event = xml.next();
                    if (event == XMLStreamConstants.DTD)
                        throw new XMLStreamException("DOCTYPE denied");
                    if (event == XMLStreamConstants.START_ELEMENT) {
                        switch (xml.getLocalName()) {
                            case "name":
                                String value = xml.getElementText();
                                units += value.length();
                                sum += codeUnitSum(value);
                                break;
                            case "qty":
                                qty += Integer.parseInt(xml.getElementText());
                                break;
                            default:
                                break;
                        }
                    } else if (event == XMLStreamConstants.END_ELEMENT
                            && "item".equals(xml.getLocalName())) rows++;
                }
            } finally {
                xml.close();
            }
        }
        return new ReadResult(new Summary(rows, units, sum, qty), in.closed);
    }

    static ReadResult events(Path path) throws Exception {
        TrackedInput in = new TrackedInput(Files.newInputStream(path));
        int rows = 0;
        long units = 0, sum = 0, qty = 0;
        boolean inName = false, inQty = false;
        StringBuilder qtyText = new StringBuilder();
        try (in) {
            XMLEventReader xml = safeInputFactory()
                    .createXMLEventReader(in, "UTF-8");
            try {
                while (xml.hasNext()) {
                    XMLEvent event = xml.nextEvent();
                    if (event.getEventType() == XMLStreamConstants.DTD)
                        throw new XMLStreamException("DOCTYPE denied");
                    if (event.isStartElement()) {
                        String name = event.asStartElement().getName().getLocalPart();
                        if ("name".equals(name)) inName = true;
                        if ("qty".equals(name)) inQty = true;
                    } else if (event.isCharacters()) {
                        String value = event.asCharacters().getData();
                        if (inName) {
                            units += value.length();
                            sum += codeUnitSum(value);
                        } else if (inQty) {
                            qtyText.append(value);
                        }
                    } else if (event.isEndElement()) {
                        String name = event.asEndElement().getName().getLocalPart();
                        if ("name".equals(name)) inName = false;
                        if ("qty".equals(name)) {
                            qty += Integer.parseInt(qtyText.toString());
                            qtyText.setLength(0);
                            inQty = false;
                        }
                        if ("item".equals(name)) rows++;
                    }
                }
            } finally {
                xml.close();
            }
        }
        return new ReadResult(new Summary(rows, units, sum, qty), in.closed);
    }

    interface Action {
        ReadResult run() throws Exception;
    }

    static Trial measure(Action action) throws Exception {
        long before = ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage().getUsed();
        long start = System.nanoTime();
        ReadResult result = action.run();
        long duration = System.nanoTime() - start;
        long after = ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage().getUsed();
        return new Trial(result, duration, before, after);
    }

    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempFile("stax-measure-", ".xml");
        try {
            WriteResult writing = generate(temp);
            for (int i = 0; i < 2; i++) {
                cursor(temp);
                events(temp);
            }
            Trial a = measure(() -> cursor(temp));
            Trial b = measure(() -> events(temp));
            Summary summary = a.read().summary();
            if (summary.rows() != ROWS
                    || !summary.equals(b.read().summary()))
                throw new AssertionError("Mismatch between parsers");

            System.out.println("rows=" + summary.rows());
            System.out.println("nameUtf16Units=" + summary.nameUnits());
            System.out.println("nameCodeUnitSum=" + summary.nameUnitSum());
            System.out.println("qtySum=" + summary.qtySum());
            System.out.println("sameSummary=" +
                    summary.equals(b.read().summary()));
            System.out.println("outputOpenAfterWriterClose="
                    + writing.outputOpenAfterWriterClose());
            System.out.println("outputClosedAtScopeEnd="
                    + writing.outputClosedAtScopeEnd());
            System.out.println("cursorInputClosedAtScopeEnd="
                    + a.read().inputClosedAtScopeEnd());
            System.out.println("eventInputClosedAtScopeEnd="
                    + b.read().inputClosedAtScopeEnd());
            System.out.println("elapsedPositive="
                    + (a.nanos() > 0 && b.nanos() > 0));
            System.out.println("heapSnapshotsAvailable="
                    + (a.heapBefore() >= 0 && b.heapBefore() >= 0));
            System.out.printf(Locale.ROOT,
                    "cursorElapsedMs=%.3f heapDeltaBytes=%+d%n",
                    a.ms(), a.heapDelta());
            System.out.printf(Locale.ROOT,
                    "eventElapsedMs=%.3f heapDeltaBytes=%+d%n",
                    b.ms(), b.heapDelta());
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

### 7.2. Compile and Run Commands

Save the file with exact name **`StaxResourceMetricsDemo.java`** and use JDK 17 or later:

~~~bash
javac -encoding UTF-8 --release 17 StaxResourceMetricsDemo.java
java StaxResourceMetricsDemo
~~~

The program creates a temporary XML file in the OS temp directory and deletes it afterwards. No libraries outside the JDK are needed; if a sandbox forbids temp-file creation, run inside a permitted directory or adjust the path per environment policy.

**Code verification:** The program was compiled and executed successfully on **OpenJDK 24.0.2** with `javac --release 17`. Timings, heap usage, and provider behavior may vary on other environments.

### 7.3. Stdout: Deterministic vs. Runtime-Dependent Parts

**The first 11 lines are deterministic results** of the program's test data:

~~~text
rows=5000
nameUtf16Units=105000
nameCodeUnitSum=647525000
qtySum=14995
sameSummary=true
outputOpenAfterWriterClose=true
outputClosedAtScopeEnd=true
cursorInputClosedAtScopeEnd=true
eventInputClosedAtScopeEnd=true
elapsedPositive=true
heapSnapshotsAvailable=true
~~~

**The final two lines are environment-dependent measurements**, e.g. from one run on OpenJDK 24.0.2:

~~~text
cursorElapsedMs=6.909 heapDeltaBytes=+0
eventElapsedMs=14.542 heapDeltaBytes=+16777216
~~~

**Never treat 6.909 ms or 14.542 ms as values you must always observe.** `heapDeltaBytes` can be zero, positive, or negative depending on GC timing. Those two lines are checked by **format and data type**; only the fixed lines are matched by exact value.

**What you must never infer:** the output above does not prove `XMLEventReader` is always roughly twice as slow as `XMLStreamReader`, nor does it prove `XMLEventReader` consumes 16 MiB more peak heap. It is a single short file read involving JIT/GC/disk cache, and two heap snapshots measure neither allocations nor peak.

### 7.4. Why Is nameUtf16Units=105000?

The name **Đà Nẵng & Việt Nam 😀** occupies **21 UTF-16 code units** in Java; the **😀** emoji takes two units. With 5,000 items:

~~~text
21 UTF-16 code units/item × 5_000 items = 105_000 units
~~~

`nameCodeUnitSum` sums Java `char` values across all names. It is merely a **simple demo checksum**, not a secure hash or sufficient proof of XML semantic equality in production.

`qtySum=14995` because quantities are generated as `i % 7` for `i` from 0 to 4,999. Both readers compute the same total. `sameSummary=true` confirms both performed matching work on the tested fields.

### 7.5. Meaning of the Resource Results

- **`outputOpenAfterWriterClose=true`**: on the tested provider, `XMLStreamWriter.close()` did not close the `OutputStream` wrapper, matching the contract.
- **`outputClosedAtScopeEnd=true`**: after `try (TrackedOutput out)`, the application ensured the output stream was closed.
- **`cursorInputClosedAtScopeEnd=true`**, **`eventInputClosedAtScopeEnd=true`**: both `InputStream`s are closed when their owner scopes end, regardless of whether the provider closed them earlier along internal parser paths.
- **`elapsedPositive=true`**: measured duration is positive, without implying statistical rigor.
- **`heapSnapshotsAvailable=true`**: the JVM returned valid heap values for the demo, **without proving leak freedom or peak memory**.

### 7.6. Why Does the Demo Not Keep Every Item in a List?

Each parser keeps only counters:

~~~text
rows
nameUnits
nameUnitSum
qtySum
~~~

`XMLStreamReader` temporarily allocates a `String` for each leaf `name`/`qty` via `getElementText` without retaining it. `XMLEventReader` processes each `Characters` event using only one small reused `StringBuilder` for `qty`. The summary never retains a list of 5,000 items.

This demonstrates **bounded retention**, though it does not mean the parser/provider allocates zero temporary objects. To measure allocated bytes/op and peak heap, use JMH/JFR/profiling with realistic datasets and concurrency.

### 7.7. Limitations of the Sample Code

- XML data is simple, self-generated, and lacks namespaces or complex mixed content.
- Code assumes `<name>` is leaf text and `<qty>` is an integer; the parser is not a general XML schema validator.
- Measures one iteration after two warmups, without multiple forks or measurement windows.
- Timing includes `XMLInputFactory` creation, opening the file, parsing, and closing resources without separating phases.
- Memory snapshots are neither peak heap nor allocated bytes.
- `System.nanoTime` does not measure CPU time directly.
- Lacks byte/depth/attribute quotas because the XML source is self-generated.
- Does not measure throughput under concurrency or over a network.
- `Files.deleteIfExists(temp)` is a cleanup demonstration; production must preserve the primary failure if deleting the temp file also fails.
- Does not compare against DOM or other XML parsers; adding baselines requires matching semantic work and security policies.

## 8. Turning the Example into a Meaningful Benchmark

### 8.1. Designing Datasets and Matrix

| Category | Dataset |
| --- | --- |
| Small XML | Tens of KB, mostly startup overhead |
| Medium XML | Several MB with many items |
| Large XML | Hundreds of MB to GB within environment limits |
| Many tiny elements | Very high `START`/`END` event counts |
| Large text leaf | One or a few very long fields |
| Deep nested XML | Very deep, testing stacks and limits |
| Namespace-heavy | Many `QName`/attribute bindings |
| Unicode | Vietnamese, emoji, special characters |
| Malformed XML | Fail fast + close resources |
| Hostile XML | DTDs/external entities blocked |
| Streaming output | Input parse → transform → output without materialization |

**Must share the same correctness contract.** For instance, one parser counting only `START_ELEMENT` while another decodes text and maps DTOs does not execute equivalent workloads.

### 8.2. Structuring JMH

In JMH, clearly define:

- **`@State`** for datasets/setup with the right lifecycle.
- **`@Setup`** to prepare data outside the measured region.
- **`@Warmup`** and **`@Measurement`** to collect multiple iterations.
- **`@Fork`** to isolate JVM state from prior runs.
- **`@Benchmark`** running operations with identical semantic outputs.
- **`Blackhole` or returning results** so the compiler cannot dead-code-eliminate the work.
- **`@Param`** for dataset sizes / providers / coalescing in experimental matrices.
- **GC allocation profiler** when supported by the environment.

Do not paste a JMH snippet lacking Maven setup and annotation processors into a README and claim it runs with plain `javac`. For official benchmarks, follow **OpenJDK JMH official instructions** to generate a dedicated project via Maven archetype, install dependencies properly, and run the generated benchmark JAR.

### 8.3. Comparing Two Measurements

To draw sound conclusions, gather:

1. **Correctness assertions** for parser outputs and escaped Unicode.
2. **Latency distributions** across multiple runs/forks, not a single sample.
3. **Throughput** on identical data volumes.
4. **Allocated bytes/op** from a profiler, analyzing allocating classes.
5. **GC pauses/allocation rates** during the workload.
6. **Peak heap/live set** per measurement protocol.
7. **Open file/socket handles** before, during, and after batches.
8. **JVM & provider versions** plus hardware/environment details.
9. **Confidence/variance**, not merely means.
10. **Resource behavior under failure/cancellation**, not only happy paths.

**An option that is a few percent "faster" yet leaks `FileInputStream` on errors** is unfit for production. Performance and resource correctness must be evaluated together.

## 9. Data Limits and XML Security

### 9.1. Secure XMLInputFactory

When reading XML from uploads/APIs/partners, never use the default parser config and assume StAX streaming automatically stops XXE.

~~~java
XMLInputFactory f = XMLInputFactory.newFactory();
f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External entity denied");
});
~~~

This is the policy applied in the demo. If a provider rejects a required security property, **fail closed**—never silently ignore `IllegalArgumentException`. Depending on schema/security needs, also reject `DTD` events and enforce XML access limits.

### 9.2. Never Assume Streaming Eliminates XML Bombs

If the parser does not block DTDs and entity expansion, a tiny payload can expand into huge text. If an XML document has millions of nested levels or an enormous text field, `XMLStreamReader` can also exhaust CPU, heap, or stack.

**Required limits:**

- Input bytes (even on streams lacking `Content-Length`).
- Max element depth.
- Max elements, namespaces, and attributes.
- Max text length per element and across the whole document.
- Timeouts/deadlines, cancellation, and concurrency limits.
- Total output bytes when transforming XML.
- Verified configurable provider-specific entity limits.

### 9.3. Enforcing Depth Limits

In a parser using `next()` for all events, you can track depth as:

~~~java
int depth = 0;
final int maxDepth = 64;

while (xml.hasNext()) {
    int event = xml.next();
    if (event == XMLStreamConstants.START_ELEMENT) {
        if (++depth > maxDepth) {
            throw new XMLStreamException("XML depth limit exceeded");
        }
    } else if (event == XMLStreamConstants.END_ELEMENT) {
        --depth;
    } else if (event == XMLStreamConstants.DTD) {
        throw new XMLStreamException("DOCTYPE forbidden");
    }
}
~~~

**This snippet is a standalone parser loop independent of `getElementText()`.** If you use `getElementText()` to consume `END_ELEMENT` in one call, update depth/element-scope logic accordingly; never mix them and drift depth counts.

### 9.4. Enforcing Stream Byte Limits

For network inputs lacking reliable `Content-Length`, use a **bounded stream** or byte-counting wrapper to reject early when quota is exceeded. Checking `Files.size(...)` once before parsing helps on vetted files, yet fails if content changes or streams come over the network.

A parser that uses tiny heap yet runs forever on unbounded XML is still a severe resource bug.

## 10. Resources and Task Cancellation in Real Pipelines

### 10.1. Streaming XML Pipeline to DB/Network

~~~text
Incoming HTTP InputStream
            │
            ▼
        XMLStreamReader
            │
            ▼
      Process current item
            │
            ▼
       Database / Queue / OutputStream
            │
      if downstream is slow
            ▼
   Backpressure / bounded queue
            │
            ▼
Close reader and input on completion/error/cancel
~~~

If the producer parses quickly while the consumer writes slowly to a DB, pushing items into an unbounded queue causes heap to grow continuously. That **is not a StAX bug**, but a pipeline with **unbounded retention**.

Solutions include synchronous item-by-item handling, bounded queues, backpressure, sensible batch sizes, and cancellation tokens. When a request is canceled, stop the parser and close resources rather than finishing the document merely because `hasNext()` is still `true`.

### 10.2. Never Keep Parsers/Streams Alive Outside Their Scope

Never return an **`XMLStreamReader`** from a repository/helper after closing the `InputStream` before the caller reads it; a reader is stateful and usually depends on an open source. Better alternatives:

- Accept a **callback/consumer** that processes inside the owner scope.
- Return a **DTO/aggregate** decoupled from the stream.
- If async streaming is needed, define explicit ownership/cancellation/release and never share mutable parsers across threads.

### 10.3. File Descriptors and Connection Leaks

Monitor open handles/file descriptors and socket pools via OS/JVM telemetry. Specifically check **steady state after many successful and failed cycles**. When open file descriptors climb under load tests, audit every `close()` path—never rely on heap snapshots alone to hunt I/O leaks.

### 10.4. Temporary Files

When staging via files:

1. Create files in an approved directory.
2. Enforce size/retention/permission rules.
3. Finish writing, then close writer/stream.
4. Validate the completed artifact if needed.
5. Atomically publish/rename if supported by the filesystem.
6. Clean up on failure or cancellation.
7. If cleanup also fails, preserve the primary exception and log/suppress cleanup errors per policy.

**`parser.close()` never deletes input files.** Deletion and retention belong exclusively to the application.

## 11. Interpreting Profiling Results and Optimizing Based on Evidence

| Observed Symptom | Likely Cause | Investigation Step |
| --- | --- | --- |
| Heap grows linearly with item count | Retaining unbounded `List`/`Map`/DTOs | Inspect retained references, use bounded sinks |
| Heap spikes on a single leaf | Huge `getElementText`/`StringBuilder` | Switch to chunked text handling, cap max text length |
| High allocation rate on event objects | `XMLEventReader`/event transforms allocating objects | Profile with JFR/JMH; consider cursor with identical semantics |
| High CPU inside XML parser | Many tiny nodes, validation, namespace work | Profile hot methods, check provider/config |
| Low CPU yet high wall time | File/network I/O or downstream blocking | JFR `FileRead`/`SocketRead`, thread states |
| High GC pause times | Large allocations, retained set, or heap pressure | JFR/GC logs, cut retention, tune with evidence |
| Latency rises under high concurrency | Contention, queue growth, pool saturation | Bound concurrency, apply backpressure |
| Highly variable measurements | Warmup/GC/OS scheduling/caches | Run multi-fork JMH with controlled setup |
| Open files grow with requests | Missing `InputStream`/`Reader.close()` | Audit owner scopes and error paths |
| Truncated XML output after failure | Unflushed/unclosed writer/stream or disk full | Atomic staging, validate/publish after `close` |
| Cursor/event outputs differ | One branch skips text/CDATA or parses leaf differently | Correctness tests before performance |
| Test passes on one JDK, fails on another | Provider/serializer/coalescing differences | Pin/report versions and run integration tests |
| Negative heap snapshot delta | GC ran between the two snapshots | Never interpret as "negative allocation" |
| Enabling profiler increases latency | Profiling overhead | Measure baseline without profiler, pick sensible settings |
| Low heap yet high process RSS | Native buffers/metadata or OS page cache | Track native/process metrics |

### 11.1. "Optimizations" to Avoid

- Rewriting an entire event pipeline solely because cursor readers are "usually faster" without measuring.
- Disabling security checks or enabling DTDs to boost throughput on untrusted XML.
- Stripping parsing validation and only counting tags to benchmark "faster."
- Caching and sharing `XMLStreamReader` across threads to avoid factory overhead.
- Holding `char[]` from `getTextCharacters()` after advancing the parser.
- Calling `System.gc()` to release file handles or measure peak memory.
- Using `StringWriter` for huge outputs while advertising "StAX streaming."
- Changing input from file to `byte[]` in one branch without matching the other.
- Reading XML without byte/depth/time limits.
- Closing `InputStream` right after creating the reader but before reading.
- Treating "no exception thrown" as proof that XML was parsed/serialized accurately and safely.

## 12. Correctness and Lifecycle Testing

| Case | Recommended Assertion |
| --- | --- |
| Small valid XML | Cursor and event return identical semantic `Summary` |
| Large XML with many items | No full `List` retained; heap/GC profiled |
| Single large text leaf | Text capped; no uncontrolled OOM |
| Unicode/emoji | Proper UTF-8; distinguish `char` units vs. code points |
| `&amp;` and escaped markup | Both readers decode text identically |
| Split CDATA | Text events summed completely |
| Empty elements | `START_ELEMENT`/`END_ELEMENT` handled properly |
| Namespaces + attributes | Match `namespaceURI`/`localName`, not raw prefixes |
| Malformed XML | `XMLStreamException`, all resources closed |
| `DOCTYPE`/external entities | Zero file/network access; fail closed |
| Byte/depth quota exceeded | Stops early and cleans up |
| File I/O failure | Primary `IOException`/`XMLStreamException` preserved |
| `Parser.close()` failure | Cleanup exception does not mask primary error |
| Output `writer.close()` failure | Underlying sink still closed |
| Cancel mid-document | Network/file/pool resources closed, processing stops |
| Concurrent parses | Separate parser instances, no shared mutable cursors |
| Under GC/JIT conditions | Report versions/flags and measurement variance |
| JMH benchmark | Warmup, forks, accuracy + allocations/op |
| JFR profiling | CPU, allocations, GC pauses, I/O bottlenecks |
| Temp file lifecycle | Zero leaked files on pass or fail |
| Production provider | Real deployed runtime/version tested |

### 12.1. Actively Testing Failure Cleanup

In unit/integration tests, create an **`InputStream` wrapper counting `close` calls**, then throw `IOException` at a controlled offset. Verify the owner scope calls `close` even when `XMLStreamReader.next()` never reached `END_DOCUMENT`.

Similarly, an **`OutputStream` wrapper throwing `IOException` after N bytes** tests writer cleanup when file/network writes fail. This evaluates **lifecycle**, unlike heap snapshots alone. You do not need real sockets or a full disk in production to test this.

### 12.2. Measuring Under Increasing Concurrency

Run `N` concurrent parsers against a fixed input volume and report:

- Per-request latency distributions, not only aggregate throughput.
- Heap/RSS growth, allocations, and GC.
- Open files, sockets, and threads.
- Timeout and cancellation behavior.
- Downstream queue sizes and backpressure.
- Error rates and partial-output cleanup.

A parser that runs fast single-threaded yet allocates heavy temporary objects can trigger severe GC pressure as `N` scales. Never pick based solely on single-threaded benchmarks if the product runs under high concurrency.

## 13. Self-Practice Exercises

1. Run the demo and explain why 5,000 items yield `nameUtf16Units=105000`.
2. Replace the name with a string containing multiple emoji and verify the difference between UTF-16 length and code point count.
3. Run multiple times, record timing/`heapDelta`, and demonstrate that the final two lines vary.
4. Swap the measurement order of cursor and event readers to observe JIT/disk cache effects.
5. Increase `ROWS` to 50,000 and 500,000 where resources permit, measuring file size and runtime.
6. Add `Files.size(temp)` checks and report throughput in MiB/s.
7. Add warmup and measurement iterations while noting it is still not JMH.
8. Port the measurement into JMH with multiple forks and output correctness assertions.
9. Use JFR to inspect allocation hotspots in `XMLStreamReader` and `XMLEventReader`.
10. Test a huge XML text leaf, comparing `getElementText` against per-event `CHARACTERS` processing.
11. Toggle `XMLInputFactory.IS_COALESCING` `true`/`false` and inspect events and profiling results.
12. Use `getTextCharacters` within the current event to trim some allocations without caching the buffer.
13. Place a bounded queue between parser and consumer and measure heap when the consumer is slow.
14. Create malformed XML and verify `InputStream` is closed on the exception path.
15. Make `InputStream` throw `IOException` mid-stream and inspect secondary close errors.
16. Create XML with a `DOCTYPE` and external entity pointing to a mock path; verify the parser rejects it.
17. Add `maxDepth` and `maxElementCount` limits while keeping element scope accurate.
18. Use `XMLOutputFactory` to write straight to a file instead of `StringWriter`, measuring retained heap.
19. Profile with GC logs/JFR and compare results with vs. without the profiler.
20. Build a streaming HTTP response and verify request cancellation closes parser, input, and output.
21. Test an event-driven parser with `XMLEventReader` piped into `XMLEventWriter`, measuring allocations and output correctness.
22. Write an integration test report capturing JVM/provider versions, dataset hash, throughput, p95/p99, allocations/op, peak heap, and open handle counts.

## 14. Production Checklist

- [ ] Define performance goals: latency, throughput, memory, GC, and I/O resources.
- [ ] Separate parser-only timing from end-to-end timing.
- [ ] Benchmark alternatives against the same XML and identical semantic work.
- [ ] Report input bytes, element counts, XML shape, provider/JDK, GC flags, and I/O mode.
- [ ] Never treat a single `nanoTime` measurement as a statistical benchmark.
- [ ] Use JMH with warmup/measurement/forks before drawing speed conclusions.
- [ ] Use JFR/JMC/GC logs to diagnose allocations and heap/GC/CPU/I/O bottlenecks.
- [ ] Never confuse heap snapshot deltas with peak memory or allocated bytes.
- [ ] Choose `XMLStreamReader` or `XMLEventReader` based on actual workload needs.
- [ ] Avoid holding entire XML/DTOs in `StringWriter`, `StringBuilder`, or unbounded `List`s.
- [ ] Never call `getElementText` on unbounded leaf elements.
- [ ] Control `getTextCharacters` usage and the lifetime of parser-owned buffers.
- [ ] Configure `XMLInputFactory` to block DTDs/external entities; fail closed on unsupported security settings.
- [ ] Enforce byte/depth/text/event quotas and cancellation deadlines.
- [ ] Close `InputStream`/`Reader` per application ownership.
- [ ] Close XML parser readers on both success and error paths.
- [ ] Flush/close output writers and close underlying `OutputStream`/`Writer` separately.
- [ ] Never rely on `parser.close()` to guarantee releasing owner sources across every provider.
- [ ] Handle cleanup failures without masking primary failures.
- [ ] Clean up temporary files per policy without leaking sensitive data.
- [ ] Never share mutable StAX reader/writer instances across threads without explicit guarantees.
- [ ] Check resource leaks via open handles/sockets and failure-path tests, not heap alone.
- [ ] Validate/round-trip XML output when needed, keeping encoding and declarations consistent.
- [ ] Benchmark under concurrency on the verified production provider and runtime.
- [ ] Never disable XML security controls just to achieve artificial speed.

## Conclusion

**StAX can cut memory consumption for storing whole XML documents**, yet those gains materialize only when **the entire pipeline streams without unbounded retention** and individual elements do not force massive allocations. **`XMLStreamReader`** is the low-level cursor API; **`XMLEventReader`** is the convenient event-oriented API; **neither can be ranked universally on speed or heap across all systems without measuring under identical semantic workloads**.

Use **`System.nanoTime`/`MemoryMXBean`** for quick learning observations, **never calling a heap delta "allocated bytes" or "peak heap."** For architectural decisions, use **JMH** with warmup/forks for throughput/latency and **JFR/JMC** for allocations/GC/CPU/I/O. Finally, manage **`InputStream`/`Reader`, StAX parsers, writers, `OutputStream`/`Writer`, and temporary files** by explicit ownership, ensuring closure across success, failure, and cancellation. **High speed that leaks file handles or allows XXE is still a broken design.**

**Current official documentation and resources:**

- [XMLStreamReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html)
- [XMLEventReader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLEventReader.html)
- [XMLInputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [XMLStreamWriter — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html)
- [XMLOutputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html)
- [MemoryMXBean — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [MemoryUsage — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html)
- [System.nanoTime — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#nanoTime())
- [Java Flight Recorder — Oracle Java SE 25 performance troubleshooting](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh/)
- [JAXP Security Guide — Java SE 17](https://docs.oracle.com/en/java/javase/17/security/java-api-xml-processing-jaxp-security-guide.html)
