# Independent Task Partitioning and Data Partitioning

> **Module:** Computer Science Algorithms — **Parallel Algorithms**.  
> **Lesson:** Designing two forms of work decomposition for correct and efficient parallel computation: **task parallelism** (independent tasks) and **data parallelism** (the same computation across data partitions). Covers independence conditions, DAGs, half-open index partitioning, reduction, load balancing, Java 17 `ExecutorService`/`Future`/`ForkJoinPool`, Java memory semantics, oracle testing, work–span limits, and counterexamples.

## 1. Objectives and Design Mindset

Adding threads does **not** automatically turn a sequential algorithm into a correct parallel algorithm. You must prove which parts of the work can run concurrently and which parts must wait.

A solution must make explicit:

1. **Decomposition:** Are we splitting by independent tasks or by data?
2. **Dependency:** Does any task read results or write state touched by another task?
3. **Ownership:** Which portion of the output does each worker own? Do multiple workers write to the same address?
4. **Synchronization:** Where are `join` or `Future.get` barriers needed?
5. **Combination:** By what operation are local results reduced or merged?
6. **Performance:** Is the work large enough that thread/task overhead does not dominate?

For example, three datasets requiring three independent reports fit **task parallelism**. A large array needing a sum or histogram fits **data parallelism**. A sequence `dp[i]=dp[i-1]+cost[i]` has dependencies and cannot be directly parallelized element-by-element simply by adding workers.

## 2. Task Parallelism vs. Data Parallelism

| Criterion | Task parallelism | Data parallelism |
|---|---|---|
| Unit of division | Independent tasks, functions, requests, batches | Chunks, blocks, tiles, partitions of the same data |
| Example | Analyze batches A, B, C | Sum, map, filter, histogram over an array |
| Correctness condition | No unsatisfied dependencies | No gaps/overlaps; disjoint writes; valid reduction |
| Combining results | By task ID or DAG dependency | By reduction operator, sometimes ordered by block ID |
| Load balancing | Dynamic queue for short/long tasks | Block, cyclic, guided, or Fork/Join |
| Common bugs | Running dependent tasks early, missing wait | Dropping remainder, overlap, races, wrong reduction |
| Java 17 | `ExecutorService`, `Callable`, `Future` | Executor with slices, `ForkJoinPool` |

The two models can **nest**: each task reads an independent batch, then processes that batch across multiple parallel chunks.

### 2.1. DAG Example

```text
Analyze A ----\
               ---> Merge ---> Publish
Analyze B ----/
```

A and B can run concurrently because they only read separate inputs and return results. Merge must wait for A and B. Publish must wait for Merge. That forms a *directed acyclic graph* (DAG) of dependencies, not three completely independent tasks.

### 2.2. Do Not Infer Independence from Function Names

Two different `Callable` instances can still be dependent if they both increment the same counter, write to the same file, or mutate the same external account. Independence depends on **read/write dependencies and side effects**, not on class names.

## 3. Independence and Shared State

Two tasks X and Y can run concurrently in a straightforward way when:

- They only read fully prepared inputs that are not mutated.
- Each task produces its own local result.
- Neither task needs the other's result before the other completes.
- All side effects are eliminated or governed by explicit ordering/synchronization policies.

### 3.1. Read-Read vs. Write-Write

Two workers reading the same immutable `int[]` are generally safe. Two workers executing `counter++` are **not** safe by default: both may read 0 and write 1, even though the true increment count is 2 (*lost update*).

`volatile` helps visibility but does not make `counter++` an atomic addition. A simple approach for aggregation is **local counters followed by merge**. Atomic counters and locks are alternatives, though they can introduce contention.

### 3.2. Thread-Safe Does Not Mean Fast

All workers could share an `AtomicLong` to add safely, yet having every core contend on one hot variable can be slower than local reduction. When computing a final statistic, a local sum or local histogram is often both easier to prove correct and faster.

### 3.3. Never Read Half-Finished Results

While a task writes to its own output region, the main thread must wait for it to finish before consuming aggregated results. `Future.get()`/`join()` does more than retrieve a value: it establishes a wait point and visibility of the completed work. You must still handle `ExecutionException`/`InterruptedException` per contract.

## 4. Work W, Span D, and Speedup

For a work DAG:

- **Work W:** total amount of computation across all operations.
- **Span D:** length of the longest dependency path (critical path).

With p ideal processors:

`T_p ≥ max(W/p,D)`.

Ideal speedup consequence:

