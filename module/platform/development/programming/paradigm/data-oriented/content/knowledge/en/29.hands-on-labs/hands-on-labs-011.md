# Using JMH and JFR to Verify a Data Layout Change

In the **Hands-On Labs** chapter of the **DATA_ORIENTED_PROGRAMMING** module, we will conduct a reproducible experiment to answer a concrete question: **does switching data from Array of Structures (AoS) to Structure of Arrays (SoA) genuinely pay off on the JVM?** This is a practical test of the module's core thesis: represent data contracts explicitly, reduce hidden mutable state, decouple processing from representation, and evaluate cache locality, batching, ECS, and SIMD **by measurement**, not by slogans.

Two main tools drive the lab:

- **JMH — Java Microbenchmark Harness:** runs microbenchmarks with warm-up, measurement iterations, JVM forks, and profilers, letting us compare *kernels* far more reliably than a hand-rolled `System.nanoTime()` loop.
- **JFR — Java Flight Recorder:** records JVM and application events such as CPU sampling, allocation sampling, garbage collection, and thread activity depending on configuration. JFR helps **explain behavior**; it does not prove a layout optimal from one recording alone.

We will design **two independent questions**. First, when data is already laid out in memory, is `scanSoA` faster than `scanAoS`? Second, if incoming data arrives as AoS and must be **converted AoS→SoA every time**, is `convert+scan` still worthwhile? These two questions must never share a single blurred conclusion.

**Prerequisites:** basic Java knowledge (loops, arrays, objects/records), familiarity with running Maven, and a JDK bundling `javac`, `java`, and `jfr`. The lab targets **JDK 17 or newer**, pinning Maven and **JMH 1.37** to demonstrate reproducibility. Commands serve as instructions for learners to execute in their own workspace; measurements are not pre-filled, and **no claim is made that one structure is always faster**.

## 1. Lab Deliverables

Completing the lab means producing:

1. A Maven project containing JMH benchmarks for **AoS**, **SoA**, and **AoS→SoA→scan**.
2. An equivalent dataset expressed in both layouts, **verifying identical outputs prior to benchmarking**.
3. JMH reports across at least two dataset sizes, multiple `active` densities, and patterns.
4. A `-prof gc` report inspecting **allocation bytes/op**, especially contrasting pre-laid-out scans vs. per-call conversions.
5. At least two separate JFR recordings for baseline and candidate, along with notes on GC/allocation/CPU events.
6. A comparison table documenting **units, run counts, measurement scopes, and data limitations**.
7. A conditional engineering decision: **keep AoS, pilot SoA on the hot path, or gather further evidence**.

**There is no obligation** to prove SoA wins. **If SoA turns out slower**, a sound experiment still succeeds completely: the learner tested a hypothesis empirically rather than blindly applying an unverified "optimization rule".

## 2. Business Context and Technical Question

Suppose a simulation tracks moving entities. Each record contains:

| Field | Logical Type | Read in Hot Loop? | Role |
|---|---|---|---|
| `entityId` | Non-negative integer | Not in sample sum | Entity identification |
| `x, y` | `double` | Yes | Position |
| `vx, vy` | `double` | Yes | Velocity |
| `active` | boolean / 0–1 | Yes | Selects entities to process |
| `category, health` | Integers | No | Illustrative cold fields |

The kernel computes the **sum of coordinates after one simulated movement step**:

\[
S=\sum_{i:active_i}\big((x_i+vx_i\Delta t)+(y_i+vy_i\Delta t)\big).
\]

With \(\Delta t = 0.125\), we choose a power-of-two fraction so fixture arithmetic stays exact in binary floating point, reducing rounding noise during result verification. This is an **illustrative summation kernel**, not a full physics simulator.

Correctness rules:

- Identical `N`, IDs, values, active masks, and element order between AoS and SoA.
- Only `active=true` entities contribute.
- Inactive fields may hold `NaN`; kernels must neither read nor multiply inactive fields into the output.
- Accumulation follows the **exact same scan order**; never use differing rounding results to claim speedup.
- Inputs remain unmutated; benchmarks repeat over the same dataset.
- Each kernel benchmark operates on an already-prepared storage layout **during the kernel-only phase**.

### Why Two Representations?

```text
AoS: Row[] on the heap
    Row(id, x, y, vx, vy, active, category, health)
    Row(id, x, y, vx, vy, active, category, health)
    ...

SoA: group of primitive arrays
    ids      [ id0, id1, id2, ... ]
    x        [  x0,  x1,  x2, ... ]
    y        [  y0,  y1,  y2, ... ]
    vx       [ vx0, vx1, vx2, ... ]
    vy       [ vy0, vy1, vy2, ... ]
    active   [   1,   0,   1, ... ]
    category [  c0,  c1,  c2, ... ]
    health   [  h0,  h1,  h2, ... ]
```

SoA can enable contiguous hot-column scanning and cut pointer indirection. However, it introduces column-synchronization duties, import/export overhead, and may offer zero benefit for mostly object-by-object lookups. **That is a hypothesis to test, not an automatic truth.**

## 3. Experimental Design and Hypotheses

Formulate before running:

**H1 — kernel locality:** at larger working sets, `scanSoA` may reduce time/operation versus `scanAoS` because the CPU scans contiguous primitive arrays.

**H2 — reuse amortization:** when data originates as AoS and is scanned only **once**, `convertThenScan` may run slower than `scanAoS` due to extra allocations and copies.

**H3 — density and pattern:** at 10% or 90% active ratios, field reads and branch prediction behave differently than at 50%; a `periodic` mask can differ from `hashed` even at similar active counts.

**H4 — allocations:** scanning existing arrays may allocate very little or 0 bytes/op under a given JIT configuration; `convertThenScan` creates column arrays and should show noticeably higher allocations.

| Variable | Tested Levels | Held Fixed During Comparison |
|---|---|---|
| Layout | AoS, SoA, convert+scan | Semantics, values, and order |
| Element count `N` | `4096, 65536, 262144` | `N` across variants |
| Active % | `10, 50, 90` | Same mask generation rule |
| Pattern | `periodic, hashed` | Same seed / generation rule |
| Numeric type | `double` | Never switch silently to float |
| Runtime | JDK / GC / flags | Identical environment within comparison group |
| Measurement | JMH avgt µs/op | Never confuse score with throughput |
| Forks | Multiple independent JVM forks | Never conclude from a single run |

These `N` values and densities are **experimental suggestions** that can be scaled down on memory-constrained machines. Never run a massive matrix blindly in a tight environment. Fewer configurations in one run are fine; what matters is **documenting exactly what was tested**.

### Relationship Between Measurement and Explanation

```mermaid
flowchart TD
    A["Shared data contract and golden tests"] --> B["Build equivalent AoS and SoA"]
    B --> C["JMH: scanAoS vs scanSoA"]
    B --> D["JMH: convertThenScan"]
    C --> E["Latency/operation across multiple forks"]
    D --> E
    E --> F["-prof gc: allocation/operation"]
    F --> G["JFR: CPU, allocations, GC (sampled)"]
    G --> H["Conditional interpretation"]
    H --> I["Measure real application end-to-end"]
```

**JMH does not replace JFR; JFR does not replace JMH.** JMH collects controlled timing under benchmark rigor, whereas JFR supplies **runtime behavior clues** subject to its own sampling and instrumentation overhead.

## 4. Preparing JDK, Maven, and JFR Tooling

Before creating the project on the learner's machine, verify:

```bash
java -version
javac -version
mvn -version
jfr --help
```

All commands must point to a full JDK, not merely a JRE. If `java` and `javac` belong to different versions, or Maven uses a different JDK than the benchmark `java` binary, results become hard to reproduce. Record the **exact JDK version, vendor, CPU, core count, RAM, OS, heap flags, and GC** in your report.

**On Windows PowerShell:** `java`, `javac`, `mvn`, and `jfr` use the same syntax once on `PATH`; if a command is missing, check `JAVA_HOME` and your Maven installation rather than falling back to an arbitrary runtime. Windows Terminal/PowerShell works fine; `bash` blocks in this guide show generic command lines rather than Bash-only syntax unless noted.

### Creating the Directory Layout

```text
layout-lab/
  pom.xml
  src/
    main/
      java/
        lab/
          LayoutBenchmark.java
  target/                 # Generated by Maven on build.
  measurements/           # Created by learner for saved outputs, not source code.
```

This is a **project structure created externally by the learner**, not generated files inside this module. The lab requires no personal or sensitive datasets; fixtures are generated deterministically in Java.

## 5. Maven Configuration: JMH and Annotation Processor

The minimal `pom.xml` below uses Java 17, JMH 1.37, Maven Compiler, and Maven Shade Plugin. Versions are **pinned for reproducibility**, not claimed as the newest releases.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>layout-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <jmh.version>1.37</jmh.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.openjdk.jmh</groupId>
      <artifactId>jmh-core</artifactId>
      <version>${jmh.version}</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
        <configuration>
          <annotationProcessorPaths>
            <path>
              <groupId>org.openjdk.jmh</groupId>
              <artifactId>jmh-generator-annprocess</artifactId>
              <version>${jmh.version}</version>
            </path>
          </annotationProcessorPaths>
        </configuration>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-shade-plugin</artifactId>
        <version>3.5.3</version>
        <executions>
          <execution>
            <phase>package</phase>
            <goals><goal>shade</goal></goals>
            <configuration>
              <finalName>benchmarks</finalName>
              <createDependencyReducedPom>false</createDependencyReducedPom>
              <transformers>
                <transformer implementation=
                  "org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                  <mainClass>org.openjdk.jmh.Main</mainClass>
                </transformer>
              </transformers>
            </configuration>
          </execution>
        </executions>
      </plugin>
    </plugins>
  </build>
