# Testing correctness and scalability by thread count

## 1. Two questions requiring different evidence

For concurrent skip lists, answer separately:

- **Correctness:** do operations preserve data and application invariants when multiple threads interleave?
- **Scalability:** as thread count increases, how do throughput and latency change for the same clearly defined workload?

A fast program that loses updates is not a good result. A correctness test passing with eight threads also does not prove the structure gets faster when increasing from four to eight threads.

This lesson uses `ConcurrentSkipListMap` for illustration. The APIs still apply in modern Java; the standalone test program uses Java 17 or later. Performance measurement uses JMH in a separate benchmark project.

## 2. Define invariants before creating threads

Suppose T threads simultaneously attempt to register 1,000 keys, with each thread trying all keys from 0 to 999. There are no remove operations in this scenario.

Conditions verifiable after all threads finish:

1. The map contains exactly 1,000 keys, with none missing or out of range.
2. Each key has exactly one successful `putIfAbsent` when the key is still absent.
3. The total number of successful registrations across all threads equals 1,000.
4. Each key's value is a valid thread ID, without pinning which thread must win.
5. Key ordering after completion is 0, 1, 2, ..., 999.

To test contended updates, add a counter map of 16 buckets. Each time key k is processed, the thread increments bucket `k % 16` via `merge`. Total increments must equal `T × 1,000`, and each bucket has a deterministic expected value.