`S_p ≤ min(p,W/D)` when T1 corresponds to W.

**Example:** W=100, D=40, p=4 ⇒ `T4≥max(25,40)=40`, so maximum speedup is 100/40=**2.5**, not 4.

### 4.1. Amdahl

If f is the non-parallelizable fraction:

`S(p) ≤ 1/(f+(1−f)/p)`.

f=0.1, p=4 ⇒ bound `1/(0.1+0.9/4)≈3.077`.

As p→∞, the limit is `1/f=10`. Overhead, I/O, contention, and memory bandwidth can make actual speedup significantly lower.

### 4.2. Efficiency

Define `speedup=T1/Tp`, `efficiency=speedup/p`. T1=100 ms, T4=40 ms ⇒ speedup 2.5, efficiency 0.625. You must **measure** Tp via benchmarks rather than assuming four workers yield T4=T1/4.

## 5. Independent Tasks: Three-Batch Statistics

Three batches:

```text
B0 = [3,1,4,1,5]
B1 = [2,7,1,8]
B2 = [6,5,3]
```

Each task computes count, sum, and squareSum.

| Batch | Count | Sum | SquareSum |
|---|---:|---:|---:|
| B0 | 5 | 14 | 52 |
| B1 | 4 | 18 | 118 |
| B2 | 3 | 14 | 70 |
| Total | **12** | **46** | **240** |

Each batch is independent. The main thread submits three `Callable` tasks, then reads each `Future` in submission order, keeping stdout deterministic regardless of the scheduler.

### 5.1. Do Not Let Workers Print Directly

If workers print logs directly, the output order can vary across runs. Print results only after the main thread retrieves the `Future`, using the `id` saved at submission time. *Completion order* differs from *submission order*.

### 5.2. Task Failures

If `future.get()` throws `ExecutionException`, that task failed. Do not silently discard a failed task's result and report the total as successful. Define an explicit policy: fail-fast, controlled retry, or clearly flagged partial results.

## 6. Java 17 — IndependentTasksDemo