</project>
```

During compilation, the **JMH annotation processor** generates benchmark metadata and harness glue from `@Benchmark`. Importing JMH and calling benchmark methods in a manual `main()` loop is **not** how valid JMH benchmarks run. If a real project already provides an organization-managed JMH Maven setup, adapt it while keeping JDK/JMH compatible and recording exact versions.

To build and list benchmarks after adding the Java file in the next section:

```bash
mvn -q clean package
java -jar target/benchmarks.jar -l
```

If no benchmarks are listed, verify annotation processing, package/source paths, and inspect Maven output **without `-q`** while diagnosing. If toolchain updates require adjusting a plugin version, do so deliberately and document it in your report.

## 6. Java Source: Three Benchmarks for the Same Computation

Create `src/main/java/lab/LayoutBenchmark.java` with **all** of the code below. All three benchmarks use `double`, the exact same update formula, and the exact same summation order. Only active entities contribute motion data. Inactive entries hold `NaN` sentinels so "branchless multiply by 0" bugs can be exposed in extension exercises.

```java
package lab;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class LayoutBenchmark {
    private static final double DT = 0.125;

    // Logical data represented as one object per entity.
    private static final class Row {
        final long id;
        final double x, y, vx, vy;
        final boolean active;
        final int category, health;

        Row(long id, double x, double y, double vx, double vy,
            boolean active, int category, int health) {
            this.id = id;
            this.x = x;
            this.y = y;
            this.vx = vx;
            this.vy = vy;
            this.active = active;
            this.category = category;
            this.health = health;
        }
    }

    // Group of primitive columns aligned by dense index.
    private static final class Columns {
        final long[] ids;
        final double[] x, y, vx, vy;
        final byte[] active;
        final int[] category, health;

        Columns(int n) {
            ids = new long[n];
            x = new double[n];
            y = new double[n];
            vx = new double[n];
            vy = new double[n];
            active = new byte[n];
            category = new int[n];
            health = new int[n];
        }
    }

    // Deterministic hash: generates a less regular active mask pattern.
    private static int mix32(int value) {
        int x = value + 0x9e3779b9;
        x ^= x >>> 16;
        x *= 0x7feb352d;
        x ^= x >>> 15;
        x *= 0x846ca68b;
        return x ^ (x >>> 16);
    }

    private static boolean activeAt(
        int i, int activePercent, String pattern
    ) {
        int bucket;
        if ("periodic".equals(pattern)) {
            bucket = (i * 73) % 100;
        } else if ("hashed".equals(pattern)) {
            bucket = Integer.remainderUnsigned(mix32(i), 100);
        } else {
            throw new IllegalArgumentException("Unknown pattern");
        }
        return bucket < activePercent;
    }

    private static Row[] generateRows(
        int n, int activePercent, String pattern
    ) {
        if (n < 0 || n > 1_000_000 ||
            activePercent < 0 || activePercent > 100) {
            throw new IllegalArgumentException("Dataset outside lab budget");
        }
        Row[] rows = new Row[n];
        for (int i = 0; i < n; i++) {
            boolean active = activeAt(i, activePercent, pattern);
            // All active values are multiples of 1/16, 1/8, or 1/4.
            double x = active ? (i % 97) * 0.125 : Double.NaN;
            double y = active ? (i % 67) * 0.0625 : Double.NaN;
            double vx = active ? ((i % 9) - 4) * 0.25 : Double.NaN;
            double vy = active ? ((i % 11) - 5) * 0.125 : Double.NaN;
            rows[i] = new Row(
                i, x, y, vx, vy, active, i % 8, 100 - (i % 50)
            );
        }
        return rows;
    }

    private static Columns toColumns(Row[] rows) {
        Columns c = new Columns(rows.length);
        for (int i = 0; i < rows.length; i++) {
            Row r = rows[i];
            c.ids[i] = r.id;
            c.x[i] = r.x;
            c.y[i] = r.y;
            c.vx[i] = r.vx;
            c.vy[i] = r.vy;
            c.active[i] = (byte) (r.active ? 1 : 0);
            c.category[i] = r.category;
            c.health[i] = r.health;
        }
        return c;
    }

    private static double scanRows(Row[] rows) {
        double sum = 0.0;
        for (Row r : rows) {
            if (!r.active) continue;
            sum += (r.x + r.vx * DT) + (r.y + r.vy * DT);
        }
        return sum;
    }

    private static double scanColumns(Columns c) {
        double sum = 0.0;
        for (int i = 0; i < c.active.length; i++) {
            if (c.active[i] != 1) continue;
            sum += (c.x[i] + c.vx[i] * DT)
                 + (c.y[i] + c.vy[i] * DT);
        }
        return sum;
    }

    // Setup: verify every field, mask, and sum across both representations.
    private static void verifyPair(Row[] rows, Columns c) {
        int n = rows.length;
        if (c.ids.length != n || c.x.length != n ||
            c.y.length != n || c.vx.length != n ||
            c.vy.length != n || c.active.length != n ||
            c.category.length != n || c.health.length != n) {
            throw new AssertionError("Column length mismatch");
        }
        for (int i = 0; i < n; i++) {
            Row r = rows[i];
            if (c.ids[i] != r.id ||
                c.active[i] != (r.active ? 1 : 0) ||
                c.category[i] != r.category ||
                c.health[i] != r.health ||
                Double.doubleToLongBits(c.x[i])
                    != Double.doubleToLongBits(r.x) ||
                Double.doubleToLongBits(c.y[i])
                    != Double.doubleToLongBits(r.y) ||
                Double.doubleToLongBits(c.vx[i])
                    != Double.doubleToLongBits(r.vx) ||
                Double.doubleToLongBits(c.vy[i])
                    != Double.doubleToLongBits(r.vy)) {
                throw new AssertionError("Mismatch at entity " + r.id);
            }
        }
        if (Double.doubleToLongBits(scanRows(rows)) !=
            Double.doubleToLongBits(scanColumns(c))) {
            throw new AssertionError("AoS/SoA result mismatch");
        }
    }

    // Independent golden fixture requiring no external test framework.
    private static void verifyGolden() {
        Row[] tiny = new Row[] {
            new Row(7, 0, 0, 0, 0, true, 1, 100),
            new Row(8, Double.NaN, Double.NaN,
                       Double.NaN, Double.NaN, false, 0, 99),
            new Row(9, 2, 3, 4, 5, true, 1, 98)
        };
        // Entity 7 contributes 0; entity 8 is skipped;
        // entity 9: (2+4*0.125)+(3+5*0.125)=6.125.
        double expected = 6.125;
        verifyPair(tiny, toColumns(tiny));
        if (scanRows(tiny) != expected) {
            throw new AssertionError("Golden result mismatch");
        }
        verifyPair(new Row[0], new Columns(0));

        Row[] activeZero = new Row[] {
            new Row(11, 0, 0, 0, 0, true, 0, 100)
        };
        verifyPair(activeZero, toColumns(activeZero));
        if (scanRows(activeZero) != 0.0) {
            throw new AssertionError("Active-zero singleton mismatch");
        }

        Row[] inactiveOnly = new Row[] {
            new Row(12, Double.NaN, Double.NaN,
                       Double.NaN, Double.NaN, false, 0, 100)
        };
        verifyPair(inactiveOnly, toColumns(inactiveOnly));
        if (scanRows(inactiveOnly) != 0.0) {
            throw new AssertionError("Inactive singleton mismatch");
        }
    }

    @State(Scope.Thread)
    public static class AoSState {
        @Param({"4096", "65536", "262144"})
        public int n;
        @Param({"10", "50", "90"})
        public int activePercent;
        @Param({"periodic", "hashed"})
        public String pattern;

        Row[] rows;

        @Setup(Level.Trial)
        public void prepare() {
            verifyGolden();
            rows = generateRows(n, activePercent, pattern);
            // Verify equivalence before JMH samples timings.
            verifyPair(rows, toColumns(rows));
        }
    }

    @State(Scope.Thread)
    public static class SoAState {
        @Param({"4096", "65536", "262144"})
        public int n;
        @Param({"10", "50", "90"})
        public int activePercent;
        @Param({"periodic", "hashed"})
        public String pattern;

        Columns columns;

        @Setup(Level.Trial)
        public void prepare() {
            verifyGolden();
            Row[] rows = generateRows(n, activePercent, pattern);
            columns = toColumns(rows);
            verifyPair(rows, columns);
            // After prepare(), State retains only Columns;
            // the temporary Row[] becomes eligible for GC afterward.
        }
    }

    @Benchmark
    public double scanAoS(AoSState state) {
        return scanRows(state.rows);
    }

    @Benchmark
    public double scanSoA(SoAState state) {
        return scanColumns(state.columns);
    }

    @Benchmark
    public double convertThenScan(AoSState state, Blackhole bh) {
        Columns copied = toColumns(state.rows);
        double sum = scanColumns(copied);
        // Expose the newly created object to JMH, reducing the risk
        // that JIT eliminates allocations/copies not returned directly.
        bh.consume(copied);
        return sum;
    }
}
```

### Explaining the Three Benchmark Paths

| Benchmark | What `@State` Holds | Measured Phases | Excluded Phases |
|---|---|---|---|
| `scanAoS` | `Row[]` | Object scan and summation | Fixture build, JSON, I/O |
| `scanSoA` | `Columns` holding primitive arrays | Columnar scan and summation | AoS→SoA conversion in setup |
| `convertThenScan` | `Row[]` | Allocate columns + copy all fields + scan | Source parsing, result serialization, I/O |

The first two benchmarks compute the same result, yet their **pre-prepared state differs in layout**. The third reveals the cost when layout conversion is needed **per call**. It is **still not an end-to-end request** because it omits real-input validation, networking, persistence, and domain-response assembly.

`bh.consume(copied)` inside `convertThenScan` discourages JIT from eliminating a conversion that production code might need to retain. Even so, JMH and the JIT remain free to optimize while preserving semantics; **never assume every object/array in source allocates identically at runtime**. Inspect `-prof gc` and JFR to observe actual behavior.

### Why `@State(Scope.Thread)`?

Each benchmark thread holds its own state instance, avoiding shared mutable arrays when running with `-t` above 1. By default this lab measures **one thread**, because the primary question concerns layout rather than multi-core contention or memory-bandwidth saturation. Raising thread counts scales memory footprint per worker state and shifts the research question.

### Why Include Cold Fields and Inactive NaNs?

- `category`, `health`, and `entityId` exist in both representations yet **hot scans never read them**, letting us examine the benefit of splitting hot vs. cold fields.
- For inactive entities, `x/y/vx/vy` are `NaN`. An optimization multiplying values by a 0 mask while still reading them yields `NaN` instead of 0 — **not equivalent** to skipping inactive rows.
- The golden test guards **active entities contributing 0**, forbidding truthiness checks on summed values to skip records.

**Fixture limits:** the AoS array holds references to Java objects with `double` fields; SoA holds separate primitive arrays. JIT, alignment, object headers, compressed oops, GC, and caches govern real footprint and speed. Never equate raw field payload bytes with process RSS or automatically assume SoA wins.

## 7. Pre-Check Before Formal Benchmarking

Build:

```bash
mvn clean package
java -jar target/benchmarks.jar -l
```

If the second command prints `scanAoS`, `scanSoA`, and `convertThenScan`, benchmark metadata compiled cleanly. Run a JMH smoke test with a **small parameter set and short measurement windows**:

```bash
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" \
  -f 1 -wi 1 -i 2 -w 200ms -r 300ms \
  -p n=4096 -p activePercent=50 -p pattern=periodic \
  -t 1
