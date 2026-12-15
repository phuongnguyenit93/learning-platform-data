# Reading JFR Recordings: Comparing Before and After Changes Under the Same Load Scenario (Java 11+)

## 1. Why Must the Load Scenario Be Controlled When Comparing JFR?

**JDK Flight Recorder (JFR)** records JVM and application events such as CPU sampling, garbage collection (GC), allocations, I/O, thread blocking, and application-defined events. After optimizing Java code, a developer may want to compare two files:

~~~text
before.jfr  <-- application before the change
after.jfr   <-- application after the change
~~~

However, two files having different events **do not automatically prove** performance changed because of the code. Request counts might differ, data might differ, caches might be warm vs. cold, JIT warm-up might differ, JVM flags might have changed, or one run suffered contention from another process. **The most important requirement: both runs need the same load scenario, the same measurement method, and the same correctness criteria.**

Appropriate workflow:

1. Formulate a **specific hypothesis**, such as "reusing regex `Pattern` reduces per-batch processing time".
2. Design **identical input and work** for the baseline (*before*) and candidate (*after*).
3. Keep **JDK, JVM flags, CPU/memory limits, GC, and JFR event settings** as identical as possible.
4. Apply the same **warm-up** rule before starting steady-state comparison.
5. Record the exact same event types in both files with the **same threshold/stacktrace/sampling policy**.
6. Read the `.jfr` files, verify sample counts and **identical business outputs**.
7. Compute median, p95, and rate/bytes-per-operation where appropriate, then **repeat the experiment** to evaluate noise.
8. Inspect relevant JVM events to propose causes, without extrapolating from a single metric.

JFR **is not a load-generation tool**. It observes what the JVM actually does; a load generator, test script, or benchmark harness must be responsible for producing the **exact same amount of work**.

## 2. What Constitutes "the Same Load Scenario"?

A fair comparison does not require absolute perfection in everything, yet key variables must be **held constant or recorded**.

| Group | What to Keep Consistent | Why It Matters |
| --- | --- | --- |
| Input | Same dataset, seed, payload sizes, ordering, valid/invalid ratio | Different inputs alter processing time |
| Work volume | Same number of items, requests, batches, or duration and target RPS | Do not compare total events when volume differs |
| Load shape | Same concurrency, request mix, ramp-up, think time, steady-state window | QPS/queueing depend on concurrent load |
| Runtime | Same JDK build, GC, `-Xms`/`-Xmx`, CPU/OS/architecture | JVM and system have major impact |
| Environment | CPU quota, memory/cgroup, caches, DB dataset, service dependencies | Avoid external bottlenecks shifting simultaneously |
| JFR | Same `default`/`profile`, event types, thresholds, stack traces, sampling | Do not mistake config differences for performance differences |
| Warm-up | Same JIT/class-loading/cache warm-up protocol | Avoid comparing cold against hot |
| Correctness | Same result and error counts; same side effects | Faster yet wrong output is a failure |

**Change only the variable you intend to evaluate.** Changing the JVM, database schema, library, and implementation simultaneously lets you compare two overall systems, not claim a speedup came from a single line of code.

### Measuring Steady-State or Startup?

- To compare **startup**: include class loading/JIT startup in the measurement, configure JFR from JVM launch, and use the same startup method.
- To compare **steady-state**: warm up first, then record/read an equivalent load window. Do not inconsistently fold startup into the median.
- To compare **production latency**: measure at the request/transaction boundary; a duration event wrapping one method measures **only that method**, excluding network, queueing, or downstream latency outside the event.

Do not try to collapse all three goals into a single `speedup` number.

## 3. Choosing the Right Metrics Before Collecting Data