Save as **IndependentTasksDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class IndependentTasksDemo {
    record Stat(int id, int count, long sum, long squareSum) {}

    static Stat analyze(int id, int[] a) {
        long sum = 0, squareSum = 0;
        for (int x : a) {
            sum += x;
            squareSum += (long) x * x;
        }
        return new Stat(id, a.length, sum, squareSum);
    }

    public static void main(String[] args) throws Exception {
        int[][] batches = {
            {3, 1, 4, 1, 5},
            {2, 7, 1, 8},
            {6, 5, 3}
        };

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            List<Future<Stat>> futures = new ArrayList<>();
            for (int i = 0; i < batches.length; i++) {
                final int id = i;
                Callable<Stat> task = () -> analyze(id, batches[id]);
                futures.add(pool.submit(task));
            }

            long count = 0, sum = 0, squares = 0;
            for (Future<Stat> future : futures) {
                Stat stat = future.get();
                System.out.printf(
                    "batch %d count=%d sum=%d squareSum=%d%n",
                    stat.id(), stat.count(),
                    stat.sum(), stat.squareSum());
                count += stat.count();
                sum += stat.sum();
                squares += stat.squareSum();
            }
            System.out.printf(
                "total count=%d sum=%d squareSum=%d%n",
                count, sum, squares);

            long exactCount = 0, exactSum = 0, exactSquares = 0;
            for (int[] batch : batches) {
                for (int x : batch) {
                    exactCount++;
                    exactSum += x;
                    exactSquares += (long) x * x;
                }
            }
            boolean correct = count == exactCount
                    && sum == exactSum && squares == exactSquares;
            System.out.println("sequential oracle=" + correct);
        } finally {
            pool.shutdown();
        }
    }
}
```

Run command:

```bash
javac -encoding UTF-8 IndependentTasksDemo.java
java IndependentTasksDemo
```

Stdout:

```text
batch 0 count=5 sum=14 squareSum=52
batch 1 count=4 sum=18 squareSum=118
batch 2 count=3 sum=14 squareSum=70
total count=12 sum=46 squareSum=240
sequential oracle=true
```

**Proof:** Each `analyze` returns a value depending solely on its own batch. The main thread reduces only after `future.get()`. No batch is skipped or duplicated; the sequential oracle scans every input element independently of worker outputs.

**Limitations:** The demo uses small inputs and `long` arithmetic without overflow. Production code needs policies for timeouts, cancellation, exceptions, and input snapshots; `shutdown()` is called in `finally`.

## 7. Data Partitioning: Gap-Free, Overlap-Free Index Splits

Given an array of n elements and p workers (p≥1), define:

`boundary(i)=floor(i*n/p)` for `i=0..p`.

Worker i processes the half-open range:

`[boundary(i),boundary(i+1))`.

This standard form is easy to prove:

- `boundary(0)=0`, `boundary(p)=n`.
- `boundary(i+1)=boundary(i+1)` is the shared boundary between consecutive workers.
- Ranges do not overlap because `[L,R)` excludes R.
- The union of all ranges equals `[0,n)`.
- Range lengths differ by at most 1 when per-element cost is uniform.

In Java, compute:

```java
int lo = (int) ((long) i * n / p);
int hi = (int) ((long) (i + 1) * n / p);
```

**Cast to `long` before multiplying:** Writing `(i*n)/p` in `int` arithmetic can overflow even when the final result fits in `int`.

### 7.1. n=11, p=4

`a=[2,-1,4,7,0,3,-2,6,8,1,5]`.

| Worker | Range | Local sum |
|---:|---|---:|
| 0 | `[0,2)` | 1 |
| 1 | `[2,5)` | 11 |
| 2 | `[5,8)` | 7 |
| 3 | `[8,11)` | 14 |

Global sum=**33**. Giving each worker only `n/p=2` elements and stopping would process only 8 elements and **drop 3 elements**.

### 7.2. p>n

n=3, p=5 produces:

`[0,0), [0,1), [1,1), [1,2), [2,3)`.

Some empty ranges are normal. If the input is empty (n=0), all ranges are `[0,0)` and sum=0. Production code can skip empty tasks for efficiency, but must never introduce overlaps or drop indices.

### 7.3. Checking Coverage with a `visited` Array

Create `visited[0..n−1]`. For each block, iterate indices in `[lo,hi)`; if `visited[index]` is already true, report an **overlap** bug, otherwise set it to true. Afterward, every index must be true to prove **no gaps**.

Checking only the final sum is insufficient: one value could be skipped and an equal value double-counted while leaving the sum unchanged.

## 8. Java 17 — BlockPartitionSumDemo

Save as **BlockPartitionSumDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BlockPartitionSumDemo {
    record Block(int id, int start, int end, long sum) {}

    static Block[] solve(int[] a, int workers) throws Exception {
        if (a == null || workers < 1)
            throw new IllegalArgumentException("Invalid input");

        int threads = Math.min(workers, Math.max(1, a.length));
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        try {
            List<Future<Block>> pending = new ArrayList<>();
            for (int i = 0; i < workers; i++) {
                final int id = i;
                final int lo = (int) ((long) i * a.length / workers);
                final int hi = (int) ((long) (i + 1) * a.length / workers);
                pending.add(pool.submit(() -> {
                    long sum = 0;
                    for (int j = lo; j < hi; j++) sum += a[j];
                    return new Block(id, lo, hi, sum);
                }));
            }
            Block[] result = new Block[workers];
            for (int i = 0; i < workers; i++)
                result[i] = pending.get(i).get();
            return result;
        } finally {
            pool.shutdown();
        }
    }

    static long total(Block[] blocks) {
        long sum = 0;
        for (Block b : blocks) sum += b.sum();
        return sum;
    }

    static long sequential(int[] a) {
        long sum = 0;
        for (int x : a) sum += x;
        return sum;
    }

    static boolean exactCover(int n, Block[] blocks) {
        boolean[] seen = new boolean[n];
        for (Block b : blocks) {
            if (b.start() < 0 || b.start() > b.end()
                    || b.end() > n) return false;
            for (int j = b.start(); j < b.end(); j++) {
                if (seen[j]) return false;
                seen[j] = true;
            }
        }
        for (boolean x : seen) if (!x) return false;
        return true;
    }

    public static void main(String[] args) throws Exception {
        int[] a = {2, -1, 4, 7, 0, 3, -2, 6, 8, 1, 5};
        Block[] blocks = solve(a, 4);
        for (Block b : blocks)
            System.out.printf("block %d [%d,%d) sum=%d%n",
                    b.id(), b.start(), b.end(), b.sum());
        System.out.println("parallel sum=" + total(blocks));
        System.out.println("sequential sum=" + sequential(a));
        System.out.println("partition exact="
                + exactCover(a.length, blocks));
        System.out.println("empty sum=" + total(solve(new int[0], 3)));
        System.out.println("workers>n sum="
                + total(solve(new int[] {2, -1, 4}, 5)));

        boolean rejected = false;
        try {
            solve(a, 0);
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("invalid workers rejected=" + rejected);
    }
}
```