```

**The multi-line command above uses POSIX shell `\` line continuation.** On **PowerShell**, run it on a single line:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" -f 1 -wi 1 -i 2 -w 200ms -r 300ms -p n=4096 -p activePercent=50 -p pattern=periodic -t 1
```

A smoke test verifies only that benchmarks **execute without crashing and report proper units**. It is **insufficient** for performance conclusions because sample count and warm-up are tiny. If `@Setup` throws `AssertionError`, that is good news: **correctness blocked a broken optimization** — never "fix" tests by deleting assertions.

### Additional Boundary Cases to Check

| Case | Why |
|---|---|
| N=0, 1 | Neutral output, no out-of-bounds access; Java golden checks empty and active/inactive singletons |
| Active=0%, 100% | Extreme branch ratios and inactive sentinels |
| N=31,32,33 | Tail boundaries when exploring SIMD/chunking later |
| Active zero | Never confuse numeric zero with missing data |
| Inactive NaN | Never read or multiply inactive fields |
| Duplicate ID or lost mapping | Catches schema mismatches if compaction/structural edits are added |
| Large values / overflow | Never trade away precision silently |

The primary JMH parameter grid tests active 10/50/90%; an extension exercise can add `@Param({"0","1","50","99","100"})` and rebuild, or override parameters via `-p` per JMH syntax. Always verify outputs confirm actual `activePercent` values and test boundary cases before comparing performance.

## 8. Running the Main JMH Comparison and Saving Results

To measure all three variants on **one fixed configuration** (`N`, density, pattern), run:

```bash
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" \
  -f 2 -wi 4 -i 8 -w 1s -r 1s -t 1 \
  -p n=65536 -p activePercent=50 -p pattern=hashed \
  -rf json -rff jmh-n65536-half.json
```

**Single-line PowerShell:**

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" -f 2 -wi 4 -i 8 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -rf json -rff jmh-n65536-half.json
```

Option meanings:

| Flag | Meaning |
|---|---|
| `-f 2` | Two independent JVM forks per benchmark/configuration |
| `-wi 4` | Four warm-up iterations |
| `-i 8` | Eight measurement iterations |
| `-w 1s` | Each warm-up iteration lasts roughly 1 second |
| `-r 1s` | Each measurement iteration lasts roughly 1 second |
| `-t 1` | One benchmark thread; multi-core scaling excluded for now |
| `-p n=65536` | Identical entity count across all variants |
| `-p activePercent=50` | Target ~50% active under fixture generation rule |
| `-p pattern=hashed` | Deterministic pseudo-random pattern |
| `-rf json -rff ...` | Save machine-readable report for verification |

These fork and iteration counts are practical teaching settings, **not a universal statistical standard for every system**. If variance is high, increase runs and control noise; on resource-limited machines, shrink `N` or run fewer combinations first.

### Expanding the Matrix

Sweep across parameter combinations with the same command:

```text
N ∈ {4096, 65536, 262144}
activePercent ∈ {10, 50, 90}
pattern ∈ {periodic, hashed}
benchmark ∈ {scanAoS, scanSoA, convertThenScan}
```

You do not have to run the entire grid first. An easy-to-interpret starter subset is:

1. `N=4096, active=50, hashed` — relatively small working set.
2. `N=262144, active=50, hashed` — larger working set.
3. `N=262144, active=10, hashed` — sparse active records.
4. `N=262144, active=90, hashed` — nearly all records active.
5. `N=262144, active=50, periodic` — altered branch predictability pattern.

From there, if CPU cache, NUMA, or SIMD questions arise, refine `N` and layout details. Log exact inputs and results for every configuration.

## 9. Reading JMH Scores Without Unit Confusion

Here we configure:

```java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
```

JMH therefore prints scores in **microseconds per operation (µs/op)**: **lower scores** mean a single benchmark call completed faster under that configuration. It is **neither automatically p99 request latency** nor request/s throughput.

Illustrative table (**HYPOTHETICAL NUMBERS ONLY, NOT EXECUTED RESULTS**):

| Config N=65536, active=50%, hashed | Hypothetical Score | Unit |
|---|---:|---|
| `scanAoS` | 100 | µs/op |
| `scanSoA` | 75 | µs/op |
| `convertThenScan` | 280 | µs/op |

Based solely on those hypothetical figures, `scanSoA` cuts kernel time roughly 25% below `scanAoS`, **yet** import+scan costs far more than the AoS kernel. The right conclusion is: **"SoA is worth testing when data can persist in columns and be reused; avoid converting per single-pass request when conversion cost outweighs kernel savings"**.

### Converting Units to Match Work Units

If an operation scans `N` slots and JMH reports `t_{\mu s}` µs/op:

\[
\text{slots/s}=\frac{N}{t_{\mu s}\times10^{-6}}.
\]

That measures **slots scanned per second**, not active entities processed per second or production requests/s. To report `active entities/s`, replace `N` with the **actual active count**; under `hashed`, true active density on finite `N` can deviate slightly from 50%.

### Common Misinterpretations

- Never call `Score Error` p99 latency; JMH computes it as a confidence/error margin per harness methodology.
- Never compute "25% faster" via `(100-75)/75` and claim a 25% time reduction: that is **33.3% higher ops/s** in the example, distinct from a **25% lower time/op**.
- Never compare `avgt µs/op` directly against a `thrpt ops/s` table without unit conversion.
- Never equate **one benchmark iteration** with a complete service request.
- Never sum or average scores across different `N` into one "overall score" without weighting by production workload.

## 10. Measuring Allocations with `-prof gc`

JMH's GC profiler reports GC and allocation metrics where supported by the runtime. Run one small configuration across the three benchmarks:

```bash
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" \
  -f 2 -wi 3 -i 5 -w 1s -r 1s -t 1 \
  -p n=65536 -p activePercent=50 -p pattern=hashed \
  -prof gc
```

**PowerShell:**

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*" -f 2 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -prof gc
```

Common metrics (depending on runtime and JMH version):

| Metric | Typical Unit | Meaning |
|---|---|---|
| `gc.alloc.rate.norm` | **B/op** | Normalized allocated bytes per benchmark operation |
| `gc.alloc.rate` | MB/sec per profiler | Estimated allocation rate |
| `gc.count` | GC event count | GC cycles observed within profiler scope |
| `gc.time` | ms | GC time observed by the profiler |

