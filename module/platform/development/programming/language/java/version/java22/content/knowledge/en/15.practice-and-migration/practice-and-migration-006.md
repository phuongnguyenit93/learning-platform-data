# Gatherers Exercise: Windowed Data Processing with Bounded Memory

## 1. Objectives and Version Used

Suppose a service continuously records request response times. You need to compute the average of the **last w samples** without keeping the entire history in RAM. This is the sliding window problem: a new element enters, the oldest element leaves the window, and the result is forwarded as soon as enough data is available.

In the **Practice and Migration** chapter of the Java 22 module, this lesson helps you:

- Distinguish fixed windows from sliding windows by element count.
- Use `Gatherers.windowFixed` and `Gatherers.windowSliding` properly with boundary data.
- Analyze live retained memory, total allocations, and processing time.
- Write a sequential gatherer backed by a ring buffer to compute a sliding average.
- Process large files line by line, emit results incrementally, and respect downstream termination.

Gatherers appeared in Java 22 as preview; see [Java 22's Gatherer API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/stream/Gatherer.html). The feature became permanent in Java 24 and remains in Java 25; see [Oracle's Java 24 announcement](https://blogs.oracle.com/java/the-arrival-of-java-24) and the [Gatherers API used in this lesson](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html).

**Practice environment:** JDK 25, with both source and runtime on Java 25, preview disabled. This lesson uses the current permanent API to teach concepts introduced in Java 22 without reusing old preview settings. All sample programs use only the standard library.

## 2. Lock Down Window Semantics Before Writing the Pipeline

### 2.1. Two Types of Windows

Given ordered data:

```text
10, 20, 30, 40, 50, 60, 70
```

With window size `w = 3`:

| Partitioning | Windows |
| --- | --- |
| Fixed, non-overlapping | `[10,20,30]`, `[40,50,60]`, `[70]` |
| Sliding by one element per step | `[10,20,30]`, `[20,30,40]`, `[30,40,50]`, `[40,50,60]`, `[50,60,70]` |

`windowFixed` fits batch processing. `windowSliding` fits cases where each new output reflects the most recent samples. Both partition strictly by **element count and encounter order**; they do not interpret timestamps, time units, or sensor IDs. See the [contract of the two built-in gatherers](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html).

### 2.2. Short Inputs and Trailing Elements

With `w = 3`, the built-in results are:

| Input | `windowFixed(3)` | `windowSliding(3)` |
| --- | --- | --- |
| Empty | No windows | No windows |
| `[10]` | `[10]` | `[10]` |
| `[10,20]` | `[10,20]` | `[10,20]` |
| `[10,20,30]` | `[10,20,30]` | `[10,20,30]` |
| `[10,20,30,40]` | `[10,20,30]`, `[40]` | `[10,20,30]`, `[20,30,40]` |

Fixed windows may emit a final partial batch with fewer than `w` elements. Sliding windows emit one short window if **the entire finite input is non-empty yet shorter than w**; they do not emit shrinking suffixes after a full window has already been reached. Both methods require a positive size; emitted lists are unmodifiable. See [Java 25 API details](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html).

The sliding-average exercise below picks an explicit policy: **emit results only for full windows of w samples**. Therefore, for inputs shorter than `w`, the result must be empty. When using `windowSliding`, filter out short windows to enforce this policy.

Let `n` be the number of valid samples processed and `w >= 1`. Under this exercise's policy, the result count is:

```text
m = max(0, n - w + 1)
```

## 3. Bounded Memory Must Be Evaluated Across the Whole Pipeline

### 3.1. What Belongs in the Budget

A gatherer holding only `w` elements does not prove the whole program uses memory independent of `n`. You must inspect the data source, intermediate stages, and result sink:

```text
Streaming source → process one window → small result → streaming consumer sink
    M_source           M_window         M_result              M_sink
```

The following example retains all output windows:

```java
var allWindows = samples.gather(Gatherers.windowSliding(w)).toList();
```

With `m` full windows, the resulting list represents roughly `m * w` element slots. There is no API guarantee of internal storage sharing to rely on for a smaller bound; nor does it imply every sample object is deep-cloned. Retaining every output alone defeats history-independent memory usage.

If you reduce each window to a `double` yet still collect all results with `toList()`, you retain `O(m)` results. Memory shrinks compared to keeping all windows, yet still grows with input length.

A better design processes and forwards results immediately:

```java
samples.gather(Gatherers.windowSliding(w))
       .filter(window -> window.size() == w)
       .mapToDouble(window -> window.stream()
                                    .mapToLong(Long::longValue)
                                    .average()
                                    .orElseThrow())
       .forEach(value -> System.out.println(value));
```

This snippet illustrates incremental consumption of output. It is not CPU-optimal for sliding windows and requires appropriate imports and source variables in a runnable program.

### 3.2. Three Distinct Quantities

| Quantity | Question to Answer |
| --- | --- |
| Live retained memory | How much data stays reachable and cannot be reclaimed? |
| Total allocation volume | Across the entire run, how many arrays, lists, or records were created? |
| Processing time | Does each incoming sample rescan the entire window? |

A pipeline may retain only `O(w)` window data at any instant while continuously allocating new objects. GC pressure and CPU cost can still be high. Recomputing the average by scanning each full window requires `O(m * w)` time for additions alone.

`O(w)` is also not a concrete byte bound unless `w` is capped, or if each element carries a huge payload. This lesson bounds both window size and sample range, then uses a primitive array so the budget can be analyzed cleanly.

## 4. Exercise A: Batch Processing with windowFixed

Requirement: read seven samples, split into batches of at most three elements, print each batch's count and mean, and keep the final partial batch.

Create `FixedWindowExercise.java` in a dedicated practice directory:

```java
import java.util.Locale;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindowExercise {
    public static void main(String[] args) {
        Stream.of(10L, 20L, 30L, 40L, 50L, 60L, 70L)
                .gather(Gatherers.windowFixed(3))
                .forEach(batch -> {
                    double mean = batch.stream()
                            .mapToLong(Long::longValue)
                            .average()
                            .orElseThrow();
                    System.out.printf(Locale.ROOT,
                            "count=%d, mean=%.1f%n", batch.size(), mean);
                });
    }
}
```

Expected output:

```text
count=3, mean=20.0
count=3, mean=50.0
count=1, mean=70.0
```

Each sample belongs to only one batch, so summing across all batches takes `O(n)` element operations. If you replace `forEach` with sending batches to another system, the receiver must also consume or bound pending batches; an unbounded queue still breaks the memory bound.

Unmodifiable lists do not automatically make the elements inside them immutable. Here `Long` is immutable; if you switch to a mutable class, explicitly define ownership and when the data is read.

## 5. Exercise B: Sliding Average with windowSliding

Requirement: same data, `w = 3`, full windows only. Create `SlidingWindowExercise.java`:

```java
import java.util.Locale;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindowExercise {
    public static void main(String[] args) {
        int windowSize = 3;

        Stream.of(10L, 20L, 30L, 40L, 50L, 60L, 70L)
                .gather(Gatherers.windowSliding(windowSize))
                .filter(window -> window.size() == windowSize)
                .mapToDouble(window -> window.stream()
                        .mapToLong(Long::longValue)
                        .average()
                        .orElseThrow())
                .forEach(mean -> System.out.printf(Locale.ROOT, "%.1f%n", mean));
    }
}
```

Expected output:

```text
20.0
30.0
40.0
50.0
60.0
```

Replace the source with two samples and you must see no output after `filter`. If you omit the filter step, the built-in API emits the short window at end-of-stream and the program averages those two samples.

This solution is easy to read for small windows or aggregations that must inspect the whole window. For long streams and large windows, summation repeats work: for example, `[10,20,30]` and `[20,30,40]` share two elements. The next exercise maintains a running sum to avoid recomputation.

## 6. Exercise C: Designing a Gatherer with a Ring Buffer

### 6.1. Solution Contract

Write `rollingStats(int windowSize)` satisfying:

| Property | Exercise Specification |
| --- | --- |
| Window type | Sample-count based, sliding by one sample per step |
| Ordering | Preserves encounter order of an ordered source |
| Size | Between 1 and 100,000 samples |
| Input values | Integer milliseconds from 0 to 60,000; `null` rejected |
| Before window fills | Emit no results |
| Once window is full | Emit sum, count, and end index; mean computed from sum |
| On end of source | Emit no short window, do not re-emit the last window |
| State memory | One `long[w]` array and a fixed number of scalar fields |
| Mode | Sequential |
| When downstream stops | Propagate stop signal; do not buffer output to retry later |

The bounds 100,000 and 60,000 are **exercise limits**, not limits imposed by the Gatherers API.

### 6.2. State and Invariants

The ring buffer holds:

- `values`: stores the samples currently inside the window.
- `next`: index where the next sample will be written; once the window is full, this is also the slot of the oldest sample.
- `used`: count of populated slots, always from 0 to `w`.
- `sum`: sum of samples currently held.
- `seen`: total samples processed, serving as the exclusive end index.

Each incoming sample goes through these steps:

```text
Validate sample
    ↓
Window full? Yes → subtract old sample at next
             No  → increment used
    ↓
Write new sample at next, add to sum
    ↓
Advance next modulo w, increment seen
    ↓
used < w → wait for more samples
used = w → emit one small result
```

After every update, `sum` equals the sum of the `used` samples remaining in the window, and `next` is always in `[0, w)`. When the window is full, the result represents the index range `[seen - w, seen)`.

Example with `w = 3`:

| Sample Read | Chronological Samples in Window | Sum | Result |
| --- | --- | --- | --- |
| 10 | `[10]` | 10 | Not emitted |
| 20 | `[10,20]` | 30 | Not emitted |
| 30 | `[10,20,30]` | 60 | Mean 20 |
| 40 | `[20,30,40]` | 90 | Mean 30 |
| 50 | `[30,40,50]` | 120 | Mean 40 |

Physical positions inside the array wrap around; you do not need to shift or re-order array elements to compute the sum.

## 7. Complete Reference Solution

Create `RollingLatencyLab.java` in your dedicated practice directory. The program reads one sample per line and writes CSV incrementally:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Locale;
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class RollingLatencyLab {
    private static final int MAX_WINDOW = 100_000;
    private static final long MAX_LATENCY_MS = 60_000L;

    public record WindowStat(long endExclusive, int count, long sumMs) {
        public double averageMs() {
            return (double) sumMs / count;
        }
    }

    private static final class Ring {
        final long[] values;
        int next;
        int used;
        long sum;
        long seen;

        Ring(int windowSize) {
            values = new long[windowSize];
        }
    }

    public static Gatherer<Long, ?, WindowStat> rollingStats(int windowSize) {
        if (windowSize < 1 || windowSize > MAX_WINDOW) {
            throw new IllegalArgumentException(
                    "windowSize must be between 1 and " + MAX_WINDOW);
        }

        return Gatherer.<Long, Ring, WindowStat>ofSequential(
                () -> new Ring(windowSize),
                (state, boxedValue, downstream) -> {
                    long value = Objects.requireNonNull(boxedValue, "latencyMs");
                    if (value < 0 || value > MAX_LATENCY_MS) {
                        throw new IllegalArgumentException(
                                "latencyMs must be between 0 and " + MAX_LATENCY_MS);
                    }

                    if (state.used == windowSize) {
                        state.sum -= state.values[state.next];
                    } else {
                        state.used++;
                    }

                    state.values[state.next] = value;
                    state.sum += value;

                    state.next++;
                    if (state.next == windowSize) {
                        state.next = 0;
                    }
                    state.seen = Math.incrementExact(state.seen);

                    if (state.used < windowSize) {
                        return true;
                    }

                    return downstream.push(new WindowStat(
                            state.seen, windowSize, state.sum));
                });
    }

    private static void writeCsv(BufferedWriter writer, WindowStat stat) {
        try {
            writer.write(String.format(Locale.ROOT, "%d,%d,%.3f%n",
                    stat.endExclusive() - stat.count(),
                    stat.endExclusive(),
                    stat.averageMs()));
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }
    }

    public static void runCsv(Path input, Path output, int windowSize)
            throws IOException {
        Gatherer<Long, ?, WindowStat> gatherer = rollingStats(windowSize);

        try (Stream<String> lines = Files.lines(input, StandardCharsets.UTF_8);
             BufferedWriter writer = Files.newBufferedWriter(
                     output,
                     StandardCharsets.UTF_8,
                     StandardOpenOption.CREATE_NEW,
                     StandardOpenOption.WRITE)) {
            writer.write("startInclusive,endExclusive,averageMs");
            writer.newLine();

            lines.sequential()
                    .map(Long::valueOf)
                    .gather(gatherer)
                    .forEach(stat -> writeCsv(writer, stat));
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: RollingLatencyLab <input> <output> <windowSize>");
        }

        runCsv(Path.of(args[0]), Path.of(args[1]), Integer.parseInt(args[2]));
    }
}
```

`Gatherer.ofSequential(initializer, integrator)` creates a gatherer with isolated state per pipeline evaluation. Here each initializer call creates a fresh `Ring`; the gatherer object itself holds only the window size configuration. Emitted results are records holding numeric values, with no references to the mutated array. See [Gatherer factories and state contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.html).

### 7.1. Why Is There No Custom Finisher?

This exercise's policy emits only full windows. Every full window is emitted immediately upon arrival of its closing sample, so at end-of-source nothing remains to emit. Having no finisher prevents two common mistakes: emitting a partial window outside the contract or re-emitting the final window.

If you change the problem to emit a final partial batch, you must redesign end-of-stream behavior. Do not add a flush step merely because Gatherer includes the concept of a finisher.

### 7.2. Why Return the Value of push?

`downstream.push(result)` returns whether downstream can accept more elements. When it returns `false`, downstream wants no further elements; that return value is not a request to retain the result and retry sending it. See [Gatherer.Downstream.push](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Downstream.html).

The integrator returns `true` to keep reading input and `false` to stop. The sample returns `push`'s signal directly so it cooperates with steps like `limit` or `findFirst`; see [Gatherer.Integrator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Integrator.html).

This is cooperative short-circuiting inside a Stream pipeline. It does not automatically create network backpressure, rate-limit external sources, or manage external asynchronous queues.

## 8. Running Against a File and Inspecting Output

Prepare `latency.txt`, one integer millisecond value per line, with no header or blank lines:

```text
10
20
30
40
50
60
70
```

Compile and run from the source directory using JDK 25:

```powershell
java --version
javac --version
javac --release 25 -encoding UTF-8 -d out RollingLatencyLab.java
if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
java -cp out RollingLatencyLab latency.txt rolling.csv 3
if ($LASTEXITCODE -ne 0) { throw 'Data processing failed' }
```

No `--enable-preview` is needed. `rolling.csv` should contain:

```text
startInclusive,endExclusive,averageMs
0,3,20.000
1,4,30.000
2,5,40.000
3,6,50.000
4,7,60.000
```

Start indices are 0-based and end bounds are exclusive. For example, `[1,4)` covers the three samples `20,30,40`.

The sample uses `CREATE_NEW`, so the output file must not already exist; pick a fresh filename on re-runs. If malformed data or an I/O error occurs mid-run, the program fails and the output file may be partially written. Treat the file as complete output only when the run finishes successfully.

`Files.lines` supplies lines on demand rather than loading the entire file into a list. Because the Stream holds a file resource, it must be closed with try-with-resources even on failure or early termination. See [Files.lines](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#lines(java.nio.file.Path,java.nio.charset.Charset)).

In this solution, `Long::valueOf` fails if a line cannot be parsed, and the gatherer fails on out-of-range numbers. There is no skip-invalid-sample step. If another application chooses to skip invalid lines, windows apply to the remaining stream of valid samples and output indices must be redefined accordingly.

## 9. Analyzing Memory Bounds and Complexity

### 9.1. Gatherer State Portion

For `w <= 100,000`, the payload of `long[w]` is:

```text
8 * w bytes <= 800,000 bytes
```

This counts array element payload only, excluding array headers, fields, object headers, and JVM overhead. It is not a measure of total process heap. Because the gatherer retains only the array and a fixed number of scalar fields, state memory is `O(w)` and does not grow with `n`.

The array is allocated for size `w` as soon as the initializer creates state, even if the source turns out to have fewer samples. Bounding `w` is part of the memory contract, not merely checking `w > 0`.

### 9.2. Why Use long for the Sum?

The exercise's value range guarantees:

```text
0 <= sum <= 100,000 * 60,000 = 6,000,000,000
```

This exceeds `int` capacity but fits comfortably in `long`. When sliding, the program subtracts the oldest sample before adding the newest sample, so the sum stays within the proven bound. Conversion to `double` happens only during division for the average; no repeated floating-point addition/subtraction occurs.

The `seen` counter uses `Math.incrementExact` to fail explicitly if `long` overflows rather than wrapping silently. No fixed-width integer type can represent an unbounded mathematical count.

### 9.3. Cost of the Overall Pipeline

| Full-Window Approach | Summation Time | Window Data Retained | If Collecting All Outputs |
| --- | --- | --- | --- |
| `windowSliding` then rescan each window | `O(m * w)` | Depends on library buffering and window representation | Keeping averages: `O(m)`; keeping all windows can be much larger |
| Ring buffer in this lesson | `O(n)` | `O(w)` with a fixed-size array | Still grows `O(m)` if collecting records |

Array allocation also costs `O(w)`; including initialization, the ring-buffer solution is `O(n + w)`. Each post-init update performs `O(1)` arithmetic operations. Parsing, CSV formatting, and I/O costs also matter when measuring a real program.

Each result still allocates a small record, and a `Stream<Long>` source may box values. The solution does not promise zero allocation; it avoids retaining input history and avoids creating a list containing every sample per window.

### 9.4. Scope of the Memory Guarantee

When both source and sink stream incrementally, retained memory has the form:

```text
O(w + L + B_in + B_out)
```

Here `L` is the current line length, and `B_in` and `B_out` are I/O buffers and associated implementation overhead. This model assumes reasonably bounded line lengths in the input and a sink that does not accumulate history.

`Files.lines` is not a reader that enforces a hard line-length cap. On inputs with an enormous line, that line may already be allocated before `Long::valueOf` rejects it. If you need a hard RAM cap even against malformed input, add a bounded reader that limits characters/bytes before constructing a whole line. Checking `line.length()` after creating the `String` does not prevent the preceding allocation spike.

The CSV file on disk still grows as `O(m)`. Bounded heap memory does not imply bounded disk output.

## 10. Early Termination and Unbounded Sources

The ring-buffer gatherer does not need end-of-source to emit full windows. You can pair it with an infinite source and limit the number of outputs:

```java
var firstTwo = Stream.iterate(10L, value -> value)
        .gather(RollingLatencyLab.rollingStats(3))
        .limit(2)
        .toList();
```

This produces two records with `endExclusive` equal to 3 and 4, each with `count = 3` and `sumMs = 30`. Collecting two bounded results here differs from collecting unbounded output from an uncapped source.

Producing two full windows in this direct sequential pipeline requires four samples. Do not infer from this that the underlying I/O layer reads strictly four samples at the byte level; sources may use read-ahead buffers.

Where `limit` is placed changes the requirement:

```java
// Lets at most 100 input samples through: with w = 1,000, no full window exists.
source.limit(100)
      .gather(RollingLatencyLab.rollingStats(1_000));

// Requests at most 100 results: requires 1,099 valid samples to satisfy.
anotherSource.gather(RollingLatencyLab.rollingStats(1_000))
             .limit(100);
```

Both snippets above are intermediate pipelines; a terminal operation is needed to execute them. `source` and `anotherSource` represent two distinct sources because a Stream cannot be reused after a terminal operation has consumed it. See [Stream and Stream.gather contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).

If you insert an alert filter before `limit`, the number of samples read becomes data-dependent:

```java
Stream.iterate(10L, value -> value)
        .gather(RollingLatencyLab.rollingStats(3))
        .filter(stat -> stat.averageMs() > 1_000)
        .limit(2)
        .forEach(System.out::println);
```

This source never yields an average above 1,000, so the pipeline never terminates. Bounded window memory and guaranteed termination are two separate properties to analyze. When there is a business cap on how many samples may be inspected, enforce that cap at the source or design an explicit stopping condition.

## 11. Self-Contained Check Suite for Learners

These checks verify the window contract, value bounds, gatherer reusability, and early termination. They use small inputs so results can be collected with `toList()` for comparison. Create `RollingLatencyChecks.java` alongside `RollingLatencyLab.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public class RollingLatencyChecks {
    private static List<RollingLatencyLab.WindowStat> collect(
            int windowSize, Long... values) {
        return Arrays.stream(values)
                .gather(RollingLatencyLab.rollingStats(windowSize))
                .toList();
    }

    private static void checkEquals(Object expected, Object actual) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError("Expected " + expected + ", got " + actual);
        }
    }

    private static void expectFailure(
            Class<? extends RuntimeException> expected, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException exception) {
            if (expected.isInstance(exception)) {
                return;
            }
            throw new AssertionError("Unexpected exception", exception);
        }
        throw new AssertionError("Expected exception: " + expected.getSimpleName());
    }

    public static void main(String[] args) {
        checkEquals(List.of(), collect(3));
        checkEquals(List.of(), collect(3, 10L, 20L));
        checkEquals(
                List.of(new RollingLatencyLab.WindowStat(3, 3, 60)),
                collect(3, 10L, 20L, 30L));

        var all = collect(3, 10L, 20L, 30L, 40L, 50L, 60L, 70L);
        checkEquals(5, all.size());
        checkEquals(List.of(60L, 90L, 120L, 150L, 180L),
                all.stream().map(RollingLatencyLab.WindowStat::sumMs).toList());
        checkEquals(20.0, all.getFirst().averageMs());
        checkEquals(new RollingLatencyLab.WindowStat(7, 3, 180), all.getLast());

        checkEquals(List.of(0L, 60_000L, 7L),
                collect(1, 0L, 60_000L, 7L).stream()
                        .map(RollingLatencyLab.WindowStat::sumMs)
                        .toList());

        expectFailure(IllegalArgumentException.class,
                () -> RollingLatencyLab.rollingStats(0));
        expectFailure(IllegalArgumentException.class,
                () -> RollingLatencyLab.rollingStats(-1));
        expectFailure(IllegalArgumentException.class,
                () -> RollingLatencyLab.rollingStats(100_001));
        expectFailure(IllegalArgumentException.class, () -> collect(1, -1L));
        expectFailure(IllegalArgumentException.class, () -> collect(1, 60_001L));
        expectFailure(NullPointerException.class, () -> collect(1, (Long) null));

        var reusable = RollingLatencyLab.rollingStats(3);
        var firstRun = Stream.of(10L, 20L, 30L).gather(reusable).toList();
        var secondRun = Stream.of(100L, 200L, 300L).gather(reusable).toList();
        checkEquals(List.of(new RollingLatencyLab.WindowStat(3, 3, 60)), firstRun);
        checkEquals(List.of(new RollingLatencyLab.WindowStat(3, 3, 600)), secondRun);

        var limited = Stream.iterate(10L, value -> value)
                .gather(RollingLatencyLab.rollingStats(3))
                .limit(2)
                .toList();
        checkEquals(List.of(
                new RollingLatencyLab.WindowStat(3, 3, 30),
                new RollingLatencyLab.WindowStat(4, 3, 30)), limited);

        System.out.println("All rolling-window checks passed");
    }
}
```

Run with:

```powershell
javac --release 25 -encoding UTF-8 -d out RollingLatencyLab.java RollingLatencyChecks.java
if ($LASTEXITCODE -ne 0) { throw 'Failed to compile check suite' }
java -cp out RollingLatencyChecks
if ($LASTEXITCODE -ne 0) { throw 'Checks failed' }
```

The checks throw `AssertionError` directly without relying on `-ea`. The line `All rolling-window checks passed` is the expected output when learners run it successfully, not a benchmark figure.

For broader testing, generate small lists of various sizes and compare sums from your custom gatherer against `windowSliding(w)` after filtering to full windows and summing directly. Because the two solutions compute results differently, cross-checking exposes off-by-one overwrites, missing windows, or extra trailing emissions.

## 12. Large-Stream Test Without Materializing an Input List

Create `RollingLatencyLoad.java`:

```java
import java.util.stream.LongStream;