| Goal | Suitable Metric | Unit, Denominator |
| --- | --- | --- |
| Step execution time | Application event `getDuration()`, median and p95 | ms/batch or ms/request |
| System-wide processing rate | Throughput from load generator | successful requests/s |
| Avoiding tail slowdowns | p95/p99 latency, timeout/error rates | ms/request, % |
| Did GC impact decrease? | GC events, pause-related events, allocation evidence | time/thousand ops, bytes/op |
| Did CPU decrease? | `jdk.CPULoad`/`jdk.ThreadCPULoad`, execution samples | load %, samples by stack, CPU ms/op if counters exist |
| Did threads wait less? | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark` | time/block or per-op |
| Did I/O improve? | `jdk.SocketRead`, `jdk.FileRead`, and app metrics | ms/op, bytes/s, errors |

**Do not use total event count in a file as a general KPI** when two recordings have different durations. For example, GC event counts over 120 seconds cannot be compared directly with 30 seconds; normalize by **time or successful request count**, matching the event's nature.

**CPU samples are not method invocation counts.** `jdk.ExecutionSample` samples executing threads, not a complete log of every method call. `jdk.ObjectAllocationSample` is also sampling, not a record of every allocated object. Events are affected by sampling periods, thresholds, and actual load.

## 4. What Does a `.jfr` File Contain and Which Tools Read It?

JFR is a **binary** format. A file contains event types with metadata, timestamps, durations (for duration events), and fields. For initial inspection:

~~~bash
jfr summary before.jfr
jfr summary after.jfr

jfr print --events lesson.Batch before.jfr
jfr print --events lesson.Batch after.jfr
~~~

`jfr summary` displays present event types and counts. `jfr print --events ...` prints details of your chosen event type.

A custom event looks like this (abbreviated):

~~~text
lesson.Batch {
  startTime = ...
  duration = ...
  variant = "before"
  batch = 0
  items = 1500
  matches = 1285
  checksum = 29873800
  eventThread = "main" (...)
}
~~~

Ellipses `...` denote run-dependent details. **Do not take timestamps from two JVMs and subtract them to infer processing duration.** For a duration event properly wrapping a code path, use **`RecordedEvent.getDuration()`**.

### JFR Event Types Must Match

If `before` has `lesson.Batch` yet `after` does not, first ask:

- Did `after` **enable that event type**?
- Had JFR called `start()` before business code ran?
- Was the `threshold` identical? A 2 ms event may be filtered if threshold is 20 ms.
- Did the code call `Event.commit()`?
- Are you reading **the right file, right run, right timestamp**?
- Did JFR recording retention evict older data?
- Did output data change so the code path no longer ran?

**Do not turn "event not seen" into "bottleneck is gone"** before verifying recording configuration.

## 5. Java 11: Reading Events via `jdk.jfr.consumer.RecordingFile`

For manual checks, the CLI suffices. To verify equivalence and compute statistics automatically, use **`RecordingFile`** and **`RecordedEvent`** from module `jdk.jfr`:

~~~java
try (RecordingFile file = new RecordingFile(Path.of("before.jfr"))) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if ("lesson.Batch".equals(event.getEventType().getName())) {
            String variant = event.getString("variant");
            int batch = event.getInt("batch");
            int items = event.getInt("items");
            long nanos = event.getDuration().toNanos();
            // Verify metadata then add nanos to the timing distribution.
        }
    }
}
~~~

This is an **illustrative snippet inside a method handling checked exceptions**, not a standalone program; it requires imports `RecordingFile`, `RecordedEvent`, `Path`.

Key APIs:

- `recordingFile.hasMoreEvents()` and `readEvent()`: read sequentially until end of file.
- `event.getEventType().getName()`: identify event type.
- `event.getDuration()`: elapsed time between `Event.begin()` and `Event.end()` of a duration event.
- `event.getString("variant")`, `getInt("batch")`, `getLong("checksum")`: read typed fields declared by the event emitter.
- `event.getStartTime()`/`getEndTime()`: inspect timeline **within the recording**, not timestamps from another run.

**Java 11 contract:** `RecordingFile.readAllEvents(Path)` can read all events into a `List`, yet Javadoc warns it is **unsuitable for large files** due to memory overhead. Use the streaming loop above for production. Open `.jfr` files only from **trusted sources**; malformed/corrupted files can throw `IOException`.

## 6. Hands-On Scenario: Regex Before and After Optimization

To make a runnable experiment, the lesson uses a single problem processing code strings:

~~~text
ID-00000-bad   <-- invalid
ID-00001-OK    <-- valid
ID-00002-OK    <-- valid
...
ID-01499-OK    <-- following rule i % 7
~~~

The validity condition is regex `^ID-[0-9]{5}-OK$`. Across 1,500 inputs, indices divisible by 7 get suffix `-bad`, while the rest get `-OK`. The valid count is **1,285**.

**Before** calls:

~~~java
boolean matched = Pattern.matches(RE, text);
~~~

**After** retains an immutable precompiled `Pattern`:

~~~java
private static final Pattern CACHED = Pattern.compile(RE);
// For each input:
boolean matched = CACHED.matcher(text).matches();
~~~

Both snippets are **illustrative code**; `RE`/`text` variables and class context must be defined. `Pattern.matches(...)` compiles the pattern on every call, whereas the cached version reuses `Pattern`. Each check still creates a new `Matcher`; **do not reuse a mutable `Matcher` across threads**, as `Matcher` is not thread-safe.

Both must yield the exact same **matches** and **checksum**. Fixed demo parameters:

| Attribute | Value |
| --- | --- |
| Input items per batch | 1,500 |
| Warm-up batches | 5 |
| Measured batches | 8 |
| Regex | `^ID-[0-9]{5}-OK$` |
| Valid input count | 1,285 |
| Checksum | 29,873,800 |
| Measured event type | `lesson.Batch` |
| Recording config | `default` + custom event enabled, threshold 0 |
| Measurement | `begin()` / `end()` around `work(...)` |
| Tested OS/JDK | Linux, OpenJDK 21, `javac --release 11` |

**The only difference is compiling the regex every time versus reusing `Pattern`.** The demo performs 5 warm-up rounds per process and records 8 batches. All inputs are generated **before starting event capture**, avoiding adding data-generation time into any batch's duration.

**Note:** the checksum here is only a simplified consistency check, not cryptographic proof that all results are identical. In real projects, still compare response bodies, error counts, side effects, and business outputs.

## 7. Complete Program: Creating Two Recordings and Comparing with Java 11

Create **`JfrCompareDemo.java`** as follows. This program **has been compiled and run with `javac --release 11` on OpenJDK 21**.

It has three modes:

- `before before.jfr`: runs the before variant and creates the first recording file.
- `after after.jfr`: runs the after variant on identical input and creates the second file.
- `compare before.jfr after.jfr`: reads events in both files and computes median, p95, and speedup; **refuses** comparison if samples are missing, batches are duplicated, or results differ.

~~~java
import jdk.jfr.*;
import jdk.jfr.consumer.*;
import java.nio.file.*;
import java.time.*;
import java.util.*;
import java.util.regex.*;

public class JfrCompareDemo {
  static final int N = 1500, S = 8;
  static final String RE = "^ID-[0-9]{5}-OK$";
  static final Pattern CACHED = Pattern.compile(RE);

  @Name("lesson.Batch")
  static class Batch extends Event {
    String variant;
    int batch, items, matches;
    long checksum;
  }

  static class Result {
    int matches;
    long checksum;
  }

  static String[] input() {
    String[] a = new String[N];
    for (int i = 0; i < N; i++)
      a[i] = "ID-" + String.format(Locale.ROOT, "%05d", i)
          + (i % 7 == 0 ? "-bad" : "-OK");
    return a;
  }

  static Result work(String v, String[] a) {
    Result r = new Result();
    for (int i = 0; i < a.length; i++) {
      boolean ok = v.equals("before")
          ? Pattern.matches(RE, a[i])
          : CACHED.matcher(a[i]).matches();
      if (ok) {
        r.matches++;
        r.checksum += 31L * i + a[i].length();
      }
    }
    return r;
  }

  static void capture(String v, Path file) throws Exception {
    if (!v.equals("before") && !v.equals("after"))
      throw new IllegalArgumentException("variant");

    String[] data = input();
    Result expected = work(v, data);
    for (int i = 0; i < 5; i++) work(v, data);

    try (Recording rec =
             new Recording(Configuration.getConfiguration("default"))) {
      rec.setToDisk(true);
      rec.enable(Batch.class)
          .withThreshold(Duration.ZERO)
          .withoutStackTrace();
      rec.start();

      for (int i = 0; i < S; i++) {
        Batch e = new Batch();
        e.variant = v;
        e.batch = i;
        e.items = N;
        e.begin();
        Result r = work(v, data);
        e.end();
        e.matches = r.matches;
        e.checksum = r.checksum;
        e.commit();

        if (r.matches != expected.matches ||
            r.checksum != expected.checksum)
          throw new IllegalStateException("changed result");
      }

      rec.stop();
      rec.dump(file);
    }

    System.out.println(v + " batches=" + S
        + " items=" + N
        + " matches=" + expected.matches
        + " checksum=" + expected.checksum);
  }

  static class Stats {
    ArrayList<Long> ns = new ArrayList<>();
    int matches = -1;
    long checksum = -1;
  }

  static Stats read(Path path, String variant) throws Exception {
    Stats s = new Stats();
    boolean[] seen = new boolean[S];

    try (RecordingFile f = new RecordingFile(path)) {
      while (f.hasMoreEvents()) {
        RecordedEvent e = f.readEvent();
        if (!e.getEventType().getName().equals("lesson.Batch"))
          continue;

        int i = e.getInt("batch");
        if (!e.getString("variant").equals(variant)
            || i < 0 || i >= S || seen[i] || e.getInt("items") != N)
          throw new IllegalStateException("different load");
        seen[i] = true;

        int m = e.getInt("matches");
        long c = e.getLong("checksum");
        if (s.matches == -1) {
          s.matches = m;
          s.checksum = c;
        }
        if (m != s.matches || c != s.checksum)
          throw new IllegalStateException("different result");

        s.ns.add(e.getDuration().toNanos());
      }
    }

    if (s.ns.size() != S)
      throw new IllegalStateException("missing samples");
    return s;
  }

  static double median(Stats s) {
    long[] a = s.ns.stream().mapToLong(x -> x).sorted().toArray();
    return (a[3] / 2.0 + a[4] / 2.0) / 1000000.0;
  }

  static double p95(Stats s) {
    long[] a = s.ns.stream().mapToLong(x -> x).sorted().toArray();
    return a[7] / 1000000.0;
  }

  static void compare(Path a, Path b) throws Exception {
    Stats before = read(a, "before"), after = read(b, "after");
    if (before.matches != after.matches ||
        before.checksum != after.checksum)
      throw new IllegalStateException("not comparable");

    System.out.println("comparability=PASS");
    System.out.println("samplesEach=" + S);
    System.out.println("itemsEach=" + N);
    System.out.println("matchesEach=" + before.matches);
    System.out.println("checksumEach=" + before.checksum);

    System.out.printf(Locale.ROOT,
        "beforeMedianMs=%.3f%n", median(before));
    System.out.printf(Locale.ROOT,
        "afterMedianMs=%.3f%n", median(after));
    System.out.printf(Locale.ROOT,
        "beforeP95Ms=%.3f%n", p95(before));
    System.out.printf(Locale.ROOT,
        "afterP95Ms=%.3f%n", p95(after));
    System.out.printf(Locale.ROOT,
        "medianSpeedup=%.2fx%n", median(before) / median(after));
  }

  public static void main(String[] x) throws Exception {
    if (x.length == 2)
      capture(x[0], Path.of(x[1]));
    else if (x.length == 3 && x[0].equals("compare"))
      compare(Path.of(x[1]), Path.of(x[2]));
    else
      throw new IllegalArgumentException("args");
  }
}
~~~

### Why Does the Event Wrap Only `work`?

~~~java
e.begin();
Result r = work(v, data);
e.end();
~~~

The span recorded by JFR is strictly the duration of **`work`**. Creating `Batch`, setting fields, calling `commit`, and writing the `.jfr` file all sit **outside the measurement boundary**. That way we do not accidentally include JFR overhead/parsing in each batch's duration.

Even so, event instrumentation and the JVM still introduce overhead, influenced by the scheduler, GC, JIT, and runtime state. True microbenchmarking requires JMH; this program serves for **learning how to read/compare recordings under fixed load**.

### Why Threshold Zero and No Stack Trace?

`rec.enable(Batch.class).withThreshold(Duration.ZERO).withoutStackTrace()` keeps very short custom duration events and avoids recording unneeded stack traces. This configuration must be **identical** between before and after so overhead and event counts are not skewed.

### Why Create the Recording After Warm-Up?

We only want to measure **steady-state work**, so we initialize inputs and warm up before `rec.start()`. If the goal is startup performance, the design differs: record from the JVM launcher, e.g., `-XX:StartFlightRecording`, and inspect class loading/JIT startup as well. Do not use a steady-state setup to draw conclusions about startup speed.

## 8. Run Commands and Verified Results

In the directory containing `JfrCompareDemo.java`:

~~~bash
javac --release 11 JfrCompareDemo.java

java JfrCompareDemo before before.jfr
java JfrCompareDemo after after.jfr

jfr summary before.jfr
jfr summary after.jfr

java JfrCompareDemo compare before.jfr after.jfr
~~~

**Two deterministic output lines** from the two captures:

~~~text
before batches=8 items=1500 matches=1285 checksum=29873800
after batches=8 items=1500 matches=1285 checksum=29873800
~~~

The two recordings were created by **two separate JVM processes**. `jfr summary` on both files counted **8 `lesson.Batch` events** in the run; the parser also verifies each batch index 0–7 appears exactly once, `items==1500`, and business results match.

**One actual `compare` run** on OpenJDK 21 produced:

~~~text
comparability=PASS
samplesEach=8
itemsEach=1500
matchesEach=1285
checksumEach=29873800
beforeMedianMs=7.121
afterMedianMs=1.636
beforeP95Ms=14.725
afterP95Ms=3.069
medianSpeedup=4.35x
~~~

**Only the first five lines are invariant per the program's inputs.** The `Median`, `P95`, and `speedup` lines **fluctuate across runs**. Repeated runs showed substantial variation in `before` median even though input/checksum stayed unchanged. Do not turn `4.35x` into a performance guarantee.

### Reading the Comparability Validation Logic Correctly

`read(path, variant)` performs:

1. Filters by `eventType.name == "lesson.Batch"`.
2. Checks `variant` matches the expected label so files cannot be swapped.
3. Checks all 8 batch indices fall in 0–7 with **no duplicates**.
4. Checks `items == 1500` for every batch.
5. Checks `matches/checksum` are consistent within a run.
6. Reads duration via `RecordedEvent.getDuration().toNanos()`.
7. Verifies exactly 8 events; if missing or wrong, **throws an exception**.
8. In `compare(...)`, verifies both runs share the same matches/checksum before computing metrics.

**Printing `comparability=PASS` does not prove hardware, caches, GC, or external dependencies were identical.** It verifies only the conditions **that the code actually checks**. Other conditions must be recorded in a test manifest and verified at the environment level.

## 9. Understanding Median, p95, and Speedup Ratio

### Median

Given eight duration measurements sorted ascending:

~~~text
d0 <= d1 <= d2 <= d3 <= d4 <= d5 <= d6 <= d7
median = (d3 + d4) / 2
~~~

The demo computes the median in nanoseconds and converts to milliseconds. The median represents the central tendency of measured batches; it **does not automatically represent full request latency** if the event wraps only one step.

### Nearest-Rank p95

A simple p95 calculation is nearest-rank:

~~~text
index = ceil(0.95 * N) - 1
N = 8  ->  index = 7  -> p95 = max(durations)
~~~

With only 8 samples, the demo's p95 is effectively the **max**. It is useful for explaining the API and calculation, yet **insufficiently reliable for production p95/p99**. For real throughput/latency, use many samples and multiple runs, standardize the percentile definition, and avoid averaging pre-computed percentiles without raw observations.

### Difference Ratios

~~~text
medianSpeedup = beforeMedianMs / afterMedianMs

medianLatencyReductionPercent
  = (beforeMedianMs - afterMedianMs) / beforeMedianMs * 100
~~~

For example, 7.121 ms and 1.636 ms yield a ratio around **4.35×** and nearly a **77%** median reduction in **that run**. If results fluctuate across multiple runs, there is insufficient basis to conclude the change is beneficial. Also report absolute difference (ms), variance, confidence intervals where appropriate methods apply, and environment bounds.

### Throughput Is Not the Reciprocal of Median

A batch running 4× faster on a single thread does not mean an API server handles **4× requests/s** under concurrent users. Queueing, DBs, locks, network, and GC can cap throughput. To verify throughput, directly measure **successful** requests per second under comparable concurrency and error rates.

## 10. Reading JVM Events to Find Causes of Changes

Custom event `lesson.Batch` answers "how long did it take?". To answer "why?", inspect the events enabled in JFR:

| Event/Group | Meaning | How to Cross-Check |
| --- | --- | --- |
| `jdk.CPULoad` | CPU load at sample instants | Compare over identical load intervals; do not treat individual samples as CPU time |
| `jdk.ThreadCPULoad` | Per-thread CPU usage per period | Inspect key threads and activity outside the JVM |
| `jdk.ExecutionSample` | Sampled stack traces in running code | Inspect hot methods/call trees and sample shares |
| `jdk.GarbageCollection` | Recorded GC events | Counts/durations plus pause-related events |
| `jdk.ObjectAllocationSample` | Allocation sampling | Find allocation hotspots; do not treat as exact totals |
| `jdk.JavaMonitorEnter` | Contended monitor enters above threshold | Compare wait times/counts under identical threshold |
| `jdk.JavaMonitorWait` | Thread monitor wait times | Check blocking/notification bottlenecks |
| `jdk.ThreadPark` | Thread parking/blocking | Inspect thread contention and wait sites |
| `jdk.SocketRead` / `jdk.FileRead` | I/O operations above threshold if enabled | Compare time/bytes under identical workload |

Inspect with commands:

~~~bash
jfr print --events jdk.GarbageCollection before.jfr
jfr print --events jdk.GarbageCollection after.jfr

jfr print --events jdk.CPULoad before.jfr
jfr print --events jdk.CPULoad after.jfr
~~~

**Events are not guaranteed in short demos.** If `jdk.CPULoad` is absent because the recording lasted only milliseconds, record longer or adjust settings **on both sides**. Absence of GC events cannot justify claiming "zero allocation/GC pressure".

**GC duration does not always equal stop-the-world pause.** Some collectors run concurrent phases; to conclude "GC pause decreased", use proper pause events and cross-check GC logs/metrics when necessary.

**`ExecutionSample` is sampling**; sample counts can differ simply due to recording duration. Do not compare raw stack counts between a 60-second before and a 10-second after and infer a 6× improvement. Check recording duration, sampling interval, and normalize/interpret shares sensibly.

**`ObjectAllocationSample` does not measure every object.** This is sampled data useful for finding hotspots, not exact total allocated bytes across all sites in all setups.

## 11. Normalizing by Work or Time

When comparing real workloads, standardize the denominator:

~~~text
GC events per 1,000 successful requests
  = GC event count / successful request count * 1,000

GC pause milliseconds per 1,000 requests
  = total relevant pause durations / successful requests * 1,000

Average bytes allocated per request (when a reliable metric exists)
  = total estimated allocated bytes / successful requests

Successful throughput
  = successful request count / steady-state seconds
~~~

**Formulas are helpful only when numerator and denominator reflect the exact units you intend to measure.** Do not take sampled event byte counts and call them "exact total heap allocations", or take concurrent GC phase sums as total application freeze time.

If two recordings last the same duration yet one run completes fewer requests because it was slower, comparing events/second still misses **cost/request**. Sometimes **both per-second and per-operation metrics** are needed.

## 12. Practical Workflow for Staging/CI

### Step A — Set the Goal Before Running

Write a brief test contract:

~~~text
Hypothesis: reuse Pattern reduces batch-processing time.
Builds: before=<revision A>, after=<revision B>.
Runtime: same JDK build, heap, GC and CPU quota.
Dataset: 1,500 identifiers, fixed order, known valid count.
Warm-up: 5 batches.
Measured: 8 batches per run (tutorial only).
JFR: same event settings, threshold and stacktraces.
Correctness: matches == 1,285; checksum == 29,873,800.
Decision: compare multiple independent runs, not just one speedup.
~~~

Revision placeholders here are **metadata templates to fill in real usage**, not source files generated for the lesson. In real systems, store a manifest alongside `.jfr` files: JVM flags, Git revision, dataset hash/seed, test runner version, OS, CPU, memory/GC config, recording settings, error metrics, and timestamps.

### Step B — Run Multiple Independent Sessions

~~~text
Warm-up / baseline run A1 -> before-A1.jfr
Warm-up / candidate run B1 -> after-B1.jfr
Candidate run B2         -> after-B2.jfr
Baseline run A2          -> before-A2.jfr
... alternate A/B or ABBA to reduce ordering bias
~~~

If before runs on a cool machine and after runs after CPU thermal throttling or during backups, timing differences may not come from code. Running multiple iterations and alternating order beats a single pair. Avoid running both sessions simultaneously if they contend for CPU/disk/database.

### Step C — Validate Files Before Computing Stats

- Both files exist and `jfr summary` reads them cleanly.
- Event types exist in both, with matching names and compatible fields.
- Identical sample counts/denominators or explicit normalization.
- Durations were not skewed by differing thresholds.
- No duplicate batches, missing events, or misread file versions.
- Business results/error rates match.
- Note whether GC/JIT/background jobs intruded into the measurement window.

### Step D — Draw Conclusions

Reports should include a **before/after metric table**, run count, percentile methodology, correctness, related resource shifts, noise factors, and the keep/reject decision. If p95 regresses or error rate rises, do not release based solely on an improved median.

## 13. JFR, JDK Mission Control, JMH, and Load Testing

**JFR** is a runtime diagnostic tool. **JDK Mission Control (JMC)** visualizes timelines, threads, garbage collection, execution samples, memory allocation, and hot methods in a recording. For large/production files, JMC is usually more effective than printing millions of lines with `jfr print`.

**JMH (Java Microbenchmark Harness)** is better suited when measuring the cost of a tiny Java operation at nano-/microseconds per operation: it handles warm-up, forks, iterations, and JIT benchmark pitfalls. The `Pattern.matches` vs. cached `Pattern` example is ideal for re-verifying with JMH if a rigorous microbenchmark estimate is desired.

**External load testers** are appropriate when the question is throughput, request latency, concurrent load, and production SLOs. Client-side latency can differ from a server method's duration due to network, TLS, queueing, and downstream dependencies.

Do not say "since we have JFR we don't need JMH/load testing", and do not say "JFR gives exact per-method CPU time" from sampled stacks. Choose the tool to match the question.

## 14. Common Mistakes and Fixes

| Misconception | Correct Practice |
| --- | --- |
| Comparing before/after file sizes to claim faster | Read exact event metrics and denominators |
| Comparing raw event counts across different workloads | Replay identical input or normalize with explanation |
| Before not warmed up, after already hot | Consistent warm-up/phase measurement |
| `settings=default` on one side, `profile` on the other | Keep identical JFR settings and thresholds |
| Checking only that source matches, ignoring outputs | Compare results, error/timeout rates, and side effects |
| `Event.commit()` was called so the event definitely appeared | Inspect the actual file and threshold/state |
| Comparing a 30s file directly against a 180s file | Normalize per op/time and recording window |
| Using `getStartTime()` across two JVMs as latency | Use proper duration event/metric boundaries |
| Calling 8-sample p95 a production p95 | Increase samples/independent runs and state methodology |
| Averaging p95s into an overall p95 | Use raw data/histograms with a single definition |
| Treating execution samples as method call counts | They are sampled stack evidence |
| Treating allocation samples as exact bytes | Distinguish sampled vs. exact counters |
| Assuming GC event duration is always pause duration | Account for collector/phases/GC pause events |
| Concluding bottleneck is gone because JFR lacks events | Check settings, sampling, timing, and workload |
| Reading large files with `RecordingFile.readAllEvents` | Use streaming `hasMoreEvents/readEvent` |
| Treating one before/after speedup pair as proof | Repeat runs and assess variance |
| Faster after optimization yet wrong data | Correctness is a mandatory requirement |
| Assuming JFR files contain no sensitive data | Restrict permissions and retention; inspect custom fields |
| Sharing a `Matcher` across threads | `Pattern` is reusable; `Matcher` is not thread-safe |

## 15. Checklist Before Accepting a Performance Change

- [ ] Clear hypothesis and target metric defined.
- [ ] Identical input, seed, load shape, concurrency, and work volume.
- [ ] Identical JDK, JVM flags, heap/GC, CPU/memory limits, and dependencies.
- [ ] Consistent warm-up and JFR recording intervals.
- [ ] Both files share identical event types/fields, thresholds, and sampling settings.
- [ ] Files open cleanly, have full samples, and contain no duplicate or missing batches.
- [ ] Before/after produce identical business outputs with no increase in error rate.
- [ ] Metrics use consistent units: ms/batch, ms/request, bytes/op, or events/s.
- [ ] Duration computed accurately from `RecordedEvent.getDuration()` at the intended boundary.
- [ ] Median/p95 calculated identically with sufficient samples for the conclusion.
- [ ] Multiple independent runs executed, checking noise/JIT/GC and A/B ordering.
- [ ] When investigating causes, meaningful GC/CPU/allocation/lock/I/O events inspected.
- [ ] JFR sampling not treated as exact per-method counts.
- [ ] JMH used for microbenchmarks; appropriate load testing used for API SLOs.
- [ ] `.jfr` files protected against PII/secret leaks, with read restrictions and retention.
- [ ] Decision criteria, trade-offs, and rollback plan documented.

**Conclusion:** When using JFR for before/after comparisons, **identical load scenarios** and **correct outputs** matter just as much as file-reading techniques. Verify work volume, event settings, duration measurements, CPU/GC/IO components, and variance across multiple runs. A high `medianSpeedup` in a single run is only a **signal to verify**, not a promise across all production environments.

## Current Official Documentation

- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR in OpenJDK 11.
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): `hasMoreEvents()`, `readEvent()`, `readAllEvents()`, and notes on large files/trusted sources.
- [Oracle Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): duration and event metadata.
- [Oracle Java SE 11 — RecordedObject](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html): typed access `getInt`, `getLong`, `getString`.
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): `enable`, `start`, `stop`, `dump`, and disk policy.
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): `begin`/`end`/`commit`.
- [Oracle Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): thresholds and stack traces.
- [Oracle Java SE 11 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshoot-performance-issues-using-jfr.html): CPU, GC, threads, I/O, sampling, and event thresholds.
- [Oracle Java SE 25 — RecordingFile](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): consumer API remains maintained on modern JDKs.
- [Oracle JDK 25 — jfr](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `summary`/`print`.
- [Oracle JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): analyzing JFR timelines, hot methods, GC, threads, and memory.
- [OpenJDK JMH](https://github.com/openjdk/jmh): framework for Java microbenchmarking.

This lesson uses **only currently applicable Java 11+ knowledge**, without relying on legacy commercial JFR flags. The program was verified on OpenJDK 21 with `javac --release 11`, successfully reading `before.jfr` and `after.jfr` and confirming eight events in each file, 1,285 matches, and checksum 29,873,800. Timing values from a single run are illustrative only, not universal results.
