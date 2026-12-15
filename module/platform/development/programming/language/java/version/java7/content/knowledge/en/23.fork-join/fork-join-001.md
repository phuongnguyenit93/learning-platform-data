# Divide and Conquer for Splittable Computational Problems with Fork/Join

**Topic:** Java 7 — Fork/Join  
**Lesson:** Divide and Conquer for Splittable Computational Problems  
**Version:** Java 17+ (the APIs `java.util.concurrent.ForkJoinPool`, `ForkJoinTask`, `RecursiveTask`, `RecursiveAction`, and `ForkJoinPool.ManagedBlocker` were introduced in Java 7 and are still used in modern Java). The examples do not depend on Maven/Gradle or libraries outside the JDK.

## 1. Why Is Fork/Join Needed?

There are many CPU-bound problems where a large result can be formed from the independent results of smaller subproblems: summing an array, finding the maximum value, counting characters, analyzing data by segments, applying an independent transformation to each element, or sorting with merge sort.

Suppose we need to sum a long array. The sequential approach:

```java
long sum = 0;
for (long value : values) {
    sum = Math.addExact(sum, value);
}
```

This is an **illustrative snippet** requiring the variable `values` to be declared beforehand. The work complexity is O(n), and a single thread processes the entire array. If there are many elements and the work per element is large enough, the range can be split into segments:

```text
                         sum[0..16)
                         /        \
                   sum[0..8)     sum[8..16)
                    /    \          /    \
               [0..4)  [4..8)   [8..12)  [12..16)
                  |       |         |         |
                sum     sum       sum       sum
                  \       /         \         /
                   combine           combine
                         \           /
                          final sum
```

Each **leaf** processes a small segment, then **joins** the results. Leaves do not have to wait for each other if they only read unmodified regions. The results of the branches are combined using overflow-checked addition.

**Fork/Join** is a Java framework supporting the **divide and conquer** model:

1. **Divide:** check the size of the work; if it is too large, split it into subtasks.
2. **Fork:** allow one or more subtasks to be scheduled for concurrent execution.
3. **Compute:** process the remaining branch or process the small part directly.
4. **Join:** wait to obtain the result of the forked branch and coordinate it with the current branch's result.
5. **Combine:** return the result of the original problem or update the data region owned by the task.

**Not every recursion is suitable for Fork/Join.** To benefit, branches should be independent or have only a clear combination relationship, perform enough work to offset scheduling overhead, and not require complex shared mutable state.

### 1.1. Suitable Problem Patterns

| Problem | How to Split | How to Combine | Risks to Manage |
| --- | --- | --- | --- |
| Sum or count on an array | Two ranges [lo, mid), [mid, hi) | Add results | Overflow, floating-point combination order |
| Find max/min | Two ranges | `Math.max/min` | Empty array, identity |
| Count characters/bytes | Two data regions | Add counts | Offsets and encoding |
| Apply element transformation | Two disjoint ranges | No result needed; wait for all to finish | Two branches modifying the same element |
| Merge sort | Sort two independent halves | Merge two sorted halves | Scratch buffer, duplicates, allocation |
| Tile-based image processing | Non-overlapping tiles | Assemble results into image | Border dependencies, cache locality |
| Tree analysis | Subtrees | Combine results | Overly skewed tree, depth limit |
| Statistical reduce | Split records | Combine partial aggregations | Is the merge operation truly associative? |

The model is especially suited for **CPU-bound computations** with relatively uniform work units. For networking, database calls, file I/O, or waiting on a remote service, the bottleneck may lie in external latency/resources rather than CPU: do not assume Fork/Join is a good solution by default.

### 1.2. Fork/Join Does Not Always Mean Faster

Splitting overhead includes creating task objects, managing queues, dispatching, stealing, joining, cache misses, GC, and data distribution. For 100 integers, a sequential for loop can be faster and simpler than a task tree. For millions of elements with heavy computation per element, divide and conquer can pay off — though you still need to measure.

Mental formula:

```text
parallel time ≈
    distributed useful work
  + task creation/scheduling overhead
  + synchronization/join/combine overhead
  + cache/memory/GC overhead
  + idle time due to load imbalance
```

This is a **qualitative model**, not an exact runtime prediction formula. Speed also depends on CPU core count, SMT, JIT, memory bandwidth, workload, and deployment environment.

## 2. Core Components

| Component | Role |
| --- | --- |
| `ForkJoinPool` | Executor specialized for Fork/Join tasks, featuring **work stealing** |
| `ForkJoinTask<V>` | Abstraction of a unit of work; provides `fork`, `join`, `invoke`, and completion/cancel/error states |
| `RecursiveTask<V>` | Recursive task that **returns a result V**; override `compute()` |
| `RecursiveAction` | Recursive task with **no return result**; override `compute()` |
| `ForkJoinPool.commonPool()` | JVM-wide shared pool for multiple tasks; does not shut down when a single request finishes |
| `ForkJoinPool.ManagedBlocker` | Contract allowing the pool to adjust when a worker must wait on a blocking operation |
| `CountedCompleter` | Advanced Fork/Join API for completion dependencies; not needed for basic binary-split examples |

These classes **still exist in Java 17/21**; they are not legacy technology merely because they were introduced in Java 7. You can choose newer APIs for other purposes (parallel streams or virtual threads), but there is no need to abandon Fork/Join when the problem naturally fits it.

### 2.1. RecursiveTask or RecursiveAction?

- Use `RecursiveTask<Long>` when computing a sum and a `long` value is needed.
- Use `RecursiveTask<Integer>` when finding a max and an `int` value is needed.
- Use `RecursiveAction` when operating on **non-overlapping segments of an array**, and the caller only needs to know when processing has finished.
- For work split into multiple branches without a natural binary-tree structure, consider `CountedCompleter` or another abstraction, but do not force it on simple problems.

`RecursiveTask` and `RecursiveAction` are both `ForkJoinTask`; the `join` method waits for task completion. With `RecursiveAction`, `join()` returns `null` of type `Void`, so its purpose is usually **waiting for completion and propagating errors**.

### 2.2. Who Starts the Root Task?

An ordinary client, not currently running inside a Fork/Join computation, can do:

```java
ForkJoinPool pool = new ForkJoinPool(4);
try {
    long result = pool.invoke(new SumTask(/* parameters */));
    // Use the result once the computation tree has completed.
} finally {
    pool.shutdown();
}
```

This is a **conceptual snippet**; `SumTask` is a class you write yourself. `pool.invoke(task)` executes the work and waits for the result, throwing an unchecked exception if the task fails; calling it from the main thread can block. `pool.submit(task)` returns a Future-like task for the caller to await later, while `execute(task)` only initiates execution.

Do not call `new ForkJoinPool(...)` per element or per subtask. Inside `compute()`, use `fork`/`join`/`compute` on subtasks to leverage the currently executing pool.

## 3. The Work-Stealing Mechanism

A `ForkJoinPool` creates or manages worker threads. Each worker can hold a queue of forked tasks, and when a worker runs out of work, it **attempts to take work from another worker** (work stealing). This fits unevenly split task trees well: one branch finishes very quickly while another branch is heavier; an idle worker can help process pending subtasks.

```text
Worker 1: task ROOT
   |
   +-- fork LEFT     [Worker 1's queue]
   |
   +-- compute RIGHT on Worker 1 itself
             |
             +-- fork RIGHT-LEFT
             +-- compute RIGHT-RIGHT

Worker 2: idle -> steal LEFT -> compute another branch
Worker 3: idle -> may steal an available task
Worker 1: join LEFT when result is needed
```

Important points:

- The pool tries to **keep workers busy with useful tasks**; it does not guarantee that every fork opens a new thread.
- The number of tasks can be **much larger** than the number of worker threads. Tasks are lighter units of work than threads.
- Target parallelism is not an absolute cap on all internal threads, nor does it prove that exact number is running at every moment.
- Do not infer from `getStealCount()` that every execution will have at least one steal; the counter can be 0 for small problems or different scheduling orders.
- Work stealing helps load balancing; **it does not solve data races, blocking I/O, or cyclic wait dependencies**.