public class RollingLatencyLoad {
    public static void main(String[] args) {
        long sampleCount = args.length > 0 ? Long.parseLong(args[0]) : 1_000_000L;
        int windowSize = args.length > 1 ? Integer.parseInt(args[1]) : 1_024;
        if (sampleCount < 0) {
            throw new IllegalArgumentException("sampleCount must be nonnegative");
        }

        long actual = LongStream.range(0, sampleCount)
                .map(index -> index % 60_001L)
                .boxed()
                .gather(RollingLatencyLab.rollingStats(windowSize))
                .count();

        long expected = Math.max(0L, sampleCount - windowSize + 1L);
        if (actual != expected) {
            throw new AssertionError("Expected " + expected + ", got " + actual);
        }

        System.out.println("windows=" + actual);
    }
}
```

This program generates samples on demand as the pipeline pulls them, keeping only a result count at the terminal operation. It avoids printing every window so console I/O speed does not skew the test.

```powershell
javac --release 25 -encoding UTF-8 -d out RollingLatencyLab.java RollingLatencyLoad.java
if ($LASTEXITCODE -ne 0) { throw 'Failed to compile load test' }
java -Xmx64m -cp out RollingLatencyLoad 1000000 1024
java -Xmx64m -cp out RollingLatencyLoad 10000000 1024
```

Expected counts are `998977` and `9998977`, respectively. Holding `w` constant and increasing `n` can increase runtime and total allocation volume, while the state array stays the same size. Holding `n` large enough and increasing `w` grows the array payload linearly with `w`.

Completing a run without running out of memory is only empirical evidence in that environment. For a full assessment, combine data-structure analysis with observing live heap after GC, allocation rate, and elapsed time. Do not treat pre-GC heap peaks as the sole measure of live retained data.

`-Xmx64m` caps the maximum heap; it does not cap total process memory, which includes other regions managed by the JVM and OS. This exercise specifies no fixed completion time or RAM measurements across machines.

## 13. Changes That Easily Break the Contract

| Change | Consequence to Examine |
| --- | --- |
| Reading input via `readAllLines` or collecting with `toList` before gathering | The entire source sits in RAM |
| Collecting all `WindowStat` items after gathering | Output memory grows with the number of windows |
| Inserting `sorted()` on a huge or infinite source | Requires buffering to sort; an infinite source never reaches global sort completion |
| Using `distinct()` on a history with many unique values | The seen-value set can grow with the data |
| Picking a massive window size because inputs are usually small | Allocation can still be large; configuration limits are needed |
| Sharing one mutable array or list across emitted results | Earlier results may be mutated or retain unexpected references |
| Creating `Ring` once outside the initializer and reusing it across streams | Runs mix state, complicating lifecycle control and thread safety |
| Pushing results into an unbounded queue | A slow downstream causes queue memory to grow |
| Adding a finisher that flushes remaining elements | Can violate policy or emit the final window twice |
| Assuming all data errors are caught when using `limit` | Data past the stop point may never be read or validated |

Built-in window gatherers may allocate containers sized to the window upfront; large window sizes can still consume significant memory even on short inputs. Choose `w` according to a real budget rather than an arbitrary `int` maximum.

### 13.1. Do Not Add parallel as a Default Optimization

The solution chooses `ofSequential` to preserve single-stream ordering. It provides no combiner capable of merging partitions, so do not assume adding `.parallel()` splits state into independent ring buffers while preserving the memory proof.

Designing a parallel-capable window gatherer requires handling windows spanning partition boundaries, emission order, boundary state, and how many partitions hold state concurrently. Simply adding two independent window sums does not solve that. In this exercise, keep the pipeline sequential so the contract and state bounds remain straightforward to verify.

### 13.2. Time Windows and Multi-Key Streams Are Different Problems

“Last 1,000 samples” is not equivalent to “last one second”. With time windows, the sample count within a time interval can spike with input rate; bounding time alone does not bound the number of elements retained.

If computing separately per `sensorId`, one bounded buffer per sensor still lets total memory grow with active sensors:

```text
Total state is roughly O(K * w), where K is the number of active keys retained.
```

To enforce a total budget, you must bound `K`, each per-key state size, and key expiration/eviction rules. Eviction rules also affect result semantics when a sensor reappears later. The current exercise handles only a single ordered stream of samples and a single window.

## 14. Deliverables and Completion Criteria

Complete these steps in sequence:

1. Run the fixed-window exercise and explain why the final batch contains only one sample.
2. Run the sliding-window exercise on an empty source, a source shorter than `w`, and a source longer than `w`; confirm the full-window policy.
3. Write `rollingStats` before checking the reference solution, stating the invariants of the ring array and sum.
4. Run the small check suite, verifying both gatherer reuse across fresh streams and early termination on an infinite source.
5. Read `latency.txt` and write CSV incrementally; verify index bounds and averages for the five sample windows.
6. Run the large synthetic data test, increasing `n` at fixed `w`, then increasing `w` at fixed `n`.
7. Write a short explanation covering state memory, whole-pipeline memory, and total allocations, stating assumptions on the source and sink.

| Criterion | Required Evidence |
| --- | --- |
| Right version | Uses permanent API on JDK 25, without preview |
| Right semantics | `m = max(0, n - w + 1)`, no short windows and no duplicated final window |
| Right arithmetic | Sum does not use `int`; sample and edge-case results match expectations |
| Bounded state | One `long[w]`, explicit `w` cap, no retained history |
| Incremental consumption | Does not collect all windows or records in large-data runs |
| Proper termination | Downstream signal maps directly to the integrator return value |
| No state leakage | Reusing one gatherer across two fresh streams produces independent results |
| Complete analysis | Distinguishes `O(w)`, allocation cost, whole-process heap, and output disk size |

You have completed the exercise when you can pinpoint exactly which data remains retained after each sample, why old samples are evicted from state, and which conditions ensure memory does not grow with the entire input history.