**Never infer zero allocations from `gc.count=0` on a short run.** The garbage collector may simply not have triggered yet despite heavy allocation. `gc.alloc.rate.norm` reflects conditional thread/runtime allocation tracking; tools may report `N/A` if unsupported, or show slight harness overhead.

### Qualitative Expectations

- `scanAoS`, `scanSoA`: data is allocated in `@Setup(Level.Trial)`, so kernels **have the chance** to allocate 0 B/op per invocation. Treat this as a **hypothesis** to verify via metrics.
- `convertThenScan`: `toColumns` creates an object holding multiple arrays and copies fields. If arrays materialize, `B/op` should sit **well above** kernel-only paths.
- `-prof gc` **does not tell you** which objects stay retained, why GC fired at a given moment, or how real application ingress/egress allocates.

### Estimating Minimum SoA Payload

Each entity holds:

```text
long id            = 8 bytes
double x,y,vx,vy   = 4 × 8 = 32 bytes
byte active        = 1 byte
int category/health= 2 × 4 = 8 bytes
----------------------------------
Column payload     = 49 bytes/slot
```

With `N=65536`:

\[
49\times65\,536=3\,211\,264\;\text{bytes}
\approx3.0625\;\text{MiB}.
\]

This covers **primitive array payload only**, excluding array headers, alignment, the `Columns` object, harness/GC allocations, or live retained data. `gc.alloc.rate.norm` for `convertThenScan` **need not equal 49N exactly**, because JIT/escape analysis and runtime bookkeeping alter observed bytes. Whenever numbers diverge sharply, inspect with JFR or a profiler rather than guessing.

## 11. Which Questions Does JFR Answer in This Lab?

JFR captures event recordings that supply **investigative leads**:

| Question | JFR Signals to Inspect | Important Limitations |
|---|---|---|
| Where is CPU busy? | Execution/CPU samples and stacks when enabled | Sampling intervals, JIT inlining, stack visibility |
| Is there allocation churn? | Object allocation samples, class types, stacks | Sampling does not list every single allocated object |
| Does GC impact behavior? | GC events, pauses, heap summaries when enabled | Total recording GC time does not automatically attribute per operation |
| What about threading/scheduling? | Thread events if enabled | Not directly equivalent to request p99 |
| Are objects retained long-term? | Combine heap analysis, live set, GC, allocation profiles | Allocation samples are **not** retained heap size |

**JFR does not measure L1/LLC cache misses or DRAM bandwidth by default.** Hardware counters require a PMU-capable profiler along with verified events and permissions. Never claim "SoA reduced cache misses by 40%" based solely on a JFR file with fewer allocation samples.

### Choosing "profile" vs. "default" Settings

The JDK ships `default` (low-overhead focus) and `profile` (richer profiling events, higher overhead) configurations. This lab uses `settings=profile` for **diagnostic runs**, then returns to **JFR-off** JMH runs for final timing decisions. Event availability and sampling frequency depend on JDK distribution, version, and `.jfc` template.

Recordings with `jdk.ObjectAllocationSample` events identify **relative** allocation hot spots; they never substitute for `B/op` from `-prof gc` or a full allocation profiler. If an event is absent, record **no data observed** rather than asserting "allocation=0".

## 12. Capturing JFR for AoS and SoA Inside JMH Forked JVMs

To prevent overwriting recordings, capture **separate runs**, each with `-f 1` and a distinct filename. JMH's `-jvmArgsAppend` passes JVM arguments into the **forked benchmark JVM**. This matters because enabling JFR only on the launcher process omits the forked JVM running the benchmark workload.

### 12.1. Recording AoS

From the project root, run on one line:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.scanAoS" -f 1 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -jvmArgsAppend "-XX:StartFlightRecording=filename=recording-aos.jfr,settings=profile,dumponexit=true"
```

### 12.2. Recording SoA

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.scanSoA" -f 1 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -jvmArgsAppend "-XX:StartFlightRecording=filename=recording-soa.jfr,settings=profile,dumponexit=true"
```

### 12.3. Recording Conversion + Scan

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.convertThenScan" -f 1 -wi 3 -i 5 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed -jvmArgsAppend "-XX:StartFlightRecording=filename=recording-convert.jfr,settings=profile,dumponexit=true"
```

**These are sample commands, not pre-captured recordings.** Running a single fork per command with unique filenames keeps baseline vs. candidate clean. To record multiple forks, specify **distinct filenames per fork** or a profiler-managed recording naming scheme; never point concurrent forks at one path.

### Why Care About JMH Forks?

```text
Shell
  |
  v
JMH launcher (selects benchmarks and coordinates)
  |
  +--> Forked JVM #1: @Setup -> warm-up -> measure -> exit
            |
            +--> JFR recording (when JVM flag is passed to fork)

Do not profile the launcher process and mistake it for hot code.
```

The recordings above span **startup, setup, warm-up, and measurement**, without isolating measurement iterations alone. If `@Setup` allocates huge `Row[]`/`Columns`, JFR captures setup allocations. Inspect timelines, phases, and stack traces when available; never divide total recording allocation events to infer exact hot-loop `bytes/op`.

### Permissions and Environment

JFR ships in most OpenJDK 17+ builds, yet **tools/flags may be restricted** in managed containers, sandboxes, or custom runtimes. If recording creation fails, verify `java -version`, write permissions, disk space, and error output; never assume measurements succeeded.

## 13. Inspecting Recordings with the `jfr` CLI

The JDK provides the `jfr` tool to inspect recordings. Once JMH forks exit and files exist:

```bash
jfr summary recording-aos.jfr
jfr summary recording-soa.jfr
jfr summary recording-convert.jfr
```

`jfr summary` lists event types and event counts, verifying **recordings actually contain data** before interpretation. Missing events can mean disabled settings, low activity, missed sampling, or runtime limits; **never conclude "did not happen"** simply because zero lines appear.

### Viewing Useful Events

```bash
jfr print --events jdk.GarbageCollection,jdk.CPULoad \
  recording-aos.jfr

jfr print --events jdk.ObjectAllocationSample \
  recording-convert.jfr