### 3.1. Local Queues and Locality

Per Fork/Join implementations, workers may prioritize local tasks according to an appropriate policy, while other workers steal from another end of the queue. This can improve locality and avoid queue contention. **Do not rely on a specific LIFO/FIFO order as a correctness contract**: task scheduling and execution order can vary across JDKs, core counts, and load.

A divide-and-conquer problem must produce the **same valid result regardless of the order in which branches complete**. If the result depends on thread execution order, the design may be unsafe or require a separate ordered merge mechanism.

### 3.2. DAGs and Join Relationships

An effective fork/join model is typically a **directed acyclic graph** of dependencies: parent tasks depend on child tasks, and no child task waits on its parent. If A waits for B while B waits for A, work stealing does not "turn a wait cycle into valid execution." `join` calls only make sense when the dependency graph has no cycles.

A natural binary-split tree:

```text
                 ROOT
              /        \
           LEFT        RIGHT
          /   \        /   \
         A     B      C     D

A,B,C,D only process the data regions they own.
LEFT waits for A,B; RIGHT waits for C,D; ROOT waits for LEFT,RIGHT.
There is no path from A back to wait on ROOT.
```

Do not use `Thread.sleep`, `CountDownLatch.await`, `Future.get` of an external service, or unbounded I/O inside a task just because the pool has work stealing; waiting on resources not managed by the pool can stall workers.

## 4. The Fork-One, Compute-One, Join-One Pattern

This is a readable and often effective pattern for binary-branching problems:

```java
@Override
protected Long compute() {
    if (hi - lo <= threshold) {
        return calculateDirectly(lo, hi);
    }
    int mid = lo + (hi - lo) / 2;
    SumTask left = new SumTask(data, lo, mid, threshold);
    SumTask right = new SumTask(data, mid, hi, threshold);

    left.fork();                  // Expose the left branch as stealable work.
    long rightValue = right.compute(); // Current worker processes the right branch.
    long leftValue = left.join();       // Wait for the left branch result when needed.
    return Math.addExact(leftValue, rightValue);
}
```

This is a **snippet**; the fields and `calculateDirectly` method are not declared here. A complete program follows later.

**Why not fork both and join both?** That can also be correct, but it often pushes extra work into the scheduler when the currently running thread can **compute one branch directly** right away. The `fork(left) → compute(right) → join(left)` pattern strikes a good balance between parallelism and overhead.

**Why join after computing the other branch?** While the left task is available for another worker, the current worker does useful work. Calling `left.join()` immediately after `left.fork()` can miss the opportunity to overlap computation with the other branch.

**Do not call `fork()` then `join()` and only then `right.compute()`** if the goal is to allow both branches to progress in parallel. In a CPU-bound problem with independent branches, the fork/computation/join order affects the chance to exploit parallelism, even though the logical result may still be right.

## 5. Example 1: Summing with RecursiveTask<Long>