`ConcurrentSkipListMap` supports concurrent update operations, yet the recomputation function of `merge` is not guaranteed to be called only once. Use a side-effect-free function like `Integer::sum`; do not place notification sending or incrementing an external counter inside that function. See [ConcurrentSkipListMap.merge](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html#merge(K,V,java.util.function.BiFunction)).

## 3. Correctness test program with 1, 2, 4, and 8 threads

The example uses a shared start gate, waits for all futures, and checks data after tasks finish. Timeouts help detect stalled work; they are not speed-comparison benchmarks across configurations.

Save file `SkipListCorrectnessDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class SkipListCorrectnessDemo {
    static final int KEYS = 1000;
    static final int BUCKETS = 16;

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void runCase(int threadCount) throws Exception {
        ConcurrentSkipListMap<Integer, Integer> owners =
                new ConcurrentSkipListMap<>();
        ConcurrentSkipListMap<Integer, Integer> counts =
                new ConcurrentSkipListMap<>();

        ExecutorService pool = Executors.newFixedThreadPool(threadCount);
        CountDownLatch ready = new CountDownLatch(threadCount);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Integer>> futures = new ArrayList<>();

        try {
            for (int worker = 0; worker < threadCount; worker++) {
                final int ownerId = worker;
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    int wins = 0;
                    for (int key = 0; key < KEYS; key++) {
                        if (owners.putIfAbsent(key, ownerId) == null) {
                            wins++;
                        }
                        counts.merge(key % BUCKETS, 1, Integer::sum);
                    }
                    return wins;
                }));
            }

            check(ready.await(10, TimeUnit.SECONDS), "Workers not ready");
            start.countDown();

            int totalWins = 0;
            for (Future<Integer> future : futures) {
                totalWins += future.get(30, TimeUnit.SECONDS);
            }

            check(owners.size() == KEYS, "Wrong key count");
            check(totalWins == KEYS, "Wrong successful insert count");

            int expectedKey = 0;
            for (Map.Entry<Integer, Integer> entry : owners.entrySet()) {
                check(entry.getKey() == expectedKey, "Missing or unordered key");
                int owner = entry.getValue();
                check(owner >= 0 && owner < threadCount, "Invalid owner");
                expectedKey++;
            }
            check(expectedKey == KEYS, "Incomplete traversal");

            check(counts.size() == BUCKETS, "Wrong bucket count");
            int totalUpdates = 0;
            for (int bucket = 0; bucket < BUCKETS; bucket++) {
                int perWorker = KEYS / BUCKETS
                        + (bucket < KEYS % BUCKETS ? 1 : 0);
                int expected = perWorker * threadCount;
                Integer actual = counts.get(bucket);
                check(actual != null && actual == expected,
                        "Lost update in bucket " + bucket);
                totalUpdates += actual;
            }
            check(totalUpdates == threadCount * KEYS, "Wrong total updates");

            System.out.println("threads=" + threadCount
                    + " keys=" + owners.size()
                    + " successful.inserts=" + totalWins
                    + " updates=" + totalUpdates
                    + " PASS");
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        for (int threadCount : new int[] {1, 2, 4, 8}) {
            runCase(threadCount);
        }
        System.out.println("ALL PASS");
    }
}
```

Compile and run:

```shell
javac --release 17 SkipListCorrectnessDemo.java
java SkipListCorrectnessDemo
```

Stdout when all checks pass:

```text
threads=1 keys=1000 successful.inserts=1000 updates=1000 PASS
threads=2 keys=1000 successful.inserts=1000 updates=2000 PASS
threads=4 keys=1000 successful.inserts=1000 updates=4000 PASS
threads=8 keys=1000 successful.inserts=1000 updates=8000 PASS
ALL PASS
```

Which thread wins each key can vary across runs. The program checks that owner values lie within the valid range, without forcing a fixed schedule.

`Future.get` propagates task exceptions to the main thread. Checking size, ordering, and counter totals happens after all tasks complete, so it does not impose snapshot requirements on an iterator undergoing updates.

## 4. Limitations of this correctness test

The program verifies specific invariants under a finite workload. It does not test every operation, every comparator, or every interleaving.

Application-specific scenarios should be added:

- Adding and removing over disjoint key ranges, so the final state has a simple answer.
- Contention on a small set of hot keys.
- `replace(key, oldValue, newValue)` and `remove(key, value)` with return-value verification.
- Range queries while writers are active, verifying bounds and ordering under the weakly consistent contract.
- Composite keys, boundary keys, and custom comparators.

If you try reading a value and incrementing with separate `get` and `put`, updates can be lost. An error-free run does not make that sequence atomic.

For short operation histories needing classification of allowed/forbidden outcomes, you can use [OpenJDK's jcstress](https://github.com/openjdk/jcstress), a tool for researching concurrency support correctness in the JVM, libraries, and hardware. A stress test is no substitute for stating the application's correctness contract.

## 5. Defining the scalability measurement

Before measuring, state explicitly what an operation in the measurement is and which variables are held fixed:

| Variable | Why it must be controlled |
| --- | --- |
| Thread count T | Primary independent variable under study |
| Number of stored keys | Affects structure size and search path |
| Read/write ratio | Alters contention and update work |
| Key distribution | Widely spread differs from concentrating on hot keys |
| Operation type | get, updating existing keys, new inserts, deletions, and range scans have different costs |
| Read range size | Scanning 1,000 elements differs from a single get |
| JDK/JVM and hardware | Affects optimizations, memory, and processing resources |

Threads must actually share one map if the goal is measuring contention on a shared structure. A separate map per thread answers a different question.

Do not let the key count grow indefinitely in a steady-state update measurement and still call it "the same workload". If measuring new inserts and growing size, declare that as a separate scenario.

## 6. JMH example with a shared map and stable size

[OpenJDK's JMH](https://github.com/openjdk/jmh) provides JVM benchmarking infrastructure. Use a project configured with annotation processing, warmup phases, multiple measurement iterations, and multiple independent JVM processes.

Create a separate project using Maven in an experimental working directory. The example pins JMH version 1.37 for configuration reproducibility, without implying it is the latest version:

```shell
mvn archetype:generate "-DinteractiveMode=false" "-DarchetypeGroupId=org.openjdk.jmh" "-DarchetypeArtifactId=jmh-java-benchmark-archetype" "-DarchetypeVersion=1.37" "-DgroupId=demo" "-DartifactId=skiplist-bench" "-Dversion=1.0"
```

Create file `skiplist-bench/src/main/java/demo/SkipListBench.java` with the following content. This benchmark code depends on JMH and the generated Maven build, not a standalone program run only with `javac`:

```java
package demo;

import java.util.SplittableRandom;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.infra.ThreadParams;

@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 3, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class SkipListBench {
    @State(Scope.Benchmark)
    public static class Shared {
        @Param({"65536", "64"})
        public int keySpace;

        @Param({"0", "10", "50"})
        public int writePercent;

        public ConcurrentSkipListMap<Integer, Integer> map;

        @Setup(Level.Trial)
        public void setup() {
            map = new ConcurrentSkipListMap<>();
            for (int key = 0; key < 65536; key++) {
                map.put(key, key);
            }
        }
    }

    @State(Scope.Thread)
    public static class Access {
        public SplittableRandom random;
        public int nextValue;

        @Setup(Level.Iteration)
        public void setup(ThreadParams params) {
            random = new SplittableRandom(12345L + params.getThreadIndex());
            nextValue = params.getThreadIndex();
        }
    }

    @Benchmark
    public Integer access(Shared shared, Access access) {
        int key = access.random.nextInt(shared.keySpace);
        if (access.random.nextInt(100) < shared.writePercent) {
            return shared.map.put(key, access.nextValue++);
        }
        return shared.map.get(key);
    }
}
```

Configuration explanation:

- `Scope.Benchmark`: a single map state shared among measurement threads within the same run.
- `Scope.Thread`: each thread has its own key generator and value counter, avoiding accidentally creating a contention point on a shared RNG.
- The map is preloaded with 65,536 keys outside measurement; all put calls only update existing keys, so size does not grow.
- `keySpace=65536` spreads accesses across the whole domain; `keySpace=64` concentrates on a small region of the same map.
- `writePercent` is the probability of choosing put per invocation; the actual ratio fluctuates around the configured value.
- Returning the operation result to JMH ensures the result is consumed by the measurement harness.

The measurement includes the example's key generation, branching, and integer boxing costs. If those costs need to be isolated, design a baseline measurement or different key supply; do not assume all measured time comes solely from the skip list.

Building and running the Maven archetype project is described in the [official JMH guide](https://github.com/openjdk/jmh#preferred-usage-command-line).

## 7. Running the same configuration with different thread counts

Inside `skiplist-bench`, build with:

```shell
mvn clean verify
```

Then run the same key space and write percentage, changing only the thread count:

```shell
java -jar target/benchmarks.jar demo.SkipListBench.access -t 1 -p writePercent=10 -p keySpace=65536 -rf json -rff t1.json
java -jar target/benchmarks.jar demo.SkipListBench.access -t 2 -p writePercent=10 -p keySpace=65536 -rf json -rff t2.json
java -jar target/benchmarks.jar demo.SkipListBench.access -t 4 -p writePercent=10 -p keySpace=65536 -rf json -rff t4.json
java -jar target/benchmarks.jar demo.SkipListBench.access -t 8 -p writePercent=10 -p keySpace=65536 -rf json -rff t8.json
```

From the parent directory you can switch with `cd skiplist-bench`. JDK and Maven must be available; the initial generation/build needs to download dependencies.

These commands produce performance results dependent on the machine and JVM. There is no fixed ops/s table to treat as expected stdout across all environments.

After the suite above, repeat with `keySpace=64` to examine hot-key contention, or change `writePercent` per your defined scenario. Compare each group sharing identical parameters rather than mixing results from different workloads.

If range queries need to be measured, create a dedicated benchmark with a controlled number of result keys and consume the read results. Do not put a single get and a long scan side by side and compare calls per second while forgetting the difference in amount of work.

## 8. Reading throughput and latency properly

Let Q(T) be the total throughput measured with T threads on the same configuration:

```text
Speedup factor: S(T) = Q(T) / Q(1)
Scaling efficiency by thread count: E(T) = Q(T) / (T * Q(1))
```

If increasing threads yields almost no increase in Q(T), you may have hit resource limits, contention, or coordination overhead. Additional data is needed to identify the cause; a flat throughput curve does not by itself prove a specific internal detail.

High throughput also does not automatically guarantee good latency. To examine latency distributions, use an appropriate measurement mode such as `SampleTime` and record units, configuration, and sample interpretation. Benchmark latency also does not automatically represent end-to-end service latency.

When reporting results, retain:

- JDK, JVM flags, OS, CPU, and actual CPU limits.
- Map size, key domain, operation ratios, and traversal direction if applicable.
- Thread count, forked process count, warmup/measurement iterations.
- Raw results, variance, and allocation/garbage collection (GC) information when needed.
- Any configuration changes between two compared runs.

Do not discard unfavorable runs merely because they miss expectations. If a result must be excluded due to an identified environmental interference, document the reason and re-run under the same procedure.

## 9. Mistakes that lead to wrong conclusions

### Measuring thread creation and calling it map speed

Executor initialization, data loading, and log printing time can overshadow the operation being measured. The test program at the start of the lesson intentionally draws no speed conclusions from its runtime.

### Splitting the map per thread when intending to measure shared data

Results then lack the contention being studied. In JMH, inspect `@State` scope, not just `-t`.

### Comparing structures without the same correctness guarantees

An unsynchronized `TreeMap` mutated by multiple threads is not a valid baseline for a concurrent map. If comparing against an externally locked version, describe that protection mechanism and apply it properly to all access paths.

### Counting side effects inside a recomputation function

If a merge function can be retried, the number of function invocations does not equal the number of accepted updates. The example uses pure addition to verify the final value rather than counting callback invocations.

### Using a single run to conclude all schedules are correct

Combine invariant statements, controlled tests, and suitable stress experiments. Many PASS runs increase evidence for the tested scenario, without turning a finite number of runs into a proof of all behavior.

## 10. Practice

1. Why does the test program not require thread 0 to win every key?
2. Why is total successful.inserts 1,000 for every T while total updates increases with T?
3. If merge is replaced with get then put, what caution is needed regarding conclusions when a test run still PASSes?
4. In the benchmark, why does map have Scope.Benchmark while the key generator has Scope.Thread?
5. When comparing 4 and 8 threads, which parameters must be held constant?
6. If keySpace drops from 65,536 to 64, how has the experimental question changed?

Guidance: (1) the contention schedule is not fixed; (2) each key is registered for the first time once, whereas every thread increments the counter; (3) it has not proven the update sequence is atomic; (4) shared data is needed while avoiding unintended contention on the RNG; (5) same structure, data volume, key distribution, operation ratio, and environment; (6) increasing access concentration on a hot key region.

A valuable conclusion clearly states what was verified for correctness and what workload was measured. Thread count is only one parameter in those two processes.