```

**Single-line PowerShell**, for example:

```powershell
jfr print --events jdk.ObjectAllocationSample recording-convert.jfr
```

When recordings contain many events, `jfr print` emits verbose text; filter specific events via CLI, redirect to a file, or inspect in **Java Mission Control (JMC)** if available. Export JSON for analysis:

```powershell
jfr print --json --events jdk.ObjectAllocationSample recording-convert.jfr > recording-convert-allocation.json
```

This JSON file is a **learner's diagnostic log**, not pre-generated module output. Guard retention and sensitive data when capturing JFR on real services; **never upload internal production recordings** to unapproved external tools.

### Observations Table to Record

| File | Events to Inspect | Question |
|---|---|---|
| `recording-aos.jfr` | CPU/GC/allocation samples | Does non-scan activity dominate the recording? |
| `recording-soa.jfr` | CPU/GC/allocation samples | Do setup or GC behaviors differ from baseline? |
| `recording-convert.jfr` | Allocation samples and GC | Which stacks allocate `double[]`/`long[]`/`byte[]`/`int[]`? |

**Never treat the count of `ObjectAllocationSample` events as exact allocated object counts.** Sampling captures only a subset; event weights/sampling configuration govern estimation. To compare `bytes/op`, pair with JMH `gc.alloc.rate.norm` in dedicated runs.

## 14. JFR Allocations: Distinguishing "Created Objects" from "Live Memory"

The representations show different allocation footprints:

- **AoS:** inside `@Setup`, `generateRows` allocates `Row[]` and individual `Row` objects. Yet `scanAoS` loops over existing data and may allocate nothing per op.
- **SoA:** inside `@Setup`, building temporary `Row[]` and calling `toColumns` creates both objects and primitive arrays. Once `@Setup` finishes, temporary AoS objects become **eligible** for GC, though GC might not collect them immediately.
- **convertThenScan:** `toColumns` executes on **every benchmark invocation**; creating primitive arrays should stand out prominently in allocation samples.

Never misattribute SoA `@Setup` allocations to `scanSoA`. Conversely, seeing zero allocation samples in `scanAoS` **does not prove** an end-to-end AoS request allocates nothing while parsing and serializing.

### Allocations, Retained Heap, and RSS Differ

| Metric | Meaning | Appropriate Tool |
|---|---|---|
| Allocated bytes/op | Total new bytes allocated per measured operation | `-prof gc` / allocation profiler if supported |
| Object allocation samples | Allocation sites caught by sampling | JFR allocation events |
| Heap used / live set | Objects currently retained by the runtime | GC/heap tools, heap snapshots |
| RSS | Process resident memory seen by OS | OS/container/process metrics |
| Peak RSS | Peak resident memory across an interval | OS/cgroup monitoring with suitable sampling |

An object pool can drop `B/op` while inflating retained RAM. A layout doing one huge setup allocation can show low steady-state allocations yet higher memory footprint; the lab's point is **weighing multiple metrics**, not minimizing object count everywhere.

## 15. JFR CPU Samples and JIT: Reading Signals in Context

JFR can emit execution/CPU samples when enabled; stack traces and method groupings hint where hot code spends cycles. However:

- **Sampling** does not yield exact per-instruction timing.
- **Inlining** can fold source methods away from standalone stack frames.
- **JIT compilation, class loading, GC, and setup allocations** all appear inside recordings.
- Very short benchmarks capture few samples; ensure sufficient duration and work.
- Enabling JFR alters overhead/timing, so **never rely solely on JFR-enabled runs for final timing decisions**.

### Recording an Observation Log

Template for learners to complete after opening a recording:

```text
File: recording-soa.jfr
JDK + settings: <version, JFC profile>
Present events: <names and counts>
Hot stack(s): <...>
GC events: <...>
Allocation samples by class/stack: <...>
Observed phases: setup / warm-up / measure / shutdown / unclear
Limitations: <sampling, missing stacks, mixed phases>
```

Never invent CPU events or allocation stacks if absent from the file. **JFR is investigative evidence**, not a table claiming "AoS always causes X misses, SoA always causes Y misses".

## 16. Can JMH and JFR Point to Different Conclusions?

Yes — usually because they answer **different questions**.

Hypothetical example:

1. JMH `scanSoA` scores fewer µs/op than `scanAoS`.
2. `-prof gc` shows near 0 B/op for both hot scans.
3. JFR `recording-soa.jfr` shows heavy `Row[]` allocation from setup, just as `recording-aos.jfr` shows setup `Row` allocations.
4. JFR `recording-convert.jfr` shows heavy primitive-array allocations during scan+convert.

There is no contradiction: **JFR recordings cover more lifecycle phases than benchmark timing**, while `-prof gc` measures allocation per benchmark invocation. Failing to separate phases turns "SoA allocated more in JFR" into a misreading of `@Setup`.

### Reconciliation Rules

| If You Observe... | Avoid Jumping To... | Do Instead... |
|---|---|---|
| Lower µs/op for SoA | Every request runs faster | Measure conversion and end-to-end |
| Many `double[]` allocations in JFR | SoA kernel allocates every loop | Check stack, phase, and `B/op` |
| Zero GC events | Zero allocations occurred | Check allocation rate and duration |
| Few JFR samples | No hotspot exists | Lengthen workload or check settings |
| Overlapping JMH error bars | Layouts are definitely identical | Add independent forks, check effect size |
| JMH shifts with JFR enabled | Benchmark is untrustworthy | Account for profiling overhead; time cleanly |

**Running clean JMH runs for timings and separate profiling runs for explanation** is simpler and safer than squeezing every conclusion from one JFR recording.

## 17. Avoid Concluding "SoA Is Definitely More Cache-Friendly" From Allocations Alone

JMH and JFR as used here **do not directly measure L1D/LLC cache misses or DRAM bandwidth**. A faster SoA scan may reflect locality, or it may reflect:

- Fewer pointer dereferences and reference loads.
- Different JIT inlining and instruction mix.
- Different branch prediction after compiler codegen.
- Loop optimizations, range-check elimination, or vectorization.
- Cache/TLB behavior, GC, heap layout, and CPU clock scaling.
- Environment noise, OS scheduling, NUMA, or fork-to-fork variance.

Pinpointing microarchitectural causes requires tools like **Linux `perf`, `async-profiler` with hardware events, or CPU vendor profilers** where supported. Even then, verify:

1. CPU/OS support, PMU permissions, and event definitions.
2. Exact event semantics (L1 load misses vs. LLC demand misses).
3. Normalization per record or MPKI over **identical scopes**.
4. Multiplexing and `time enabled/running` ratios.
5. Never compute DRAM bandwidth straight from one generic miss counter.

**This lab succeeds even without hardware counters.** Timing plus allocation/GC metrics often suffice to judge layout fit for a workload, provided conclusions stay scoped to the evidence.

## 18. Testing Working Sets and Density: Expanding the Method

Layout changes rarely **win or lose uniformly across `N`**:

```text
Small N:
  Data may fit in CPU caches; loop overhead and JIT matter strongly.

Medium N:
  Differences in dereferences, object shapes, and locality may clarify.

Large N:
  Working set, memory bandwidth, TLB, and GC pressure may dominate.
```

This is a directional mental model without assuming your machine's exact cache sizes. Tabulate **time/op or slots/s against `N`** for each layout and workload; avoid guessing exact cache boundaries from a single `N`.

### Patterns and Active Density

In this lab:

- `periodic` uses a deterministic index pattern.
- `hashed` hashes indices with fixed bit-mixing before bucketing.
- `activePercent=10/50/90` controls target active ratios.

When comparing patterns, record **actual `K`** since on finite `N`, 50% is only an approximate target. Branch predictors can learn periodic masks while `hashed` can defeat prediction on some hardware, **though behavior is never guaranteed across all CPUs/JITs**.

The lab checks: **given the same `N`, do differing `K/N` and mask orderings shift the AoS/SoA ratio?** Never cherry-pick one random mask that happens to flatter a preferred layout.

## 19. Example Break-Even Calculation by Reuse Count

Separate costs:

\[
T_{\mathrm{AoS}}(k)=kT_{\mathrm{scan,AoS}},
\]

\[
T_{\mathrm{SoA}}(k)=T_{\mathrm{convert}}+
kT_{\mathrm{scan,SoA}}+T_{\mathrm{export}}.
\]

With **purely hypothetical numbers**:

| Cost | Hypothetical Value |
|---|---:|
| One AoS scan | 110 µs |
| One SoA scan | 85 µs |
| One AoS→SoA conversion | 155 µs |
| Final export | 0 µs (simplified model only) |

SoA breaks even when:

\[
155+85k<110k
\iff k>6.2.
\]

For integer `k`, the model predicts SoA pulls ahead starting at `k=7`. Yet if export takes 70 µs or data must reconvert every tick, the break-even shifts.

**Never report hypothetical numbers as JMH results.** Use your own measured scores to estimate `T_{\mathrm{scan}}` and `T_{\mathrm{convert}} \approx T_{\mathrm{convertThenScan}}-T_{\mathrm{scanSoA}}`, bearing in mind subtracting noisy estimates differs from direct isolated measurement; to decide firmly, **measure `k` total passes with real output** directly.

### Bonus Question: Maintainability

If SoA wins only for `k≥7` while most production requests scan once, does it pay to add column synchronization, ID↔offset mappings, and buffer ownership? Often **no**. A small subsystem with huge `k` may still justify specialized optimization.

## 20. Recording Results in a Reproducible Comparison Table

Do not just paste a terminal screenshot. Record complete dimensions:

| Report Column | Value to Save |
|---|---|
| `benchmark` | JMH method name |
| `n` | Entity / operation count |
| `activePercent` | Target % and actual `K` if measured |
| `pattern` | `periodic` or `hashed`; seed / rule |
| `mode` | `avgt` |
| `score` | Mean JMH score |
| `scoreUnit` | `µs/op` |
| `scoreError` | Error margin reported by JMH |
| `forks/iterations` | JVM fork count and warm-up/measurement rounds |
| `B/op` | `gc.alloc.rate.norm` if available |
| `JFR` | Recording filename if inspected |
| `JDK/CPU/OS` | Execution environment |
| `correctness` | `PASS/FAIL` and oracle check |

**Blank template for learners to fill in** (never fabricate scores):

| N | Active | Pattern | AoS (µs/op) | SoA (µs/op) | Convert+scan (µs/op) | B/op convert |
|---:|---:|---|---:|---:|---:|---:|
| 4096 | 50% | hashed | ... | ... | ... | ... |
| 65536 | 50% | hashed | ... | ... | ... | ... |
| 262144 | 10% | hashed | ... | ... | ... | ... |
| 262144 | 50% | hashed | ... | ... | ... | ... |
| 262144 | 90% | hashed | ... | ... | ... | ... |
| 262144 | 50% | periodic | ... | ... | ... | ... |

**Never take the median of three JMH scores and call it p50 request latency**: they measure different scopes. JMH scores reflect controlled benchmark operations, whereas end-to-end p50/p95/p99 require instrumenting requests from ingress to completion.

### Archiving Source and Environment

If `Row` or column fields later evolve, old scores stop being directly comparable. Archive source revision/tag, POM, JMH commands, JSON reports, JFR files, and written notes. For real data, enforce storage permissions, encryption, and retention rules.

## 21. Correctness Remains a Prerequisite Even in Performance Labs

Although this lab generates fixtures in code, anticipate real integration pitfalls:

| Situation | Potential Bug | Appropriate Test |
|---|---|---|
| N=0 | Indexing element 0 or divide-by-zero | Empty input, neutral output |
| N=1, inactive | Accumulating `NaN` sentinel | Expected sum = 0 |
| Active value = 0 | Treating 0 as absent | Golden active-zero |
| Mismatched column lengths | Out-of-bounds or misread slot | Reject at trusted boundary |
| Large IDs | `int` overflow or truncation | `long`/persistent ID domain tests |
| Permuted columns | Reading fields from wrong entity | Compare per ID, not checksums alone |
| Float32 replacing double | Precision loss | Tolerance contract & accumulation test |
| Reordered reduction | Different rounding | Explicit exact/approx contract |
| Buffer reuse | Reading overwritten data | Snapshot / lease tests |
| ECS swap-remove | Stale dense offset | Generation / world-ID tests |
| Parallel scatter | Two workers write same slot | Prefix / barrier / disjoint checks |

### A Worthwhile Extension Experiment

Try adding `scanMasked`:

```java
// Counter-example idea only, NOT equivalent to original kernel:
// double sum = 0;
// for (int i = 0; i < c.active.length; i++) {
//     sum += ((c.x[i] + c.vx[i] * DT)
//           + (c.y[i] + c.vy[i] * DT)) * c.active[i];
// }
```

With inactive `NaN` values, `NaN * 0` still evaluates to `NaN`, poisoning the sum. If a "branchless" variant runs faster yet fails equivalence, **exclude it from optimization choices**. Never change sentinel values in tests to hide bugs unless an **approved data-contract change** authorizes it.

## 22. Why Must JMH Use `@State` and `@Setup` Properly?

A naive hand-rolled microbenchmark mixes setup and kernel:

```java
long start = System.nanoTime();
Row[] data = generateRows(n, percent, pattern);
double result = scanRows(data);
long elapsed = System.nanoTime() - start;
```

That measures **fixture creation** alongside hot scanning. It makes sense only if production builds inputs from scratch every call, never as an apples-to-apples comparison against pre-built SoA.

JMH cleanly separates phases:

```text
JVM fork:
   @Setup(Level.Trial)
      └── create fixture and verify equivalence
   Warm-up iterations
      └── invoke @Benchmark repeatedly
   Measurement iterations
      └── invoke @Benchmark repeatedly, record timings
   @TearDown (if present)
      └── release resources per design