Commands:

```bash
javac -encoding UTF-8 BlockPartitionSumDemo.java
java BlockPartitionSumDemo
```

Stdout:

```text
block 0 [0,2) sum=1
block 1 [2,5) sum=11
block 2 [5,8) sum=7
block 3 [8,11) sum=14
parallel sum=33
sequential sum=33
partition exact=true
empty sum=0
workers>n sum=5
invalid workers rejected=true
```

**Invariant:** Worker i reads only `[lo,hi)` and returns its own sum. Segments abut at boundaries without overlap and cover `[0,n)`, so reducing `Block.sum` matches the sequential sum.

**Performance limits:** The demo submits empty blocks as well for illustration; when p≫n in practice, avoid creating excessive tasks. Metadata/`Future` memory is O(p) beyond the input.

## 9. Block, Cyclic, and Dynamic Scheduling

### 9.1. Contiguous Block

Consecutive elements in one chunk give good cache locality when per-item cost is uniform. A drawback arises when one region contains many heavy items.

### 9.2. Cyclic Partition

Worker i handles `i,i+p,i+2p,...`. This can spread out positionally clustered heavy items, but non-contiguous access hurts locality and can induce false sharing on outputs.

### 9.3. Chunked Cyclic and Dynamic Queue

Create many chunks of size B; idle workers pull the next chunk. Dynamic scheduling helps when task costs are unpredictable. If chunks are too small, scheduling overhead dominates; if too large, load imbalance results.

### 9.4. Hot Key / Skew

With key-based partitioning `owner(key)=floorMod(hash(key),p)`, each key's state has a single owner, yet one hot key accounting for 80% of events will overload that owner. Techniques such as splitting hot keys followed by merging, or redesigning the pipeline, are needed when skew is costly.

## 10. Local Reduction with Histograms

Incrementing buckets directly in a shared array via `counts[value]++` races when two threads update the same bucket.

Solution:

1. Each task processes block `[lo,hi)`.
2. The task allocates its own `long[bins]` and increments local counts.
3. Wait for `Future`s.
4. The main thread sums the local arrays bucket by bucket.

With `bins=B` and `workers=p`, local memory is **O(pB)**, counting work across N elements is O(N), and merge work is O(pB).

### 10.1. 15-Element Example

`data=[0,3,1,2,3,0,2,2,1,3,0,2,1,3,3]`.

| Worker | Range | Local histogram |
|---:|---|---|
| 0 | `[0,3)` | `[1,1,0,1]` |
| 1 | `[3,7)` | `[1,0,2,1]` |
| 2 | `[7,11)` | `[1,1,1,1]` |
| 3 | `[11,15)` | `[0,1,1,2]` |

Bucket-by-bucket reduction:

`[3,3,4,5]`.

The sum `3+3+4+5=15` equals N. Still, test **each bucket individually**, not just the total count N.

### 10.2. When B Is Very Large

Allocating B counters per worker can consume substantial RAM. If data is sparse, per-worker local `HashMap<key,count>` followed by a merge may be more suitable.

## 11. Java 17 — LocalHistogramDemo