Create `ForkJoinSumDemo.java`:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
public class ForkJoinSumDemo {
  static final class SumTask extends RecursiveTask<Long> {
    private static final long serialVersionUID = 1L;
    final long[] values;
    final int from, to, threshold;
    final AtomicInteger leaves;
    SumTask(long[] values,int from,int to,int threshold,AtomicInteger leaves){
      this.values=values;this.from=from;this.to=to;this.threshold=threshold;this.leaves=leaves;
    }
    @Override protected Long compute(){
      if(to-from<=threshold){
        leaves.incrementAndGet();
        long sum=0;
        for(int i=from;i<to;i++) sum=Math.addExact(sum,values[i]);
        return sum;
      }
      int mid=from+(to-from)/2;
      SumTask left=new SumTask(values,from,mid,threshold,leaves);
      SumTask right=new SumTask(values,mid,to,threshold,leaves);
      left.fork();
      long rightResult=right.compute();
      long leftResult=left.join();
      return Math.addExact(leftResult,rightResult);
    }
  }
  public static void main(String[] args) throws Exception {
    long[] values=new long[16];
    for(int i=0;i<values.length;i++) values[i]=i+1L;
    AtomicInteger leaves=new AtomicInteger();
    ForkJoinPool pool=new ForkJoinPool(4);
    try{
      long result=pool.invoke(new SumTask(values,0,values.length,4,leaves));
      System.out.println("sum="+result);
      System.out.println("leaf-tasks="+leaves.get());
      System.out.println("parallelism="+pool.getParallelism());
    }finally{
      pool.shutdown();
      if(!pool.awaitTermination(5,TimeUnit.SECONDS))pool.shutdownNow();
    }
  }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinSumDemo.java
java ForkJoinSumDemo
```

**Verified stdout:**

```text
sum=136
leaf-tasks=4
parallelism=4
```

### 5.1. Analyzing the Task Tree

The 16-element array holds `1..16`. With `threshold=4`:

1. Root `[0,16)` splits into `[0,8)` and `[8,16)`.
2. Each 8-element half splits into 2 ranges of 4 elements.
3. The four leaves are `[0,4)`, `[4,8)`, `[8,12)`, and `[12,16)`.
4. The leaves sum to 10, 26, 42, and 58 respectively.
5. When combined, `10 + 26 + 42 + 58 = 136`.

`AtomicInteger leaves` is included only to **count leaves in the demo**, since multiple tasks may update it concurrently. In high-performance computational code, writing to a shared atomic counter at every leaf also has a cost and can become a point of contention; such metrics should not always be enabled on the hot path.

`pool.getParallelism()==4` means the **target parallelism of the dedicated pool** is 4; it does not prove all 4 threads ran concurrently. The sum result and leaf count **do not depend on scheduling**.

### 5.2. Why Use Math.addExact?

`long` has limits; the regular `+` operator **overflows via two's complement integer arithmetic** and can produce business-incorrect results without throwing an exception. `Math.addExact` makes the policy explicit: **detect overflow with `ArithmeticException`**. If the data represents statistics or currency and overflow is unacceptable, this is a sensible choice.

A problem that accepts modulo `2^64` arithmetic can use regular addition, but the contract must be stated explicitly; do not accidentally change semantics when parallelizing.

**More importantly:** the combination order may differ from sequential execution; for data containing large negative and large positive numbers, `Math.addExact` might detect intermediate overflow under a tree order that differs from a sequential for loop, even if the final mathematical result fits within `long`. If an exact result independent of intermediate order is required, use arithmetic with a wide enough domain (`BigInteger` or another arithmetic design) or prove input bounds, and benchmark because object allocations can be significant.

### 5.3. Meaning of [from, to)

Throughout this lesson, all ranges use a **half-open interval**: `[from,to)` includes index `from` and excludes `to`. This ensures:

- The two branches `[from,mid)` and `[mid,to)` **do not overlap**.
- The range length is `to-from`.
- An empty array `[0,0)` has length 0.
- The loop `for(int i=from;i<to;i++)` matches naturally.
- It is easy to prove each element is processed exactly once.

Choose `mid=from+(to-from)/2` to avoid overflow when computing the midpoint, compared to `mid=(from+to)/2` if both numbers are large.

## 6. Example 2: Finding Max and Handling Empty Input

For summing, the combine operation has the identity element `0`. For max, an **empty** array may have no business-defined maximum. Avoid returning `0` by default when all elements are negative.

Create `ForkJoinMaxDemo.java`:

```java
import java.util.concurrent.*;
public class ForkJoinMaxDemo {
  static final class MaxTask extends RecursiveTask<Integer> {
    private static final long serialVersionUID=1L;
    final int[] values;final int from,to,threshold;
    MaxTask(int[] values,int from,int to,int threshold){
      this.values=values;this.from=from;this.to=to;this.threshold=threshold;
    }
    @Override protected Integer compute(){
      if(to-from<=threshold){
        int max=Integer.MIN_VALUE;
        for(int i=from;i<to;i++)max=Math.max(max,values[i]);
        return max;
      }
      int mid=from+(to-from)/2;
      MaxTask left=new MaxTask(values,from,mid,threshold);
      left.fork();
      int right=new MaxTask(values,mid,to,threshold).compute();
      return Math.max(left.join(),right);
    }
  }
  static int maximum(ForkJoinPool pool,int[] values){
    if(values.length==0)throw new IllegalArgumentException("Empty array");
    return pool.invoke(new MaxTask(values,0,values.length,3));
  }
  public static void main(String[] args)throws Exception{
    ForkJoinPool pool=new ForkJoinPool(2);
    try{
      System.out.println("max="+maximum(pool,new int[]{-5,7,2,12,-3,4}));
      System.out.println("negative-max="+maximum(pool,new int[]{-9,-3,-7}));
      boolean emptyRejected=false;
      try{maximum(pool,new int[0]);}catch(IllegalArgumentException ex){emptyRejected=true;}
      System.out.println("empty-rejected="+emptyRejected);
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinMaxDemo.java
java ForkJoinMaxDemo
```

**Verified stdout:**

```text
max=12
negative-max=-3
empty-rejected=true
```

**Why is this example worth studying?** Parallelization must not alter the semantics of the reduction. If `max=0` were used at the leaf, an all-negative array would produce **0, which does not exist in the data**. `Integer.MIN_VALUE` is an appropriate identity when at least one element exists, while the `maximum` wrapper proactively rejects empty arrays.

You could define an API returning `OptionalInt` for empty input; the demo chooses an explicit `IllegalArgumentException` to emphasize the precondition.

**Principle:** before applying divide and conquer, determine whether the combine operation has an identity element, associativity, a termination condition, and defined behavior for empty/invalid input.

## 7. Example 3: RecursiveAction for Processing Disjoint Array Regions

Not every task needs to return a value. If each subtask **modifies only the data region it owns**, you can use `RecursiveAction`.

Create `ForkJoinTransformDemo.java`:

```java
import java.util.Arrays;
import java.util.concurrent.*;
public class ForkJoinTransformDemo {
  static final class DoubleTask extends RecursiveAction {
    private static final long serialVersionUID=1L;
    final int[] values;final int lo,hi,threshold;
    DoubleTask(int[] values,int lo,int hi,int threshold){
      this.values=values;this.lo=lo;this.hi=hi;this.threshold=threshold;
    }
    @Override protected void compute(){
      if(hi-lo<=threshold){
        for(int i=lo;i<hi;i++) values[i]=Math.multiplyExact(values[i],2);
        return;
      }
      int mid=lo+(hi-lo)/2;
      DoubleTask left=new DoubleTask(values,lo,mid,threshold);
      DoubleTask right=new DoubleTask(values,mid,hi,threshold);
      left.fork();right.compute();left.join();
    }
  }
  public static void main(String[] args)throws Exception{
    int[] values={1,2,3,4,5,6,7,8};
    ForkJoinPool pool=new ForkJoinPool(4);
    try{
      pool.invoke(new DoubleTask(values,0,values.length,2));
      System.out.println("values="+Arrays.toString(values));
      System.out.println("length="+values.length);
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinTransformDemo.java
java ForkJoinTransformDemo
```

**Verified stdout:**

```text
values=[2, 4, 6, 8, 10, 12, 14, 16]
length=8
```

### 7.1. Why Can Sharing an Array Still Be Safe?

Each leaf receives a non-overlapping interval. `left` does not write to elements that `right` writes to. When `pool.invoke(...)` returns normally, all required branches have completed and main can observe the transformed array.

**However, "same array" does not automatically mean always safe:**

- If two subtasks write to the **same index**, there is a data race or lost update.
- If one subtask modifies metadata/`List` structure while another traverses it, errors or undefined results can occur.
- If every leaf writes to a shared `ArrayList.add(...)`, `ArrayList` is not thread-safe; a different design is needed.
- If each task writes to a different slot that happens to be on the same cache line, **false sharing/cache coherence overhead** can still occur across CPUs.
- If a consumer reads the array **before the root task completes**, it may observe a partially processed state.

**Good approach:** work on separate ranges; combine into partial results; or merge after `join` once all child branches have finished.

### 7.2. When a Task Can Throw an Error

`Math.multiplyExact` throws `ArithmeticException` if multiplication exceeds the `int` range. With a `RecursiveAction` mutating an array in place, some other leaves may have already modified data before the root task fails. **Fork/Join does not automatically roll back data from completed branches**. If atomicity is required, use a separate output buffer and publish only after the entire task succeeds, or design a transaction at the application layer.

## 8. Example 4: Parallel Merge Sort with Auxiliary Memory

Merge sort is a classic divide-and-conquer example:

1. If the segment is short, sort directly.
2. If the segment is long, split into left/right halves.
3. Fork one half, compute the remaining half.
4. Join to ensure **both halves are sorted**.
5. Merge the two halves in order back into the original range.

**Distinguish from the start:** Fork/Join can help process **the two independent sorting halves**; the merge step at a given node remains sequential in this sample program. Therefore, do not expect speedup to scale linearly forever as you add threads.

Create `ForkJoinMergeSortDemo.java`:

```java
import java.util.Arrays;
import java.util.concurrent.*;
public class ForkJoinMergeSortDemo {
  static final class SortTask extends RecursiveAction {
    private static final long serialVersionUID=1L;
    final int[] values, scratch;final int lo,hi,threshold;
    SortTask(int[] values,int[] scratch,int lo,int hi,int threshold){
      this.values=values;this.scratch=scratch;this.lo=lo;this.hi=hi;this.threshold=threshold;
    }
    @Override protected void compute(){
      if(hi-lo<=threshold){Arrays.sort(values,lo,hi);return;}
      int mid=lo+(hi-lo)/2;
      SortTask left=new SortTask(values,scratch,lo,mid,threshold);
      left.fork();
      new SortTask(values,scratch,mid,hi,threshold).compute();
      left.join();
      System.arraycopy(values,lo,scratch,lo,hi-lo);
      int a=lo,b=mid;
      for(int k=lo;k<hi;k++){
        if(a>=mid)values[k]=scratch[b++];
        else if(b>=hi)values[k]=scratch[a++];
        else if(scratch[a]<=scratch[b])values[k]=scratch[a++];
        else values[k]=scratch[b++];
      }
    }
  }
  public static void main(String[] args)throws Exception{
    int[] values={8,3,5,2,9,1,4,7,6,0};
    int[] scratch=new int[values.length];
    ForkJoinPool pool=new ForkJoinPool(4);
    try{
      pool.invoke(new SortTask(values,scratch,0,values.length,3));
      System.out.println("sorted="+Arrays.toString(values));
      System.out.println("first="+values[0]+",last="+values[values.length-1]);
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinMergeSortDemo.java
java ForkJoinMergeSortDemo
```

**Verified stdout:**

```text
sorted=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
first=0,last=9
```

### 8.1. Why Is a Shared Scratch Array Valid in This Example?

Branches at the **same level** always process non-overlapping ranges `[lo,mid)` and `[mid,hi)`. Each branch only copies/merges within **its own range**. The parent only begins merging after it has `join`ed the forked branch and finished computing the other branch. Thus the parent never copies or writes over the two children's ranges while they are still running.

This **does not mean every shared scratch array is safe**: if you changed the code so two tasks both used `scratch[0..n)` as a temporary area regardless of interval, the result would be corrupted. Correctness depends on splitting into **disjoint ranges**, not merely on calling `join`.

### 8.2. Complexity

Merge sort has total work O(n log n) and requires an O(n) scratch array in the demo design. The sort branches can run concurrently, but the root merge still consumes O(n) work in a single branch. Thus speedup depends on array size, threshold, and memory bandwidth; for very small arrays, sequential `Arrays.sort` can be more efficient.

**In real production code:** Java provides `Arrays.parallelSort` for appropriate types, which is modernly supported and uses parallel sorting underneath. When you simply need to sort an array, generally prefer the tested and benchmarked library API rather than writing your own merge sort. This exercise is for understanding divide and conquer, not a recommendation to replace `Arrays.parallelSort`.

## 9. Choosing the Stopping Threshold: Granularity Matters More Than Fork Count

Each task has a `threshold`. If the segment length does not exceed the threshold, it is processed **directly on the same thread** without forking further.

- Threshold **too small** → very many leaves/tasks, high object allocations and scheduling overhead, potentially slower due to overhead.
- Threshold **too large** → few leaves/tasks, lack of parallelism, one worker does too much work.
- Threshold **appropriate** → enough tasks for workers to have work to steal, while each leaf performs enough useful work before finishing.

**There is no universal standard threshold for every problem.** A threshold of 1,024 elements may be too small if the per-element operation is cheap, yet too large if each element performs heavy hashing or parsing. You must benchmark on the target data and CPU.

### 9.1. Runnable Example: Same Result, Different Leaf Counts

Create `ForkJoinThresholdDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
public class ForkJoinThresholdDemo {
  static final class SumTask extends RecursiveTask<Long> {
    private static final long serialVersionUID=1L;
    final int[] data;final int lo,hi,threshold;final AtomicInteger leaves;
    SumTask(int[] data,int lo,int hi,int threshold,AtomicInteger leaves){
      this.data=data;this.lo=lo;this.hi=hi;this.threshold=threshold;this.leaves=leaves;
    }
    @Override protected Long compute(){
      if(hi-lo<=threshold){
        leaves.incrementAndGet();
        long sum=0;for(int i=lo;i<hi;i++)sum+=data[i];
        return sum;
      }
      int mid=lo+(hi-lo)/2;
      SumTask left=new SumTask(data,lo,mid,threshold,leaves);
      left.fork();
      long right=new SumTask(data,mid,hi,threshold,leaves).compute();
      return left.join()+right;
    }
  }
  public static void main(String[] args)throws Exception{
    int[] data=new int[32];
    for(int i=0;i<data.length;i++)data[i]=i+1;
    ForkJoinPool pool=new ForkJoinPool(4);
    try{
      AtomicInteger large=new AtomicInteger(),small=new AtomicInteger();
      long a=pool.invoke(new SumTask(data,0,data.length,8,large));
      long b=pool.invoke(new SumTask(data,0,data.length,2,small));
      System.out.println("threshold8-leaves="+large.get());
      System.out.println("threshold2-leaves="+small.get());
      System.out.println("same-sum="+(a==b&&a==528));
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinThresholdDemo.java
java ForkJoinThresholdDemo
```

**Verified stdout:**

```text
threshold8-leaves=4
threshold2-leaves=16
same-sum=true
```

For the same 32-element array:

- With threshold=8: 4 leaves.
- With threshold=2: 16 leaves.
- Both yield the sum 528, because the reduction logic is independent of the threshold.
- 16 leaves **does not guarantee faster execution than 4 leaves**.

`AtomicInteger` counts the leaves in a thread-safe way, but counting itself is instrumentation; performance measurements should remove counters from the hot path to avoid skewing benchmarks.

### 9.2. The Threshold Must Be Positive and Always Progress Toward the Base Case

If `threshold <= 0`, a single-element segment can keep getting split into empty segments without making progress, leading to task explosion or stack overflow. A production API must validate the threshold:

```java
if (threshold < 1) {
    throw new IllegalArgumentException("threshold must be positive");
}
```

This is a precondition snippet, not a standalone program.

In addition to threshold, check `from >= 0`, `to <= data.length`, and `from <= to`. Never let untrusted input create negative/huge ranges or unbounded recursion depth.

### 9.3. Threshold by Work Volume, Not Necessarily Element Count

Some problems have uneven cost:

- Text data: short vs. long records, Unicode decoding, regex.
- Search trees: each node has a different child count or cost.
- Image analysis: empty regions vs. complex regions.
- Sparse data: one range has few actual elements while another has many.

You can consider a threshold based on estimated **work** rather than just element count, or use an appropriate partitioning strategy. Work stealing helps somewhat, but cannot fix an overly imbalanced split.

## 10. Reduction Math: Is the Combine Operation Truly Suitable?

For a branching tree to compute a consistent result, the combine operation needs to satisfy certain properties.

### 10.1. Associativity

Mathematical associativity:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

If the combine operation is associative and the leaves cover the entire input exactly once, we can change the tree structure and still obtain the same result under the mathematical model.

Examples:

- `max` over a non-empty set is associative.
- Integer summation **without overflow within a proven domain** is mathematically associative.
- Summation with `BigInteger` is exact, though it has allocation overhead.
- String concatenation is associative in content, but the **order** of segments must be preserved; you cannot arbitrarily swap branches.

### 10.2. Not Every Combine Operation Is Associative

**Subtraction** is not associative:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

You cannot divide and conquer by subtracting each branch in an arbitrary order and expect the same result as a loop.

**Floating-point numbers** also have issues due to rounding:

```text
(a + b) + c can differ from a + (b + c) when computed with double.
```

For example, adding a small number to a very large value and then subtracting the large value can lose precision. If bit-for-bit reproducibility with the sequential baseline is required, define a fixed reduction order, a numerically stable method, or use an appropriate numeric type; parallelization must not silently alter the result contract.

### 10.3. Reduction Identity

Some combine operations require an identity element:

- Sum: 0.
- Product: 1 (provided overflow is handled properly).
- AND: true, OR: false.
- Max: `MIN_VALUE` can serve as an identity for `int` values, though an empty-array API may prefer returning empty or throwing depending on business rules.
- Merging lists: empty list, while preserving order and avoiding appending to a shared mutable list from multiple workers.

**Separate operation correctness from scheduling correctness.** Work stealing does not fix identity bugs or invalid combine operations.

## 11. Errors in a Leaf: How Exceptions Propagate Through join/invoke

`ForkJoinTask` acts like a Future but has its own `join` method.

- `join()` can **throw an unchecked exception** (or Error) when the task fails.
- `ForkJoinPool.invoke(task)` throws an unchecked exception/Error when the computation fails.
- `ForkJoinTask.get()`, per the `Future` contract, can throw `ExecutionException` for errors inside the task, as well as `InterruptedException`.
- A subtask throwing an exception does not guarantee that all running sibling tasks are stopped immediately.
- Side effects in sibling/leaf tasks may have already occurred **before the root fails**.

### 11.1. Runnable Example: Detecting Arithmetic Overflow

Create `ForkJoinFailureDemo.java`:

```java
import java.util.concurrent.*;
public class ForkJoinFailureDemo {
  static final class CheckedSumTask extends RecursiveTask<Long> {
    private static final long serialVersionUID=1L;
    final long[] values;final int lo,hi;
    CheckedSumTask(long[] values,int lo,int hi){this.values=values;this.lo=lo;this.hi=hi;}
    @Override protected Long compute(){
      if(hi-lo<=1)return hi==lo?0L:values[lo];
      int mid=lo+(hi-lo)/2;
      CheckedSumTask left=new CheckedSumTask(values,lo,mid);
      left.fork();
      long right=new CheckedSumTask(values,mid,hi).compute();
      return Math.addExact(left.join(),right);
    }
  }
  public static void main(String[] args)throws Exception{
    ForkJoinPool pool=new ForkJoinPool(2);
    try{
      boolean overflow=false;
      try{
        pool.invoke(new CheckedSumTask(new long[]{Long.MAX_VALUE,1L},0,2));
      }catch(ArithmeticException ex){overflow=true;}
      System.out.println("overflow-detected="+overflow);
      System.out.println("pool-open="+!pool.isShutdown());
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinFailureDemo.java
java ForkJoinFailureDemo
```

**Verified stdout:**

```text
overflow-detected=true
pool-open=true
```

`Math.addExact(Long.MAX_VALUE,1L)` throws `ArithmeticException`. `pool.invoke` propagates the unchecked error to the caller; the task does not silently return an overflowed value. The pool remains open before entering `finally` and shutting down.

**Note:** catching an error at the root does not automatically roll back arrays, files, databases, or other side effects already performed by subtasks. For pure computations on immutable data, retrying or returning an error is much simpler than for tasks with side effects.

## 12. Cancellation, Interruption, and Scope of Guarantees

A `ForkJoinTask` has cancellation state and the methods `cancel(boolean)` and `isCancelled()`. However:

- `cancel(true)` **is not a guarantee** that the thread executing the task will be interrupted. According to `ForkJoinTask`, cancellation primarily updates state; execution may continue in some situations.
- `join()` on a cancelled task can throw `CancellationException`.
- `shutdownNow()` is a best-effort stop/cancel request per the framework, **not a transaction rollback**.
- A heavy pure-CPU task may require **cooperative cancellation** via a token/flag that your code actively checks in loops or before splitting new branches.
- If a shared cancellation flag is used, it must have proper visibility semantics, such as `AtomicBoolean` or `volatile`.

### 12.1. Runnable Example: Cancelling a Task Before Execution

Create `ForkJoinCancellationDemo.java`:

```java
import java.util.concurrent.*;
public class ForkJoinCancellationDemo {
  static final class ValueTask extends RecursiveTask<Integer>{
    private static final long serialVersionUID=1L;
    @Override protected Integer compute(){return 42;}
  }
  public static void main(String[] args){
    ValueTask task=new ValueTask();
    boolean accepted=task.cancel(false);
    boolean joinRejected=false;
    try{task.join();}catch(CancellationException ex){joinRejected=true;}
    System.out.println("cancel-accepted="+accepted);
    System.out.println("is-cancelled="+task.isCancelled());
    System.out.println("join-rejected="+joinRejected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinCancellationDemo.java
java ForkJoinCancellationDemo
```

**Verified stdout:**

```text
cancel-accepted=true
is-cancelled=true
join-rejected=true
```

The demo **deliberately cancels before submitting** so the behavior is deterministic; it does not prove that an already-running task can be stopped mid-computation at will. In real systems, design an abort signal and check the token at safe points, ensuring pool/task resources are released.

**Do not arbitrarily reuse a completed/cancelled `ForkJoinTask` like a restartable command object.** Typically, each new computation creates a new task tree; `reinitialize` mechanisms are specialized APIs not needed for ordinary divide-and-conquer patterns.

## 13. Private Pool or commonPool?

`ForkJoinPool.commonPool()` is a **shared pool** that many JDK APIs and application code can use. It avoids creating excessive pools for small jobs and suits many short, independent CPU tasks.

**Advantages of commonPool:**

- Reduces pool management overhead when tasks are suitable.
- Scheduler and work stealing are reused.
- Convenient in small codebases or libraries leveraging common execution.

**Risks:**

- Independent subsystems may contend for the same threads.
- One library abusing I/O or blocking in commonPool can cause cascading impact on other parts.
- Hard to enforce per-tenant/workload isolation, quotas, and SLAs.
- Pool size depends on the environment and JVM configuration; do not hard-code assumptions.

**A private pool** is appropriate when you need workload isolation, custom parallelism tuning, monitoring, and component-owned shutdown. However, if a microservice creates hundreds of `new ForkJoinPool(8)` per request, thread/memory overhead can become very large.

### 13.1. Lifecycle of a Dedicated ForkJoinPool

A pool you create has clear ownership:

```java
ForkJoinPool pool = new ForkJoinPool(parallelism);
try {
    return pool.invoke(rootTask);
} finally {
    pool.shutdown();
    // The caller/service decides on awaitTermination with a deadline.
}
```

This is a snippet; `rootTask` and `parallelism` must be valid. If the pool is a service member, do not create/close it on every request; create it once and shut it down when the service stops.

**Important regarding Java version:** the `ForkJoinPool.close()` overload was added in Java versions **after Java 17** (the Java 21 API has it). For examples to **run on Java 17+**, this lesson uses `shutdown()` and `awaitTermination(...)` rather than calling `close()` directly. `commonPool()` should not be shut down by a module; Javadoc notes that shutdown does not alter the run state of the common pool.

### 13.2. Parallelism Differs from Task Count

`new ForkJoinPool(4)` sets **target parallelism=4**, not a limit on the number of tasks. A tree can create 1,000 leaf tasks even though the pool only targets 4 workers. Actual scheduling depends on runtime, work stealing state, and whether tasks are truly large enough.

Do not use `Thread.activeCount()` or count thread names to draw performance conclusions. Use `getParallelism` to see the target level, and metrics such as `getActiveThreadCount`, `getStealCount`, and `getQueuedTaskCount` as **monitoring estimates**, not invariants for business logic.

### 13.3. Comparison with Parallel Streams

Java provides `Stream.parallel()` and `Arrays.parallelSort` in modern APIs. Parallel streams can partition and reduce data without manually writing `RecursiveTask`. For a simple reduction, this is often concise:

```java
long result = Arrays.stream(values)
        .parallel()
        .asLongStream()
        .sum();
```

This is a snippet where `values` is `int[]`. Parallel streams typically use the common fork/join machinery in standard JDK implementations, though that does not mean you have full control over splitting, threshold, or scheduling like a custom `RecursiveTask`.

**Choose the abstraction according to the goal:**

- Just need sum/filter/map/reduce: look at the `Stream` API first.
- Need control over tree splitting, threshold, custom merge, and task metrics: `ForkJoinPool`/`RecursiveTask` is a better fit.
- Just need to sort an array: prefer `Arrays.sort`/`Arrays.parallelSort` depending on workload.
- Lots of I/O waiting: consider asynchronous APIs, bounded executors, or virtual threads on supported JDKs; do not force them into CPU-bound fork/join.
- A very small problem: a sequential for loop is usually clearer.

### 13.4. Runnable Example: Fork/Join, Parallel Stream, and Sequential Produce the Same Result

Create `ForkJoinVsStreamDemo.java`:

```java
import java.util.Arrays;
import java.util.concurrent.*;
public class ForkJoinVsStreamDemo {
  static final class SumTask extends RecursiveTask<Long>{
    private static final long serialVersionUID=1L;
    final int[] items;final int lo,hi;
    SumTask(int[] items,int lo,int hi){this.items=items;this.lo=lo;this.hi=hi;}
    @Override protected Long compute(){
      if(hi-lo<=3){long sum=0;for(int i=lo;i<hi;i++)sum+=items[i];return sum;}
      int mid=lo+(hi-lo)/2;
      SumTask left=new SumTask(items,lo,mid);
      left.fork();
      long right=new SumTask(items,mid,hi).compute();
      return left.join()+right;
    }
  }
  public static void main(String[] args)throws Exception{
    int[] data={1,2,3,4,5,6,7,8,9,10};
    ForkJoinPool pool=new ForkJoinPool(2);
    try{
      long forkJoin=pool.invoke(new SumTask(data,0,data.length));
      long stream=Arrays.stream(data).parallel().asLongStream().sum();
      long sequential=Arrays.stream(data).asLongStream().sum();
      System.out.println("forkjoin="+forkJoin);
      System.out.println("parallel-stream="+stream);
      System.out.println("sequential="+sequential);
      System.out.println("same-result="+(forkJoin==stream&&stream==sequential));
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinVsStreamDemo.java
java ForkJoinVsStreamDemo
```

**Verified stdout:**

```text
forkjoin=55
parallel-stream=55
sequential=55
same-result=true
```

**Do not use this stdout to claim anything about the speed of the three approaches.** The program only verifies **correctness** with 10 integers and proper semantics. Performance measurement requires warmup, JIT, realistic input sizes, CPU availability, and a proper benchmark setup (such as JMH).

## 14. Blocking I/O and ManagedBlocker

`ForkJoinPool` works well when workers mainly do CPU work and use framework-managed `fork/join`. If tasks wait on:

- HTTP responses.
- JDBC database calls.
- File/network storage latency.
- Application-managed locks, semaphores, or latches.
- Another task that lacks a suitable progress-helping mechanism.

...then a worker can be held in a blocked state and pool throughput becomes hard to predict. Work stealing **cannot reclaim a blocked worker** just because tasks exist in the queue.

`ForkJoinPool.ManagedBlocker` lets a task **notify the pool** that it is about to perform a potentially blocking operation. The pool can allocate additional workers to compensate parallelism when conditions allow. However:

- **There is no guarantee** that a new thread will always be added or that every kind of blocking/deadlock will be resolved.
- It does not replace async I/O design or choosing the right executor.
- It should not be used to justify millions of tasks waiting indefinitely on the network in commonPool.
- If A waits for B and B depends on a lock held by A, adding workers still cannot break the logical wait cycle.
- You must implement `ManagedBlocker.isReleasable()` and `block()` according to contract.

### 14.1. Runnable Example: ManagedBlocker for a Demo Latch

Create `ForkJoinManagedBlockDemo.java`:

```java
import java.util.concurrent.*;
public class ForkJoinManagedBlockDemo {
  static final class Gate implements ForkJoinPool.ManagedBlocker {
    private final CountDownLatch ready;
    Gate(CountDownLatch ready){this.ready=ready;}
    @Override public boolean block()throws InterruptedException{
      ready.await();return true;
    }
    @Override public boolean isReleasable(){return ready.getCount()==0L;}
  }
  static final class WaitTask extends RecursiveTask<String> {
    private static final long serialVersionUID=1L;
    private final transient CountDownLatch gate;
    WaitTask(CountDownLatch gate){this.gate=gate;}
    @Override protected String compute(){
      try{
        ForkJoinPool.managedBlock(new Gate(gate));
        return "OPEN";
      }catch(InterruptedException ex){
        Thread.currentThread().interrupt();
        return "INTERRUPTED";
      }
    }
  }
  public static void main(String[] args)throws Exception{
    CountDownLatch gate=new CountDownLatch(1);
    ForkJoinPool pool=new ForkJoinPool(1);
    try{
      ForkJoinTask<String> waiting=pool.submit(new WaitTask(gate));
      gate.countDown();
      System.out.println("managed-result="+waiting.get(5,TimeUnit.SECONDS));
      System.out.println("pool-parallelism="+pool.getParallelism());
    }finally{gate.countDown();pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ForkJoinManagedBlockDemo.java
java ForkJoinManagedBlockDemo
```

**Verified stdout:**

```text
managed-result=OPEN
pool-parallelism=1
```

**Meaning:** `Gate.isReleasable` checks whether the latch is already open; `Gate.block` waits until the latch opens, then returns true. `managedBlock` calls according to protocol until the barrier is satisfied, while giving the pool an opportunity to manage parallelism. Main proactively opens the latch and waits for the result with a deadline.

**This is not a benchmark of the pool's ability to increase worker threads:** the demo opens the latch right away, so it does not guarantee the pool needed to spawn a replacement thread. The output only demonstrates the ManagedBlocker contract, not that a new thread was created.

`transient` on the `gate` field lets the demo compile cleanly under `javac -Xlint:all` because `ForkJoinTask` is serializable while `CountDownLatch` is not. This task **only works internally within the same JVM** and is not designed to be serialized/deserialized. Do not treat `transient` as a serialization solution for tasks holding asynchronous state.

### 14.2. If You Truly Need Heavy I/O Processing

It is usually more appropriate to:

- Use an executor bounded by connection limits, quotas, and backpressure.
- Use asynchronous network/file APIs where appropriate.
- On Java 21+, consider virtual threads for blocking I/O, while still bounding external resources (DB pools, endpoints, buffers).
- Keep CPU-bound reductions in a separate pool to avoid contention with long I/O-waiting tasks.
- If `ManagedBlocker` is unavoidable, test under load and monitor worker expansion/queue latency; do not use it blindly.

## 15. Design Limits: Shared State, Locks, False Sharing, and Nested Pools

### 15.1. Shared Mutable Collection

Anti-pattern:

```java
List<Integer> results = new ArrayList<>();
// Multiple RecursiveActions concurrently call results.add(value).
```

This snippet is **wrong under concurrent adds**, because `ArrayList` is not thread-safe and can lose data or corrupt its contents. The fix is not merely synchronizing every `add` (which creates a lock hotspot), but usually:

- Have each task compute a **partial result** and let the parent combine after `join`.
- Write results into **non-overlapping array regions**.
- When a collector is needed, use an API/concurrent data structure with the right semantics and evaluate contention.
- If order is required in the result, combine by range order, not task completion order.

### 15.2. Lock or synchronized Around the Whole Leaf

If every leaf enters a single lock wrapping its computation, you have effectively serialized the bottleneck. Fork/Join still pays task overhead without achieving real parallelism.

**Keep critical sections short** and use them only when necessary. A design without shared mutable state is both easier to prove correct and faster to run.

### 15.3. False Sharing

Two workers might write to two different variables or array elements **that reside on the same cache line**. The CPU still must synchronize the cache line across cores, hurting throughput. This is hardware overhead, not necessarily a data race.

To measure this issue, use a profiler/benchmark with realistic workloads; do not blindly add padding/`Unsafe` or complex memory layouts to every task. Partitioning by sufficiently large contiguous regions often helps locality.

### 15.4. Nested Pools and Misplaced Blocking Joins

Inside `compute()`, do not open another `ForkJoinPool` for a child branch and call `invoke` on the new pool just to "increase parallelism"; you can spawn hundreds of thread pools and wait cycles between pools. Within the same tree, use `fork`/`join`/`compute`. If separate workloads are needed, service architecture should define pools externally, not per recursion node.

### 15.5. One Task Forking Too Many Children

A standard balanced tree structure can generate **a huge number of tasks** if the threshold is too low. With massive data, the stopping condition must prevent stack overflow and task explosion. If branching is wide or irregular, consider work queues/`CountedCompleter` or another framework and benchmark.

## 16. Correctness: What Invariants Must a Parallel Program Maintain?

A divide-and-conquer computation typically must prove:

**Coverage:** every element/unit of work is processed the exact number of times required by the problem. For sum, every index must be counted **exactly once**.

**Non-overlap:** branches writing mutable data do not overlap unless valid synchronization is in place.

**Termination:** every split produces smaller subproblems down to the threshold; tasks are not created endlessly.

**Combine correctness:** the parent's result equals the valid combination of its children's results, accounting for identity and empty input.

**Visibility:** the caller only consumes results or data after root `invoke/join/get` completes normally.

**No cyclic waits:** parents wait for children; children do not wait back on parents or on shared locks held by parents.

**Error propagation:** leaf failures are not silently turned into valid data.

**Resource ownership:** the owner of a dedicated pool is responsible for shutting it down without affecting the common pool or tasks of other subsystems.

### 16.1. Proving by Interval Induction

For summing the range `[lo,hi)`:

- **Base:** when `hi-lo <= threshold`, sequentially sum the exact elements with indices from lo to hi-1.
- **Inductive split:** mid lies between lo and hi; the two intervals `[lo,mid)` and `[mid,hi)` are disjoint and their union equals `[lo,hi)`.
- **Inductive result:** if each branch returns the correct partial result, a valid combine operation returns the correct result for the parent range.
- **Root:** `[0,n)` covers the entire array.

This reasoning holds across different thread schedules, provided input data is not mutated unsynchronized and the combine operation meets its assumptions.

### 16.2. Do Not Confuse "Thread-Safe Pool" with "Thread-Safe Task"

`ForkJoinPool` manages threads and queues. It **does not** automatically make fields referencing a mutable array/list/map inside `RecursiveTask` thread-safe. Using `final int[] values` only makes the reference unreassignable; the array's contents can still be mutated from other threads.

For safety, ensure immutable input/snapshots or clear partition ownership, and guarantee external writers do not mutate the data throughout the job.

## 17. Controlled Testing and Benchmarking

### 17.1. Unit Tests for Correctness

Before measuring speed, verify:

1. Empty array: should sum return 0 or reject per API? Should max throw?
2. Single element; threshold equal to 1.
3. Odd-sized ranges: mid splits into 2 unequal parts.
4. Negative, positive, zero, duplicate, and numeric-boundary data.
5. Sizes just below, at, and above threshold.
6. Values that can overflow.
7. Worker counts of 1, 2, 4 (if runtime allows) all yield valid results.
8. Run multiple times and compare against a sequential baseline.
9. Input is not modified by another thread when the contract requires immutability.
10. For disjoint-range mutations, every element is updated exactly once.
11. Exceptions in leaves are propagated to the caller.
12. Cancellation before execution and policy for cancellation during execution.
13. Dedicated pool shuts down properly without disrupting the common pool.
14. No wait cycles when one task fails while a sibling is still running.

**Do not assert** steal count, task order, thread names, or sub-1ms timings: those are not part of the correctness contract. `AtomicInteger leaves` in the demo has a deterministic count due to the fixed split structure, not because of scheduling.

### 17.2. When to Use JMH?

If you want to compare threshold=128 against threshold=8192:

- Prepare data before measurement; do not mix random generation time in.
- Warm up sufficiently so JIT/GC reflect steady state.
- Use representative input sizes and repeat across multiple forks.
- Compare sequential baseline, parallel stream, and custom fork/join.
- Track allocation, CPU utilization, and memory bandwidth.
- Test on a machine with realistic core counts/container CPU quotas.
- Avoid benchmarking only 10 elements because overhead completely differs from real workloads.
- Ensure the result is consumed so the compiler does not eliminate the computation.
- Do not wrap a single computation in `System.nanoTime` and declare one option faster.

**JMH** is OpenJDK's benchmarking tool, though **not required** for the correctness examples in this lesson. Those only need JDK 17+.

### 17.3. Monitoring the Pool Under Load

`ForkJoinPool` exposes several useful metrics:

| Metric | Interpretation |
| --- | --- |
| `getParallelism()` | Target parallelism level |
| `getPoolSize()` | Estimated number of worker threads |
| `getActiveThreadCount()` | Estimated workers actively stealing/executing tasks |
| `getRunningThreadCount()` | Estimated workers not blocked on internal work |
| `getQueuedTaskCount()` | Estimated total local queued tasks |
| `getQueuedSubmissionCount()` | Estimated unstarted submissions |
| `getStealCount()` | Estimated number of completed steals |
| `isQuiescent()` | Pool currently has no tasks for workers to process as defined |
| `isShutdown()/isTerminated()` | Dedicated executor lifecycle |

All measurements can change between the moments you read them. **Do not use them to determine result correctness**, and do not base critical business logic on an instantaneous estimated queue-length threshold.

## 18. Security, Quotas, and Untrusted Input

A service receiving large data blocks from clients and running Fork/Join faces risks:

- A client requests processing an excessively long array, causing CPU/memory exhaustion.
- Input constructs an overly deep or unbalanced recursion tree.
- An invalid threshold triggers infinite splitting.
- Too many concurrent jobs split tasks unboundedly into the same pool.
- Mutable shared input is altered during computation.
- Overflow produces incorrect results later used for finance or authorization.
- A task receives malicious input causing an exception after partial side effects have occurred.
- Common pool capacity is monopolized for long periods by other libraries, impacting many requests.
- Unbounded logging or collecting metrics at every leaf causes contention and memory bloat.
- Tests/production perform file I/O or HTTP inside leaves, causing the CPU pool to block.

**Defense in depth:**

1. Validate array sizes, range bounds, threshold, and recursion depth.
2. Cap the number of active jobs and in-flight bytes/objects.
3. Use immutable snapshots or partition ownership.
4. Add request deadlines and cooperative cancellation.
5. Isolate workloads where SLAs or tenant quotas are required.
6. Choose explicit numeric semantics and handle overflow/reproducibility.
7. Never run untrusted code in the same process/thread pool without sandboxing and authorization.
8. Measure resources and rejection policies; do not treat the pool as an infinite production queue.
9. Publish results **only after the job succeeds**; if partial side effects can occur, provide recovery or transactions.
10. Minimize sensitive data appearing in exceptions and logs.

## 19. Choosing Fork/Join or Another Model?

| Need | Option to Consider | Notes |
| --- | --- | --- |
| Simple reduction over a large array | `Arrays.stream(...).parallel()` or `ForkJoinPool` | Compare performance and complexity |
| Custom computation tree with independent branches | `RecursiveTask` | Easy control of split/threshold/combine |
| Updating disjoint segments | `RecursiveAction` | Requires clear ownership |
| Basic array sorting | `Arrays.sort` or `Arrays.parallelSort` | Prefer JDK API before writing your own |
| Single non-splittable CPU job | `ExecutorService` / appropriate thread | Do not use Fork/Join without subtasks |
| Many I/O blocking tasks | Bounded executor, async API, or virtual threads (appropriate version) | A Fork/Join CPU pool is not a good default |
| Multi-stage data-dependent pipeline | `CompletableFuture`/structured composition depending on version | No need to force into a Fork/Join tree |
| Unjoined events, complex models | `CountedCompleter` or another framework | Use only when there is a clear advantage |
| Computing over a few elements | Sequential loop | Avoid task allocation overhead |

**Virtual threads (Java 21+) do not replace Fork/Join for CPU divide and conquer**. Virtual threads mainly help express many potentially blocking tasks in a readable style, while CPU-bound parallelism remains bounded by CPU capacity. Nor can many virtual threads fix an A↔B data wait cycle or broken shared locking.

## 20. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Fork a task per element | Huge overhead | Leaf processes a sufficiently large chunk |
| No base case | Infinite recursion / task explosion | Positive threshold and shrinking range |
| Fork left then join immediately, then compute right | Reduces parallelism opportunity | Fork left, compute right, join left |
| Fork both branches at every node unnecessarily | Extra scheduling overhead | Fork one branch, compute the other |
| Initialize `Math.max` leaf to 0 | Wrong on all-negative arrays | Correct identity and empty-input policy |
| Use `int sum` when sum can overflow | Silent wrong result | `long`/`Math.addExact`/`BigInteger` per contract |
| Sum doubles and assert bitwise equality with sequential | Different floating-point order | Define an explicit reduction policy |
| Two tasks modify the same array index | Data race | Disjoint partitions |
| Every leaf writes to a shared ArrayList | Races / contended lock | Partial results then combine |
| Hold a lock while waiting on `join` | Can deadlock with children | Release lock before join |
| Child task waits on parent task | Dependency cycle | Acyclic DAG design |
| Call blocking I/O inside a leaf | Pool stalls | Separate I/O or use ManagedBlocker when forced |
| Call `new ForkJoinPool` on every recursion | Exhausts threads/pools | Use the currently executing pool |
| Shut down `commonPool()` after a request | Interferes with shared resource, usually a no-op | Only manage pools you own |
| Assume task cancellation interrupts immediately | No guarantee | Cooperative cancellation |
| On exception, assume all siblings stopped | Side effects may have already occurred | Purity/rollback policy |
| Use pool metrics for correctness checks | Metrics are estimates | Validate output independently |
| Write a custom complex sort just for speed | Bug-prone / high cost | Prefer `Arrays.parallelSort` |
| Benchmark with a single `nanoTime` call | Unstable | Use JMH and a baseline |
| Increase workers indefinitely | Contention/GC/OS overhead | Tune to CPU & workload |
| Use a demo's threshold for all data | Does not reflect per-item work | Benchmark multiple thresholds |
| Treat a `final array` as immutable data | Array contents remain mutable | Snapshot or ownership |
| Let users dictate unbounded recursion depth | CPU/memory DoS | Quotas, bounds, cancellation |

## 21. Code Review Checklist

1. Can the problem genuinely be **split into independent branches**?
2. Do the branches have enough work to offset creation and scheduling costs?
3. Is there a correct sequential baseline for result comparison?
4. Is `RecursiveTask` or `RecursiveAction` appropriate for whether a result is needed?
5. Is the base case always reachable; is the threshold validated > 0?
6. Does every split make the intervals smaller and non-overlapping?
7. Are `mid=lo+(hi-lo)/2` and half-open ranges used consistently?
8. Is every element counted exactly once (or the exact number of times required by protocol)?
9. Does it fork one branch, compute the other, and join according to proper dependencies?
10. Is there any hidden reliance on task execution order or worker thread names?
11. Is the combine operation's associativity/identity valid for the numeric/domain semantics?
12. Are empty arrays and all-negative data handled for max/min?
13. Are overflow/rounding and reproducibility requirements controlled?
14. Is shared mutable state avoided, or are synchronization/ownership proven?
15. Do any two tasks write to overlapping regions of an array or scratch buffer?
16. Does the parent merge only after children have completed?
17. Could partial side effects remain if one task fails? What is the rollback policy?
18. Are cancellation tokens and limits on in-flight work considered?
19. Are blocking I/O, locks, and dependencies not managed by the pool avoided inside `compute`?
20. If `ManagedBlocker` is used, is it truly needed and is its lifecycle handled properly?
21. Are cyclic `join` dependency graphs avoided?
22. Are new pools avoided inside individual subtasks?
23. If using the common pool, is it understood that workloads are shared with other code?
24. If using a dedicated pool, is there clear ownership, reuse, and shutdown/await?
25. Are Java 19+-only APIs (like `ForkJoinPool.close()`) avoided in code promised to run on Java 17?
26. Are metrics treated as estimates rather than invariants?
27. Are tests run with 1/2/4 workers and multiple thresholds?
28. Are edge cases, integer overflow, and runtime exceptions tested?
29. Is performance measured with JMH/representative data while avoiding skewed microbenchmarks?
30. Are size/workload/recursion depth bounded for untrusted data?
31. Have `Arrays.parallelSort`/parallel streams been compared where the standard library suffices?
32. Is it clear that CPU parallelism is not assumed to solve networking/database latency?

## 22. Practice Exercises

**Exercise 1 — Draw the split tree.** With 16 elements and threshold=4, draw the intervals created by `ForkJoinSumDemo`. Why are there exactly four leaves? Why can leaf execution order vary while the sum stays 136?

**Exercise 2 — Non-power-of-two sum.** Change the data to 17 elements; check the interval `[0,17)`, verify single coverage, and compare against a for loop. Use `Math.addExact` to detect overflow.

**Exercise 3 — Empty input.** Run `ForkJoinMaxDemo` and propose an overload returning `OptionalInt`. Why should the max of an empty array not default to 0?

**Exercise 4 — RecursiveAction.** Run `ForkJoinTransformDemo` with threshold=1/2/8. Verify whether each element is doubled properly? In fact, each element is **multiplied by 2 only once**, not repeatedly by ancestor nodes. Present a partition ownership proof.

**Exercise 5 — Merge sort.** Run `ForkJoinMergeSortDemo` with duplicate data and negative values. Use `Arrays.sort` as a baseline to compare; analyze why the parent merge must run only after join.

**Exercise 6 — Scratch buffer.** Intentionally make two branches write to the same `scratch[0]` in a sandbox program to observe the risk, then fix it using disjoint ranges. Never put the buggy design into production.

**Exercise 7 — Threshold.** Run `ForkJoinThresholdDemo`, changing threshold to 1/4/16; predict the leaf count and compare results. Do not assume a larger leaf count means higher throughput.

**Exercise 8 — Overflow.** Run `ForkJoinFailureDemo`, replace `Math.addExact` with `+` and observe the discrepancy on overflow. Write a `BigInteger` version with exact semantics.

**Exercise 9 — Floating point.** Create a `double` array with very large, small, and negative numbers; compare sequential/parallel results against a tolerance policy. State a scenario where fixed-order reproducibility is mandatory.

**Exercise 10 — Cancellation.** Run `ForkJoinCancellationDemo`; explain why `cancel(true)` does not guarantee interrupting a running task. Design a cooperative token for a long computation.

**Exercise 11 — Stream vs Fork/Join.** Run `ForkJoinVsStreamDemo`. Verify correctness, without using this small test to claim performance. Propose criteria for choosing one over the other.

**Exercise 12 — ManagedBlocker.** Run `ForkJoinManagedBlockDemo`. Describe the roles of `isReleasable`/`block`. Why can the example not conclude that the pool created a spare worker?

**Exercise 13 — Pool lifecycle.** Create a service class owning a dedicated `ForkJoinPool`, submit multiple root tasks, stop accepting new jobs, shut down, and awaitTermination when the service stops. Do not create a pool per request.

**Exercise 14 — Benchmark.** Use JMH to compare sequential sum, parallel stream, and Fork/Join sum on 10³/10⁵/10⁷ elements across thresholds. Monitor CPU, allocations, and memory bandwidth.

**Exercise 15 — Data race.** Use a shared `ArrayList.add` across multiple leaves (sandbox), then fix it using partial lists merged in interval order. Verify the exact element count.

**Exercise 16 — Task tree imbalance.** Design a tree where one branch costs 100× another. Adjust the partition strategy and observe work-stealing metrics under load.

**Exercise 17 — Max/min on a tree.** Given a binary tree with weighted nodes, write a `RecursiveTask<Integer>` to find max with an appropriate stopping condition, handling empty trees cleanly.

**Exercise 18 — Quotas.** An API receives array data from clients: bound element count, concurrency, timeout, and allocated bytes. Explain the boundary between request throttling and internal ForkJoin leaf task counts.

**Exercise 19 — Reduction correctness.** Determine whether the combine operation is associative for: bounded integer addition, max, subtraction, ordered string concatenation, and `double` addition. Choose a policy so output is unambiguous.

**Exercise 20 — Production review.** Design a CPU-heavy batch processor with immutable input, bounded job scheduling, diagnostics, failure propagation, and a dedicated pool. Write a checklist before increasing parallelism.

## 23. Conclusion

- Fork/Join implements **divide and conquer** for CPU-bound work that can be split into independent subtasks, then **fork / compute / join / combine**.
- Use `RecursiveTask<V>` when a result is needed; use `RecursiveAction` when only an action and completion point are needed.
- `ForkJoinPool` uses **work stealing** so idle workers can pick up work, but scheduling **must never be relied upon for correctness**.
- The **fork one branch, compute the other, join the forked branch** pattern usually reduces overhead compared to queuing too many tasks and waiting.
- **Threshold is a crucial performance decision**: too small increases overhead, too large starves parallelism; benchmark on real workloads.
- **Coverage, non-overlap, associative combine, and termination** are required for correct results; account for empty input, overflow, and floating-point arithmetic.
- `ForkJoinTask.join` propagates unchecked failures; cancellation **does not automatically interrupt every task or roll back side effects**.
- **Avoid blocking I/O and cyclic waits** inside a CPU pool; `ManagedBlocker` is a tool for unavoidable blocking cases, not a substitute for proper architecture.
- **Shared pool vs. private pool**: commonPool should not be shut down by a module; a dedicated pool needs clear ownership, reuse, and proper shutdown.
- **Not everything needs Fork/Join**: sequential loops, parallel streams, or `Arrays.parallelSort` may be better depending on the problem.
- This guide relies on **APIs still supported in Java 17+**, without requiring legacy tools or behaviors.

## Official Documentation

- [ForkJoinPool — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work stealing, commonPool, invoke/submit, parallelism, ManagedBlocker, and pool metrics.
- [ForkJoinTask — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): fork/join, invokeAll, cancellation, failures, and dependency tasks.
- [RecursiveTask — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveTask.html): divide-and-conquer task returning a result.
- [RecursiveAction — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveAction.html): action with no return value and sort example.
- [CountedCompleter — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountedCompleter.html): advanced completion-based fork/join tasks.
- [Arrays — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html): `sort` and `parallelSort`.
- [Stream — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html): parallel stream and reduction.
- [Math — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html): `addExact`, `multiplyExact`, overflow policies.
- [Future — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, and cancellation.