```

In this lab, `generateRows` stays out of `scanAoS` and `scanSoA`. Conversion `toColumns` **intentionally** runs inside `convertThenScan` because that variant specifically measures layout-conversion cost.

### `@State(Scope.Thread)` vs. `@State(Scope.Benchmark)`

- `Scope.Thread`: one state instance per thread, cleanly isolating mutable state.
- `Scope.Benchmark`: one shared state instance across benchmark threads, useful for explicit read-only sharing or contention studies.

When raising `-t` with shared state to measure multi-thread throughput, analyze **read/write ownership, NUMA, GC, and memory bandwidth**. Never compare multi-thread throughput directly against single-thread latency without relabeling metrics clearly.

## 23. Why Doesn't "No `new` in Source" Prove 0 B/op?

A method containing zero `new` keywords can still allocate temporary objects through:

- Autoboxing, streams, iterators, lambda captures.
- String concatenation/formatting.
- Type conversions.
- Exceptions/tracing on hot paths.
- Nested helper calls.

Conversely, source containing `new` may see JIT escape analysis eliminate allocations completely. Therefore `gc.alloc.rate.norm` and allocation profiles provide **runtime empirical evidence**, never static `new`-counting.

### Analyzing `convertThenScan`

`toColumns` constructs:

```text
Columns object
 long[] ids
 double[] x
 double[] y
 double[] vx
 double[] vy
 byte[] active
 int[] category
 int[] health
```

The question to check empirically is: **do these arrays materialize per operation, roughly how many bytes do they allocate, and do GC pressure and time exceed `scanAoS`?** Passing `copied` to `Blackhole.consume` exposes converted structures to JMH, limiting dead-code elimination, yet **offers no absolute allocation guarantee**.

To benchmark excluding cold fields, alter the column schema openly across both versions and re-measure; never strip `category/health` copies out of one variant while calling both equivalent if production requires those fields.

## 24. Applying JFR to Real Applications Instead of JMH Alone

JMH isolates individual kernels. Integrating a layout change into production requires observing full request phases:

```mermaid
flowchart LR
    A["Load/parse real input"] --> B["Validate schema + ID"]
    B --> C["Materialize AoS/SoA"]
    C --> D["K scan/update passes"]
    D --> E["Materialize output"]
    E --> F["Commit / response"]
    F --> G["End-to-end latency and success rate"]
```

Additional signals to measure:

- Conversion/serialization cost (if run per request).
- Successful throughput (records/s, requests/s, or ticks/s per defined work unit).
- p50/p95/p99 latency **from true ingress to completion**.
- Errors, timeouts, retries, backlog, queue wait, and rejected work.
- Allocation rate, GC pauses, and peak RSS.
- Memory retained after peak load, especially with pools or double buffering.
- Correctness verified per **entity ID and every field**, not totals alone.

**A JFR recording from a live application can contain sensitive data, stack traces, or internal parameters.** Collect and share strictly under organizational policies and permissions; never upload raw production recordings carelessly.

### Never Infer End-to-End p99 Directly from JFR

CPU sample duration or busy percentage is not request latency. End-to-end p99 demands per-request histograms/tracing or well-modeled load tests with realistic arrival rates. If timed-out requests drop out of success histograms, a low p99 can mask surging error rates.

## 25. Sources of Noise to Document in JVM Benchmarks

| Noise Source | Symptom | Mitigation / Documentation |
|---|---|---|
| JIT warm-up / tiering | Early iterations run slower | Adequate warm-up, multiple forks, keep cold/warm separate |
| GC during measurement | Latency spikes / high variance | `-prof gc`, JFR, heap sizing, repeated runs |
| Heap size / GC policy shifts | `B/op` and timing change | Pin and record `-Xms`/`-Xmx`/GC flags |
| CPU turbo / thermal throttling | Drifting clocks and scores | Idle test host, fixed power profile, repeat checks |
| Background processes | Erratic score swings | Isolate machine or document background load |
| Cache working-set effects | Tiny `N` fits cache easily | Sweep multiple `N` and hot/cold access patterns |
| Page faults / NUMA | Runs land on different cores/nodes | Inspect thread placement and profile when needed |
| Fork differs from prod | Kernel wins yet e2e lags | Validate on production-like app/traffic |
| JFR instrumentation overhead | Timings shift with JFR active | Separate clean timing runs from JFR profiling runs |
| Dead-code elimination | Suspiciously fast scores | Verify outputs, use Blackhole, golden checks |

### Never Force GC Per Op to "Level the Playing Field"

Calling `System.gc()` or squeezing the heap abnormally shifts workload behavior dramatically. That becomes a synthetic **GC stress test**, unrepresentative unless production behaves identically. Measure under realistic JVM settings first, then run sensitivity sweeps as a separate experiment.

## 26. Common Issues and Troubleshooting

| Symptom | Likely Cause | Diagnostic Check |
|---|---|---|
| `javac` missing | JRE installed instead of JDK, or bad `PATH` | `javac -version`, `JAVA_HOME` |
| `mvn` missing | Maven not installed or not on `PATH` | `mvn -version` |
| JMH lists zero benchmarks | Annotation processor skipped / wrong package | Inspect Maven build log, `META-INF/BenchmarkList` |
| `no main manifest attribute` | Shade/manifest misconfigured | Inspect Shade config and built JAR |
| `NoClassDefFoundError` | Dependencies missing from fat JAR | Inspect shaded JAR contents and dependency tree |
| `@Setup` throws AssertionError | Fixture/columns/sums mismatch | Fix correctness bug, never drop assertions |
| `-p` rejects parameter | Wrong `@Param` name or syntax | `java -jar ... -h` and source annotations |
| `-prof gc` shows missing metrics | Unsupported runtime/profiler | Record `N/A`; verify JDK/JMH compatibility |
| Missing `.jfr` file | JVM args didn't reach fork, permissions, fork crash | Check `-jvmArgsAppend`, `-f 1`, JVM logs, path |
| `jfr summary` shows no allocations | Event disabled or zero samples | Check settings, recording timeline; never infer zero |
| JFR shows only setup/JIT | Recording spans multiple phases | Check stacks/timeline, raise hot-loop share |
| High JMH variance | JIT, scheduling, thermals, GC, or tiny `N` | More forks, reduce noise, re-run |
| Fast SoA scan yet huge convert cost | Copy and allocations dominate | Check reuse amortization, skip per-request conversion |
| Excessive peak RSS | Both layouts live together, pooling, uncollected setup | Profile retained heap and lifetimes; never guess from `B/op` |

### A Classic Flawed Conclusion

JMH `scanSoA` beats `scanAoS` by 15%, while `convertThenScan` runs twice as slowly as AoS. Yet the team announces "convert all DTOs to SoA". That is **unsupported extrapolation**. The real questions are: **which layout does production data already arrive in, how many scans reuse it, must objects be re-exported afterward, and does maintenance cost justify the gain?**

## 27. Important Extension: Reusing the Same Data Over `k` Scans

A single-scan benchmark misses **multi-tick simulations updating or scanning the same data repeatedly**. When production keeps SoA columns across `k` passes, conversion occurs **once**.

Learners can add these three methods **inside class `LayoutBenchmark`**, alongside the initial three `@Benchmark` methods:

```java
@Benchmark
public double tenScansAoS(AoSState state) {
    double checksum = 0;
    for (int step = 0; step < 10; step++) {
        checksum += scanRows(state.rows);
    }
    return checksum;
}

@Benchmark
public double tenScansSoA(SoAState state) {
    double checksum = 0;
    for (int step = 0; step < 10; step++) {
        checksum += scanColumns(state.columns);
    }
    return checksum;
}