Save as **LocalHistogramDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class LocalHistogramDemo {
    record Part(int id, int start, int end, long[] counts) {}

    static Part[] solve(int[] data, int bins, int workers)
            throws Exception {
        if (data == null || bins < 1 || workers < 1)
            throw new IllegalArgumentException("Invalid input");
        for (int x : data)
            if (x < 0 || x >= bins)
                throw new IllegalArgumentException("Invalid bucket");

        ExecutorService pool = Executors.newFixedThreadPool(
                Math.min(workers, Math.max(1, data.length)));
        try {
            List<Future<Part>> futures = new ArrayList<>();
            for (int i = 0; i < workers; i++) {
                final int id = i;
                final int lo =
                        (int) ((long) i * data.length / workers);
                final int hi =
                        (int) ((long) (i + 1) * data.length / workers);
                futures.add(pool.submit(() -> {
                    long[] local = new long[bins];
                    for (int j = lo; j < hi; j++)
                        local[data[j]]++;
                    return new Part(id, lo, hi, local);
                }));
            }
            Part[] result = new Part[workers];
            for (int i = 0; i < workers; i++)
                result[i] = futures.get(i).get();
            return result;
        } finally {
            pool.shutdown();
        }
    }

    static long[] reduce(Part[] parts, int bins) {
        long[] total = new long[bins];
        for (Part part : parts)
            for (int b = 0; b < bins; b++)
                total[b] += part.counts()[b];
        return total;
    }

    static long[] sequential(int[] data, int bins) {
        long[] counts = new long[bins];
        for (int x : data) counts[x]++;
        return counts;
    }

    public static void main(String[] args) throws Exception {
        int[] a = {
            0, 3, 1, 2, 3, 0, 2, 2,
            1, 3, 0, 2, 1, 3, 3
        };
        Part[] parts = solve(a, 4, 4);
        for (Part part : parts)
            System.out.printf("part %d [%d,%d): %s%n",
                    part.id(), part.start(), part.end(),
                    Arrays.toString(part.counts()));

        long[] parallel = reduce(parts, 4);
        long[] serial = sequential(a, 4);
        System.out.println("merged histogram="
                + Arrays.toString(parallel));
        System.out.println("serial histogram="
                + Arrays.toString(serial));
        System.out.println("identical="
                + Arrays.equals(parallel, serial));
        long sum = 0;
        for (long count : parallel) sum += count;
        System.out.println("total counted=" + sum);

        boolean rejected = false;
        try {
            solve(a, 0, 4);
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("invalid bins rejected=" + rejected);
    }
}
```

Commands:

```bash
javac -encoding UTF-8 LocalHistogramDemo.java
java LocalHistogramDemo
```

Stdout:

```text
part 0 [0,3): [1, 1, 0, 1]
part 1 [3,7): [1, 0, 2, 1]
part 2 [7,11): [1, 1, 1, 1]
part 3 [11,15): [0, 1, 1, 2]
merged histogram=[3, 3, 4, 5]
serial histogram=[3, 3, 4, 5]
identical=true
total counted=15
invalid bins rejected=true
```

**Correctness:** Blocks do not overlap. Each worker allocates a fresh local array that only it writes to; the main thread merges after `Future.get()`. Therefore every input element contributes once to its corresponding bucket.

## 12. ForkJoin: Recursive Tree-Based Data Partitioning

`ForkJoinPool` fits divide-and-conquer algorithms:

1. If `[lo,hi)` is small enough, compute sequentially.
2. Otherwise, choose `mid=lo+(hi-lo)/2`.
3. Split into `[lo,mid)` and `[mid,hi)`.
4. Fork the right branch, compute the left branch, and join the right branch.
5. Reduce the two results.

Crucially, `mid` lies inside the interval and **the two halves neither overlap nor omit elements**. The threshold must be positive so recursion terminates.

### 12.1. Work Stealing

Having more small tasks than workers allows idle workers to redistribute work. This helps unbalanced task trees, though it cannot shorten the critical path of an indivisible task.

### 12.2. Analysis

Total elements summed is N: O(N) work plus task overhead. A balanced split tree has depth O(log N) for a fixed threshold. Actual speed still depends on overhead, RAM bandwidth, core count, and the scheduler.

## 13. Java 17 — ForkJoinSumDemo

Save as **ForkJoinSumDemo.java**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinSumDemo {
    static final class SumTask extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;

        SumTask(int[] a, int lo, int hi, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            if (hi - lo <= threshold) {
                long result = 0;
                for (int i = lo; i < hi; i++)
                    result += a[i];
                return result;
            }
            int mid = lo + (hi - lo) / 2;
            SumTask right = new SumTask(a, mid, hi, threshold);
            right.fork();
            long leftResult =
                    new SumTask(a, lo, mid, threshold).compute();
            return leftResult + right.join();
        }
    }

    static long sum(int[] a, int threads, int threshold) {
        if (a == null || threads < 1 || threshold < 1)
            throw new IllegalArgumentException("Invalid input");
        ForkJoinPool pool = new ForkJoinPool(threads);
        try {
            return pool.invoke(new SumTask(a, 0, a.length, threshold));
        } finally {
            pool.shutdown();
        }
    }

    static long sequential(int[] a) {
        long sum = 0;
        for (int x : a) sum += x;
        return sum;
    }

    public static void main(String[] args) {
        int[] a = {2, -1, 4, 7, 0, 3, -2, 6, 8, 1, 5};
        System.out.println("forkjoin sum=" + sum(a, 3, 3));
        System.out.println("sequential sum=" + sequential(a));
        System.out.println("empty sum=" + sum(new int[0], 2, 3));

        boolean rejected = false;
        try {
            sum(a, 3, 0);
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("invalid threshold rejected=" + rejected);
    }
}
```

Commands:

```bash
javac -encoding UTF-8 ForkJoinSumDemo.java
java ForkJoinSumDemo
```

Stdout:

```text
forkjoin sum=33
sequential sum=33
empty sum=0
invalid threshold rejected=true
```

**Induction:** Leaves compute exact segment sums. Internal nodes split the parent range into two disjoint halves whose child sums add up to the parent's sum. `join` waits for the forked branch before consuming its result.

## 14. When Blocks Are Not Yet Independent: Prefix Scan

Having an array does not mean you can simply split it and concatenate outputs.

`a=[2,1,3,4,2,5]`.

Split into:

- Block 0 `[0,3)`: local prefix `[2,3,6]`, sum 6.
- Block 1 `[3,6)`: local prefix `[4,6,11]`, sum 11.

Concatenating the two local prefixes into `[2,3,6,4,6,11]` is **wrong** because block 1 ignores the sum of the preceding block.

Correct approach:

1. Each block computes its local prefix and block sum in parallel.
2. Compute the exclusive prefix of the block sums: offsets `[0,6]`.
3. Add each block's offset to every element of its local prefix.
4. Obtain the exact prefix `[2,3,6,10,12,17]`.

Thus data with cross-block aggregate dependencies requires **a multi-phase DAG**, rather than running all phases independently.

## 15. Reduction, Associativity, and Floating-Point

The combining operator must permit regrouping.

- Mathematical integer addition is associative.
- String/list concatenation depends on order and must be merged by block ID.
- Java `long` can overflow if the true sum exceeds the representable range.
- Floating-point addition is not bitwise associative.

For example, with `double`:

`(1e16+1)+(-1e16)` typically gives 0, whereas `(1e16+(-1e16))+1` gives 1.

If bitwise-reproducible results are required, fix the reduction tree/order or use an appropriate numerical accumulation strategy. Never assume `parallelStream().sum()` always returns identical bits when reduction structure varies.

## 16. Memory Model, False Sharing, and Visibility

**Race:** Two workers write to the same variable without synchronization, potentially producing wrong results. **False sharing:** Two workers write to **different variables** on the same cache line; results remain correct, but execution slows down due to cache coherence traffic.

`Future.get()` waiting for a `Callable` to finish lets the main thread observe published results. However, if another thread mutates the input while the `Callable` reads it without synchronization, errors can still arise.

Easy-to-verify ownership patterns:

- Immutable input, multiple readers.
- Each worker writes to a distinct `[L,R)` slice of the output.
- Each worker builds a local aggregation.
- Only the reducer thread merges after all tasks finish.

## 17. Load Balancing and Choosing Task Granularity

Suppose four tasks have costs `[100,1,1,1]` on two workers. Even though the three tiny tasks finish immediately, the 100-unit task cannot finish in under 100 units if it cannot be split. Dynamic scheduling cannot cure the span of an indivisible task.

**Large chunks:** low overhead, potentially high load imbalance.  
**Small chunks:** better load balance, higher enqueue, `Future`, cache, and GC costs.  
**Contiguous blocks:** good locality when costs are uniform.  
**Cyclic/dynamic:** helpful when costs are skewed.

Increasing CPU-bound threads far beyond core count does not guarantee speedup; memory bandwidth and context switching can dominate.

## 18. Independent Testing

| Technique | Sequential oracle | Conditions to verify |
|---|---|---|
| Independent tasks | Loop over batches | Exactly one `Stat` per batch |
| Block sum | Direct array sum | Coverage: each index visited once |
| Histogram | Sequential bucket counts | Every bucket matches; total equals N |
| ForkJoin sum | Sequential sum | Disjoint splits; matching result |
| Prefix scan | Prefix from start to each i | Exact block offsets |

Key test inputs: n=0, p=1, p>n, n not divisible by p, negative/0 values, hot buckets, skewed task runtimes, varied thresholds, exceptions inside tasks, and repeated runs of the same input with varying worker counts.

**Do not check only a single sum:** An implementation can drop one element and double-count another of equal value, leaving the sum unchanged. Always check coverage. A histogram can sum to N while having wrong bucket counts, so compare the entire vector.

### 18.1. Metamorphic Tests

- Change p=1, 2, 4, >n: integer sum must stay equal without overflow.
- Split one block into two and merge properly: total remains unchanged.
- Permute histogram inputs: global histogram stays unchanged.
- Vary ForkJoin threshold: sum remains unchanged.
- Perturb worker schedules: results indexed by ID stay unchanged.
- Add empty blocks: total stays unchanged.

### 18.2. Benchmarks Are Not Correctness Oracles

An oracle verifies correctness on test inputs; it does not measure speed. Benchmarks must warm up the JIT, use sufficiently large inputs, run multiple trials, compare against a sequential baseline, and avoid drawing conclusions from small-input runs. Conversely, a fast benchmark does not prove code is race-free.

## 19. Common Mistakes

1. Spawning multiple threads without proving independence.
2. Letting task B run before task A produces the data B needs.
3. Using a shared `total += value`.
4. Thinking `volatile` makes increments atomic.
5. Forgetting to wait for `Future`/`join`.
6. Ignoring `ExecutionException`/`InterruptedException`.
7. Failing to shut down an executor.
8. Having workers print to stdout directly and assuming fixed order.
9. Confusing task ID with worker/thread ID.
10. Mutating shared input while workers read it.
11. Giving each worker `n/p` elements and dropping the remainder.
12. Writing `(i*n)/p` in `int` arithmetic and overflowing.
13. Mixing `[L,R]` in one place with `[L,R)` in another.
14. Failing to handle empty blocks when p>n.
15. Failing to handle n=0.
16. Two workers counting the same index due to overlapping splits.
17. Checking only the sum without checking coverage.
18. Shared `histogram[bucket]++` causing lost updates.
19. Atomic hot buckets creating contention bottlenecks.
20. Overlooking O(pB) memory for local histograms.
21. Partitioning by `hash(key)` while ignoring hot keys/skew.
22. Assuming equal element counts imply equal execution times.
23. Leaving one huge indivisible task.
24. Creating many tasks far smaller than the computation itself.
25. Increasing workers indefinitely and predicting unbounded speedup.
26. Using `double` reduction while expecting bitwise determinism without an ordering policy.
27. Concatenating outputs in completion order when input order is required.
28. Failing to check for `long` overflow.
29. Splitting `mid` wrongly in ForkJoin, losing or duplicating elements.
30. Forking without joining.
31. Setting threshold=0, breaking recursion termination.
32. Running long blocking I/O on a CPU `ForkJoinPool`.
33. Concatenating local prefixes while forgetting preceding block offsets.
34. Confusing data races with false sharing.
35. Testing only one value of p or threshold.
36. Comparing output multisets while ignoring IDs.
37. Timing a single run and calling it speedup.
38. Treating Amdahl's law as an empirical benchmark.
39. Forgetting to distinguish work W and span D.
40. Substituting random tests for invariant proofs.

## 20. Exercises with Answers

### Exercise 1 — Task or data?
Three separate batches need three reports. **Answer:** Task parallelism.

### Exercise 2 — Histogram
One large array with the same counting operation. **Answer:** Data parallelism with local histograms.

### Exercise 3 — Read-only
Two workers read the same immutable input. **Answer:** Can run in parallel if the data is safely published.

### Exercise 4 — Race
Two workers execute `counter++`. **Answer:** Unsafe by default.

### Exercise 5 — DAG
B needs A's result. **Answer:** B must wait or be staged after A.

### Exercise 6 — Future
What does `Future.get()` do? **Answer:** Waits and retrieves the task's result or exception.

### Exercise 7 — Batch 0
What is the sum of `[3,1,4,1,5]`? **Answer:** 14.

### Exercise 8 — Batch 0 squareSum
**Answer:** 52.

### Exercise 9 — Three-batch totals
**Answer:** Count 12, sum 46, squareSum 240.

### Exercise 10 — Work/span
W=100, D=40, p=4; minimum ideal time? **Answer:** 40.

### Exercise 11 — Speedup bound
Maximum speedup for the previous problem? **Answer:** 2.5.

### Exercise 12 — Amdahl
f=0.1, p=4. **Answer:** Speedup bound approximately 3.077.

### Exercise 13 — n=11, p=4
What are the ranges? **Answer:** `[0,2)`, `[2,5)`, `[5,8)`, `[8,11)`.

### Exercise 14 — Remainder
Splitting n=11 with 2 items per worker leaves how many skipped? **Answer:** 3.

### Exercise 15 — Sum blocks
Local sums? **Answer:** 1, 11, 7, 14; total 33.

### Exercise 16 — p>n
With n=3, p=5, are there empty blocks? **Answer:** Yes.

### Exercise 17 — Empty
Sum for n=0? **Answer:** 0.

### Exercise 18 — Cast long
Why cast before `i*n`? **Answer:** To avoid `int` overflow.

### Exercise 19 — Histogram 0
How many in bucket 0? **Answer:** 3.

### Exercise 20 — Histogram 3
Bucket 3? **Answer:** 5.

### Exercise 21 — Histogram total
Sum of `[3,3,4,5]`? **Answer:** 15.

### Exercise 22 — Memory
p local histograms with B bins? **Answer:** O(pB).

### Exercise 23 — ForkJoin
What does a tiny threshold cause? **Answer:** High task overhead.

### Exercise 24 — Split
Splitting `[lo,hi)` at `mid` gives what? **Answer:** `[lo,mid)` and `[mid,hi)`.

### Exercise 25 — Join
Why join? **Answer:** Wait for the forked branch's result before adding.

### Exercise 26 — Prefix scan
Block 1 local `[4,6,11]`, offset 6: result? **Answer:** `[10,12,17]`.

### Exercise 27 — Hot key
80% of data shares one key; is hash partitioning balanced? **Answer:** Unlikely.

### Exercise 28 — False sharing
Two distinct variables on the same cache line? **Answer:** Can slow down execution even without a race.

### Exercise 29 — Coverage
Besides checking the sum, what must be verified? **Answer:** Every index is processed exactly once.

### Exercise 30 — Worker count
Varying p on the same input should yield what integer sum? **Answer:** Identical, assuming no overflow and valid partitioning.

### Exercise 31 — Side effects
Are two tasks writing to the same account independent? **Answer:** No, unless governed by synchronization/transaction policies.

### Exercise 32 — Benchmark
Is a single timing run on a tiny input trustworthy? **Answer:** No.

### Exercise 33 — Amdahl max
f=0.1, p→∞; speedup bound? **Answer:** 10.

## 21. Checklist Before Declaring an Algorithm Correct

1. Is task vs. data decomposition clearly chosen?
2. Is the dependency DAG established?
3. Is shared input immutable?
4. Are shared side effects properly handled?
5. Are unsynchronized shared mutable sums avoided?
6. Is output ownership clearly assigned?
7. Are original task IDs preserved?
8. Are all `Future`/`join` points awaited?
9. Are exceptions handled?
10. Is the pool shut down?
11. Is p≥1 validated?
12. Is threshold≥1 validated?
13. Are `[start,end)` half-open ranges used consistently?
14. Is `long` casting used before boundary multiplication?
15. Is n not divisible by p tested?
16. Is p>n tested?
17. Is n=0 tested?
18. Is p=1 tested?
19. Is per-index coverage asserted?
20. Is absence of overlap verified?
21. Are remainders never dropped?
22. Is block/cyclic/dynamic scheduling matched to the workload?
23. Are overly tiny tasks avoided?
24. Is skewed workload data tested?
25. Are results compared against an independent sequential oracle?
26. Is every histogram bucket compared individually?
27. Is O(pB) memory accounted for?
28. Is shared bucket contention minimized?
29. Is the reduction operator associative?
30. If order-sensitive, are results merged by ID?
31. If using `double`, is there a reproducibility policy?
32. Is sum overflow checked?
33. Does ForkJoin split accurately into two halves?
34. Does every `fork` have a matching `join`?
35. Is blocking I/O kept out of CPU pools?
36. Does prefix scan apply block offsets properly?
37. Are hot keys handled?
38. Are races distinguished from false sharing?
39. Are multiple p and threshold values tested?
40. Do benchmarks include warm-up and sufficiently large inputs?
41. Are work/span and overhead analyzed?
42. Is memory bandwidth measured when relevant?
43. Are logical results compared rather than thread schedules?
44. Are input and side-effect assumptions stated explicitly?

**Conclusion:** Task parallelism requires **independence and accurate dependencies**; data parallelism requires **complete, non-overlapping partitions followed by valid reduction**. `ExecutorService`/`Future` handles independent tasks, the floor boundary formula proves coverage, local histograms prevent write races, and `ForkJoinPool` supports divide-and-conquer. Correctness must rest on invariants and oracle comparison; speedup must be measured, because critical paths, coordination, and memory limit the gains from adding workers.