@Benchmark
public double convertThenTenScans(
    AoSState state, Blackhole bh
) {
    Columns copy = toColumns(state.rows);
    double checksum = 0;
    for (int step = 0; step < 10; step++) {
        checksum += scanColumns(copy);
    }
    bh.consume(copy);
    return checksum;
}
```

**Scope limitation:** this performs **10 read-only scans summing a total**, not a stateful simulation mutating coordinates over 10 ticks. Write-heavy per-tick algorithms demand update input/output contracts, ownership/double-buffering, and validation; never extrapolate read-only scans to write-heavy workloads.

### Measuring at Identical `N`, Density, and Pattern

After rebuilding, compare:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.*(tenScans|TenScans).*" -f 2 -wi 4 -i 8 -w 1s -r 1s -t 1 -p n=65536 -p activePercent=50 -p pattern=hashed
```

The regex matches both `tenScans...` and `...TenScans...` because JMH method matching is case-sensitive. Run `-l` to verify exact names first; adjust filters if your names differ.

The work unit is now **10 scans**, so compare **µs/10 scans** across all three options. Never compare these raw numbers against **µs/1 scan** from the earlier benchmarks without adjusting work units. Dividing by 10 approximates per-pass time inside a 10-pass group, though outer loops and JIT differ; end-to-end decisions should compare full groups directly.

### Presenting Results

| Option | Metric | Meaning |
|---|---|---|
| `tenScansAoS` | tA, µs/10 scans | Baseline over existing objects |
| `tenScansSoA` | tS, µs/10 scans | Data already columnar before scan batch |
| `convertThenTenScans` | tC, µs/(convert+10 scans) | Convert once then reuse for `k` passes |

If `tC < tA` at realistic `N` and densities, that evidences SoA **may** pay off on workloads with **10× reuse**. If `tC > tA`, kernel-only scores provide zero general reason to push requests through SoA.

## 28. Raising Thread Count: A New Question Requiring New Interpretation

After single-thread runs, you can explore:

```powershell
java -jar target/benchmarks.jar ".*LayoutBenchmark.scanSoA" -f 2 -wi 3 -i 5 -w 1s -r 1s -t 2 -p n=65536 -p activePercent=50 -p pattern=hashed
```

Because of `@State(Scope.Thread)`, each thread **owns a separate copy of the columns**. This tests **multiple threads scanning independent datasets**, not parallel partitioned scanning of **one shared dataset**. Results can reflect CPU/memory-bandwidth saturation, GC, OS scheduling, or NUMA effects.

**Never naively equate single-thread time/op with two-thread aggregate throughput**: state mode, work unit, and thread count explicitly. Under `Mode.AverageTime`, JMH reports per-invocation time per thread while system contention and load have changed.

### Testing True ECS/Chunk Parallelism

Requires a dedicated lab or structured extension:

1. Partition IDs/chunks into disjoint ranges.
2. Each worker reads/writes solely within owned regions.
3. Enforce a barrier before publishing results.
4. Compare output against single-thread reference per contract.
5. Measure scheduler/barrier overhead and peak memory.

**Adding threads neither proves SoA scales well** nor replaces correctness verification under concurrent mutation.

## 29. Tiered Exercises: From Reproduction to Analysis

### Exercise A — Build the Minimal Project

Set up `layout-lab`, `pom.xml`, and `LayoutBenchmark.java`, run `mvn clean package` and JMH `-l`.

> **Pass:** JMH lists three benchmarks, build succeeds cleanly, and JDK/Maven/JMH versions are recorded. If anything fails, document real causes rather than faking "PASS".

### Exercise B — Verify Small-Input Correctness

Run the smoke test; explain why golden tests include an active entity contributing 0 and inactive `NaN` fields.

> **Pass:** Explain why value-based skipping or multiplying by a 0 mask corrupts outputs. Verify `N=0` and singletons.

### Exercise C — Compare AoS vs. SoA at Small `N`

Run `N=4096, activePercent=50, pattern=hashed` across at least two JVM forks and save JSON output.

> **Pass:** Table lists accurate `µs/op` without extrapolating from small `N` that SoA always wins.

### Exercise D — Test Larger Working Sets

Repeat at `N=262144` keeping density and pattern fixed.

> **Pass:** Compare time/op **and** time/slot, explaining why `N` shifts behavior without falsely blaming caches absent PMU evidence.

### Exercise E — Sparse vs. Dense Activity

Compare `activePercent=10` and `activePercent=90` at fixed `N` and pattern.

> **Pass:** Distinguish scanned slots from active entities; identify shifts in branch/read traffic.

### Exercise F — Compare Patterns

Compare `periodic` and `hashed` at `N=65536, activePercent=50`.

> **Pass:** Explain why branch predictability can diverge while acknowledging branch misses remain unverified without PMU data.

### Exercise G — Profile Allocations via JMH

Run `-prof gc` and record `gc.alloc.rate.norm` across all three benchmarks.

> **Pass:** Identify `convertThenScan` materialization costs and explain why `B/op` differs from before/after heap deltas.

### Exercise H — Capture Two JFR Recordings

Run one AoS fork and one SoA fork with `-XX:StartFlightRecording` directed to distinct filenames.

> **Pass:** Verify files exist and `jfr summary` reads them cleanly; list observed and absent events.

### Exercise I — Inspect Allocation Stacks in JFR

Record `convertThenScan` separately and inspect `jdk.ObjectAllocationSample` if present.

> **Pass:** Identify allocation stacks/types **or** explain why sampling yielded insufficient data. Never equate sample counts with exact allocated object counts.

### Exercise J — Distinguish Setup vs. Hot Loop

In the SoA recording, locate `generateRows` and `toColumns`, contrasting against `-prof gc` for `scanSoA`.

> **Pass:** Explain why setup allocates objects while kernel-only `B/op` stays low.

### Exercise K — Add `k=10` Repeated Scans

Add `tenScansAoS`, `tenScansSoA`, and `convertThenTenScans` comparing identical inputs.

> **Pass:** State the 10-scan work unit accurately and calculate a conditional reuse break-even.

### Exercise L — "Fast Yet Wrong" Optimization

Prototype an unmasked sum reading inactive fields, or skip zero-value records; **do not benchmark it to pick a winner**.

> **Pass:** Golden or differential tests FAIL before performance numbers ever enter evaluation.

### Exercise M — Observe GC at Larger `N`

Scale `N` within machine limits with suitable run counts, tracking GC and allocations without starving the JVM.

> **Pass:** Record peak heap/memory/GC from available tooling, separating logical payload bytes from resident memory.

### Exercise N — Write a Decision Review

Draft a 5–10 sentence engineering note stating when AoS fits, when SoA helps, and where this lab falls short.

> **Pass:** Address correctness, conversion amortization, time/op, `B/op`, JFR sampling, end-to-end scope, and maintenance.

### Exercise O — Design a Race/Ownership Test

Assume another worker reads SoA columns while the owner mutates them. Sketch a test using barriers or double buffering.

> **Pass:** Define snapshot publication boundaries; never cite read-only benchmarks as proof of thread safety.

### Exercise P — Propose Production Rollout Steps

Pick a real hot path and outline shadow/canary tests, error budgets, p99 targets, memory budgets, and rollback criteria.

> **Pass:** Specify concrete abort conditions and ensure shadow runs never duplicate side effects. Address data rollback if schemas/precisions change.

## 30. Assumptions Whose Violation Invalidates Conclusions

A benchmark valid on Machine A may stop applying on System B if:

- Production uses **float32** instead of double, changing bandwidth and precision.
- Real application inputs arrive already columnar/SoA from a database rather than AoS.
- Records traverse deep pointer graphs, objects, and strings instead of primitive numbers.
- Production kernels are **write-heavy** whereas this lab is read-only.
- Real code touches nearly every field rather than a narrow hot subset.
- Active densities and branch patterns differ from lab fixtures.
- Compiler/JVM versions optimize loops differently.
- Object headers, compressed references, GC, NUMA, or CPU caches differ.
- Multiple threads share mutable state with locks/barriers.
- Full requests spend most latency waiting on DB/network rather than the scan kernel.

Every report must therefore close with **applicability limits**, never just "SoA is X% faster".

## 31. Lab Report Submission Template

Learners can copy this template into their submission. Replace every `<...>` placeholder with **real observed measurements** or explicitly write `NOT_MEASURED`; never fabricate data.

```text
LAB: Using JMH and JFR to Verify a Data Layout Change

Metadata:
  Author / Date: <...>
  Source revision: <...>
  JDK vendor/version: <...>
  Maven/JMH version: <...>
  CPU/cores/RAM/OS: <...>
  GC/heap flags: <...>

Hypotheses:
  H1: SoA scan may outperform AoS at larger working sets.
  H2: Convert+scan may cost more than one AoS scan.
  H3: Active density/pattern may shift results.

Contract and correctness:
  Input fields + units: <...>
  N=0 / singleton / active-zero / inactive-NaN: <PASS/FAIL>
  AoS vs SoA result + field equality: <PASS/FAIL>
  Additional tests if any: <...>

JMH configuration:
  Command: <verbatim command>
  Mode/scoreUnit: avgt / us/op
  Warm-up/measurement/forks/threads: <...>
  Dataset: n=<...>, activePercent=<...>, pattern=<...>
  Raw JSON result: <path>
  AoS score +/- error: <...>
  SoA score +/- error: <...>
  Convert+scan score +/- error: <...>
  Repeated-scan group score (if run): <...>

GC profiler:
  gc.alloc.rate.norm AoS: <...> B/op or N/A
  gc.alloc.rate.norm SoA: <...> B/op or N/A
  gc.alloc.rate.norm Convert: <...> B/op or N/A
  GC count/time: <...>

JFR:
  recording-aos.jfr: <exists/missing>
  recording-soa.jfr: <exists/missing>
  recording-convert.jfr: <exists/missing>
  Present event types: <...>
  Notable allocation samples/stacks: <...>
  Notable GC/CPU events: <...>
  Scope: JVM fork, including setup/warm-up/measure
  Limitations: <missing events / sampling / JIT / overhead>

Application fit analysis:
  Original source data layout (AoS/SoA/other): <...>
  Average reuse factor k: <...>
  Per-request import/export required?: <...>
  Measured end-to-end metric: <... or NOT_MEASURED>
  Memory budget and peak RSS: <... or NOT_MEASURED>
  Maintainability impact: <...>

DECISION: KEEP_AOS / TRY_SOA_HOT_PATH / NEED_MORE_EVIDENCE
REASON: <grounded in metrics and contracts>
FOLLOW-UP: <next experiment or controlled rollout>
```

### How to Phrase a Grounded Conclusion

Example phrasings **without fabricated figures**:

> "At 65,536 entities on a single thread, `scanSoA` scored fewer µs/op than `scanAoS` across tested forks, while `convertThenScan` consumed noticeably more time and bytes/op. Because the current pipeline receives AoS and scans only once, I do **not recommend** converting every request to SoA yet. Next, we should measure actual reuse counts and end-to-end latency under production traffic."

Or:

> "Across tested configurations, SoA showed no repeatable gain once variance was considered. I will keep AoS for now and profile larger system bottlenecks before adding layout complexity."

**There is zero pressure for the candidate layout to win.** Honest measurement and interpretation outweigh forcing an appealing result.

## 32. Lab Evaluation Criteria

| Criterion | Standard of Mastery |
|---|---|
| **Reproducible setup** | Versions, commands, sources, and parameter matrix documented |
| **Functional correctness** | Golden fixtures and AoS/SoA equivalence PASS |
| **Accurate scope** | Distinguishes kernel-only, convert+scan, and end-to-end |
| **Correct units** | `µs/op`, `B/op`, `slots/s` defined unambiguously |
| **Valid JMH** | Uses warm-up, measurement, forks, and `@State` outside hot loops |
| **Valid JFR** | Captures forked JVMs accurately, understands sampling and setup phases |
| **Responsible comparison** | Reports variance instead of cherry-picking a single score |
| **Memory accounting** | Separates allocation rate from live heap and peak RSS |
| **Extensions** | Meaningful exploration of `N`, active density, patterns, and reuse |
| **Decision quality** | Weighs correctness, conversion, speed, and maintenance clearly |

**Self-assessment:**

- *Needs work:* claims "SoA is faster" without commands, inputs, or correctness checks; or treats JFR sample counts as exact total allocations.
- *Pass:* builds runnable benchmarks across at least two `N`, reports JMH scores with units, inspects JFR recordings, and explains conversion costs.
- *Good:* covers density/pattern/reuse, reconciles allocation metrics and noise sources across multiple forks, and states scope limits.
- *Excellent:* links findings to end-to-end SLOs, analyzes memory/GC behavior, and delivers a conditional rollout and regression plan.

## 33. Pre-Completion Checklist

1. **Consistent JDK:** `java`, `javac`, and `mvn` run on the expected JDK/toolchain.
2. **JMH compiled with annotation processor** and benchmark list populates cleanly.
3. **POM/dependency versions pinned** for repeatability.
4. **All three benchmark paths implemented:** AoS hot scan, SoA hot scan, conversion+scan.
5. **Each benchmark scope stated clearly** without confusing convert+scan for an end-to-end request.
6. **Fixtures generated deterministically** from `N`, density, and pattern.
7. **AoS/SoA share identical field and data semantics.**
8. **SoA columns match in length** with IDs aligned to exact slots.
9. **Inactive rows never contribute** even though they contain `NaN`.
10. **Golden active-zero and empty cases PASS.**
11. **`@Setup` validates correctness** prior to timing.
12. **Fixture generation/copy never leaks** unintentionally into kernel-only timers.
13. **Benchmark results are consumed** to block dead-code elimination.
14. **Mode is AverageTime** reporting `µs/op`.
15. **Work unit explicitly noted:** 1 scan vs. 10 scans.
16. **Includes warm-up, measurement iterations, and multiple forks.**
17. **Identical `N`, density, and pattern** across baseline/candidate pairs.
18. **JSON outputs and exact commands saved** for at least one measurement set.
19. **Sweeps multiple `N`** to observe working-set behavior.
20. **Tests density and pattern variations** or states why omitted.
21. **Reports variance alongside scores** rather than cherry-picking fastest runs.
22. **Never calls JMH scores request p99 latency.**
23. **Runs `-prof gc` where available**, reporting `B/op` or `N/A`.
24. **Never equates heap deltas with total allocated bytes.**
25. **Computes logical 49N payload bytes with units** without mislabeling it as RSS.
26. **Captures JFR recordings for AoS and SoA** in separate forks.
27. **Avoids writing concurrent forks to a shared JFR filename.**
28. **Verifies recordings via `jfr summary`** prior to inspection.
29. **Distinguishes allocation sampling from exact allocation totals.**
30. **Accounts for startup/setup/warm-up/measure phases inside JFR files.**
31. **Never bases final timing calls solely on JFR-profiled runs.**
32. **Never labels JFR allocation events as cache misses or DRAM bandwidth.**
33. **Evaluates GC/timing/CPU strictly within each tool's actual guarantees.**
34. **Frames clear hypotheses on reuse and conversion amortization.**
35. **Compares equal `k` when testing multi-scan batches**, never mixing `µs/1 scan` with `µs/10 scans`.
36. **Assesses heap/RSS/GC pressure** before introducing large pools or chunks.
37. **Never extrapolates multi-thread scaling from single-thread results.**
38. **Documents limits of fixtures, JIT, GC, and hardware.**
39. **Preserves data contracts and ownership** when moving to ECS/SoA in production.
40. **Delivers a falsifiable decision** anchored in measurements and target workload.
41. **Archives raw outputs, versions, and source revisions** for verification.
42. **Plans regression and end-to-end validation** prior to production rollout.

## 34. Next Directions Beyond the Lab

The core lab focuses on a single read-only kernel on the JVM. With baseline measurements in hand, consider dedicated follow-up experiments:

### 34.1. In-Place Updates vs. Double Buffering

Compare updating `x += vx * dt` on owned SoA arrays against allocating fresh `nextX` arrays; measure allocations, GC, tick p99, and snapshot reads. **Never change output contracts mid-comparison**: switching immutable output to in-place mutation demands an approved ownership model.

### 34.2. ECS Chunks and Archetypes

Partition entities by chunks, query `Position+Velocity+Active`, and measure:

- time to build/match queries;
- count of actually scanned entities;
- system hot-loop time;
- structural changes and compaction;
- barrier waits and memory footprint;
- ID mapping and generation correctness.

Never treat `scanSoA` in this lab as the complete cost of an ECS frame tick.

### 34.3. SIMD / Vector API

Where supported by your JDK and CPU ISA, evaluate the Java Vector API or auto-vectorization via generated code and benchmarks. Handle `N mod vectorWidth` tails, masking, and numeric rules carefully. Contiguous arrays **do not guarantee** SIMD execution.

### 34.4. Multi-Worker Memory Pressure

Test targeted thread counts while checking memory-controller bandwidth via PMUs if available, comparing throughput and GC. Under `Scope.Thread`, workers scan disjoint datasets; testing a partitioned shared dataset requires a fresh race-free benchmark design.

### 34.5. Schemas and Serialization

Measure schema conversion costs from HTTP/JSON/Protobuf/databases into AoS/SoA and back, checking schema versions, missing/null values, IDs, and numeric precision. On real pipelines, **optimizing conversion** often matters more than tuning the hot loop.

## Conclusion

**Using JMH and JFR to Verify a Data Layout Change** is fundamentally an exercise in **engineering decision methodology** rather than declaring one structure a universal winner. JMH provides controlled **time/op and allocation/op** comparisons across AoS, SoA, and conversion paths; JFR sheds light on **allocation sites, GC pauses, CPU samples, and runtime execution** within clearly documented sampling and setup limits. Pairing identical fixtures with golden equivalence tests lets you interpret differences rigorously without sacrificing correctness.

From a **DATA_ORIENTED_PROGRAMMING** standpoint, preserve clear **data contracts, pure transforms, and explicit mutation boundaries**. From a **DOD** standpoint, measure **access patterns, locality, conversion cost, ECS overhead, batching, SIMD, and memory pressure** before committing to a layout overhaul. **The takeaway of this lab is not "SoA always beats AoS", but knowing precisely when, on which workloads, and at what cost a layout change genuinely earns its complexity.**
